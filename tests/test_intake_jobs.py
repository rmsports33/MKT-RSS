"""Fila local do intake: idempotencia, estados e nenhum segredo no banco."""
import pytest

from mkt_flow_p0 import intake_jobs as jobs


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("CONEXO_INTAKE_DB", str(tmp_path / "jobs.db"))
    return tmp_path / "jobs.db"


def test_cria_e_reaproveita_pela_idempotency_key():
    pkg = {"schema": "conexo-intake/1", "x": 1}
    j1 = jobs.criar_job(intake_path="pauta.json", pkg=pkg,
                       idempotency_key="evergreen-1")
    j2 = jobs.criar_job(intake_path="outra.json", pkg={"outro": True},
                       idempotency_key="evergreen-1")
    assert j1["id"] == j2["id"]
    assert j1["status"] == "VALIDATED"
    assert j1["package_sha256"] == jobs.package_sha256(pkg)


def test_atualiza_estado_e_lista():
    job = jobs.criar_job(intake_path="pauta.json", pkg={"x": 1},
                        idempotency_key="evergreen-2")
    atualizado = jobs.atualizar_job(job["id"], status="GENERATED",
                                   provider="groq", draft_path="d.md")
    assert atualizado["status"] == "GENERATED"
    assert atualizado["provider"] == "groq"
    assert jobs.obter_job(job["id"])["draft_path"] == "d.md"
    assert [j["id"] for j in jobs.listar_jobs()] == [job["id"]]


def test_campo_fora_da_lista_nao_e_atualizavel():
    job = jobs.criar_job(intake_path="pauta.json", pkg={"x": 1},
                        idempotency_key="evergreen-3")
    with pytest.raises(ValueError, match="nao atualizaveis"):
        jobs.atualizar_job(job["id"], segredo="nunca")
    with pytest.raises(ValueError, match="nada para atualizar"):
        jobs.atualizar_job(job["id"])


def test_job_inexistente():
    assert jobs.obter_job("job_nao_existe") is None
    with pytest.raises(KeyError):
        jobs.atualizar_job("job_nao_existe", status="FAILED")


def test_hash_do_pacote_e_deterministico():
    pkg = {"b": 2, "a": 1}
    assert jobs.package_sha256(pkg) == jobs.package_sha256({"a": 1, "b": 2})
    assert jobs.package_sha256(pkg) != jobs.package_sha256({"a": 1, "b": 3})


def test_caminho_padrao_do_banco_e_na_raiz_do_repo(monkeypatch):
    monkeypatch.delenv("CONEXO_INTAKE_DB", raising=False)
    caminho = jobs.caminho_db()
    assert caminho.is_absolute()
    assert "intake-pipeline-out" in str(caminho).replace("\\", "/")
