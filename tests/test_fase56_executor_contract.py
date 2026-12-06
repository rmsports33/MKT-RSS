"""Fase 5.6 — contrato do executor: identidade entregue pelo chamador nunca é credencial.

Testes direcionados, offline, sem provedor externo e sem publicação real.
"""
from unittest.mock import patch

import pytest

from mkt_flow_p0 import editorial_transport as transport
from mkt_flow_p0 import editorial_broker_transport as broker
from mkt_flow_p0.editorial_identity_provider import issue_operator
from tests._identity_test_support import TEST_AUTHENTICATOR, TEST_CONTEXT

from tests.test_fase54_identidade_bypass import _broker_call, _broker_destination, _call

OPERADOR_EMITIDO = issue_operator(3, "Operador", "emissor_local_de_teste")


def test_publish_rejeita_operador_emitido_entregue_pelo_chamador():
    with patch.object(transport.requests, "post") as post, \
         patch.object(transport.requests, "get") as get:
        resultado = _call(operator_identity=OPERADOR_EMITIDO,
                          operator_authenticator=TEST_AUTHENTICATOR,
                          auth_context=TEST_CONTEXT)
    assert "IDENTITY_DECLARED_NOT_AUTHENTICATED" in str(resultado.get("reason", ""))
    post.assert_not_called()
    get.assert_not_called()


def test_schedule_rejeita_operador_emitido_entregue_pelo_chamador():
    with patch.object(transport.requests, "post") as post, \
         patch.object(transport.requests, "get") as get:
        resultado = _call(intent="schedule", operator_identity=OPERADOR_EMITIDO,
                          operator_authenticator=TEST_AUTHENTICATOR,
                          auth_context=TEST_CONTEXT)
    assert "IDENTITY_DECLARED_NOT_AUTHENTICATED" in str(resultado.get("reason", ""))
    post.assert_not_called()
    get.assert_not_called()


def test_broker_rejeita_operador_emitido_entregue_pelo_chamador(monkeypatch):
    _broker_destination(monkeypatch)
    with pytest.raises(broker.BrokerBlocked, match="IDENTITY_DECLARED_NOT_AUTHENTICATED"):
        _broker_call(operator_identity=OPERADOR_EMITIDO,
                     operator_authenticator=TEST_AUTHENTICATOR,
                     auth_context=TEST_CONTEXT)
