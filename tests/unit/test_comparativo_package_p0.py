"""Pacote editorial do comparativo: contrato -> workflow/2 -> claim assinado.

Os registros de revisão são SINTÉTICOS e só existem para provar o contrato.
Nada aqui é revisão humana real, publicação ou chamada de rede.
"""
import base64
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from mkt_flow_p0.comparativo_contract import construir_contrato  # noqa: E402
from mkt_flow_p0.comparativo_package import (  # noqa: E402
    diagnosticar, enviar_rascunho_assinado, montar_pacote_comparativo, wordpress_payload,
)
from mkt_flow_p0.editorial_transport import load_core  # noqa: E402

CORE_ROOT = RAIZ

S1 = "O Fone A dura mais e o Fone B custa menos no mercado brasileiro."
S2 = "A bateria do Fone A tem 5000 mAh, contra 4000 mAh do Fone B."
S3 = "O Fone B sai por R$ 1.200,00 na Shopee, com data de captura registrada."
S4 = "Para bateria escolha o Fone A; para economizar, o Fone B."

CONTEUDO = (
    "<h1>Fone A vs Fone B</h1>"
    f"<p>{S1}</p>"
    f"<h2>Bateria</h2><p>{S2}</p>"
    f"<h2>Preço</h2><p>{S3}</p>"
    f"<h2>Veredito</h2><p>{S4}</p>"
    "<h2>Leia também</h2><ul>"
    '<li><a href="https://exemplo.org/relacionado/1">Relacionado 1</a></li>'
    '<li><a href="https://exemplo.org/relacionado/2">Relacionado 2</a></li>'
    '<li><a href="https://exemplo.org/relacionado/3">Relacionado 3</a></li>'
    "</ul>"
)

MODELOS = [
    {"nome": "Fone A", "specs": {"bateria.mah": "5000"}, "fonte": "https://fab-a.example/ficha"},
    {"nome": "Fone B", "specs": {"bateria.mah": "4000"}, "fonte": "https://fab-b.example/ficha"},
]
HISTORICO = {
    "Fone A": [{"data": "2026-12-01", "preco": "R$ 1.500,00", "fonte": "https://loja.example/a"}],
    "Fone B": [{"data": "2026-12-01", "preco": "R$ 1.200,00", "fonte": "https://loja.example/b"}],
}
CRITERIOS = [{"label": "Bateria", "vals": ["5000 mAh", "4000 mAh"], "win": 0}]
RELACIONADOS = [{"url": f"https://exemplo.org/relacionado/{i}", "title": f"Relacionado {i}"}
                for i in (1, 2, 3)]


def _contrato():
    return construir_contrato(
        modelos=MODELOS, price_history=HISTORICO, conteudo_html=CONTEUDO,
        titulo="Fone A vs Fone B", categoria="audio", cat_slug="audio",
        veredito=S4, notas={"Fone A": 9.0, "Fone B": 8.5},
        compras={"Fone A": "https://loja.example/a", "Fone B": "https://loja.example/b"},
        criterios=CRITERIOS,
    )


def _handoff():
    criterios = {
        "reader_need": {"score": 4, "excerpt": S1, "reason": "abre o problema"},
        "editorial_angle": {"score": 4, "excerpt": S2, "reason": "critério documentado"},
        "decision_support": {"score": 4, "excerpt": S4, "reason": "decisão condicional"},
        "voice": {"score": 4, "excerpt": S1, "reason": "voz própria"},
        "source_limits": {"score": 4, "excerpt": S3, "reason": "preço datado e fonte"},
        "brazil_context": {"score": 4, "excerpt": S1, "reason": "mercado brasileiro"},
        "comparison": {"score": 4, "excerpt": S2, "reason": "critério comparado"},
    }
    return {"metadata": {
        "article_id": "staging:comparativo-teste",
        "title": "Fone A vs Fone B",
        "seo": {"slug": "fone-a-vs-fone-b", "title": "Fone A vs Fone B",
                "description": "Comparativo sintético de teste."},
        "sources": [
            {"url": "https://fab-a.example/ficha", "name": "Fab A", "kind": "primary"},
            {"url": "https://fab-b.example/ficha", "name": "Fab B", "kind": "primary"},
        ],
        "claims": [{"id": "c1", "text": "Fone A tem 5000 mAh.",
                    "source_urls": ["https://fab-a.example/ficha"], "review_status": "PASS"}],
        "editorial_substance_review": {"criteria": criterios},
        "origin": {"producer": "mkt_rss", "kind": "PRODUCT_DATA",
                   "evidence": {"generation_status": "PASS"}},
        "related_articles": RELACIONADOS,
    }, "markdown": CONTEUDO}


def _pacote(completo=True):
    kwargs = dict(
        article_id="staging:comparativo-teste", title="Fone A vs Fone B",
        excerpt="Comparativo sintético.", stage="review", claims_conferidas=True,
        brazil_context="Preço e disponibilidade no mercado brasileiro; sem fonte local, o recorte é justificado.",
        keyword_research={"decision": "consulta qualitativa", "status": "PASS",
                          "evidence": "registro sintético", "origin": "teste",
                          "geo": "BR", "checked_at": "2026-12-16", "volume": None},
        correcoes={"status": "PASS", "evidence": "sem correções"},
        related_articles=RELACIONADOS,
    )
    if completo:
        kwargs.update(
            images=[{"origin": "arquivo de teste", "license": "licença de teste",
                     "credit": "autor teste", "alt": "imagem do produto",
                     "visual_check": {"status": "PASS", "evidence": "inspeção fictícia"}}],
            # Placeholder só para não gerar a lacuna; substituído abaixo pelo
            # parecer realmente vinculado ao hash da versão.
            review_separada={"version_sha256": "pendente"},
        )
    pacote = montar_pacote_comparativo(
        _contrato(), _handoff(), core_root=CORE_ROOT,
        wordpress=wordpress_payload(_contrato(), post_id=0, author_id=4,
                                    featured_media=55),
        **kwargs)
    if completo:
        validador = load_core(CORE_ROOT).validator()
        hash_versao = pacote["version_sha256"]
        pacote["reviews"] = [{
            "version_sha256": hash_versao, "mode": "separate_context",
            "reviewer": "sessão de teste", "reference": "teste sintético",
            "checked_at": "2026-12-16",
            "checks": {chave: {"status": "PASS", "evidence": "evidência sintética de teste"}
                       for chave in validador.CHECKS},
        }]
    return pacote


def test_wordpress_payload_mapeia_contrato():
    wp = wordpress_payload(_contrato(), post_id=0, author_id=4, featured_media=55)
    assert wp["post_type"] == "comparativo"
    assert wp["comparativo"]["produtos"] == ["Fone A", "Fone B"]
    assert wp["comparativo"]["notas"] == [9.0, 8.5]
    assert wp["comparativo"]["crits"] == CRITERIOS
    assert wp["comparativo"]["cat_slug"] == "audio"
    assert wp["comparativo"]["veredito"] == S4


def test_pacote_completo_so_tem_aceite_humano_pendente():
    relatorio = diagnosticar(_pacote(), CORE_ROOT)
    assert relatorio["errors"] == []
    assert relatorio["human_pending_only"] is True, relatorio["blockers"]


def test_pacote_sem_revisao_separada_bloqueia():
    relatorio = diagnosticar(_pacote(completo=False), CORE_ROOT)
    assert relatorio["human_pending_only"] is False
    assert any("revisão" in b or "revisao" in b for b in relatorio["blockers"])


def test_claim_assinado_do_comparativo_tem_metas_e_taxonomia():
    pacote = _pacote()
    core = load_core(CORE_ROOT)
    envelope = core.prepare_write(pacote, CORE_ROOT, intent="stage", actor_id=4,
                                  key=b"chave-sintetica-de-teste-com-32-bytes")
    claim = json.loads(base64.urlsafe_b64decode(
        envelope["receipt"] + "=" * (-len(envelope["receipt"]) % 4)))
    post = claim["post"]
    assert post["post_type"] == "comparativo"
    assert post["post_terms"] == {"tipo_produto": ["audio"]}
    assert post["meta_input"]["_conexo_prod_1"] == "Fone A"
    assert post["meta_input"]["_conexo_comp_veredito"] == S4


def test_enviar_rascunho_usa_sempre_stage(monkeypatch):
    visto = {}

    def falso(pacote, **kwargs):
        visto["pacote"] = pacote
        visto.update(kwargs)
        return {"ok": True}

    monkeypatch.setattr("mkt_flow_p0.editorial_transport.publish_package", falso)
    resultado = enviar_rascunho_assinado(
        {"marcador": 1}, core_root=CORE_ROOT,
        wp_url="https://conexotech.com.br", wp_user="u", wp_password="p", actor_id=4)
    assert resultado == {"ok": True}
    assert visto["intent"] == "stage"
    assert visto["pacote"] == {"marcador": 1}
