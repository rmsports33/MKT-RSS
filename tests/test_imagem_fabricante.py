"""Imagem oficial do fabricante: validação espelha a exceção documentada do Gate."""
import pytest

from mkt_flow_p0.image_protocol import (
    LICENCA_FABRICANTE_NOMINATIVO, credito_padrao_fabricante, validar_imagem_fabricante)

PAGINA = ("https://www.samsung.com/br/monitors/high-resolution/"
          "viewfinity-s5-s50gc-34-inch-ultra-wqhd-high-resolution-ls34c500galmzd/")


def _resource(**over):
    base = {
        "id": "samsung-s5-oficial",
        "source_page": PAGINA,
        "image_url": "https://images.samsung.com/is/image/samsung/p6pim/br/ls34c500galmzd/gallery/br-s5.jpg",
        "author": "Samsung",
        "license": LICENCA_FABRICANTE_NOMINATIVO,
        "license_url": PAGINA,
        "checked_at": "2026-12-11T00:00:00+00:00",
        "alt": "Monitor Samsung ViewFinity S5 34 polegadas de frente",
        "caption": "Imagem: Samsung/Divulgação — monitor em foto oficial do produto.",
        "credit": credito_padrao_fabricante("Samsung"),
    }
    base.update(over)
    return base


def test_credito_padrao_e_formato_concorrentes():
    assert credito_padrao_fabricante("Samsung") == "Imagem: Samsung/Divulgação"


def test_imagem_fabricante_valida():
    validada = validar_imagem_fabricante(_resource())
    assert validada["credit"] == "Imagem: Samsung/Divulgação"


def test_imagem_fabricante_rejeita_credito_fora_do_padrao():
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_resource(credit="Foto do fabricante"))


def test_imagem_fabricante_rejeita_origem_nao_oficial():
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_resource(
            source_page="https://loja-exemplo.com.br/monitor",
            license_url="https://loja-exemplo.com.br/monitor"))


def test_imagem_fabricante_rejeita_licenca_livre_falsa():
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_resource(license="CC0-1.0"))
