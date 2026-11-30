"""Teste cruzado PHP → Python do registro assinado do Gate V1.

Executa o callback PHP real (com mocks) e valida o envelope com o verificador
Python real do MKT-RSS (editorial_trusted_review.verify_independent_review).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE))

from editorial_trusted_review import verify_independent_review, _canonical_bytes
from editorial_factual_certificate import draft_digest, issue_factual_certificate

CERT_KEY = b"c" * 40
REG_KEY = b"r" * 40
POST = {"id": 9906, "status": "draft", "title": "Artigo", "content": "<p>Texto</p>",
        "slug": "artigo", "categories": [10], "featured_media": 12}


def _php_envelope():
    """Executa o PHP isolado e devolve o envelope {record, signature}."""
    script = BASE / "tests" / "_registry_emit.php"
    code = subprocess.run(
        ["php", str(script)], cwd=str(BASE),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert code.returncode == 0, code.stderr
    return json.loads(code.stdout.strip().splitlines()[-1])


def _certificate(envelope):
    rec = envelope["record"]
    return issue_factual_certificate(
        POST,
        {"reviewer_id": rec["reviewer_id"], "review_type": "independent_human",
         "decision": "APROVADO",
         "evidence_refs": rec["evidence_refs"],
         "review_record_url": rec["review_record_url"]},
        CERT_KEY, now=100)


def test_python_valida_assinatura_produzida_pelo_php():
    env = _php_envelope()
    cert = _certificate(env)
    # O lookup devolve exatamente o envelope do PHP.
    out = verify_independent_review(
        POST, cert, CERT_KEY, lambda url: env, REG_KEY, now=150)
    assert out["verified"] is True, out


def test_python_rejeita_registro_alterado():
    env = _php_envelope()
    cert = _certificate(env)
    alterado = json.loads(json.dumps(env))
    alterado["record"]["draft_sha256"] = "0" * 64
    out = verify_independent_review(
        POST, cert, CERT_KEY, lambda url: alterado, REG_KEY, now=150)
    assert out["verified"] is False
    assert out["reason"] == "review_record_signature_invalid"


def test_python_rejeita_chave_errada():
    env = _php_envelope()
    cert = _certificate(env)
    out = verify_independent_review(
        POST, cert, CERT_KEY, lambda url: env, b"x" * 40, now=150)
    assert out["verified"] is False


def test_draft_sha256_php_coincide_com_python():
    env = _php_envelope()
    assert env["record"]["draft_sha256"] == draft_digest(POST)
