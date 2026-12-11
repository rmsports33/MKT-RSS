"""Orçamento e resiliência das chamadas ao provedor de IA.

Motivo (26/11/2026): o plano gratuito do Groq permite 8.000 tokens por minuto.
A cadeia editorial faz redator + revisor em segundos e estourava esse teto,
gerando 429 mesmo sem uso anormal. Este módulo espaça as chamadas, reconhece
modelos retirados do catálogo e remove o `response_format` quando o modelo
selecionado não aceita JSON forçado.

Regras:
- nunca registra corpo de resposta, prompt ou segredo;
- falha de provedor preserva o insumo e vira pendência, nunca PASS;
- espera é limitada (máximo 65 s) e injetável em testes.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
import time

logger = logging.getLogger("mkt_flow_p0.provider_budget")

LIMITE_TPM_PADRAO = 8000
FATOR_SEGURANCA = 0.85
JANELA_SEGUNDOS = 60
MAX_ESPERA_SEGUNDOS = 65
MODELOS_FALLBACK = ("qwen/qwen3.8-27b", "openai/gpt-oss-20b")
ESCOPAS = (
    ("tokens_per_day", "tokens per day"),
    ("requests_per_day", "requests per day"),
    ("tokens_per_minute", "tokens per minute"),
    ("requests_per_minute", "requests per minute"),
)


_LANGFUSE_CLIENT = None
_LANGFUSE_TENTADO = False


def _get_langfuse():
    """Cliente Langfuse opcional; None quando não configurado/instalado."""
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


def _registrar_langfuse(*, modelo, n_mensagens=0, prompt_chars=0,
                        tokens_entrada=0, tokens_saida=0, latencia_ms=0,
                        provedor="groq", erro=None):
    """Telemetria best-effort: nunca quebra a geração, nunca envia conteúdo.

    Registra apenas contagens (mensagens, caracteres, tokens, latência) e
    códigos de erro — nenhum prompt ou resposta sai do processo.
    """
    cliente = _get_langfuse()
    if cliente is None:
        return
    try:
        entrada = {"mensagens": int(n_mensagens or 0),
                   "prompt_chars": int(prompt_chars or 0)}
        metadata = {"provedor": provedor, "erro": erro or ""}
        nivel = "ERROR" if erro else "DEFAULT"
        if hasattr(cliente, "start_observation"):
            geracao = cliente.start_observation(
                name="chamar_json", as_type="generation",
                model=str(modelo or ""), input=entrada,
                usage_details={"input": int(tokens_entrada or 0),
                               "output": int(tokens_saida or 0)},
                metadata=metadata, level=nivel,
            )
        else:
            geracao = cliente.start_generation(
                name="chamar_json", model=str(modelo or ""), input=entrada,
                usage={"input": int(tokens_entrada or 0),
                       "output": int(tokens_saida or 0), "unit": "TOKENS"},
                metadata=metadata, level=nivel,
            )
        saida = {"tokens_total": int(tokens_entrada or 0) + int(tokens_saida or 0),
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


class ProviderBudget:
    """Janela deslizante simples, com relógio e espera injetáveis."""

    def __init__(self, *, sleep=None, clock=None, limite_tpm=LIMITE_TPM_PADRAO):
        self._sleep = sleep or time.sleep
        self._clock = clock or time.monotonic
        self._limite = max(1, int(int(limite_tpm) * FATOR_SEGURANCA))
        self._inicio = None
        self._usados = 0
        self.espera_total = 0.0
        self.ultimo_escopo = None
        self.modelo = None
        # O BUDGET é compartilhado por todo o processo; sem o lock, duas
        # gerações concorrentes corrompem a contagem da janela.
        self._lock = threading.Lock()

    def _renovar(self, agora):
        if self._inicio is None or agora - self._inicio >= JANELA_SEGUNDOS:
            self._inicio, self._usados = agora, 0

    def esperar(self, necessarios=0):
        with self._lock:
            agora = self._clock()
            self._renovar(agora)
            if self._usados + max(0, int(necessarios or 0)) <= self._limite:
                return 0.0
            restante = max(0.0, JANELA_SEGUNDOS - (agora - self._inicio))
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
            if escopo in ("tokens_per_minute", "requests_per_minute") and retry_after is not None:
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
    """Aproximação conservadora em chars/4, sem medir prompt real."""
    try:
        corpo = json.dumps(mensagens, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        corpo = str(mensagens)
    return len(corpo) // 4 + max(0, int(max_tokens or 0))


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
    """Tempo que este processo pode esperar (limite de segurança)."""
    valor = _valor_retry_after(exc)
    return math.ceil(valor) if valor is not None and valor <= MAX_ESPERA_SEGUNDOS else None


def retry_after_exportado(exc):
    """Tempo informado pelo provedor, para diagnóstico; não autoriza espera longa."""
    valor = _valor_retry_after(exc)
    return math.ceil(valor) if valor is not None else None


def codigo_do_erro(exc):
    status = getattr(exc, "status_code", None)
    if status in (401, 403):
        return "PROVIDER_AUTH"
    if status == 429 or "429" in str(exc):
        return "PROVIDER_RATE_LIMIT"
    if status in (400, 404, 422):
        return "PROVIDER_REQUEST"
    if isinstance(exc, TimeoutError) or type(exc).__name__ in {
            "APITimeoutError", "ReadTimeout", "ConnectTimeout", "TimeoutException"}:
        return "PROVIDER_TIMEOUT"
    return "PROVIDER_EXCEPTION"


def modelo_disponivel(client, preferido=None):
    """Usa o modelo pedido se existir; senão escolhe um livre atual."""
    preferido = (preferido or os.getenv("GROQ_MODEL", "") or "").strip()
    try:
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


def _resolucao_429(escopo, exc, *, messages, max_tokens, timeout, budget,
                   permitir_fallback=True):
    """Cota esgotada -> fallback OpenCode se ativo; senao erro sanitizado.

    Diaria (TPD/RPD): espera local nao resolve, fallback direto. Por minuto
    (TPM/RPM): o chamador so invoca aqui apos a retentativa falhar, pois
    esperar costuma resolver sem gastar cota de outro provedor.
    """
    if permitir_fallback:
        try:
            from mkt_flow_p0.opencode_fallback import (
                fallback_ativo, chamar_via_opencode)
            if fallback_ativo():
                # O timeout da Groq (curto) nao vale para o CLI fallback;
                # geracao local pode levar mais tempo sem estourar 60s.
                alternativa = chamar_via_opencode(
                    messages=messages, max_tokens=max_tokens,
                    timeout=max(600, int(timeout or 0)), budget=budget)
                if "response" in alternativa:
                    alternativa["fallback"] = "opencode"
                    return alternativa
                logger.info("Fallback OpenCode nao respondeu: %s",
                            alternativa.get("error_code", "desconhecido"))
        except Exception as exc_fallback:
            # fallback nunca mascara o erro original, mas o motivo sanitizado
            # fica registrado para diagnostico.
            logger.warning("Fallback OpenCode indisponivel: %s",
                           type(exc_fallback).__name__)
    return {"erro": "Limite Groq atingido (429); preservar insumos e respeitar a quota gratuita.",
            "error_code": "PROVIDER_RATE_LIMIT", "limit_scope": escopo,
            "retry_after_seconds": retry_after_exportado(exc)}


def _fallback_opencode(messages, max_tokens, timeout):
    """Tenta o fallback OpenCode se ativo; retorna {"response", ...} ou None."""
    try:
        from mkt_flow_p0.opencode_fallback import fallback_ativo, chamar_via_opencode
        if not fallback_ativo():
            return None
        # O timeout da Groq (curto) nao vale para o CLI fallback; geracao
        # local pode levar mais tempo sem estourar 60s.
        alternativa = chamar_via_opencode(
            messages=messages, max_tokens=max_tokens,
            timeout=max(600, int(timeout or 0)))
        if "response" in alternativa:
            alternativa["fallback"] = "opencode"
            return alternativa
        logger.info("Fallback OpenCode nao respondeu: %s",
                    alternativa.get("error_code", "desconhecido"))
    except Exception as exc_fallback:
        # fallback nunca mascara o erro original; motivo sanitizado no log.
        logger.warning("Fallback OpenCode indisponivel: %s",
                       type(exc_fallback).__name__)
    return None


def chamar_json(client, *, model, messages, temperature, max_tokens, timeout,
                budget=None, retry_json_fallback=True):
    """Chamada com orçamento e retry com backoff para rate limit do Groq.

    Retorna {"response": ...} ou {"erro": ...}.

    Resiliencia: falha transitoria da Groq (rate limit, provider_error,
    timeout) re-tenta com backoff exponencial ate MAX_TENTATIVAS_RATE_LIMIT.
    Quando persistente, tenta o fallback OpenCode quando ativo
    (CONEXO_OPENCODE_FALLBACK=1). Auth falha direta: credencial invalida
    e definitiva. Erros sao sempre sanitizados: codigo, escopo e espera,
    sem corpo do provedor.
    """
    budget = budget or BUDGET
    budget.modelo = model
    # Orçamento prévio: garante que ha espaco na janela antes de chamar.
    budget.esperar(estimar_tokens(messages, max_tokens))
    _inicio_lf = time.monotonic()
    _prompt_chars_lf = sum(len(str(m.get("content", ""))) for m in messages if isinstance(m, dict))
    kwargs = {
        "model": model, "messages": messages, "temperature": temperature,
        "max_tokens": max_tokens, "timeout": timeout,
        "response_format": {"type": "json_object"},
    }

    def _sem_response_format():
        kwargs.pop("response_format", None)

    def _erro_groq(codigo, motivo=None):
        return {"erro": motivo or f"Falha Groq: {codigo} (detalhes privados omitidos)",
                "error_code": codigo}

    MAX_TENTATIVAS = 3
    TEMPO_ESPERA_BASE = 5  # segundos

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        try:
            resposta = client.chat.completions.create(**kwargs)
        except Exception as exc:
            codigo = codigo_do_erro(exc)

            # Auth falhada: credencial invalida, nao retenta.
            if codigo == "PROVIDER_AUTH":
                _registrar_langfuse(modelo=model, n_mensagens=len(messages),
                                    prompt_chars=_prompt_chars_lf,
                                    latencia_ms=int((time.monotonic() - _inicio_lf) * 1000),
                                    provedor="groq", erro=codigo)
                return _erro_groq(codigo)

            # Taxa excedida: cota diária não se resolve esperando; por minuto
            # espera com backoff e retenta antes de decidir.
            if codigo == "PROVIDER_RATE_LIMIT":
                escopo = escopo_do_limite(exc)
                if escopo not in ("tokens_per_day", "requests_per_day"):
                    retry_after = retry_after_segundos(exc)
                    espera = retry_after if retry_after else TEMPO_ESPERA_BASE * tentativa
                    espera = min(espera, MAX_ESPERA_SEGUNDOS)
                    logger.warning(
                        "Rate limit Groq (429), tentativa %d/%d, esperando %ds...",
                        tentativa, MAX_TENTATIVAS, espera,
                    )
                    # Uma única espera: no escopo por minuto o próprio budget
                    # dorme e renova a janela; nos demais dormimos aqui.
                    if escopo in ("tokens_per_minute", "requests_per_minute"):
                        budget.registrar(escopo=escopo, retry_after=espera)
                    else:
                        budget.registrar(escopo=escopo)
                        time.sleep(espera)
                    if tentativa < MAX_TENTATIVAS:
                        continue  # tenta novamente
                # Quotas esgotadas (diária ou após retentativas): fallback
                # OpenCode cobre com provedor de cota separada quando ativo.
                alternativa = _fallback_opencode(messages, max_tokens, timeout)
                if alternativa is not None:
                    _resp_alt = alternativa.get("response") if isinstance(alternativa, dict) else None
                    _uso_alt = getattr(_resp_alt, "usage", None)
                    _registrar_langfuse(modelo=model, n_mensagens=len(messages),
                                        prompt_chars=_prompt_chars_lf,
                                        tokens_entrada=int(getattr(_uso_alt, "prompt_tokens", 0) or 0),
                                        tokens_saida=int(getattr(_uso_alt, "completion_tokens", 0) or 0),
                                        latencia_ms=int((time.monotonic() - _inicio_lf) * 1000),
                                        provedor="opencode")
                    return alternativa
                return {"erro": "Limite Groq atingido (429); quotas esgotadas ou sem espera local útil.",
                        "error_code": codigo, "limit_scope": escopo,
                        "retry_after_seconds": retry_after_exportado(exc)}
            # Erro de requisição (JSON invalido para o modelo): tenta sem
            # response_format uma vez, se permitido. Se o formato já foi
            # removido, não insiste: cai no erro/fallback abaixo.
            if (codigo == "PROVIDER_REQUEST" and retry_json_fallback
                    and "response_format" in kwargs and "json" in str(exc).casefold()):
                _sem_response_format()
                continue
            # Outros erros de requisicao/timeout: tenta fallback ou retorna erro.
            alternativa = _fallback_opencode(messages, max_tokens, timeout)
            if alternativa is not None:
                _resp_alt = alternativa.get("response") if isinstance(alternativa, dict) else None
                _uso_alt = getattr(_resp_alt, "usage", None)
                _registrar_langfuse(modelo=model, n_mensagens=len(messages),
                                    prompt_chars=_prompt_chars_lf,
                                    tokens_entrada=int(getattr(_uso_alt, "prompt_tokens", 0) or 0),
                                    tokens_saida=int(getattr(_uso_alt, "completion_tokens", 0) or 0),
                                    latencia_ms=int((time.monotonic() - _inicio_lf) * 1000),
                                    provedor="opencode")
                return alternativa
            return _erro_groq(codigo)

        # Sucesso: registra tokens consumidos e retorna.
        uso = getattr(resposta, "usage", None)
        tokens_prompt = int(getattr(uso, "prompt_tokens", 0) or 0)
        tokens_completion = int(getattr(uso, "completion_tokens", 0) or 0)
        tokens = tokens_prompt + tokens_completion
        budget.registrar(tokens)
        _registrar_langfuse(modelo=model, n_mensagens=len(messages),
                            prompt_chars=_prompt_chars_lf,
                            tokens_entrada=tokens_prompt,
                            tokens_saida=tokens_completion,
                            latencia_ms=int((time.monotonic() - _inicio_lf) * 1000),
                            provedor="groq")
        return {"response": resposta}

    # Nao deveria chegar aqui, mas por seguranca:
    return _erro_groq("PROVIDER_RATE_LIMIT", "Limite Groq atingido apos todas as tentativas.")
