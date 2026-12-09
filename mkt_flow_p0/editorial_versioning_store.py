"""Persistência de versões editoriais em SQLite descartável e Turso homologação.

Implementa a tabela ``conexo_article_versions_v1`` com proteção append-only
(triggers contra UPDATE e DELETE), transações atômicas para criação de versão
e validação de linhagem no código Python.

Suporta dois caminhos de persistência:
- SQLite local descartável (funções com sufixo _sqlite, padrão quando Turso
  não está configurado) — usado na Etapa 2A.
- Turso remoto de homologação (funções com sufixo _turso, usado quando
  TURSO_DATABASE_URL e TURSO_AUTH_TOKEN estão configurados) — Etapa 2B.

Este módulo NÃO modifica tabelas existentes
(``conexo_editorial_trace_v1``, ``rss_pautas``, etc.).

Integridade referencial: a tabela utiliza FOREIGN KEY composta
(article_id, parent_version_id) REFERENCES (article_id, version_id),
impondo no próprio banco que uma versão filha não aponte para uma versão
de outro artigo nem para uma versão inexistente. PRAGMA foreign_keys = ON
é aplicado em cada conexão SQLite.
"""

from __future__ import annotations

import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

from mkt_flow_p0.editorial_versioning import (
    LEGACY_UNLINKED,
    SCHEMA,
    classificar_registro,
    criar_primeira_versao,
    calcular_content_sha256,
    calcular_version_sha256,
    gerar_run_id,
    validar_versao,
    validar_vinculo_pai_filha,
)

from mkt_flow_p0.cloud_db import turso_enabled, turso_execute, turso_batch

# DDL da tabela de versões. Não inclui editorial_approved (tratado em etapa
# posterior, estrutura separada).
# A FK composta (article_id, parent_version_id) REFERENCES (article_id, version_id)
# é suportada por SQLite quando existe UNIQUE(article_id, version_id) na tabela
# referenciada.
CREATE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS conexo_article_versions_v1 (
    version_id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL,
    version_number INTEGER NOT NULL,
    parent_version_id TEXT,
    parent_version_sha256 TEXT,
    version_sha256 TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    run_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (article_id, parent_version_id)
        REFERENCES conexo_article_versions_v1(article_id, version_id)
)"""

# Constraints de unicidade (criadas como índices únicos para compatibilidade
# com SQLite via libSQL).
CREATE_UNIQUE_ARTICLE_NUMBER = """CREATE UNIQUE INDEX IF NOT EXISTS
    idx_article_version_number ON conexo_article_versions_v1(article_id, version_number)"""

CREATE_UNIQUE_ARTICLE_VERSION_ID = """CREATE UNIQUE INDEX IF NOT EXISTS
    idx_article_version_id ON conexo_article_versions_v1(article_id, version_id)"""

CREATE_UNIQUE_ARTICLE_VERSION_SHA = """CREATE UNIQUE INDEX IF NOT EXISTS
    idx_article_version_sha ON conexo_article_versions_v1(article_id, version_sha256)"""

# Triggers de proteção append-only.
TRIGGER_NO_UPDATE = """CREATE TRIGGER IF NOT EXISTS conexo_article_versions_no_update
BEFORE UPDATE ON conexo_article_versions_v1
BEGIN SELECT RAISE(ABORT, 'versao_imutavel_nao_pode_ser_alterada'); END"""

TRIGGER_NO_DELETE = """CREATE TRIGGER IF NOT EXISTS conexo_article_versions_no_delete
BEFORE DELETE ON conexo_article_versions_v1
BEGIN SELECT RAISE(ABORT, 'versao_imutavel_nao_pode_ser_excluida'); END"""


def _conectar(db_path: str) -> sqlite3.Connection:
    """Abre conexão SQLite com chaves estrangeiras habilitadas."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def inicializar_esquema(db_path: str) -> None:
    """Cria tabela, índices únicos e triggers de proteção (idempotente)."""
    conn = _conectar(db_path)
    try:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(CREATE_UNIQUE_ARTICLE_NUMBER)
        conn.execute(CREATE_UNIQUE_ARTICLE_VERSION_ID)
        conn.execute(CREATE_UNIQUE_ARTICLE_VERSION_SHA)
        conn.execute(TRIGGER_NO_UPDATE)
        conn.execute(TRIGGER_NO_DELETE)
        conn.commit()
    finally:
        conn.close()


def _buscar_versao_por_id(
    conn: sqlite3.Connection, version_id: str
) -> dict[str, Any] | None:
    """Busca uma versão pelo version_id."""
    cur = conn.execute(
        """SELECT version_id, article_id, version_number, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
           FROM conexo_article_versions_v1
           WHERE version_id = ?""",
        (version_id,),
    )
    row = cur.fetchone()
    if row is None:
        return None
    colunas = [d[0] for d in cur.description]
    return dict(zip(colunas, row))


def _ultima_versao_artigo(
    conn: sqlite3.Connection, article_id: str
) -> dict[str, Any] | None:
    """Busca a versão com maior número para o artigo informado."""
    cur = conn.execute(
        """SELECT version_id, version_number, article_id, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
           FROM conexo_article_versions_v1
           WHERE article_id = ?
           ORDER BY version_number DESC
           LIMIT 1""",
        (article_id,),
    )
    row = cur.fetchone()
    if row is None:
        return None
    colunas = [d[0] for d in cur.description]
    return dict(zip(colunas, row))


def _montar_versao_para_validacao(
    version_id: str,
    version_number: int,
    article_id: str,
    parent_version_id: str | None,
    parent_version_sha256: str | None,
    version_sha256: str,
    content_sha256: str,
    run_id: str,
    created_at: str,
    metadata: dict[str, Any],
    content: str,
) -> dict[str, Any]:
    """Monta dicionário compatível com validar_versao do editorial_versioning."""
    return {
        "schema": SCHEMA,
        "version_id": version_id,
        "version_number": version_number,
        "article_id": article_id,
        "parent_version_id": parent_version_id,
        "parent_version_sha256": parent_version_sha256,
        "content_sha256": content_sha256,
        "version_sha256": version_sha256,
        "run_id": run_id,
        "created_at": created_at,
        "metadata": metadata,
        "content": content,
    }


def criar_versao_persistida(
    article_id: str,
    content_markdown: str,
    run_id: str,
    db_path: str,
    *,
    parent_version_id: str | None = None,
    parent_version_sha256: str | None = None,
    metadata: dict[str, Any] | None = None,
    version_id: str | None = None,
    version_sha256: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Cria e persiste uma nova versão em transação atômica.

    Fluxo:
    1. Buscar última versão do artigo.
    2. Determinar próximo número sequencial.
    3. Validar integridade do pai (se houver).
    4. Validar identidade e hash do vínculo.
    5. Inserir a versão.
    6. Confirmar transação.

    Em qualquer falha, rollback integral.

    Retorna o dicionário da versão criada (sem o campo 'content' para evitar
    exposição desnecessária do corpo do artigo).
    """
    if not isinstance(article_id, str) or not article_id.strip():
        raise ValueError("ARTIGO_ID_INVALIDO")
    if not isinstance(content_markdown, str) or not content_markdown.strip():
        raise ValueError("MARKDOWN_VAZIO_OU_INVALIDO")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("RUN_ID_INVALIDO")

    content_sha = calcular_content_sha256(content_markdown)

    conn = _conectar(db_path)
    try:
        with conn:
            # BEGIN IMMEDIATE adquire um lock reservado imediatamente,
            # impedindo outros escritores de iniciar transação concorrente
            # no mesmo banco. Isso protege contra race conditions na
            # determinação do próximo número de versão.
            conn.execute("BEGIN IMMEDIATE")

            # Garante que o esquema existe (idempotente).
            conn.execute(CREATE_TABLE_SQL)
            conn.execute(CREATE_UNIQUE_ARTICLE_NUMBER)
            conn.execute(CREATE_UNIQUE_ARTICLE_VERSION_ID)
            conn.execute(CREATE_UNIQUE_ARTICLE_VERSION_SHA)
            conn.execute(TRIGGER_NO_UPDATE)
            conn.execute(TRIGGER_NO_DELETE)

            ultima = _ultima_versao_artigo(conn, article_id)

            if ultima is None:
                # Primeira versão: sem pai, número 1.
                if parent_version_id is not None or parent_version_sha256 is not None:
                    raise ValueError("PRIMEIRA_VERSAO_NAO_DEVE_TER_PAi")
                versao = criar_primeira_versao(
                    article_id, content_markdown, run_id,
                    metadata=metadata,
                    version_id=version_id,
                    created_at=created_at,
                )
                # Sempre recalcular version_sha256 a partir do manifesto
                # canônico construído internamente. Quando version_sha256 é
                # fornecido pelo chamador (do handoff), comparar com o
                # recalculado e rejeitar divergência. Nunca usar o valor
                # fornecido diretamente, pois o manifesto do handoff é diferente
                # do manifesto de persistência (metadados filtrados).
                versao_calculada_sha256 = calcular_version_sha256(versao)
                if version_sha256 is not None and version_sha256 != versao_calculada_sha256:
                    raise ValueError("VERSION_SHA256_DIVERGENTE")
                versao["version_sha256"] = versao_calculada_sha256
            else:
                # Versão subsequente: número sequencial, pai obrigatório.
                proximo_numero = ultima["version_number"] + 1

                # Determina o pai: usa o informado ou a última versão conhecida.
                if parent_version_id is not None:
                    pai_id = parent_version_id
                    pai_hash = (
                        parent_version_sha256
                        if parent_version_sha256 is not None
                        else ultima["version_sha256"]
                    )
                else:
                    pai_id = ultima["version_id"]
                    pai_hash = ultima["version_sha256"]

                # 1. O pai deve existir na tabela.
                pai_armazenado = _buscar_versao_por_id(conn, pai_id)
                if pai_armazenado is None:
                    raise ValueError("PAI_INEXISTENTE")

                # 2. O pai deve pertencer ao mesmo artigo.
                if pai_armazenado["article_id"] != article_id:
                    raise ValueError("PAI_APARTENCE_A_OUTRO_ARTIGO")

                # 3. O parent_version_sha256 deve ser o version_sha256 do pai.
                if pai_hash != pai_armazenado["version_sha256"]:
                    raise ValueError("PAI_HASH_DIVERGENTE")

                # 4. O pai deve ser a última versão conhecida do artigo.
                if pai_id != ultima["version_id"]:
                    raise ValueError("PAI_NAO_EH_ULTIMA_VERSAO_CONHECIDA")

                # Constrói a versão filha manualmente (sem depender do content do pai,
                # que não está armazenado na tabela).
                nova_version_id = version_id or str(uuid.uuid4())
                nova_created_at = created_at or datetime.now(timezone.utc).isoformat()

                versao = {
                    "schema": SCHEMA,
                    "version_id": nova_version_id,
                    "version_number": proximo_numero,
                    "article_id": article_id,
                    "parent_version_id": pai_id,
                    "parent_version_sha256": pai_hash,
                    "content_sha256": content_sha,
                    "version_sha256": "",  # preenchido abaixo
                    "run_id": run_id,
                    "created_at": nova_created_at,
                    "metadata": metadata if isinstance(metadata, dict) else {},
                    "content": content_markdown,
                }
                # Sempre recalcular version_sha256 a partir do manifesto canônico
                # da versão filha. Nunca confiar em um hash fornecido pelo
                # chamador sem validar contra o mesmo manifesto.
                versao_calculada_sha256 = calcular_version_sha256(versao)
                if version_sha256 is not None and version_sha256 != versao_calculada_sha256:
                    raise ValueError("VERSION_SHA256_DIVERGENTE")
                versao["version_sha256"] = versao_calculada_sha256

                # Valida a versão filha antes de inserir.
                relatorio = validar_versao(versao)
                if not relatorio["valid"]:
                    raise ValueError("VERSAO_FILHA_INVALIDA: " + ",".join(relatorio["errors"]))

            # Insere na tabela.
            conn.execute(
                """INSERT INTO conexo_article_versions_v1
                    (version_id, article_id, version_number, parent_version_id,
                     parent_version_sha256, version_sha256, content_sha256,
                     run_id, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    versao["version_id"],
                    versao["article_id"],
                    versao["version_number"],
                    versao["parent_version_id"],
                    versao["parent_version_sha256"],
                    versao["version_sha256"],
                    versao["content_sha256"],
                    versao["run_id"],
                    versao["created_at"],
                ),
            )

        # Fora do bloco `with conn:` (transação já commitada). Retorna versão
        # sem o conteúdo do artigo para evitar exposição desnecessária.
        resultado = {k: v for k, v in versao.items() if k != "content"}
        return resultado
    except sqlite3.IntegrityError as exc:
        # Constraints de unicidade ou chave estrangeira violadas.
        raise ValueError(f"INTEGRIDADE_BANCO: {exc}") from None
    finally:
        conn.close()


def buscar_versao(db_path: str, version_id: str) -> dict[str, Any] | None:
    """Busca uma versão pelo version_id. Retorna None se não existir."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT version_id, article_id, version_number, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
             FROM conexo_article_versions_v1
             WHERE version_id = ?""",
            (version_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        colunas = [d[0] for d in cur.description]
        return dict(zip(colunas, row))
    finally:
        conn.close()


def listar_versoes_artigo(db_path: str, article_id: str) -> list[dict[str, Any]]:
    """Lista todas as versões de um artigo, ordenadas por número."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT version_id, article_id, version_number, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
             FROM conexo_article_versions_v1
             WHERE article_id = ?
             ORDER BY version_number ASC""",
            (article_id,),
        )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def validar_cadeia_completa(db_path: str, article_id: str) -> dict[str, Any]:
    """Valida a cadeia completa de versões de um artigo.

    Verifica:
    - Número sequencial (1, 2, 3, ...).
    - parent_version_id aponta para a versão anterior.
    - parent_version_sha256 é o version_sha256 do pai.
    - version_sha256 tem formato válido.
    - content_sha256 tem formato válido.

    Nota: como o conteúdo do artigo não é armazenado nesta tabela, a validação
    de integridade criptográfica do manifesto (version_sha256 vs conteúdo)
    deve ser feita no módulo de versioning (editorial_versioning.py) quando o
    content estiver disponível.
    """
    versoes = listar_versoes_artigo(db_path, article_id)
    erros: list[str] = []

    if not versoes:
        return {"valid": True, "errors": [], "total": 0, "classificacao": LEGACY_UNLINKED}

    esperado_numero = 1
    pai_anterior: dict[str, Any] | None = None

    for versao in versoes:
        if versao["version_number"] != esperado_numero:
            erros.append(
                f"NUMERO_VERSAO_NAO_SEQUENCIAL: esperado {esperado_numero}, "
                f"encontrado {versao['version_number']}"
            )

        if pai_anterior is not None:
            if versao["parent_version_id"] != pai_anterior["version_id"]:
                erros.append("PARENT_VERSION_ID_DIVERGENTE")
            if versao["parent_version_sha256"] != pai_anterior["version_sha256"]:
                erros.append("PAI_HASH_DIVERGENTE")

        # Validações de formato (não requerem o content do artigo).
        version_id = versao.get("version_id")
        if not isinstance(version_id, str) or not version_id.strip():
            erros.append("VERSION_ID_INVALIDO")
        else:
            try:
                uuid.UUID(version_id)
            except (ValueError, AttributeError):
                erros.append("VERSION_ID_INVALIDO")

        numero = versao.get("version_number")
        if not isinstance(numero, int) or numero < 1:
            erros.append("NUMERO_VERSAO_INVALIDO")

        article_id_val = versao.get("article_id")
        if not isinstance(article_id_val, str) or not article_id_val.strip():
            erros.append("ARTIGO_ID_INVALIDO")

        content_sha = versao.get("content_sha256")
        if not isinstance(content_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", content_sha):
            erros.append("CONTENT_SHA256_INVALIDO")

        version_hash = versao.get("version_sha256")
        if not isinstance(version_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", version_hash):
            erros.append("VERSION_SHA256_INVALIDO")

        run_id = versao.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            erros.append("RUN_ID_INVALIDO")
        else:
            try:
                uuid.UUID(run_id)
            except (ValueError, AttributeError):
                erros.append("RUN_ID_INVALIDO")

        created_at = versao.get("created_at")
        if not isinstance(created_at, str) or not created_at.strip():
            erros.append("CREATED_AT_INVALIDO")
        else:
            try:
                dt = datetime.fromisoformat(created_at)
                if dt.tzinfo is None:
                    erros.append("CREATED_AT_INVALIDO")
            except (ValueError, AttributeError):
                erros.append("CREATED_AT_INVALIDO")

        # Valida o vínculo com o pai (já verificado acima pelos campos
        # parent_version_id e parent_version_sha256).
        # validar_vinculo_pai_filha não é usado aqui porque requer o content
        # do pai, que não está armazenado nesta tabela.

        pai_anterior = versao
        esperado_numero += 1

    return {
        "valid": len(erros) == 0,
        "errors": erros,
        "total": len(versoes),
        "classificacao": SCHEMA if versoes else LEGACY_UNLINKED,
    }


def verificar_triggers_ativos(db_path: str) -> dict[str, bool]:
    """Verifica se os triggers de proteção existem no banco."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT name FROM sqlite_master
             WHERE type = 'trigger'
               AND tbl_name = 'conexo_article_versions_v1'
               AND name IN ('conexo_article_versions_no_update',
                            'conexo_article_versions_no_delete')""",
        )
        nomes = {row[0] for row in cur.fetchall()}
        return {
            "no_update": "conexo_article_versions_no_update" in nomes,
            "no_delete": "conexo_article_versions_no_delete" in nomes,
        }
    finally:
        conn.close()


def classificar_registro_legado(db_path: str, article_id: str) -> str:
    """Classifica um artigo como LEGACY_UNLINKED se não tiver versões na tabela."""
    versoes = listar_versoes_artigo(db_path, article_id)
    if not versoes:
        return LEGACY_UNLINKED
    return SCHEMA


# ============================================================================
# Fase 4B — Vínculo persistente entre versão editorial e post WordPress
# ============================================================================

def inicializar_esquema_wp_link(db_path: str) -> None:
    """Cria as tabelas de vínculo WP↔versão e histórico de readbacks (idempotente).

    Tabelas:
    - conexo_wp_version_link_v1: associação entre um post WordPress e a versão
      editorial publicada nele. Um mesmo post pode ter múltiplos vínculos
      (histórico), portanto post_id não é UNIQUE isoladamente.
    - conexo_wp_readback_history_v1: histórico de eventos de readback, com hash
      esperado vs. recuperado, resultado da comparação e motivo de divergência.
    """
    conn = _conectar(db_path)
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS conexo_wp_version_link_v1 (
                link_id TEXT PRIMARY KEY,
                article_id TEXT NOT NULL,
                version_id TEXT NOT NULL,
                version_sha256 TEXT NOT NULL,
                post_id INTEGER NOT NULL,
                wp_status TEXT NOT NULL,
                wp_link TEXT,
                wp_content_sha256 TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT,
                operator_id TEXT,
                operator_name TEXT,
                notes TEXT,
                FOREIGN KEY (article_id, version_id) REFERENCES
                    conexo_article_versions_v1(article_id, version_id)
            )"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS
                idx_wp_link_post_id
            ON conexo_wp_version_link_v1 (post_id)"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS
                idx_wp_link_version_id
            ON conexo_wp_version_link_v1 (version_id)"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS
                idx_wp_link_article_id
            ON conexo_wp_version_link_v1 (article_id)"""
        )
        # Evita duplicidade exata da mesma associação (mesmo post + versão +
        # mesmo hash).
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS
                ux_wp_link_post_version_sha
            ON conexo_wp_version_link_v1 (post_id, version_id, version_sha256)"""
        )

        conn.execute(
            """CREATE TABLE IF NOT EXISTS conexo_wp_readback_history_v1 (
                event_id TEXT PRIMARY KEY,
                post_id INTEGER NOT NULL,
                article_id TEXT NOT NULL,
                version_id TEXT NOT NULL,
                version_sha256 TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                wp_content_sha256 TEXT NOT NULL,
                hash_match INTEGER NOT NULL,
                wp_status TEXT NOT NULL,
                divergence_reason TEXT,
                readback_at TEXT NOT NULL,
                operator_id TEXT,
                operator_name TEXT,
                notes TEXT
            )"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS
                idx_wp_readback_post_id
            ON conexo_wp_readback_history_v1 (post_id)"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS
                idx_wp_readback_readback_at
            ON conexo_wp_readback_history_v1 (readback_at)"""
        )
        conn.commit()
    finally:
        conn.close()


def registrar_vinculo_wp_versao(
    db_path: str,
    *,
    article_id: str,
    version_id: str,
    version_sha256: str,
    post_id: int,
    wp_status: str,
    wp_link: str | None = None,
    wp_content_sha256: str | None = None,
    operator_id: str | None = None,
    operator_name: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra um vínculo entre um post WordPress e uma versão editorial.

    Não sobrescreve vínculos anteriores do mesmo post: cada chamada cria um
    novo registro histórico. A unicidade é garantida pelo índice único sobre
    (post_id, version_id, version_sha256).
    """
    import re as _re

    _validar_article_id_local(article_id)
    _validar_uuid_local(version_id, "VERSION_ID")
    _validar_hash64_local(version_sha256, "VERSION_SHA256")
    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    if wp_status not in {"draft", "pending", "future", "publish"}:
        raise ValueError("WP_STATUS_INVALIDO")
    if wp_content_sha256 is not None:
        _validar_hash64_local(wp_content_sha256, "WP_CONTENT_SHA256")

    # Verifica que a versão existe na persistência e confere com os hashes.
    persistida = buscar_versao(db_path, version_id)
    if persistida is None:
        raise ValueError("VERSAO_NAO_PERSISTIDA")
    if persistida["article_id"] != article_id:
        raise ValueError("ARTIGO_ID_DIVERGENTE")
    if persistida["version_sha256"] != version_sha256:
        raise ValueError("VERSION_SHA256_DIVERGENTE")

    link_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = _conectar(db_path)
    try:
        conn.execute(
            """INSERT INTO conexo_wp_version_link_v1
                (link_id, article_id, version_id, version_sha256, post_id,
                 wp_status, wp_link, wp_content_sha256, created_at, updated_at,
                 operator_id, operator_name, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                link_id, article_id, version_id, version_sha256, post_id,
                wp_status, wp_link, wp_content_sha256, now, now,
                operator_id, operator_name, notes,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "link_id": link_id,
        "article_id": article_id,
        "version_id": version_id,
        "version_sha256": version_sha256,
        "post_id": post_id,
        "wp_status": wp_status,
        "wp_link": wp_link,
        "wp_content_sha256": wp_content_sha256,
        "created_at": now,
        "updated_at": now,
        "operator_id": operator_id,
        "operator_name": operator_name,
        "notes": notes,
    }


def buscar_vinculo_wp_por_post(db_path: str, post_id: int) -> dict[str, Any] | None:
    """Busca o vínculo mais recente para um post WordPress."""
    if not isinstance(post_id, int) or post_id <= 0:
        return None
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT link_id, article_id, version_id, version_sha256, post_id,
                  wp_status, wp_link, wp_content_sha256, created_at, updated_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_version_link_v1
             WHERE post_id = ?
             ORDER BY created_at DESC LIMIT 1""",
            (post_id,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        colunas = [d[0] for d in cur.description]
        return dict(zip(colunas, row))
    finally:
        conn.close()


def listar_vinculos_wp_por_artigo(db_path: str, article_id: str) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de um artigo."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT link_id, article_id, version_id, version_sha256, post_id,
                  wp_status, wp_link, wp_content_sha256, created_at, updated_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_version_link_v1
             WHERE article_id = ?
             ORDER BY created_at DESC""",
            (article_id,),
        )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def listar_vinculos_wp_por_versao(db_path: str, version_id: str) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de uma versão."""
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT link_id, article_id, version_id, version_sha256, post_id,
                  wp_status, wp_link, wp_content_sha256, created_at, updated_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_version_link_v1
             WHERE version_id = ?
             ORDER BY created_at DESC""",
            (version_id,),
        )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def listar_vinculos_wp_por_post(db_path: str, post_id: int) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de um post."""
    if not isinstance(post_id, int) or post_id <= 0:
        return []
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """SELECT link_id, article_id, version_id, version_sha256, post_id,
                  wp_status, wp_link, wp_content_sha256, created_at, updated_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_version_link_v1
             WHERE post_id = ?
             ORDER BY created_at DESC""",
            (post_id,),
        )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def registrar_evento_readback(
    db_path: str,
    *,
    post_id: int,
    article_id: str,
    version_id: str,
    version_sha256: str,
    content_sha256: str,
    wp_content_sha256: str,
    hash_match: bool,
    wp_status: str,
    divergence_reason: str | None = None,
    operator_id: str | None = None,
    operator_name: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra um evento de readback no histórico.

    O histórico nunca é silenciosamente substituído por consultas posteriores.
    """
    import re as _re

    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    _validar_article_id_local(article_id)
    _validar_uuid_local(version_id, "VERSION_ID")
    _validar_hash64_local(version_sha256, "VERSION_SHA256")
    _validar_hash64_local(content_sha256, "CONTENT_SHA256")
    _validar_hash64_local(wp_content_sha256, "WP_CONTENT_SHA256")
    if wp_status not in {"draft", "pending", "future", "publish"}:
        raise ValueError("WP_STATUS_INVALIDO")

    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = _conectar(db_path)
    try:
        conn.execute(
            """INSERT INTO conexo_wp_readback_history_v1
                (event_id, post_id, article_id, version_id, version_sha256,
                 content_sha256, wp_content_sha256, hash_match, wp_status,
                 divergence_reason, readback_at, operator_id, operator_name, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                event_id, post_id, article_id, version_id, version_sha256,
                content_sha256, wp_content_sha256, 1 if hash_match else 0,
                wp_status, divergence_reason, now,
                operator_id, operator_name, notes,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "event_id": event_id,
        "post_id": post_id,
        "article_id": article_id,
        "version_id": version_id,
        "version_sha256": version_sha256,
        "content_sha256": content_sha256,
        "wp_content_sha256": wp_content_sha256,
        "hash_match": hash_match,
        "wp_status": wp_status,
        "divergence_reason": divergence_reason,
        "readback_at": now,
        "operator_id": operator_id,
        "operator_name": operator_name,
        "notes": notes,
    }


def atualizar_wp_content_sha256_vinculo(
    db_path: str,
    post_id: int,
    wp_content_sha256: str,
) -> None:
    """Atualiza o wp_content_sha256 no vínculo mais recente de um post.

    Usado após um readback bem-sucedido para estabelecer a linha de base
    de comparação em readbacks subsequentes.
    """
    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    _validar_hash64_local(wp_content_sha256, "WP_CONTENT_SHA256")

    now = datetime.now(timezone.utc).isoformat()
    conn = _conectar(db_path)
    try:
        cur = conn.execute(
            """UPDATE conexo_wp_version_link_v1
               SET wp_content_sha256 = ?, updated_at = ?
               WHERE link_id = (
                   SELECT link_id FROM conexo_wp_version_link_v1
                   WHERE post_id = ?
                   ORDER BY created_at DESC LIMIT 1
               )""",
            (wp_content_sha256, now, post_id),
        )
        if cur.rowcount == 0:
            raise ValueError("VINCULO_WP_NAO_ENCONTRADO")
        conn.commit()
    finally:
        conn.close()


def listar_eventos_readback(db_path: str, post_id: int | None = None) -> list[dict[str, Any]]:
    """Lista eventos de readback, opcionalmente filtrados por post."""
    conn = _conectar(db_path)
    try:
        if post_id is not None:
            cur = conn.execute(
                """SELECT event_id, post_id, article_id, version_id,
                      version_sha256, content_sha256, wp_content_sha256,
                      hash_match, wp_status, divergence_reason, readback_at,
                      operator_id, operator_name, notes
                 FROM conexo_wp_readback_history_v1
                 WHERE post_id = ?
                 ORDER BY readback_at DESC""",
                (post_id,),
            )
        else:
            cur = conn.execute(
                """SELECT event_id, post_id, article_id, version_id,
                      version_sha256, content_sha256, wp_content_sha256,
                      hash_match, wp_status, divergence_reason, readback_at,
                      operator_id, operator_name, notes
                 FROM conexo_wp_readback_history_v1
                 ORDER BY readback_at DESC"""
            )
        colunas = [d[0] for d in cur.description]
        return [dict(zip(colunas, row)) for row in cur.fetchall()]
    finally:
        conn.close()


# ============================================================================
# Helpers locais (evita dependência circular com módulos de validação)
# ============================================================================

def _validar_article_id_local(value: str, campo: str = "ARTIGO_ID") -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    if len(value) < 3 or len(value) > 64:
        raise ValueError(f"{campo}_INVALIDO")


def _validar_uuid_local(value: str, campo: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        raise ValueError(f"{campo}_INVALIDO")


def _validar_hash64_local(value: str, campo: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{campo}_INVALIDO")
    import re as _re
    if not _re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{campo}_INVALIDO")


# ============================================================================
# Caminho Turso remoto (Etapa 2B — homologação)
# ============================================================================

def _turso_host() -> str:
    """Extrai o hostname da TURSO_DATABASE_URL."""
    url = (os.getenv("TURSO_DATABASE_URL") or "").strip()
    if not url:
        return ""
    if url.startswith("libsql://"):
        url = "https://" + url[len("libsql://"):]
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def _turso_allowed() -> bool:
    """Verifica se o Turso está configurado e o hostname é o de homologação."""
    expected = "mkt-rss-homolog-rmsports33.aws-ap-northeast-1.turso.io"
    return bool(turso_enabled() and _turso_host() == expected)


def _turso_execute_many(operacoes: list[dict]) -> dict:
    """Executa operações via turso_batch (BEGIN/COMMIT atômico).

    Cada operação: {"sql": str, "args": tuple}. Retorna {"resultados": [...]} ou
    {"erro": ..., "indice": i}.
    """
    if not operacoes:
        return {"resultados": [], "total": 0}
    return turso_batch(operacoes)


def inicializar_esquema_turso() -> dict:
    """Cria tabela, índices únicos e triggers de proteção no Turso (idempotente).

    Usa turso_batch para atomicidade. Se o Turso não suportar triggers ou
    FK composta, o erro será retornado e deverá ser tratado na Etapa 2B.
    """
    if not _turso_allowed():
        return {"ok": False, "reason": "TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED"}

    operacoes = [
        {"sql": CREATE_TABLE_SQL, "args": ()},
        {"sql": CREATE_UNIQUE_ARTICLE_NUMBER, "args": ()},
        {"sql": CREATE_UNIQUE_ARTICLE_VERSION_ID, "args": ()},
        {"sql": CREATE_UNIQUE_ARTICLE_VERSION_SHA, "args": ()},
        {"sql": TRIGGER_NO_UPDATE, "args": ()},
        {"sql": TRIGGER_NO_DELETE, "args": ()},
    ]
    return _turso_execute_many(operacoes)


def _buscar_versao_por_id_turso(version_id: str) -> dict[str, Any] | None:
    """Busca uma versão pelo version_id no Turso."""
    if not _turso_allowed():
        return None
    result = turso_execute(
        """SELECT version_id, article_id, version_number, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
           FROM conexo_article_versions_v1
           WHERE version_id = ?""",
        (version_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return None
    rows = result.get("rows") or []
    if len(rows) != 1:
        return None
    colunas = [
        "version_id", "article_id", "version_number", "parent_version_id",
        "parent_version_sha256", "version_sha256", "content_sha256",
        "run_id", "created_at",
    ]
    return dict(zip(colunas, rows[0]))


def _ultima_versao_artigo_turso(article_id: str) -> dict[str, Any] | None:
    """Busca a versão com maior número para o artigo no Turso."""
    if not _turso_allowed():
        return None
    result = turso_execute(
        """SELECT version_id, version_number, article_id, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
           FROM conexo_article_versions_v1
           WHERE article_id = ?
           ORDER BY version_number DESC
           LIMIT 1""",
        (article_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return None
    rows = result.get("rows") or []
    if not rows:
        return None
    colunas = [
        "version_id", "version_number", "article_id", "parent_version_id",
        "parent_version_sha256", "version_sha256", "content_sha256",
        "run_id", "created_at",
    ]
    dado = dict(zip(colunas, rows[0]))
    # Turso via HTTP retorna todos os valores como texto; converter version_number
    if dado.get("version_number") is not None:
        try:
            dado["version_number"] = int(dado["version_number"])
        except (ValueError, TypeError):
            dado["version_number"] = None
    return dado


def _montar_versao_para_validacao_turso(
    version_id: str,
    version_number: int,
    article_id: str,
    parent_version_id: str | None,
    parent_version_sha256: str | None,
    version_sha256: str,
    content_sha256: str,
    run_id: str,
    created_at: str,
    metadata: dict[str, Any],
    content: str,
) -> dict[str, Any]:
    """Monta dicionário compatível com validar_versao do editorial_versioning."""
    return {
        "schema": SCHEMA,
        "version_id": version_id,
        "version_number": version_number,
        "article_id": article_id,
        "parent_version_id": parent_version_id,
        "parent_version_sha256": parent_version_sha256,
        "content_sha256": content_sha256,
        "version_sha256": version_sha256,
        "run_id": run_id,
        "created_at": created_at,
        "metadata": metadata,
        "content": content,
    }


def criar_versao_persistida_turso(
    article_id: str,
    content_markdown: str,
    run_id: str,
    *,
    parent_version_id: str | None = None,
    parent_version_sha256: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Cria e persiste uma nova versão no Turso em transação atômica.

    Fluxo (tudo dentro de turso_batch com BEGIN/COMMIT):
    1. Buscar última versão do artigo.
    2. Determinar próximo número sequencial.
    3. Validar integridade do pai (se houver).
    4. Validar identidade e hash do vínculo.
    5. Inserir a versão.
    6. Confirmar transação (COMMIT do turso_batch).

    Em qualquer falha, rollback integral pelo turso_batch.

    Retorna o dicionário da versão criada (sem o campo 'content').
    """
    if not _turso_allowed():
        raise ValueError("TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED")
    if not isinstance(article_id, str) or not article_id.strip():
        raise ValueError("ARTIGO_ID_INVALIDO")
    if not isinstance(content_markdown, str) or not content_markdown.strip():
        raise ValueError("MARKDOWN_VAZIO_OU_INVALIDO")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("RUN_ID_INVALIDO")

    content_sha = calcular_content_sha256(content_markdown)

    # Buscar última versão (leitura fora da transação de escrita; aceitável
    # porque o UNIQUE(article_id, version_number) protege contra duplicados).
    ultima = _ultima_versao_artigo_turso(article_id)

    if ultima is None:
        if parent_version_id is not None or parent_version_sha256 is not None:
            raise ValueError("PRIMEIRA_VERSAO_NAO_DEVE_TER_PAi")
        versao = criar_primeira_versao(
            article_id, content_markdown, run_id,
            metadata=metadata,
        )
    else:
        proximo_numero = ultima["version_number"] + 1

        if parent_version_id is not None:
            pai_id = parent_version_id
            pai_hash = (
                parent_version_sha256
                if parent_version_sha256 is not None
                else ultima["version_sha256"]
            )
        else:
            pai_id = ultima["version_id"]
            pai_hash = ultima["version_sha256"]

        # 1. O pai deve existir na tabela.
        pai_armazenado = _buscar_versao_por_id_turso(pai_id)
        if pai_armazenado is None:
            raise ValueError("PAI_INEXISTENTE")

        # 2. O pai deve pertencer ao mesmo artigo.
        if pai_armazenado["article_id"] != article_id:
            raise ValueError("PAI_APARTENCE_A_OUTRO_ARTIGO")

        # 3. O parent_version_sha256 deve ser o version_sha256 do pai.
        if pai_hash != pai_armazenado["version_sha256"]:
            raise ValueError("PAI_HASH_DIVERGENTE")

        # 4. O pai deve ser a última versão conhecida do artigo.
        if pai_id != ultima["version_id"]:
            raise ValueError("PAI_NAO_EH_ULTIMA_VERSAO_CONHECIDA")

        nova_version_id = str(uuid.uuid4())
        nova_created_at = datetime.now(timezone.utc).isoformat()

        versao = {
            "schema": SCHEMA,
            "version_id": nova_version_id,
            "version_number": proximo_numero,
            "article_id": article_id,
            "parent_version_id": pai_id,
            "parent_version_sha256": pai_hash,
            "content_sha256": content_sha,
            "version_sha256": "",  # preenchido abaixo
            "run_id": run_id,
            "created_at": nova_created_at,
            "metadata": metadata if isinstance(metadata, dict) else {},
            "content": content_markdown,
        }
        versao["version_sha256"] = calcular_version_sha256(versao)

        relatorio = validar_versao(versao)
        if not relatorio["valid"]:
            raise ValueError("VERSAO_FILHA_INVALIDA: " + ",".join(relatorio["errors"]))

    # Inserir na tabela via turso_batch (BEGIN/COMMIT atômico).
    resultado_batch = _turso_execute_many([
        {
            "sql": """INSERT INTO conexo_article_versions_v1
                (version_id, article_id, version_number, parent_version_id,
                 parent_version_sha256, version_sha256, content_sha256,
                 run_id, created_at)
                VALUES (?,?,?,?,?,?,?,?,?)""",
            "args": (
                versao["version_id"],
                versao["article_id"],
                versao["version_number"],
                versao["parent_version_id"],
                versao["parent_version_sha256"],
                versao["version_sha256"],
                versao["content_sha256"],
                versao["run_id"],
                versao["created_at"],
            ),
        },
    ])

    if not isinstance(resultado_batch, dict) or "erro" in resultado_batch:
        raise ValueError(f"TURSO_INSERT_FALHOU: {resultado_batch.get('erro', 'erro desconhecido')}")

    # Readback: confirmar que a versão foi efetivamente persistida.
    buscada = _buscar_versao_por_id_turso(versao["version_id"])
    if buscada is None:
        raise ValueError("TURSO_READBACK_FALHOU: versao nao encontrada apos insercao")

    resultado = {k: v for k, v in versao.items() if k != "content"}
    return resultado


def buscar_versao_turso(version_id: str) -> dict[str, Any] | None:
    """Busca uma versão pelo version_id no Turso. Retorna None se não existir."""
    dado = _buscar_versao_por_id_turso(version_id)
    if dado is not None and dado.get("version_number") is not None:
        try:
            dado["version_number"] = int(dado["version_number"])
        except (TypeError, ValueError):
            dado["version_number"] = None
    return dado


def listar_versoes_artigo_turso(article_id: str) -> list[dict[str, Any]]:
    """Lista todas as versões de um artigo no Turso, ordenadas por número."""
    if not _turso_allowed():
        return []
    result = turso_execute(
        """SELECT version_id, article_id, version_number, parent_version_id,
                  parent_version_sha256, version_sha256, content_sha256,
                  run_id, created_at
           FROM conexo_article_versions_v1
           WHERE article_id = ?
           ORDER BY version_number ASC""",
        (article_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return []
    rows = result.get("rows") or []
    colunas = [
        "version_id", "article_id", "version_number", "parent_version_id",
        "parent_version_sha256", "version_sha256", "content_sha256",
        "run_id", "created_at",
    ]
    versoes = []
    for row in rows:
        dado = dict(zip(colunas, row))
        # Turso via HTTP retorna todos os valores como texto; converter version_number
        if dado.get("version_number") is not None:
            try:
                dado["version_number"] = int(dado["version_number"])
            except (ValueError, TypeError):
                dado["version_number"] = None
        versoes.append(dado)
    return versoes


def validar_cadeia_completa_turso(article_id: str) -> dict[str, Any]:
    """Valida a cadeia completa de versões de um artigo no Turso.

    Verifica número sequencial, vínculo pai-filha, e formato dos campos.
    Nota: content_sha256 vs conteúdo real não pode ser validado aqui porque o
    conteúdo não é armazenado na tabela.
    """
    versoes = listar_versoes_artigo_turso(article_id)
    erros: list[str] = []

    if not versoes:
        return {"valid": True, "errors": [], "total": 0, "classificacao": LEGACY_UNLINKED}

    esperado_numero = 1
    pai_anterior: dict[str, Any] | None = None

    for versao in versoes:
        if versao["version_number"] != esperado_numero:
            erros.append(
                f"NUMERO_VERSAO_NAO_SEQUENCIAL: esperado {esperado_numero}, "
                f"encontrado {versao['version_number']}"
            )

        if pai_anterior is not None:
            if versao["parent_version_id"] != pai_anterior["version_id"]:
                erros.append("PARENT_VERSION_ID_DIVERGENTE")
            if versao["parent_version_sha256"] != pai_anterior["version_sha256"]:
                erros.append("PAI_HASH_DIVERGENTE")

        version_id = versao.get("version_id")
        if not isinstance(version_id, str) or not version_id.strip():
            erros.append("VERSION_ID_INVALIDO")
        else:
            try:
                uuid.UUID(version_id)
            except (ValueError, AttributeError):
                erros.append("VERSION_ID_INVALIDO")

        numero = versao.get("version_number")
        if not isinstance(numero, int) or numero < 1:
            erros.append("NUMERO_VERSAO_INVALIDO")

        article_id_val = versao.get("article_id")
        if not isinstance(article_id_val, str) or not article_id_val.strip():
            erros.append("ARTIGO_ID_INVALIDO")

        content_sha = versao.get("content_sha256")
        if not isinstance(content_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", content_sha):
            erros.append("CONTENT_SHA256_INVALIDO")

        version_hash = versao.get("version_sha256")
        if not isinstance(version_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", version_hash):
            erros.append("VERSION_SHA256_INVALIDO")

        run_id = versao.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            erros.append("RUN_ID_INVALIDO")
        else:
            try:
                uuid.UUID(run_id)
            except (ValueError, AttributeError):
                erros.append("RUN_ID_INVALIDO")

        created_at = versao.get("created_at")
        if not isinstance(created_at, str) or not created_at.strip():
            erros.append("CREATED_AT_INVALIDO")
        else:
            try:
                dt = datetime.fromisoformat(created_at)
                if dt.tzinfo is None:
                    erros.append("CREATED_AT_INVALIDO")
            except (ValueError, AttributeError):
                erros.append("CREATED_AT_INVALIDO")

        pai_anterior = versao
        esperado_numero += 1

    return {
        "valid": len(erros) == 0,
        "errors": erros,
        "total": len(versoes),
        "classificacao": SCHEMA if versoes else LEGACY_UNLINKED,
    }


def verificar_triggers_ativos_turso() -> dict[str, bool]:
    """Verifica se os triggers de proteção existem no Turso.

    Nota: Turso via HTTP pode não expor sqlite_master da mesma forma que
    SQLite local. Se a consulta falhar, retorna False com motivo.
    """
    if not _turso_allowed():
        return {"no_update": False, "no_delete": False, "erro": "TURSO_NOT_ALLOWED"}
    result = turso_execute(
        """SELECT name FROM sqlite_master
         WHERE type = 'trigger'
           AND tbl_name = 'conexo_article_versions_v1'
           AND name IN ('conexo_article_versions_no_update',
                        'conexo_article_versions_no_delete')""",
        (),
    )
    if not isinstance(result, dict) or "erro" in result:
        return {
            "no_update": False,
            "no_delete": False,
            "erro": result.get("erro", "consulta_falhou") if isinstance(result, dict) else "erro_desconhecido",
        }
    rows = result.get("rows") or []
    nomes = {row[0] for row in rows}
    return {
        "no_update": "conexo_article_versions_no_update" in nomes,
        "no_delete": "conexo_article_versions_no_delete" in nomes,
    }


def classificar_registro_legado_turso(article_id: str) -> str:
    """Classifica um artigo como LEGACY_UNLINKED se não tiver versões no Turso."""
    versoes = listar_versoes_artigo_turso(article_id)
    if not versoes:
        return LEGACY_UNLINKED
    return SCHEMA


# ============================================================================
# Fase 4D.3 — Persistência Turso para vínculos WP↔versão e histórico de readback
# ============================================================================

# DDL para as tabelas de vínculo WP e histórico de readback (compatível com Turso/libSQL).
# Não incluem triggers de imutabilidade porque o histórico é append-only por natureza.
# A proteção de imutabilidade da linha de base (wp_content_sha256) é feita no código Python.

CREATE_WP_LINK_TABLE_SQL = """CREATE TABLE IF NOT EXISTS conexo_wp_version_link_v1 (
    link_id TEXT PRIMARY KEY,
    article_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_sha256 TEXT NOT NULL,
    post_id INTEGER NOT NULL,
    wp_status TEXT NOT NULL,
    wp_link TEXT,
    wp_content_sha256 TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    operator_id TEXT,
    operator_name TEXT,
    notes TEXT,
    FOREIGN KEY (article_id, version_id) REFERENCES
        conexo_article_versions_v1(article_id, version_id)
)"""

CREATE_WP_LINK_INDEX_POST_ID = """CREATE INDEX IF NOT EXISTS
    idx_wp_link_post_id
ON conexo_wp_version_link_v1 (post_id)"""

CREATE_WP_LINK_INDEX_VERSION_ID = """CREATE INDEX IF NOT EXISTS
    idx_wp_link_version_id
ON conexo_wp_version_link_v1 (version_id)"""

CREATE_WP_LINK_INDEX_ARTICLE_ID = """CREATE INDEX IF NOT EXISTS
    idx_wp_link_article_id
ON conexo_wp_version_link_v1 (article_id)"""

# Evita duplicidade exata da mesma associação (mesmo post + versão + mesmo hash).
CREATE_WP_LINK_UNIQUE_POST_VERSION_SHA = """CREATE UNIQUE INDEX IF NOT EXISTS
    ux_wp_link_post_version_sha
ON conexo_wp_version_link_v1 (post_id, version_id, version_sha256)"""

CREATE_READBACK_HISTORY_TABLE_SQL = """CREATE TABLE IF NOT EXISTS conexo_wp_readback_history_v1 (
    event_id TEXT PRIMARY KEY,
    post_id INTEGER NOT NULL,
    article_id TEXT NOT NULL,
    version_id TEXT NOT NULL,
    version_sha256 TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    wp_content_sha256 TEXT NOT NULL,
    hash_match INTEGER NOT NULL,
    wp_status TEXT NOT NULL,
    divergence_reason TEXT,
    readback_at TEXT NOT NULL,
    operator_id TEXT,
    operator_name TEXT,
    notes TEXT
)"""

CREATE_READBACK_HISTORY_INDEX_POST_ID = """CREATE INDEX IF NOT EXISTS
    idx_wp_readback_post_id
ON conexo_wp_readback_history_v1 (post_id)"""

CREATE_READBACK_HISTORY_INDEX_READBACK_AT = """CREATE INDEX IF NOT EXISTS
    idx_wp_readback_readback_at
ON conexo_wp_readback_history_v1 (readback_at)"""

# Triggers de proteção append-only para histórico de readback.
# Impede UPDATE e DELETE silenciosos - o histórico nunca pode ser alterado.
TRIGGER_READBACK_NO_UPDATE = """CREATE TRIGGER IF NOT EXISTS conexo_wp_readback_no_update
BEFORE UPDATE ON conexo_wp_readback_history_v1
BEGIN SELECT RAISE(ABORT, 'readback_historico_imutavel_nao_pode_ser_alterado'); END"""

TRIGGER_READBACK_NO_DELETE = """CREATE TRIGGER IF NOT EXISTS conexo_wp_readback_no_delete
BEFORE DELETE ON conexo_wp_readback_history_v1
BEGIN SELECT RAISE(ABORT, 'readback_historico_imutavel_nao_pode_ser_excluido'); END"""


def _turso_execute_many_wp_link(operacoes: list[dict]) -> dict:
    """Executa operações via turso_batch para tabelas WP link/readback."""
    if not _turso_allowed():
        return {"erro": "TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED", "ok": False}
    if not operacoes:
        return {"resultados": [], "total": 0, "ok": True}
    return turso_batch(operacoes)


def inicializar_esquema_wp_link_turso() -> dict:
    """Cria as tabelas de vínculo WP↔versão e histórico de readback no Turso (idempotente).

    Tabelas:
    - conexo_wp_version_link_v1: associação entre um post WordPress e a versão
      editorial publicada nele. Um mesmo post pode ter múltiplos vínculos
      (histórico), portanto post_id não é UNIQUE isoladamente.
    - conexo_wp_readback_history_v1: histórico de eventos de readback, com hash
      esperado vs. recuperado, resultado da comparação e motivo de divergência.

    Usa turso_batch para atomicidade.
    """
    if not _turso_allowed():
        return {"ok": False, "reason": "TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED"}

    operacoes = [
        {"sql": CREATE_WP_LINK_TABLE_SQL, "args": ()},
        {"sql": CREATE_WP_LINK_INDEX_POST_ID, "args": ()},
        {"sql": CREATE_WP_LINK_INDEX_VERSION_ID, "args": ()},
        {"sql": CREATE_WP_LINK_INDEX_ARTICLE_ID, "args": ()},
        {"sql": CREATE_WP_LINK_UNIQUE_POST_VERSION_SHA, "args": ()},
        {"sql": CREATE_READBACK_HISTORY_TABLE_SQL, "args": ()},
        {"sql": CREATE_READBACK_HISTORY_INDEX_POST_ID, "args": ()},
        {"sql": CREATE_READBACK_HISTORY_INDEX_READBACK_AT, "args": ()},
        # Triggers de proteção append-only para histórico de readback.
        {"sql": TRIGGER_READBACK_NO_UPDATE, "args": ()},
        {"sql": TRIGGER_READBACK_NO_DELETE, "args": ()},
    ]
    return _turso_execute_many_wp_link(operacoes)


def _validar_article_id_local_turso(value: str, campo: str = "ARTIGO_ID") -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    if len(value) < 3 or len(value) > 64:
        raise ValueError(f"{campo}_INVALIDO")


def _validar_uuid_local_turso(value: str, campo: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        raise ValueError(f"{campo}_INVALIDO")


def _validar_hash64_local_turso(value: str, campo: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{campo}_INVALIDO")
    import re as _re
    if not _re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"{campo}_INVALIDO")


def registrar_vinculo_wp_versao_turso(
    *,
    article_id: str,
    version_id: str,
    version_sha256: str,
    post_id: int,
    wp_status: str,
    wp_link: str | None = None,
    wp_content_sha256: str | None = None,
    operator_id: str | None = None,
    operator_name: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra um vínculo entre um post WordPress e uma versão editorial no Turso.

    Não sobrescreve vínculos anteriores do mesmo post: cada chamada cria um
    novo registro histórico. A unicidade é garantida pelo índice único sobre
    (post_id, version_id, version_sha256).
    """
    if not _turso_allowed():
        raise ValueError("TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED")

    _validar_article_id_local_turso(article_id)
    _validar_uuid_local_turso(version_id, "VERSION_ID")
    _validar_hash64_local_turso(version_sha256, "VERSION_SHA256")
    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    if wp_status not in {"draft", "pending", "future", "publish"}:
        raise ValueError("WP_STATUS_INVALIDO")
    if wp_content_sha256 is not None:
        _validar_hash64_local_turso(wp_content_sha256, "WP_CONTENT_SHA256")

    # Verifica que a versão existe na persistência e confere com os hashes.
    persistida = buscar_versao_turso(version_id)
    if persistida is None:
        raise ValueError("VERSAO_NAO_PERSISTIDA")
    if persistida["article_id"] != article_id:
        raise ValueError("ARTIGO_ID_DIVERGENTE")
    if persistida["version_sha256"] != version_sha256:
        raise ValueError("VERSION_SHA256_DIVERGENTE")

    link_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    operacoes = [{
        "sql": """INSERT INTO conexo_wp_version_link_v1
            (link_id, article_id, version_id, version_sha256, post_id,
             wp_status, wp_link, wp_content_sha256, created_at, updated_at,
             operator_id, operator_name, notes)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        "args": (
            link_id, article_id, version_id, version_sha256, post_id,
            wp_status, wp_link, wp_content_sha256, now, now,
            operator_id, operator_name, notes,
        ),
    }]

    resultado = _turso_execute_many_wp_link(operacoes)
    if not isinstance(resultado, dict) or "erro" in resultado:
        raise ValueError(f"TURSO_INSERT_FALHOU: {resultado.get('erro', 'erro desconhecido')}")

    # Readback: confirmar que o vínculo foi efetivamente persistido.
    buscado = buscar_vinculo_wp_por_post_turso(post_id)
    if buscado is None or buscado.get("link_id") != link_id:
        raise ValueError("TURSO_READBACK_FALHOU: vinculo nao encontrado apos insercao")

    return {
        "link_id": link_id,
        "article_id": article_id,
        "version_id": version_id,
        "version_sha256": version_sha256,
        "post_id": post_id,
        "wp_status": wp_status,
        "wp_link": wp_link,
        "wp_content_sha256": wp_content_sha256,
        "created_at": now,
        "updated_at": now,
        "operator_id": operator_id,
        "operator_name": operator_name,
        "notes": notes,
    }


def _normalizar_vinculo_wp(dado: dict[str, Any]) -> dict[str, Any]:
    """Turso devolve INTEGER como texto; restaura o tipo declarado no schema."""
    for campo in ("post_id", "version_number"):
        if dado.get(campo) is not None:
            try:
                dado[campo] = int(dado[campo])
            except (TypeError, ValueError):
                pass
    return dado


def buscar_vinculo_wp_por_post_turso(post_id: int) -> dict[str, Any] | None:
    """Busca o vínculo mais recente para um post WordPress no Turso."""
    if not _turso_allowed():
        return None
    if not isinstance(post_id, int) or post_id <= 0:
        return None
    result = turso_execute(
        """SELECT link_id, article_id, version_id, version_sha256, post_id,
              wp_status, wp_link, wp_content_sha256, created_at, updated_at,
              operator_id, operator_name, notes
         FROM conexo_wp_version_link_v1
         WHERE post_id = ?
         ORDER BY created_at DESC LIMIT 1""",
        (post_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return None
    rows = result.get("rows") or []
    if len(rows) != 1:
        return None
    colunas = [
        "link_id", "article_id", "version_id", "version_sha256", "post_id",
        "wp_status", "wp_link", "wp_content_sha256", "created_at", "updated_at",
        "operator_id", "operator_name", "notes",
    ]
    return _normalizar_vinculo_wp(dict(zip(colunas, rows[0])))


def listar_vinculos_wp_por_artigo_turso(article_id: str) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de um artigo no Turso."""
    if not _turso_allowed():
        return []
    result = turso_execute(
        """SELECT link_id, article_id, version_id, version_sha256, post_id,
              wp_status, wp_link, wp_content_sha256, created_at, updated_at,
              operator_id, operator_name, notes
         FROM conexo_wp_version_link_v1
         WHERE article_id = ?
         ORDER BY created_at DESC""",
        (article_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return []
    rows = result.get("rows") or []
    colunas = [
        "link_id", "article_id", "version_id", "version_sha256", "post_id",
        "wp_status", "wp_link", "wp_content_sha256", "created_at", "updated_at",
        "operator_id", "operator_name", "notes",
    ]
    return [_normalizar_vinculo_wp(dict(zip(colunas, row))) for row in rows]


def listar_vinculos_wp_por_versao_turso(version_id: str) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de uma versão no Turso."""
    if not _turso_allowed():
        return []
    result = turso_execute(
        """SELECT link_id, article_id, version_id, version_sha256, post_id,
              wp_status, wp_link, wp_content_sha256, created_at, updated_at,
              operator_id, operator_name, notes
         FROM conexo_wp_version_link_v1
         WHERE version_id = ?
         ORDER BY created_at DESC""",
        (version_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return []
    rows = result.get("rows") or []
    colunas = [
        "link_id", "article_id", "version_id", "version_sha256", "post_id",
        "wp_status", "wp_link", "wp_content_sha256", "created_at", "updated_at",
        "operator_id", "operator_name", "notes",
    ]
    return [_normalizar_vinculo_wp(dict(zip(colunas, row))) for row in rows]


def listar_vinculos_wp_por_post_turso(post_id: int) -> list[dict[str, Any]]:
    """Lista todos os vínculos WP de um post no Turso."""
    if not _turso_allowed():
        return []
    if not isinstance(post_id, int) or post_id <= 0:
        return []
    result = turso_execute(
        """SELECT link_id, article_id, version_id, version_sha256, post_id,
              wp_status, wp_link, wp_content_sha256, created_at, updated_at,
              operator_id, operator_name, notes
         FROM conexo_wp_version_link_v1
         WHERE post_id = ?
         ORDER BY created_at DESC""",
        (post_id,),
    )
    if not isinstance(result, dict) or "erro" in result:
        return []
    rows = result.get("rows") or []
    colunas = [
        "link_id", "article_id", "version_id", "version_sha256", "post_id",
        "wp_status", "wp_link", "wp_content_sha256", "created_at", "updated_at",
        "operator_id", "operator_name", "notes",
    ]
    return [_normalizar_vinculo_wp(dict(zip(colunas, row))) for row in rows]


def registrar_evento_readback_turso(
    *,
    post_id: int,
    article_id: str,
    version_id: str,
    version_sha256: str,
    content_sha256: str,
    wp_content_sha256: str,
    hash_match: bool,
    wp_status: str,
    divergence_reason: str | None = None,
    operator_id: str | None = None,
    operator_name: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra um evento de readback no histórico no Turso.

    O histórico nunca é silenciosamente substituído por consultas posteriores.
    """
    if not _turso_allowed():
        raise ValueError("TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED")

    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    _validar_article_id_local_turso(article_id)
    _validar_uuid_local_turso(version_id, "VERSION_ID")
    _validar_hash64_local_turso(version_sha256, "VERSION_SHA256")
    _validar_hash64_local_turso(content_sha256, "CONTENT_SHA256")
    _validar_hash64_local_turso(wp_content_sha256, "WP_CONTENT_SHA256")
    if wp_status not in {"draft", "pending", "future", "publish"}:
        raise ValueError("WP_STATUS_INVALIDO")

    versao = buscar_versao_turso(version_id)
    if versao is None:
        raise ValueError("VERSION_ID_INEXISTENTE")
    if (versao.get("article_id") != article_id
            or versao.get("version_sha256") != version_sha256
            or versao.get("content_sha256") != content_sha256):
        raise ValueError("VERSAO_DIVERGENTE_DO_EVENTO")

    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    operacoes = [{
        "sql": """INSERT INTO conexo_wp_readback_history_v1
            (event_id, post_id, article_id, version_id, version_sha256,
             content_sha256, wp_content_sha256, hash_match, wp_status,
             divergence_reason, readback_at, operator_id, operator_name, notes)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        "args": (
            event_id, post_id, article_id, version_id, version_sha256,
            content_sha256, wp_content_sha256, 1 if hash_match else 0,
            wp_status, divergence_reason, now,
            operator_id, operator_name, notes,
        ),
    }]

    resultado = _turso_execute_many_wp_link(operacoes)
    if not isinstance(resultado, dict) or "erro" in resultado:
        raise ValueError(f"TURSO_INSERT_FALHOU: {resultado.get('erro', 'erro desconhecido')}")

    # Readback: confirmar que o evento foi efetivamente persistido.
    eventos = listar_eventos_readback_turso(post_id=post_id)
    if not any(e.get("event_id") == event_id for e in eventos):
        raise ValueError("TURSO_READBACK_FALHOU: evento readback nao encontrado apos insercao")

    return {
        "event_id": event_id,
        "post_id": post_id,
        "article_id": article_id,
        "version_id": version_id,
        "version_sha256": version_sha256,
        "content_sha256": content_sha256,
        "wp_content_sha256": wp_content_sha256,
        "hash_match": hash_match,
        "wp_status": wp_status,
        "divergence_reason": divergence_reason,
        "readback_at": now,
        "operator_id": operator_id,
        "operator_name": operator_name,
        "notes": notes,
    }


def atualizar_wp_content_sha256_vinculo_turso(
    post_id: int,
    wp_content_sha256: str,
) -> None:
    """Atualiza o wp_content_sha256 no vínculo mais recente de um post no Turso.

    Usado após um readback bem-sucedido para estabelecer a linha de base
    de comparação em readbacks subsequentes.

    REGRA DE IMUTABILIDADE (4D.1): A linha de base (wp_content_sha256) só pode
    ser estabelecida UMA VEZ, quando ainda é NULL ou vazio. Nunca pode ser
    redefinida por leituras posteriores, mesmo que concorrentes.

    NOTA: Esta operação é permitida porque atualiza apenas a linha de base
    (wp_content_sha256) do vínculo, não a versão editorial em si.
    A imutabilidade da versão editorial permanece protegida.
    """
    if not _turso_allowed():
        raise ValueError("TURSO_NOT_ALLOWED_OR_NOT_CONFIGURED")
    if not isinstance(post_id, int) or post_id <= 0:
        raise ValueError("POST_ID_INVALIDO")
    _validar_hash64_local_turso(wp_content_sha256, "WP_CONTENT_SHA256")

    now = datetime.now(timezone.utc).isoformat()

    # UPDATE condicional: só atualiza se wp_content_sha256 for NULL ou vazio.
    # Isso garante que a baseline seja estabelecida uma única vez (set-once).
    # Em chamadas concorrentes, apenas a primeira terá sucesso (affected > 0).
    operacoes = [{
        "sql": """UPDATE conexo_wp_version_link_v1
           SET wp_content_sha256 = ?, updated_at = ?
           WHERE link_id = (
               SELECT link_id FROM conexo_wp_version_link_v1
               WHERE post_id = ?
               ORDER BY created_at DESC LIMIT 1
           )
           AND (wp_content_sha256 IS NULL OR wp_content_sha256 = '')""",
        "args": (wp_content_sha256, now, post_id),
    }]

    resultado = _turso_execute_many_wp_link(operacoes)
    if not isinstance(resultado, dict) or "erro" in resultado:
        raise ValueError(f"TURSO_UPDATE_FALHOU: {resultado.get('erro', 'erro desconhecido')}")

    # Verificar se alguma linha foi afetada.
    resultados = resultado.get("resultados") or []
    if not resultados or resultados[0].get("affected", 0) == 0:
        # Se não afetou nenhuma linha, verificar se o vínculo existe
        # e se a baseline já estava preenchida (imutabilidade).
        buscado = buscar_vinculo_wp_por_post_turso(post_id)
        if buscado is None:
            raise ValueError("VINCULO_WP_NAO_ENCONTRADO")
        if buscado.get("wp_content_sha256") not in (None, ""):
            raise ValueError("BASELINE_JA_ESTABELECIDA: wp_content_sha256 imutavel")
        raise ValueError("VINCULO_WP_NAO_ENCONTRADO_OU_BASELINE_JA_EXISTE")


def listar_eventos_readback_turso(post_id: int | None = None) -> list[dict[str, Any]]:
    """Lista eventos de readback no Turso, opcionalmente filtrados por post."""
    if not _turso_allowed():
        return []
    if post_id is not None:
        result = turso_execute(
            """SELECT event_id, post_id, article_id, version_id,
                  version_sha256, content_sha256, wp_content_sha256,
                  hash_match, wp_status, divergence_reason, readback_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_readback_history_v1
             WHERE post_id = ?
             ORDER BY readback_at DESC""",
            (post_id,),
        )
    else:
        result = turso_execute(
            """SELECT event_id, post_id, article_id, version_id,
                  version_sha256, content_sha256, wp_content_sha256,
                  hash_match, wp_status, divergence_reason, readback_at,
                  operator_id, operator_name, notes
             FROM conexo_wp_readback_history_v1
             ORDER BY readback_at DESC""",
            (),
        )
    if not isinstance(result, dict) or "erro" in result:
        return []
    rows = result.get("rows") or []
    colunas = [
        "event_id", "post_id", "article_id", "version_id",
        "version_sha256", "content_sha256", "wp_content_sha256",
        "hash_match", "wp_status", "divergence_reason", "readback_at",
        "operator_id", "operator_name", "notes",
    ]
    eventos = []
    for row in rows:
        dado = dict(zip(colunas, row))
        # Converter hash_match de INTEGER (0/1) para bool
        if dado.get("hash_match") is not None:
            try:
                dado["hash_match"] = bool(int(dado["hash_match"]))
            except (ValueError, TypeError):
                dado["hash_match"] = False
        eventos.append(dado)
    return eventos


def criar_versao_persistida_turso_safe(
    article_id: str,
    content_markdown: str,
    run_id: str,
    *,
    parent_version_id: str | None = None,
    parent_version_sha256: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Dispatcher: usa Turso se configurado, senão SQLite local.

    Mantém a assinatura compatível com criar_versao_persistida do SQLite,
    mas aceita db_path opcional ignorado quando Turso está ativo.
    """
    if _turso_allowed():
        return criar_versao_persistida_turso(
            article_id, content_markdown, run_id,
            parent_version_id=parent_version_id,
            parent_version_sha256=parent_version_sha256,
            metadata=metadata,
        )
    # Fallback para SQLite (caminho da Etapa 2A)
    # db_path não é mais um parâmetro desta função; usar criar_versao_persistida diretamente.
    raise ValueError("USE_SQLITE_DIRECTLY: chame criar_versao_persistida com db_path para SQLite")
