"""Adaptador unico de provedores de modelo (Plano A multi-IA).

Groq, OpenRouter, DeepSeek e OpenAI expoem API compativel com
`/chat/completions`: muda base_url, chave e nome do modelo. Este modulo
concentra essa chamada para o motor aplicar DNA editorial e validadores por
cima, registrando provedor, modelo, tokens e hash do prompt em cada geracao.

Honesto sobre o que ainda NAO existe: custo estimado, orcamento e ledger de
consumo sao PLANEJADOS (Fase 2), nao implementados aqui.

Regras:
- chave so de variavel de ambiente, nunca do pacote nem do repositorio;
- base_url obrigatoriamente HTTPS; redirect 3xx e rejeitado (nunca reenviar
  Authorization para outra origem);
- provedor sem chave/modelo falha fechado (ProviderUnavailable kind=config);
- erro classificado por kind; fallback so em rate_limited/transient/config,
  nunca em invalid_request/invalid_response;
- max_tokens com teto obrigatorio; finish_reason != "stop" e falha;
- transporte injetavel para testes sem rede (fake transport).
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass, field

DEFAULT_MAX_TOKENS = 4000
MAX_MAX_TOKENS = 16000
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
ERROR_KINDS = frozenset(
    {"config", "invalid_request", "rate_limited", "transient", "invalid_response"}
)
FALLBACK_KINDS = frozenset({"rate_limited", "transient", "config"})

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
}


class ProviderUnavailable(RuntimeError):
    """Provedor indisponivel ou erro de chamada: pendencia, nunca PASS.

    kind: config | invalid_request | rate_limited | transient | invalid_response.
    status: codigo HTTP quando houver.
    """

    def __init__(self, message, kind="transient", status=None):
        if kind not in ERROR_KINDS:
            raise ValueError(f"kind invalido: {kind}")
        self.kind = kind
        self.status = status
        super().__init__(message)


@dataclass
class LLMResult:
    provider: str
    model: str
    content: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    prompt_sha256: str = ""
    # Lista de dicts {provider, result, kind?, status?} por tentativa.
    attempts: list = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def _prompt_hash(messages) -> str:
    canonical = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Nunca seguir redirect: Authorization nao sai da origem configurada."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # vira HTTPError com o codigo 3xx


def _http_transport(url, payload, headers, timeout):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        # A Groq recusa com 403 o User-Agent padrao do urllib; identificar o
        # cliente nao muda auth nem corpo, so evita o bloqueio do provedor.
        headers={"Content-Type": "application/json",
                 "User-Agent": "MKT-RSS/1.0", **headers},
        method="POST",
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


class LLMClient:
    """Cliente OpenAI-compativel com registro de provedores e fallback."""

    def __init__(self, providers=None, transport=None, environ=None, timeout=120):
        self._providers = providers or DEFAULT_PROVIDERS
        self._transport = transport or _http_transport
        self._environ = os.environ if environ is None else environ
        self._timeout = timeout

    def _model_for(self, provider, model=None):
        config = self._providers.get(provider)
        if not config:
            return None
        return (
            model
            or self._environ.get(config["default_model_env"])
            or config.get("default_model")
        )

    def available(self, provider: str, model=None) -> bool:
        """Disponivel so com chave E modelo resolvivel."""
        config = self._providers.get(provider) if isinstance(provider, str) else None
        if not config:
            return False
        return bool(self._environ.get(config["api_key_env"])) and bool(
            self._model_for(provider, model)
        )

    def chat(self, provider, messages, model=None, temperature=0.4,
             max_tokens=None, response_json=False) -> LLMResult:
        if not isinstance(provider, str) or provider not in self._providers:
            raise ProviderUnavailable(
                f"provedor desconhecido: {provider}", kind="config"
            )
        config = self._providers[provider]
        if not str(config.get("base_url", "")).startswith("https://"):
            raise ProviderUnavailable(
                f"base_url de {provider} deve ser HTTPS", kind="config"
            )
        if max_tokens is None:
            max_tokens = DEFAULT_MAX_TOKENS
        if (
            isinstance(max_tokens, bool)
            or not isinstance(max_tokens, int)
            or max_tokens <= 0
            or max_tokens > MAX_MAX_TOKENS
        ):
            raise ProviderUnavailable(
                f"max_tokens deve ser inteiro entre 1 e {MAX_MAX_TOKENS}",
                kind="invalid_request",
            )
        api_key = self._environ.get(config["api_key_env"])
        if not api_key:
            raise ProviderUnavailable(
                f"{config['api_key_env']} ausente: provedor {provider} indisponivel",
                kind="config",
            )
        resolved_model = self._model_for(provider, model)
        if not resolved_model:
            raise ProviderUnavailable(
                f"modelo nao definido para {provider}: informe model ou "
                f"{config['default_model_env']}",
                kind="config",
            )
        token_parameter = config.get("token_limit_parameter", "max_tokens")
        payload = {
            "model": resolved_model,
            "messages": messages,
            "temperature": temperature,
            token_parameter: max_tokens,
        }
        if response_json:
            payload["response_format"] = {"type": "json_object"}
        url = config["base_url"].rstrip("/") + "/chat/completions"
        data = self._transport(
            url, payload, {"Authorization": f"Bearer {api_key}"}, self._timeout
        )
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderUnavailable(
                f"resposta inesperada de {provider}", kind="invalid_response"
            ) from None
        finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        if finish_reason is not None and finish_reason != "stop":
            raise ProviderUnavailable(
                f"resposta de {provider} encerrada com finish_reason={finish_reason}",
                kind="invalid_response",
            )
        if not isinstance(content, str) or not content.strip():
            raise ProviderUnavailable(
                f"resposta vazia de {provider}", kind="invalid_response"
            )
        usage = data.get("usage") or {}

        def _tokens(field_name):
            value = usage.get(field_name) if isinstance(usage, dict) else None
            return value if isinstance(value, int) and value >= 0 else 0

        return LLMResult(
            provider=provider,
            model=data.get("model") or resolved_model,
            content=content,
            prompt_tokens=_tokens("prompt_tokens"),
            completion_tokens=_tokens("completion_tokens"),
            prompt_sha256=_prompt_hash(messages),
            attempts=[{"provider": provider, "result": "success"}],
        )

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
                attempts.append(
                    {
                        "provider": provider,
                        "result": "error",
                        "kind": exc.kind,
                        "status": exc.status,
                    }
                )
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
