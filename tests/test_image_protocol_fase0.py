"""Fase 0 imagens (21/12/2026): regra unica de fabricante e licencas."""
from __future__ import annotations

import pytest

from mkt_flow_p0.image_protocol import (
    LICENCA_FABRICANTE_NOMINATIVO, load_registry, validar_imagem_fabricante,
    validate_manufacturer_image, validate_resource,
)


def _canonico(**kw):
    r = {
        "id": "fab-1",
        "source_page": "https://www.hisense.com.br/tv/qd6sf/",
        "image_url": "https://www.hisense.com.br/img/qd6sf.jpg",
        "author": "Hisense",
        "license": LICENCA_FABRICANTE_NOMINATIVO,
        "license_url": "https://www.hisense.com.br/tv/qd6sf/",
        "checked_at": "2026-12-21",
        "alt": "TV Hisense QD6SF",
        "caption": "Imagem: Hisense/Divulgação",
        "credit": "Imagem: Hisense/Divulgação",
    }
    r.update(kw)
    return r


def test_fabricante_generico_alem_de_samsung():
    assert validar_imagem_fabricante(_canonico())["author"] == "Hisense"


def test_fabricante_dominio_nao_registrado_rejeita():
    r = _canonico(source_page="https://loja-exemplo.com.br/produto",
                  license_url="https://loja-exemplo.com.br/produto")
    with pytest.raises(ValueError, match="IMAGE_FABRICANTE_ORIGEM_INVALIDA"):
        validar_imagem_fabricante(r)


def test_fabricante_autor_diverge_do_dominio_rejeita():
    with pytest.raises(ValueError, match="IMAGE_FABRICANTE_ORIGEM_INVALIDA"):
        validar_imagem_fabricante(_canonico(author="Samsung",
                                             credit="Imagem: Samsung/Divulgação",
                                             caption="Imagem: Samsung/Divulgação"))


def test_legado_tambem_exige_dominio_oficial():
    r = {
        "id": "fab-2", "image_url": "https://example.com/x.jpg",
        "fabricante": "Samsung", "credit": "Samsung / Divulgação",
        "caption": "Imagem: Samsung/Divulgação",
        "license": "uso editorial nominativo",
        "origin_url": "https://blog-exemplo.com/post",
    }
    with pytest.raises(ValueError, match="IMAGE_FABRICANTE_ORIGEM_INVALIDA"):
        validate_manufacturer_image(r)


def test_familias_cc_e_dominio_publico_no_registro():
    lic = load_registry()["licenses"]
    for nome in ("CC-BY-2.0", "CC-BY-3.0", "CC-BY-SA-2.0", "CC-BY-SA-3.0",
                 "Public Domain Mark 1.0"):
        assert lic[nome]["commercial_ok"] is True


def test_stock_cc_by_3_aceita():
    r = {
        "id": "stock-1", "source_page": "https://commons.wikimedia.org/wiki/File:X.jpg",
        "image_url": "https://upload.wikimedia.org/x.jpg", "author": "Autora",
        "license": "CC-BY-3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "checked_at": "2026-12-21", "alt": "Foto", "caption": "Foto: Autora",
        "credit": "Foto: Autora", "rights_review": "DOCUMENTED_SOURCE_CHECK",
    }
    assert validate_resource(r)["license"] == "CC-BY-3.0"


def test_amazon_registrado_como_nao_adotado():
    reg = load_registry()
    assert reg["affiliate_not_adopted"]["amazon"]["status"] == "not_adopted"
    assert "amazon.com.br" not in reg["affiliate_sources"]
