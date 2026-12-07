"""Resgate auditavel de excerpt: normalizacao pontua/aspas sem mudar palavras."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mkt_flow_p0.editorial_substance import extrair_trecho_literal


def test_resgate_aspas_tipograficas():
    markdown = 'A empresa disse: "não comentaremos o caso" em nota oficial.'
    # Revisor devolveu com aspas tipográficas e espaço duplo
    excerpt = "A empresa disse: \u201cn\u00e3o comentaremos o caso\u201d  em nota"
    trecho = extrair_trecho_literal(markdown, excerpt)
    assert trecho is not None
    assert trecho in markdown
    assert "n\u00e3o comentaremos o caso" in trecho


def test_resgate_espacos_e_casefold():
    markdown = "O pre\u00e7o oficial do plano   b\u00e1sico subiu em mar\u00e7o passado."
    excerpt = "o pre\u00e7o oficial do plano b\u00e1sico subiu"
    trecho = extrair_trecho_literal(markdown, excerpt)
    assert trecho is not None and trecho in markdown


def test_rejeita_excerpt_inexistente():
    markdown = "Conteudo totalmente diferente do trecho enviado pelo revisor."
    trecho = extrair_trecho_literal(markdown, "trecho inventado pelo modelo que nao existe no artigo")
    assert trecho is None


def test_rejeita_excerpt_curto():
    assert extrair_trecho_literal("abc", "ab") is None
