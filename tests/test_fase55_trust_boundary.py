"""Fase 5.5 — fronteira de confiança: emissão de identidade autenticada.

Testes unitários locais, sem rede, sem segredos e sem provedor real.
O marcador de emissão é uma barreira anti-fabricação, NÃO prova
criptográfica — a autenticidade real depende do provedor externo.
"""
import pytest

from mkt_flow_p0 import editorial_identity_provider as identity
from mkt_flow_p0.editorial_identity_provider import (
    ACTION_PUBLISH,
    AuthenticatedOperator,
    IdentityInvalid,
    issue_operator,
    reject_declared_identity,
    require_identity,
)
from tests._identity_test_support import TEST_AUTHENTICATOR, TEST_CONTEXT


def test_fabricacao_direta_de_operador_autenticado_bloqueada():
    with pytest.raises(IdentityInvalid, match="IDENTITY_OPERATOR_FORGED"):
        AuthenticatedOperator(operator_id=3, operator_name="Falsificado",
                              source="chamador_nao_confiavel")


def test_operador_emitido_pelo_modulo_nao_e_credencial_do_chamador():
    operador = issue_operator(3, "Operador Legítimo", "emissor_local_de_teste")
    assert operador.operator_id == 3
    with pytest.raises(identity.DeclaredIdentityRejected):
        reject_declared_identity(operador)


def test_identidade_declarada_por_chamador_continua_rejeitada():
    with pytest.raises(identity.DeclaredIdentityRejected):
        reject_declared_identity({"operator_id": 3, "operator_name": "Declarado"})


def test_emissao_valida_nao_substitui_autenticacao_do_provedor():
    """Um objeto emitido não autoriza por si: exige autenticador + autorização."""
    operador = issue_operator(3, "Operador", "emissor_local_de_teste")
    resultado = require_identity(TEST_AUTHENTICATOR, TEST_CONTEXT,
                                 action=ACTION_PUBLISH,
                                 resource="https://conexotech.com.br:editorial-package")
    assert resultado.operator_id == "test-operator"
    assert operador is not resultado
