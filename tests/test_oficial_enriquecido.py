"""Oficial enriquecido: gênero guia, conversão de revisão e corpo publicável.

Sem rede: usa revisão sintética válida e o núcleo local apenas onde o
pacote canônico já exigia (diagnóstico fail-closed).
"""
import hashlib
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.editorial_substance import (
    assess_substance, brief_hash, content_hash, normalize_brief, sugerir_genero)
from mkt_flow_p0.pacote_canonico_rss import (
    converter_revisao_substantiva, gerar_corpo_publicavel, montar_pacote_canonico)

CORE_ROOT = Path(__file__).resolve().parents[2] / "conexo-os"
CORE_OK = CORE_ROOT.is_dir() and (CORE_ROOT / "AGENTS.md").is_file()

BRIEF_GUIA = normalize_brief({
    "genre": "guia",
    "reader": "leitores que querem executar o procedimento",
    "need": "usar o celular como webcam no PC passo a passo",
    "angle": "tutorial completo com requisitos, passos e limites",
    "contribution": "ensinar com fontes verificadas",
    "limits": "sem inventar recursos ou números",
})

MARKDOWN_GUIA = """## Requisitos gerais

O computador precisa de Windows 11 atualizado e de uma conta Microsoft ativa para o recurso nativo funcionar sem erros.

## Android no Windows

1. Na Play Store, instale ou atualize o app Vincular ao Windows no celular.
2. No PC, abra Configurações e selecione o celular pareado.
3. Ative a opção de usar o telefone como câmera conectada nas configurações.

> Efeito esperado: a câmera do Android passa a aparecer como um dispositivo de vídeo virtual nas chamadas.

## Problemas comuns

- Permissões negadas: abra as configurações de privacidade e habilite câmera, microfone e rede local.
- Rede incorreta: verifique que ambos estejam conectados ao mesmo SSID antes de conectar.
- Limite da versão gratuita: a definição padrão é menor que a opção paga com alta resolução.
"""


def _review(score=4):
    sentences = [
        "O computador precisa de Windows 11 atualizado e de uma conta Microsoft ativa para o recurso nativo funcionar sem erros.",
        "Na Play Store, instale ou atualize o app Vincular ao Windows no celular.",
        "Efeito esperado: a câmera do Android passa a aparecer como um dispositivo de vídeo virtual nas chamadas.",
        "Permissões negadas: abra as configurações de privacidade e habilite câmera, microfone e rede local.",
        "Limite da versão gratuita: a definição padrão é menor que a opção paga com alta resolução.",
    ]
    criteria = {}
    nomes = ["reader_need", "editorial_angle", "decision_support",
             "voice", "source_limits", "brazil_context"]
    for i, nome in enumerate(nomes):
        criteria[nome] = {
            "score": score,
            "reason": "evidência localizada e verificável no texto",
            "excerpt": sentences[i % len(sentences)],
            "sentence_id": f"S{i + 1:03d}",
        }
    return {
        "method": "assisted",
        "reviewer": "groq:teste",
        "content_sha256": content_hash(MARKDOWN_GUIA),
        "brief_sha256": brief_hash(BRIEF_GUIA),
        "criteria": criteria,
    }


def _handoff(review=None):
    return {
        "markdown": MARKDOWN_GUIA,
        "version_sha256": "a" * 64,
        "metadata": {
            "article_id": "rss_abc123def456abc123def456abc123de",
            "title": "Celular como webcam no PC: como usar Android ou iPhone",
            "seo": {"title": "Celular como webcam no PC", "description": "Guia passo a passo",
                    "slug": "celular-como-webcam-pc"},
            "sources": [{"name": "Fonte X", "url": "https://exemplo.com.br/x"}],
            "claims": [],
            "related_articles": [],
            "origin": {"producer": "mkt_rss", "kind": "QUEUED_RSS",
                       "evidence": {"generation_status": "PASS",
                                    "content_sha256": content_hash(MARKDOWN_GUIA),
                                    "modelo": "teste"}},
            "editorial_brief": BRIEF_GUIA,
            "editorial_substance_review": review if review is not None else _review(),
        },
    }


def test_prompt_tem_regras_permanentes_vendedor_e_oferta():
    from mkt_flow_p0.editorial_prompt_contract import prepare_editorial_prompt
    prompt = prepare_editorial_prompt("base", BRIEF_GUIA, genre="guia")
    assert "vendedor" in prompt.casefold()
    assert "retangulo" in prompt.casefold()
    assert "imagem do produto" in prompt.casefold()
    assert "divulga" in prompt.casefold()
    assert "nunca ao lado do preco" in prompt.casefold()
    assert "nunca menciona metodologia" in prompt.casefold()


def test_caixa_oferta_sobrevive_ao_core_offline():
    from mkt_flow_p0.editorial_core_offline import gerar_corpo_wordpress
    article = {
        "schema_version": "1.0", "article_id": "rss_teste123",
        "status": "aguardando_revisao", "title": "Titulo do artigo",
        "seo": {"title": "Titulo SEO", "description": "Descricao SEO do artigo",
                "slug": "titulo-do-artigo"},
        "sources": [{"name": "Fonte X", "url": "https://exemplo.com.br/x"}],
        "claims": [], "review": {"approved": False}, "related_articles": [],
    }
    caixa = ('<div style="border:2px solid #9aa3ad; padding:14px; display:flex; gap:16px;">'
             '<img src="https://conexotech.com.br/wp-content/uploads/produto.jpg" alt="Produto" '
             'style="width:150px;">'
             '<div><p style="margin:0 0 8px;"><strong>Valor anunciado: R$ 1.579,00</strong> '
             '(leitura de 09/12/2026).</p>'
             '<p style="margin:0;"><a href="https://s.shopee.com.br/abc123" rel="sponsored" '
             'target="_blank">Ver oferta na Shopee</a></p>'
             '<p style="margin:8px 0 0; font-size:0.9em;">Link de afiliado — comissao sem custo extra.</p>'
             '</div></div>')
    corpo = gerar_corpo_wordpress(article, MARKDOWN_GUIA + "\n\n## Onde comprar\n\n" + caixa)
    assert "conexo-oferta-box" in corpo
    assert "https://s.shopee.com.br/abc123" in corpo
    assert "Ver oferta na Shopee" in corpo
    assert 'rel="sponsored noopener noreferrer"' in corpo


def test_prompt_inclui_bloco_do_modelo_por_genero():
    from mkt_flow_p0.editorial_prompt_contract import bloco_modelo_genero, prepare_editorial_prompt, modelo_sha256
    bloco = bloco_modelo_genero("guia")
    assert bloco.startswith("Modelo ConexoTech v1")
    assert "passos" in bloco.casefold()
    assert modelo_sha256()
    prompt = prepare_editorial_prompt("base", BRIEF_GUIA, genre="guia")
    assert "Modelo ConexoTech v1" in prompt


def test_titulo_com_metodologia_reprova_na_revisao():
    md = "# Análise documental do produto X\n\n" + MARKDOWN_GUIA
    review = _review()
    review["content_sha256"] = content_hash(md)
    resultado = assess_substance(md, BRIEF_GUIA, review)
    assert resultado["status"] == "PENDING"
    assert "titulo_com_metodologia" in resultado["pendencias"]


def test_sugerir_genero_tutorial_vira_guia():
    assert sugerir_genero("Como usar o celular como webcam no PC") == "guia"
    assert sugerir_genero("Tutorial passo a passo de instalação do app") == "guia"
    assert sugerir_genero("Samsung anuncia novo monitor ViewFinity") == "noticia"


def test_rodadas_extras_invalido_bloqueia_sem_rede():
    import pipeline_rss
    resultado = pipeline_rss.processar_item({}, rodadas_extras=3)
    assert resultado["acao"] == "bloqueado"
    assert resultado["motivo"] == "rodadas_extras_invalidas"


def test_converter_guia_exige_procedure_localizado():
    corpo = "<p>" + MARKDOWN_GUIA.replace("\n", " ") + "</p>"
    convertido = converter_revisao_substantiva(_review(), corpo, "guia", related=[])
    assert convertido["status"] == "PASS"
    assert convertido["content_sha256"] == hashlib.sha256(corpo.encode("utf-8")).hexdigest()
    procedimento = convertido["checks"]["procedure"]
    assert procedimento["status"] == "PASS"
    visivel = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", corpo)).strip()
    for chave in ("action_excerpt", "expected_result_excerpt", "failure_or_reversal_excerpt"):
        assert procedimento[chave] and procedimento[chave] in visivel


def test_converter_nao_inventa_pass_com_nota_baixa():
    review = _review()
    review["criteria"]["source_limits"]["score"] = 2
    corpo = "<p>" + MARKDOWN_GUIA.replace("\n", " ") + "</p>"
    convertido = converter_revisao_substantiva(review, corpo, "guia", related=[])
    assert convertido["status"] == "PENDING"


def test_gerar_corpo_publicavel_exige_pass():
    review = _review()
    review["criteria"]["voice"]["score"] = 1
    with pytest.raises(ValueError):
        gerar_corpo_publicavel(_handoff(review), image_rights_confirmed=True)


def test_corpo_publicavel_deduplica_fecho_e_desescapa_titulo():
    md = MARKDOWN_GUIA + (
        "\n\n---\n\n*Fonte original: [Fonte X](https://exemplo.com.br/x)*\n\n"
        "## Leia também\n\n- [Relacionado A](https://conexotech.com.br/a/)\n")
    review = _review()
    review["content_sha256"] = content_hash(md)
    handoff = _handoff(review)
    handoff["markdown"] = md
    handoff["metadata"]["related_articles"] = [
        {"url": "https://conexotech.com.br/a/", "title": "Relacionado &#8243; teste"}]
    corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
    assert corpo.count("<h2>Leia também</h2>") == 1
    assert corpo.count("<h2>Fontes</h2>") == 1
    assert "Fonte original" not in corpo
    assert "&#8243;" not in corpo


@pytest.mark.skipif(not CORE_OK, reason="núcleo conexo-os não disponível")
def test_pacote_wordpress_entra_antes_do_hash_e_claims_explicitas():
    import json as _json
    handoff = _handoff()
    handoff["metadata"]["claims"] = [{
        "id": "extra_1_1", "text": "Fato complementar verificado pelo operador",
        "source_urls": ["https://exemplo.com.br/x"],
        "review_status": "PENDING_HUMAN_REVIEW",
    }]
    corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
    wp = {"post_id": 9960, "title": handoff["metadata"]["title"], "content": corpo,
          "slug": "celular-como-webcam-pc", "featured_media": 9984,
          "categories": [10], "author_id": 4, "news_category_id": 10}
    pacote = montar_pacote_canonico(
        handoff, core_root=CORE_ROOT, genre="guia", durability="evergreen",
        corpo_publicavel=corpo, wordpress=wp, claims_conferidas=True,
        correcoes={"status": "PASS",
                   "evidence": "nenhuma correção pós-revisão; texto do handoff mantido"})
    payload = pacote["payload"]
    assert payload["wordpress"] == wp
    esperado = hashlib.sha256(_json.dumps(
        payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    assert pacote["version_sha256"] == esperado
    assert payload["claims"][0]["status"] == "PASS"
    assert payload["process_steps"]["corrections"]["status"] == "PASS"


@pytest.mark.skipif(not CORE_OK, reason="núcleo conexo-os não disponível")
def test_pacote_completo_promove_stage_e_vincula_post():
    handoff = _handoff()
    corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
    wp = {"post_id": 9960, "title": handoff["metadata"]["title"], "content": corpo,
          "slug": "celular-como-webcam-pc", "featured_media": 9984,
          "categories": [10], "author_id": 4, "news_category_id": 10}
    pacote = montar_pacote_canonico(
        handoff, core_root=CORE_ROOT, genre="guia", durability="evergreen",
        corpo_publicavel=corpo, wordpress=wp, article_id="9960",
        claims_conferidas=True,
        keyword_research={"status": "PASS", "decision": "manter", "evidence": "evidencia",
                          "origin": "interno", "geo": "BR", "checked_at": "2026-12-11T00:00:00+00:00",
                          "volume": None, "volume_evidence": ""},
        correcoes={"status": "PASS", "evidence": "nenhuma correcao pos-revisao"},
        images=[{"origin": "pexels", "license": "Pexels License", "credit": "Lisa Fotios on Pexels",
                 "alt": "Smartphone em tripé filmando um notebook", "role": "capa",
                 "visual_check": {"status": "PASS", "evidence": "conferida", "reference": "featured_media_id 9984",
                                  "checked_at": "2026-12-11T00:00:00+00:00"}}],
        review_separada={"version_sha256": "", "mode": "separate_context",
                         "reviewer": "operador", "reference": "teste", "checked_at": "2026-12-11T00:00:00+00:00",
                         "checks": {}})
    assert pacote["stage"] == "review"
    assert pacote["payload"]["article_id"] == "9960"
    assert pacote["payload"]["excerpt"]


@pytest.mark.skipif(not CORE_OK, reason="núcleo conexo-os não disponível")
def test_pacote_com_corpo_publicavel_mantem_aceite_pendente():
    handoff = _handoff()
    assert assess_substance(MARKDOWN_GUIA, BRIEF_GUIA, handoff["metadata"]["editorial_substance_review"])["status"] == "PASS"
    corpo = gerar_corpo_publicavel(handoff, image_rights_confirmed=True)
    pacote = montar_pacote_canonico(
        handoff, core_root=CORE_ROOT, genre="guia", durability="evergreen",
        corpo_publicavel=corpo)
    assert pacote["payload"]["content"] == corpo
    assert pacote["human_acceptance"] == {"status": "PENDING"}
    assert pacote["payload"]["origin"]["evidence"]["content_sha256"] == \
        hashlib.sha256(corpo.encode("utf-8")).hexdigest()
    assert pacote["payload"]["substantive_review"]["status"] == "PASS"
