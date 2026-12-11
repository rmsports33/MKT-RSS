#!/usr/bin/env python3
"""Automacao ate o pacote revisavel: oferta Shopee -> link curto + imagem.

Nao aprova, nao publica e nao escreve no WordPress. So prepara insumos
verificados (link curto real, preco datado, foto do produto do programa)
para o pipeline gerar o pacote pendente de revisao humana.

Falha fechada: sem credenciais, sem oferta unica, link invalido ou preco
incoerente => BLOQUEADO, sem inventar nada.
"""
from __future__ import annotations

from typing import Any, Optional

from mkt_flow_p0 import price_collector as pc
from mkt_flow_p0.affiliate_block import validar_link_curto_afiliado
from mkt_flow_p0.image_protocol import load_registry, validate_affiliate_image

LICENCA = "Programa de Afiliados Shopee"
DISCLOSURE = "A ConexoTech pode receber comissão se você comprar por este link."


def montar_recurso_imagem(oferta: dict, nome_produto: str) -> Optional[dict]:
    """Monta e valida a figura do produto; None quando a API nao deu imagem."""
    imagem = str(oferta.get("imagem_url") or "")
    if not imagem.startswith("https://"):
        return None
    licenca = load_registry()["licenses"][LICENCA]
    nome = nome_produto or oferta.get("nome", "")
    recurso = {
        "id": "afiliado-shopee-" + str(oferta.get("item_id", "")),
        "source_type": "affiliate_program_image",
        "program": "shopee",
        "provider_item_id": str(oferta.get("item_id", "")),
        "source_page": str(oferta.get("url", "")),
        "image_url": imagem,
        "author": str(oferta.get("vendedor", "")),
        "license": LICENCA,
        "license_url": licenca["url"],
        "checked_at": str(oferta.get("data_captura", "")),
        "alt": "Foto do produto " + nome + " obtida pela API oficial Shopee",
        "caption": "Produto analisado: " + nome + ".",
        "credit": "Imagem: " + str(oferta.get("vendedor", "")) + " / Shopee Afiliados",
        "rights_review": "DOCUMENTED_SOURCE_CHECK",
        "disclosure": DISCLOSURE,
        "shop_id": str(oferta.get("shop_id", "")),
        "data_captura": str(oferta.get("data_captura", "")),
    }
    return validate_affiliate_image(recurso)


def _evidencia(oferta: dict) -> dict:
    return {
        "programa": "shopee",
        "status": oferta.get("status"),
        "produto": oferta.get("nome"),
        "vendedor": oferta.get("vendedor"),
        "preco": oferta.get("preco"),
        "moeda": oferta.get("moeda"),
        "data_captura": oferta.get("data_captura"),
        "item_id": oferta.get("item_id"),
        "shop_id": oferta.get("shop_id"),
        "produto_url": oferta.get("url"),
        "link_host": "s.shopee.com.br",
        "link_modo": "curto_real_fornecido",
        "imagem_url_presente": bool(oferta.get("imagem_url")),
    }


def preparar_oferta_afiliada(*, item_id: str = "", shop_id: str = "",
                             termo: str = "", nome_esperado: str = "",
                             modelo: str = "") -> dict[str, Any]:
    """Busca a oferta e devolve link/imagem/evidencia prontos para o pipeline."""
    if str(item_id or "").strip() and str(shop_id or "").strip():
        oferta = pc._coletar_shopee(str(item_id).strip(), str(shop_id).strip())
        origem_busca = "item_shop"
    elif str(termo or nome_esperado or modelo or "").strip():
        oferta = pc.buscar_oferta_shopee_produto(
            termo_busca=str(termo or ""), nome_esperado=str(nome_esperado or ""),
            modelo=str(modelo or ""))
        origem_busca = "busca_produto"
    else:
        return {"status": "BLOQUEADO", "motivo": "identificadores_ausentes"}

    if not isinstance(oferta, dict):
        return {"status": "BLOQUEADO", "motivo": "oferta_nao_homologada_ou_ambigua",
                "origem_busca": origem_busca}
    link = str(oferta.get("link_curto") or "")
    if not validar_link_curto_afiliado(link):
        return {"status": "BLOQUEADO", "motivo": "link_curto_invalido_ou_ausente",
                "origem_busca": origem_busca}
    try:
        recurso = montar_recurso_imagem(oferta, str(modelo or nome_esperado or oferta.get("nome", "")))
    except (ValueError, KeyError, TypeError):
        return {"status": "BLOQUEADO", "motivo": "imagem_afiliada_invalida",
                "origem_busca": origem_busca}
    return {
        "status": "PASS",
        "origem_busca": origem_busca,
        "oferta": oferta,
        "link_curto": link,
        "imagem_recurso": recurso,
        "imagem_status": "ANEXADA" if recurso else "PENDENTE_API_SEM_IMAGEM",
        "evidencia": _evidencia(oferta),
        "wordpress_written": False,
        "publication_authorized": False,
    }
