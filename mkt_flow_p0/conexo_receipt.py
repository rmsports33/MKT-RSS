"""Recibo editorial assinado (HMAC-SHA256) com a chave do Gate.

O Gate hoje confia num comentario JSON auto-declarado no corpo do post.
Este modulo assina o estado factual do artigo para que o verificador
possa provar quem o produziu. Nao publica, nao aprova e nao substitui
o Gate; a chave fica no executor, nunca no texto do artigo.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os

SCHEMA = "conexo-receipt/1"
CAMPOS = ("idempotency_key", "version_sha256", "package_sha256",
          "auditoria_sha256", "media_ids", "pendencias")
EXTRA = {"schema", "assinatura"}
CHAVE_ENV = "CONEXO_EDITORIAL_GATE_KEY"


class ReceiptError(RuntimeError):
    """Recibo fora do contrato: nao assina e nao verifica."""


def _canonico(dados: dict) -> bytes:
    return json.dumps(dados, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def _chave(chave=None) -> bytes:
    valor = chave if chave is not None else os.getenv(CHAVE_ENV, "")
    if not isinstance(valor, str) or len(valor.encode("utf-8")) < 32:
        raise ReceiptError("chave do Gate ausente ou curta")
    return valor.encode("utf-8")


def _corpo(recibo) -> dict:
    if not isinstance(recibo, dict):
        raise ReceiptError("recibo deve ser objeto")
    faltando = [c for c in CAMPOS if c not in recibo]
    if faltando:
        raise ReceiptError("recibo sem " + ", ".join(faltando))
    sobrando = set(recibo) - set(CAMPOS) - EXTRA
    if sobrando:
        raise ReceiptError("recibo com campo fora do contrato: "
                           + ", ".join(sorted(sobrando)))
    return {"schema": SCHEMA, **{c: recibo[c] for c in CAMPOS}}


def assinar(recibo: dict, chave: str | None = None) -> dict:
    """Devolve o recibo normalizado com a assinatura HMAC."""
    corpo = _corpo(recibo)
    corpo["assinatura"] = hmac.new(
        _chave(chave), _canonico(corpo), hashlib.sha256).hexdigest()
    return corpo


def verificar(recibo: dict, chave: str | None = None) -> bool:
    """Confere assinatura e contrato; qualquer duvida retorna False."""
    try:
        corpo = _corpo(recibo)
        assinatura = recibo.get("assinatura")
        if not isinstance(assinatura, str) or len(assinatura) != 64:
            return False
        esperado = hmac.new(
            _chave(chave), _canonico(corpo), hashlib.sha256).hexdigest()
        return hmac.compare_digest(assinatura, esperado)
    except ReceiptError:
        return False
