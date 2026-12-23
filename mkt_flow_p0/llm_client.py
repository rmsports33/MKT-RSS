"""Adaptador unico de provedores de modelo do MKT-RSS.

Um so caminho de chamada para todas as pilhas:

    pedido (LLMRequest) -> orcamento -> tentativa de transporte
    -> classificacao sanitizada -> retentativa/backoff -> 429 por escopo
    -> fallback local (opencode) -> resultado (LLMResult)

Transportes:
- HTTP (`_http_transport`): um unico POST JSON para qualquer provedor
  compativel com `/chat/completions` (Groq, OpenRouter, DeepSeek, OpenAI).
  HTTPS obrigatorio, redirect 3xx rejeitado (Authorization nunca muda de
  origem), User-Agent identificado, limite de bytes, corpo nunca logado.
- Local (`opencode_fallback`): o servidor OpenCode local entra como
  provedor registrado (`opencode`) com cascata/descoberta preservadas.

Regras:
- chave so de variavel de ambiente, nunca do pacote nem do repositorio;
- provedor sem chave/modelo falha fechado (ProviderUnavailable kind=config);
- erro classificado por kind; fallback so em rate_limited/transient/config,
  nunca em invalid_request/invalid_response;
- max_tokens com teto obrigatorio; finish_reason != "stop" e falha quando o
  chamador exige (o contrato legado de rewriter trata truncamento adiante);
- transporte injetavel para testes sem rede (fake transport).
"""
from __future__ import annotations

import hashlib
import http.client
import json
import logging
import math
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from types import SimpleNamespace

from mkt_flow_p0.llm_contract import (
    DEFAULT_MAX_TOKENS,
    ERROR_KINDS,
    FALLBACK_KINDS,
    LLMRequest,
    LLMResult,
    MAX_MAX_TOKENS,
    ProviderUnavailable,
)

logger = logging.getLogger("mkt_flow_p0.llm_client")

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_ESPERA_SEGUNDOS = 65
TEMPO_ESPERA_BASE = 5
USER_AGENT = "MKT-RSS/1.0"
LOCAL_PROVIDER = "opencode"

DEFAULT_PROVIDERS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "default_model_env": "GROQ_MODEL",
        "default_model": "openai/gpt-oss-120b",
        "token_limit_parameter": "max_tokens",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "default_model_env": "OPENROUTER_MODEL",
        "default_model": None,
        "token_limit_parameter": "max_tokens",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "default_model_env": "DEEPSEEK_MODEL",
        "default_model": "deepseek-flash",
        "token_limit_parameter": "max_tokens",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "default_model_env": "OPENAI_MODEL",
        "default_model": None,
        "token_limit_parameter": "max_completion_tokens",
    },
    # Provedor local registrado no mesmo contrato. Sem chave: quem autoriza e
    # CONEXO_OPENCODE_FALLBACK (opt-in) dentro de opencode_fallback.
    LOCAL_PROVIDER: {
        "base_url": "local://opencode",
        "api_key_env": None,
        "default_model_env": "OPENCODE_FALLBACK_MODEL",
        "default_model": None,
        "token_limit_parameter": "max_tokens",
        "kind": "local",
    },
}

ESCOPAS = (
    ("tokens_per_day", "tokens per day"),
    ("requests_per_day", "requests per day"),
    ("tokens_per_minute", "tokens per minute"),
    ("requests_per_minute", "requests per minute"),
)
# Ultimo recurso quando o catalogo do provedor nao esta acessivel.
MODELOS_FALLBACK = ("qwen/qwen3.8-27b", "openai/gpt-oss-20b")
ESCOPOS_DIARIOS = ("tokens_per_day", "requests_per_day")
ESCOPOS_POR_MINUTO = ("tokens_per_minute", "requests_per_minute")


# ---------------------------------------------------------------------------
# Orcamento (janela deslizante TPM), compartilhado por todo o processo
# ---------------------------------------------------------------------------
class ProviderBudget:
    """Janela deslizante simples, com relogio e espera injetaveis."""

    def __init__(self, *, sleep=None, clock=None, limite_tpm=8000):
        self._sleep = sleep or time.sleep
        self._clock = clock or time.monotonic
        self._limite = max(1, int(int(limite_tpm) * 0.85))
        self._inicio = None
        self._usados = 0
        self.espera_total = 0.0
        self.ultimo_escopo = None
        self.modelo = None
        # O BUDGET e compartilhado por todo o processo; sem o lock, duas
        # geracoes concorrentes corrompem a contagem da janela.
        self._lock = threading.Lock()

    def _renovar(self, agora):
        if self._inicio is None or agora - self._inicio >= 60:
            self._inicio, self._usados = agora, 0

    def esperar(self, necessarios=0):
        with self._lock:
            agora = self._clock()
            self._renovar(agora)
            if self._usados + max(0, int(necessarios or 0)) <= self._limite:
                return 0.0
            restante = max(0.0, 60 - (agora - self._inicio))
            if restante:
                self._sleep(restante)
                self.espera_total += restante
            self._inicio, self._usados = self._clock(), 0
            return restante

    def registrar(self, tokens=0, *, escopo=None, retry_after=None):
        with self._lock:
            agora = self._clock()
            self._renovar(agora)
            self._usados += max(0, int(tokens or 0))
            self.ultimo_escopo = escopo
            if escopo in ESCOPOS_POR_MINUTO and retry_after is not None:
                espera = min(MAX_ESPERA_SEGUNDOS, max(0.0, float(retry_after)))
                if espera:
                    self._sleep(espera)
                    self.espera_total += espera
                self._inicio, self._usados = self._clock(), 0

    def status(self):
        with self._lock:
            return {
                "limite_tpm_utilizado": self._limite,
                "tokens_na_janela": self._usados,
                "espera_total_segundos": round(self.espera_total, 2),
                "ultimo_escopo": self.ultimo_escopo,
                "modelo": self.modelo,
            }


BUDGET = ProviderBudget()


def estimar_tokens(mensagens, max_tokens=0):
    """Aproximacao conservadora em chars/4, sem medir prompt real."""
    try:
        corpo = json.dumps(mensagens, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        corpo = str(mensagens)
    return len(corpo) // 4 + max(0, int(max_tokens or 0))


# ---------------------------------------------------------------------------
# Diagnostico sanitizado
# ---------------------------------------------------------------------------
def escopo_do_limite(exc):
    detalhe = str(exc).casefold()
    return next((nome for nome, marcador in ESCOPAS if marcador in detalhe), "unknown")


def _valor_retry_after(exc):
    try:
        cabecalhos = getattr(getattr(exc, "response", None), "headers", {}) or {}
        valor = float(cabecalhos.get("retry-after"))
    except (ValueError, TypeError, AttributeError, KeyError):
        return None
    return valor if math.isfinite(valor) and 0 <= valor <= 86400 else None


def retry_after_segundos(exc):
    """Tempo que este processo pode esperar (limite de seguranca)."""
    valor = _valor_retry_after(exc)
    return math.ceil(valor) if valor is not None and valor <= MAX_ESPERA_SEGUNDOS else None


def retry_after_exportado(exc):
    """Tempo informado pelo provedor, para diagnostico; nao autoriza espera longa."""
    valor = _valor_retry_after(exc)
    return math.ceil(valor) if valor is not None else None


def codigo_do_erro(exc):
    status = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status in (401, 403):
        return "PROVIDER_AUTH"
    if status == 429 or "429" in str(exc):
        return "PROVIDER_RATE_LIMIT"
    if status in (400, 404, 413, 422):
        return "PROVIDER_REQUEST"
    if isinstance(exc, TimeoutError) or type(exc).__name__ in {
            "APITimeoutError", "ReadTimeout", "ConnectTimeout", "TimeoutException"}:
        return "PROVIDER_TIMEOUT"
    return "PROVIDER_EXCEPTION"


def _kind_for_code(codigo):
    return {
        "PROVIDER_AUTH": "config",
        "PROVIDER_RATE_LIMIT": "rate_limited",
        "PROVIDER_REQUEST": "invalid_request",
        "PROVIDER_TIMEOUT": "transient",
        "RESPONSE_INVALID_JSON": "invalid_response",
    }.get(codigo, "transient")


def _kind_for_status(status: int) -> str:
    if status in (400, 404, 413, 422):
        return "invalid_request"
    if status in (401, 403):
        return "config"
    if status == 429:
        return "rate_limited"
    if 300 <= status < 400:
        return "config"  # redirect rejeitado: endpoint mal configurado
    return "transient"  # 5xx e demais


class _Failure:
    """Erro classificado e sanitizado; nunca carrega corpo do provedor."""

    def __init__(self, kind, status=None, scope=None, retry_after=None,
                 retry_after_exportado=None, error_code=None, message=""):
        self.kind = kind
        self.status = status
        self.scope = scope
        self.retry_after = retry_after
        self.retry_after_exportado = (
            retry_after if retry_after_exportado is None else retry_after_exportado)
        self.error_code = error_code or {
            "config": "PROVIDER_AUTH",
            "rate_limited": "PROVIDER_RATE_LIMIT",
            "invalid_request": "PROVIDER_REQUEST",
            "invalid_response": "RESPONSE_INVALID_JSON",
        }.get(kind, "PROVIDER_EXCEPTION")
        self.message = message


def _failure_from_exc(exc) -> _Failure:
    if isinstance(exc, ProviderUnavailable):
        return _Failure(
            kind=exc.kind, status=exc.status, scope=exc.scope,
            retry_after=exc.retry_after, error_code=exc.error_code,
            message=str(exc),
        )
    codigo = codigo_do_erro(exc)
    return _Failure(
        kind=_kind_for_code(codigo), scope=escopo_do_limite(exc),
        retry_after=retry_after_segundos(exc),
        retry_after_exportado=retry_after_exportado(exc),
        error_code=codigo,
        message=f"Falha do provedor: {codigo} (detalhes privados omitidos)",
    )


def _provider_error(failure: _Failure, attempts) -> ProviderUnavailable:
    if failure.kind == "rate_limited":
        mensagem = ("Limite de quota do provedor atingido (429); "
                    "preservar insumos e respeitar a quota.")
    else:
        mensagem = failure.message or (
            f"Falha do provedor: {failure.error_code} (detalhes privados omitidos)")
    erro = ProviderUnavailable(
        mensagem, kind=failure.kind, status=failure.status,
        scope=failure.scope, retry_after=failure.retry_after_exportado,
        error_code=failure.error_code,
    )
    erro.attempts = list(attempts)
    return erro


# ---------------------------------------------------------------------------
# Transporte HTTP unico
# ---------------------------------------------------------------------------
class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Nunca seguir redirect: Authorization nao sai da origem configurada."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # vira HTTPError com o codigo 3xx


def _scope_from_headers(headers) -> str:
    texto = " ".join(f"{k}:{v}" for k, v in (headers or {}).items()).casefold()
    for nome, marcador in ESCOPAS:
        if marcador in texto:
            return nome
    if "remaining-tokens" in texto or "reset-tokens" in texto:
        return "tokens_per_minute"
    if "remaining-requests" in texto or "reset-requests" in texto:
        return "requests_per_minute"
    return "unknown"


def _retry_after_from_headers(headers):
    try:
        valor = float((headers or {}).get("retry-after"))
    except (TypeError, ValueError):
        return None
    return math.ceil(valor) if math.isfinite(valor) and 0 <= valor <= 86400 else None


def _http_request(url, *, data=None, headers=None, timeout=60, method=None):
    """Uma unica requisicao HTTP; JSON decodificado e limitado em bytes."""
    request = urllib.request.Request(
        url,
        data=data,
        # A Groq recusa com 403 o User-Agent padrao do urllib; identificar o
        # cliente nao muda auth nem corpo, so evita o bloqueio do provedor.
        headers={"User-Agent": USER_AGENT, **(headers or {})},
        method=method or ("POST" if data is not None else "GET"),
    )
    opener = urllib.request.build_opener(_NoRedirectHandler)
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        # Nao registrar corpo da resposta: pode conter eco de prompt/segredo.
        raise ProviderUnavailable(
            f"HTTP {exc.code} do provedor",
            kind=_kind_for_status(exc.code),
            status=exc.code,
            scope=_scope_from_headers(getattr(exc, "headers", None)),
            retry_after=_retry_after_from_headers(getattr(exc, "headers", None)),
        ) from None
    except (
        urllib.error.URLError,
        TimeoutError,
        ConnectionError,
        http.client.HTTPException,
        ssl.SSLError,
    ) as exc:
        raise ProviderUnavailable(
            f"falha de transporte: {type(exc).__name__}", kind="transient"
        ) from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ProviderUnavailable(
            "resposta do provedor acima do limite de bytes", kind="invalid_response"
        )
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ProviderUnavailable(
            "resposta do provedor nao e JSON valido", kind="invalid_response"
        ) from None


def _http_transport(url, payload, headers, timeout):
    """POST JSON do adaptador. Assinatura preservada para testes/consumidores."""
    return _http_request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        timeout=timeout,
        method="POST",
    )


def _http_get_json(url, headers, timeout):
    return _http_request(url, headers=headers, timeout=timeout, method="GET")


# ---------------------------------------------------------------------------
# Normalizacao de resposta
# ---------------------------------------------------------------------------
def _prompt_hash(messages) -> str:
    canonical = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _tokens(usage, field_name):
    value = usage.get(field_name) if isinstance(usage, dict) else None
    return value if isinstance(value, int) and value >= 0 else 0


def _result_from_data(data, request, provider, attempts) -> LLMResult:
    usage = data.get("usage") or {}
    try:
        choice = data["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        if not request.enforce_finish_reason:
            # Contrato legado: o consumidor inspeciona a resposta crua.
            return LLMResult(
                content="", provider=provider,
                model=data.get("model") or request.model or "",
                prompt_tokens=_tokens(usage, "prompt_tokens"),
                completion_tokens=_tokens(usage, "completion_tokens"),
                prompt_sha256=_prompt_hash(request.messages),
                attempts=attempts)
        raise ProviderUnavailable(
            f"resposta inesperada de {provider}", kind="invalid_response"
        ) from None
    finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
    if (request.enforce_finish_reason and finish_reason is not None
            and finish_reason != "stop"):
        raise ProviderUnavailable(
            f"resposta de {provider} encerrada com finish_reason={finish_reason}",
            kind="invalid_response",
        )
    if not isinstance(content, str) or not content.strip():
        if request.enforce_finish_reason:
            raise ProviderUnavailable(
                f"resposta vazia de {provider}", kind="invalid_response"
            )
        content = content if isinstance(content, str) else ""
    return LLMResult(
        content=content,
        provider=provider,
        model=data.get("model") or request.model or "",
        finish_reason=finish_reason,
        prompt_tokens=_tokens(usage, "prompt_tokens"),
        completion_tokens=_tokens(usage, "completion_tokens"),
        prompt_sha256=_prompt_hash(request.messages),
        attempts=attempts,
    )


def _sdk_response_to_dict(response) -> dict:
    """Converte resposta estilo SDK/OpenAI no dict normalizado interno."""
    if isinstance(response, dict):
        return response
    choices = []
    for choice in getattr(response, "choices", None) or []:
        message = getattr(choice, "message", None)
        choices.append({
            "message": {"content": getattr(message, "content", None)},
            "finish_reason": getattr(choice, "finish_reason", None),
        })
    usage = getattr(response, "usage", None)
    return {
        "model": getattr(response, "model", None),
        "choices": choices,
        "usage": {
            "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
            "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
        } if usage is not None else {},
    }


class _ResponseShim:
    """Compatibilidade com o consumo legado: choices[0].message.content."""

    def __init__(self, data: dict):
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        self.choices = [SimpleNamespace(
            message=SimpleNamespace(content=message.get("content")),
            finish_reason=choice.get("finish_reason"))]
        usage = data.get("usage") or {}
        self.usage = SimpleNamespace(
            prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
            completion_tokens=int(usage.get("completion_tokens", 0) or 0),
            total_tokens=int(usage.get("prompt_tokens", 0) or 0)
            + int(usage.get("completion_tokens", 0) or 0))
        self.model = data.get("model")


# ---------------------------------------------------------------------------
# Executor unico: orcamento, retentativa, 429 por escopo, fallback local
# ---------------------------------------------------------------------------
def execute(request: LLMRequest, attempt, *, provider_label=None,
            fallback=None) -> LLMResult:
    """Executa UM pedido com a politica unica de resiliencia.

    `attempt(payload) -> dict` faz exatamente uma chamada de transporte e
    devolve resposta normalizada. `fallback() -> dict` e o provedor local
    (opencode) quando permitido. Nunca duplica a chamada HTTP.
    """
    provider = provider_label or request.provider or "llm"
    budget = request.budget
    if budget is not None:
        budget.modelo = request.model
        budget.esperar(estimar_tokens(request.messages, request.max_tokens))

    payload = {
        "messages": request.messages,
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
    }
    if request.model:
        payload["model"] = request.model
    if request.response_json:
        payload["response_format"] = {"type": "json_object"}

    tentativas_totais = max(1, int(request.attempts or 1))
    attempts = []
    ultima = None
    for tentativa in range(1, tentativas_totais + 1):
        try:
            data = attempt(payload)
        except Exception as exc:  # transporte ou SDK legado
            falha = _failure_from_exc(exc)
            ultima = falha
            attempts.append({
                "provider": provider, "result": "error", "kind": falha.kind,
                "status": falha.status, "scope": falha.scope,
            })
            if falha.kind == "config" and falha.status in (401, 403):
                raise _provider_error(falha, attempts)
            if falha.kind == "rate_limited":
                escopo = falha.scope or "unknown"
                if escopo not in ESCOPOS_DIARIOS:
                    if tentativas_totais > 1:
                        espera = (falha.retry_after or TEMPO_ESPERA_BASE * tentativa)
                        espera = min(espera, MAX_ESPERA_SEGUNDOS)
                        logger.warning(
                            "Rate limit (429), tentativa %d/%d, esperando %ds...",
                            tentativa, tentativas_totais, espera)
                        if budget is not None:
                            if escopo in ESCOPOS_POR_MINUTO:
                                budget.registrar(escopo=escopo, retry_after=espera)
                            else:
                                budget.registrar(escopo=escopo)
                                time.sleep(espera)
                        else:
                            time.sleep(espera)
                    if tentativa < tentativas_totais:
                        continue
                return _try_fallback(request, fallback, falha, attempts)
            if falha.kind == "invalid_request":
                texto = str(getattr(exc, "message", "") or exc).casefold()
                if (request.response_json and request.retry_json_fallback
                        and "response_format" in payload
                        and ("json" in texto or falha.status == 400)):
                    payload.pop("response_format", None)
                    continue
                raise _provider_error(falha, attempts)
            if falha.kind == "transient":
                return _try_fallback(request, fallback, falha, attempts)
            raise _provider_error(falha, attempts)
        else:
            result = _result_from_data(
                data, request, provider,
                attempts + [{"provider": provider, "result": "success"}])
            if budget is not None:
                budget.registrar(result.total_tokens)
            return result
    return _try_fallback(request, fallback, ultima, attempts)


def _try_fallback(request, fallback, falha, attempts):
    """Provedor local quando permitido; erro ORIGINAL preservado se falhar."""
    nome = request.fallback_provider or "fallback"
    if not request.fallback_allowed or fallback is None:
        raise _provider_error(falha, attempts)
    try:
        data = fallback()
    except Exception as exc:
        # fallback nunca mascara o erro original, mas o motivo sanitizado
        # fica registrado para diagnostico.
        logger.warning("Fallback %s indisponivel: %s", nome, type(exc).__name__)
        raise _provider_error(falha, attempts) from None
    try:
        result = _result_from_data(
            data, request, nome,
            attempts + [{"provider": nome, "result": "success", "fallback": True}])
    except ProviderUnavailable:
        raise _provider_error(falha, attempts) from None
    result.fallback = nome
    return result


# ---------------------------------------------------------------------------
# Cliente novo (contrato) + cliente compativel com a pilha legada
# ---------------------------------------------------------------------------
class LLMClient:
    """Cliente unico: valida configuracao e executa pelo mesmo `execute`."""

    def __init__(self, providers=None, transport=None, environ=None,
                 timeout=120, get_transport=None):
        self._providers = providers or DEFAULT_PROVIDERS
        self._transport = transport or _http_transport
        self._get_transport = get_transport or _http_get_json
        self._environ = os.environ if environ is None else environ
        self._timeout = timeout

    def _config(self, provider):
        return self._providers.get(provider) if isinstance(provider, str) else None

    def _model_for(self, provider, model=None):
        config = self._config(provider)
        if not config:
            return None
        return (
            model
            or self._environ.get(config["default_model_env"])
            or config.get("default_model")
        )

    def available(self, provider: str, model=None) -> bool:
        """Disponivel so com chave E modelo resolvivel (local dispensa chave)."""
        config = self._config(provider)
        if not config:
            return False
        if config.get("kind") == "local":
            return bool(self._model_for(provider, model)) or _local_fallback_ativo()
        return bool(self._environ.get(config["api_key_env"])) and bool(
            self._model_for(provider, model)
        )

    def _validated(self, provider, max_tokens):
        config = self._config(provider)
        if not config:
            raise ProviderUnavailable(
                f"provedor desconhecido: {provider}", kind="config")
        local = config.get("kind") == "local"
        if not local and not str(config.get("base_url", "")).startswith("https://"):
            raise ProviderUnavailable(
                f"base_url de {provider} deve ser HTTPS", kind="config")
        if max_tokens is None:
            max_tokens = DEFAULT_MAX_TOKENS
        if (isinstance(max_tokens, bool) or not isinstance(max_tokens, int)
                or max_tokens <= 0 or max_tokens > MAX_MAX_TOKENS):
            raise ProviderUnavailable(
                f"max_tokens deve ser inteiro entre 1 e {MAX_MAX_TOKENS}",
                kind="invalid_request")
        api_key = self._environ.get(config["api_key_env"]) if config.get("api_key_env") else None
        if config.get("api_key_env") and not api_key:
            raise ProviderUnavailable(
                f"{config['api_key_env']} ausente: provedor {provider} indisponivel",
                kind="config")
        return config, api_key

    def _attempt_for(self, provider, timeout):
        config, api_key = self._validated(provider, None)
        if config.get("kind") == "local":
            return lambda payload: _opencode_attempt(
                payload, timeout=timeout or self._timeout)
        url = config["base_url"].rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}"}
        token_param = config.get("token_limit_parameter", "max_tokens")

        def attempt(payload):
            corpo = dict(payload)
            if token_param != "max_tokens" and "max_tokens" in corpo:
                corpo[token_param] = corpo.pop("max_tokens")
            return self._transport(
                url, corpo, headers, timeout or self._timeout)
        return attempt

    def chat(self, provider, messages, model=None, temperature=0.4,
             max_tokens=None, response_json=False, timeout=None,
             budget=None, attempts=1) -> LLMResult:
        config, _api_key = self._validated(provider, max_tokens)
        if max_tokens is None:
            max_tokens = DEFAULT_MAX_TOKENS
        resolved_model = self._model_for(provider, model)
        if not resolved_model and config.get("kind") != "local":
            raise ProviderUnavailable(
                f"modelo nao definido para {provider}: informe model ou "
                f"{config['default_model_env']}", kind="config")
        request = LLMRequest(
            messages=messages, provider=provider, model=resolved_model,
            max_tokens=max_tokens, temperature=temperature,
            response_json=response_json, timeout=timeout or self._timeout,
            attempts=attempts, fallback_allowed=False, budget=budget,
        )
        return execute(request, self._attempt_for(provider, request.timeout),
                       provider_label=provider)

    def chat_with_fallback(self, providers, messages, **kwargs) -> LLMResult:
        """Tenta os provedores aprovados em ordem; registra as tentativas.

        Fallback so continua em rate_limited/transient/config. Erro de
        requisicao ou resposta invalida para na hora: trocar de provedor
        reenviaria o mesmo pedido quebrado e cobraria de novo.
        """
        attempts = []
        last_error = None
        for provider in providers:
            try:
                result = self.chat(provider, messages, **kwargs)
                attempts.append({"provider": provider, "result": "success"})
                result.attempts = attempts
                return result
            except ProviderUnavailable as exc:
                attempts.append({
                    "provider": provider, "result": "error",
                    "kind": exc.kind, "status": exc.status,
                })
                last_error = exc
                if exc.kind not in FALLBACK_KINDS:
                    exc.attempts = attempts
                    raise
        names = ", ".join(str(a["provider"]) for a in attempts)
        error = ProviderUnavailable(
            f"todos os provedores falharam ({names}): {last_error}",
            kind=last_error.kind if last_error else "config",
            status=last_error.status if last_error else None,
        )
        error.attempts = attempts
        raise error

    def list_models(self, provider) -> list:
        """Descoberta de modelos do provedor; catalogo inacessivel => []."""
        config = self._config(provider)
        if not config or config.get("kind") == "local":
            return []
        api_key = self._environ.get(config["api_key_env"]) if config.get("api_key_env") else None
        if not api_key:
            return []
        try:
            data = self._get_transport(
                config["base_url"].rstrip("/") + "/models",
                {"Authorization": f"Bearer {api_key}"}, self._timeout)
        except Exception:
            return []
        return [
            item.get("id") for item in (data.get("data") or [])
            if isinstance(item, dict) and item.get("id")
        ]


class _CompatCompletions:
    def __init__(self, owner: LLMClient, provider: str):
        self._owner = owner
        self._provider = provider

    def create(self, **kwargs):
        """Uma unica tentativa HTTP/SDK; a resiliencia fica no executor."""
        timeout = kwargs.pop("timeout", None)
        max_tokens = kwargs.get("max_tokens") or DEFAULT_MAX_TOKENS
        config, api_key = self._owner._validated(self._provider, max_tokens)
        token_param = config.get("token_limit_parameter", "max_tokens")
        payload = {
            "messages": kwargs.get("messages"),
            "temperature": kwargs.get("temperature", 0.4),
            token_param: max_tokens,
        }
        if kwargs.get("model"):
            payload["model"] = kwargs["model"]
        if "response_format" in kwargs:
            payload["response_format"] = kwargs["response_format"]
        if config.get("kind") == "local":
            data = _opencode_attempt(payload, timeout=timeout or self._owner._timeout)
        else:
            url = config["base_url"].rstrip("/") + "/chat/completions"
            data = self._owner._transport(
                url, payload, {"Authorization": f"Bearer {api_key}"},
                timeout or self._owner._timeout)
        return _ResponseShim(data)


class _CompatModels:
    def __init__(self, owner: LLMClient, provider: str):
        self._owner = owner
        self._provider = provider

    def list(self):
        return SimpleNamespace(data=[
            SimpleNamespace(id=model)
            for model in self._owner.list_models(self._provider)
        ])


class CompatClient:
    """Forma SDK (`chat.completions.create`, `models.list`) sobre o adaptador.

    Existe para os consumidores legados que injetam um cliente; nao e um
    segundo caminho: `create` faz exatamente uma tentativa pelo transporte
    unico e o executor (`chamar_json`) aplica orcamento/retentativa/fallback.
    """

    def __init__(self, client: LLMClient | None = None, provider: str = "groq"):
        self._llm = client or LLMClient()
        self.provider = provider
        self.chat = SimpleNamespace(
            completions=_CompatCompletions(self._llm, provider))
        self.models = _CompatModels(self._llm, provider)


def modelo_disponivel(client, preferido=None, provider="groq"):
    """Usa o modelo pedido se existir; senao escolhe um livre atual.

    Aceita o cliente nativo (`LLMClient.list_models`) ou a fachada SDK-shaped
    (`client.models.list()`); `provider` so importa no cliente nativo.
    """
    preferido = (preferido or os.getenv("GROQ_MODEL", "") or "").strip()
    try:
        listar = getattr(client, "list_models", None)
        if callable(listar):
            catalogo = listar(provider)
        else:
            catalogo = [getattr(m, "id", None) or (m.get("id") if isinstance(m, dict) else None)
                        for m in client.models.list().data]
        catalogo = [m for m in catalogo if isinstance(m, str) and m]
    except Exception:
        return preferido or MODELOS_FALLBACK[0]
    if preferido in catalogo:
        return preferido
    for candidato in MODELOS_FALLBACK:
        if candidato in catalogo:
            return candidato
    return preferido or (catalogo[0] if catalogo else MODELOS_FALLBACK[0])


# ---------------------------------------------------------------------------
# Fallback local (opencode) como provedor do mesmo contrato
# ---------------------------------------------------------------------------
def _local_fallback_ativo() -> bool:
    try:
        from mkt_flow_p0.opencode_fallback import fallback_ativo
        return bool(fallback_ativo())
    except Exception:
        return False


def _opencode_attempt(payload, *, timeout) -> dict:
    """Uma chamada ao provedor local; cascata/descoberta ficam em opencode_fallback."""
    from mkt_flow_p0.opencode_fallback import chamar_via_opencode
    resposta = chamar_via_opencode(
        messages=payload.get("messages") or [],
        max_tokens=payload.get("max_tokens") or 0,
        timeout=max(30, int(timeout or 0)),
        deadline=time.monotonic() + max(600, int(timeout or 0)),
    )
    if "response" not in resposta:
        raise ProviderUnavailable(
            resposta.get("erro") or "Fallback local indisponivel",
            kind=_kind_for_code(resposta.get("error_code")),
            error_code=resposta.get("error_code"),
        )
    return _sdk_response_to_dict(resposta["response"])


# ---------------------------------------------------------------------------
# Telemetria Langfuse best-effort (sem conteudo, sem segredo, nunca quebra)
# ---------------------------------------------------------------------------
_LANGFUSE_CLIENT = None
_LANGFUSE_TENTADO = False


def _get_langfuse():
    """Cliente Langfuse opcional; None quando nao configurado/instalado."""
    global _LANGFUSE_CLIENT, _LANGFUSE_TENTADO
    if _LANGFUSE_TENTADO:
        return _LANGFUSE_CLIENT
    _LANGFUSE_TENTADO = True
    public = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret = os.getenv("LANGFUSE_SECRET_KEY", "")
    if not public or not secret:
        return None
    try:
        from langfuse import Langfuse
        _LANGFUSE_CLIENT = Langfuse(
            public_key=public, secret_key=secret,
            host=os.getenv("LANGFUSE_HOST", "http://127.0.0.1:3100"))
    except Exception:
        _LANGFUSE_CLIENT = None
    return _LANGFUSE_CLIENT


def _registrar_langfuse(*, modelo, provedor="groq", n_mensagens=0, prompt_chars=0,
                        tokens_entrada=0, tokens_saida=0, latencia_ms=0,
                        custo_usd=None, erro=None):
    """Telemetria best-effort: nunca quebra a geracao, nunca envia conteudo.

    Registra apenas contagens (mensagens, caracteres, tokens, latencia, custo)
    e codigos de erro - nenhum prompt ou resposta sai do processo.
    """
    try:
        cliente = _get_langfuse()
    except Exception:
        return
    if cliente is None:
        return
    try:
        entrada = {"mensagens": int(n_mensagens or 0),
                   "prompt_chars": int(prompt_chars or 0)}
        metadata = {"provedor": provedor, "erro": erro or ""}
        nivel = "ERROR" if erro else "DEFAULT"
        uso = {"input": int(tokens_entrada or 0),
               "output": int(tokens_saida or 0)}
        custo = None if custo_usd is None else {"total": float(custo_usd)}
        if hasattr(cliente, "start_observation"):
            opcoes = dict(
                name="chamar_json", as_type="generation",
                model=str(modelo or ""), input=entrada,
                usage_details=uso, metadata=metadata, level=nivel)
            if custo is not None:
                opcoes["cost_details"] = custo
            geracao = cliente.start_observation(**opcoes)
        else:
            geracao = cliente.start_generation(
                name="chamar_json", model=str(modelo or ""), input=entrada,
                usage={**uso, "unit": "TOKENS"}, metadata=metadata,
                level=nivel)
        saida = {"tokens_total": uso["input"] + uso["output"],
                 "latencia_ms": int(latencia_ms or 0)}
        # SDK v5: update()+end(); SDK antigo: end(output=...). Best-effort.
        if hasattr(geracao, "update"):
            try:
                geracao.update(output=saida)
            except Exception:
                pass
        try:
            geracao.end()
        except TypeError:
            geracao.end(output=saida)
        cliente.flush()
    except Exception:
        return


def _contagens_do_pedido(messages):
    """(n_mensagens, chars_do_prompt) sem guardar nem expor o conteudo."""
    try:
        itens = list(messages or [])
    except TypeError:
        return 0, 0
    chars = sum(len(str(m.get("content", "")))
                for m in itens if isinstance(m, dict))
    return len(itens), chars


def chamar_json(client, *, model, messages, temperature, max_tokens, timeout,
                budget=None, retry_json_fallback=True, provider=None):
    """Contrato legado sobre o executor unico: {"response": ...} ou {"erro": ...}.

    Aceita o cliente nativo (`LLMClient`) ou a fachada SDK-shaped
    (`CompatClient`). Nao tem laco proprio: orcamento, retentativa, 429 por
    escopo, reparo de JSON e fallback local vem de `execute`. A telemetria
    Langfuse (apenas contagens, sem conteudo) e registrada aqui, uma unica
    vez por chamada.
    """
    inicio = time.monotonic()
    n_mensagens, prompt_chars = _contagens_do_pedido(messages)
    caixa = {}
    nome_provedor = provider or getattr(client, "provider", "llm")
    provedor_label = nome_provedor or "llm"

    def attempt(payload):
        if client is None:
            raise ProviderUnavailable("cliente ausente", kind="config")
        if isinstance(client, LLMClient):
            # Cliente nativo: exatamente uma tentativa pelo transporte unico;
            # orcamento/retentativa/fallback continuam no `execute` abaixo.
            # Mesmo contrato legado: teto ausente/zero vira o padrao.
            corpo = dict(payload)
            corpo["max_tokens"] = corpo.get("max_tokens") or DEFAULT_MAX_TOKENS
            client._validated(nome_provedor, corpo["max_tokens"])
            data = client._attempt_for(nome_provedor, timeout)(corpo)
            caixa["resposta"] = _ResponseShim(data)
            return data
        kwargs = {
            "model": payload.get("model"),
            "messages": payload["messages"],
            "temperature": payload.get("temperature"),
            "max_tokens": payload.get("max_tokens"),
            "timeout": timeout,
        }
        if "response_format" in payload:
            kwargs["response_format"] = payload["response_format"]
        resposta = client.chat.completions.create(**kwargs)
        caixa["resposta"] = resposta
        return _sdk_response_to_dict(resposta)

    def fallback():
        from mkt_flow_p0 import opencode_fallback as oc
        if not oc.fallback_ativo():
            raise ProviderUnavailable(
                "fallback local desativado (CONEXO_OPENCODE_FALLBACK)",
                kind="config")
        resposta = oc.chamar_via_opencode(
            messages=messages, max_tokens=max_tokens,
            timeout=max(600, int(timeout or 0)), budget=budget)
        if "response" not in resposta:
            raise ProviderUnavailable(
                resposta.get("erro") or "Fallback local indisponivel",
                kind=_kind_for_code(resposta.get("error_code")),
                error_code=resposta.get("error_code"))
        return _sdk_response_to_dict(resposta["response"])

    request = LLMRequest(
        messages=messages, provider=nome_provedor,
        model=model, max_tokens=max_tokens, temperature=temperature,
        response_json=True, timeout=timeout, attempts=3,
        retry_json_fallback=retry_json_fallback,
        fallback_allowed=True, fallback_provider=LOCAL_PROVIDER,
        enforce_finish_reason=False, budget=budget,
    )
    try:
        resultado = execute(request, attempt, provider_label=request.provider,
                            fallback=fallback)
    except ProviderUnavailable as exc:
        _registrar_langfuse(
            modelo=model, provedor=provedor_label, n_mensagens=n_mensagens,
            prompt_chars=prompt_chars,
            latencia_ms=int((time.monotonic() - inicio) * 1000),
            erro=exc.error_code or "PROVIDER_EXCEPTION")
        return {
            "erro": str(exc),
            "error_code": exc.error_code or "PROVIDER_EXCEPTION",
            "limit_scope": exc.scope,
            "retry_after_seconds": exc.retry_after,
        }
    saida = {"response": caixa.get("resposta") if not resultado.fallback else _ResponseShim({
        "choices": [{"message": {"content": resultado.content},
                     "finish_reason": resultado.finish_reason}],
        "usage": {"prompt_tokens": resultado.prompt_tokens,
                  "completion_tokens": resultado.completion_tokens},
        "model": resultado.model,
    })}
    if resultado.fallback:
        saida["fallback"] = resultado.fallback
    _registrar_langfuse(
        modelo=resultado.model or model, provedor=resultado.provider,
        n_mensagens=n_mensagens, prompt_chars=prompt_chars,
        tokens_entrada=resultado.prompt_tokens,
        tokens_saida=resultado.completion_tokens,
        latencia_ms=int((time.monotonic() - inicio) * 1000),
        custo_usd=resultado.cost_usd)
    return saida
