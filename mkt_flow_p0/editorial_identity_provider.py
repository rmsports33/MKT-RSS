"""Contrato de identidade autenticada para operações editoriais protegidas.

Este módulo NÃO implementa provedor real algum. O padrão é fail-closed:
sem autenticador explicitamente configurado pelo executor confiável, toda
operação protegida (``publish``/``schedule``) é bloqueada.

Distinção central:
- identidade *declarada* (``operator_id``/``operator_name``/``actor_id``
  informados pelo chamador) é dado não autenticado e nunca autoriza escrita;
- identidade *autenticada* é o objeto ``AuthenticatedOperator`` devolvido
  por ``OperatorAuthenticator.authenticate(auth_context)``, com origem em
  contexto confiável, não em campos do pacote.

A autorização é sempre verificada para uma ação (``publish``/``schedule``)
e para um recurso concreto (artigo/versão ou versão/post do broker).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

# Marcador privado de emissão. Não é prova criptográfica: impede apenas a
# fabricação acidental/direta de AuthenticatedOperator por chamadores que
# não passam pelo emissor do módulo. A autenticidade real depende do
# provedor externo e de tokens assinados (fase de integração).
_ISSUANCE_MARKER = object()

ACTION_PUBLISH = "publish"
ACTION_SCHEDULE = "schedule"
PROTECTED_ACTIONS = frozenset((ACTION_PUBLISH, ACTION_SCHEDULE))


class IdentityError(ValueError):
    """Base dos bloqueios de identidade; ``code`` é estável para auditoria."""

    code = "IDENTITY_ERROR"

    def __init__(self, message: str | None = None):
        super().__init__(message or self.code)


class AuthenticatorMissing(IdentityError):
    code = "IDENTITY_AUTHENTICATOR_MISSING"


class AuthenticatorUnavailable(IdentityError):
    code = "IDENTITY_AUTHENTICATOR_UNAVAILABLE"


class IdentityNotAuthenticated(IdentityError):
    code = "IDENTITY_NOT_AUTHENTICATED"


class IdentityInvalid(IdentityError):
    code = "IDENTITY_INVALID"


class AuthorizationDenied(IdentityError):
    code = "IDENTITY_NOT_AUTHORIZED"


class DeclaredIdentityRejected(IdentityError):
    code = "IDENTITY_DECLARED_NOT_AUTHENTICATED"


@dataclass(frozen=True)
class AuthenticatedOperator:
    """Identidade emitida por um autenticador confiável — não pelo chamador."""

    operator_id: str | int
    operator_name: str
    source: str
    _issued: object = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if isinstance(self.operator_id, bool):
            raise IdentityInvalid()
        if isinstance(self.operator_id, int):
            if self.operator_id <= 0:
                raise IdentityInvalid()
        elif not isinstance(self.operator_id, str) or not self.operator_id.strip():
            raise IdentityInvalid()
        if not isinstance(self.operator_name, str) or not self.operator_name.strip():
            raise IdentityInvalid()
        if not isinstance(self.source, str) or not self.source.strip():
            raise IdentityInvalid()
        if self._issued is not _ISSUANCE_MARKER:
            raise IdentityInvalid("IDENTITY_OPERATOR_FORGED")


def issue_operator(operator_id, operator_name, source) -> AuthenticatedOperator:
    """Única via de emissão suportada para provedores autenticadores."""
    return AuthenticatedOperator(operator_id, operator_name, source, _ISSUANCE_MARKER)


class OperatorAuthenticator(ABC):
    """Interface conceitual: identidade autenticada + autorização por ação/recurso."""

    @abstractmethod
    def authenticate(self, auth_context):
        """Devolve AuthenticatedOperator ou levanta IdentityError."""

    @abstractmethod
    def authorize(self, operator, action, resource) -> bool:
        """Somente ``True`` literal autoriza; qualquer outra coisa bloqueia."""


class DenyAllAuthenticator(OperatorAuthenticator):
    """Padrão de produção até um provedor real ser configurado pelo executor."""

    def authenticate(self, auth_context):
        raise AuthenticatorMissing()

    def authorize(self, operator, action, resource):
        return False


_configured_authenticator: OperatorAuthenticator | None = None


def configure_authenticator(authenticator: OperatorAuthenticator | None) -> None:
    """Instala o provedor confiável. ``None`` restaura o estado fail-closed."""
    global _configured_authenticator
    if authenticator is not None and not isinstance(authenticator, OperatorAuthenticator):
        raise IdentityInvalid()
    _configured_authenticator = authenticator


def current_authenticator():
    """Nunca cria provedor implícito: sem configuração, retorna ``None``."""
    return _configured_authenticator


def reject_declared_identity(operator_identity) -> None:
    """Nenhum objeto de identidade entregue pelo chamador é credencial.

    Mesmo um ``AuthenticatedOperator`` emitido por ``issue_operator()`` não
    prova que a operação *atual* foi autenticada: ele pode ter sido emitido
    para outra ação, outro recurso ou outra requisição. A identidade válida
    somente chega por ``require_identity()``, a partir do provedor confiável.
    """
    if operator_identity is None:
        return
    raise DeclaredIdentityRejected()


def editorial_resource(package, *, site: str) -> str:
    """Recurso estável e vinculado ao conteúdo/versão do pacote editorial."""
    payload = package.get("payload", {}) if isinstance(package, dict) else {}
    if not isinstance(payload, dict):
        payload = {}
    article = payload.get("article_id")
    version = payload.get("version_id")
    if isinstance(article, str) and article.strip() and isinstance(version, str) and version.strip():
        return f"{site}:article:{article}:version:{version}"
    return f"{site}:editorial-package"


def broker_resource(*, version_sha256, post_id, site: str) -> str:
    """Recurso do broker vinculado à versão e ao post aprovados."""
    version = version_sha256 if isinstance(version_sha256, str) and version_sha256 else "unknown"
    post = str(post_id) if isinstance(post_id, int) and post_id > 0 else "unknown"
    return f"{site}:broker:version:{version}:post:{post}"


def require_identity(authenticator, auth_context, *, action: str, resource: str) -> AuthenticatedOperator:
    """Autentica e autoriza; falha fecha em qualquer etapa.

    Exceções do provedor são convertidas em ``AuthenticatorUnavailable``:
    indisponibilidade nunca vira aprovação nem é silenciada.
    """
    if action not in PROTECTED_ACTIONS:
        raise IdentityInvalid("IDENTITY_ACTION_INVALID")
    if not isinstance(resource, str) or not resource.strip():
        raise IdentityInvalid("IDENTITY_RESOURCE_INVALID")
    if authenticator is None:
        raise AuthenticatorMissing()
    if not isinstance(authenticator, OperatorAuthenticator):
        raise IdentityInvalid()

    try:
        operator = authenticator.authenticate(auth_context)
    except IdentityError:
        raise
    except Exception as exc:  # provedor indisponível/erro inesperado
        raise AuthenticatorUnavailable(
            f"IDENTITY_AUTHENTICATOR_UNAVAILABLE: {type(exc).__name__}") from None
    if not isinstance(operator, AuthenticatedOperator):
        raise IdentityNotAuthenticated()

    try:
        allowed = authenticator.authorize(operator, action, resource)
    except IdentityError:
        raise
    except Exception as exc:
        raise AuthenticatorUnavailable(
            f"IDENTITY_AUTHENTICATOR_UNAVAILABLE: {type(exc).__name__}") from None
    if allowed is not True:
        raise AuthorizationDenied(f"IDENTITY_NOT_AUTHORIZED: {action}")
    return operator
