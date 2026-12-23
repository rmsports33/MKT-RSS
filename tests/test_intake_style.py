"""Segunda opiniao de estilo: indisponivel nunca vira PASS."""
from mkt_flow_p0 import intake_style as st


def test_consolida_as_duas_ferramentas(monkeypatch):
    monkeypatch.setattr(st, "checar_languagetool", lambda texto: {
        "ferramenta": "languagetool", "status": "ok",
        "achados": [{"regra": "LT_X"}]})
    monkeypatch.setattr(st, "checar_vale", lambda caminho: {
        "ferramenta": "vale", "status": "ok", "achados": [{"regra": "VALE_Y"}]})
    r = st.checar_estilo("texto", "a.md")
    assert r["total"] == 2
    assert r["publication_authorized"] is False


def test_languagetool_indisponivel_nao_e_pass(monkeypatch):
    def explode(*a, **k):
        raise OSError("sem servidor")

    monkeypatch.setattr(st.urllib.request, "urlopen", explode)
    r = st.checar_languagetool("texto")
    assert r["status"] == "unavailable" and r["achados"] == []


def test_vale_ausente_nao_e_pass():
    r = st.checar_vale("a.md", binario="binario-que-nao-existe")
    assert r["status"] == "unavailable"
    assert r["achados"] == []


def test_estilo_inclui_higiene_textual(monkeypatch):
    monkeypatch.setattr(st, "checar_languagetool", lambda texto: {
        "ferramenta": "languagetool", "status": "ok", "achados": []})
    r = st.checar_estilo("texto  com  espaco", None)
    assert r["higiene"]["mudou"] is True
    assert r["higiene"]["counts"]["WARN"] >= 1
    assert r["publication_authorized"] is False
