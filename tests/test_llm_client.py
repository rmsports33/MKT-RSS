import pytest

from mkt_flow_p0.llm_client import (
    LLMClient,
    ProviderUnavailable,
    _NoRedirectHandler,
    _http_transport,
)

MESSAGES = [{"role": "user", "content": "Escreva um paragrafo."}]


def fake_transport_factory(calls, fail_providers=(), kind="transient", status=None,
                           finish_reason="stop"):
    def transport(url, payload, headers, timeout):
        calls.append((url, payload, headers))
        if any(name in url for name in fail_providers):
            raise ProviderUnavailable("falha simulada", kind=kind, status=status)
        return {
            "model": payload["model"],
            "choices": [{"message": {"content": "Texto gerado."},
                         "finish_reason": finish_reason}],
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
    assert result.attempts == [{"provider": "openrouter", "result": "success"}]
    url, payload, headers = calls[0]
    assert url == "https://openrouter.ai/api/v1/chat/completions"
    assert payload["model"] == "vendor/modelo"
    assert payload["max_tokens"] == 4000  # teto padrao obrigatorio
    assert headers["Authorization"] == "Bearer chave-teste"


def test_sem_chave_falha_fechado_config():
    client = LLMClient(transport=fake_transport_factory([]), environ={})
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("deepseek", MESSAGES)
    assert exc.value.kind == "config"


def test_provedor_desconhecido_falha_fechado():
    client = LLMClient(transport=fake_transport_factory([]), environ={})
    with pytest.raises(ProviderUnavailable):
        client.chat("desconhecido", MESSAGES)


def test_available_exige_chave_e_modelo():
    sem_modelo = LLMClient(transport=fake_transport_factory([]),
                           environ={"OPENROUTER_API_KEY": "x"})
    assert sem_modelo.available("openrouter") is False
    com_modelo = LLMClient(
        transport=fake_transport_factory([]),
        environ={"OPENROUTER_API_KEY": "x", "OPENROUTER_MODEL": "vendor/modelo"})
    assert com_modelo.available("openrouter") is True
    assert com_modelo.available("groq") is False  # sem chave
    assert com_modelo.available("desconhecido") is False


def test_openai_usa_max_completion_tokens():
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls),
        environ={"OPENAI_API_KEY": "x", "OPENAI_MODEL": "modelo-teste"})
    client.chat("openai", MESSAGES, max_tokens=100)
    payload = calls[0][1]
    assert payload["max_completion_tokens"] == 100
    assert "max_tokens" not in payload


@pytest.mark.parametrize("max_tokens", [0, -1, 16001, "100", True])
def test_max_tokens_fora_do_teto_rejeita_antes_da_chamada(max_tokens):
    calls = []
    client = LLMClient(transport=fake_transport_factory(calls),
                       environ={"GROQ_API_KEY": "x"})
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("groq", MESSAGES, max_tokens=max_tokens)
    assert exc.value.kind == "invalid_request"
    assert calls == []


def test_base_url_http_rejeita_config():
    providers = {"x": {"base_url": "http://api.example.com/v1",
                       "api_key_env": "X_KEY", "default_model_env": "X_MODEL",
                       "default_model": "m"}}
    client = LLMClient(providers=providers, transport=fake_transport_factory([]),
                       environ={"X_KEY": "segredo"})
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("x", MESSAGES)
    assert exc.value.kind == "config"


def test_redirect_nunca_segue_nem_reenvia_authorization():
    handler = _NoRedirectHandler()
    # redirect_request None => urllib levanta HTTPError 3xx em vez de seguir
    # para a nova origem com os headers originais (Authorization incluso).
    assert handler.redirect_request(
        None, None, 302, "Found", {}, "https://outra-origem.example.com/"
    ) is None


def test_transporte_http_rejeita_redirect_sem_rede(monkeypatch):
    import urllib.error
    import urllib.request

    class FakeOpener:
        def open(self, request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 302, "Found", {}, None)

    monkeypatch.setattr(urllib.request, "build_opener",
                        lambda *handlers: FakeOpener())
    with pytest.raises(ProviderUnavailable) as exc:
        _http_transport("https://api.example.com/chat/completions", {},
                        {"Authorization": "Bearer segredo"}, 5)
    assert exc.value.status == 302


def test_transporte_http_envia_user_agent(monkeypatch):
    import urllib.error
    import urllib.request

    capturado = {}

    class FakeOpener:
        def open(self, request, timeout=None):
            capturado["ua"] = request.headers.get("User-agent")
            raise urllib.error.URLError("sem rede")

    monkeypatch.setattr(urllib.request, "build_opener",
                        lambda *handlers: FakeOpener())
    with pytest.raises(ProviderUnavailable):
        _http_transport("https://api.example.com/chat/completions", {}, {}, 5)
    assert capturado["ua"] == "MKT-RSS/1.0"


@pytest.mark.parametrize("status,kind", [
    (400, "invalid_request"), (404, "invalid_request"),
    (413, "invalid_request"),
    (401, "config"), (403, "config"), (429, "rate_limited"),
    (500, "transient"), (503, "transient"),
])
def test_classificacao_de_erro_http(monkeypatch, status, kind):
    import urllib.error
    import urllib.request

    class FakeOpener:
        def open(self, request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, status, "erro", {}, None)

    monkeypatch.setattr(urllib.request, "build_opener",
                        lambda *handlers: FakeOpener())
    with pytest.raises(ProviderUnavailable) as exc:
        _http_transport("https://api.example.com/chat/completions", {}, {}, 5)
    assert exc.value.kind == kind
    assert exc.value.status == status


def test_finish_reason_length_rejeita():
    client = LLMClient(
        transport=fake_transport_factory([], finish_reason="length"),
        environ={"GROQ_API_KEY": "x"})
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat("groq", MESSAGES)
    assert exc.value.kind == "invalid_response"


def test_fallback_entre_provedores_aprovados():
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls, fail_providers=("groq",)),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    result = client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
    assert result.provider == "deepseek"
    assert result.model == "deepseek-flash"
    assert result.attempts[0] == {"provider": "groq", "result": "error",
                                   "kind": "transient", "status": None}
    assert result.attempts[1] == {"provider": "deepseek", "result": "success"}


@pytest.mark.parametrize("kind,status", [("rate_limited", 429), ("transient", 500)])
def test_fallback_continua_em_429_e_500(kind, status):
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls, fail_providers=("groq",),
                                         kind=kind, status=status),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    result = client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
    assert result.provider == "deepseek"
    assert len(calls) == 2


@pytest.mark.parametrize("kind,status", [("invalid_request", 400),
                                         ("invalid_response", None)])
def test_fallback_para_em_400_e_resposta_invalida(kind, status):
    calls = []
    client = LLMClient(
        transport=fake_transport_factory(calls, fail_providers=("groq",),
                                         kind=kind, status=status),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
    assert exc.value.kind == kind
    assert len(calls) == 1, "nao pode reenviar pedido quebrado a outro provedor"


def test_todos_falham_vira_pendencia_nunca_pass():
    client = LLMClient(
        transport=fake_transport_factory([], fail_providers=("groq", "deepseek")),
        environ={"GROQ_API_KEY": "a", "DEEPSEEK_API_KEY": "b"},
    )
    with pytest.raises(ProviderUnavailable) as exc:
        client.chat_with_fallback(["groq", "deepseek"], MESSAGES)
    assert len(exc.value.attempts) == 2
