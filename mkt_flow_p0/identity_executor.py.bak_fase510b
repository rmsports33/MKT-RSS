"""Executor local de identidade — primeira versão, SEM canal autenticado real.

ATENÇÃO: este módulo não é, por si, uma fronteira de segurança. Processo
separado e código privado em Python não autenticam nada. Enquanto não houver
canal autenticado provisionado pelo executor confiável, todas as solicitações
são bloqueadas (``BlockedExecutorChannel``). Nenhuma chave, token ou segredo
é criado, lido ou aceito aqui.

O chamador NÃO pode:
- enviar ``AuthenticatedOperator`` como prova;
- enviar autenticador Python arbitrário;
- declarar permissões, emissor, audiência ou validade;
- obter identidade sem resposta de um canal confiável.

A emissão de ``AuthenticatedOperator`` ocorre somente dentro deste módulo,
depois de autenticação pelo canal, validação temporal e autorização por
ação e recurso.
"""
from __future__ import annotations

import re
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from mkt_flow_p0.editorial_identity_provider import (
    PROTECTED_ACTIONS,
    IdentityInvalid,
    issue_operator,
)

_CORRELATION_RE = re.compile(r"[a-f0-9]{32}")
IDENTITY_TYPES = frozenset(("human", "service"))

_REPLAY_SCHEMA = """
CREATE TABLE IF NOT EXISTS replay_used (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    correlation_id TEXT NOT NULL UNIQUE,
    credential_id TEXT NOT NULL UNIQUE,
    used_at REAL NOT NULL,
    expires_at REAL NOT NULL
)
"""
_REPLAY_INDEX_CORRELATION = "CREATE INDEX IF NOT EXISTS idx_replay_correlation ON replay_used(correlation_id)"
_REPLAY_INDEX_CREDENTIAL = "CREATE INDEX IF NOT EXISTS idx_replay_credential ON replay_used(credential_id)"


class ChannelError(Exception):
    """Falha do canal de comunicação com o executor. ``code`` é estável."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class IdentityRequest:
    """Solicitação enviada ao executor. Campos declarados NÃO são prova."""

    correlation_id: str
    action: str
    resource: str
    client_id: str

    def __post_init__(self):
        if (not isinstance(self.correlation_id, str)
                or not _CORRELATION_RE.fullmatch(self.correlation_id)):
            raise IdentityInvalid("EXECUTOR_CORRELATION_INVALID")
        if self.action not in PROTECTED_ACTIONS:
            raise IdentityInvalid("IDENTITY_ACTION_INVALID")
        if not isinstance(self.resource, str) or not self.resource.strip():
            raise IdentityInvalid("IDENTITY_RESOURCE_INVALID")
        if not isinstance(self.client_id, str) or not self.client_id.strip():
            raise IdentityInvalid("EXECUTOR_CLIENT_INVALID")


@dataclass(frozen=True)
class ChannelIdentity:
    """Identidade atestada pelo canal — não pelo chamador.

    O campo ``resource`` pertence à solicitação; o executor valida o
    vínculo ação/recurso na política, não na identidade do cliente.
    """

    correlation_id: str
    operator_id: str | int
    operator_name: str
    identity_type: str
    issuer: str
    audience: str
    issued_at: float
    expires_at: float
    credential_id: str

    def __post_init__(self):
        if (not isinstance(self.correlation_id, str)
                or not _CORRELATION_RE.fullmatch(self.correlation_id)):
            raise IdentityInvalid("EXECUTOR_CORRELATION_INVALID")
        if (not isinstance(self.issued_at, (int, float))
                or not isinstance(self.expires_at, (int, float))
                or self.expires_at <= self.issued_at):
            raise IdentityInvalid("EXECUTOR_VALIDITY_INVALID")
        if self.identity_type not in IDENTITY_TYPES:
            raise IdentityInvalid("EXECUTOR_IDENTITY_TYPE_INVALID")
        for name in ("issuer", "audience", "credential_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise IdentityInvalid("EXECUTOR_IDENTITY_FIELDS_INVALID")
        if (not isinstance(self.issued_at, (int, float))
                or not isinstance(self.expires_at, (int, float))
                or self.expires_at <= self.issued_at):
            raise IdentityInvalid("EXECUTOR_VALIDITY_INVALID")


@dataclass(frozen=True)
class IdentityResponse:
    """Resposta ao chamador. Nunca contém segredos nem credenciais privadas."""

    correlation_id: str
    status: str
    error_code: str | None
    operator: object = None
    action: str | None = None
    resource: str | None = None
    expires_at: float | None = None
    issued_by: str = "conexo_identity_executor"

    @property
    def granted(self) -> bool:
        return self.status == "GRANTED" and self.operator is not None


class ExecutorChannel(ABC):
    """Interface do canal autenticado entre chamador e executor.

    A autenticação mútua, integridade e proteção de replay são
    responsabilidade da implementação do canal — não desta classe.
    """

    @abstractmethod
    def transmit(self, request: IdentityRequest) -> ChannelIdentity:
        """Devolve identidade atestada ou levanta ChannelError."""


class BlockedExecutorChannel(ExecutorChannel):
    """Padrão seguro: nenhuma infraestrutura provisionada => nenhuma emissão."""

    def transmit(self, request: IdentityRequest) -> ChannelIdentity:
        raise ChannelError("EXECUTOR_CHANNEL_UNAVAILABLE")


class ExecutorPolicy(ABC):
    """Autorização da ação e do recurso para um tipo de identidade."""

    @abstractmethod
    def authorize(self, identity: ChannelIdentity, action: str, resource: str) -> bool:
        ...


class DenyAllExecutorPolicy(ExecutorPolicy):
    def authorize(self, identity: ChannelIdentity, action: str, resource: str) -> bool:
        return False


class ScopedExecutorPolicy(ExecutorPolicy):
    """Política mínima: emissores/audiências permitidos, ações por tipo, recursos por prefixo."""

    def __init__(self, *, allowed_issuers, allowed_audiences, resource_prefixes=(),
                 human_actions=PROTECTED_ACTIONS, service_actions=("publish",),
                 human_resources=None, service_resources=None):
        self.allowed_issuers = frozenset(allowed_issuers)
        self.allowed_audiences = frozenset(allowed_audiences)
        self.resource_prefixes = tuple(resource_prefixes)
        self.human_actions = frozenset(human_actions)
        self.service_actions = frozenset(service_actions)
        def _as_prefix_tuple(value):
            if value is None:
                return ()
            if isinstance(value, str):
                return (value,)
            return tuple(value)

        self.human_resources = _as_prefix_tuple(
            human_resources or resource_prefixes or ())
        self.service_resources = _as_prefix_tuple(
            service_resources or resource_prefixes or ())

    def authorize(self, identity: ChannelIdentity, action: str, resource: str) -> bool:
        if identity.issuer not in self.allowed_issuers:
            return False
        if identity.audience not in self.allowed_audiences:
            return False
        human = identity.identity_type == "human"
        actions = self.human_actions if human else self.service_actions
        prefixes = self.human_resources if human else self.service_resources
        if action not in actions:
            return False
        if not isinstance(resource, str):
            return False
        if not prefixes:
            return False
        return resource.startswith(prefixes)


class IdentityExecutor:
    """Emite identidade somente após canal + validade + política."""

    def __init__(self, channel: ExecutorChannel, *, policy: ExecutorPolicy | None = None,
                 clock=None, replay_store_path: str | None = None):
        if not isinstance(channel, ExecutorChannel):
            raise IdentityInvalid("EXECUTOR_CHANNEL_INVALID")
        self._channel = channel
        self._policy = policy or DenyAllExecutorPolicy()
        if not isinstance(self._policy, ExecutorPolicy):
            raise IdentityInvalid("EXECUTOR_POLICY_INVALID")
        self._clock = clock or time.time
        self._used_correlations: set[str] = set()
        self._used_credentials: set[str] = set()
        self._lock = threading.Lock()
        self.audit_events: list[dict] = []
        self._replay_store_path = replay_store_path
        self._replay_conn: sqlite3.Connection | None = None
        self._replay_store_configured = replay_store_path is not None
        if replay_store_path is not None:
            try:
                self._init_replay_store(replay_store_path)
            except sqlite3.DatabaseError:
                self._replay_conn = None

    def _init_replay_store(self, path: str) -> None:
        """Cria o banco de persistência anti-replay com schema restrito.

        Todas as colunas são NOT NULL e os identificadores têm UNIQUE, de modo
        que a própria integridade do SQLite impede duplicação. Sem limpeza
        automática: entradas nunca são excluídas para evitar reutilização de
        credenciais ainda válidas.
        """
        conn = None
        try:
            conn = sqlite3.connect(path, check_same_thread=False)
            conn.execute(_REPLAY_SCHEMA)
            conn.execute(_REPLAY_INDEX_CORRELATION)
            conn.execute(_REPLAY_INDEX_CREDENTIAL)
            conn.commit()
        except sqlite3.DatabaseError:
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.DatabaseError:
                    pass
            raise
        self._replay_conn = conn

    def close(self) -> None:
        """Fecha a conexão de persistência anti-replay, se houver."""
        with self._lock:
            if self._replay_conn is not None:
                try:
                    self._replay_conn.close()
                except sqlite3.DatabaseError:
                    pass
                self._replay_conn = None

    def _record_replay_persistent(self, correlation_id: str, credential_id: str,
                                  expires_at: float, now: float) -> bool | None:
        """Registra uso atômico no banco SQLite.

        Retorna True se o registro foi gravado (primeiro uso), False se já
        existia (replay), ou None se o banco não está disponível.
        """
        conn = self._replay_conn
        if conn is None:
            return None
        try:
            with conn:
                row = conn.execute(
                    "SELECT 1 FROM replay_used WHERE correlation_id = ? OR credential_id = ? LIMIT 1",
                    (correlation_id, credential_id),
                ).fetchone()
                if row is not None:
                    return False
                conn.execute(
                    "INSERT INTO replay_used (correlation_id, credential_id, used_at, expires_at)"
                    " VALUES (?, ?, ?, ?)",
                    (correlation_id, credential_id, now, expires_at),
                )
                return True
        except sqlite3.IntegrityError:
            return False
        except sqlite3.DatabaseError:
            return None

    def _deny(self, request: IdentityRequest | None, code: str) -> IdentityResponse:
        self.audit_events.append({
            "status": "DENIED", "error_code": code,
            "correlation_id": request.correlation_id if request else None,
            "action": request.action if request else None,
            "resource": request.resource if request else None,
            "at": self._clock(),
        })
        return IdentityResponse(
            correlation_id=request.correlation_id if request else "",
            status="DENIED", error_code=code)

    def _record_correlation(self, request: IdentityRequest, now: float) -> bool | None:
        """Registra o correlation_id de forma atômica.

        Retorna True se gravado (primeiro uso), False se já existia (replay)
        ou None se o banco persistente não está disponível.
        """
        with self._lock:
            if self._replay_store_configured:
                if self._replay_conn is None:
                    return None
                return self._record_replay_persistent(
                    request.correlation_id, request.correlation_id, now, now)
            if request.correlation_id in self._used_correlations:
                return False
            self._used_correlations.add(request.correlation_id)
            return True

    def _record_credential(self, credential_id: str, expires_at: float, now: float) -> bool | None:
        """Registra o credential_id de forma atômica.

        Retorna True se gravado (primeiro uso), False se já existia (replay)
        ou None se o banco persistente não está disponível.
        """
        with self._lock:
            if self._replay_store_configured:
                if self._replay_conn is None:
                    return None
                return self._record_replay_persistent(
                    credential_id, credential_id, expires_at, now)
            if credential_id in self._used_credentials:
                return False
            self._used_credentials.add(credential_id)
            return True

    def request_identity(self, request: Any) -> IdentityResponse:
        if not isinstance(request, IdentityRequest):
            return self._deny(None, "EXECUTOR_REQUEST_INVALID")

        now = self._clock()
        recorded = self._record_correlation(request, now)
        if recorded is False:
            return self._deny(request, "IDENTITY_REPLAY_DETECTED")
        if recorded is None:
            return self._deny(request, "EXECUTOR_REPLAY_STORE_ERROR")

        try:
            identity = self._channel.transmit(request)
        except ChannelError as exc:
            return self._deny(request, exc.code)
        except Exception:
            return self._deny(request, "EXECUTOR_COMMUNICATION_FAILED")
        if not isinstance(identity, ChannelIdentity):
            return self._deny(request, "EXECUTOR_RESPONSE_INVALID")
        if identity.correlation_id != request.correlation_id:
            return self._deny(request, "EXECUTOR_RESPONSE_CORRELATION_MISMATCH")

        if identity.expires_at <= now:
            return self._deny(request, "IDENTITY_EXPIRED")
        if identity.issued_at > now:
            return self._deny(request, "IDENTITY_ISSUED_IN_FUTURE")

        recorded = self._record_credential(identity.credential_id,
                                           identity.expires_at, now)
        if recorded is False:
            return self._deny(request, "IDENTITY_REPLAY_DETECTED")
        if recorded is None:
            return self._deny(request, "EXECUTOR_REPLAY_STORE_ERROR")

        try:
            allowed = self._policy.authorize(identity, request.action, request.resource)
        except Exception:
            return self._deny(request, "EXECUTOR_AUTHORIZATION_UNAVAILABLE")
        if allowed is not True:
            return self._deny(request, "IDENTITY_NOT_AUTHORIZED")

        operator = issue_operator(
            identity.operator_id, identity.operator_name,
            f"executor:{identity.issuer}")
        self.audit_events.append({
            "status": "GRANTED", "error_code": None,
            "correlation_id": request.correlation_id,
            "action": request.action, "resource": request.resource,
            "identity_type": identity.identity_type,
            "issuer": identity.issuer, "audience": identity.audience,
            "at": now,
        })
        return IdentityResponse(
            correlation_id=request.correlation_id, status="GRANTED",
            error_code=None, operator=operator, action=request.action,
            resource=request.resource, expires_at=identity.expires_at)


def default_executor() -> IdentityExecutor:
    """Executor padrão: canal bloqueado e política deny-all. Nunca emite."""
    return IdentityExecutor(BlockedExecutorChannel())
