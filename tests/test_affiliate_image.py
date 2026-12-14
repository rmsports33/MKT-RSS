from __future__ import annotations

import json
from pathlib import Path

import pytest

from mkt_flow_p0.image_protocol import (
    affiliate_image_figure, manufacturer_image_figure, validate_affiliate_image,
    validate_manufacturer_image, validate_resource, load_registry,
)


def _recurso():
    return {
        "id": "afiliado-teste",
        "source_type": "affiliate_program_image",
        "program": "shopee",
        "provider_item_id": "123",
        "source_page": "https://shopee.com.br/produto/123",
        "image_url": "https://down-br.img.susercontent.com/file/exemplo.jpg",
        "author": "Loja Teste",
        "license": "Programa de Afiliados Shopee",
        "license_url": load_registry()["licenses"]["Programa de Afiliados Shopee"]["url"],
        "checked_at": "2026-12-08",
        "alt": "Foto do produto",
        "caption": "Produto analisado.",
        "credit": "Imagem: Loja Teste / Shopee Afiliados",
        "rights_review": "DOCUMENTED_SOURCE_CHECK",
        "disclosure": "A ConexoTech pode receber comissão se você comprar por este link.",
    }


def test_figura_valida_e_aceita():
    assert validate_affiliate_image(_recurso())["program"] == "shopee"


def test_nunca_pode_ser_capa():
    with pytest.raises(ValueError, match="IMAGE_AFFILIATE_FIGURE_ONLY"):
        validate_resource(_recurso())


def test_dominio_fora_da_lista_e_rejeitado():
    r = _recurso()
    r["source_page"] = "https://unsplash.com/photos/x"
    with pytest.raises(ValueError, match="IMAGE_AFFILIATE_SOURCE_NOT_ALLOWED"):
        validate_affiliate_image(r)


def test_sem_proveniencia_e_rejeitado():
    r = _recurso()
    r["rights_review"] = ""
    with pytest.raises(ValueError, match="IMAGE_AFFILIATE_PROVENANCE_INCOMPLETE"):
        validate_affiliate_image(r)


def test_figura_traz_disclosure():
    html = affiliate_image_figure(_recurso())
    assert "comissão" in html and "<figure>" in html and "https://" in html


def test_imagem_fabricante_legenda_padrao():
    r = {
        "id": "fabricante-9997",
        "image_url": "https://conexotech.com.br/wp-content/uploads/2026/12/9962-samsung-s5.jpg",
        "fabricante": "Samsung",
        "credit": "Samsung / Divulgação",
        "caption": "Imagem: Samsung/Divulgação",
        "license": "uso editorial nominativo",
        "origin_url": "https://www.samsung.com/br/monitors/x",
        "alt": "Monitor Samsung ViewFinity S5",
    }
    assert validate_manufacturer_image(r)["fabricante"] == "Samsung"
    html = manufacturer_image_figure(r)
    assert "Imagem: Samsung/Divulgação" in html and "<figure>" in html


def test_capa_existente_continua_valida():
    meta = json.loads((Path(__file__).resolve().parents[1] /
                       "output/issue102_artefato/metadata.json").read_text(encoding="utf-8"))
    assert validate_resource(meta["image_resource"])["license"] == "Unsplash License"
