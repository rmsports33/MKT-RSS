from __future__ import annotations

from mkt_flow_p0.affiliate_block import validar_bloco, validar_link_curto_afiliado

BASE = """## Onde comprar

[LINK AFILIADO: loja — produto]

A ConexoTech pode receber comissão se você comprar por este link. Isso não
altera o veredito nem os contras. Sem preço oficial divulgado e sem medição
própria do produto.
"""

LINK_CURTO = "https://s.shopee.com.br/6VQ8AJbv9k"
BASE_COM_LINK = f"""## Onde comprar

[Ver oferta na Shopee]({LINK_CURTO})

A ConexoTech pode receber comissão se você comprar por este link. Isso não
altera o veredito nem os contras. Sem medição própria do produto.
"""


def test_bloco_conforme_e_aceito():
    assert validar_bloco(BASE)["valido"] is True


def test_url_real_e_rejeitada():
    ruim = BASE.replace("[LINK AFILIADO: loja — produto]",
                        "[compre](https://shopee.com.br/produto)")
    assert "url_ou_esquema_presente" in validar_bloco(ruim)["erros"]


def test_link_curto_real_fornecido_e_aceito():
    assert validar_link_curto_afiliado(LINK_CURTO) is True
    r = validar_bloco(BASE_COM_LINK, link_afiliado_curto=LINK_CURTO)
    assert r["valido"] is True and r["link_modo"] == "curto_real_fornecido"


def test_link_curto_alterado_e_rejeitado():
    r = validar_bloco(BASE_COM_LINK,
                      link_afiliado_curto="https://s.shopee.com.br/outro123")
    assert "link_curto_divergente_ou_ausente" in r["erros"]


def test_link_longo_nao_e_link_curto():
    longo = "https://shopee.com.br/produto/123/456"
    assert validar_link_curto_afiliado(longo) is False
    r = validar_bloco(BASE_COM_LINK, link_afiliado_curto=longo)
    assert "link_curto_invalido" in r["erros"]


def test_placeholder_com_link_real_e_rejeitado():
    texto = BASE_COM_LINK.replace("[Ver oferta na Shopee]",
                                   "[LINK AFILIADO: loja — produto] [Ver oferta na Shopee]")
    r = validar_bloco(texto, link_afiliado_curto=LINK_CURTO)
    assert "placeholder_com_link_real" in r["erros"]


def test_caixa_com_link_longo_e_rejeitada():
    import pytest
    from mkt_flow_p0.editorial_core_offline import gerar_corpo_wordpress

    article = {
        "schema_version": "1.0", "article_id": "rss_teste123",
        "status": "aguardando_revisao", "title": "Titulo do artigo",
        "seo": {"title": "Titulo SEO", "description": "Descricao SEO do artigo",
                "slug": "titulo-do-artigo"},
        "sources": [{"name": "Fonte X", "url": "https://exemplo.com.br/x"}],
        "claims": [], "review": {"approved": False}, "related_articles": [],
    }
    caixa = ('<div><img src="https://conexotech.com.br/wp-content/uploads/produto.jpg" '
             'alt="Produto" style="width:150px;"><div>'
             '<p><strong>Valor anunciado: R$ 1.579,00</strong> (leitura de 09/12/2026).</p>'
             '<p><a href="https://shopee.com.br/produto/123/456" rel="sponsored" '
             'target="_blank">Ver oferta</a></p>'
             '<p>Link de afiliado — comissao.</p></div></div>')
    with pytest.raises(ValueError):
        gerar_corpo_wordpress(article, ("conteudo editorial " * 120) + "\n" + caixa)


def test_sem_disclosure_e_rejeitado():
    ruim = BASE.replace("A ConexoTech pode receber comissão se você comprar por este link.",
                        "Confira a oferta.")
    assert "disclosure_ausente" in validar_bloco(ruim)["erros"]


def test_preco_inventado_e_rejeitado():
    ruim = BASE + "\nPreço: R$ 1.299,00."
    assert "preco_inventado" in validar_bloco(ruim)["erros"]


def test_bloco_entra_no_redator_quando_solicitado(monkeypatch):
    import json
    from types import SimpleNamespace
    import mkt_flow_p0.rewriter as R
    import mkt_flow_p0.affiliate_block as A

    payload = {
        "titulo_seo": "Titulo de teste com palavra chave",
        "meta_description": "d" * 150,
        "slug": "titulo-teste",
        "tags": ["tech"],
        "texto_markdown": "conteudo reescrito " * 120,
    }
    resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=20),
    )
    client = SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=lambda **kw: resp)))
    monkeypatch.setattr(R, "_get_client", lambda: (client, ""))
    monkeypatch.setattr(A, "gerar_bloco", lambda **kw: {
        "status": "PASS", "generation_status": "PASS", "modelo": "fake/modelo",
        "prompt_sha256": "p", "content_sha256": "c",
        "texto_markdown": BASE, "validacao": {"valido": True, "erros": []},
        "provider_budget": {},
    })
    brief = {
        "genre": "noticia",
        "reader": "Leitores que precisam interpretar documentação técnica disponível.",
        "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
        "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
        "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
        "limits": "Não inventar testes próprios, preços, medições ou experiências de uso.",
    }
    r = R.reescrever_materia("Original", "palavra " * 150, fonte_nome="X",
                             url_fonte="https://x.com/a", editorial_brief=brief,
                             incluir_bloco_afiliado=True)
    assert "erro" not in r
    assert "Onde comprar" in r["texto_markdown"]
    assert r["bloco_afiliado"]["modelo"] == "fake/modelo"


def test_gerar_bloco_substitui_marcador_pelo_link_verificado(monkeypatch):
    import json
    from types import SimpleNamespace
    import mkt_flow_p0.affiliate_block as A
    import mkt_flow_p0.rewriter as R

    texto_modelo = ("## Onde comprar\n\n"
                    "[Ver oferta na Shopee](__LINK_AFILIADO_CURTO__)\n\n"
                    "A ConexoTech pode receber comissão se você comprar por este link.\n")
    resp = SimpleNamespace(choices=[SimpleNamespace(
        message=SimpleNamespace(content=json.dumps(
            {"titulo_secao": "Onde comprar", "texto_markdown": texto_modelo})))])
    monkeypatch.setattr(R, "_get_client", lambda: (object(), ""))
    monkeypatch.setattr(A, "modelo_disponivel", lambda client, pref=None: "fake/modelo")
    monkeypatch.setattr(A, "chamar_json", lambda client, **kw: {"response": resp})
    brief = {
        "genre": "noticia",
        "reader": "Leitores que precisam interpretar documentação técnica disponível.",
        "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
        "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
        "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
        "limits": "Não inventar testes próprios, preços, medições ou experiências de uso.",
    }
    r = A.gerar_bloco(titulo="Titulo", briefing=brief, limits=brief["limits"],
                      link_afiliado_curto=LINK_CURTO)
    assert r["status"] == "PASS"
    assert LINK_CURTO in r["texto_markdown"]
    assert "__LINK_AFILIADO_CURTO__" not in r["texto_markdown"]


def test_gerar_bloco_repara_uma_vez_quando_provedor_falha(monkeypatch):
    import json
    from types import SimpleNamespace
    import mkt_flow_p0.affiliate_block as A
    import mkt_flow_p0.rewriter as R

    def _resp(texto):
        return {"response": SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=json.dumps(
                {"titulo_secao": "Onde comprar", "texto_markdown": texto})))])}

    chamadas = {"n": 0}

    def _chamar(client, **kw):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            return _resp("## Onde comprar\n\nSem link aqui.\n\n"
                         "A ConexoTech pode receber comissão.\n")
        return _resp("## Onde comprar\n\n[Ver oferta na Shopee](__LINK_AFILIADO_CURTO__)\n\n"
                     "A ConexoTech pode receber comissão se você comprar por este link.\n")

    monkeypatch.setattr(R, "_get_client", lambda: (object(), ""))
    monkeypatch.setattr(A, "modelo_disponivel", lambda client, pref=None: "fake/modelo")
    monkeypatch.setattr(A, "chamar_json", _chamar)
    brief = {
        "genre": "noticia",
        "reader": "Leitores que precisam interpretar documentação técnica disponível.",
        "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
        "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
        "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
        "limits": "Não inventar testes próprios, preços, medições ou experiências de uso.",
    }
    r = A.gerar_bloco(titulo="Titulo", briefing=brief, limits=brief["limits"],
                      link_afiliado_curto=LINK_CURTO)
    assert r["status"] == "PASS"
    assert chamadas["n"] == 2
    assert LINK_CURTO in r["texto_markdown"]


def test_flag_e_opcional_e_desligada_por_padrao():
    import inspect
    import mkt_flow_p0.rewriter as R
    import pipeline_rss as P

    assert inspect.signature(R.reescrever_materia).parameters[
        "incluir_bloco_afiliado"].default is False
    assert inspect.signature(P.processar_item).parameters[
        "incluir_bloco_afiliado"].default is False
    assert inspect.signature(R.reescrever_materia).parameters[
        "link_afiliado_curto"].default == ""
    assert inspect.signature(P.processar_item).parameters[
        "link_afiliado_curto"].default == ""


def test_usa_llm_client_direto_sem_fachada():
    """O consumidor importa do adaptador unico, nao da fachada provider_budget."""
    import inspect
    import mkt_flow_p0.affiliate_block as A
    import mkt_flow_p0.llm_client as LC

    assert A.BUDGET is LC.BUDGET
    assert A.chamar_json is LC.chamar_json
    assert A.modelo_disponivel is LC.modelo_disponivel
    assert "provider_budget import" not in inspect.getsource(A)


def test_gerar_bloco_preserva_erro_do_provedor(monkeypatch):
    import mkt_flow_p0.affiliate_block as A
    import mkt_flow_p0.rewriter as R

    monkeypatch.setattr(R, "_get_client", lambda: (object(), ""))
    monkeypatch.setattr(A, "modelo_disponivel", lambda client, pref=None: "fake/modelo")
    monkeypatch.setattr(A, "chamar_json", lambda client, **kw: {
        "erro": "Limite de quota do provedor atingido (429); preservar insumos.",
        "error_code": "PROVIDER_RATE_LIMIT",
        "limit_scope": "requests_per_day",
    })
    brief = {"genre": "noticia", "reader": "Leitor", "need": "Entender a oferta",
             "angle": "Documentar", "contribution": "Contexto",
             "limits": "Nao inventar preco."}
    r = A.gerar_bloco(titulo="Titulo", briefing=brief, limits=brief["limits"])
    assert r["status"] == "BLOQUEADO"
    assert r["erro"].startswith("Limite de quota")
    assert r["error_code"] == "PROVIDER_RATE_LIMIT"
    assert r["prompt_sha256"]
    assert "texto_markdown" not in r
