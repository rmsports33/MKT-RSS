"""Ponte auditor -> revisao substantiva: sempre PENDING/FAIL, nunca PASS."""
import json

from mkt_flow_p0.revisao_substantiva_pre import CRITERIOS, pre_avaliar

PKG = {"idempotency_key": "evergreen-teste-1"}
MD = "# Titulo\n\nTexto do artigo."


def _auditor(*findings, fingerprint="a" * 64):
    return {"fingerprint": fingerprint, "findings": list(findings)}


def _achado(rule, sev="WARN", evid="trecho"):
    return {"rule_id": rule, "severity": sev, "where": "secao",
            "evidence": evid, "suggested_fix": "corrija"}


def test_sem_relatorios_tudo_pendente_e_sem_pass():
    r = pre_avaliar(MD, PKG)
    assert set(r["criterios"]) == set(CRITERIOS)
    for item in r["criterios"].values():
        assert item["status"] == "PENDING"
        assert item["score"] is None
    assert r["resumo"]["PASS"] == 0
    assert r["publication_authorized"] is False


def test_bloqueador_vira_fail_com_trecho():
    r = pre_avaliar(MD, PKG, auditor=_auditor(
        _achado("FID-01", "BLOCKER", "1 polo na tabela")))
    assert r["criterios"]["source_limits"]["status"] == "FAIL"
    assert r["criterios"]["editorial_angle"]["status"] == "FAIL"
    assert "1 polo" in r["criterios"]["source_limits"]["excerpt"]
    assert r["criterios"]["source_limits"]["score"] is None


def test_aviso_vira_pendente():
    r = pre_avaliar(MD, PKG, auditor=_auditor(
        _achado("ATT-01", "WARN", "nota sem atribuicao")))
    assert r["criterios"]["voice"]["status"] == "PENDING"
    assert "ATT-01" in r["criterios"]["voice"]["reason"]


def test_linter_blocker_marca_limites_de_fonte():
    linter = {"fingerprint": "b" * 64,
              "findings": [_achado("intake.gate_blocker", "BLOCKER", "pacote")]}
    r = pre_avaliar(MD, PKG, linter=linter)
    assert r["criterios"]["source_limits"]["status"] == "FAIL"
    assert r["fingerprint"] == "b" * 64


def test_fingerprint_do_auditor_e_nunca_pass():
    r = pre_avaliar(MD, PKG, auditor=_auditor(fingerprint="c" * 64))
    assert r["fingerprint"] == "c" * 64
    assert all(i["status"] != "PASS" for i in r["criterios"].values())
    assert all(i["score"] is None for i in r["criterios"].values())
    json.dumps(r)  # serializavel
