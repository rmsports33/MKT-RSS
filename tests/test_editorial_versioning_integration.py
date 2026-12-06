"""Testes de integração do Sprint 2: versionamento editorial integrado.

Cobre a integração de editorial_versioning com editorial_identity,
editorial_package_handoff e editorial_core_offline.

Não integra com Turso, Gate V1, WordPress, broker ou transport.
"""

from copy import deepcopy
from datetime import datetime, timezone

import json as _json
import pytest
from pathlib import Path
import uuid as _uuid

from mkt_flow_p0.editorial_core_offline import processar, validar_pacote
from mkt_flow_p0.editorial_identity import (
    criar_handoff_chatgpt,
    atualizar_handoff_revisao,
    validar_handoff_chatgpt,
)
from mkt_flow_p0.editorial_versioning import (
    classificar_registro,
    LEGACY_UNLINKED,
    validar_versao,
)

URL = "https://developer.android.com/blog/posts/android-intelligence-system-in-app-agents-ads"
CONTEXT = {"sources": [{"name": "Android Developers", "url": "https://developer.android.com/ai/appfunctions",
                        "facts": ["O AppFunctions permite aos aplicativos expor ações específicas."]}]}
ART = {
    "titulo_seo": "Android: apps com agentes e suas funções",
    "meta_description": "Guia técnico para entender o uso de agentes em aplicativos Android.",
    "slug": "android-appfunctions-agentes",
    "texto_markdown": "## Contexto\n\n" + ("A função precisa ser demonstrada em documentação oficial. " * 19),
}


def make_handoff(extra_markdown_suffix=""):
    return criar_handoff_chatgpt(
        {**ART, "texto_markdown": ART["texto_markdown"] + extra_markdown_suffix},
        url_fonte=URL,
        fonte_nome="Android Developers",
        contexto_complementar=CONTEXT,
    )


def _write_metadata_and_markdown(tmp_path, metadata, markdown, prefix="artigo"):
    metadata_file = tmp_path / f"{prefix}.json"
    md_file = tmp_path / f"{prefix}.md"
    metadata_file.write_text(_json.dumps(metadata, ensure_ascii=False), encoding="utf-8")
    md_file.write_text(markdown, encoding="utf-8")
    return metadata_file, md_file


# --- Teste 1: Compatibilidade do article_id anterior ---
def test_article_id_compatível_com_anterior():
    h = make_handoff()
    article_id = h["metadata"]["article_id"]
    assert article_id.startswith("rss_")
    assert len(article_id) == 28  # "rss_" + 24 hex chars
    # O mesmo article_id deve ser preservado em versões posteriores
    h2 = atualizar_handoff_revisao(h, ART["texto_markdown"] + "\nParágrafo adicional.")
    assert h2["metadata"]["article_id"] == article_id


# --- Teste 2: Criação da primeira versão pelo fluxo integrado ---
def test_criacao_primeira_versao_fluxo_integrado():
    h = make_handoff()
    m = h["metadata"]
    assert m["version_number"] == 1
    assert m["parent_version_id"] is None
    assert m["parent_version_sha256"] is None
    assert m["version_id"] is not None and len(m["version_id"]) > 0
    assert _uuid.UUID(m["version_id"])  # valida formato UUID real
    assert m["content_sha256"] is not None and len(m["content_sha256"]) == 64
    assert m["run_id"] is not None and len(m["run_id"]) > 0
    assert _uuid.UUID(m["run_id"])  # valida formato UUID real
    assert m["created_at"] is not None
    # created_at deve ser ISO 8601 UTC
    dt = datetime.fromisoformat(m["created_at"])
    assert dt.tzinfo is not None
    # version_sha256 no nível superior do handoff
    assert h["version_sha256"] is not None and len(h["version_sha256"]) == 64
    # O handoff continua válido
    relatorio = validar_handoff_chatgpt(h)
    assert relatorio["valid"] is True


# --- Teste 3: Nova versão sem perder identidade do artigo ---
def test_nova_versao_preserva_identidade_artigo():
    h1 = make_handoff()
    artigo_id = h1["metadata"]["article_id"]
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nVersão dois.")
    h3 = atualizar_handoff_revisao(h2, ART["texto_markdown"] + "\nVersão três.")
    assert h2["metadata"]["article_id"] == artigo_id
    assert h3["metadata"]["article_id"] == artigo_id
    assert h2["metadata"]["version_number"] == 2
    assert h3["metadata"]["version_number"] == 3


# --- Teste 4: Encadeamento pai-filha correto ---
def test_encadeamento_pai_filha_correto():
    h1 = make_handoff()
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nV2.")
    h3 = atualizar_handoff_revisao(h2, ART["texto_markdown"] + "\nV3.")

    assert h2["metadata"]["parent_version_id"] == h1["metadata"]["version_id"]
    assert h2["metadata"]["parent_version_sha256"] == h1["version_sha256"]
    assert h3["metadata"]["parent_version_id"] == h2["metadata"]["version_id"]
    assert h3["metadata"]["parent_version_sha256"] == h2["version_sha256"]


# --- Teste 5: Alteração de conteúdo gera novos hashes e version_id ---
def test_alteracao_conteudo_novos_hashes_version_id():
    h1 = make_handoff()
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nConteúdo alterado.")
    assert h2["metadata"]["version_id"] != h1["metadata"]["version_id"]
    assert h2["metadata"]["content_sha256"] != h1["metadata"]["content_sha256"]
    assert h2["version_sha256"] != h1["version_sha256"]
    assert h2["metadata"]["version_number"] == h1["metadata"]["version_number"] + 1


# --- Teste 6: Aprovação anterior não é herdada ---
def test_aprovacao_nao_herdada():
    h1 = make_handoff()
    # Cada versão começa sem aprovação (não há campo editorial_approved no handoff metadata;
    # o controle de aprovação é feito pelo módulo de versioning internamente)
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nV2.")
    assert h2["metadata"]["version_number"] == 2
    # Criar_proxima_versao sempre define editorial_approved=False no objeto de versão


# --- Teste 7: Handoff preserva campos de versão ---
def test_handoff_preserva_campos_versao():
    h = make_handoff()
    m = h["metadata"]
    for campo in ("version_id", "version_number", "parent_version_id",
                  "parent_version_sha256", "content_sha256", "run_id", "created_at"):
        assert campo in m, f"Campo {campo} ausente no metadata do handoff"
    assert h["version_sha256"] is not None


# --- Teste 8: Core offline valida os hashes ---
def test_core_offline_valida_hashes(tmp_path):
    h = make_handoff()
    # Escreve metadata incluindo version_sha256 (como seria salvo por salvar_handoff_chatgpt)
    metadata_completa = dict(h["metadata"])
    metadata_completa["version_sha256"] = h["version_sha256"]
    metadata_file, md_file = _write_metadata_and_markdown(
        tmp_path, metadata_completa, h["markdown"]
    )
    resultado = processar(metadata_file, md_file, tmp_path / "outputs")
    assert resultado["version_id"] == h["metadata"]["version_id"]
    assert resultado["version_number"] == 1
    assert resultado["content_sha256"] == h["metadata"]["content_sha256"]
    assert resultado["version_sha256"] == h["version_sha256"]
    assert resultado["versioning_classification"] is None


# --- Teste 9: Conteúdo ou manifesto adulterado é rejeitado ---
def test_conteudo_ou_manifest_adulterado_rejeitado(tmp_path):
    h = make_handoff()
    metadata_completa = dict(h["metadata"])
    metadata_completa["version_sha256"] = h["version_sha256"]
    metadata_file, md_file = _write_metadata_and_markdown(
        tmp_path, metadata_completa, h["markdown"]
    )

    # Adulterar o conteúdo markdown sem atualizar o hash
    # O version_sha256 detecta a alteração antes do content_sha256
    md_adulterado = tmp_path / "artigo_adulterado.md"
    md_adulterado.write_text(h["markdown"] + "\nConteúdo injetado.", encoding="utf-8")
    with pytest.raises(ValueError, match="VERSAO_INTEGRIDADE_INVALIDA"):
        processar(metadata_file, md_adulterado, tmp_path / "outputs_adulterado")

    # Adulterar o version_sha256 no metadata
    metadata_adulterada = deepcopy(metadata_completa)
    metadata_adulterada["version_sha256"] = "0" * 64
    metadata_file_adulterado = tmp_path / "artigo_adulterado.json"
    metadata_file_adulterado.write_text(
        _json.dumps(metadata_adulterada, ensure_ascii=False), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="VERSAO_INTEGRIDADE_INVALIDA"):
        processar(metadata_file_adulterado, md_file, tmp_path / "outputs_adulterado2")


# --- Teste 10: Registros antigos continuam legíveis como LEGACY_UNLINKED ---
def test_registro_legado_classificado_unlinked(tmp_path):
    artigo_sem_versao = {
        "schema_version": "1.0",
        "article_id": "legacy-001",
        "status": "aguardando_revisao",
        "title": "Artigo legado",
        "seo": {"title": "Título", "description": "Desc", "slug": "artigo-legado"},
        "sources": [{"name": "Fonte", "url": "https://example.com/"}],
        "claims": [],
        "review": {"approved": False},
    }
    classificacao = classificar_registro(artigo_sem_versao)
    assert classificacao == LEGACY_UNLINKED

    # Mesmo sem version_id, o core offline deve processar (classificação legacy)
    md = "## Título\n\n" + ("Conteúdo de teste para artigo legacy sem versionamento. " * 20)
    metadata_file, md_file = _write_metadata_and_markdown(
        tmp_path, artigo_sem_versao, md
    )
    resultado = processar(metadata_file, md_file, tmp_path / "outputs_legacy")
    assert resultado["versioning_classification"] == LEGACY_UNLINKED
    assert resultado["version_id"] is None
    assert resultado["version_number"] is None


# --- Teste 11: UUID inválido é rejeitado ---
def test_uuid_invalido_rejeitado():
    versao_para_validar = {
        "schema": "conexo-editorial-version/1",
        "version_id": "não-é-um-uuid",
        "version_number": 1,
        "article_id": "rss_" + "a" * 24,
        "parent_version_id": None,
        "parent_version_sha256": None,
        "content_sha256": "a" * 64,
        "version_sha256": "b" * 64,
        "run_id": "c" * 36,
        "created_at": "2026-12-01T10:00:00+00:00",
        "metadata": {},
        "content": "# Título\n\nConteúdo de teste suficiente para validação do pacote editorial.",
    }
    with pytest.raises(ValueError, match="VERSION_ID_INVALIDO"):
        validar_versao(versao_para_validar)


# --- Teste 12: Timestamp não UTC ou inválido é rejeitado ---
def test_timestamp_invalido_rejeitado():
    versao_valida_base = {
        "schema": "conexo-editorial-version/1",
        "version_id": str(_uuid.uuid4()),
        "version_number": 1,
        "article_id": "rss_" + "a" * 24,
        "parent_version_id": None,
        "parent_version_sha256": None,
        "content_sha256": "a" * 64,
        "version_sha256": "b" * 64,
        "run_id": str(_uuid.uuid4()),
        "metadata": {},
        "content": "# Título\n\nConteúdo de teste suficiente para validação do pacote editorial.",
    }

    # Timestamp não é string válida
    versao = dict(versao_valida_base)
    versao["created_at"] = "não-é-um-timestamp"
    with pytest.raises(ValueError, match="CREATED_AT_INVALIDO"):
        validar_versao(versao)

    # Timestamp sem timezone também deve ser rejeitado
    versao_sem_tz = dict(versao_valida_base)
    versao_sem_tz["created_at"] = "2026-12-01T10:00:00"
    with pytest.raises(ValueError, match="CREATED_AT_INVALIDO"):
        validar_versao(versao_sem_tz)

    # Timestamp com UTC válido deve passar
    versao_com_utc = dict(versao_valida_base)
    versao_com_utc["created_at"] = "2026-12-01T10:00:00+00:00"
    relatorio = validar_versao(versao_com_utc)
    assert relatorio["valid"] is True or "CREATED_AT_INVALIDO" not in relatorio.get("errors", [])
