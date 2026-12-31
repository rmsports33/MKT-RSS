"""Pipeline unico do intake: preflight de ambiente, trace de auditoria e
anexo obrigatorio do relatorio ao rascunho (fluxo unico, 27/12/2026)."""
import json
import subprocess
from pathlib import Path

import pytest

from mkt_flow_p0 import intake_pipeline as pl
from mkt_flow_p0.intake_wordpress import auditoria_sha256

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "pautas" / "inbox" / "exemplo-evergreen-camera.intake.json"

REPORT_PASS = {
    "schema": "conexo-draft-review/1",
    "auditor_provider": "openrouter",
    "auditor_model": "fake-auditor",
    "gate_eligible": True,
    "counts": {"BLOCKER": 0, "WARN": 0, "INFO": 0},
    "findings": [],
    "fingerprint": "f" * 64,
}


class C:
    def available(self, p):
        return p in ("groq", "openrouter")


def test_auditor_diferente_automatico():
    assert pl.pick_auditor(C(), "groq") == "openrouter"


def test_preflight_falta_chave_gate(monkeypatch):
    for var in ("WP_URL", "WP_USER", "WP_APP_PASSWORD"):
        monkeypatch.setenv(var, "x")
    monkeypatch.setenv("CONEXO_CORE", ".")
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.delenv("CONEXO_EDITORIAL_GATE_KEY", raising=False)
    with pytest.raises(RuntimeError, match="CONEXO_EDITORIAL_GATE_KEY"):
        pl._preflight_ambiente()


def test_preflight_exige_core_valido(monkeypatch, tmp_path):
    for var in ("WP_URL", "WP_USER", "WP_APP_PASSWORD"):
        monkeypatch.setenv(var, "x")
    monkeypatch.setenv("CONEXO_CORE", str(tmp_path / "nao-existe"))
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.setenv("CONEXO_EDITORIAL_GATE_KEY", "k" * 40)
    with pytest.raises(RuntimeError, match="CONEXO_CORE"):
        pl._preflight_ambiente()


def test_preflight_ok_com_ambiente_completo(monkeypatch, tmp_path):
    monkeypatch.setenv("WP_URL", "https://conexotech.com.br")
    monkeypatch.setenv("WP_USER", "u")
    monkeypatch.setenv("WP_APP_PASSWORD", "p")
    monkeypatch.setenv("CONEXO_CORE", str(tmp_path))
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.setenv("CONEXO_EDITORIAL_GATE_KEY", "k" * 40)
    monkeypatch.setattr(pl, "_core_confere_lock", lambda core: True)
    pl._preflight_ambiente()  # nao levanta


def test_preflight_rejeita_core_sem_arquivos_do_lock(monkeypatch, tmp_path):
    monkeypatch.setenv("WP_URL", "https://conexotech.com.br")
    monkeypatch.setenv("WP_USER", "u")
    monkeypatch.setenv("WP_APP_PASSWORD", "p")
    monkeypatch.setenv("CONEXO_CORE", str(tmp_path))  # diretorio vazio
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.setenv("CONEXO_EDITORIAL_GATE_KEY", "k" * 40)
    with pytest.raises(RuntimeError, match="CONEXO_CORE"):
        pl._preflight_ambiente()


def test_preflight_rejeita_wp_url_fora_allowlist(monkeypatch, tmp_path):
    monkeypatch.setenv("WP_URL", "https://exemplo.invalid")
    monkeypatch.setenv("WP_USER", "u")
    monkeypatch.setenv("WP_APP_PASSWORD", "p")
    monkeypatch.setenv("CONEXO_CORE", str(tmp_path))
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.setenv("CONEXO_EDITORIAL_GATE_KEY", "k" * 40)
    monkeypatch.setattr(pl, "_core_confere_lock", lambda core: True)
    with pytest.raises(RuntimeError, match="WP_URL"):
        pl._preflight_ambiente()


def test_core_confere_lock_direto_aceita_hash_certo(tmp_path, monkeypatch):
    import hashlib
    core = tmp_path / "core"
    (core / "scripts").mkdir(parents=True)
    (core / "AGENTS.md").write_text("diretriz", encoding="utf-8")
    (core / "scripts" / "editorial_write.py").write_text("# write", encoding="utf-8")
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"files": {
        "AGENTS.md": hashlib.sha256(b"diretriz").hexdigest()}}),
        encoding="utf-8")
    monkeypatch.setattr(pl, "LOCK_CORE", lock)
    assert pl._core_confere_lock(str(core)) is True

    (core / "AGENTS.md").write_text("adulterado", encoding="utf-8")
    assert pl._core_confere_lock(str(core)) is False

    (core / "AGENTS.md").unlink()
    assert pl._core_confere_lock(str(core)) is False


def _ambiente_completo(monkeypatch, tmp_path):
    monkeypatch.setenv("WP_URL", "https://conexotech.com.br")
    monkeypatch.setenv("WP_USER", "u")
    monkeypatch.setenv("WP_APP_PASSWORD", "p")
    monkeypatch.setenv("CONEXO_CORE", str(tmp_path))
    monkeypatch.setenv("CONEXO_ACTOR_ID", "4")
    monkeypatch.setenv("CONEXO_EDITORIAL_GATE_KEY", "k" * 40)
    monkeypatch.setattr(pl, "_core_confere_lock", lambda core: True)


def _fake_run_ok(cmd, **kwargs):
    class R:
        returncode = 0
        stdout = "{}"
        stderr = ""
    _fake_run_ok.last_cmd = cmd
    return R()


def test_run_anexa_auditoria_e_rastreia_no_ledger(monkeypatch, tmp_path):
    _ambiente_completo(monkeypatch, tmp_path)
    if not EXAMPLE.is_file():
        pytest.skip("exemplo de intake ausente")
    pkg_path = tmp_path / "pauta.intake.json"
    pkg_path.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "out"
    gen_md = out / "gen.md"
    gen_md.parent.mkdir(parents=True, exist_ok=True)
    gen_md.write_text(
        "# Titulo de teste suficientemente longo para o linter\n\n"
        + ("Texto documental com claim citada [c1]. " * 12), encoding="utf-8")

    monkeypatch.setattr(pl, "generate_from_intake",
                        lambda intake, client, provider, out_dir, ledger,
                        max_tokens=8000: {
                            "status": "PENDING_HUMAN_REVIEW",
                            "provider": provider, "model": "fake",
                            "prompt_tokens": 1, "completion_tokens": 2,
                            "estimated_cost_usd": None,
                            "markdown_path": str(gen_md), "reused": False})
    monkeypatch.setattr(pl, "lint_draft",
                        lambda markdown, pkg: {"counts": {"BLOCKER": 0},
                                               "fingerprint": "f" * 64})
    monkeypatch.setattr(pl, "correct",
                        lambda client, writer, auditor, markdown, pkg, **kw: {
                            "markdown": markdown, "cycles": 0,
                            "report": REPORT_PASS, "gate_ready": True,
                            "style_for_gate": [], "gate_blockers": []})
    monkeypatch.setattr(subprocess, "run", _fake_run_ok)

    result = pl.run(str(pkg_path), writer="groq", execute=True,
                    client=C(), out_dir=str(out))

    assert result["audit_status"] == "passed"
    assert result["auditoria_sha256"] == auditoria_sha256(REPORT_PASS)
    assert result["wordpress_ok"] is True
    # auditor.json gravado e o MESMO relatorio que foi anexado ao rascunho.
    auditor_json = json.loads((out / "auditor.json").read_text(encoding="utf-8"))
    assert auditor_json == REPORT_PASS
    # Subprocess anexa auditoria, ledger e rota de candidato auditado.
    cmd = _fake_run_ok.last_cmd
    assert "--execute" in cmd
    assert "--review-report" in cmd and str(out / "auditor.json") in cmd
    assert "--ledger" in cmd and str(out / "ledger.jsonl") in cmd
    assert "--permitir-pendente" in cmd
    # Trace de auditoria no ledger, com o hash que vai para o recibo.
    eventos = [json.loads(l) for l in
               (out / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip()]
    aud = [e for e in eventos if e["status"] == "AUDIT_PASSED"]
    assert len(aud) == 1
    assert aud[0]["auditoria_sha256"] == auditoria_sha256(REPORT_PASS)
    assert aud[0]["auditor_provider"] == "openrouter"


def test_run_falha_de_auditoria_deixa_rastro_e_para(monkeypatch, tmp_path):
    _ambiente_completo(monkeypatch, tmp_path)
    if not EXAMPLE.is_file():
        pytest.skip("exemplo de intake ausente")
    pkg_path = tmp_path / "pauta.intake.json"
    pkg_path.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "out"
    gen_md = out / "gen.md"
    gen_md.parent.mkdir(parents=True, exist_ok=True)
    gen_md.write_text("# Titulo\n\ntexto", encoding="utf-8")

    monkeypatch.setattr(pl, "generate_from_intake",
                        lambda *a, **k: {"markdown_path": str(gen_md),
                                         "provider": "groq", "model": "fake"})
    monkeypatch.setattr(pl, "lint_draft",
                        lambda markdown, pkg: {"counts": {"BLOCKER": 0}})

    def boom(*a, **k):
        raise RuntimeError("provedor indisponivel")

    monkeypatch.setattr(pl, "correct", boom)
    with pytest.raises(RuntimeError, match="indisponivel"):
        pl.run(str(pkg_path), writer="groq", execute=True,
               client=C(), out_dir=str(out))
    eventos = [json.loads(l) for l in
               (out / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip()]
    missing = [e for e in eventos if e["status"] == "AUDIT_MISSING"]
    assert len(missing) == 1
    assert missing[0]["wp_write"] is False
    assert missing[0]["markdown_path"] == str(gen_md)