"""MCP do intake: ferramentas minimas, sem rede e sem publicar."""
from pathlib import Path

import pytest

from mkt_flow_p0 import intake_mcp as m

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "pautas" / "inbox" / "exemplo-evergreen-camera.intake.json"


@pytest.fixture(autouse=True)
def _ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("CONEXO_INTAKE_DB", str(tmp_path / "jobs.db"))
    monkeypatch.setenv("CONEXO_INTAKE_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("CONEXO_MCP_ROOTS", str(tmp_path))
    intake = tmp_path / "pauta.intake.json"
    intake.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    return intake


def test_submit_valida_e_cria_job(_ambiente):
    r = m.submit_package(str(_ambiente))
    assert r["job_id"].startswith("job_")
    assert r["status"] == "VALIDATED"
    assert r["idempotency_key"]
    # Reenvio da mesma pauta reaproveita o job.
    assert m.submit_package(str(_ambiente))["job_id"] == r["job_id"]


def test_caminho_fora_das_raizes_e_recusado():
    with pytest.raises(ValueError, match="raizes permitidas"):
        m._caminho(r"C:\Windows\System32\drivers\etc\hosts")


def test_fluxo_gerar_lint_auditar_plano(_ambiente, monkeypatch):
    job_id = m.submit_package(str(_ambiente))["job_id"]

    def fake_generate(intake_path, client, provider, out_dir, ledger,
                      max_tokens=4000):
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        md = out / "fake.md"
        md.write_text(
            "# Titulo de teste suficientemente longo\n\n"
            + ("Texto documental com claim citada [c1]. " * 12),
            encoding="utf-8")
        return {"status": "PENDING_HUMAN_REVIEW", "provider": provider,
                "model": "fake-model", "prompt_tokens": 1,
                "completion_tokens": 2, "estimated_cost_usd": None,
                "markdown_path": str(md), "reused": False}

    monkeypatch.setattr(m, "generate_from_intake", fake_generate)
    gerado = m.generate_article(job_id)
    assert gerado["status"] == "GENERATED"
    assert gerado["model"] == "fake-model"
    assert m.generate_article(job_id)["reused"] is True

    lint = m.lint_article(job_id)
    assert "counts" in lint and "fingerprint" in lint

    def fake_audit(client, provider, markdown, pkg, model=None,
                   writer_provider=None):
        return {"schema": "conexo-draft-review/1", "fingerprint": "a" * 64,
                "auditor_provider": provider, "auditor_model": model or "fake",
                "auditor_equals_writer": bool(
                    writer_provider and writer_provider == provider),
                "counts": {"BLOCKER": 0, "WARN": 1, "INFO": 0},
                "gate_eligible": True,
                "publication_authorized": False, "findings": []}

    monkeypatch.setattr(m, "audit_draft", fake_audit)
    auditado = m.audit_article(job_id, "groq", writer_provider="openrouter")
    assert auditado["auditor_equals_writer"] is False
    assert auditado["publication_authorized"] is False

    def fake_draft(**kwargs):
        assert kwargs.get("execute") is False
        return {"acao": "dry-run", "publication_authorized": False,
                "criaria": {"slug": "x"}}

    monkeypatch.setattr(m, "criar_rascunho_intake", fake_draft)
    plano = m.draft_plan(job_id)
    assert plano["acao"] == "dry-run"

    monkeypatch.setattr(m, "checar_estilo", lambda md, path=None: {
        "schema": "conexo-style/1", "total": 2,
        "publication_authorized": False})
    assert m.style_check(job_id)["total"] == 2

    monkeypatch.setattr(m, "coletar_snapshot", lambda *a, **k: (
        {"excerpt": {"raw": "x" * 70}},
        {"caption": {"raw": "Arte: ConexoTech"}}))
    monkeypatch.setattr(m, "avaliar_release",
                        lambda post, capa, aceite, fp: {
                            "fingerprint": fp, "passou": 2, "total": 4,
                            "pronto_para_publicar": False,
                            "publication_authorized": False})
    release = m.release_status(job_id, 1, 2)
    assert release["publication_authorized"] is False

    monkeypatch.setattr(m, "corrigir", lambda md, cli, prov, model=None, pkg=None: {
        "markdown": md, "aplicadas": [{"regra": "acentuacao"}],
        "descartadas": [], "revertido": ""})
    gramatica = m.grammar_fix(job_id, provider="groq")
    assert gramatica["aplicadas"] == 1
    assert gramatica["publication_authorized"] is False

    assert m.job_status(job_id)["status"] == "AUDITED_PASSED"


def test_nao_existe_ferramenta_de_publicacao():
    publicas = {n for n in dir(m) if not n.startswith("_")}
    for proibido in ("publish", "publicar", "schedule", "agendar", "shell"):
        assert proibido not in publicas
