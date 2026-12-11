#!/usr/bin/env python3
"""Automacao ate o pacote revisavel: oferta Shopee -> link curto + imagem.

Nao aprova, nao publica e nao escreve no WordPress. So prepara insumos
verificados (link curto real, preco datado) para o pipeline gerar o pacote
pendente de revisao humana.

Imagem (regra do proprietario, 11/12/2026): nunca foto de vendedor/
marketplace. A automacao NAO anexa imageUrl da Shopee; usa somente imagem
oficial do fabricante informada/registrada, com legenda padrao
'Imagem: <Fabricante>/Divulgacao', origem e credito. Sem ela, o pacote sai
com imagem_status PENDENTE_IMAGEM_FABRICANTE (nunca inventada).

Falha fechada: sem credenciais, sem oferta unica, link invalido ou preco
incoerente => BLOQUEADO, sem inventar nada.
"""
from __future__ import annotations

from typing import Any, Optional

from mkt_flow_p0 import price_collector as pc
from mkt_flow_p0.affiliate_block import validar_link_curto_afiliado
from mkt_flow_p0.image_protocol import validate_manufacturer_image

LICENCA_PADRAO = "uso editorial nominativo"
DISCLOSURE = "A ConexoTech pode receber comissão se você comprar por este link."


def montar_recurso_imagem(oferta: dict, nome_produto: str) -> Optional[dict]:
    """Compatibilidade: foto da Shopee NAO e anexada (regra 11/12/2026)."""
    return None


def montar_imagem_fabricante(*, imagem_url: str = "", fabricante: str = "",
                             media_id: str = "", origin_url: str = "",
                             license_text: str = "", checked_at: str = "",
                             alt: str = "", nome_produto: str = "") -> Optional[dict]:
    """Monta e valida a imagem oficial do fabricante; None se faltar insumo."""
    url = str(imagem_url or "").strip()
    fab = str(fabricante or "").strip()
    if not url.startswith("https://") or not fab:
        return None
    recurso = {
        "id": "fabricante-" + (str(media_id) if str(media_id).strip() else "oficial"),
        "image_url": url,
        "fabricante": fab,
        "credit": fab + " / Divulgação",
        "caption": "Imagem: " + fab + "/Divulgação",
        "license": str(license_text or LICENCA_PADRAO).strip(),
        "origin_url": str(origin_url or "").strip(),
        "media_id": str(media_id or "").strip(),
        "checked_at": str(checked_at or "").strip(),
        "alt": str(alt or ("Imagem oficial do produto " + (nome_produto or fab))).strip(),
        "role": "figura_oferta",
    }
    return validate_manufacturer_image(recurso)


def _evidencia(oferta: dict, imagem_fabricante) -> dict:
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
        "imagem_shopee_anexada": False,
        "imagem_fabricante_presente": imagem_fabricante is not None,
    }


def preparar_oferta_afiliada(*, item_id: str = "", shop_id: str = "",
                             termo: str = "", nome_esperado: str = "",
                             modelo: str = "",
                             imagem_fabricante_url: str = "",
                             fabricante: str = "",
                             imagem_fabricante_media_id: str = "",
                             imagem_fabricante_origin_url: str = "",
                             imagem_fabricante_checked_at: str = "") -> dict[str, Any]:
    """Busca a oferta e devolve link/evidencia/imagem do fabricante prontos."""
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
        imagem_fabricante = montar_imagem_fabricante(
            imagem_url=imagem_fabricante_url, fabricante=fabricante,
            media_id=imagem_fabricante_media_id,
            origin_url=imagem_fabricante_origin_url,
            checked_at=imagem_fabricante_checked_at,
            nome_produto=str(modelo or nome_esperado or oferta.get("nome", "")))
    except (ValueError, KeyError, TypeError):
        return {"status": "BLOQUEADO", "motivo": "imagem_fabricante_invalida",
                "origem_busca": origem_busca}
    return {
        "status": "PASS",
        "origem_busca": origem_busca,
        "oferta": oferta,
        "link_curto": link,
        # Compatibilidade: o pipeline nao recebe mais figura da Shopee.
        "imagem_recurso": None,
        "imagem_fabricante": imagem_fabricante,
        "imagem_status": ("FABRICANTE_ANEXADA" if imagem_fabricante
                          else "PENDENTE_IMAGEM_FABRICANTE"),
        "evidencia": _evidencia(oferta, imagem_fabricante),
        "wordpress_written": False,
        "publication_authorized": False,
    }
