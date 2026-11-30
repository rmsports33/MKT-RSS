"""SEO/GEO/AEO integrados ao Revisor Único e à ASVE — sem nova autoridade."""
import hashlib

from mkt_flow_p0.editorial_secondary_analysis import (
    build_analysis_request, DIMENSIONS, validate_analysis_result,
)
from mkt_flow_p0.revisor_qualidade_unico import (
    diagnosticar_seo_geo_aeo, executar_revisao_com_asve,
)

ARTIGO = (
    "<h1>IA e energia: o que muda no consumo brasileiro</h1>"
    "<p>Estudo internacional indica que melhorias de eficiência podem elevar o consumo total.</p>"
    "<h2>Por que o efeito rebound importa?</h2>"
    "<p>A eficiência reduz o custo por uso e pode aumentar a demanda agregada.</p>"
    '<img src="https://example.org/img.png" alt="Gráfico de consumo energético">'
    '<a href="https://example.org/source">estudo internacional</a> '
    '<a href="https://conexotech.com.br/relacionado/">artigo relacionado</a>'
)

DOSSIE = {
    "sources": [{
        "source_id": "s1", "url": "https://example.org/source", "publisher": "Estudo Internacional",
        "source_type": "study", "source_role": "primary_origin",
        "published_at": "2026-11-01", "reference_period": "2026-2036",
        "locator": "Tabela 1", "methodology": "Cenário publicado",
        "limitations": "Projeção condicionada", "retrieved_at": "2026-11-27T10:00:00Z",
    }],
    "claims": [{
        "claim_id": "c1", "claim_text": "A eficiência pode elevar o consumo total.",
        "source_ids": ["s1"], "source_role": "primary_origin",
        "verification_status": "PROJETADA",
    }],
}
PAGINAS = [{"page_id": "p1", "url": "https://conexotech.com.br/relacionado/",
            "title": "Artigo relacionado"}]
PARECER = {
    "schema": "conexo-article-quality/1", "veredito": "APTO_PARA_APROVACAO",
    "publicacao_autorizada": False, "fingerprint": "a" * 64,
}


def test_diagnostico_e_deterministico_e_nao_autoriza():
    diag = diagnosticar_seo_geo_aeo(PARECER, ARTIGO, DOSSIE, PAGINAS, run_id="run_seo_geo_2026")
    assert diag["schema"] == "conexo-editorial-seo-geo-aeo-diagnostic/1"
    assert diag["run_id"] == "run_seo_geo_2026"
    assert diag["article_sha256"] == hashlib.sha256(
        __import__("re").sub(r"\s+", " ", __import__("html").unescape(
            __import__("re").sub(r"<[^>]+>", " ", ARTIGO))).strip().encode("utf-8")
    ).hexdigest()
    assert set(diag["areas"]) == {"seo_tecnico", "aeo_resposta_direta", "geo_entidades_e_fontes"}
    assert diag["publication_authorized"] is False
    assert diag["factual_approval"] is False
    assert any(f["code"] == "h1_unico" and f["status"] == "PASS" for f in diag["areas"]["seo_tecnico"])
    assert any(f["code"] == "links_internos_publicados" for f in diag["areas"]["seo_tecnico"])
    assert PARECER["veredito"] == "APTO_PARA_APROVACAO"


def test_asve_recebe_diagnostico_e_dimensions():
    diag = diagnosticar_seo_geo_aeo(PARECER, ARTIGO, DOSSIE, PAGINAS, run_id="run_seo_geo_2026")
    request = build_analysis_request(ARTIGO, DOSSIE, PAGINAS, diag)
    assert request["editorial_diagnostics"] == diag
    assert "seo_tecnico" in request["prompt"]
    assert "aeo_resposta_direta" in request["prompt"]
    assert "geo_entidades_e_fontes" in request["prompt"]
    assert "seo_tecnico" in DIMENSIONS


def test_executar_revisao_com_asve_anexa_diagnostico():
    diag = diagnosticar_seo_geo_aeo(PARECER, ARTIGO, DOSSIE, PAGINAS, run_id="run_seo_geo_2026")

    def analyzer(prompt):
        assert "editorial_diagnostics" in prompt
        return {
            "schema": "conexo-editorial-secondary-analysis/1",
            "article_sha256": __import__("json").loads(
                prompt.split("INPUT_JSON:\n", 1)[1])["article_sha256"],
            "findings": [{
                "finding_id": "f1", "priority": "P2", "dimension": "geo_entidades_e_fontes",
                "location": "introdução", "observation": "Falta contexto regional.",
                "reader_impact": "Leitor brasileiro pode não perceber a relevância local.",
                "evidence_refs": [], "claim_refs": [],
                "recommended_action": "Pesquisar contexto brasileiro em pauta futura.",
                "internal_page_refs": [],
                "future_topic": {"title": "Contexto brasileiro", "rationale": "Relevância local",
                                 "research_question": "Há dados brasileiros?"},
            }],
        }

    resultado = executar_revisao_com_asve(
        PARECER, ARTIGO, DOSSIE, PAGINAS, analyzer=analyzer, diagnostico=diag)
    review = resultado["review"]
    assert review["seo_geo_aeo_diagnostic"] == diag
    assert review["publication_authorized"] is False
    assert review["veredito"] == "APTO_PARA_APROVACAO"
