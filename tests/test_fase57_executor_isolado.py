"""Fase 5.7 — executor isolado e canal autenticado (contrato local).

Os canais ``StubChannel`` são dublês da INTERFACE, usados apenas para
exercitar validações. Eles NÃO provam criptografia, isolamento de processo
nem autenticidade real — o canal padrão continua bloqueado.
"""
from dataclasses import fields
from unittest.mock import patch

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator
from mkt_flow_p0 import editorial_transport as transport
from mkt_flow_p0 import editorial_broker_transport as broker
from tests.test_fase54_identidade_bypass import _broker_call, _broker_destination, _call

SITE = "https://conexotech.com.br"
CORR = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"
NOW = 1_800_000_000.0


def _request(*, correlation=CORR, action="publish", resource=SITE + ":article:a:version:v"):
    return ex.IdentityRequest(correlation_id=correlation, action=action,
                              resource=resource, client_id="trusted-client")


def _identity(*, correlation=CORR, identity_type="human", expires=NOW + 60,
              issued_at=NOW, issuer="trusted-issuer", audience="mkt-rss",
              credential="cred-1"):
    return ex.ChannelIdentity(
        correlation_id=correlation, operator_id="op-1", operator_name="Operador",
        identity_type=identity_type, issuer=issuer, audience=audience,
        issued_at=issued_at, expires_at=expires, credential_id=credential)


class StubChannel(ex.ExecutorChannel):
    """Dublê de interface; não é provedor nem canal seguro."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def transmit(self, request):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.result


def _policy(**kwargs):
    base = dict(allowed_issuers=("trusted-issuer",), allowed_audiences=("mkt-rss",),
                human_resources=(SITE + ":human:"), service_resources=(SITE + ":service:"))
    base.update(kwargs)
    return ex.ScopedExecutorPolicy(**base)


def _executor(channel, policy=None):
    return ex.IdentityExecutor(channel, policy=policy or _policy(), clock=lambda: NOW)


# --- isolamento e emissão ---------------------------------------------------

def test_request_nao_aceita_operator_ou_autenticador_do_chamador():
    nomes = {f.name for f in fields(ex.IdentityRequest)}
    assert "operator" not in nomes and "authenticator" not in nomes


def test_chamador_nao_pode_injetar_autenticador_no_executor():
    executor = ex.default_executor()
    with pytest.raises(TypeError):
        executor.request_identity(_request(), operator_authenticator=object())


def test_executor_padrao_bloqueia_toda_emissao():
    resposta = ex.default_executor().request_identity(_request())
    assert resposta.status == "DENIED"
    assert resposta.error_code == "EXECUTOR_CHANNEL_UNAVAILABLE"
    assert resposta.operator is None


def test_emissao_direta_nao_concede_autorizacao_de_operacao():
    """issue_operator() cria objeto, mas não emite resposta do executor."""
    from mkt_flow_p0.editorial_identity_provider import issue_operator
    operador = issue_operator("op", "Operador", "teste")
    resposta = ex.default_executor().request_identity(_request())
    assert resposta.granted is False
    assert operador is not resposta.operator


# --- canal -----------------------------------------------------------------

def test_cliente_nao_autenticado_e_bloqueado():
    resposta = _executor(StubChannel(error=ex.ChannelError("EXECUTOR_CLIENT_UNAUTHENTICATED"))) \
        .request_identity(_request())
    assert resposta.error_code == "EXECUTOR_CLIENT_UNAUTHENTICATED"


def test_mensagem_alterada_e_bloqueada():
    resposta = _executor(StubChannel(result=_identity(correlation=OTHER))) \
        .request_identity(_request())
    assert resposta.error_code == "EXECUTOR_RESPONSE_CORRELATION_MISMATCH"


def test_correlacao_invalida_e_rejeitada():
    with pytest.raises(ValueError, match="EXECUTOR_CORRELATION_INVALID"):
        _request(correlation="invalida")


def test_solicitacao_repetida_e_bloqueada():
    executor = _executor(StubChannel(result=_identity()))
    first = ex.IdentityRequest(correlation_id=CORR, action="publish",
                               resource=SITE + ":human:r", client_id="trusted-client")
    assert executor.request_identity(first).granted is True
    repeat = ex.IdentityRequest(correlation_id=CORR, action="publish",
                                resource=SITE + ":human:r", client_id="trusted-client")
    assert executor.request_identity(repeat).error_code == "IDENTITY_REPLAY_DETECTED"


def test_credencial_expirada_e_bloqueada():
    resposta = _executor(StubChannel(result=_identity(expires=NOW - 1,
              issued_at=NOW - 60))) \
        .request_identity(_request())
    assert resposta.error_code == "IDENTITY_EXPIRED"


def test_falha_de_comunicacao_e_bloqueada():
    resposta = _executor(StubChannel(error=RuntimeError("offline"))) \
        .request_identity(_request())
    assert resposta.error_code == "EXECUTOR_COMMUNICATION_FAILED"


# --- autorização -----------------------------------------------------------

def test_emissor_incorreto_e_bloqueado():
    resposta = _executor(StubChannel(result=_identity(issuer="atacante"))) \
        .request_identity(_request())
    assert resposta.error_code == "IDENTITY_NOT_AUTHORIZED"


def test_audiencia_incorreta_e_bloqueada():
    resposta = _executor(StubChannel(result=_identity(audience="outro"))) \
        .request_identity(_request())
    assert resposta.error_code == "IDENTITY_NOT_AUTHORIZED"


def test_humano_nao_usa_permissao_de_servico():
    req = _request(resource=SITE + ":service:r")
    resposta = _executor(StubChannel(result=_identity())) \
        .request_identity(req)
    assert resposta.error_code == "IDENTITY_NOT_AUTHORIZED"


def test_servico_nao_usa_permissao_humana():
    req = _request(action="schedule", resource=SITE + ":service:r")
    resposta = _executor(StubChannel(
        result=_identity(identity_type="service"))) \
        .request_identity(req)
    assert resposta.error_code == "IDENTITY_NOT_AUTHORIZED"


def test_autorizacao_indisponivel_bloqueia():
    class Falha(ex.ExecutorPolicy):
        def authorize(self, identity, action, resource):
            raise RuntimeError("policy offline")

    resposta = _executor(StubChannel(result=_identity()), policy=Falha()) \
        .request_identity(_request())
    assert resposta.error_code == "EXECUTOR_AUTHORIZATION_UNAVAILABLE"


def test_grant_valido_e_emitido_pelo_executor():
    req = _request(resource=SITE + ":human:r")
    resposta = _executor(StubChannel(result=_identity())) \
        .request_identity(req)
    assert resposta.granted is True
    assert resposta.action == "publish" and resposta.resource == req.resource
    assert resposta.operator is not None
    assert resposta.expires_at > NOW
    assert resposta.action == "publish" and resposta.resource == req.resource
    assert resposta.operator is not None
    assert resposta.expires_at > NOW


# --- integração ------------------------------------------------------------

def test_publicacao_sem_executor_continua_bloqueada():
    with patch.object(transport.requests, "post") as post, \
         patch.object(transport.requests, "get") as get:
        resultado = _call(operator_authenticator=DenyAllAuthenticator())
    assert "IDENTITY_AUTHENTICATOR_MISSING" in str(resultado.get("reason", ""))
    post.assert_not_called()
    get.assert_not_called()


def test_broker_direto_sem_executor_continua_bloqueado(monkeypatch):
    _broker_destination(monkeypatch)
    with pytest.raises(broker.BrokerBlocked, match="IDENTITY_AUTHENTICATOR_MISSING"):
        _broker_call(operator_authenticator=DenyAllAuthenticator())


def test_resposta_invalida_do_executor_nao_vira_identidade():
    resposta = ex.default_executor().request_identity(_request())
    assert not resposta.granted
    assert resposta.operator is None
    assert resposta.correlation_id == CORR
