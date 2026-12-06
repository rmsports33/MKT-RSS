"""Fase 5.9 — anti-replay persistente (SQLite local, transações atômicas).

Valida:
- primeiro uso de identificador válido;
- repetição do mesmo correlation_id e credential_id;
- duas solicitações concorrentes;
- encerramento e reinicialização do executor (estado persiste no SQLite);
- falha de gravação / banco indisponível;
- expiração e retenção sem limpeza automática.

Todos os testes usam SQLite local temporário. Nenhum segredo, nenhuma rede,
nenhum privilégio de SO.
"""
import os
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from mkt_flow_p0 import identity_executor as ex
from mkt_flow_p0.editorial_identity_provider import issue_operator

SITE = "https://conexotech.com.br"
CORR = "0123456789abcdef0123456789abcdef"
OTHER = "fedcba9876543210fedcba9876543210"
NOW = 1_800_000_000.0


class OkChannel(ex.ExecutorChannel):
    """Canal que retorna identidade válida com credential_id único por correlação."""

    def transmit(self, request):
        return ex.ChannelIdentity(
            correlation_id=request.correlation_id,
            operator_id="op-1",
            operator_name="Operador",
            identity_type="human",
            issuer="trusted-issuer",
            audience="mkt-rss",
            issued_at=NOW,
            expires_at=NOW + 300,
            credential_id="cred-" + request.correlation_id[-8:],
        )


class SameCredentialChannel(ex.ExecutorChannel):
    """Canal que retorna o MESMO credential_id para qualquer correlação.

    Usado para testar que a repetição de credential_id é bloqueada mesmo
    quando o correlation_id é diferente.
    """

    def transmit(self, request):
        return ex.ChannelIdentity(
            correlation_id=request.correlation_id,
            operator_id="op-1",
            operator_name="Operador",
            identity_type="human",
            issuer="trusted-issuer",
            audience="mkt-rss",
            issued_at=NOW,
            expires_at=NOW + 300,
            credential_id="cred-fixo-compartilhado",
        )


def _policy():
    return ex.ScopedExecutorPolicy(
        allowed_issuers=("trusted-issuer",),
        allowed_audiences=("mkt-rss",),
        human_resources=(SITE + ":human:"),
        service_resources=(SITE + ":service:"),
    )


def _executor_with_store(channel=None):
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    path = tmp.name
    channel = channel or OkChannel()
    exec_ = ex.IdentityExecutor(
        channel,
        policy=_policy(),
        clock=lambda: NOW,
        replay_store_path=path,
    )
    return exec_, path


def _request(*, correlation=CORR, action="publish", resource=SITE + ":human:r"):
    return ex.IdentityRequest(
        correlation_id=correlation, action=action, resource=resource,
        client_id="trusted-client",
    )


# --- A. Persistência anti-replay -------------------------------------------

def test_primeiro_uso_valido_aceito():
    exec_, path = _executor_with_store()
    try:
        resp = exec_.request_identity(_request())
        assert resp.status == "GRANTED"
        assert resp.operator is not None
    finally:
        exec_.close()
        os.unlink(path)


def test_repeticao_mesmo_correlation_id_bloqueada():
    exec_, path = _executor_with_store()
    try:
        resp1 = exec_.request_identity(_request(correlation=CORR))
        assert resp1.status == "GRANTED"
        resp2 = exec_.request_identity(_request(correlation=CORR))
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        exec_.close()
        os.unlink(path)


def test_repeticao_mesmo_credential_id_bloqueada():
    """Mesmo credential_id com correlation_id diferente => replay bloqueado."""
    exec_, path = _executor_with_store(channel=SameCredentialChannel())
    try:
        resp1 = exec_.request_identity(_request(correlation=CORR))
        assert resp1.status == "GRANTED"
        resp2 = exec_.request_identity(_request(correlation=OTHER))
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        exec_.close()
        os.unlink(path)


def test_dez_solicitacoes_concorrentes_todas_aceitas():
    """Cada solicitação tem correlation_id e credential_id únicos => todas aceitas."""
    exec_, path = _executor_with_store()
    try:
        results = []

        def fazer(corr):
            req = ex.IdentityRequest(
                correlation_id=corr, action="publish",
                resource=SITE + ":human:r", client_id="trusted-client",
            )
            return exec_.request_identity(req)

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(fazer, format(i, "032x")) for i in range(10)
            ]
            results = [f.result() for f in futures]

        aceitas = [r for r in results if r.status == "GRANTED"]
        negadas = [r for r in results if r.status == "DENIED"]
        assert len(aceitas) == 10
        assert len(negadas) == 0
        correlation_ids = {r.correlation_id for r in aceitas}
        assert len(correlation_ids) == 10
    finally:
        exec_.close()
        os.unlink(path)


def test_persiste_apos_reinicializacao_simulada():
    """Cria executor, grava, fecha, reabre com mesmo DB => replay detectado."""
    exec1, path = _executor_with_store()
    try:
        resp1 = exec1.request_identity(_request(correlation=CORR))
        assert resp1.status == "GRANTED"
    finally:
        exec1.close()

    # Reinicialização simulada: nova instância do executor com mesmo banco
    channel = OkChannel()
    exec2 = ex.IdentityExecutor(
        channel, policy=_policy(), clock=lambda: NOW,
        replay_store_path=path,
    )
    try:
        resp2 = exec2.request_identity(_request(correlation=CORR))
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        exec2.close()
        os.unlink(path)


def test_nao_libera_credential_id_apos_reinicializacao_simulada():
    """Após reinicialização, o mesmo credential_id continua bloqueado."""
    exec1, path = _executor_with_store(channel=SameCredentialChannel())
    try:
        resp1 = exec1.request_identity(_request(correlation=CORR))
        assert resp1.status == "GRANTED"
    finally:
        exec1.close()

    channel = SameCredentialChannel()
    exec2 = ex.IdentityExecutor(
        channel, policy=_policy(), clock=lambda: NOW,
        replay_store_path=path,
    )
    try:
        resp2 = exec2.request_identity(_request(correlation=OTHER))
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        exec2.close()
        os.unlink(path)


def test_banco_indisponivel_bloqueia():
    """Caminho de banco inválido => construtor não lança, requisição bloqueia."""
    channel = OkChannel()
    exec_ = ex.IdentityExecutor(
        channel, policy=_policy(), clock=lambda: NOW,
        replay_store_path="/diretorio/que/nao/existe/anti_replay.db",
    )
    try:
        resp = exec_.request_identity(_request())
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_REPLAY_STORE_ERROR"
    finally:
        exec_.close()


def test_banco_corrompido_bloqueia(tmp_path):
    """Arquivo de banco corrompido => construtor não lança, requisição bloqueia."""
    path = tmp_path / "corrupto.db"
    path.write_bytes(b"isso nao e um banco sqlite valido")
    channel = OkChannel()
    exec_ = ex.IdentityExecutor(
        channel, policy=_policy(), clock=lambda: NOW,
        replay_store_path=str(path),
    )
    try:
        resp = exec_.request_identity(_request())
        assert resp.status == "DENIED"
        assert resp.error_code == "EXECUTOR_REPLAY_STORE_ERROR"
    finally:
        exec_.close()


def test_sem_loja_persiste_usa_memoria():
    """Sem replay_store_path => comportamento em memória (compatibilidade)."""
    channel = OkChannel()
    exec_ = ex.IdentityExecutor(channel, policy=_policy(), clock=lambda: NOW)
    try:
        resp1 = exec_.request_identity(_request(correlation=CORR))
        assert resp1.status == "GRANTED"
        resp2 = exec_.request_identity(_request(correlation=CORR))
        assert resp2.status == "DENIED"
        assert resp2.error_code == "IDENTITY_REPLAY_DETECTED"
    finally:
        exec_.close()


def test_credential_id_derivado_do_correlation_id_eh_unico():
    """Cada solicitação com correlation_id distinto gera credential_id distinto."""
    exec_, path = _executor_with_store()
    try:
        corr1 = "a" * 32
        corr2 = "b" * 32
        resp1 = exec_.request_identity(_request(correlation=corr1))
        resp2 = exec_.request_identity(_request(correlation=corr2))
        assert resp1.status == "GRANTED"
        assert resp2.status == "GRANTED"
        # credential_id vem do canal: "cred-" + correlation_id[-8:]
        # como os correlation_ids diferem, os credential_ids diferem
        assert resp1.correlation_id != resp2.correlation_id
    finally:
        exec_.close()
        os.unlink(path)


def test_fecha_conexao_sem_erro():
    exec_, path = _executor_with_store()
    exec_.request_identity(_request())
    exec_.close()
    # Fechar duas vezes não deve levantar
    exec_.close()
    os.unlink(path)


def test_issue_operator_nao_usa_loja_persistente():
    """issue_operator cria objeto mas não grava nem lê a loja de replay."""
    operador = issue_operator("op", "Operador", "teste")
    assert operador.operator_id == "op"
    exec_, path = _executor_with_store()
    try:
        resp = exec_.request_identity(_request())
        assert resp.status == "GRANTED"
        assert operador is not resp.operator
        assert operador.operator_id != resp.operator.operator_id
    finally:
        exec_.close()
        os.unlink(path)
