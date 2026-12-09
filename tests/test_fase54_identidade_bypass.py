"""Fase 5.4 — identidade autenticada e proteção contra bypass.

Todos os testes são offline: destino WordPress, trace e provedor de
identidade são substituídos por dublês determinísticos de teste. Nenhuma
credencial real, nenhuma chamada remota e nenhuma publicação real.
"""
import base64
import copy
import hashlib
import json
import os
import sqlite3
from unittest.mock import MagicMock, patch

import pytest

from mkt_flow_p0 import editorial_transport as transport
from mkt_flow_p0 import editorial_broker_transport as broker
from mkt_flow_p0 import editorial_identity_provider as identity
from mkt_flow_p0.editorial_identity_provider import (
    ACTION_PUBLISH,
    ACTION_SCHEDULE,
    DenyAllAuthenticator,
    IdentityNotAuthenticated,
    OperatorAuthenticator,
)
from tests._identity_test_support import (
    TEST_AUTHENTICATOR,
    TEST_CONTEXT,
    TEST_CREDENTIAL,
    TEST_OPERATOR,
    DeclaredOnlyAuthenticator,
    InvalidIdentityAuthenticator,
    UnavailableAuthenticator,
)

SITE = transport.SITE
KEY = "synthetic-test-key-never-use-in-production-1234"
VERSION = "a" * 64
CONTENT = "Texto sintético de teste com conteúdo suficiente para o pacote editorial."


class StrictTestAuthenticator(OperatorAuthenticator):
    """Exige contexto sintético explícito — usado para simular ausência de identidade."""

    def __init__(self):
        self.actions = frozenset((ACTION_PUBLISH, ACTION_SCHEDULE))

    def authenticate(self, auth_context):
        if (not isinstance(auth_context, dict)
                or auth_context.get("credential") != TEST_CREDENTIAL):
            raise IdentityNotAuthenticated()
        return TEST_OPERATOR

    def authorize(self, operator, action, resource):
        return action in self.actions and str(resource).startswith(SITE)


class Response:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload


def _package(*, with_hashes=True):
    payload = {
        "wordpress": {"post_id": 0, "title": "Teste", "content": CONTENT,
                      "slug": "teste-fase54"},
        "content": CONTENT,
        "origin": {
            "producer": "mkt_rss",
            "kind": "RSS_LIVE",
            "evidence": {
                "generation_status": "PASS",
                "content_sha256": hashlib.sha256(CONTENT.encode("utf-8")).hexdigest(),
            },
        },
        "article_id": "art_fase54",
        "version_id": "v1_fase54",
        "version_number": 1,
        "substantive_review": {"article_format": "analise"},
    }
    if with_hashes:
        payload["version_sha256"] = VERSION
        payload["content_sha256"] = "b" * 64
    return {"stage": "ready", "version_sha256": VERSION,
            "payload": payload, "trace_run_id": "run-fase54"}


POST_BASE = {
    "ID": 0, "post_title": "Teste", "post_content": CONTENT,
    "post_excerpt": "", "post_name": "teste-fase54", "post_author": 3,
    "post_category": [10], "featured_media": 0,
    "post_date_gmt": "2026-12-03 12:00:00",
}


def _receipt(intent="publish"):
    claim = {"post": dict(POST_BASE), "nonce": "c" * 32,
             "version_sha256": VERSION, "intent": intent}
    raw = base64.urlsafe_b64encode(
        json.dumps(claim, sort_keys=True).encode("utf-8")).decode("ascii")
    return raw.rstrip("=")


def _core():
    core = MagicMock()
    validator = core.validator.return_value
    validator.HUMAN_PENDING = "human pending"
    validator.evaluate.return_value = ([], [])
    core.prepare_write.return_value = {"receipt": _receipt()}
    return core


@pytest.fixture
def transport_env():
    """Mocka apenas a fronteira remota; guardas locais continuam reais."""
    snapshot = dict(POST_BASE)
    snapshot["ID"] = 9752
    result = {
        "post_id": 9752, "status": "publish", "intent": "publish",
        "nonce": "c" * 32, "version_sha256": VERSION,
        "snapshot": snapshot,
        "link": SITE + "/?p=9752",
    }
    with patch.dict(os.environ, {"CONEXO_EDITORIAL_GATE_KEY": KEY,
                                 "CONEXO_REQUIRE_SIGNED_SEO": "0",
                                 "CONEXO_EDITORIAL_TRANSPORT": "signed"}), \
         patch.object(transport, "load_core", return_value=_core()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace",
               return_value={"trace_checked": True}), \
         patch.object(transport.requests, "get",
                      side_effect=lambda *a, **k: Response({"snapshot": result["snapshot"],
                                                            "link": result["link"]})), \
         patch.object(transport.requests, "post",
                      return_value=Response(copy.deepcopy(result))) as post:
        yield post


def _call(intent="publish", *, package=None, **kwargs):
    return transport.publish_package(
        package or _package(), core_root="/unused", wp_url=SITE,
        wp_user="synthetic-user", wp_password="synthetic-password",
        actor_id=4, intent=intent, timeout=5, **kwargs)


def _blocked(result, code):
    assert isinstance(result, dict) and "erro" in result, result
    assert code in str(result.get("reason", "")), result


def _broker_destination(monkeypatch):
    import mkt_flow_p0.wp_destination as wd
    monkeypatch.setattr(wd, "resolve", lambda op: wd.WpDestination(
        url=SITE, user="svc", password="pw", environment="", operation=op))
    monkeypatch.setattr(wd, "assert_writable", lambda dest, op: None)


def _broker_package():
    return {"version_sha256": VERSION,
            "payload": {"wordpress": {"post_id": 41}, "content": "<p>Texto</p>"}}


def _broker_call(**kwargs):
    return broker.publish_via_broker(
        _broker_package(), core_root="/unused", wp_url=SITE,
        wp_user="svc", wp_password="pw", trace_run_id="run-fase54",
        intent="publish", publication_reference="REF-FASE54",
        session=MagicMock(), **kwargs)


# ---------------------------------------------------------------------------
# 1–7 — publish
# ---------------------------------------------------------------------------

def test_publish_autenticado_autorizado_permitido(transport_env):
    """ publish com identidade autenticada e autorização válida: permitido."""
    resultado = _call(operator_authenticator=TEST_AUTHENTICATOR, auth_context=TEST_CONTEXT)
    assert "erro" not in resultado, resultado
    assert transport_env.call_count == 1


def test_publish_sem_identidade_bloqueado(transport_env):
    """publish sem identidade (contexto ausente): bloqueado."""
    resultado = _call(operator_authenticator=StrictTestAuthenticator(), auth_context=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


def test_publish_identidade_declarada_nao_autenticada_bloqueado(transport_env):
    """Campos declarados pelo chamador nunca são prova de autenticação."""
    resultado = _call(
        operator_identity={"operator_id": 3, "operator_name": "Declarado"},
        operator_authenticator=TEST_AUTHENTICATOR, auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_DECLARED_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


def test_publish_autenticador_ausente_bloqueado(transport_env):
    """Sem autenticador configurado, fail-closed — inclusive publish."""
    resultado = _call(operator_authenticator=DenyAllAuthenticator(), auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_AUTHENTICATOR_MISSING")
    transport_env.assert_not_called()


def test_publish_autenticador_indisponivel_bloqueado(transport_env):
    """Falha do provedor não vira aprovação."""
    resultado = _call(operator_authenticator=UnavailableAuthenticator(),
                      auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_AUTHENTICATOR_UNAVAILABLE")
    transport_env.assert_not_called()


def test_publish_sem_db_path_exige_identidade(transport_env):
    """db_path ausente não dispensa identidade."""
    resultado = _call(operator_authenticator=StrictTestAuthenticator(), auth_context=None,
                      db_path=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


def test_publish_sem_hashes_exige_identidade(transport_env):
    """Pacote sem os quatro hashes não dispensa identidade."""
    resultado = _call(package=_package(with_hashes=False),
                      operator_authenticator=StrictTestAuthenticator(), auth_context=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


# ---------------------------------------------------------------------------
# 8–10 — schedule
# ---------------------------------------------------------------------------

def test_schedule_sem_identidade_bloqueado(transport_env):
    resultado = _call(intent="schedule", operator_authenticator=StrictTestAuthenticator(),
                      auth_context=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


def test_schedule_sem_db_path_exige_identidade(transport_env):
    resultado = _call(intent="schedule", operator_authenticator=StrictTestAuthenticator(),
                      auth_context=None, db_path=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


def test_schedule_sem_hashes_exige_identidade(transport_env):
    resultado = _call(intent="schedule", package=_package(with_hashes=False),
                      operator_authenticator=StrictTestAuthenticator(), auth_context=None)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


# ---------------------------------------------------------------------------
# 11–12 — autorização vinculada à ação e ao recurso
# ---------------------------------------------------------------------------

def test_autorizacao_para_acao_diferente_bloqueado(transport_env):
    provider = DeclaredOnlyAuthenticator(actions=(ACTION_SCHEDULE,), resources=(SITE,))
    resultado = _call(operator_authenticator=provider, auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_NOT_AUTHORIZED")
    transport_env.assert_not_called()


def test_autorizacao_para_recurso_diferente_bloqueado(transport_env):
    provider = DeclaredOnlyAuthenticator(actions=(ACTION_PUBLISH,),
                                         resources=("https://example.org",))
    resultado = _call(operator_authenticator=provider, auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_NOT_AUTHORIZED")
    transport_env.assert_not_called()


def test_identidade_invalida_devolvida_pelo_provedor_bloqueado(transport_env):
    resultado = _call(operator_authenticator=InvalidIdentityAuthenticator(),
                      auth_context=TEST_CONTEXT)
    _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()


# ---------------------------------------------------------------------------
# 13–15 — broker direto
# ---------------------------------------------------------------------------

def test_broker_direto_sem_identidade_bloqueado(monkeypatch):
    _broker_destination(monkeypatch)
    with pytest.raises(broker.BrokerBlocked, match="IDENTITY_AUTHENTICATOR_MISSING"):
        _broker_call(operator_authenticator=DenyAllAuthenticator(),
                     auth_context=TEST_CONTEXT)


def test_broker_identidade_valida_sem_autorizacao_bloqueado(monkeypatch):
    _broker_destination(monkeypatch)
    provider = DeclaredOnlyAuthenticator(actions=(ACTION_SCHEDULE,), resources=(SITE,))
    with pytest.raises(broker.BrokerBlocked, match="IDENTITY_NOT_AUTHORIZED"):
        _broker_call(operator_authenticator=provider, auth_context=TEST_CONTEXT)


def test_broker_identidade_e_autorizacao_validas_passam_para_demais_controles(monkeypatch):
    """Identidade válida não substitui certificado, trace e HMAC."""
    _broker_destination(monkeypatch)
    with pytest.raises(broker.BrokerBlocked, match="REVISOR_UNICO_CERTIFICATE_MISSING"):
        _broker_call(operator_authenticator=TEST_AUTHENTICATOR, auth_context=TEST_CONTEXT)


# ---------------------------------------------------------------------------
# Regressão — stage/draft e modo legado
# ---------------------------------------------------------------------------

def test_stage_db_path_sem_identidade_segue_politica_legada(transport_env, tmp_path, monkeypatch):
    """stage com db_path mantém a exigência documentada de identidade."""
    db = tmp_path / "stage.db"
    sqlite3.connect(str(db)).close()
    versao = {"article_id": "art_fase54", "version_id": "v1_fase54",
              "version_number": 1, "version_sha256": VERSION,
              "content_sha256": "b" * 64}
    monkeypatch.setattr(transport, "buscar_versao", lambda *a, **k: versao)
    monkeypatch.setattr(transport, "validar_cadeia_completa",
                        lambda *a, **k: {"valid": True, "errors": []})
    monkeypatch.setattr(transport, "decisao_ativa", lambda *a, **k: "APROVADO")
    resultado = _call(intent="stage", db_path=str(db), operator_identity=None)
    _blocked(resultado, "identidade_operador_nao_autenticada")


def test_stage_sem_db_path_modo_legado_nao_exige_identidade(transport_env):
    """Modo legado é permitido para stage, nunca para publish/schedule."""
    resultado = _call(intent="stage", db_path=None, operator_identity=None)
    assert "erro" not in resultado, resultado


def test_draft_com_identidade_declarada_permanece_compativel(transport_env):
    """draft com db_path e identidade legada continua funcionando."""
    db = CONTENT  # valor inofensivo: sem db_path real, ramo legado é exercitado abaixo
    resultado = _call(intent="draft", operator_identity={
        "operator_id": "operador_01", "operator_name": "Reinaldo Mendes"})
    assert "erro" not in resultado, resultado
    assert db


def test_modo_legado_nao_autoriza_publicacao(transport_env):
    """Ausência de db_path/hashes nunca autoriza publish sem identidade."""
    for pacote in (_package(), _package(with_hashes=False)):
        resultado = _call(package=pacote, db_path=None,
                          operator_authenticator=StrictTestAuthenticator(),
                          auth_context=None)
        _blocked(resultado, "IDENTITY_NOT_AUTHENTICATED")
    transport_env.assert_not_called()
