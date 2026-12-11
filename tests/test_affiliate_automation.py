from __future__ import annotations

import mkt_flow_p0.affiliate_automation as auto


OFERTA = {
    "status": "VERIFICADO_API_OFICIAL",
    "nome": "Monitor Samsung ViewFinity S5 34 polegadas LS34C500GALMZD",
    "vendedor": "Loja Teste",
    "moeda": "BRL",
    "preco": "1579.00",
    "url": "https://shopee.com.br/product/42/777",
    "link_curto": "https://s.shopee.com.br/6VQ8AJbv9k",
    "imagem_url": "https://down-br.img.susercontent.com/file/exemplo.jpg",
    "data_captura": "2026-12-11",
    "origem": "api_oficial_shopee",
    "item_id": "777",
    "shop_id": "42",
}


def test_preparar_por_ids_nao_anexa_foto_da_shopee(monkeypatch):
    monkeypatch.setattr(auto.pc, "_coletar_shopee", lambda i, s: dict(OFERTA))
    r = auto.preparar_oferta_afiliada(item_id="777", shop_id="42")
    assert r["status"] == "PASS"
    assert r["link_curto"] == OFERTA["link_curto"]
    assert r["imagem_recurso"] is None
    assert r["imagem_status"] == "PENDENTE_IMAGEM_FABRICANTE"
    assert r["evidencia"]["imagem_shopee_anexada"] is False
    assert r["evidencia"]["preco"] == "1579.00"
    assert r["publication_authorized"] is False


def test_preparar_com_imagem_fabricante_anexa_oficial(monkeypatch):
    monkeypatch.setattr(auto.pc, "_coletar_shopee", lambda i, s: dict(OFERTA))
    r = auto.preparar_oferta_afiliada(
        item_id="777", shop_id="42",
        imagem_fabricante_url="https://conexotech.com.br/wp-content/uploads/2026/12/9962-samsung-s5.jpg",
        fabricante="Samsung", imagem_fabricante_media_id="9997",
        imagem_fabricante_origin_url="https://www.samsung.com/br/monitors/x")
    assert r["status"] == "PASS"
    assert r["imagem_status"] == "FABRICANTE_ANEXADA"
    assert r["imagem_fabricante"]["caption"] == "Imagem: Samsung/Divulgação"
    assert r["imagem_recurso"] is None


def test_sem_imagem_mantem_link_e_registra_pendencia(monkeypatch):
    oferta = {**OFERTA, "imagem_url": None}
    monkeypatch.setattr(auto.pc, "_coletar_shopee", lambda i, s: dict(oferta))
    r = auto.preparar_oferta_afiliada(item_id="777", shop_id="42")
    assert r["status"] == "PASS"
    assert r["imagem_recurso"] is None
    assert r["imagem_status"] == "PENDENTE_IMAGEM_FABRICANTE"


def test_link_invalido_bloqueia(monkeypatch):
    oferta = {**OFERTA, "link_curto": "https://shopee.com.br/produto/42/777"}
    monkeypatch.setattr(auto.pc, "_coletar_shopee", lambda i, s: dict(oferta))
    r = auto.preparar_oferta_afiliada(item_id="777", shop_id="42")
    assert r["status"] == "BLOQUEADO"
    assert r["motivo"] == "link_curto_invalido_ou_ausente"


def test_sem_identificadores_bloqueia():
    r = auto.preparar_oferta_afiliada()
    assert r["status"] == "BLOQUEADO"
    assert r["motivo"] == "identificadores_ausentes"


def test_busca_ambigua_bloqueia(monkeypatch):
    monkeypatch.setattr(auto.pc, "buscar_oferta_shopee_produto", lambda **kw: None)
    r = auto.preparar_oferta_afiliada(modelo="LS34C500GALMZD")
    assert r["motivo"] == "oferta_nao_homologada_ou_ambigua"


def test_handoff_embarca_imagem_e_evidencia_com_hash_valido():
    from mkt_flow_p0.editorial_identity import (
        atualizar_handoff_revisao, criar_handoff_chatgpt, validar_handoff_chatgpt)

    art = {
        "titulo_seo": "Monitor de teste com palavra chave",
        "meta_description": "d" * 150,
        "slug": "monitor-teste",
        "texto_markdown": "## Contexto\n\n" + ("documentacao oficial verificada. " * 20),
    }
    h = criar_handoff_chatgpt(art, url_fonte="https://developer.android.com/x",
                              fonte_nome="Android Developers")
    recurso = auto.montar_imagem_fabricante(
        imagem_url="https://conexotech.com.br/wp-content/uploads/2026/12/9962-samsung-s5.jpg",
        fabricante="Samsung", media_id="9997",
        origin_url="https://www.samsung.com/br/monitors/x")
    md = art["texto_markdown"] + (
        "\n\n## Onde comprar\n\n[Ver oferta](https://s.shopee.com.br/6VQ8AJbv9k)\n\n"
        "A ConexoTech pode receber comissão se você comprar por este link.\n")
    novo = atualizar_handoff_revisao(
        h, md, manufacturer_product_image=recurso,
        affiliate_offer={"programa": "shopee", "preco": "1579.00",
                         "data_captura": "2026-12-11", "link_host": "s.shopee.com.br"})
    assert novo["metadata"]["manufacturer_product_image"]["caption"] == "Imagem: Samsung/Divulgação"
    assert "affiliate_product_image" not in novo["metadata"]
    assert novo["metadata"]["affiliate_offer"]["preco"] == "1579.00"
    assert validar_handoff_chatgpt(novo)["valid"] is True


def test_pipeline_rejeita_imagem_afiliada_invalida_sem_gerar():
    import pipeline_rss as P

    r = P.processar_item({}, affiliate_product_image={"source_type": "affiliate_program_image"})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "imagem_afiliada_invalida"
    assert r["escreveu"] is False


def test_pipeline_rejeita_imagem_fabricante_invalida_sem_gerar():
    import pipeline_rss as P

    r = P.processar_item({}, manufacturer_product_image={"image_url": "http://exemplo.com/x.jpg"})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "imagem_fabricante_invalida"
    assert r["escreveu"] is False
