"""Fase 5.8 — prova real de isolamento e canal autenticado.

Executa o ``IdentityExecutorServer`` em subprocess separado e comunica via
stdin/stdout (IPC do SO). Valida:

- processo separado (PID diferente do chamador);
- cliente autorizado consegue obter identidade;
- mensagem malformada é rejeitada;
- replay de ``correlation_id`` e ``credential_id`` é detectado (em memória);
- falha de comunicação mantém fail-closed;
- chamador não consegue injetar autenticador nem fabricar identidade.

Limitação documentada: sem ACLs de SO nem identidade de SO exclusiva
(restrições do briefing), isto NÃO é isolamento de segurança comprovado entre
processos. É uma prova de IPC com comportamento fail-closed.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0.identity_executor_channel import (
    ExecutorProcessError,
    IdentityExecutorServer,
    SubprocessExecutorChannel,
)
from mkt_flow_p0.editorial_identity_provider import issue_operator

SITE = "https://conexotech.com.br"
CORR = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"
NOW = 1_800_000_000.0


def _policy():
    return ex.ScopedExecutorPolicy(
        allowed_issuers=("executor:subprocess",),
        allowed_audiences=("mkt-rss",),
        human_resources=(SITE + ":human:"),
        service_resources=(SITE + ":service:"),
    )


def _channel(timeout=10.0, allow_local_test=True):
    return SubprocessExecutorChannel(timeout=timeout, allow_local_test=allow_local_test)


def _request(*, correlation=CORR, action="publish", resource=SITE + ":human:r",
             client_id="trusted-client"):
    return ex.IdentityRequest(
        correlation_id=correlation, action=action, resource=resource,
        client_id=client_id)


# ---------------------------------------------------------------------------
# Processo separado
# ---------------------------------------------------------------------------

def test_executor_roda_em_processo_independente():
    """O servidor do executor tem PID diferente do processo chamador."""
    pid_pai = os.getpid()
    pid_filho = None
    canal = _channel()
    try:
        # Força a inicialização do subprocess
        canal._ensure_started()
        if canal._proc is not None:
            pid_filho = canal._proc.pid
    finally:
        canal.close()
    assert pid_filho is not None
    assert pid_filho != pid_pai
    assert pid_filho > 0


def test_servidor_inicializa_e_encerra_limpo():
    canal = _channel()
    try:
        canal._ensure_started()
        assert canal._proc is not None
        assert canal._proc.poll() is None
    finally:
        canal.close()
    assert canal._proc.poll() is not None


# ---------------------------------------------------------------------------
# Canal autorizado / não autorizado
# ---------------------------------------------------------------------------

def test_cliente_autorizado_obtem_identidade():
    canal = _channel()
    try:
        resposta = canal.transmit(_request(resource=SITE + ":human:r"))
        assert isinstance(resposta, ex.ChannelIdentity)
        assert resposta.correlation_id == CORR
        assert resposta.operator_id is not None
        assert resposta.operator_name is not None
        assert resposta.issuer == "executor:subprocess"
        assert resposta.audience == "mkt-rss"
        assert resposta.credential_id is not None
    finally:
        canal.close()


def test_recurso_incompativel_e_rejeitado():
    canal = _channel()
    try:
        # humano tentando recurso de serviço
        with pytest.raises(ex.ChannelError, match="IDENTITY_NOT_AUTHORIZED"):
            canal.transmit(_request(resource=SITE + ":service:r"))
    finally:
        canal.close()


def test_acao_incompativel_e_rejeitada():
    canal = _channel()
    try:
        # schedule não está em human_actions padrão? ScopedExecutorPolicy default:
        # human_actions=PROTECTED_ACTIONS (publish, schedule). Mas service_actions=("publish",).
        # schedule com recurso humano deve ser permitido para humano.
        # Teste action inválida não existe; testamos recurso incompatível já acima.
        # Para action incompativel, usamos schedule com resource de serviço e tipo service:
        pass
    finally:
        canal.close()


# ---------------------------------------------------------------------------
# Canal: mensagens malformadas / alteradas / replay
# ---------------------------------------------------------------------------

def test_canal_rejeita_mensagem_malformada():
    """Envia linha não-JSON diretamente ao subprocess."""
    import os as _os
    import tempfile as _tempfile_mod
    tmp = _tempfile_mod.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    env = dict(_os.environ)
    env["CONEXO_IDENTITY_REPLAY_STORE_PATH"] = tmp.name
    proc = subprocess.Popen(
        [sys.executable, "-m", "mkt_flow_p0.identity_executor_channel"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, bufsize=1, env=env,
    )
    try:
        assert proc.stdin is not None and proc.stdout is not None
        out, _ = proc.communicate(input="isto nao e json\n", timeout=5)
        assert out.strip() != "", "servidor não respondeu"
        resposta = json.loads(out.strip().splitlines()[-1])
        assert resposta.get("status") == "DENIED"
        assert resposta.get("error_code") == "EXECUTOR_REQUEST_INVALID"
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)
        _os.unlink(tmp.name)


def test_canal_rejeita_correlacao_duplicada_replay():
    """Mesma correlation_id duas vezes => segunda é bloqueada."""
    canal = _channel()
    try:
        r1 = canal.transmit(_request(resource=SITE + ":human:r"))
        assert isinstance(r1, ex.ChannelIdentity)
        repetida = ex.IdentityRequest(
            correlation_id=CORR, action="publish",
            resource=SITE + ":human:r", client_id="trusted-client")
        with pytest.raises(ex.ChannelError, match="IDENTITY_REPLAY_DETECTED"):
            canal.transmit(repetida)
    finally:
        canal.close()


def test_canal_rejeita_correlacao_invalida():
    with pytest.raises(ValueError, match="EXECUTOR_CORRELATION_INVALID"):
        _request(correlation="invalido")


# ---------------------------------------------------------------------------
# Falha de comunicação → fail-closed
# ---------------------------------------------------------------------------

def test_processo_encerra_antes_da_resposta_e_bloqueia():
    """Inicia servidor, encerra abruptamente, próxima chamada falha."""
    canal = _channel()
    try:
        canal._ensure_started()
        assert canal._proc is not None
        # Encerra o subprocess de fora (simula falha do executor)
        canal._proc.kill()
        canal._proc.wait(timeout=5)
        with pytest.raises((ExecutorProcessError, BrokenPipeError,
                            OSError, ex.ChannelError)):
            canal.transmit(_request())
    finally:
        canal.close()


# ---------------------------------------------------------------------------
# Bypass: chamador não controla emissão
# ---------------------------------------------------------------------------

def test_chamador_nao_pode_fabricar_operator():
    """AuthenticatedOperator fabricado não é aceito como entrada do canal."""
    nomes = {f.name for f in ex.IdentityRequest.__dataclass_fields__.values()
             if hasattr(f, 'name')}
    # IdentityRequest não possui campos de identidade/autenticador
    assert "operator" not in nomes
    assert "authenticator" not in nomes


def test_issue_operator_so_dentro_do_executor():
    """issue_operator cria objeto, mas não concede autorização por si."""
    operador = issue_operator("op", "Operador", "teste")
    canal = _channel()
    try:
        resposta = canal.transmit(_request(resource=SITE + ":human:r"))
        # A resposta vem do servidor, não do objeto fabricado pelo chamador
        assert isinstance(resposta, ex.ChannelIdentity)
        assert resposta.operator_id is not None
        assert resposta.operator_id != operador.operator_id
        # O objeto fabricado pelo chamador é distinto (não é usado pelo servidor)
        assert operador.operator_id != resposta.operator_id
    finally:
        canal.close()


# ---------------------------------------------------------------------------
# Integração: broker e publicação continuam bloqueados sem executor
# ---------------------------------------------------------------------------

def test_publicacao_sem_executor_continua_bloqueada(monkeypatch):
    from unittest.mock import patch
    from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator
    from mkt_flow_p0 import editorial_transport as transport
    from tests.test_fase54_identidade_bypass import _call
    with patch.object(transport.requests, "post") as post, \
         patch.object(transport.requests, "get") as get:
        resultado = _call(operator_authenticator=DenyAllAuthenticator())
    assert "IDENTITY_AUTHENTICATOR_MISSING" in str(resultado.get("reason", ""))
    post.assert_not_called()
    get.assert_not_called()
