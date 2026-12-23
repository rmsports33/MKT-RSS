"""Fachada do orcamento, resiliencia e telemetria das chamadas ao provedor de IA.

Toda a implementacao vive em `mkt_flow_p0.llm_client` (executor unico):
orcamento TPM, retentativa/429/fallback e a telemetria Langfuse best-effort,
registrada uma unica vez por chamada e sem conteudo. Este modulo mantem
apenas os nomes publicos que consumidores e testes ja importavam; nao ha
laco nem telemetria duplicados aqui.

Regras:
- nunca registra corpo de resposta, prompt ou segredo;
- falha de provedor preserva o insumo e vira pendencia, nunca PASS;
- espera e limitada (maximo 65 s) e injetavel em testes.
"""
from __future__ import annotations

# Compatibilidade: testes e consumidores antigos patcham
# `provider_budget.time.sleep`; o modulo `time` e o mesmo usado pelo executor.
import time  # noqa: F401

# Fachada: uma unica implementacao em llm_client (sem laco/telemetria duplicados).
from mkt_flow_p0.llm_client import (  # noqa: F401  (nomes publicos)
    BUDGET,
    ESCOPAS,
    MODELOS_FALLBACK,
    ProviderBudget,
    _get_langfuse,
    _registrar_langfuse,
    chamar_json,
    codigo_do_erro,
    escopo_do_limite,
    estimar_tokens,
    modelo_disponivel,
    retry_after_exportado,
    retry_after_segundos,
)

LIMITE_TPM_PADRAO = 8000
FATOR_SEGURANCA = 0.85
JANELA_SEGUNDOS = 60
MAX_ESPERA_SEGUNDOS = 65
