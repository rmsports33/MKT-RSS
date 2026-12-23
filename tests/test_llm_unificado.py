"""Comportamentos obrigatorios do adaptador unico (sem rede real)."""
import pytest

from mkt_flow_p0.llm_client import (
    LLMClient,
    ProviderBudget,
    ProviderUnavailable,
    execute,
)
from mkt_flow_p0.llm_contract import LLMRequest

MESSAGES = [{"role": "user", "content": "Escreva um paragrafo."}]


def _ok(content="Texto gerado.", model="modelo-real", prompt=10, completion=5):
    return {
        "model": model,
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": prompt, "completion_tokens": completion},
    }


def _client(transport, environ=None):
    return LLMClient(
        transport=transport,
        environ=environ or {"GROQ_API_KEY": "chave", "GROQ_MODEL": "modelo"})


def test_chave_ausente_falha_fechado_config():
    client = LLMClient(transport=lambda *a: _ok(), environ={})
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("groq", MESSAGES)
    assert exc.value.kind == "config"


def test_429_por_minuto_espera_e_retenta():
    chamadas = []
    esperas = []

    def transport(url, payload, headers, timeout):
        chamadas.append(1)
        if len(chamadas) == 1:
            raise ProviderUnavailable(
                "HTTP 429", kind="rate_limited", status=429,
                scope="tokens_per_minute", retry_after=1)
        return _ok()

    budget = ProviderBudget(sleep=esperas.append)
    result = _client(transport).chat(
        "groq", MESSAGES, budget=budget, attempts=2)
    assert result.content == "Texto gerado."
    assert len(chamadas) == 2
    assert esperas == [1.0]


def test_429_diario_vai_direto_ao_fallback():
    def attempt(payload):
        raise ProviderUnavailable(
            "HTTP 429", kind="rate_limited", status=429,
            scope="tokens_per_day", retry_after=900)

    request = LLMRequest(
        messages=MESSAGES, provider="groq", model="modelo",
        attempts=3, fallback_allowed=True, fallback_provider="opencode")
    result = execute(request, attempt, fallback=lambda: _ok(model="local"))
    assert result.fallback == "opencode"
    assert result.provider == "opencode"
    assert result.model == "local"


@pytest.mark.parametrize("status", [401, 403])
def test_401_403_nao_retenta(status):
    chamadas = []

    def transport(url, payload, headers, timeout):
        chamadas.append(1)
        raise ProviderUnavailable("HTTP %s" % status, kind="config", status=status)

    client = _client(transport)
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("groq", MESSAGES, attempts=3)
    assert exc.value.kind == "config"
    assert len(chamadas) == 1


def test_413_e_invalid_request():
    def transport(url, payload, headers, timeout):
        raise ProviderUnavailable(
            "HTTP 413", kind="invalid_request", status=413)

    with pytest.raises(ProviderUnavailable) as exc:
        _client(transport).chat("groq", MESSAGES)
    assert exc.value.kind == "invalid_request"
    assert exc.value.status == 413


def test_fallback_indisponivel_preserva_erro_original():
    def attempt(payload):
        raise ProviderUnavailable(
            "HTTP 503", kind="transient", status=503)

    def fallback():
        raise ProviderUnavailable("local fora", kind="config")

    request = LLMRequest(
        messages=MESSAGES, provider="groq", model="modelo",
        fallback_allowed=True, fallback_provider="opencode")
    with pytest.raises(ProviderUnavailable) as exc:
        execute(request, attempt, fallback=fallback)
    assert exc.value.kind == "transient"
    assert exc.value.status == 503


def test_orcamento_esgotado_espera_e_nao_estoura():
    tempo = [0.0]
    esperas = []
    budget = ProviderBudget(
        sleep=lambda s: (esperas.append(s), tempo.__setitem__(0, tempo[0] + s)),
        clock=lambda: tempo[0], limite_tpm=100)
    budget.registrar(tokens=80)

    def transport(url, payload, headers, timeout):
        return _ok(prompt=10, completion=5)

    result = _client(transport).chat("groq", MESSAGES, budget=budget)
    assert esperas == [60.0]
    assert budget.status()["tokens_na_janela"] == 15
    assert result.total_tokens == 15


def test_sucesso_registra_provedor_modelo_tokens_e_custo():
    def transport(url, payload, headers, timeout):
        return _ok(model="modelo-real", prompt=10, completion=5)

    result = _client(transport).chat("groq", MESSAGES)
    assert result.provider == "groq"
    assert result.model == "modelo-real"
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 5
    assert result.total_tokens == 15
    assert result.cost_usd is None  # sem tabela de preco no adaptador
    assert result.prompt_sha256
    assert result.attempts == [{"provider": "groq", "result": "success"}]


def test_chamar_json_aceita_cliente_nativo_sem_fachada():
    from mkt_flow_p0.llm_client import chamar_json

    chamadas = []

    def transport(url, payload, headers, timeout):
        chamadas.append(payload)
        return _ok()

    resultado = chamar_json(
        _client(transport), model="modelo", messages=MESSAGES,
        temperature=0.2, max_tokens=100, timeout=5,
        budget=ProviderBudget(sleep=lambda s: None), provider="groq")
    assert "response" in resultado
    assert resultado["response"].choices[0].message.content == "Texto gerado."
    assert chamadas[0]["temperature"] == 0.2
    assert chamadas[0]["max_tokens"] == 100
    assert chamadas[0]["response_format"] == {"type": "json_object"}
