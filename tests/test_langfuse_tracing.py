"""Fase 3: telemetria Langfuse opcional — sem chaves, silêncio; com cliente, só contagens.

A telemetria vive no executor único (`llm_client`); a fachada `provider_budget`
apenas reexporta. Por isso o estado do cliente Langfuse é patchado no
`llm_client`, que é o mesmo objeto chamado pelos dois caminhos.
"""
from types import SimpleNamespace

from mkt_flow_p0 import llm_client, provider_budget


class _Gen:
    def __init__(self, registro):
        self.registro = registro

    def end(self, output=None):
        self.registro["end"] = output


class _FakeLangfuse:
    def __init__(self):
        self.chamadas = []
        self.flushes = 0

    def start_observation(self, **kwargs):
        self.chamadas.append(kwargs)
        return _Gen(kwargs)

    def flush(self):
        self.flushes += 1


class _FakeLangfuseQuebrado:
    def start_observation(self, **kwargs):
        raise RuntimeError("langfuse fora do ar")


def _preparar_langfuse(monkeypatch, cliente):
    monkeypatch.setattr(llm_client, "_LANGFUSE_CLIENT", cliente)
    monkeypatch.setattr(llm_client, "_LANGFUSE_TENTADO", True)


def _cliente_sdk(create):
    return SimpleNamespace(
        provider="groq",
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def _resposta(conteudo="Texto gerado.", prompt=10, completion=5):
    return SimpleNamespace(
        model="modelo-real",
        choices=[SimpleNamespace(
            message=SimpleNamespace(content=conteudo), finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion))


def test_sem_chaves_nao_registra_nem_quebra(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    _preparar_langfuse(monkeypatch, None)
    provider_budget._registrar_langfuse(modelo="m", n_mensagens=2, prompt_chars=10)


def test_registra_apenas_contagens(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-teste")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-teste")
    fake = _FakeLangfuse()
    _preparar_langfuse(monkeypatch, fake)
    provider_budget._registrar_langfuse(
        modelo="modelo-x", n_mensagens=2, prompt_chars=1234,
        tokens_entrada=500, tokens_saida=300, latencia_ms=42, provedor="groq")
    assert len(fake.chamadas) == 1
    chamada = fake.chamadas[0]
    assert chamada["model"] == "modelo-x"
    assert chamada["usage_details"] == {"input": 500, "output": 300}
    assert chamada["as_type"] == "generation"
    assert chamada["metadata"] == {"provedor": "groq", "erro": ""}
    assert fake.chamadas[0]["input"] == {"mensagens": 2, "prompt_chars": 1234}
    assert "cost_details" not in chamada  # custo só quando disponível
    assert fake.flushes == 1


def test_registra_custo_apenas_quando_disponivel(monkeypatch):
    fake = _FakeLangfuse()
    _preparar_langfuse(monkeypatch, fake)
    provider_budget._registrar_langfuse(modelo="m", custo_usd=0.0012)
    provider_budget._registrar_langfuse(modelo="m", custo_usd=None)
    assert fake.chamadas[0]["cost_details"] == {"total": 0.0012}
    assert "cost_details" not in fake.chamadas[1]


def test_fachada_reexporta_o_mesmo_executor():
    # Registro único: a fachada é o próprio executor, não um segundo caminho.
    assert provider_budget.chamar_json is llm_client.chamar_json
    assert provider_budget._registrar_langfuse is llm_client._registrar_langfuse


def test_chamar_json_pela_fachada_registra_um_unico_evento(monkeypatch):
    fake = _FakeLangfuse()
    _preparar_langfuse(monkeypatch, fake)
    cliente = _cliente_sdk(lambda **kwargs: _resposta())

    resultado = provider_budget.chamar_json(
        cliente, model="modelo-x",
        messages=[{"role": "user", "content": "conteudo do prompt"}],
        temperature=0, max_tokens=50, timeout=5)

    assert "response" in resultado
    assert len(fake.chamadas) == 1  # nem dois eventos, nem dois caminhos
    chamada = fake.chamadas[0]
    assert chamada["model"] == "modelo-real"  # modelo real informado pelo provedor
    assert chamada["usage_details"] == {"input": 10, "output": 5}
    assert chamada["metadata"] == {"provedor": "groq", "erro": ""}
    # Nenhum prompt ou corpo de resposta foi enviado.
    assert "conteudo do prompt" not in repr(fake.chamadas)
    assert "Texto gerado." not in repr(fake.chamadas)


def test_chamar_json_direto_tambem_registra_um_unico_evento(monkeypatch):
    fake = _FakeLangfuse()
    _preparar_langfuse(monkeypatch, fake)
    cliente = _cliente_sdk(lambda **kwargs: _resposta())

    llm_client.chamar_json(
        cliente, model="modelo-x",
        messages=[{"role": "user", "content": "x"}],
        temperature=0, max_tokens=50, timeout=5)

    assert len(fake.chamadas) == 1


def test_erro_do_provedor_registra_um_evento_sem_conteudo(monkeypatch):
    fake = _FakeLangfuse()
    _preparar_langfuse(monkeypatch, fake)

    class ErroLimite(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "1"})

    def create(**kwargs):
        raise ErroLimite("429 SEGREDO_PROVEDOR")

    resultado = llm_client.chamar_json(
        _cliente_sdk(create), model="modelo-x",
        messages=[{"role": "user", "content": "x"}],
        temperature=0, max_tokens=50, timeout=5,
        budget=llm_client.ProviderBudget(sleep=lambda _s: None))

    assert resultado["error_code"] == "PROVIDER_RATE_LIMIT"
    assert len(fake.chamadas) == 1
    assert fake.chamadas[0]["level"] == "ERROR"
    assert fake.chamadas[0]["metadata"]["erro"] == "PROVIDER_RATE_LIMIT"
    assert "SEGREDO_PROVEDOR" not in repr(fake.chamadas)


def test_falha_da_telemetria_nao_quebra_a_geracao(monkeypatch):
    _preparar_langfuse(monkeypatch, _FakeLangfuseQuebrado())
    cliente = _cliente_sdk(lambda **kwargs: _resposta())

    resultado = llm_client.chamar_json(
        cliente, model="modelo-x",
        messages=[{"role": "user", "content": "x"}],
        temperature=0, max_tokens=50, timeout=5)

    assert "response" in resultado
