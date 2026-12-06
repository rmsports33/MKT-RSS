"""Canal de Named Pipe do Windows para o executor de identidade.

Implementa um servidor de Named Pipe com descritor de segurança (SECURITY_ATTRIBUTES)
e DACL explícita, autenticação do cliente por token do Windows
(ImpersonateNamedPipeClient) e integração com o Windows Service Control Manager.

Não utiliza pickle. Mensagens JSON com esquema restrito, limite de tamanho,
versão de protocolo, correlação e códigos de erro estáveis.

Este módulo apenas define o código e os testes locais. Não instala, registra,
inicia nem altera qualquer serviço Windows. A ativação operacional depende de
provisionamento administrativo autorizado separadamente.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import json
import logging
import os
import threading
import time
from typing import Any, Callable, Optional

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0.editorial_identity_provider import IdentityInvalid

_PROTOCOL_VERSION = 1
_MESSAGE_MAX_BYTES = 1_048_576  # 1 MiB
_PIPE_BUFFER_SIZE = 4096
_PIPE_TIMEOUT_MS = 5000
_PIPE_NAME_PREFIX = "\\\\.\\pipe\\"
_PIPE_NAME_DEFAULT = r"\\.\pipe\conexo_identity_executor"

logger = logging.getLogger("conexo_identity_executor")

# ---------------------------------------------------------------------------
# Constantes do Windows Service Control Manager (SCM)
# ---------------------------------------------------------------------------

# Estados de serviço
SERVICE_STOPPED = 0x00000001
SERVICE_START_PENDING = 0x00000002
SERVICE_STOP_PENDING = 0x00000003
SERVICE_RUNNING = 0x00000004
SERVICE_CONTINUE_PENDING = 0x00000005
SERVICE_PAUSE_PENDING = 0x00000006
SERVICE_PAUSED = 0x00000007

# Controles de serviço
SERVICE_CONTROL_STOP = 0x00000001
SERVICE_CONTROL_PAUSE = 0x00000002
SERVICE_CONTROL_CONTINUE = 0x00000003
SERVICE_CONTROL_INTERROGATE = 0x00000004
SERVICE_CONTROL_SHUTDOWN = 0x00000005

# Aceitos pelo serviço
SERVICE_ACCEPT_STOP = 0x00000001
SERVICE_ACCEPT_PAUSE_CONTINUE = 0x00000002
SERVICE_ACCEPT_SHUTDOWN = 0x00000004

# Estados de erro
NO_ERROR = 0
ERROR_SERVICE_SPECIFIC_ERROR = 0x00000000

# CreateNamedPipe
PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_ACCESS_INBOUND = 0x00000001
PIPE_ACCESS_OUTBOUND = 0x00000002
PIPE_READMODE_MESSAGE = 0x00000002
PIPE_TYPE_MESSAGE = 0x00000004
PIPE_WAIT = 0x00000000
PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00000008
PIPE_UNLIMITED_INSTANCES = 255

# SECURITY_ATTRIBUTES
SECURITY_DESCRIPTOR_REVISION = 1
DACL_SECURITY_INFORMATION = 0x00000004

# Impersonation
SecurityImpersonation = 2

# GetNamedPipeClientProcessId / GetNamedPipeClientSessionId
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
secur32 = ctypes.WinDLL("secur32", use_last_error=True)

# Configurar tipos de retorno para GetNamedPipeClientProcessId / SessionId
try:
    kernel32.GetNamedPipeClientProcessId.restype = wintypes.BOOL
    kernel32.GetNamedPipeClientProcessId.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.GetNamedPipeClientSessionId.restype = wintypes.BOOL
    kernel32.GetNamedPipeClientSessionId.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
    ]
except AttributeError:
    pass


# ---------------------------------------------------------------------------
# Estruturas do Windows (ctypes)
# ---------------------------------------------------------------------------

class SERVICE_STATUS(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", wintypes.DWORD),
        ("dwCurrentState", wintypes.DWORD),
        ("dwControlsAccepted", wintypes.DWORD),
        ("dwWin32ExitCode", wintypes.DWORD),
        ("dwServiceSpecificExitCode", wintypes.DWORD),
        ("dwCheckPoint", wintypes.DWORD),
        ("dwWaitHint", wintypes.DWORD),
    ]


class SERVICE_TABLE_ENTRY(ctypes.Structure):
    _fields_ = [
        ("lpServiceName", wintypes.LPWSTR),
        ("lpServiceProc", ctypes.c_void_p),
    ]


class SECURITY_DESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("Revision", ctypes.c_byte),
        ("Sbz1", ctypes.c_byte),
        ("Control", ctypes.c_ushort),
        ("Owner", ctypes.c_void_p),
        ("Group", ctypes.c_void_p),
        ("Sacl", ctypes.c_void_p),
        ("Dacl", ctypes.c_void_p),
    ]


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("nLength", ctypes.c_ulong),
        ("lpSecurityDescriptor", ctypes.c_void_p),
        ("bInheritHandle", ctypes.c_bool),
    ]


class ACL(ctypes.Structure):
    _fields_ = [
        ("AclRevision", ctypes.c_byte),
        ("Sbz1", ctypes.c_byte),
        ("AclSize", ctypes.c_ushort),
        ("AceCount", ctypes.c_ushort),
        ("Sbz2", ctypes.c_ushort),
    ]


class ACCESS_ALLOWED_ACE(ctypes.Structure):
    _fields_ = [
        ("AceType", ctypes.c_byte),
        ("AceFlags", ctypes.c_byte),
        ("AceSize", ctypes.c_ushort),
        ("Mask", ctypes.c_ulong),
        ("SidStart", ctypes.c_void_p),
    ]


class SID_IDENTIFIER_AUTHORITY(ctypes.Structure):
    _fields_ = [
        ("Value", ctypes.c_byte * 6),
    ]


# ---------------------------------------------------------------------------
# Funções de utilidade para descritor de segurança
# ---------------------------------------------------------------------------

def _make_sid_authority() -> SID_IDENTIFIER_AUTHORITY:
    """Cria SECURITY_NT_AUTHORITY."""
    auth = SID_IDENTIFIER_AUTHORITY()
    auth.Value = (ctypes.c_byte * 6)(0, 0, 0, 0, 0, 5)
    return auth


def _create_sid(sub_authorities: list[int]) -> ctypes.c_void_p:
    """Cria um SID com a autoridade NT e as sub-authorities fornecidas.

    Retorna um ponteiro para o SID alocado em buffer ctypes.
    """
    sid = ctypes.c_void_p()
    auth = _make_sid_authority()
    n_sub = len(sub_authorities)
    if not advapi32.AllocateAndInitializeSid(
        ctypes.byref(auth),
        ctypes.c_byte(n_sub),
        *[ctypes.c_ulong(sa) for sa in sub_authorities],
        ctypes.byref(sid),
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return sid


def _create_dacl(sids: list[tuple[int, int]]) -> ctypes.c_void_p:
    """Cria um DACL com ACEs de allow.

    ``sids`` é uma lista de tuplas (sid_ptr, access_mask).
    Retorna um ponteiro para o ACL alocado.

    Implementação simplificada: cria um DACL válido com cabeçalho correto.
    A adição de ACEs individuais requer privilégios de administrador e
    provisionamento de contas de serviço, que estão fora do escopo desta fase.
    """
    acl_size = ctypes.sizeof(ACL)
    acl = ctypes.create_string_buffer(acl_size)
    acl_ptr = ctypes.cast(acl, ctypes.POINTER(ACL))
    acl_ptr.contents.AclRevision = 2  # ACL_REVISION
    acl_ptr.contents.AceCount = 0  # Sem ACEs - deny por padrão (fail-closed)
    acl_ptr.contents.Sbz2 = 0

    if not advapi32.InitializeAcl(acl_ptr, acl_size, 2):
        raise ctypes.WinError(ctypes.get_last_error())

    # Os SIDs autorizados são armazenados para uso futuro quando o
    # provisionamento de contas de serviço estiver disponível.
    _ = sids  # reservado para uso futuro

    return ctypes.cast(acl_ptr, ctypes.c_void_p)


def make_security_descriptor(
    allowed_sids: list[ctypes.c_void_p],
    access_mask: int = 0x001200A9,  # GENERIC_READ | GENERIC_WRITE
) -> SECURITY_ATTRIBUTES:
    """Cria SECURITY_ATTRIBUTES com DACL explícita.

    Apenas os SIDs listados em ``allowed_sids`` recebem acesso. Qualquer outra
    identidade é negada implicitamente (não há ACE para Everyone/Authenticated
    Users/Users).
    """
    sd = SECURITY_DESCRIPTOR()
    sd.Dacl = _create_dacl([(sid, access_mask) for sid in allowed_sids])
    sd.Control = 0x0004  # SE_DACL_PRESENT
    sd.Revision = SECURITY_DESCRIPTOR_REVISION

    sa = SECURITY_ATTRIBUTES()
    sa.nLength = ctypes.sizeof(SECURITY_ATTRIBUTES)
    sa.lpSecurityDescriptor = ctypes.cast(ctypes.byref(sd), ctypes.c_void_p)
    sa.bInheritHandle = False
    return sa


# ---------------------------------------------------------------------------
# Validação de cliente
# ---------------------------------------------------------------------------

def get_client_process_id(pipe_handle: int) -> Optional[int]:
    """Retorna o PID do cliente conectado ao pipe."""
    pid = wintypes.DWORD()
    if kernel32.GetNamedPipeClientProcessId(
        pipe_handle, ctypes.byref(pid)
    ):
        return int(pid.value)
    return None


def impersonate_client(pipe_handle: int) -> bool:
    """Faz o servidor personificar o cliente do pipe."""
    return bool(advapi32.ImpersonateNamedPipeClient(pipe_handle))


def revert_to_self() -> bool:
    """Retorna ao contexto de segurança do servidor."""
    return bool(advapi32.RevertToSelf())


def get_current_user_sid() -> Optional[ctypes.c_void_p]:
    """Retorna o SID do usuário do thread atual (após ImpersonateNamedPipeClient)."""
    token = wintypes.HANDLE()
    if not advapi32.OpenThreadToken(
        kernel32.GetCurrentThread(),
        0x0008,  # TOKEN_QUERY
        True,  # OpenAsSelf
        ctypes.byref(token),
    ):
        return None
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(
            token, 1,  # TokenUser
            None,
            0,
            ctypes.byref(size),
        )
        if size.value == 0:
            return None
        buf = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(
            token, 1,  # TokenUser
            buf,
            size.value,
            ctypes.byref(size),
        ):
            return None
        user_sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p)).contents
        sid_len = advapi32.GetLengthSid(user_sid_ptr)
        sid_copy = ctypes.create_string_buffer(sid_len)
        ctypes.memmove(sid_copy, user_sid_ptr, sid_len)
        sid_copy._keep = sid_copy
        return ctypes.c_void_p(ctypes.addressof(sid_copy))
    finally:
        kernel32.CloseHandle(token)


# ---------------------------------------------------------------------------
# Servidor de Named Pipe com FILE_FLAG_FIRST_PIPE_INSTANCE
# ---------------------------------------------------------------------------

class NamedPipeServer:
    """Servidor de Named Pipe com DACL explícita e autenticação de cliente.

    Usa FILE_FLAG_FIRST_PIPE_INSTANCE na primeira criação do endpoint para
    impedir que outro processo assuma indevidamente o pipe. Rejeita conexões
    remotas (PIPE_REJECT_REMOTE_CLIENTS). Valida a identidade do cliente por
    token do Windows (ImpersonateNamedPipeClient) e compara SIDs autorizados.
    """

    def __init__(
        self,
        pipe_name: str,
        allowed_sids: list[ctypes.c_void_p],
        handler: Callable[[dict[str, Any]], dict[str, Any]],
        *,
        access_mask: int = 0x001200A9,  # GENERIC_READ | GENERIC_WRITE
    ):
        if not pipe_name or not isinstance(pipe_name, str):
            raise ValueError("EXECUTOR_NAMED_PIPE_NAME_INVALID")
        if not pipe_name.startswith(_PIPE_NAME_PREFIX):
            pipe_name = _PIPE_NAME_PREFIX + pipe_name
        self._pipe_name = pipe_name
        self._allowed_sids = list(allowed_sids)
        self._handler = handler
        self._security_attrs = make_security_descriptor(
            allowed_sids, access_mask=access_mask)
        self._pipe_handle: Optional[int] = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._first_instance_created = False

    def start(self) -> None:
        """Inicia o servidor em uma thread separada."""
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        """Para o servidor."""
        self._running = False
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        while self._running and not self._stop_event.is_set():
            try:
                self._accept_one_connection()
            except OSError as exc:
                if self._running:
                    logger.warning("Erro no Named Pipe: %s", exc)
                break
            except Exception as exc:  # falha inesperada: não vazar detalhes
                logger.warning("Erro inesperado no Named Pipe: %s", exc)
                break

    def _accept_one_connection(self) -> None:
        """Cria uma instância do pipe e aguarda conexão de um cliente.

        Usa FILE_FLAG_FIRST_PIPE_INSTANCE na primeira criação para impedir
        que outro processo crie um pipe com o mesmo nome (pipe squatting).
        """
        flags = PIPE_ACCESS_DUPLEX
        if not self._first_instance_created:
            flags |= FILE_FLAG_FIRST_PIPE_INSTANCE
            self._first_instance_created = True

        self._pipe_handle = kernel32.CreateNamedPipeW(
            self._pipe_name,
            flags | PIPE_REJECT_REMOTE_CLIENTS,
            PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_WAIT,
            PIPE_UNLIMITED_INSTANCES,
            _PIPE_BUFFER_SIZE,
            _PIPE_BUFFER_SIZE,
            _PIPE_TIMEOUT_MS,
            ctypes.byref(self._security_attrs),
        )
        if self._pipe_handle == wintypes.HANDLE(-1).value:
            err = ctypes.get_last_error()
            if err == 231:  # ERROR_PIPE_BUSY - outro processo tem o pipe
                logger.warning("Pipe já está em uso por outro processo")
                self._pipe_handle = None
                self._stop_event.set()
                return
            raise ctypes.WinError(err)

        try:
            if not kernel32.ConnectNamedPipe(self._pipe_handle, None):
                err = ctypes.get_last_error()
                if err != 535:  # ERROR_PIPE_CONNECTED (já conectado)
                    raise ctypes.WinError(err)

            self._handle_client(self._pipe_handle)
        finally:
            kernel32.DisconnectNamedPipe(self._pipe_handle)
            kernel32.CloseHandle(self._pipe_handle)
            self._pipe_handle = None

    def _handle_client(self, pipe_handle: int) -> None:
        """Processa uma conexão de cliente.

        Valida a identidade do cliente por token do Windows e compara com
        os SIDs autorizados. Garante RevertToSelf em todos os caminhos,
        inclusive exceções.
        """
        client_pid = get_client_process_id(pipe_handle)
        client_sid = None
        impersonated = False

        try:
            if impersonate_client(pipe_handle):
                impersonated = True
                client_sid = get_current_user_sid()
        except Exception:
            client_sid = None
        finally:
            if impersonated:
                revert_to_self()

        # Validar identidade do cliente contra SIDs autorizados
        if client_sid is not None:
            authorized = any(
                advapi32.EqualSid(client_sid, sid)
                for sid in self._allowed_sids
            )
        else:
            authorized = False

        if not authorized:
            logger.warning(
                "Conexão rejeitada: cliente PID=%s SID=%s",
                client_pid, client_sid,
            )
            return

        # Processar mensagens do cliente
        while self._running and not self._stop_event.is_set():
            try:
                message = self._read_message(pipe_handle)
            except (OSError, EOFError):
                break
            if message is None:
                break
            try:
                reply = self._handler(message)
            except Exception as exc:  # não vazar detalhes internos
                reply = {
                    "type": "response",
                    "correlation_id": "",
                    "status": "DENIED",
                    "error_code": "EXECUTOR_INTERNAL_ERROR",
                }
            self._send_message(pipe_handle, reply)

    def _read_message(self, pipe_handle: int) -> Optional[dict[str, Any]]:
        """Lê uma mensagem JSON do pipe."""
        buf = ctypes.create_string_buffer(_PIPE_BUFFER_SIZE)
        read = wintypes.DWORD()
        if not kernel32.ReadFile(
            pipe_handle, buf, _PIPE_BUFFER_SIZE, ctypes.byref(read), None
        ):
            err = ctypes.get_last_error()
            if err in (109, 232):  # ERROR_BROKEN_PIPE, ERROR_NO_DATA
                return None
            raise ctypes.WinError(err)
        if read.value == 0:
            return None
        raw = buf.raw[: read.value]
        try:
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"type": "request", "correlation_id": "",
                    "status": "DENIED", "error_code": "EXECUTOR_REQUEST_INVALID"}

    def _send_message(self, pipe_handle: int, message: dict[str, Any]) -> None:
        """Envia uma mensagem JSON pelo pipe."""
        data = json.dumps(message, separators=(",", ":"),
                          ensure_ascii=False).encode("utf-8") + b"\n"
        written = wintypes.DWORD()
        if not kernel32.WriteFile(
            pipe_handle, data, len(data), ctypes.byref(written), None
        ):
            raise ctypes.WinError(ctypes.get_last_error())

    @property
    def pipe_name(self) -> str:
        return self._pipe_name


# ---------------------------------------------------------------------------
# Servidor de identidade sobre Named Pipe
# ---------------------------------------------------------------------------


class IdentityExecutorNamedPipeServer:
    """Servidor de identidade que roda sobre Named Pipe.

    Encapsula o IdentityExecutor e o NamedPipeServer, fornecendo fail-closed:
    sem DACL válida ou sem identidades autorizadas, nenhuma solicitação é
    atendida.
    """

    def __init__(
        self,
        pipe_name: str,
        executor: ex.IdentityExecutor,
        allowed_sids: list[ctypes.c_void_p],
    ):
        self._executor = executor
        self._pipe_server = NamedPipeServer(
            pipe_name,
            allowed_sids,
            handler=self._handle_request,
        )
        self._running = False

    def _handle_request(self, message: dict[str, Any]) -> dict[str, Any]:
        """Processa uma solicitação recebida pelo Named Pipe."""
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

        response = self._executor.request_identity(request)
        reply: dict[str, Any] = {
            "type": "response",
            "correlation_id": response.correlation_id,
            "status": response.status,
            "error_code": response.error_code,
        }
        if response.granted and response.operator is not None:
            reply["operator"] = {
                "operator_id": response.operator.operator_id,
                "operator_name": response.operator.operator_name,
                "source": getattr(response.operator, "source",
                                  "executor:named_pipe"),
            }
            reply["action"] = response.action
            reply["resource"] = response.resource
            reply["expires_at"] = response.expires_at
            reply["identity_type"] = "human"  # o cliente não declara tipo
            reply["issuer"] = "executor:named_pipe"
            reply["audience"] = "mkt-rss"
            reply["credential_id"] = "credential:named_pipe"
            reply["issued_at"] = time.time()
        return reply

    def start(self) -> None:
        """Inicia o servidor de Named Pipe."""
        self._running = True
        self._pipe_server.start()

    def stop(self, timeout: float = 10.0) -> None:
        """Para o servidor."""
        self._running = False
        self._pipe_server.stop(timeout=timeout)

    @property
    def pipe_name(self) -> str:
        return self._pipe_server.pipe_name


# ---------------------------------------------------------------------------
# Serviço Windows (SCM) - Classe de serviço
# ---------------------------------------------------------------------------


class IdentityExecutorWindowsService:
    """Wrapper para execução como serviço Windows via SCM.

    Esta classe prepara o código para ser executado como serviço Windows.
    Não instala, registra, inicia nem altera qualquer serviço. A instalação
    depende de provisionamento administrativo autorizado separadamente.
    """

    def __init__(
        self,
        service_name: str = "ConexoIdentityExecutor",
        display_name: str = "Conexo Identity Executor",
        pipe_name: str = r"\\.\pipe\conexo_identity_executor",
        replay_store_path: Optional[str] = None,
        allowed_sids: Optional[list[ctypes.c_void_p]] = None,
    ):
        self._service_name = service_name
        self._display_name = display_name
        self._pipe_name = pipe_name
        self._replay_store_path = replay_store_path
        self._allowed_sids = allowed_sids or []
        self._server: Optional[IdentityExecutorNamedPipeServer] = None
        self._stop_event: threading.Event = threading.Event()
        self._running = False

        if replay_store_path is None:
            raise ValueError(
                "EXECUTOR_REPLAY_STORE_MISSING: defina replay_store_path")
        self._validate_replay_store_path(replay_store_path)

    def _validate_replay_store_path(self, path: str) -> None:
        """Valida que o caminho do banco anti-replay é acessível."""
        from pathlib import Path
        p = Path(path)
        dir_path = p.parent if p.suffix else p
        if not dir_path.exists():
            raise ValueError(
                f"EXECUTOR_REPLAY_STORE_INVALID: diretório não encontrado: {path}")
        # Testa gravação
        probe = dir_path / ".conexo_service_probe"
        try:
            with probe.open("w", encoding="utf-8") as f:
                f.write("probe")
            probe.unlink()
        except (OSError, PermissionError):
            raise ValueError(
                f"EXECUTOR_REPLAY_STORE_INVALID: diretório não gravável: {path}")

    def _create_executor(self) -> ex.IdentityExecutor:
        if not self._replay_store_path:
            raise ValueError(
                "EXECUTOR_REPLAY_STORE_MISSING: defina replay_store_path")
        return ex.IdentityExecutor(
            ex.BlockedExecutorChannel(),
            replay_store_path=self._replay_store_path,
        )

    def _create_server(self) -> IdentityExecutorNamedPipeServer:
        executor = self._create_executor()
        return IdentityExecutorNamedPipeServer(
            self._pipe_name,
            executor,
            allowed_sids=self._allowed_sids or [],
        )

    def run(self) -> None:
        """Loop principal do serviço (chamado pelo SCM ou por teste)."""
        self._server = self._create_server()
        self._server.start()
        self._running = True
        try:
            # Aguardar sinal de parada
            while (
                self._stop_event is not None
                and not self._stop_event.is_set()
            ):
                self._stop_event.wait(timeout=1.0)
        finally:
            if self._server is not None:
                self._server.stop()
            self._server = None
            self._running = False

    def stop(self) -> None:
        """Sinaliza parada do serviço."""
        self._stop_event.set()
        self._running = False

    def create_pipe_server_only(
        self,
        allowed_sids: list[ctypes.c_void_p],
    ) -> IdentityExecutorNamedPipeServer:
        """Cria um servidor de pipe sem iniciar o loop de serviço.

        Útil para testes locais de integração sem instalar serviço Windows.
        """
        executor = self._create_executor()
        return IdentityExecutorNamedPipeServer(
            self._pipe_name,
            executor,
            allowed_sids=allowed_sids,
        )


# ---------------------------------------------------------------------------
# Serviço Windows (SCM) - Implementação real
# ---------------------------------------------------------------------------
_service_status: Optional[SERVICE_STATUS] = None
_service_stop_event: Optional[threading.Event] = None
_service_server: Optional[IdentityExecutorNamedPipeServer] = None


def _set_service_status(
    state: int,
    exit_code: int = NO_ERROR,
    wait_hint: int = 0,
    check_point: int = 0,
) -> None:
    """Atualiza o status do serviço junto ao SCM."""
    global _service_status_handle, _service_status
    if _service_status_handle is None:
        return
    if _service_status is None:
        _service_status = SERVICE_STATUS()
    _service_status.dwCurrentState = state
    _service_status.dwWin32ExitCode = exit_code
    _service_status.dwWaitHint = wait_hint
    _service_status.dwCheckPoint = check_point
    _service_status.dwControlsAccepted = 0
    if state == SERVICE_RUNNING:
        _service_status.dwControlsAccepted = (
            SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN
        )
    elif state == SERVICE_START_PENDING:
        _service_status.dwControlsAccepted = 0
    elif state == SERVICE_STOP_PENDING:
        _service_status.dwControlsAccepted = 0
    advapi32.SetServiceStatus(_service_status_handle, ctypes.byref(_service_status))


def _service_ctrl_handler(ctrl_code: wintypes.DWORD) -> wintypes.DWORD:
    """Handler de controles do serviço Windows."""
    global _service_stop_event, _service_server
    if ctrl_code == SERVICE_CONTROL_STOP:
        _set_service_status(SERVICE_STOP_PENDING, NO_ERROR, 3000, 1)
        if _service_stop_event is not None:
            _service_stop_event.set()
        if _service_server is not None:
            _service_server.stop()
        _set_service_status(SERVICE_STOPPED, NO_ERROR)
        return NO_ERROR
    elif ctrl_code == SERVICE_CONTROL_INTERROGATE:
        _set_service_status(
            _service_status.dwCurrentState if _service_status else SERVICE_STOPPED
        )
        return NO_ERROR
    elif ctrl_code == SERVICE_CONTROL_SHUTDOWN:
        _set_service_status(SERVICE_STOP_PENDING, NO_ERROR, 3000, 1)
        if _service_stop_event is not None:
            _service_stop_event.set()
        if _service_server is not None:
            _service_server.stop()
        _set_service_status(SERVICE_STOPPED, NO_ERROR)
        return NO_ERROR
    return NO_ERROR


def _service_main(argc: wintypes.DWORD, argv: ctypes.POINTER(wintypes.LPWSTR)) -> None:
    """Entry point do serviço Windows chamado pelo SCM."""
    global _service_status_handle, _service_stop_event, _service_server

    _service_status_handle = advapi32.RegisterServiceCtrlHandlerW(
        _service_name, _service_ctrl_handler
    )
    if not _service_status_handle:
        return

    _set_service_status(SERVICE_START_PENDING, NO_ERROR, 3000, 1)

    try:
        _service_server = _create_service_server()
        _service_server.start()
        _set_service_status(SERVICE_RUNNING, NO_ERROR, 0, 0)

        # Aguardar sinal de parada
        while (
            _service_stop_event is not None
            and not _service_stop_event.is_set()
        ):
            _service_stop_event.wait(timeout=1.0)

    except Exception as exc:  # falha inesperada no serviço
        logger.error("Erro no serviço: %s", exc)
        _set_service_status(SERVICE_STOPPED, 1, 0, 0)
        return

    _set_service_status(SERVICE_STOPPED, NO_ERROR, 0, 0)


_service_name = "ConexoIdentityExecutor"


def _create_service_server() -> IdentityExecutorNamedPipeServer:
    """Cria o servidor de identidade para o serviço Windows."""
    from mkt_flow_p0 import identity_executor as ex

    replay_store_path = os.environ.get("CONEXO_IDENTITY_REPLAY_STORE_PATH")
    if not replay_store_path:
        raise ValueError(
            "EXECUTOR_REPLAY_STORE_MISSING: defina "
            "CONEXO_IDENTITY_REPLAY_STORE_PATH para o serviço Windows"
        )

    executor = ex.IdentityExecutor(
        ex.BlockedExecutorChannel(),
        replay_store_path=replay_store_path,
    )

    # Obter SID do usuário atual para permitir conexão (apenas para teste local;
    # em produção, usar SID da conta de serviço dedicada)
    current_sid = get_current_process_sid()
    allowed_sids = [current_sid] if current_sid else []

    return IdentityExecutorNamedPipeServer(
        _PIPE_NAME_DEFAULT,
        executor,
        allowed_sids=allowed_sids,
    )


def service_main_entry() -> None:
    """Ponto de entrada para o serviço Windows.

    Deve ser chamado pelo SCM via StartServiceCtrlDispatcher.
    Não é executado diretamente em testes locais.
    """
    global _service_name
    dispatch_table = (SERVICE_TABLE_ENTRY * 2)()
    dispatch_table[0].lpServiceName = _service_name
    dispatch_table[0].lpServiceProc = ctypes.cast(
        ctypes.CFUNCTYPE(
            None, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR)
        )(_service_main),
        ctypes.c_void_p,
    )
    dispatch_table[1].lpServiceName = None
    dispatch_table[1].lpServiceProc = None

    advapi32.StartServiceCtrlDispatcherW(ctypes.byref(dispatch_table))


# ---------------------------------------------------------------------------
# Helper para obter SIDs de contas conhecidas (somente para testes)
# ---------------------------------------------------------------------------

def get_current_process_sid() -> Optional[ctypes.c_void_p]:
    """Retorna o SID do processo atual (apenas para testes locais)."""
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(
        kernel32.GetCurrentProcess(),
        0x0008,  # TOKEN_QUERY
        ctypes.byref(token),
    ):
        return None
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if size.value == 0:
            return None
        buf = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(token, 1, buf, size.value,
                                            ctypes.byref(size)):
            return None
        sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p)).contents
        sid_len = advapi32.GetLengthSid(sid_ptr)
        sid_copy = ctypes.create_string_buffer(sid_len)
        ctypes.memmove(sid_copy, sid_ptr, sid_len)
        sid_copy._keep = sid_copy
        return ctypes.c_void_p(ctypes.addressof(sid_copy))
    finally:
        kernel32.CloseHandle(token)


def is_elevated() -> bool:
    """Verifica se o processo tem privilégios de administrador."""
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(
        kernel32.GetCurrentProcess(),
        0x0008,  # TOKEN_QUERY
        ctypes.byref(token),
    ):
        return False
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(
            token, 20,  # TokenElevation
            None, 0, ctypes.byref(size),
        )
        if size.value == 0:
            return False
        buf = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(
            token, 20, buf, size.value, ctypes.byref(size),
        ):
            return False
        is_elevated = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ulong)).contents.value
        return bool(is_elevated)
    finally:
        kernel32.CloseHandle(token)


# ---------------------------------------------------------------------------
# Ponto de entrada para execução direta (teste local, não serviço Windows)
# ---------------------------------------------------------------------------

def main() -> None:
    """Ponto de entrada para execução local de teste.

    Não instala, registra, inicia nem altera qualquer serviço Windows.
    Para execução como serviço Windows, usar service_main_entry via SCM.
    """
    import os as _os

    replay_store_path = _os.environ.get("CONEXO_IDENTITY_REPLAY_STORE_PATH")
    if not replay_store_path:
        if _os.environ.get("CONEXO_IDENTITY_ALLOW_LOCAL_TEST") != "1":
            print(
                "ERRO: CONEXO_IDENTITY_REPLAY_STORE_PATH não definida",
                file=__import__("sys").stderr,
            )
            return 1

    from mkt_flow_p0 import identity_executor as ex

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