"""Testes da Etapa 3A — Integração do Versionamento Editorial com o Handoff.

Verifica que cada revisão de artigo gera uma nova versão persistida,
vinculada à anterior, sem perder o histórico nem herdar aprovação editorial.

Usa SQLite descartável (tmp_path). Não conecta ao Turso remoto.
"""

import json as _json
from pathlib import Path

import pytest

from mkt_flow_p0.editorial_identity import (
    criar_handoff_chatgpt,
    atualizar_handoff_revisao,
    validar_handoff_chatgpt,
)
from mkt_flow_p0.editorial_versioning_store import (
    buscar_versao,
    inicializar_esquema,
    listar_versoes_artigo,
    validar_cadeia_completa,
    criar_versao_persistida,
)
from mkt_flow_p0.editorial_versioning import (
    LEGACY_UNLINKED,
    SCHEMA,
    aprovar_editorial,
    criar_primeira_versao,
    criar_proxima_versao,
    calcular_version_sha256,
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


def _novo_artigo_id() -> str:
    import uuid as _uuid
    return "rss_" + "a" * 24 + "_" + _uuid.uuid4().hex[:8]


def _make_artigo(extra_markdown_suffix=""):
    return {**ART, "texto_markdown": ART["texto_markdown"] + extra_markdown_suffix}


# --- Teste 1: Criação de handoff com primeira versão ---
def test_criacao_handoff_primeira_versao(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    m = h["metadata"]
    assert m["version_number"] == 1
    assert m["parent_version_id"] is None
    assert m["parent_version_sha256"] is None
    assert m["version_id"] is not None
    assert m["content_sha256"] is not None
    assert m["run_id"] is not None
    assert h["version_sha256"] is not None

    # Handoff válido
    relatorio = validar_handoff_chatgpt(h)
    assert relatorio["valid"] is True

    # Versão persistida no banco
    buscada = buscar_versao(db_path, m["version_id"])
    assert buscada is not None
    assert buscada["version_number"] == 1


# --- Teste 2: Validação de handoff íntegro ---
def test_handoff_integral_valido(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    relatorio = validar_handoff_chatgpt(h)
    assert relatorio["valid"] is True
    assert relatorio["article_id"] == h["metadata"]["article_id"]
    assert relatorio["version_sha256"] == h["version_sha256"]


# --- Teste 3: Detecção de manifesto adulterado ---
def test_manifesto_adulterado_rejeitado(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    # Adulterar o metadata sem atualizar o hash
    h_adulterado = dict(h)
    h_adulterado["metadata"] = dict(h["metadata"])
    h_adulterado["metadata"]["title"] = "Título adulterado"

    with pytest.raises(ValueError, match="hash da versão"):
        validar_handoff_chatgpt(h_adulterado)


# --- Teste 4: Criação de segunda versão após revisão ---
def test_criacao_segunda_versao_apos_revisao(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nRevisão com novo parágrafo.", db_path=db_path,
    )

    assert h2["metadata"]["version_number"] == 2
    assert h2["metadata"]["article_id"] == h1["metadata"]["article_id"]
    assert h2["metadata"]["version_id"] != h1["metadata"]["version_id"]
    assert h2["metadata"]["parent_version_id"] == h1["metadata"]["version_id"]
    assert h2["metadata"]["parent_version_sha256"] == h1["version_sha256"]

    # Ambas válidas
    assert validar_handoff_chatgpt(h1)["valid"] is True
    assert validar_handoff_chatgpt(h2)["valid"] is True


# --- Teste 5: Preservação do article_id ---
def test_preservacao_article_id(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nV2.", db_path=db_path,
    )
    h3 = atualizar_handoff_revisao(
        h2, ART["texto_markdown"] + "\nV3.", db_path=db_path,
    )

    artigo_id = h1["metadata"]["article_id"]
    assert h2["metadata"]["article_id"] == artigo_id
    assert h3["metadata"]["article_id"] == artigo_id


# --- Teste 6: Novo version_id na revisão ---
def test_novo_version_id_na_revisao(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nV2.", db_path=db_path,
    )

    assert h2["metadata"]["version_id"] != h1["metadata"]["version_id"]
    assert h2["version_sha256"] != h1["version_sha256"]


# --- Teste 7: Numeração sequencial ---
def test_numeracao_sequencial(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nV2.", db_path=db_path)
    h3 = atualizar_handoff_revisao(h2, ART["texto_markdown"] + "\nV3.", db_path=db_path)

    assert h1["metadata"]["version_number"] == 1
    assert h2["metadata"]["version_number"] == 2
    assert h3["metadata"]["version_number"] == 3


# --- Teste 8: Vínculo correto com a versão anterior ---
def test_vinculo_pai_filha_correto(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nV2.", db_path=db_path)
    h3 = atualizar_handoff_revisao(h2, ART["texto_markdown"] + "\nV3.", db_path=db_path)

    assert h2["metadata"]["parent_version_id"] == h1["metadata"]["version_id"]
    assert h2["metadata"]["parent_version_sha256"] == h1["version_sha256"]
    assert h3["metadata"]["parent_version_id"] == h2["metadata"]["version_id"]
    assert h3["metadata"]["parent_version_sha256"] == h2["version_sha256"]


# --- Teste 9: Rejeição de hash do pai divergente ---
def test_rejeicao_hash_pai_divergente(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    # Tentar criar uma versão filha com parent_version_sha256 divergente
    # do hash real do pai (que está no banco). Deve rejeitar.
    with pytest.raises(ValueError, match="PAI_HASH_DIVERGENTE"):
        criar_versao_persistida(
            article_id=h1["metadata"]["article_id"],
            content_markdown=ART["texto_markdown"] + "\nV2.",
            run_id=h1["metadata"]["run_id"],
            db_path=db_path,
            parent_version_id=h1["metadata"]["version_id"],
            parent_version_sha256="0" * 64,  # hash divergente do pai
            version_id="99999999-9999-9999-9999-999999999999",
            version_sha256="a" * 64,
            metadata={},
        )


# --- Teste 10: Rejeição de linhagem inválida ---
def test_rejeicao_linhagem_invalida(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    # Versão posterior (número 2) sem pai deve ser rejeitada
    h_orfao = dict(h1)
    h_orfao["metadata"] = dict(h1["metadata"])
    h_orfao["metadata"]["version_number"] = 2
    h_orfao["metadata"]["parent_version_id"] = None
    h_orfao["metadata"]["parent_version_sha256"] = None

    # Recalcular hash para o objeto adulterado
    h_orfao["version_sha256"] = calcular_version_sha256({
        "schema": "conexo-editorial-version/1",
        "version_id": h_orfao["metadata"]["version_id"],
        "version_number": 2,
        "article_id": h_orfao["metadata"]["article_id"],
        "parent_version_id": None,
        "parent_version_sha256": None,
        "content_sha256": h_orfao["metadata"]["content_sha256"],
        "run_id": h_orfao["metadata"]["run_id"],
        "created_at": h_orfao["metadata"]["created_at"],
        "metadata": {},
        "content": h_orfao["markdown"],
    })

    with pytest.raises(ValueError, match="VERSAO_POSTERIOR_PRECISA_DE_PAI"):
        validar_handoff_chatgpt(h_orfao)


# --- Teste 11: Não herança de aprovação ---
def test_nao_heranca_aprovacao(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    # Handoff não tem editorial_approved (controle de aprovação está no objeto de versão)
    assert h1["metadata"].get("editorial_approved") is None

    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nV2.", db_path=db_path,
    )
    assert h2["metadata"].get("editorial_approved") is None


# --- Teste 12: Preservação de aprovação histórica ---
def test_preservacao_aprovacao_historica(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )

    # Criar versão pai no banco e aprová-la
    v1 = criar_primeira_versao(
        h1["metadata"]["article_id"],
        h1["markdown"],
        h1["metadata"]["run_id"],
        version_id=h1["metadata"]["version_id"],
    )
    v1_aprovado = aprovar_editorial(v1)
    assert v1_aprovado["editorial_approved"] is True

    # Criar segunda versão - não deve herdar aprovação
    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nV2.", db_path=db_path,
    )
    assert h2["metadata"].get("editorial_approved") is None

    # A primeira versão aprovada permanece aprovada (objeto independente)
    assert v1_aprovado["editorial_approved"] is True


# --- Teste 13: Compatibilidade com LEGACY_UNLINKED ---
def test_compatibilidade_legado_unlinked(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    # Artigo sem versões no banco → LEGACY_UNLINKED
    classificacao = validar_cadeia_completa(db_path, "rss_legacy_artigo_sem_versao")
    assert classificacao["classificacao"] == LEGACY_UNLINKED
    assert classificacao["total"] == 0

    # Após criar uma versão para outro artigo, este artigo continua legado
    criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    classificacao2 = validar_cadeia_completa(db_path, "rss_legacy_artigo_sem_versao")
    assert classificacao2["classificacao"] == LEGACY_UNLINKED


# --- Teste 14: Ausência de sobrescrita da versão anterior ---
def test_nao_sobrescrita_versao_anterior(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    v1_id = h1["metadata"]["version_id"]
    v1_hash = h1["version_sha256"]
    v1_numero = h1["metadata"]["version_number"]

    h2 = atualizar_handoff_revisao(h1, ART["texto_markdown"] + "\nV2.", db_path=db_path)

    # A primeira versão deve permanecer inalterada no banco
    buscada_v1 = buscar_versao(db_path, v1_id)
    assert buscada_v1 is not None
    assert buscada_v1["version_number"] == 1
    assert buscada_v1["version_sha256"] == v1_hash

    # A segunda versão é distinta
    assert h2["metadata"]["version_id"] != v1_id
    assert h2["metadata"]["version_number"] == 2


# --- Teste 15: Recuperação e validação da cadeia persistida ---
def test_recuperacao_validacao_cadeia_persistida(tmp_path):
    db_path = str(tmp_path / "test.db")
    inicializar_esquema(db_path)

    h1 = criar_handoff_chatgpt(
        _make_artigo(), url_fonte=URL, fonte_nome="Android Developers",
        contexto_complementar=CONTEXT, db_path=db_path,
    )
    artigo_id = h1["metadata"]["article_id"]

    h2 = atualizar_handoff_revisao(
        h1, ART["texto_markdown"] + "\nV2.", db_path=db_path,
    )
    h3 = atualizar_handoff_revisao(
        h2, ART["texto_markdown"] + "\nV3.", db_path=db_path,
    )

    # Listar versões do artigo
    versoes = listar_versoes_artigo(db_path, artigo_id)
    assert len(versoes) == 3
    assert versoes[0]["version_number"] == 1
    assert versoes[1]["version_number"] == 2
    assert versoes[2]["version_number"] == 3

    # Validar cadeia completa
    cadeia = validar_cadeia_completa(db_path, artigo_id)
    assert cadeia["valid"] is True
    assert cadeia["total"] == 3
    assert cadeia["classificacao"] == SCHEMA


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
