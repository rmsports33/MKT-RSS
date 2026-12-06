"""Autenticador determinístico EXCLUSIVO DE TESTE.

Não é provedor de produção, não lê segredos e não autentica pessoa real.
Os "credenciais" aqui são tokens sintéticos usados apenas para exercitar o
contrato `OperatorAuthenticator`.
"""
from mkt_flow_p0.editorial_identity_provider import (
    ACTION_PUBLISH,
    ACTION_SCHEDULE,
    IdentityNotAuthenticated,
    OperatorAuthenticator,
    issue_operator,
)

TEST_CREDENTIAL = "synthetic-test-credential-not-a-secret"
TEST_CONTEXT = {"credential": TEST_CREDENTIAL}
TEST_OPERATOR = issue_operator(
    operator_id="test-operator", operator_name="Operador de Teste",
    source="deterministic_test_authenticator",
)


class TestAuthenticator(OperatorAuthenticator):
    """Aceita apenas o contexto sintético e autoriza ações/recursos configurados."""

    def __init__(self, *, allowed_actions=None, allowed_resources=None, operator=None):
        self.allowed_actions = frozenset(
            (ACTION_PUBLISH, ACTION_SCHEDULE) if allowed_actions is None else allowed_actions)
        self.allowed_resources = tuple(allowed_resources or ("https://conexotech.com.br",))
        self.operator = operator or TEST_OPERATOR

    def authenticate(self, auth_context):
        # None é aceito apenas para preservar chamadores de teste legados;
        # produção usa o padrão fail-closed (sem autenticador configurado).
        if auth_context is None:
            return self.operator
        if (not isinstance(auth_context, dict)
                or auth_context.get("credential") != TEST_CREDENTIAL):
            raise IdentityNotAuthenticated()
        return self.operator

    def authorize(self, operator, action, resource):
        if action not in self.allowed_actions:
            return False
        if not isinstance(resource, str):
            return False
        return resource.startswith(tuple(self.allowed_resources))


class UnavailableAuthenticator(OperatorAuthenticator):
    """Simula provedor fora do ar: qualquer falha deve bloquear, não aprovar."""

    def authenticate(self, auth_context):
        raise RuntimeError("simulated provider outage")

    def authorize(self, operator, action, resource):
        return True


class InvalidIdentityAuthenticator(OperatorAuthenticator):
    """Devolve algo que não é AuthenticatedOperator: nunca é aceito."""

    def authenticate(self, auth_context):
        return {"operator_id": "declarado", "operator_name": "Declarado"}

    def authorize(self, operator, action, resource):
        return True


class DeclaredOnlyAuthenticator(OperatorAuthenticator):
    """Autentica, mas só autoriza outra ação/outro recurso."""

    def __init__(self, *, actions=(), resources=()):
        self.actions = frozenset(actions)
        self.resources = tuple(resources)

    def authenticate(self, auth_context):
        return TEST_OPERATOR

    def authorize(self, operator, action, resource):
        return action in self.actions and str(resource).startswith(self.resources)


TEST_AUTHENTICATOR = TestAuthenticator()
