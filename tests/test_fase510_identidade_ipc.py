"""Fase 5.10 — identidade exclusiva, ACLs do IPC e configuração operacional.

Testes direcionados, locais, sem privilégios de SO, sem rede, sem segredos.
Valida:
- replay_store_path integrado ao IdentityExecutorServer;
- bloqueio de inicialização quando caminho ausente/inválido (fora modo teste);
- NamedPipeExecutorChannel não ativado sem ACLs/SO;
- validação de permissões de diretório e banco.

Não cria contas, não altera ACLs, não instala serviços.
"""
import os
import tempfile
from pathlib import Path

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0 import identity_executor_channel as iec
from mkt_flow_p0.identity_executor_channel import (
    ExecutorProcessError,
    IdentityExecutorServer,
    NamedPipeExecutorChannel,
    SubprocessExecutorChannel,
)

SITE = "https://conexotech.com.br"


def _policy():
    return ex.ScopedExecutorPolicy(
        allowed_issuers=("executor:subprocess",),
        allowed_audiences=("mkt-rss",),
        human_resources=(SITE + ":human:"),
        service_resources=(SITE + ":service:"),
    )


# --- replay_store_path integrado ao servidor -------------------------------

def test_servidor_recebe_replay_store_path():
    """O caminho configurado chega ao IdentityExecutor."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        server = IdentityExecutorServer(
            policy=_policy(),
            replay_store_path=path,
        )
        assert server._replay_store_path == path
        assert server._replay_store_configured is True
        assert server._executor._replay_store_path == path
        assert server._executor._replay_conn is not None
    finally:
        server._executor.close()
        os.unlink(path)


def test_servidor_bloqueia_sem_replay_store_path(monkeypatch):
    """Fora do modo de teste, ausência de caminho bloqueia inicialização."""
    monkeypatch.delenv("CONEXO_IDENTITY_REPLAY_STORE_PATH", raising=False)
    with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_MISSING"):
        IdentityExecutorServer(policy=_policy())


def test_servidor_bloqueia_caminho_diretorio_inexistente():
    """Caminho cujo diretório pai não existe bloqueia inicialização."""
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "subdir_que_nao_existe" / "anti_replay.db"
        with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_INVALID"):
            IdentityExecutorServer(
                policy=_policy(), replay_store_path=str(db_path))


def test_variavel_ambiente_e_usada(monkeypatch):
    """CONEXO_IDENTITY_REPLAY_STORE_PATH é lida quando parâmetro não dado."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        monkeypatch.setenv("CONEXO_IDENTITY_REPLAY_STORE_PATH", path)
        server = IdentityExecutorServer(policy=_policy())
        assert server._replay_store_path == path
        assert server._executor._replay_store_path == path
        server._executor.close()
    finally:
        os.unlink(path)


# --- NamedPipe não ativado -------------------------------------------------

def test_named_pipe_nao_ativado_sem_acl():
    """NamedPipeExecutorChannel levanta NotImplementedError sem ACLs/SO."""
    with pytest.raises(NotImplementedError, match="EXECUTOR_NAMED_PIPE_NOT_IMPLEMENTED"):
        NamedPipeExecutorChannel(r"\\.\pipe\conexo_identity_executor")


def test_named_pipe_nome_invalido_bloqueado():
    """Nome de pipe vazio ou inválido é rejeitado."""
    with pytest.raises(ValueError, match="EXECUTOR_NAMED_PIPE_NAME_INVALID"):
        NamedPipeExecutorChannel("")


# --- Validação de diretório ------------------------------------------------

def test_diretorio_pai_inexistente_bloqueia_inicializacao():
    """Diretório pai inexistente bloqueia a inicialização do servidor."""
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "subdir_inexistente" / "anti_replay.db"
        with pytest.raises(ValueError, match="EXECUTOR_REPLAY_STORE_INVALID"):
            IdentityExecutorServer(
                policy=_policy(), replay_store_path=str(db_path))


def test_diretorio_gravavel_retorna_verdadeiro(tmp_path):
    """Diretório existente e gravável => replay operacional."""
    db_path = tmp_path / "anti_replay.db"
    server = IdentityExecutorServer(
        policy=_policy(), replay_store_path=str(db_path))
    try:
        assert server.replay_store_operational is True
        assert server._executor._replay_conn is not None
    finally:
        server._executor.close()


# --- Canal bloqueado por padrão --------------------------------------------

def test_canal_padrao_bloqueado_sem_teste():
    """Sem modo de teste e sem canal real, servidor bloqueia."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    try:
        server = IdentityExecutorServer(
            policy=_policy(), replay_store_path=path)
        # Canal padrão é BlockedExecutorChannel => transmissão bloqueada
        req = ex.IdentityRequest(
            correlation_id="0123456789abcdef0123456789abcdef",
            action="publish",
            resource=SITE + ":human:r",
            client_id="c",
        )
        resp = server._executor.request_identity(req)
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_CHANNEL_UNAVAILABLE"
    finally:
        server._executor.close()
        os.unlink(path)


# --- Integração com subprocess (regressão da Fase 5.8) ---------------------

def test_subprocess_executor_roda_processo_independente():
    """Regressão: subprocess inicia processo independente (PID diferente)."""
    canal = SubprocessExecutorChannel(
        timeout=10.0, allow_local_test=True)
    try:
        pid_pai = os.getpid()
        canal._ensure_started()
        pid_filho = canal._proc.pid if canal._proc else None
        assert pid_filho is not None
        assert pid_filho != pid_pai
        assert pid_filho > 0
    finally:
        canal.close()


def test_subprocess_envia_e_recebe_resposta():
    """Regressão: cliente autorizado obtém identidade via subprocess."""
    canal = SubprocessExecutorChannel(
        timeout=10.0, allow_local_test=True)
    try:
        resposta = canal.transmit(ex.IdentityRequest(
            correlation_id="0123456789abcdef0123456789abcdef",
            action="publish",
            resource=SITE + ":human:r",
            client_id="trusted-client",
        ))
        assert isinstance(resposta, ex.ChannelIdentity)
        assert resposta.operator_id is not None
        assert resposta.correlation_id == "0123456789abcdef0123456789abcdef"
    finally:
        canal.close()


# --- fail-closed -----------------------------------------------------------

def test_sem_modo_teste_e_sem_caminho_bloqueia_toda_emissao(monkeypatch):
    """For fora do modo de teste e sem caminho, nenhuma identidade emitida."""
    # Este cenário é coberto por test_servidor_bloqueia_sem_replay_store_path,
    # mas valida aqui que o servidor não consegue sequer iniciar.
    monkeypatch.delenv("CONEXO_IDENTITY_REPLAY_STORE_PATH", raising=False)
    with pytest.raises(ValueError):
        IdentityExecutorServer(policy=_policy())
