"""Canal de execução isolada do executor de identidade.

Implementa ``ExecutorChannel`` sobre um processo separado (subprocess) com
comunicação por stdin/stdout usando mensagens JSON de esquema restrito.

ATENÇÃO: este é um mecanismo de processo separado e IPC do sistema operacional,
NÃO um canal autenticado por identidade de SO. Nesta fase não é possível
provisionar ACLs, contas de SO exclusivas, certificados ou segredos
(restrições do briefing da Fase 5.8). Portanto:

- processo separado: SIM (subprocess);
- IPC do SO: SIM (pipe stdin/stdout);
- autenticação de cliente por identidade de SO: NÃO;
- isolamento de segurança comprovado entre processos: NÃO.

O módulo documenta exatamente isso e mantém o comportamento fail-closed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from abc import ABC, abstractmethod
from typing import Any

from mkt_flow_p0 import identity_executor as ex

_MESSAGE_MAX_BYTES = 1_048_576  # 1 MiB
_READ_TIMEOUT_DEFAULT = 15.0


class ChannelProtocolError(Exception):
    """Mensagem do canal fora do esquema permitido."""


class ExecutorProcessError(Exception):
    """Falha ao iniciar ou manter o processo executor."""


def _now() -> float:
    return time.time()


def _encode(obj: Any) -> bytes:
    return (json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _decode(raw: bytes) -> Any:
    text = raw.decode("utf-8")
    if len(text) > 10_000:
        raise ChannelProtocolError("mensagem excede tamanho permitido")
    return json.loads(text)


class SubprocessExecutorChannel(ex.ExecutorChannel):
    """Canal autenticado por processo separado (subprocess + pipe stdin/stdout).

    O processo executor roda de forma independente e só enxerga as mensagens
    enviadas pelo canal. O chamador não tem acesso direto ao objeto
    ``IdentityExecutor`` nem ao ``issue_operator()``.

    Limitação: sem ACLs de SO nem identidade de SO exclusiva, qualquer processo
    executado com as mesmas permissões do chamador pode abrir o mesmo pipe.
    Isso é documentado como ressalva e NÃO é apresentado como isolamento de
    segurança comprovado.
    """

    def __init__(self, *, timeout: float = _READ_TIMEOUT_DEFAULT,
                 allow_local_test: bool = False):
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._timeout = timeout
        self._started = False
        self._allow_local_test = allow_local_test

    def _ensure_started(self) -> None:
        if self._started:
            return
        # O servidor é um módulo deste mesmo pacote, rodando em subprocess.
        # Nenhuma dependência externa é instalada.
        cmd = [sys.executable, "-m", "mkt_flow_p0.identity_executor_channel"]
        env = dict(os.environ)
        if self._allow_local_test:
            env["CONEXO_IDENTITY_ALLOW_LOCAL_TEST"] = "1"
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                env=env,
            )
        except (OSError, FileNotFoundError) as exc:
            raise ExecutorProcessError(f"EXECUTOR_PROCESS_START_FAILED: {exc}") from exc
        self._started = True

    def _send(self, message: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise ExecutorProcessError("EXECUTOR_PROCESS_NOT_RUNNING")
        data = _encode(message)
        if len(data) > _MESSAGE_MAX_BYTES:
            raise ChannelProtocolError("EXECUTOR_MESSAGE_TOO_LARGE")
        with self._lock:
            self._proc.stdin.write(data.decode("utf-8"))
            self._proc.stdin.flush()

    def _receive(self) -> dict[str, Any]:
        if self._proc is None or self._proc.stdout is None:
            raise ExecutorProcessError("EXECUTOR_PROCESS_NOT_RUNNING")
        line = self._proc.stdout.readline()
        if line == "":
            # Processo encerrado inesperadamente
            rc = self._proc.poll()
            raise ExecutorProcessError(
                f"EXECUTOR_PROCESS_CLOSED: rc={rc}")
        if len(line.encode("utf-8")) > _MESSAGE_MAX_BYTES:
            raise ChannelProtocolError("EXECUTOR_MESSAGE_TOO_LARGE")
        return _decode(line.encode("utf-8"))

    def transmit(self, request: ex.IdentityRequest) -> ex.ChannelIdentity:
        self._ensure_started()
        payload = {
            "type": "request",
            "correlation_id": request.correlation_id,
            "action": request.action,
            "resource": request.resource,
            "client_id": request.client_id,
        }
        self._send(payload)
        reply = self._receive()
        if reply.get("type") != "response":
            raise ChannelProtocolError("EXECUTOR_INVALID_REPLY_TYPE")
        if reply.get("correlation_id") != request.correlation_id:
            raise ChannelProtocolError("EXECUTOR_RESPONSE_CORRELATION_MISMATCH")
        status = reply.get("status")
        if status == "GRANTED":
            return ex.ChannelIdentity(
                correlation_id=reply["correlation_id"],
                operator_id=reply["operator"]["operator_id"],
                operator_name=reply["operator"]["operator_name"],
                identity_type=reply["identity_type"],
                issuer=reply["issuer"],
                audience=reply["audience"],
                issued_at=reply["issued_at"],
                expires_at=reply["expires_at"],
                credential_id=reply["credential_id"],
            )
        if status == "DENIED":
            raise ex.ChannelError(str(reply.get("error_code", "EXECUTOR_DENIED")))
        raise ChannelProtocolError("EXECUTOR_INVALID_REPLY_STATUS")

    def close(self) -> None:
        with self._lock:
            if self._proc is not None:
                try:
                    if self._proc.stdin is not None:
                        self._proc.stdin.close()
                    self._proc.terminate()
                    self._proc.wait(timeout=5)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass


class IdentityExecutorServer:
    """Servidor do executor, rodando em processo separado (subprocess).

    Lê requisições JSON do stdin, valida via ``IdentityExecutor`` e escreve
    respostas JSON no stdout. Nunca imprime segredos nem credenciais.

    Por padrão o canal está bloqueado (fail-closed): sem autenticação de SO
    provisionada, nenhuma identidade é emitida. Somente quando
    ``CONEXO_IDENTITY_ALLOW_LOCAL_TEST`` está definido o servidor processa
    requisições para validação local do fluxo (esquema, anti-replay, política
    de ação/recurso). Nesse modo, a identidade do cliente NÃO é atestada por
    SO — essa dependência permanece pendente de provisionamento externo.
    """

    def __init__(self, policy: ex.ExecutorPolicy | None = None,
                 clock=None, replay_store_path: str | None = None):
        import os as _os
        self._allow_local_test = (
            _os.environ.get("CONEXO_IDENTITY_ALLOW_LOCAL_TEST") == "1")

        # Resolve o caminho do banco anti-replay. Se não for fornecido como
        # parâmetro, lê da variável de ambiente. Nunca usa um caminho padrão
        # silencioso: fora do modo de teste, a ausência ou a invalidez do
        # caminho bloqueia a inicialização (fail-closed).
        self._replay_store_path = replay_store_path or _os.environ.get(
            "CONEXO_IDENTITY_REPLAY_STORE_PATH")

        if self._allow_local_test:
            # Modo de teste local: permite operar sem banco persistente para
            # validação de fluxo. Não é proteção de produção.
            self._replay_store_configured = False
        elif not self._replay_store_path:
            raise ValueError(
                "EXECUTOR_REPLAY_STORE_MISSING: defina "
                "CONEXO_IDENTITY_REPLAY_STORE_PATH ou informe "
                "replay_store_path ao inicializar o servidor")
        else:
            self._replay_store_configured = True

        self._channel: ex.ExecutorChannel = ex.BlockedExecutorChannel()
        self._executor = ex.IdentityExecutor(
            self._channel, policy=policy, clock=clock,
            replay_store_path=self._replay_store_path)
        # O servidor não expõe o canal do chamador: a autenticação do cliente
        # é feita pelo mecanismo de IPC do SO (fora deste módulo nesta fase).
        self._running = True
        self._replay_dir_validated = self._validar_diretorio_replay()

        # Fora do modo de teste, o banco anti-replay deve estar operacional.
        # Se não estiver, bloqueia a inicialização (fail-closed).
        if self._replay_store_configured and not self._replay_dir_validated:
            raise ValueError(
                "EXECUTOR_REPLAY_STORE_INVALID: diretório ou banco "
                f"{self._replay_store_path} não está acessível ou não é "
                "gravável")

    def _validar_diretorio_replay(self) -> bool:
        """Valida permissões do diretório e banco anti-replay.

        Retorna True se o diretório existe e é gravável, False caso contrário.
        Não cria diretórios nem altera permissões — apenas verifica.
        """
        if not self._replay_store_configured:
            return False
        import os as _os
        from pathlib import Path
        try:
            p = Path(self._replay_store_path)
            dir_path = p.parent if p.suffix else p
            if not dir_path.exists():
                return False
            # Testa gravação de arquivo temporário no diretório
            probe = dir_path / ".conexo_replay_probe"
            try:
                with probe.open("w", encoding="utf-8") as f:
                    f.write("probe")
                probe.unlink()
                return True
            except (OSError, PermissionError):
                return False
        except (OSError, ValueError):
            return False

    @property
    def replay_store_operational(self) -> bool:
        """Informa se o banco anti-replay está operacional."""
        return self._replay_store_configured and self._replay_dir_validated

    def _build_local_identity(self, request: ex.IdentityRequest,
                              now: float) -> ex.ChannelIdentity:
        """Constrói identidade local apenas no modo de teste.

        Não é autenticação de SO: emissor, audiência e credencial são fixos
        para validação local. A autenticação real do cliente por SO está
        pendente de provisionamento externo (restrição da Fase 5.8).
        """
        import hashlib
        credential_id = hashlib.sha256(
            (request.correlation_id + request.client_id).encode("utf-8")
        ).hexdigest()
        return ex.ChannelIdentity(
            correlation_id=request.correlation_id,
            operator_id=hashlib.sha256(
                (request.client_id + request.correlation_id).encode("utf-8")
            ).hexdigest()[:16],
            operator_name="cliente-local-test",
            identity_type="human",
            issuer="executor:subprocess",
            audience="mkt-rss",
            issued_at=now,
            expires_at=now + 300,
            credential_id=credential_id,
        )

    def _handle_request(self, message: dict[str, Any]) -> dict[str, Any]:
        try:
            request = ex.IdentityRequest(
                correlation_id=message["correlation_id"],
                action=message["action"],
                resource=message["resource"],
                client_id=message["client_id"],
            )
        except (KeyError, TypeError, ValueError) as exc:
            return {
                "type": "response",
                "correlation_id": message.get("correlation_id", ""),
                "status": "DENIED",
                "error_code": "EXECUTOR_REQUEST_INVALID",
                "detail": str(exc)[:200],
            }

        if not self._allow_local_test:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": "EXECUTOR_CHANNEL_UNAVAILABLE",
            }

        # Modo de teste local: valida esquema, correlação, replay, validade e
        # política. A identidade do cliente não é atestada por SO.
        try:
            identity = self._build_local_identity(request, _now())
        except IdentityInvalid as exc:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": str(exc.code),
            }

        # Anti-replay de correlation_id e credential_id (em memória do servidor)
        with self._executor._lock:
            if request.correlation_id in self._executor._used_correlations:
                return {
                    "type": "response",
                    "correlation_id": request.correlation_id,
                    "status": "DENIED",
                    "error_code": "IDENTITY_REPLAY_DETECTED",
                }
            self._executor._used_correlations.add(request.correlation_id)
            if identity.credential_id in self._executor._used_credentials:
                return {
                    "type": "response",
                    "correlation_id": request.correlation_id,
                    "status": "DENIED",
                    "error_code": "IDENTITY_REPLAY_DETECTED",
                }
            self._executor._used_credentials.add(identity.credential_id)

        # Validade temporal
        now = _now()
        if identity.expires_at <= now:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": "IDENTITY_EXPIRED",
            }
        if identity.issued_at > now:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": "IDENTITY_ISSUED_IN_FUTURE",
            }

        # Política de ação/recurso
        try:
            allowed = self._executor._policy.authorize(
                identity, request.action, request.resource)
        except Exception:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": "EXECUTOR_AUTHORIZATION_UNAVAILABLE",
            }
        if allowed is not True:
            return {
                "type": "response",
                "correlation_id": request.correlation_id,
                "status": "DENIED",
                "error_code": "IDENTITY_NOT_AUTHORIZED",
            }

        operator = ex.issue_operator(
            identity.operator_id, identity.operator_name,
            f"executor:{identity.issuer}")
        self._executor.audit_events.append({
            "status": "GRANTED", "error_code": None,
            "correlation_id": request.correlation_id,
            "action": request.action, "resource": request.resource,
            "identity_type": identity.identity_type,
            "issuer": identity.issuer, "audience": identity.audience,
            "at": now,
        })
        return {
            "type": "response",
            "correlation_id": request.correlation_id,
            "status": "GRANTED",
            "error_code": None,
            "operator": {
                "operator_id": operator.operator_id,
                "operator_name": operator.operator_name,
                "source": operator.source,
            },
            "action": request.action,
            "resource": request.resource,
            "expires_at": identity.expires_at,
            "identity_type": identity.identity_type,
            "issuer": identity.issuer,
            "audience": identity.audience,
            "credential_id": identity.credential_id,
            "issued_at": identity.issued_at,
        }

    def run(self) -> None:
        stdin = sys.stdin
        stdout = sys.stdout
        while self._running:
            line = stdin.readline()
            if line == "":
                break
            try:
                message = _decode(line.encode("utf-8"))
                reply = self._handle_request(message)
            except (ChannelProtocolError, ValueError) as exc:
                reply = {
                    "type": "response",
                    "correlation_id": "",
                    "status": "DENIED",
                    "error_code": "EXECUTOR_REQUEST_INVALID",
                    "detail": str(exc)[:200],
                }
            except Exception:  # falha inesperada: não vazar detalhes internos
                reply = {
                    "type": "response",
                    "correlation_id": "",
                    "status": "DENIED",
                    "error_code": "EXECUTOR_INTERNAL_ERROR",
                }
            stdout.buffer.write(_encode(reply))
            stdout.buffer.flush()

    def stop(self) -> None:
        self._running = False


class NamedPipeExecutorChannel(ex.ExecutorChannel):
    """Preparação para Named Pipe do Windows com ACL explícita.

    Esta classe define a interface para um canal autenticado por identidade de
    SO. NÃO está ativada: a ativação requer provisionamento prévio de conta de
    serviço e ACLs no pipe (Etapa 5 do plano administrativo, pendente de
    autorização do usuário).

    Até que a autenticação e autorização do SO sejam comprovadas em execução
    real, o padrão permanece ``BlockedExecutorChannel`` (fail-closed).
    """

    def __init__(self, pipe_name: str, *, allowed_user_sid: str | None = None,
                 service_sid: str | None = None):
        if not pipe_name or not isinstance(pipe_name, str):
            raise ValueError("EXECUTOR_NAMED_PIPE_NAME_INVALID")
        self._pipe_name = pipe_name
        self._allowed_user_sid = allowed_user_sid
        self._service_sid = service_sid
        self._pipe = None
        raise NotImplementedError(
            "EXECUTOR_NAMED_PIPE_NOT_IMPLEMENTED: requer provisionamento de "
            "conta de serviço e ACLs (Etapa 5). Não ativar sem prova de "
            "autenticação e autorização do SO.")

    def transmit(self, request: ex.IdentityRequest) -> ex.ChannelIdentity:
        raise NotImplementedError(
            "EXECUTOR_NAMED_PIPE_NOT_IMPLEMENTED")

    def close(self) -> None:
        pass


def main() -> None:
    import os as _os

    replay_store_path = _os.environ.get("CONEXO_IDENTITY_REPLAY_STORE_PATH")
    if not replay_store_path:
        # Sem caminho configurado, o servidor não inicia (fail-closed).
        # Em modo de teste local, permite operar sem banco persistente.
        if _os.environ.get("CONEXO_IDENTITY_ALLOW_LOCAL_TEST") != "1":
            print("ERRO: CONEXO_IDENTITY_REPLAY_STORE_PATH não definida",
                  file=__import__("sys").stderr)
            return 1

    policy = ex.ScopedExecutorPolicy(
        allowed_issuers=("executor:subprocess",),
        allowed_audiences=("mkt-rss",),
        human_resources=("https://conexotech.com.br:human:",),
        service_resources=("https://conexotech.com.br:service:",),
    )

    try:
        server = IdentityExecutorServer(
            policy=policy,
            replay_store_path=replay_store_path,
        )
    except ValueError as exc:
        print(f"ERRO: {exc}", file=__import__("sys").stderr)
        return 1

    try:
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == "__main__":
    main()
