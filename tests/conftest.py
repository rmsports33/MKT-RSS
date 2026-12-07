"""conftest raiz — caminhos estáveis e identidade de teste.

Habilita importar `mkt_flow_p0`, `whois_tool`, `pipeline_*` de
qualquer subpasta de testes sem sys.path manual nos arquivos.

A fixture de identidade é exclusiva da suíte: o padrão de produção do
módulo `editorial_identity_provider` continua fail-closed.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
for p in (ROOT, ROOT / "scripts", ROOT / "whois_tool", ROOT / "redator-artigo-blogs"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)


@pytest.fixture(autouse=True)
def _editorial_test_identity(monkeypatch):
    """Injeta autenticador determinístico EXCLUSIVO DE TESTE.

    Não é provedor de produção: testes que simulam ausência, falha ou
    autorização incorreta substituem explicitamente provedor/contexto.
    """
    from mkt_flow_p0 import editorial_identity_provider as identity
    from tests._identity_test_support import TEST_AUTHENTICATOR
    monkeypatch.setattr(identity, "_configured_authenticator", TEST_AUTHENTICATOR)


@pytest.fixture(autouse=True)
def _isolated_provider_budget():
    """O BUDGET é singleton de processo; sem reset, tokens acumulados de um
    teste fazem o seguinte dormir de verdade na janela de TPM."""
    from mkt_flow_p0 import provider_budget
    budget = provider_budget.BUDGET
    with budget._lock:
        budget._inicio, budget._usados = None, 0
        budget.espera_total = 0.0
        budget.ultimo_escopo, budget.modelo = None, None
    yield


@pytest.fixture(autouse=True)
def _isolated_pipeline_db(tmp_path, monkeypatch):
    """Testes nunca escrevem no mkt_flow_p0.db real do workspace."""
    import pipeline_rss
    monkeypatch.setattr(pipeline_rss, "DB_PATH", tmp_path / "pipeline.db")
