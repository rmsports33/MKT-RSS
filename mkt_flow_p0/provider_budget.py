"""Orcamento, resiliencia e telemetria das chamadas ao provedor de IA.

Desde a unificacao (23/12/2026) o motor de orcamento/retentativa/429/fallback
vive em `mkt_flow_p0.llm_client`; este modulo mantem:

- os nomes publicos que consumidores e testes ja importavam (fachada fina);
- a telemetria Langfuse best-effort (nunca envia conteudo, nunca quebra).

Regras:
- nunca registra corpo de resposta, prompt ou segredo;
- falha de provedor preserva o insumo e vira pendencia, nunca PASS;
- espera e limitada (maximo 65 s) e injetavel em testes.
"""
from __future__ import annotations

import logging
import os
import time

# Fachada: uma unica implementacao em llm_client (sem laco duplicado).
from mkt_flow_p0.llm_client import (  # noqa: F401  (nomes publicos)
    BUDGET,
    ESCOPAS,
    MODELOS_FALLBACK,
    ProviderBudget,
    chamar_json as _chamar_json_unificado,
    codigo_do_erro,
    escopo_do_limite,
    estimar_tokens,
    modelo_disponivel,
    retry_after_exportado,
    retry_after_segundos,
)

logger = logging.getLogger("mkt_flow_p0.provider_budget")

LIMITE_TPM_PADRAO = 8000
FATOR_SEGURANCA = 0.85
JANELA_SEGUNDOS = 60
MAX_ESPERA_SEGUNDOS = 65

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


def _registrar_langfuse(*, modelo, n_mensagens=0, prompt_chars=0,
                        tokens_entrada=0, tokens_saida=0, latencia_ms=0,
                        provedor="groq", erro=None):
    """Telemetria best-effort: nunca quebra a geracao, nunca envia conteudo.

    Registra apenas contagens (mensagens, caracteres, tokens, latencia) e
    codigos de erro - nenhum prompt ou resposta sai do processo.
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


def chamar_json(client, *, model, messages, temperature, max_tokens, timeout,
                budget=None, retry_json_fallback=True, provider=None):
    """Chamada com orcamento/retentativa/fallback pelo executor unico.

    Mantem o contrato legado ({"response": ...} ou {"erro": ...}) e a
    telemetria; a politica nao e duplicada aqui.
    """
    inicio = time.monotonic()
    prompt_chars = sum(len(str(m.get("content", "")))
                       for m in messages if isinstance(m, dict))
    resultado = _chamar_json_unificado(
        client, model=model, messages=messages, temperature=temperature,
        max_tokens=max_tokens, timeout=timeout, budget=budget,
        retry_json_fallback=retry_json_fallback, provider=provider)
    uso = getattr(resultado.get("response"), "usage", None)
    _registrar_langfuse(
        modelo=model, n_mensagens=len(messages), prompt_chars=prompt_chars,
        tokens_entrada=int(getattr(uso, "prompt_tokens", 0) or 0),
        tokens_saida=int(getattr(uso, "completion_tokens", 0) or 0),
        latencia_ms=int((time.monotonic() - inicio) * 1000),
        provedor="opencode" if resultado.get("fallback") else "groq",
        erro=resultado.get("error_code") if "erro" in resultado else None,
    )
    return resultado
