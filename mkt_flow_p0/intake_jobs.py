"""Fila local de trabalhos do intake (SQLite, somente metadados).

Guarda pacote, estado e caminhos de recibos/relatorios. Nunca guarda
segredos: credenciais continuam no ambiente do motor, nao no banco.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

CAMPOS_ATUALIZAVEIS = frozenset({
    "status", "provider", "draft_path", "receipt_json", "linter_json",
    "auditor_json", "erro",
})
STATUS = ("VALIDATED", "GENERATED", "LINTED", "AUDITED", "AUDITED_PASSED",
          "AUDITED_FAILED", "DRAFT_PLANNED", "FAILED")


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


def caminho_db(db_path=None) -> Path:
    if db_path:
        return Path(db_path)
    # Raiz do repositorio, nao o cwd: cada ferramenta iniciada em outro
    # diretorio enxergava outra fila.
    raiz = Path(__file__).resolve().parents[1]
    return Path(os.getenv("CONEXO_INTAKE_DB")
                or raiz / "intake-pipeline-out" / "intake_jobs.db")


def package_sha256(pkg: dict) -> str:
    """Mesmo hash canonico usado pela geracao para idempotencia."""
    return hashlib.sha256(json.dumps(
        pkg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def conectar(db_path=None) -> sqlite3.Connection:
    caminho = caminho_db(db_path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=5000")
    con.execute("""CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        idempotency_key TEXT NOT NULL UNIQUE,
        intake_path TEXT NOT NULL,
        package_sha256 TEXT NOT NULL,
        status TEXT NOT NULL,
        provider TEXT,
        draft_path TEXT,
        receipt_json TEXT,
        linter_json TEXT,
        auditor_json TEXT,
        erro TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL)""")
    con.commit()
    return con


def criar_job(*, intake_path, pkg: dict, idempotency_key: str,
              db_path=None) -> dict:
    """Cria o job ou devolve o existente para a mesma idempotency_key."""
    con = conectar(db_path)
    try:
        job_id = "job_" + secrets.token_hex(8)
        agora = _agora()
        # Uma transacao IMMEDIATE: dois clientes simultaneos nao duplicam job
        # nem estouram o UNIQUE da idempotency_key.
        con.execute("BEGIN IMMEDIATE")
        con.execute(
            "INSERT OR IGNORE INTO jobs (id, idempotency_key, intake_path,"
            " package_sha256, status, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (job_id, idempotency_key, str(intake_path), package_sha256(pkg),
             "VALIDATED", agora, agora))
        con.commit()
        return dict(con.execute("SELECT * FROM jobs WHERE idempotency_key=?",
                                (idempotency_key,)).fetchone())
    finally:
        con.close()


def obter_job(job_id: str, db_path=None) -> dict | None:
    con = conectar(db_path)
    try:
        linha = con.execute("SELECT * FROM jobs WHERE id=?",
                            (job_id,)).fetchone()
        return dict(linha) if linha else None
    finally:
        con.close()


def atualizar_job(job_id: str, db_path=None, **campos) -> dict:
    invalidos = set(campos) - CAMPOS_ATUALIZAVEIS
    if invalidos:
        raise ValueError(f"campos nao atualizaveis: {sorted(invalidos)}")
    if not campos:
        raise ValueError("nada para atualizar")
    con = conectar(db_path)
    try:
        campos["updated_at"] = _agora()
        sets = ", ".join(f"{nome}=?" for nome in campos)
        con.execute(f"UPDATE jobs SET {sets} WHERE id=?",
                    (*campos.values(), job_id))
        con.commit()
        linha = con.execute("SELECT * FROM jobs WHERE id=?",
                            (job_id,)).fetchone()
        if linha is None:
            raise KeyError(f"job inexistente: {job_id}")
        return dict(linha)
    finally:
        con.close()


def listar_jobs(db_path=None, limite: int = 20) -> list:
    con = conectar(db_path)
    try:
        linhas = con.execute(
            "SELECT id, idempotency_key, status, provider, created_at, updated_at"
            " FROM jobs ORDER BY created_at DESC LIMIT ?", (int(limite),))
        return [dict(linha) for linha in linhas]
    finally:
        con.close()
