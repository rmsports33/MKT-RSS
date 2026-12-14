"""Fase 3: telemetria Langfuse opcional — sem chaves, silêncio; com cliente, só contagens."""
from mkt_flow_p0 import provider_budget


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


def test_sem_chaves_nao_registra_nem_quebra(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.setattr(provider_budget, "_LANGFUSE_CLIENT", None)
    monkeypatch.setattr(provider_budget, "_LANGFUSE_TENTADO", True)
    provider_budget._registrar_langfuse(modelo="m", n_mensagens=2, prompt_chars=10)


def test_registra_apenas_contagens(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-teste")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-teste")
    fake = _FakeLangfuse()
    monkeypatch.setattr(provider_budget, "_LANGFUSE_CLIENT", fake)
    monkeypatch.setattr(provider_budget, "_LANGFUSE_TENTADO", True)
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
    assert fake.flushes == 1
