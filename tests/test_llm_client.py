import pytest

from mkt_flow_p0.llm_client import LLMClient, ProviderUnavailable

MESSAGES = [{"role": "user", "content": "Escreva um paragrafo."}]


def fake_transport_factory(calls, fail_providers=()):
    def transport(url, payload, headers, timeout):
        calls.append((url, payload, headers))
        if any(name in url for name in fail_providers):
            raise ProviderUnavailable("falha simulada")
        return {
            "model": payload["model"],
            "choices": [{"message": {"content": "Texto gerado."}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }
    return transport


def test_openrouter_usa_endpoint_e_chave_do_ambiente():
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls),
        environ={"OPENROUTER_API_KEY": "chave-teste", "OPENROUTER_MODEL": "vendor/modelo"},
    )
    result = client.chat("openrouter", MESSAGES)
    assert result.content == "Texto gerado."
    assert result.total_tokens == 15
    assert result.prompt_sha256
    url, payload, headers = calls[0]
    assert url == "https://openrouter.ai/api/v1/chat/completions"
    assert payload["model"] == "vendor/modelo"
    assert headers["Authorization"] == "Bearer chave-teste"


def test_sem_chave_falha_fechado():
    client = LLMClient(transport=fake_transport_factory([]), environ={})
    with pytest.raises(ProviderUnavailable):
        client.chat("deepseek", MESSAGES)


def test_provedor_desconhecido_falha_fechado():
    client = LLMClient(transport=fake_transport_factory([]), environ={})
    with pytest.raises(ProviderUnavailable):
        client.chat("desconhecido", MESSAGES)


def test_fallback_entre_provedores_aprovados():
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls, fail_providers=("groq",)),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    result = client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
    assert result.provider == "deepseek"
    assert result.attempts == ["groq", "deepseek"]
    assert result.model == "deepseek-flash"


def test_todos_falham_vira_pendencia_nunca_pass():
    client = LLMClient(
        transport=fake_transport_factory([], fail_providers=("groq", "deepseek")),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    with pytest.raises(ProviderUnavailable):
        client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
