"""Higiene textual: aponta o ambiguo e normaliza so o seguro."""
from mkt_flow_p0.intake_text_hygiene import normalizar


def regras(relatorio):
    return {a["regra"] for a in relatorio["achados"]}


def test_mojibake_e_caractere_de_substituicao_bloqueiam():
    _texto, r = normalizar("Câmera com preço errado: Ã© isso? \ufffd")
    assert "HYG_MOJIBAKE" in regras(r)
    assert "HYG_REPLACEMENT_CHAR" in regras(r)
    assert r["counts"]["BLOCKER"] >= 2


def test_homoglifo_de_outro_alfabeto_bloqueia():
    _texto, r = normalizar("Samsung Galaxy S25 \u0430 Ultra")  # а cirílico
    assert "HYG_HOMOGLIFO" in regras(r)


def test_normaliza_invisiveis_espacos_e_pontuacao():
    texto = "Olá\u00a0mundo\u200b com  espaco ,errado.\r\n"
    novo, r = normalizar(texto)
    assert "\u00a0" not in novo and "\u200b" not in novo
    assert "  " not in novo and " ," not in novo
    assert "\r" not in novo
    assert r["mudou"] is True
    assert "HYG_ESPACO_ANTES_PONTUACAO" in regras(r)
    assert "HYG_SEM_ESPACO" in regras(r)


def test_numeros_e_urls_nao_sao_alterados():
    texto = ("Preço R$ 1.234,56 em https://loja.example/p/12.5 e "
             "sensor de 12.5 MP.")
    novo, r = normalizar(texto)
    assert "R$ 1.234,56" in novo
    assert "https://loja.example/p/12.5" in novo
    assert "12.5 MP" in novo  # aponta decimal com ponto, mas nao muda
    assert "HYG_DECIMAL_PONTO" in regras(r)


def test_mu_grego_vira_micro():
    novo, r = normalizar("pixel de 1,6 \u03bcm")
    assert "\u00b5m" in novo
    assert "HYG_MU_GREGO" in regras(r)


def test_unidade_colada_e_mista_avisam():
    _novo, r = normalizar("sensor de 200MP e 50 Mp")
    assert "HYG_UNIDADE_COLADA" in regras(r)
    assert "HYG_UNIDADE_MISTA" in regras(r)


def test_relatorio_nunca_autoriza():
    _novo, r = normalizar("texto normal")
    assert r["publication_authorized"] is False
    assert r["counts"] == {"BLOCKER": 0, "WARN": 0, "INFO": 0}
