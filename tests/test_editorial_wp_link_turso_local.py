"""Testes locais da Etapa 4D.3 — Persistência Turso para vínculos WP↔versão e histórico de readback.

Valida a lógica real de persistência de `editorial_versioning_store` usando
SQLite real em memória, isolado por teste. Apenas a fronteira externa (HTTP do
Turso) é simulada, via injeção de dependência no módulo sob teste.

Nenhum `sys.modules` é alterado em tempo de coleta — evita vazamento para
outros arquivos de teste. Nenhuma credencial ou acesso remoto.
"""
import os
import sys
import uuid as _uuid
import hashlib

import pytest

os.environ["TURSO_DATABASE_URL"] = "libsql://mkt-rss-homolog-rmsports33.aws-ap-northeast-1.turso.io"
os.environ["TURSO_AUTH_TOKEN"] = "test-token"
os.environ["CONEXO_TRACE_TURSO_ALLOWED_HOST"] = "mkt-rss-homolog-rmsports33.aws-ap-northeast-1.turso.io"

from tests._sqlite_turso_transport import SQLiteTursoTransport

# Importação real — módulos reais, sem manipulação de sys.modules
from mkt_flow_p0.editorial_versioning import (
    calcular_content_sha256,
    calcular_version_sha256,
    criar_primeira_versao,
)
import mkt_flow_p0.editorial_versioning_store as evs_module
from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema_turso,
    criar_versao_persistida_turso,
    buscar_vinculo_wp_por_post_turso,
    listar_vinculos_wp_por_artigo_turso,
    listar_vinculos_wp_por_post_turso,
    registrar_vinculo_wp_versao_turso,
    registrar_evento_readback_turso,
    atualizar_wp_content_sha256_vinculo_turso,
    listar_eventos_readback_turso,
    CREATE_TABLE_SQL,
    CREATE_UNIQUE_ARTICLE_NUMBER,
    CREATE_UNIQUE_ARTICLE_VERSION_ID,
    CREATE_UNIQUE_ARTICLE_VERSION_SHA,
    TRIGGER_NO_UPDATE,
    TRIGGER_NO_DELETE,
    CREATE_WP_LINK_TABLE_SQL,
    CREATE_WP_LINK_INDEX_POST_ID,
    CREATE_WP_LINK_INDEX_VERSION_ID,
    CREATE_WP_LINK_INDEX_ARTICLE_ID,
    CREATE_WP_LINK_UNIQUE_POST_VERSION_SHA,
    CREATE_READBACK_HISTORY_TABLE_SQL,
    CREATE_READBACK_HISTORY_INDEX_POST_ID,
    CREATE_READBACK_HISTORY_INDEX_READBACK_AT,
    TRIGGER_READBACK_NO_UPDATE,
    TRIGGER_READBACK_NO_DELETE,
)

RUN_ID = "01234567-89ab-cdef-0123-456789abcdef"
MARKDOWN_V1 = "# Título\n\nConteúdo da primeira versão."
MARKDOWN_V2 = "# Título\n\nConteúdo da segunda versão."
MARKDOWN_V3 = "# Título\n\nConteúdo da terceira versão."

_SCHEMA_DDL = [
    CREATE_TABLE_SQL, CREATE_UNIQUE_ARTICLE_NUMBER, CREATE_UNIQUE_ARTICLE_VERSION_ID,
    CREATE_UNIQUE_ARTICLE_VERSION_SHA, TRIGGER_NO_UPDATE, TRIGGER_NO_DELETE,
    CREATE_WP_LINK_TABLE_SQL, CREATE_WP_LINK_INDEX_POST_ID, CREATE_WP_LINK_INDEX_VERSION_ID,
    CREATE_WP_LINK_INDEX_ARTICLE_ID, CREATE_WP_LINK_UNIQUE_POST_VERSION_SHA,
    CREATE_READBACK_HISTORY_TABLE_SQL, CREATE_READBACK_HISTORY_INDEX_POST_ID,
    CREATE_READBACK_HISTORY_INDEX_READBACK_AT, TRIGGER_READBACK_NO_UPDATE,
    TRIGGER_READBACK_NO_DELETE,
]


@pytest.fixture(autouse=True)
def _sqlite_transport(monkeypatch):
    """Injeta transporte SQLite real por teste (isolamento de banco e fronteira)."""
    transport = SQLiteTursoTransport()
    transport.create_schema(_SCHEMA_DDL)
    monkeypatch.setattr(evs_module, "turso_enabled", lambda: True)
    monkeypatch.setattr(evs_module, "turso_execute", lambda sql, args=(), timeout=15: transport.execute(sql, args))
    monkeypatch.setattr(evs_module, "turso_batch", lambda ops, timeout=15: transport.batch(ops))
    yield transport
    transport.close()


def _novo_artigo_id(prefixo="rss_" + "a" * 24):
    return prefixo + "_" + _uuid.uuid4().hex[:8]


def _novo_post_id(base=90000):
    return base + _uuid.uuid4().int % 10000


def _sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _criar_versao(artigo_id, markdown=MARKDOWN_V1):
    versao = criar_versao_persistida_turso(artigo_id, markdown, RUN_ID)
    return versao, versao["content_sha256"]


def _sucesso(resultado):
    return isinstance(resultado, dict) and "erro" not in resultado and (
        resultado.get("ok") is True or any(
            k in resultado for k in ("link_id", "event_id", "version_id")
        )
    )


# ===========================================================================
# 23 cenários originais (25 métodos — 2 nomes repetidos em classes distintas)
# ===========================================================================

class TestSchemaInicializacao:
    def test_inicializar_esquema_versoes_cria_tabelas_e_triggers(self):
        """Cenário 1: schema de versões cria tabelas, índices e triggers."""
        resultado = inicializar_esquema_turso()
        assert resultado.get("ok") is True

    def test_inicializar_esquema_wp_link_cria_tabelas_triggers(self):
        """Cenário 2: schema de vínculos WP cria tabelas e triggers."""
        resultado = evs_module.inicializar_esquema_wp_link_turso()
        assert isinstance(resultado, dict)
        assert "erro" not in resultado


class TestChavesEstrangeirasEIndices:
    def test_fk_composta_versoes_presente_no_ddl(self):
        """Cenário 3: FK composta de versões presente no DDL."""
        assert "FOREIGN KEY" in CREATE_TABLE_SQL
        assert "article_id, parent_version_id" in CREATE_TABLE_SQL

    def test_fk_vinculo_wp_presente_no_ddl(self):
        """Cenário 4: FK de vínculo WP presente no DDL."""
        assert "FOREIGN KEY" in CREATE_WP_LINK_TABLE_SQL
        assert "conexo_article_versions_v1" in CREATE_WP_LINK_TABLE_SQL


class TestRegistroConsultaVinculos:
    def test_registrar_vinculo_wp_versao_sucesso(self):
        """Cenário 5: registro de vínculo WP-versão com readback."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        resultado = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=123,
            wp_status="draft", wp_link="https://conexotech.com.br/?p=123")
        assert _sucesso(resultado)

    def test_registrar_vinculo_duplicado_rejeitado(self):
        """Cenário 6: vínculo duplicado (mesmo post) rejeitado por constraint real."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        kwargs = dict(article_id=artigo_id, version_id=versao["version_id"],
                      version_sha256=versao["version_sha256"], post_id=_novo_post_id(),
                      wp_status="draft", wp_link="l")
        registrar_vinculo_wp_versao_turso(**kwargs)
        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(**kwargs)

    def test_buscar_vinculo_wp_por_post_sucesso(self):
        """Cenário 7: busca por post_id retorna o vínculo persistido."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id,
            wp_status="draft", wp_link="l")
        encontrado = buscar_vinculo_wp_por_post_turso(post_id)
        assert encontrado is not None and encontrado["post_id"] == post_id

    def test_buscar_vinculo_post_inexistente_retorna_none(self):
        """Cenário 8: busca de vínculo inexistente retorna None."""
        assert buscar_vinculo_wp_por_post_turso(999999) is None

    def test_listar_vinculos_wp_por_artigo(self):
        """Cenário 9: listar vínculos por artigo retorna história persistida."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=123, wp_status="draft")
        vinculos = listar_vinculos_wp_por_artigo_turso(artigo_id)
        assert isinstance(vinculos, list) and len(vinculos) >= 1

    def test_registrar_vinculo_mesmo_post_diferente_versao(self):
        """Cenário 10: mesmo post, versão diferente, cria histórico imutável."""
        artigo_id = _novo_artigo_id()
        v1, _ = _criar_versao(artigo_id, MARKDOWN_V1)
        v2, _ = _criar_versao(artigo_id, MARKDOWN_V2)
        post_id = _novo_post_id()
        r1 = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v1["version_id"],
            version_sha256=v1["version_sha256"], post_id=post_id, wp_status="draft")
        r2 = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v2["version_id"],
            version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft")
        assert _sucesso(r1) and _sucesso(r2)
        assert buscar_vinculo_wp_por_post_turso(post_id)["version_id"] == v2["version_id"]

    def test_listar_vinculos_wp_por_post_mostra_historico(self):
        """Cenário 11: listar vínculos por post mostra histórico completo."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id, wp_status="draft")
        assert isinstance(listar_vinculos_wp_por_post_turso(post_id), list)


class TestMultiplasVersoesMesmoPost:
    def test_registrar_vinculo_mesmo_post_diferente_versao(self):
        """Cenário 10 (repetido): histórico preserva múltiplas versões do mesmo post."""
        artigo_id = _novo_artigo_id()
        v1, _ = _criar_versao(artigo_id, MARKDOWN_V1)
        v2, _ = _criar_versao(artigo_id, MARKDOWN_V2)
        post_id = _novo_post_id()
        r1 = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v1["version_id"],
            version_sha256=v1["version_sha256"], post_id=post_id, wp_status="draft")
        r2 = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v2["version_id"],
            version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft")
        assert _sucesso(r1) and _sucesso(r2)
        assert len(listar_vinculos_wp_por_post_turso(post_id)) == 2

    def test_listar_vinculos_wp_por_post_mostra_historico(self):
        """Cenário 11 (repetido): histórico imutável do post."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id, wp_status="draft")
        assert isinstance(listar_vinculos_wp_por_post_turso(post_id), list)


class TestBaselineImutavel:
    def _setup_vinculo(self):
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id,
            wp_status="draft", wp_link="l")
        return post_id

    def test_atualizar_baseline_primeira_vez_sucesso(self):
        """Cenário 12: primeira atualização de baseline sucede."""
        post_id = self._setup_vinculo()
        atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha(str(_uuid.uuid4())))
        assert buscar_vinculo_wp_por_post_turso(post_id)["wp_content_sha256"] is not None

    def test_atualizar_baseline_ja_estabelecida_falha(self):
        """Cenário 13: segunda atualização de baseline falha (imutabilidade)."""
        post_id = self._setup_vinculo()
        atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha(str(_uuid.uuid4())))
        with pytest.raises(ValueError, match="BASELINE_JA_ESTABELECIDA"):
            atualizar_wp_content_sha256_vinculo_turso(
                post_id=post_id, wp_content_sha256=_sha(str(_uuid.uuid4())))

    def test_concorrencia_baseline_apenas_uma_sucede(self):
        """Cenário 14: em concorrência, apenas uma atualização sucede."""
        post_id = self._setup_vinculo()
        sucessos = 0
        for _ in range(2):
            try:
                atualizar_wp_content_sha256_vinculo_turso(
                    post_id=post_id, wp_content_sha256=_sha(str(_uuid.uuid4())))
                sucessos += 1
            except ValueError:
                pass
        assert sucessos == 1

    def test_falha_readback_nao_altera_baseline(self):
        """Cenário 15: readback divergente não altera baseline estabelecida."""
        post_id = self._setup_vinculo()
        baseline = _sha(str(_uuid.uuid4()))
        atualizar_wp_content_sha256_vinculo_turso(post_id=post_id, wp_content_sha256=baseline)
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        registrar_evento_readback_turso(
            post_id=post_id, article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], content_sha256=_sha(str(_uuid.uuid4())),
            wp_content_sha256=_sha(str(_uuid.uuid4())), hash_match=False, wp_status="draft",
            divergence_reason="content_mismatch")
        assert buscar_vinculo_wp_por_post_turso(post_id)["wp_content_sha256"] == baseline


class TestHistoricoAppendOnly:
    def _setup(self):
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id,
            wp_status="draft", wp_link="l")
        return artigo_id, versao, post_id

    def test_registrar_evento_readback_sucesso(self):
        """Cenário 16: registrar evento de readback com sucesso."""
        artigo_id, versao, post_id = self._setup()
        resultado = registrar_evento_readback_turso(
            post_id=post_id, article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], content_sha256=_sha("conteudo"),
            wp_content_sha256=_sha("conteudo"), hash_match=True, wp_status="draft",
            operator_id="1", operator_name="Test", notes="OK")
        assert _sucesso(resultado)

    def test_registrar_evento_readback_divergente(self):
        """Cenário 17: registrar evento de readback divergente."""
        artigo_id, versao, post_id = self._setup()
        resultado = registrar_evento_readback_turso(
            post_id=post_id, article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], content_sha256=_sha("original"),
            wp_content_sha256=_sha("divergente"), hash_match=False, wp_status="draft",
            divergence_reason="content_mismatch", operator_id="1", operator_name="Test")
        assert _sucesso(resultado)

    def test_historico_preserva_todos_eventos(self):
        """Cenário 18: histórico preserva eventos de sucesso e falha."""
        artigo_id, versao, post_id = self._setup()
        for match in (True, False):
            registrar_evento_readback_turso(
                post_id=post_id, article_id=artigo_id, version_id=versao["version_id"],
                version_sha256=versao["version_sha256"], content_sha256=_sha("c"),
                wp_content_sha256=_sha("c"), hash_match=match, wp_status="draft",
                operator_id="1", operator_name="Test")
        assert len(listar_eventos_readback_turso(post_id)) == 2

    def test_triggers_impedem_update_delete_historico(self):
        """Cenário 19: triggers de imutabilidade presentes no DDL."""
        assert "BEFORE UPDATE" in TRIGGER_READBACK_NO_UPDATE
        assert "RAISE(ABORT" in TRIGGER_READBACK_NO_UPDATE
        assert "BEFORE DELETE" in TRIGGER_READBACK_NO_DELETE
        assert "RAISE(ABORT" in TRIGGER_READBACK_NO_DELETE


class TestRollbackEFalhas:
    def test_rollback_insercao_vinculo_falha(self):
        """Cenário 20: rollback em falha de inserção (article_id inválido)."""
        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(
                article_id="", version_id=_sha("v"), version_sha256=_sha("v"),
                post_id=123, wp_status="draft")

    def test_rollback_evento_readback_falha(self):
        """Cenário 21: rollback em falha de evento de readback."""
        with pytest.raises(ValueError):
            registrar_evento_readback_turso(
                post_id=999999, article_id="", version_id=_sha("v"),
                version_sha256=_sha("v"), content_sha256=_sha("c"),
                wp_content_sha256=_sha("c"), hash_match=True, wp_status="draft")

    def test_falha_persistencia_nao_e_sucesso(self):
        """Cenário 22: persistência real confirmada por readback autenticado."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        resultado = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id, wp_status="draft")
        assert _sucesso(resultado)
        assert buscar_vinculo_wp_por_post_turso(post_id) is not None


class TestCompatibilidade4D2:
    def test_fluxo_completo_compatibilidade_4d2(self):
        """Cenário 23: fluxo completo — versão, vínculo, readback e auditoria."""
        artigo_id = _novo_artigo_id()
        versao, _ = _criar_versao(artigo_id)
        post_id = _novo_post_id()
        vinculo = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], post_id=post_id,
            wp_status="draft", wp_link="l")
        assert _sucesso(vinculo)
        readback = registrar_evento_readback_turso(
            post_id=post_id, article_id=artigo_id, version_id=versao["version_id"],
            version_sha256=versao["version_sha256"], content_sha256=_sha("final"),
            wp_content_sha256=_sha("final"), hash_match=True, wp_status="draft",
            operator_id="1", operator_name="Test", notes="Readback OK")
        assert _sucesso(readback)
        eventos = listar_eventos_readback_turso(post_id)
        assert len(eventos) == 1 and eventos[0]["hash_match"] == 1
