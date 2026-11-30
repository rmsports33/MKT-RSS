"""Testes locais do wrapper privado — sem provedor, sem rede, sem artigos."""
import hashlib
import inspect
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from private.adaptador_generos import MAPA, ler_briefing_congelado, para_brief_motor
from private.wrapper_ab import (
    PARAMETROS, construir_mensagens_base_control, condicoes_revisao,
    revisao_a, revisao_b, verificar_delta_unico,
)
from mkt_flow_p0.editorial_substance import normalize_brief
from mkt_flow_p0 import rewriter

ARTIGO = ("<h1>Teste determinístico do wrapper</h1>"
          "<p>Texto curto de exemplo, sem fatos reais.</p>"
          "<h2>Segunda seção de teste</h2><p>Mais texto para conferência.</p>")
DOSSIE = {
    "sources": [{"source_id": "s1", "url": "https://example.org/fonte",
                 "publisher": "Exemplo", "source_type": "study",
                 "source_role": "primary_origin", "published_at": "2026-11-01",
                 "reference_period": "2026", "locator": "Tabela 1",
                 "methodology": "Exemplo", "limitations": "Simulação",
                 "retrieved_at": "2026-11-29T00:00:00Z"}],
    "claims": [{"claim_id": "c1", "claim_text": "Afirmação de teste.",
                "source_ids": ["s1"], "source_role": "primary_origin",
                "verification_status": "PROJETADA"}],
}
PAGINAS = [{"page_id": "p1", "url": "https://conexotech.com.br/exemplo/",
            "title": "Página de exemplo"}]


def test_a_sem_diagnostico_b_com_diagnostico_e_delta_unico():
    a = revisao_a(ARTIGO, DOSSIE, PAGINAS, run_id="preflight")
    b = revisao_b(ARTIGO, DOSSIE, PAGINAS, run_id="preflight")
    assert a["editorial_diagnostics"] is None
    assert "editorial_diagnostics" not in json.loads(
        a["prompt"].split("INPUT_JSON:\n", 1)[1])
    assert b["diagnostico"]["publication_authorized"] is False
    assert verificar_delta_unico(a, b["request"], b["diagnostico"])["passou"] is True


def test_diagnostico_deterministico():
    r1 = revisao_b(ARTIGO, DOSSIE, PAGINAS, run_id="igual")
    r2 = revisao_b(ARTIGO, DOSSIE, PAGINAS, run_id="igual")
    assert r1["diagnostico"] == r2["diagnostico"]


def test_base_control_sem_mda_e_hash_estavel():
    br = ler_briefing_congelado(BASE / "02_BRIEFINGS_CONGELADOS" / "PAUTA-01.md")
    nb = para_brief_motor(br)
    m1 = construir_mensagens_base_control("Título", "matéria " * 40, "Fonte", nb)
    m2 = construir_mensagens_base_control("Título", "matéria " * 40, "Fonte", nb)
    assert m1["voice_variant"] == "control"
    assert all("LENTE EDITORIAL ADAPTATIVA" not in m["content"] for m in m1["messages"])
    assert m1["prompt_sha256"] == m2["prompt_sha256"]
    assert rewriter.SYSTEM_PROMPT == m1["messages"][0]["content"].split(
        "\nBRIEFING EDITORIAL")[0].rstrip("\n")


def test_adaptador_converte_12_briefings():
    ok = 0
    for f in sorted((BASE / "02_BRIEFINGS_CONGELADOS").glob("PAUTA-*.md")):
        br = ler_briefing_congelado(f)
        nb = normalize_brief(para_brief_motor(br))
        assert nb["genre"] == MAPA[br["genero_congelado"]]
        ok += 1
    assert ok == 12


def test_parametros_congelados():
    assert PARAMETROS["voice_variant"] == "control"
    assert PARAMETROS["modelo"] == "llama-3.3-70b-versatile"
    assert PARAMETROS["temperatura"] == 0.0
    assert PARAMETROS["max_tokens"] == 3000
    assert PARAMETROS["status"] == "CONGELADO_PARA_A3"


def test_registro_condicoes_revisao():
    r = condicoes_revisao("a" * 64, "b" * 64, "run-01")
    assert r["decisao_publicacao"] is False
    assert r["diferenca_autorizada"].endswith("somente no braço B")


def test_reescrever_materia_nao_expõe_voice_variant():
    """Documenta o bloqueio estrutural para D3 sem alterar o repositório."""
    assert "voice_variant" not in inspect.signature(rewriter.reescrever_materia).parameters
