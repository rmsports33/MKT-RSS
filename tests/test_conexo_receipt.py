"""Recibo editorial assinado: HMAC, adulteracao e contrato fechado."""
import pytest

from mkt_flow_p0.conexo_receipt import ReceiptError, assinar, verificar

CHAVE = "k" * 40
BASE = {"idempotency_key": "evergreen-v5", "version_sha256": "a" * 64,
        "package_sha256": "b" * 64, "auditoria_sha256": "c" * 64,
        "media_ids": [10022, 10023], "pendencias": ["revisao humana"]}


def test_assina_e_verifica():
    r = assinar(BASE, CHAVE)
    assert r["schema"] == "conexo-receipt/1"
    assert len(r["assinatura"]) == 64
    assert verificar(r, CHAVE) is True


def test_adulteracao_invalida():
    r = assinar(BASE, CHAVE)
    for campo, valor in (("version_sha256", "d" * 64), ("media_ids", [1]),
                         ("pendencias", [])):
        adulterado = {**r, campo: valor}
        assert verificar(adulterado, CHAVE) is False


def test_chave_ausente_ou_curta_falha_fechado(monkeypatch):
    monkeypatch.delenv("CONEXO_EDITORIAL_GATE_KEY", raising=False)
    with pytest.raises(ReceiptError):
        assinar(BASE)
    assert verificar(assinar(BASE, CHAVE), "") is False
    with pytest.raises(ReceiptError):
        assinar(BASE, "curta")


def test_campo_fora_do_contrato_rejeita():
    with pytest.raises(ReceiptError):
        assinar({**BASE, "aprovado": True}, CHAVE)
    assert verificar({**assinar(BASE, CHAVE), "aprovado": True}, CHAVE) is False


def test_campo_obrigatorio_ausente_rejeita():
    sem_media = {k: v for k, v in BASE.items() if k != "media_ids"}
    with pytest.raises(ReceiptError):
        assinar(sem_media, CHAVE)
    assert verificar(sem_media, CHAVE) is False
