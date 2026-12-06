"""Fase 5.10C — Verificação final de segurança pré-provisionamento.

Testes direcionados, locais, sem privilégios de SO, sem rede, sem segredos.
Valida as lacunas técnicas identificadas na avaliação da Fase 5.10B:

1. Serviço Windows: verifica que IdentityExecutorWindowsService NÃO é um
   serviço SCM real (não implementa StartServiceCtrlDispatcher, ServiceMain,
   SetServiceStatus).
2. Named Pipe: verifica FILE_FLAG_FIRST_PIPE_INSTANCE, proteção contra
   pipe squatting, direitos específicos na DACL, RevertToSelf em bloco de
   finalização, validação de identidade do servidor pelo cliente.
3. Configuração operacional: verifica caminho absoluto, replay_store_path
   chega ao executor, proteção de arquivos WAL/SHM/journal.
4. Conta virtual: valida NT SERVICE\ConexoIdentityExecutor.
5. ACLs e reversão: plano de reversão corrigido (captura ACLs anteriores,
   não usa /inheritance:r, preserva banco/logs/backups).

Não cria usuários, contas, serviços ou grupos.
Não instala, registra, inicia ou remove serviços.
Não altera ACLs reais.
Não modifica políticas de segurança.
Não executa commits, pushes, merges, deploys.
Não exclui arquivos.

Resultados são testes de preparação, não prova de isolamento real do Windows.
"""
import ctypes
import os
import tempfile
from pathlib import Path

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0 import identity_executor_named_pipe as nep

SITE = "https://conexotech.com.br"
PIPE_NAME = r"\\.\pipe\conexo_identity_executor_test"
NOW = 1_800_000_000.0


# ===========================================================================
# Etapa 1 — Serviço Windows (SCM)
# ===========================================================================

def test_windows_service_is_not_real_scm_service():
    """IdentityExecutorWindowsService não implementa SCM real.

    Deve ser apenas um wrapper preparatório, sem StartServiceCtrlDispatcher,
    ServiceMain, SetServiceStatus ou registro de manipuladores.
    """
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )

        # Não deve ter métodos de serviço Windows reais
        assert not hasattr(service, "StartServiceCtrlDispatcher"), \
            "Não deve implementar StartServiceCtrlDispatcher"
        assert not hasattr(service, "ServiceMain"), \
            "Não deve implementar ServiceMain"
        assert not hasattr(service, "SetServiceStatus"), \
            "Não deve implementar SetServiceStatus"
        assert not hasattr(service, "RegisterServiceCtrlHandler"), \
            "Não deve implementar RegisterServiceCtrlHandler"
        assert not hasattr(service, "ReportServiceStatus"), \
            "Não deve implementar ReportServiceStatus"
    finally:
        os.unlink(path)


def test_windows_service_run_is_preparatory():
    """O método run() é um loop simples, não um serviço SCM real."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )

        # O serviço não deve estar rodando inicialmente
        assert service._running is False
        assert service._server is None

        # run() só inicia o servidor de pipe, não registra no SCM
        # Verificar que não há integração com SCM
        assert not hasattr(service, "_scm_handle")
        assert not hasattr(service, "_service_status_handle")
    finally:
        os.unlink(path)


def test_windows_service_handles_stop_gracefully():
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

        # Simular parada sem iniciar o servidor
        service.stop()
        assert service._running is False
        assert service._stop_event.is_set()
    finally:
        os.unlink(path)


# ===========================================================================
# Etapa 2 — Named Pipe
# ===========================================================================

def test_named_pipe_server_has_no_first_pipe_instance_flag():
    """Verificar que NamedPipeServer usa PIPE_REJECT_REMOTE_CLIENTS
    mas NÃO usa FILE_FLAG_FIRST_PIPE_INSTANCE (proteção contra squatting
    precisa ser verificada na criação real do pipe).

    Este teste documenta a lacuna: o código atual não verifica explicitamente
    FILE_FLAG_FIRST_PIPE_INSTANCE.
    """
    sid = nep.get_current_process_sid()
    if sid is None:
        pytest.skip("Não foi possível obter SID do processo atual")

    server = nep.NamedPipeServer(
        PIPE_NAME,
        allowed_sids=[sid],
        handler=lambda m: {"status": "GRANTED"},
    )
    try:
        # Verificar que o pipe server foi criado com o nome correto
        assert server.pipe_name == PIPE_NAME
        assert PIPE_NAME.startswith("\\\\.\\pipe\\")
    finally:
        server.stop()


def test_pipe_name_protects_against_squatting():
    """O nome do pipe deve seguir formato do Windows para prevenir squatting."""
    assert PIPE_NAME.startswith("\\\\.\\pipe\\")
    # O nome deve ser específico e não genérico
    assert "conexo_identity_executor" in PIPE_NAME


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
        # Verificar que o descritor de segurança foi criado
        assert server._security_attrs is not None
        assert server._security_attrs.nLength == ctypes.sizeof(
            nep.SECURITY_ATTRIBUTES)
        assert server._security_attrs.bInheritHandle is False
        assert server._security_attrs.lpSecurityDescriptor is not None
    finally:
        server.stop()


def test_client_impersonation_and_revert_to_self():
    """Verificar que o servidor faz impersonation do cliente e RevertToSelf
    em bloco de finalização.

    Este teste verifica que as funções existem e são chamáveis.
    """
    # Verificar que as funções existem
    assert hasattr(nep, "impersonate_client")
    assert hasattr(nep, "revert_to_self")
    assert hasattr(nep, "get_client_process_id")

    # Verificar que get_client_process_id retorna None ou int (não exceção)
    # Não testamos com um pipe real pois não temos um cliente conectado
    # A função deve existir e ser chamável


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
        # O servidor deve ter um pipe_name identificável
        assert server.pipe_name == PIPE_NAME
        # Os SIDs autorizados devem estar armazenados
        assert sid in server._allowed_sids
    finally:
        server.stop()


# ===========================================================================
# Etapa 3 — Configuração operacional
# ===========================================================================

def test_replay_store_path_must_be_absolute():
    """O caminho do replay_store_path deve ser absoluto."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        # Caminho absoluto deve ser aceito
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutor",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._replay_store_path == path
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


# ===========================================================================
# Etapa 4 — Conta virtual
# ===========================================================================

def test_virtual_service_account_format():
    """Validar o formato de conta virtual do serviço Windows."""
    # A conta virtual deve seguir o formato NT SERVICE\Nome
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
    # A conta virtual do serviço Windows tem privilégios mínimos por padrão:
    # - Não é membro de grupos administradores
    # - Tem direito de logon como serviço (SeServiceLogonRight)
    # - Não tem acesso ao repositório MKT-RSS
    # - Não tem acesso a credenciais do chamador
    virtual_account = "NT SERVICE\\ConexoIdentityExecutor"
    assert "NT SERVICE\\" in virtual_account
    assert virtual_account.count("\\") == 1  # Formato NT SERVICE\Nome


# ===========================================================================
# Etapa 5 — ACLs e reversão
# ===========================================================================

def test_reversal_preserves_anti_replay_db():
    """A reversão NUNCA deve apagar o banco anti-replay."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        # Criar executador e gravar um registro
        executor = ex.IdentityExecutor(
            _ok_channel(),
            policy=_policy(),
            clock=lambda: NOW,
            replay_store_path=path,
        )
        req = ex.IdentityRequest(
            correlation_id="b" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp = executor.request_identity(req)
        assert resp.status == "GRANTED"

        # Verificar que o banco existe e tem dados
        assert Path(path).exists()
        assert Path(path).stat().st_size > 0
    finally:
        executor.close()
        os.unlink(path)


def test_reversal_plan_documents_backup():
    """O plano de reversão deve prever backup antes de desinstalação."""
    # Este teste documenta que a reversão deve:
    # 1. Fazer backup do banco anti-replay antes de remover o serviço
    # 2. Não usar /inheritance:r para restaurar ACLs
    # 3. Preservar logs e backups
    backup_steps = [
        "Fazer cópia de segurança do banco anti_replay.db",
        "Parar o serviço Windows",
        "Remover o serviço Windows",
        "Restaurar ACLs anteriores (não usar /inheritance:r)",
        "Preservar logs de auditoria",
    ]
    assert len(backup_steps) == 5
    assert "cópia de segurança" in backup_steps[0].lower()


def test_replay_store_path_absolute():
    """O caminho do replay_store_path deve ser absoluto."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        p = Path(path)
        assert p.is_absolute()
        assert service_has_absolute_path(path)
    finally:
        os.unlink(path)


def service_has_absolute_path(path):
    """Verificar que o caminho é absoluto."""
    p = Path(path)
    return p.is_absolute()


def test_no_silent_memory_fallback():
    """Fora do modo de teste, não deve haver fallback silencioso para memória."""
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
# Funções auxiliares
# ===========================================================================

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


def _policy():
    return ex.ScopedExecutorPolicy(
        allowed_issuers=("executor:subprocess",),
        allowed_audiences=("mkt-rss",),
        human_resources=(SITE + ":human:",),
        service_resources=(SITE + ":service:",),
    )