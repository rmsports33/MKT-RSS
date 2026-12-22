"""Fallback OpenCode: opt-in, fail-closed, sem rede real."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "mkt_flow_p0"))

from mkt_flow_p0 import provider_budget as pb
from mkt_flow_p0 import opencode_fallback as oc


def test_fallback_desligado_por_padrao(monkeypatch):
    monkeypatch.delenv("CONEXO_OPENCODE_FALLBACK", raising=False)
    assert oc.fallback_ativo() is False


def test_fallback_ativo_somente_com_flag(monkeypatch):
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "1")
    assert oc.fallback_ativo() is True
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "0")
    assert oc.fallback_ativo() is False


def test_modelo_padrao_provider_id(monkeypatch):
    monkeypatch.delenv("OPENCODE_FALLBACK_MODEL", raising=False)
    monkeypatch.delenv("CONEXO_OPENCODE_FALLBACK", raising=False)
    provider_id, model_id = oc.modelo_fallback()
    assert provider_id == "nvidia"
    assert model_id == "nvidia/nemotron-3.5-lightning-30b-a3b"
    # Cascata: preferido primeiro, alternativos depois, sem duplicados
    candidatos = oc.modelos_candidatos()
    assert candidatos[0] == (provider_id, model_id)
    refs = [f"{p}/{m}" for p, m in candidatos]
    assert len(refs) == len(set(refs))
    assert "nvidia/z-ai/glm-5.3-flash" in refs
    assert "openrouter/z-ai/glm-5.3:free" in refs
    assert "openrouter/nvidia/nemotron-3.5-super-vl:free" in refs
    # Cascata estatica profunda: descontinuacao de um modelo nao esgota as opcoes.
    assert len(refs) >= 20


def test_descoberta_modelos_novos_automatica(monkeypatch):
    """Modelo novo no catalogo entra sozinho; groq/safety ficam fora."""
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "1")
    oc._DESC_Cache["ts"] = 0.0
    oc._DESC_Cache["refs"] = []
    saida = (
        "nvidia/new-model-x-1\n"
        "groq/openai/gpt-oss-120b\n"
        "nvidia/nvidia/llama-3.1-nemotron-safety-guard-8b-v3\n"
        "openrouter/foo/bar:free\n"
        "nvidia/z-ai/glm-5.3-flash\n"
    )
    monkeypatch.setattr(oc.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=saida, stderr=""))
    refs = oc._descobrir_modelos_livres()
    assert refs == ["nvidia/new-model-x-1", "openrouter/foo/bar:free",
                    "nvidia/z-ai/glm-5.3-flash"]
    # E entra no fim da cascata, sem duplicar os estaticos.
    candidatos = [f"{p}/{m}" for p, m in oc.modelos_candidatos()]
    assert candidatos[-1] == "nvidia/z-ai/glm-5.3-flash" or "nvidia/new-model-x-1" in candidatos
    assert len(candidatos) == len(set(candidatos))
    assert len(candidatos) >= 10
    oc._DESC_Cache["ts"] = 0.0
    oc._DESC_Cache["refs"] = []


def test_descoberta_desligada_sem_fallback(monkeypatch):
    monkeypatch.delenv("CONEXO_OPENCODE_FALLBACK", raising=False)
    oc._DESC_Cache["ts"] = 0.0
    oc._DESC_Cache["refs"] = []
    assert oc._descobrir_modelos_livres() == []


def test_montar_prompt_concatena_roles():
    mensagens = [
        {"role": "system", "content": "Regra A"},
        {"role": "user", "content": "Dados B"},
    ]
    prompt = oc._montar_prompt(mensagens)
    assert "### system" in prompt and "Regra A" in prompt
    assert "### user" in prompt and "Dados B" in prompt


def test_chamar_via_opencode_sucesso(monkeypatch):
    saida = json.dumps({"data": {"text": '{"genre":"noticia"}'}})
    capturado = {}

    def fake_run(cmd, **kwargs):
        capturado["cmd"] = cmd
        return SimpleNamespace(returncode=0, stdout=saida, stderr="")

    monkeypatch.setattr(oc.subprocess, "run", fake_run)
    budget = pb.ProviderBudget(sleep=lambda s: None)
    r = oc.chamar_via_opencode(
        messages=[{"role": "user", "content": "x"}], max_tokens=100, budget=budget)
    assert "response" in r
    assert r["response"].choices[0].message.content == '{"genre":"noticia"}'
    assert r["model"] == "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
    # O body enviado tem prompt e model
    body_idx = capturado["cmd"].index("--data")
    body = json.loads(capturado["cmd"][body_idx + 1])
    assert "x" in body["prompt"]
    assert body["model"]["providerID"] == "nvidia"


def test_chamar_via_opencode_falha_cli(monkeypatch):
    monkeypatch.setattr(oc.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=1, stdout="", stderr="erro interno privado"))
    r = oc.chamar_via_opencode(messages=[{"role": "user", "content": "x"}])
    assert "response" not in r
    assert "erro interno" not in r["erro"]  # sanitizado


def test_chamar_via_opencode_resposta_vazia(monkeypatch):
    monkeypatch.setattr(oc.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=json.dumps({"data": {"text": ""}}), stderr=""))
    r = oc.chamar_via_opencode(messages=[{"role": "user", "content": "x"}])
    assert r["error_code"] == "RESPONSE_INVALID_JSON"


def test_chamar_json_429_diario_usa_fallback(monkeypatch):
    class _Resp:
        def __init__(self):
            self.choices = [SimpleNamespace(message=SimpleNamespace(content="{}"),
                                            finish_reason="stop")]
            self.usage = SimpleNamespace(prompt_tokens=1, completion_tokens=1)

    class _Err(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "30"})

        def __str__(self):
            return "429 tokens per day limit reached"

    def create(**kwargs):
        raise _Err()

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "1")
    import mkt_flow_p0.opencode_fallback as oc_mod
    monkeypatch.setattr(oc_mod, "chamar_via_opencode", lambda **kw: {
        "response": _Resp(), "fallback": "opencode"})
    budget = pb.ProviderBudget(sleep=lambda s: None)
    r = pb.chamar_json(client, model="openai/gpt-oss-120b",
                       messages=[{"role": "user", "content": "x"}],
                       temperature=0, max_tokens=10, timeout=5, budget=budget)
    assert r.get("fallback") == "opencode"
    assert "response" in r


def test_chamar_json_429_minuto_retenta_e_so_entao_usa_fallback(monkeypatch):
    """TPM: primeira falha re-tenta apos a espera; so a segunda vai ao fallback."""
    class _Err(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "5"})

        def __str__(self):
            return "429 tokens per minute limit reached"

    chamadas_fallback = []

    def create(**kwargs):
        raise _Err()

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "1")
    import mkt_flow_p0.opencode_fallback as oc_mod
    monkeypatch.setattr(oc_mod, "chamar_via_opencode",
                        lambda **kw: chamadas_fallback.append(1)
                        or {"erro": "Fallback OpenCode indisponivel.",
                            "error_code": "PROVIDER_TIMEOUT"})
    budget = pb.ProviderBudget(sleep=lambda s: None)
    r = pb.chamar_json(client, model="m", messages=[{"role": "user", "content": "x"}],
                       temperature=0, max_tokens=10, timeout=5, budget=budget)
    # Fallback tentado apos a retentativa; falhando, o erro 429 original
    # permanece sanitizado e visivel.
    assert "Limite Groq" in r["erro"]
    assert chamadas_fallback


def test_fallback_falho_preserva_erro_original(monkeypatch):
    class _Err(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after": "30"})

        def __str__(self):
            return "429 tokens per day limit reached"

    def create(**kwargs):
        raise _Err()

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setenv("CONEXO_OPENCODE_FALLBACK", "1")
    import mkt_flow_p0.opencode_fallback as oc_mod
    monkeypatch.setattr(oc_mod, "chamar_via_opencode",
                        lambda **kw: {"erro": "Fallback OpenCode indisponivel.",
                                      "error_code": "PROVIDER_TIMEOUT"})
    budget = pb.ProviderBudget(sleep=lambda s: None)
    r = pb.chamar_json(client, model="m", messages=[{"role": "user", "content": "x"}],
                       temperature=0, max_tokens=10, timeout=5, budget=budget)
    assert "Limite Groq" in r["erro"]  # erro original preservado


def test_cascata_modelo_ausente_tenta_proximo(monkeypatch):
    """ModelNotFoundError no primeiro candidato; o proximo responde."""
    chamadas = []

    def fake_tentar(provider_id, model_id, prompt, timeout):
        chamadas.append(f"{provider_id}/{model_id}")
        if model_id == "z-ai/glm-5.3-flash":
            return {"modelo_ausente": True}
        return {"ok": '{"genre":"noticia"}'}

    monkeypatch.setattr(oc, "modelos_candidatos", lambda: [
        ("nvidia", "z-ai/glm-5.3-flash"),
        ("nvidia", "nvidia/nemotron-3.5-super-vl-120b-a12b"),
    ])
    monkeypatch.setattr(oc, "_tentar_modelo", fake_tentar)
    r = oc.chamar_via_opencode(messages=[{"role": "user", "content": "x"}])
    assert "response" in r
    assert len(chamadas) == 2
    assert chamadas[1] == "nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b"


def test_cascata_avanca_em_erro_intermitente(monkeypatch):
    """Falha intermitente (timeout/exception) avanca para o proximo candidato."""
    chamadas = []

    def fake_tentar(provider_id, model_id, prompt, timeout):
        chamadas.append(model_id)
        if model_id == "a":
            return {"erro": "Fallback OpenCode indisponivel (execucao).",
                    "error_code": "PROVIDER_TIMEOUT"}
        return {"ok": '{"genre":"noticia"}'}

    monkeypatch.setattr(oc, "modelos_candidatos", lambda: [
        ("nvidia", "a"), ("nvidia", "b")])
    monkeypatch.setattr(oc, "_tentar_modelo", fake_tentar)
    r = oc.chamar_via_opencode(messages=[{"role": "user", "content": "x"}])
    assert "response" in r
    assert chamadas == ["a", "b"]


def test_review_retenta_transitorio(monkeypatch):
    """review_with_provider retenta uma vez em falha transitoria."""
    import mkt_flow_p0.editorial_development as dev

    respostas = [
        dev.ReviewProviderFailure("RESPONSE_INVALID_CRITERIA"),
        {"criteria": {}},
    ]
    recebidas = []

    def fake_uma_tentativa(markdown, brief):
        recebidas.append(1)
        r = respostas.pop(0)
        if isinstance(r, dev.ReviewProviderFailure):
            raise r
        return r

    monkeypatch.setattr(dev, "_review_uma_tentativa", fake_uma_tentativa)
    brief_completo = {"genre": "noticia",
                      "reader": "leitores de tecnologia ConexoTech",
                      "need": "entender o impacto pratico da noticia",
                      "angle": "recorte focado em consequencias reais",
                      "contribution": "contexto verificado e util",
                      "limits": "o que nao pode ser concluido da fonte"}
    r = dev.review_with_provider("texto", brief_completo)
    assert r == {"criteria": {}}
    assert len(recebidas) == 2


def test_review_nao_retenta_definitivo(monkeypatch):
    """AUTH falha sem retentativa."""
    import mkt_flow_p0.editorial_development as dev

    recebidas = []

    def fake_uma_tentativa(markdown, brief):
        recebidas.append(1)
        raise dev.ReviewProviderFailure("PROVIDER_AUTH")

    monkeypatch.setattr(dev, "_review_uma_tentativa", fake_uma_tentativa)
    brief_completo = {"genre": "noticia",
                      "reader": "leitores de tecnologia ConexoTech",
                      "need": "entender o impacto pratico da noticia",
                      "angle": "recorte focado em consequencias reais",
                      "contribution": "contexto verificado e util",
                      "limits": "o que nao pode ser concluido da fonte"}
    with pytest.raises(dev.ReviewProviderFailure):
        dev.review_with_provider("texto", brief_completo)
    assert len(recebidas) == 1
