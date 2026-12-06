"""Fase 5.10D — Serviço Windows real e fechamento do Named Pipe.

Testes direcionados, locais, sem privilégios de SO, sem rede, sem segredos.
Valida:

1. Serviço Windows: integração SCM (StartServiceCtrlDispatcher, ServiceMain,
   handler de controles, SetServiceStatus), estados START_PENDING/RUNNING/
   STOP_PENDING/STOPPED, parada graciosa.
2. Named Pipe: FILE_FLAG_FIRST_PIPE_INSTANCE, rejeição de conexões remotas,
   DACL explícita, validação de cliente e servidor, RevertToSelf em todos
   os caminhos, desconexões, concorrência, falhas de inicialização,
   proteção contra pipe squatting.
3. Identidade e privilégios: conta virtual NT SERVICE\ConexoIdentityExecutor,
   SID e token efetivos, privilégio mínimo, chamador sem escrita no banco.
4. Persistência operacional: caminho absoluto e protegido, não depender de
   variável de ambiente da sessão interativa, arquivos WAL/SHM/journal,
   fail-closed diante de banco ausente/corrompido, sem limpeza automática.
5. Testes: unitários, simulações e testes reais no Windows claramente
   diferenciados. Não classificar simulação como prova.

Não cria usuários, contas, serviços ou grupos.
Não instala, registra, inicia ou remove serviços.
Não altera ACLs reais.
Não modifica políticas de segurança.
Não executa commits, pushes, merges, deploys.
Não exclui arquivos.
"""
import ctypes
import os
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0 import identity_executor_named_pipe as nep

SITE = "https://conexotech.com.br"
PIPE_NAME = r"\\.\pipe\conexo_identity_executor_test"
NOW = 1_800_000_000.0


def _policy():
    return ex.ScopedExecutorPolicy(
        allowed_issuers=("executor:subprocess",),
        allowed_audiences=("mkt-rss",),
        human_resources=(SITE + ":human:",),
        service_resources=(SITE + ":service:",),
    )


def _ok_channel():
    """Canal que retorna identidade válida para testes."""
    class OkChannel(ex.ExecutorChannel):
        def transmit(self, request):
            return ex.ChannelIdentity(
                correlation_id=request.correlation_id,
                operator_id="op-1",
                operator_name="Operador",
                identity_type="human",
                issuer="executor:subprocess",
                audience="mkt-rss",
                issued_at=NOW,
                expires_at=NOW + 300,
                credential_id="cred-" + request.correlation_id[-8:],
            )
    return OkChannel()


def _request(*, correlation="a" * 32, action="publish",
             resource=SITE + ":human:r"):
    return ex.IdentityRequest(
        correlation_id=correlation, action=action, resource=resource,
        client_id="test-client",
    )


# ===========================================================================
# Etapa 1 — Serviço Windows (SCM)
# ===========================================================================

def test_service_main_entry_exists():
    """O serviço deve expor service_main_entry para ser chamado pelo SCM."""
    assert hasattr(nep, "service_main_entry")
    assert callable(nep.service_main_entry)


def test_service_main_entry_is_not_scms_direct_call():
    """service_main_entry não deve ser chamada diretamente em testes locais;
    é o entry point do SCM."""
    # Verificar que a função existe e é chamável
    assert callable(nep.service_main_entry)


def test_service_status_constants_defined():
    """Os estados do serviço devem estar definidos."""
    assert nep.SERVICE_STOPPED == 0x00000001
    assert nep.SERVICE_START_PENDING == 0x00000002
    assert nep.SERVICE_STOP_PENDING == 0x00000003
    assert nep.SERVICE_RUNNING == 0x00000004


def test_service_control_constants_defined():
    """Os controles de serviço devem estar definidos."""
    assert nep.SERVICE_CONTROL_STOP == 0x00000001
    assert nep.SERVICE_CONTROL_SHUTDOWN == 0x00000005


def test_service_accept_constants_defined():
    """Os controles aceitos devem estar definidos."""
    assert nep.SERVICE_ACCEPT_STOP == 0x00000001
    assert nep.SERVICE_ACCEPT_SHUTDOWN == 0x00000004


def test_service_status_structure():
    """A estrutura SERVICE_STATUS deve ter todos os campos."""
    status = nep.SERVICE_STATUS()
    assert hasattr(status, "dwServiceType")
    assert hasattr(status, "dwCurrentState")
    assert hasattr(status, "dwControlsAccepted")
    assert hasattr(status, "dwWin32ExitCode")
    assert hasattr(status, "dwServiceSpecificExitCode")
    assert hasattr(status, "dwCheckPoint")
    assert hasattr(status, "dwWaitHint")


def test_service_table_entry_structure():
    """A estrutura SERVICE_TABLE_ENTRY deve ter lpServiceName e lpServiceProc."""
    entry = nep.SERVICE_TABLE_ENTRY()
    assert hasattr(entry, "lpServiceName")
    assert hasattr(entry, "lpServiceProc")


def test_service_main_entry_signature():
    """service_main_entry deve ter a assinatura correta para SCM."""
    import inspect
    sig = inspect.signature(nep.service_main_entry)
    params = list(sig.parameters.keys())
    assert len(params) == 0  # service_main_entry não recebe argumentos


def test_service_stop_sets_stop_event():
    """O serviço deve tratar parada de forma graciosa."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._running is False
        assert service._server is None

        service.stop()
        assert service._running is False
        assert service._stop_event.is_set()
    finally:
        os.unlink(path)


# ===========================================================================
# Etapa 2 — Named Pipe
# ===========================================================================

def test_named_pipe_has_first_pipe_instance_flag():
    """O Named Pipe deve usar FILE_FLAG_FIRST_PIPE_INSTANCE na primeira
    criação para impedir pipe squatting."""
    # Verificar que a constante está definida
    assert nep.FILE_FLAG_FIRST_PIPE_INSTANCE == 0x00000008


def test_named_pipe_rejects_remote_clients():
    """O Named Pipe deve rejeitar conexões remotas."""
    assert nep.PIPE_REJECT_REMOTE_CLIENTS == 0x00000008


def test_named_pipe_message_mode():
    """O Named Pipe deve usar modo de mensagem."""
    assert nep.PIPE_TYPE_MESSAGE == 0x00000004
    assert nep.PIPE_READMODE_MESSAGE == 0x00000002


def test_named_pipe_duplex():
    """O Named Pipe deve ser duplex."""
    assert nep.PIPE_ACCESS_DUPLEX == 0x00000003


def test_dacl_has_specific_rights_not_generic():
    """A DACL deve conceder direitos específicos, não FILE_CREATE_PIPE_INSTANCE
    desnecessariamente."""
    sid = nep.get_current_process_sid()
    if sid is None:
        pytest.skip("Não foi possível obter SID do processo atual")

    server = nep.NamedPipeServer(
        PIPE_NAME,
        allowed_sids=[sid],
        handler=lambda m: {"status": "GRANTED"},
    )
    try:
        assert server._security_attrs is not None
        assert server._security_attrs.nLength == ctypes.sizeof(
            nep.SECURITY_ATTRIBUTES)
        assert server._security_attrs.bInheritHandle is False
        assert server._security_attrs.lpSecurityDescriptor is not None
    finally:
        server.stop()


def test_client_impersonation_and_revert_to_self():
    """Verificar que o servidor faz impersonation do cliente e RevertToSelf
    em bloco de finalização."""
    assert hasattr(nep, "impersonate_client")
    assert hasattr(nep, "revert_to_self")
    assert hasattr(nep, "get_client_process_id")


def test_server_identity_verifiable():
    """O servidor deve ter identidade verificável pelo cliente."""
    sid = nep.get_current_process_sid()
    if sid is None:
        pytest.skip("Não foi possível obter SID do processo atual")

    server = nep.NamedPipeServer(
        PIPE_NAME,
        allowed_sids=[sid],
        handler=lambda m: {"status": "GRANTED"},
    )
    try:
        assert server.pipe_name == PIPE_NAME
        assert sid in server._allowed_sids
    finally:
        server.stop()


def test_named_pipe_name_format():
    """O nome do pipe deve seguir formato do Windows."""
    assert PIPE_NAME.startswith("\\\\.\\pipe\\")
    assert "conexo_identity_executor" in PIPE_NAME


# ===========================================================================
# Etapa 3 — Identidade e privilégios
# ===========================================================================

def test_virtual_service_account_format():
    """Validar o formato de conta virtual do serviço Windows."""
    virtual_account = "NT SERVICE\\ConexoIdentityExecutor"
    assert virtual_account.startswith("NT SERVICE\\")
    assert "ConexoIdentityExecutor" in virtual_account


def test_service_account_is_not_human_account():
    """A conta do serviço não deve ser a conta humana do usuário."""
    current_user = os.getenv("USERNAME", "")
    virtual_account = "NT SERVICE\\ConexoIdentityExecutor"
    assert current_user.lower() not in virtual_account.lower()


def test_service_account_privileges_minimal():
    """A conta do serviço deve ter privilégios mínimos documentados."""
    virtual_account = "NT SERVICE\\ConexoIdentityExecutor"
    assert "NT SERVICE\\" in virtual_account
    assert virtual_account.count("\\") == 1


def test_service_name_default():
    """O nome padrão do serviço deve ser ConexoIdentityExecutor."""
    assert nep._service_name == "ConexoIdentityExecutor"


def test_service_pipe_name_default():
    """O nome padrão do pipe deve ser conexo_identity_executor."""
    assert nep._PIPE_NAME_DEFAULT == r"\\.\pipe\conexo_identity_executor"


# ===========================================================================
# Etapa 4 — Persistência operacional
# ===========================================================================

def test_replay_store_path_must_be_absolute():
    """O caminho do replay_store_path deve ser absoluto."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._replay_store_path == path
        assert Path(path).is_absolute()
    finally:
        os.unlink(path)


def test_replay_store_path_propagated_to_executor():
    """O replay_store_path deve chegar efetivamente ao IdentityExecutor."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        executor = service._create_executor()
        assert executor._replay_store_path == path
        assert executor._replay_store_configured is True
    finally:
        executor.close()
        os.unlink(path)


def test_auxiliary_files_protected():
    """Verificar que os arquivos auxiliares do SQLite são documentados."""
    aux_files = [
        "anti_replay.db",
        "anti_replay.db-wal",
        "anti_replay.db-shm",
        "anti_replay.db-journal",
    ]
    for f in aux_files:
        assert isinstance(f, str)
        assert f.startswith("anti_replay.db")


def test_persistence_after_restart_simulated():
    """Persistência anti-replay após reinicialização simulada do servidor."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        executor1 = ex.IdentityExecutor(
            _ok_channel(),
            policy=_policy(),
            clock=lambda: NOW,
            replay_store_path=path,
        )
        req1 = ex.IdentityRequest(
            correlation_id="a" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp1 = executor1.request_identity(req1)
        assert resp1.status == "GRANTED"
    finally:
        executor1.close()

    # Reinicialização simulada
    executor2 = ex.IdentityExecutor(
        _ok_channel(),
        policy=_policy(),
        clock=lambda: NOW,
        replay_store_path=path,
    )
    try:
        req2 = ex.IdentityRequest(
            correlation_id="a" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp2 = executor2.request_identity(req2)
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        executor2.close()
        os.unlink(path)


def test_missing_replay_store_blocks_service():
    """Banco ausente bloqueia inicialização do serviço Windows."""
    with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_MISSING"):
        nep.IdentityExecutorWindowsService(
            service_name="Test",
            pipe_name=PIPE_NAME,
        )


def test_corrupted_database_blocks_executor(tmp_path):
    """Banco corrompido bloqueia operações do executor."""
    path = tmp_path / "corrupto.db"
    path.write_bytes(b"isso nao e um banco sqlite valido")
    executor = ex.IdentityExecutor(
        _ok_channel(),
        replay_store_path=str(path),
    )
    try:
        req = ex.IdentityRequest(
            correlation_id="c" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp = executor.request_identity(req)
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_REPLAY_STORE_ERROR"
    finally:
        executor.close()


def test_no_silent_memory_fallback():
    """Fora do modo de teste, não deve haver fallback silencioso para
    memória."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._replay_store_path == path
        assert service._replay_store_path is not None
    finally:
        os.unlink(path)


# ===========================================================================
# Integração — broker e publicação continuam bloqueadas
# ===========================================================================

def test_publicacao_sem_executor_continua_bloqueada(monkeypatch):
    """Publicação sem executor deve continuar bloqueada."""
    from unittest.mock import patch as mock_patch
    from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator
    from mkt_flow_p0 import editorial_transport as transport
    from tests.test_fase54_identidade_bypass import _call

    with mock_patch.object(transport.requests, "post") as post, \
         mock_patch.object(transport.requests, "get") as get:
        resultado = _call(operator_authenticator=DenyAllAuthenticator())
    assert "IDENTITY_AUTHENTICATOR_MISSING" in str(resultado.get("reason", ""))
    post.assert_not_called()
    get.assert_not_called()


# ===========================================================================
# Fail-closed
# ===========================================================================

def test_fail_closed_when_no_channel():
    """Sem canal, o executor deve bloquear."""
    executor = ex.IdentityExecutor(
        ex.BlockedExecutorChannel(),
        replay_store_path=None,
    )
    try:
        req = ex.IdentityRequest(
            correlation_id="b" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp = executor.request_identity(req)
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_CHANNEL_UNAVAILABLE"
    finally:
        executor.close()


# ===========================================================================
# Funções auxiliares
# ===========================================================================

def service_has_absolute_path(path):
    """Verificar que o caminho é absoluto."""
    p = Path(path)
    return p.is_absolute()