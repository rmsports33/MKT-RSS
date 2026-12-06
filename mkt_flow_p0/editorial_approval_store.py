"""Registro persistente de aprovações e rejeições editoriais.

Cada decisão está vinculada a article_id, version_id e version_sha256.
Não inventa identidade do operador: somente registra quando há identidade
autenticada e verificável. Não inclui aprovação no manifesto criptográfico
da versão. Uma aprovação de versão anterior não autoriza uma versão nova.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "conexo-editorial-approval/1"

DECISION_APPROVED = "APROVADO"
DECISION_REJECTED = "REJEITADO"
DECISION_PENDING = "PENDENTE"


def _timestamp_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validar_article_id(value: str, campo: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    if len(value) < 3 or len(value) > 64:
        raise ValueError(f"{campo}_INVALIDO")


def _validar_uuid(value: str, campo: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        raise ValueError(f"{campo}_INVALIDO")


def _validar_hash64(value: str, campo: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{campo}_INVALIDO")
    import re
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{campo}_INVALIDO")


def _conectar(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def inicializar_esquema(db_path: str) -> None:
    """Cria a tabela de decisões editoriais (idempotente)."""
    conn = _conectar(db_path)
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS conexo_editorial_decisions_v1 (
                decision_id TEXT PRIMARY KEY,
                article_id TEXT NOT NULL,
                version_id TEXT NOT NULL,
                version_number INTEGER NOT NULL,
                version_sha256 TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                decision TEXT NOT NULL,
                decided_at TEXT NOT NULL,
                operator_id TEXT,
                operator_name TEXT,
                evidence_ref TEXT,
                notes TEXT,
                FOREIGN KEY (article_id, version_id) REFERENCES
                    conexo_article_versions_v1(article_id, version_id)
            )"""
        )
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS
                ux_editorial_decision_version
            ON conexo_editorial_decisions_v1 (article_id, version_id, decision)"""
        )
        conn.commit()
    finally:
        conn.close()


def registrar_decisao(
    db_path: str,
    *,
    article_id: str,
    version_id: str,
    version_number: int,
    version_sha256: str,
    content_sha256: str,
    decision: str,
    operator_id: str | None = None,
    operator_name: str | None = None,
    evidence_ref: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra uma decisão editorial vinculada à versão exata.

    Rejeita se a versão não existe na persistência ou se os hashes divergem.
    """
    if decision not in (DECISION_APPROVED, DECISION_REJECTED):
        raise ValueError("DECISAO_INVALIDA")
    _validar_article_id(article_id, "ARTIGO_ID")
    _validar_uuid(version_id, "VERSION_ID")
    if not isinstance(version_number, int) or version_number < 1:
        raise ValueError("NUMERO_VERSAO_INVALIDO")
    _validar_hash64(version_sha256, "VERSION_SHA256")
    _validar_hash64(content_sha256, "CONTENT_SHA256")

    # Verificar se a versão existe na persistência e confere com os hashes.
    from mkt_flow_p0.editorial_versioning_store import buscar_versao
    persistida = buscar_versao(db_path, version_id)
    if persistida is None:
        raise ValueError("VERSAO_NAO_PERSISTIDA")
    if persistida["article_id"] != article_id:
        raise ValueError("ARTIGO_ID_DIVERGENTE")
    if persistida["version_sha256"] != version_sha256:
        raise ValueError("VERSION_SHA256_DIVERGENTE")
    if persistida["content_sha256"] != content_sha256:
        raise ValueError("CONTENT_SHA256_DIVERGENTE")

    # Não permitir aprovar versão anterior quando já existe versão nova.
    if decision == DECISION_APPROVED:
        from mkt_flow_p0.editorial_versioning_store import listar_versoes_artigo
        versoes = listar_versoes_artigo(db_path, article_id)
        if versoes:
            ultima = max(versoes, key=lambda v: v["version_number"])
            if ultima["version_id"] != version_id:
                raise ValueError("VERSAO_NAO_EH_ULTIMA")

    decision_id = str(uuid.uuid4())
    now = _timestamp_utc()
    conn = _conectar(db_path)
    try:
        conn.execute(
            """INSERT INTO conexo_editorial_decisions_v1
                (decision_id, article_id, version_id, version_number,
                 version_sha256, content_sha256, decision, decided_at,
                 operator_id, operator_name, evidence_ref, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                decision_id, article_id, version_id, version_number,
                version_sha256, content_sha256, decision, now,
                operator_id, operator_name, evidence_ref, notes,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "decision_id": decision_id,
        "article_id": article_id,
        "version_id": version_id,
        "version_number": version_number,
        "version_sha256": version_sha256,
        "content_sha256": content_sha256,
        "decision": decision,
        "decided_at": now,
        "operator_id": operator_id,
        "operator_name": operator_name,
        "evidence_ref": evidence_ref,
        "notes": notes,
    }


def buscar_decisao(db_path: str, article_id: str, version_id: str) -> dict[str, Any] | None:
    """Busca a decisão mais recente para uma versão específica."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT decision_id, article_id, version_id, version_number,
                  version_sha256, content_sha256, decision, decided_at,
                  operator_id, operator_name, evidence_ref, notes
             FROM conexo_editorial_decisions_v1
             WHERE article_id = ? AND version_id = ?
             ORDER BY decided_at DESC LIMIT 1""",
            (article_id, version_id),
        )
        row = cur.fetchone()
        if row is None:
            return None
        colunas = [d[0] for d in cur.description]
        return dict(zip(colunas, row))
    finally:
        conn.close()


def listar_decisoes_artigo(db_path: str, article_id: str) -> list[dict[str, Any]]:
    """Lista todas as decisões de um artigo, ordenadas por data."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT decision_id, article_id, version_id, version_number,
                  version_sha256, content_sha256, decision, decided_at,
                  operator_id, operator_name, evidence_ref, notes
             FROM conexo_editorial_decisions_v1
             WHERE article_id = ?
             ORDER BY decided_at DESC""",
            (article_id,),
        )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def decisao_ativa(db_path: str, article_id: str, version_id: str) -> str | None:
    """Retorna a decisão mais recente para uma versão, ou None se não houver."""
    decisao = buscar_decisao(db_path, article_id, version_id)
    if decisao is None:
        return None
    return decisao["decision"]
