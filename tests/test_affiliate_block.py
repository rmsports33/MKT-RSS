from __future__ import annotations

from mkt_flow_p0.affiliate_block import validar_bloco

BASE = """## Onde comprar

[LINK AFILIADO: loja — produto]

A ConexoTech pode receber comissão se você comprar por este link. Isso não
altera o veredito nem os contras. Sem preço oficial divulgado e sem medição
própria do produto.
"""


def test_bloco_conforme_e_aceito():
    assert validar_bloco(BASE)["valido"] is True


def test_url_real_e_rejeitada():
    ruim = BASE.replace("[LINK AFILIADO: loja — produto]",
                        "[compre](https://shopee.com.br/produto)")
    assert "url_ou_esquema_presente" in validar_bloco(ruim)["erros"]


def test_sem_disclosure_e_rejeitado():
    ruim = BASE.replace("A ConexoTech pode receber comissão se você comprar por este link.",
                        "Confira a oferta.")
    assert "disclosure_ausente" in validar_bloco(ruim)["erros"]


def test_preco_inventado_e_rejeitado():
    ruim = BASE + "\nPreço: R$ 1.299,00."
    assert "preco_inventado" in validar_bloco(ruim)["erros"]
