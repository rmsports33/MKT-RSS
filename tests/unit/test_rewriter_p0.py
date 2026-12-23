"""
Testes P0 — rewriter (mockado, sem custo de API)
pytest tests/test_rewriter_p0.py -v
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).parent.parent))
from mkt_flow_p0.rewriter import (
    gerar_slug,
    adicionar_atribuicao,
    reescrever_materia,
    _numeros_sem_lastro,
    _parse_json_resposta,
)


TEST_EDITORIAL_BRIEF = {
    "genre": "noticia",
    "reader": "Leitores que precisam interpretar documentação técnica disponível.",
    "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
    "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
    "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
    "limits": "Não inventar testes próprios, preços, medições ou experiências de uso."
}


def test_slug():
    assert gerar_slug("Melhor Headphone em 2026: 10 Modelos!") == "melhor-headphone-em-2026-10-modelos"
    assert gerar_slug("") == "materia"


def test_parse_json_com_cerca():
    raw = '```json\n{"titulo_seo":"T","meta_description":"M","slug":"s","tags":[],"texto_markdown":"x"}\n```'
    d = _parse_json_resposta(raw)
    assert d["slug"] == "s"


def test_gate_texto_curto():
    r = reescrever_materia("T", "poucas palavras aqui", fonte_nome="X")
    assert "erro" in r and "curto" in r["erro"].lower()


def test_rewrite_mockado(monkeypatch):
    import mkt_flow_p0.rewriter as R

    corpo = "palavra " * 150
    fake_json = (
        '{"titulo_seo":"Titulo SEO de teste com palavra chave",'
        ' "meta_description":"' + "d" * 150 + '",'
        ' "slug":"titulo-seo-teste","tags":["tech","teste"],'
        ' "texto_markdown":"' + ("conteudo reescrito " * 120) + '"}'
    )

    class FakeMsg:
        content = fake_json

    class FakeChoice:
        message = FakeMsg()

    class FakeResp:
        choices = [FakeChoice()]
        usage = type("U", (), {"prompt_tokens": 100, "completion_tokens": 200, "total_tokens": 300})()

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["model"]
            return FakeResp()

    class FakeChat:
        completions = FakeCompletions()

    class FakeClient:
        chat = FakeChat()

    monkeypatch.setattr(R, "_get_client", lambda: (FakeClient(), ""))
    r = reescrever_materia("Original", corpo, fonte_nome="Adrenaline", url_fonte="https://x", editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["slug"] == "titulo-seo-teste"
    assert r["palavras"] >= 200
    assert r["uso_tokens"]["total"] == 300
    assert r["custo_usd_estimado"] >= 0


def test_prompt_ptbr_e_keywords():
    from mkt_flow_p0.rewriter import montar_prompt
    p = montar_prompt("Apple launches X", "Some english body text here.", "9to5Mac",
                      keywords=["apple x preço", "apple x vale a pena"])
    assert "português brasileiro" in p
    assert "apple x preço" in p
    p2 = montar_prompt("T", "corpo", "Blog")
    assert "Palavras-chave" not in p2


def test_atribuicao():
    t = adicionar_atribuicao("texto", "Adrenaline", "https://adrenaline.com.br/x")
    assert "Fonte original" in t and "adrenaline.com.br/x" in t
    assert adicionar_atribuicao("texto", "", "") == "texto"


TEXTO_ORIGEM = "origem sem números inventados " * 110


def _client(payload, calls=None, usage=True):
    conteudo = payload if isinstance(payload, str) else json.dumps(payload)
    resposta = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=conteudo))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20) if usage else None,
    )

    def create(**kwargs):
        if calls is not None:
            calls.append(kwargs)
        return resposta

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


def test_meta_ausente_falha_fechado(monkeypatch):
    import mkt_flow_p0.rewriter as R
    monkeypatch.setattr(R, "_get_client", lambda: (
        _client({"texto_markdown": "texto " * 300}), ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" in r and "meta_description" in r["erro"]


def test_meta_curta_vira_pendencia_sem_descartar_texto(monkeypatch):
    import mkt_flow_p0.rewriter as R
    monkeypatch.setattr(R, "_get_client", lambda: (
        _client({"meta_description": "curta", "texto_markdown": "texto " * 300}), ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" not in r
    assert any("meta_description curta" in p for p in r["pendencias"])


def test_numero_sem_lastro_vira_pendencia(monkeypatch):
    import mkt_flow_p0.rewriter as R
    monkeypatch.setattr(R, "_get_client", lambda: (
        _client({"meta_description": "Descrição",
                 "texto_markdown": "O preço seria R$ 9.999. " * 100}), ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" not in r
    assert any("9999" in p for p in r["pendencias"])


def test_numeros_presentes_no_insumo_nao_sao_pendencia():
    assert _numeros_sem_lastro("preço 1.299 em 2026-12-06", "custava 1.299 em 2026") == []
    assert _numeros_sem_lastro("nada", "R$ 4.500") == ["4500"]


def test_uso_ausente_nao_estima_custo(monkeypatch):
    import mkt_flow_p0.rewriter as R
    monkeypatch.setattr(R, "_get_client", lambda: (
        _client({"meta_description": "Descrição", "texto_markdown": "texto " * 300},
                usage=False), ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["uso_tokens_disponivel"] is False
    assert r["custo_usd_estimado"] is None
    assert any("custo" in p for p in r["pendencias"])


def test_tags_normalizadas_e_deduplicadas(monkeypatch):
    import mkt_flow_p0.rewriter as R
    monkeypatch.setattr(R, "_get_client", lambda: (
        _client({"meta_description": "Descrição", "texto_markdown": "texto " * 300,
                 "tags": ["Tech", "tech", "TECH", "ia"]}), ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["tags"] == ["tech", "ia"]


def test_json_invalido_tenta_um_unico_reparo(monkeypatch):
    import mkt_flow_p0.rewriter as R
    chamadas = []
    respostas = iter([
        "isto não é json",
        json.dumps({"meta_description": "Descrição", "texto_markdown": "texto " * 300}),
    ])

    def create(**kwargs):
        chamadas.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=next(respostas)))],
            usage=SimpleNamespace(prompt_tokens=5, completion_tokens=5))

    cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(R, "_get_client", lambda: (cliente, ""))
    r = R.reescrever_materia("T", TEXTO_ORIGEM, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" not in r
    assert len(chamadas) == 2
    assert chamadas[1]["temperature"] == 0


def test_rewriter_nao_usa_fachada_compatclient():
    src = (Path(__file__).resolve().parents[2]
           / "mkt_flow_p0" / "rewriter.py").read_text(encoding="utf-8")
    assert "CompatClient" not in src


def test_get_client_devolve_llmclient_nativo(monkeypatch):
    import mkt_flow_p0.rewriter as R
    from mkt_flow_p0.llm_client import LLMClient

    monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
    cliente, erro = R._get_client()
    assert erro == ""
    assert isinstance(cliente, LLMClient)


def test_reescreve_com_llmclient_nativo_sem_fachada(monkeypatch):
    import mkt_flow_p0.rewriter as R
    from mkt_flow_p0.llm_client import LLMClient

    resposta = {
        "titulo_seo": "Titulo SEO de teste com palavra chave",
        "meta_description": "d" * 150,
        "slug": "titulo-seo-teste",
        "tags": ["tech"],
        "texto_markdown": "conteudo reescrito " * 120,
    }
    chamadas = []

    def transport(url, payload, headers, timeout):
        chamadas.append(payload)
        return {
            "model": payload.get("model"),
            "choices": [{"message": {"content": json.dumps(resposta)},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 200},
        }

    client = LLMClient(
        transport=transport,
        environ={"GROQ_API_KEY": "chave", "GROQ_MODEL": "modelo"},
        get_transport=lambda url, headers, timeout: {"data": [{"id": "modelo"}]},
    )
    monkeypatch.setattr(R, "_get_client", lambda: (client, ""))
    monkeypatch.setattr(R, "_modelo", lambda: "modelo")
    r = R.reescrever_materia("Original", "palavra " * 150,
                             editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" not in r
    assert r["modelo"] == "modelo"
    assert r["uso_tokens"]["total"] == 300
    assert chamadas[0]["model"] == "modelo"
    assert chamadas[0]["response_format"] == {"type": "json_object"}
