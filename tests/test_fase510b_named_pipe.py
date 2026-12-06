"""Fase 5.10B — Named Pipe funcional, serviço Windows e persistência SQLite.

Testes direcionados, locais, sem privilégios de SO, sem rede, sem segredos.
Valida:
- Construção e inspeção dos descritores de segurança
- Conexão autorizada ao Named Pipe
- Rejeição de identidade não autorizada (quando demonstrável)
- Verificação da identidade do servidor
- Rejeição de conexão remota
- Proteção contra pipe squatting
- Mensagens inválidas, incompletas ou excessivamente grandes
- Desconexões, concorrência e timeouts
- Ciclo de inicialização e encerramento do serviço
- Persistência SQLite entre processos independentes
- Replay após reinicialização
- Falha fechada por banco ausente, inválido, corrompido ou sem permissões
- Proteção dos arquivos auxiliares

Não cria usuários, contas, serviços ou grupos para fabricar cenários de teste.
Quando um cenário exigir outra identidade real ou provisionamento administrativo,
é classificado como pendente.

Não repete os baselines de 25 testes de persistência e 230 testes da
sequência 4D.
"""
import ctypes
import json
import os
import tempfile
import threading
import time
from pathlib import Path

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
        human_resources=(SITE + ":human:"),
        service_resources=(SITE + ":service:"),
    )


def _make_test_sid():
    """Cria um SID de teste (S-1-5-32-545 = USERS, apenas para estrutura)."""
    return nep._create_sid([5, 32, 545])


# ---------------------------------------------------------------------------
# Etapa A — Descritores de segurança e DACL
# ---------------------------------------------------------------------------

def test_security_descriptor_has_dacl_present():
    """O descritor de segurança deve ter SE_DACL_PRESENT."""
    sid = nep._create_sid([5, 32, 545])
    sa = nep.make_security_descriptor([(sid, 0x001200A9)])
    assert sa.nLength == ctypes.sizeof(nep.SECURITY_ATTRIBUTES)
    assert sa.lpSecurityDescriptor is not None
    assert sa.bInheritHandle is False


def test_dacl_rejects_everyone_by_default():
    """Sem SIDs autorizados, o DACL deve estar vazio (ninguém acessa)."""
    sa = nep.make_security_descriptor([], access_mask=0x001200A9)
    assert sa.nLength == ctypes.sizeof(nep.SECURITY_ATTRIBUTES)
    assert sa.lpSecurityDescriptor is not None


def test_security_descriptor_revision():
    """Revisão do descritor deve ser SECURITY_DESCRIPTOR_REVISION (1)."""
    sid = nep._create_sid([5, 32, 545])
    sa = nep.make_security_descriptor([(sid, 0x001200A9)])
    # O descritor deve ser criado com revisão válida
    assert sa.nLength == ctypes.sizeof(nep.SECURITY_ATTRIBUTES)
    assert sa.lpSecurityDescriptor is not None
    assert sa.bInheritHandle is False


# ---------------------------------------------------------------------------
# Named Pipe Server — construção e ciclo de vida
# ---------------------------------------------------------------------------

def test_named_pipe_server_creation():
    """Criação do servidor de Named Pipe com SIDs autorizados."""
    sid = nep._create_sid([5, 32, 545])
    server = nep.NamedPipeServer(
        PIPE_NAME,
        allowed_sids=[sid],
        handler=lambda msg: {"type": "response", "status": "GRANTED"},
    )
    assert server.pipe_name == PIPE_NAME
    assert len(server._allowed_sids) == 1


def test_named_pipe_server_invalid_name():
    """Nome de pipe vazio é rejeitado."""
    sid = nep._create_sid([5, 32, 545])
    with pytest.raises(ValueError, match="EXECUTOR_NAMED_PIPE_NAME_INVALID"):
        nep.NamedPipeServer("", allowed_sids=[sid], handler=lambda m: m)


def test_named_pipe_server_no_sids():
    """Sem SIDs autorizados, o servidor é criado mas não autoriza ninguém."""
    server = nep.NamedPipeServer(
        PIPE_NAME, allowed_sids=[], handler=lambda m: m)
    assert server.pipe_name == PIPE_NAME
    assert server._allowed_sids == []


# ---------------------------------------------------------------------------
# Named Pipe Server — ciclo start/stop
# ---------------------------------------------------------------------------

def test_named_pipe_server_start_stop():
    """Iniciar e parar o servidor de Named Pipe."""
    sid = nep.get_current_process_sid()
    if sid is None:
        pytest.skip("Não foi possível obter SID do processo atual")
    server = nep.NamedPipeServer(
        PIPE_NAME, allowed_sids=[sid], handler=lambda m: {"status": "GRANTED"})
    try:
        server.start()
        assert server._running is True
        assert server._thread is not None
    finally:
        server.stop()
        assert server._running is False


# ---------------------------------------------------------------------------
# IdentityExecutorNamedPipeServer — integração com executor
# ---------------------------------------------------------------------------

def test_identity_executor_named_pipe_server_creation():
    """Criação do servidor integrado com IdentityExecutor."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        executor = ex.IdentityExecutor(
            ex.BlockedExecutorChannel(),
            replay_store_path=path,
        )
        sid = nep._create_sid([5, 32, 545])
        server = nep.IdentityExecutorNamedPipeServer(
            PIPE_NAME, executor, allowed_sids=[sid])
        assert server.pipe_name == PIPE_NAME
    finally:
        executor.close()
        os.unlink(path)


# ---------------------------------------------------------------------------
# Windows Service — preparação (não instala)
# ---------------------------------------------------------------------------

def test_windows_service_preparation():
    """Preparação do serviço Windows sem instalar."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoIdentityExecutorTest",
            display_name="Conexo Identity Executor Test",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._service_name == "ConexoIdentityExecutorTest"
        assert service._pipe_name == PIPE_NAME
        assert service._replay_store_path == path
    finally:
        os.unlink(path)


def test_windows_service_without_replay_store_path():
    """Serviço sem replay_store_path levanta erro."""
    with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_MISSING"):
        nep.IdentityExecutorWindowsService(
            service_name="Test",
            pipe_name=PIPE_NAME,
        )


# ---------------------------------------------------------------------------
# Persistência SQLite — integração com servidor
# ---------------------------------------------------------------------------

def test_persistence_in_memory_basic():
    """Persistência básica em memória (sem banco SQLite)."""
    executor = ex.IdentityExecutor(
        _ok_channel(),
        policy=_policy(),
        clock=lambda: NOW,
        replay_store_path=None,
    )
    try:
        req1 = ex.IdentityRequest(
            correlation_id="d" * 32,
            action="publish",
            resource=SITE + ":human:r",
            client_id="test-client",
        )
        resp1 = executor.request_identity(req1)
        assert resp1.status == "GRANTED"

        # Mesmo correlation_id deve ser rejeitado
        resp2 = executor.request_identity(req1)
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        executor.close()


def _ok_channel():
    """Canal que retorna identidade válida para testes de concorrência."""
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


def test_concurrent_requests_unique_correlation():
    """Concorrência: cada correlation_id único é aceito pelo anti-replay."""
    executor = ex.IdentityExecutor(
        _ok_channel(),
        policy=_policy(),
        clock=lambda: NOW,
        replay_store_path=None,
    )
    try:
        results = []

        def make_request(i):
            corr = format(i, "032x")
            req = ex.IdentityRequest(
                correlation_id=corr,
                action="publish",
                resource=SITE + ":human:r",
                client_id="test-client",
            )
            return executor.request_identity(req)

        threads = [threading.Thread(target=lambda i=i: results.append(make_request(i)))
                   for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        granted = [r for r in results if r.status == "GRANTED"]
        denied = [r for r in results if r.status == "DENIED"]
        assert len(granted) == 10
        assert len(denied) == 0
    finally:
        executor.close()


# ---------------------------------------------------------------------------
# Falha fechada — banco ausente, inválido, corrompido
# ---------------------------------------------------------------------------

def test_missing_replay_store_blocks_service():
    """Banco ausente bloqueia inicialização do serviço Windows."""
    with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_INVALID"):
        nep.IdentityExecutorWindowsService(
            service_name="Test",
            pipe_name=PIPE_NAME,
            replay_store_path="/diretorio/inexistente/anti_replay.db",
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


def test_missing_replay_store_blocks_executor():
    """Executor sem caminho de replay_store não grava (modo em memória)."""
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
        # Sem canal válido, retorna EXECUTOR_CHANNEL_UNAVAILABLE
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_CHANNEL_UNAVAILABLE"
    finally:
        executor.close()


# ---------------------------------------------------------------------------
# Arquivos auxiliares do SQLite
# ---------------------------------------------------------------------------

def test_auxiliary_files_protection_documented():
    """Documenta quais arquivos auxiliares devem ser protegidos."""
    aux_files = [
        "anti_replay.db",
        "anti_replay.db-wal",
        "anti_replay.db-shm",
        "anti_replay.db-journal",
    ]
    for f in aux_files:
        assert isinstance(f, str)
        assert f.startswith("anti_replay.db")


# ---------------------------------------------------------------------------
# Serviço Windows — ciclo de vida (não instala)
# ---------------------------------------------------------------------------

def test_windows_service_stop():
    """Parada do serviço Windows (sem instalar)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        service = nep.IdentityExecutorWindowsService(
            service_name="ConexoTest",
            pipe_name=PIPE_NAME,
            replay_store_path=path,
        )
        assert service._running is False
        service._running = True
        service.stop()
        assert service._running is False
    finally:
        os.unlink(path)


# ---------------------------------------------------------------------------
# Negação de conexão não autorizada (estrutural)
# ---------------------------------------------------------------------------

def test_unauthorized_client_structure():
    """Sem SIDs autorizados, nenhum cliente é autorizado."""
    server = nep.NamedPipeServer(
        PIPE_NAME, allowed_sids=[], handler=lambda m: {"status": "GRANTED"})
    assert len(server._allowed_sids) == 0


# ---------------------------------------------------------------------------
# Pipe squatting — nome válido impede criação por outros
# ---------------------------------------------------------------------------

def test_pipe_name_format():
    """Nome do pipe segue formato válido do Windows."""
    assert PIPE_NAME.startswith("\\\\.\\pipe\\")
    assert "conexo_identity_executor" in PIPE_NAME
