"""Contrato unico das chamadas de modelo do MKT-RSS.

Um pedido (`LLMRequest`) descreve tudo o que muda entre chamadores:
provedor, modelo, mensagens, teto de tokens, temperatura, JSON forcado,
timeout, orcamento, tentativas, fallback e metadados. Um resultado
(`LLMResult`) descreve o que voltou: conteudo, provedor e modelo reais,
tokens, custo (quando houver tabela), tentativas e erro sanitizado.

Regras:
- nada aqui faz I/O: contrato puro, importavel por qualquer camada;
- erro do provedor e sempre `ProviderUnavailable` com `kind`, `status` e
  diagnostico sanitizado (nunca corpo de resposta, prompt ou segredo);
- `attempts` e uma lista de dicts serializaveis para o manifesto.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ERROR_KINDS = frozenset(
    {"config", "invalid_request", "rate_limited", "transient", "invalid_response"}
)
# Trocar de provedor so ajuda quando o erro e de cota/transporte/configuracao.
# Pedido quebrado (invalid_request) ou resposta ilegivel (invalid_response)
# seriam reenviados iguais e cobrados de novo.
FALLBACK_KINDS = frozenset({"rate_limited", "transient", "config"})

DEFAULT_MAX_TOKENS = 4000
MAX_MAX_TOKENS = 16000


class ProviderUnavailable(RuntimeError):
    """Provedor indisponivel ou erro de chamada: pendencias, nunca PASS.

    kind: config | invalid_request | rate_limited | transient | invalid_response.
    status: codigo HTTP quando houver.
    scope: escopo do limite (tokens/requests por minuto/dia) quando conhecido.
    retry_after: segundos informados pelo provedor, para diagnostico.
    original: excecao de transporte original (nunca serializada ao usuario).
    """

    def __init__(self, message, kind="transient", status=None, *,
                 scope=None, retry_after=None, original=None,
                 error_code=None, attempts=None):
        if kind not in ERROR_KINDS:
            raise ValueError(f"kind invalido: {kind}")
        self.kind = kind
        self.status = status
        self.scope = scope
        self.retry_after = retry_after
        self.original = original
        self.error_code = error_code
        self.attempts = list(attempts or [])
        super().__init__(message)


@dataclass
class LLMRequest:
    """Pedido normalizado. Sem segredo: a chave vive so no ambiente."""

    messages: list
    provider: str | None = None
    model: str | None = None
    max_tokens: int = DEFAULT_MAX_TOKENS
    temperature: float = 0.4
    response_json: bool = False
    timeout: int = 120
    attempts: int = 1              # tentativas totais no mesmo provedor
    retry_json_fallback: bool = True
    fallback_allowed: bool = False
    fallback_provider: str | None = "opencode"
    enforce_finish_reason: bool = True
    budget: object | None = None   # ProviderBudget; None desliga a janela TPM
    metadata: dict = field(default_factory=dict)


@dataclass
class LLMResult:
    """Resultado normalizado de uma chamada bem-sucedida."""

    content: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float | None = None
    finish_reason: str | None = None
    prompt_sha256: str = ""
    # [{provider, result, kind?, status?, scope?}] por tentativa.
    attempts: list = field(default_factory=list)
    fallback: str | None = None
    metadata: dict = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens
