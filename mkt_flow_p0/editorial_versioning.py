"""Versionamento editorial do MKT-RSS.

Cria e valida cadeias imutáveis de versões por artigo, sem sobrescrita e
sem herança automática de aprovação editorial. Cada versão recebe um
identificador próprio, número sequencial e referência ao pai.

Este módulo NÃO integra com pipeline, Turso, Gate V1, WordPress, broker
ou transport. É intencionalmente isolado para reduzir risco de regressão
na cadeia de rastreabilidade da Fase 2.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

SCHEMA = "conexo-editorial-version/1"
LEGACY_UNLINKED = "LEGACY_UNLINKED"

# Chaves que compõem o manifesto canônico usado para calcular version_sha256.
# version_sha256 é propositalmente excluída para evitar hash circular.
_MANIFEST_KEYS = (
    "schema",
    "version_id",
    "version_number",
    "article_id",
    "parent_version_id",
    "parent_version_sha256",
    "content_sha256",
    "run_id",
    "created_at",
    "metadata",
    "content",
)


def canonical_json(value: Any) -> str:
    """Serialização canônica determinística, independente da ordem original das chaves."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def calcular_content_sha256(markdown: str) -> str:
    """SHA-256 do Markdown canônico (apenas o texto do artigo)."""
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("MARKDOWN_VAZIO_OU_INVALIDO")
    return hashlib.sha256(markdown.encode("utf-8")).hexdigest()


def gerar_version_id() -> str:
    """Gera um identificador exclusivo de versão (UUID)."""
    return str(uuid.uuid4())


def gerar_run_id() -> str:
    """Gera um identificador de execução (UUID)."""
    return str(uuid.uuid4())


def _timestamp_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validar_article_id(article_id: str) -> None:
    if not isinstance(article_id, str) or not article_id.strip():
        raise ValueError("ARTIGO_ID_INVALIDO")
    if len(article_id) < 3 or len(article_id) > 64:
        raise ValueError("ARTIGO_ID_INVALIDO")


def _validar_content_sha256(value: str) -> None:
    if not isinstance(value, str):
        raise ValueError("CONTENT_SHA256_INVALIDO")
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("CONTENT_SHA256_INVALIDO")


def _validar_uuid(value: str, campo: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{campo}_INVALIDO")
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError):
        raise ValueError(f"{campo}_INVALIDO")


def _validar_created_at(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("CREATED_AT_INVALIDO")
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValueError("CREATED_AT_INVALIDO")
    except (ValueError, AttributeError):
        raise ValueError("CREATED_AT_INVALIDO")


def _montar_manifest(versao: dict[str, Any]) -> dict[str, Any]:
    """Constrói o manifesto canônico excluindo o próprio version_sha256."""
    return {chave: versao.get(chave) for chave in _MANIFEST_KEYS}


def calcular_version_sha256(versao: dict[str, Any]) -> str:
    """SHA-256 do manifesto canônico, excluindo o próprio version_sha256.

    Isso evita hash circular: o hash da versão é calculado sobre todos os
    campos identificadores, de versão, de conteúdo e de metadados, mas nunca
    sobre o próprio hash da versão.
    """
    manifest = _montar_manifest(versao)
    payload = canonical_json(manifest).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def criar_primeira_versao(
    article_id: str,
    content_markdown: str,
    run_id: str,
    *,
    metadata: dict[str, Any] | None = None,
    version_id: str | None = None,
    version_sha256: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Cria a primeira versão de um artigo (version_number = 1, sem pai).

    `created_at` permite reproduzir um manifesto já existente (ex.: semear no
    banco a versão inicial de um handoff). O hash é recalculado e comparado.

    Retorna um dicionário com todos os campos obrigatórios do contrato.
    """
    _validar_article_id(article_id)
    content_sha = calcular_content_sha256(content_markdown)
    if created_at is None:
        created_at = _timestamp_utc()
    else:
        _validar_created_at(created_at)

    versao: dict[str, Any] = {
        "schema": SCHEMA,
        "version_id": version_id or gerar_version_id(),
        "version_number": 1,
        "article_id": article_id,
        "parent_version_id": None,
        "parent_version_sha256": None,
        "content_sha256": content_sha,
        "version_sha256": "",  # preenchido abaixo
        "run_id": run_id,
        "created_at": created_at,
        "metadata": metadata if isinstance(metadata, dict) else {},
        "content": content_markdown,
        "editorial_approved": False,
    }
    # Sempre recalcular version_sha256 a partir do manifesto canônico.
    # Quando version_sha256 vier pré-calculado (do handoff), comparar com o
    # recalculado e rejeitar divergência. Nunca usar o valor fornecido
    # diretamente, pois o manifesto do handoff é diferente do manifesto
    # de persistência (metadados filtrados).
    versao_calculada_sha256 = calcular_version_sha256(versao)
    if version_sha256 is not None and version_sha256 != versao_calculada_sha256:
        raise ValueError("VERSION_SHA256_DIVERGENTE")
    versao["version_sha256"] = versao_calculada_sha256
    return versao


def criar_proxima_versao(
    parent_version: dict[str, Any],
    content_markdown: str,
    run_id: str,
    *,
    metadata: dict[str, Any] | None = None,
    version_id: str | None = None,
    version_sha256: str | None = None,
) -> dict[str, Any]:
    """Cria a próxima versão vinculada à versão-pai informada.

    Valida que o pai existe, pertence ao mesmo artigo, tem número sequencial
    válido e que o content_sha256 do pai corresponde ao conteúdo registrado.
    """
    if not isinstance(parent_version, dict):
        raise ValueError("PAI_INVALIDO")
    if parent_version.get("schema") != SCHEMA:
        raise ValueError("PAI_SCHEMA_INVALIDO")

    pai_article_id = parent_version.get("article_id")
    _validar_article_id(pai_article_id)

    pai_numero = parent_version.get("version_number")
    if not isinstance(pai_numero, int) or pai_numero < 1:
        raise ValueError("NUMERO_VERSAO_PAi_INVALIDO")

    pai_hash = parent_version.get("version_sha256")
    if not isinstance(pai_hash, str):
        raise ValueError("PAI_HASH_INVALIDO")

    # Verifica integridade do pai antes de derivar a filha.
    if calcular_version_sha256(parent_version) != pai_hash:
        raise ValueError("PAI_HASH_DIVERGENTE")

    content_sha = calcular_content_sha256(content_markdown)

    versao: dict[str, Any] = {
        "schema": SCHEMA,
        "version_id": version_id or gerar_version_id(),
        "version_number": pai_numero + 1,
        "article_id": pai_article_id,
        "parent_version_id": parent_version["version_id"],
        "parent_version_sha256": pai_hash,
        "content_sha256": content_sha,
        "version_sha256": "",  # preenchido abaixo
        "run_id": run_id,
        "created_at": _timestamp_utc(),
        "metadata": metadata if isinstance(metadata, dict) else {},
        "content": content_markdown,
        "editorial_approved": False,
    }
    # Sempre recalcular version_sha256 a partir do manifesto canônico.
    # Quando version_sha256 vier pré-calculado (do handoff), comparar com o
    # recalculado e rejeitar divergência. Nunca usar o valor fornecido
    # diretamente, pois o manifesto do handoff é diferente do manifesto
    # de persistência (metadados filtrados).
    versao_calculada_sha256 = calcular_version_sha256(versao)
    if version_sha256 is not None and version_sha256 != versao_calculada_sha256:
        raise ValueError("VERSION_SHA256_DIVERGENTE")
    versao["version_sha256"] = versao_calculada_sha256
    return versao


def validar_versao(versao: dict[str, Any]) -> dict[str, Any]:
    """Valida a integridade estrutural e de hash de uma única versão.

    Retorna um relatório com os campos verificados. Não verifica a existência
    do pai nem a cadeia completa (use validar_cadeia para isso).
    """
    if not isinstance(versao, dict):
        raise ValueError("VERSAO_INVALIDA")
    if versao.get("schema") != SCHEMA:
        raise ValueError("SCHEMA_INVALIDO")

    erros: list[str] = []

    version_id = versao.get("version_id")
    _validar_uuid(version_id, "VERSION_ID")

    numero = versao.get("version_number")
    if not isinstance(numero, int) or numero < 1:
        erros.append("NUMERO_VERSAO_INVALIDO")

    article_id = versao.get("article_id")
    _validar_article_id(article_id)

    content_sha = versao.get("content_sha256")
    _validar_content_sha256(content_sha)

    version_hash = versao.get("version_sha256")
    if not isinstance(version_hash, str):
        erros.append("VERSION_SHA256_INVALIDO")
    elif calcular_version_sha256(versao) != version_hash:
        erros.append("VERSION_SHA256_DIVERGENTE")

    pai_id = versao.get("parent_version_id")
    pai_hash = versao.get("parent_version_sha256")
    if numero == 1:
        if pai_id is not None or pai_hash is not None:
            erros.append("PRIMEIRA_VERSAO_NAO_DEVE_TER_PAi")
    else:
        if not isinstance(pai_id, str) or not pai_id.strip():
            erros.append("VERSAO_POSTERIOR_PRECISA_DE_PAI")
        if not isinstance(pai_hash, str):
            erros.append("PAI_HASH_OBRIGATORIO")

    run_id = versao.get("run_id")
    _validar_uuid(run_id, "RUN_ID")

    created_at = versao.get("created_at")
    _validar_created_at(created_at)

    return {
        "valid": len(erros) == 0,
        "errors": erros,
        "article_id": article_id,
        "version_id": version_id,
        "version_number": numero,
        "content_sha256": content_sha,
        "version_sha256": version_hash,
        "parent_version_id": pai_id,
        "parent_version_sha256": pai_hash,
        "has_parent": pai_id is not None and isinstance(pai_id, str) and bool(pai_id.strip()),
    }


def validar_vinculo_pai_filha(
    pai: dict[str, Any], filha: dict[str, Any]
) -> dict[str, Any]:
    """Valida o vínculo entre uma versão-pai e sua filha imediata.

    Regras: mesma article_id, número sequencial (filha = pai + 1),
    parent_version_id da filha igual ao version_id do pai, e
    parent_version_sha256 da filha igual ao version_sha256 do pai.
    """
    if not isinstance(pai, dict) or not isinstance(filha, dict):
        raise ValueError("PAI_OU_FILHA_INVALIDOS")

    erros: list[str] = []

    if pai.get("article_id") != filha.get("article_id"):
        erros.append("ARTIGO_ID_DIVERGENTE_ENTRE_PAI_E_FILHA")

    pai_numero = pai.get("version_number")
    filha_numero = filha.get("version_number")
    if (
        not isinstance(pai_numero, int)
        or not isinstance(filha_numero, int)
        or filha_numero != pai_numero + 1
    ):
        erros.append("NUMERO_VERSAO_NAO_SEQUENCIAL")

    if filha.get("parent_version_id") != pai.get("version_id"):
        erros.append("PARENT_VERSION_ID_DIVERGENTE")

    if filha.get("parent_version_sha256") != pai.get("version_sha256"):
        erros.append("PAI_HASH_DIVERGENTE")

    # Verifica que o conteúdo do pai não foi alterado (hash do pai confere).
    if calcular_version_sha256(pai) != pai.get("version_sha256"):
        erros.append("CONTEUDO_PAI_ALTERADO")

    return {"valid": len(erros) == 0, "errors": erros}


def verificar_conteudo_inalterado(versao: dict[str, Any]) -> bool:
    """Verifica se o content_sha256 registrado corresponde ao conteúdo atual."""
    content = versao.get("content")
    if not isinstance(content, str):
        return False
    return calcular_content_sha256(content) == versao.get("content_sha256")


def verificar_manifest_inalterado(versao: dict[str, Any]) -> bool:
    """Verifica se o version_sha256 registrado corresponde ao manifesto atual."""
    return calcular_version_sha256(versao) == versao.get("version_sha256")


def classificar_registro(versao: dict[str, Any] | None) -> str:
    """Classifica um registro histórico.

    Retorna LEGACY_UNLINKED quando não há versão com vínculo comprovado.
    Não inventa relações nem converte automaticamente em versão 1.
    """
    if versao is None:
        return LEGACY_UNLINKED
    if not isinstance(versao, dict):
        return LEGACY_UNLINKED
    if versao.get("schema") != SCHEMA:
        return LEGACY_UNLINKED
    return versao.get("schema", LEGACY_UNLINKED)


def aprovar_editorial(versao: dict[str, Any]) -> dict[str, Any]:
    """Marca aprovação editorial em uma versão específica.

    A aprovação NÃO é herdada por versões filhas. Cada versão começa com
    editorial_approved = False.
    """
    if not isinstance(versao, dict):
        raise ValueError("VERSAO_INVALIDA")
    resultado = dict(versao)
    resultado["editorial_approved"] = True
    resultado["version_sha256"] = calcular_version_sha256(resultado)
    return resultado
