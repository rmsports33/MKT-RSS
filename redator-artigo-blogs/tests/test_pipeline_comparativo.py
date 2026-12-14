"""Pipeline completo (geração -> contrato -> gate -> fluxo), LLM injetado."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.pipeline_comparativo import executar  # noqa: E402

BRIEF = {
    "genre": "comparativo",
    "reader": "Leitores avaliando dois produtos da mesma faixa.",
    "need": "Decidir com base em fatos verificados da ficha.",
    "angle": "Distinguir o que é documentado do que é hipótese.",
    "contribution": "Explicar critérios práticos sustentados pelos documentos.",
    "limits": "Não inventar testes próprios, preços ou medições.",
}

MODELOS = [
    {"nome": "Fone A", "specs": {"bateria.mah": "5000"}, "fonte": "https://fab-a.example/ficha"},
    {"nome": "Fone B", "specs": {"bateria.mah": "4000"}, "fonte": "https://fab-b.example/ficha"},
]
HISTORICO = {
    "Fone A": [{"data": "2026-09-01", "preco": "R$ 1.500,00", "fonte": "https://loja.example/a"}],
    "Fone B": [{"data": "2026-09-01", "preco": "R$ 1.200,00", "fonte": "https://loja.example/b"}],
}
CRITERIOS = [{"label": "Bateria", "vals": ["5000 mAh", "4000 mAh"], "win": 0}]


def _dados(**extra):
    dados = dict(
        modelos=MODELOS, price_history=HISTORICO, categoria="audio",
        editorial_brief=BRIEF, cat_slug="audio", veredito="Fone A dura mais.",
        notas={"Fone A": 9.0, "Fone B": 8.0},
        compras={"Fone A": "https://loja.example/a", "Fone B": "https://loja.example/b"},
        criterios=CRITERIOS,
    )
    dados.update(extra)
    return dados


def _llm(system, payload):
    return ("## Resumo\nFone A tem mais bateria. [fonte: https://fab-a.example/ficha]\n"
            "## Bateria\n5000 mAh contra 4000 mAh. [fonte: https://fab-a.example/ficha]\n"
            "## Veredito\nFone A dura mais. [fonte: https://fab-b.example/ficha]")


def test_pipeline_dry_run_gera_e_valida():
    resultado = executar(_dados(), chamar_llm=_llm)
    assert resultado["etapa"] == "fluxo"
    assert resultado["fluxo"]["acao"] == "dry_run_ok"
    assert resultado["fluxo"]["escreveu"] is False
    assert resultado["geracao"]["revisao"]["pendencias"] == []


def test_pipeline_exige_briefing():
    resultado = executar(_dados(editorial_brief=None), chamar_llm=_llm)
    assert resultado["etapa"] == "entrada"
    assert "editorial_brief" in resultado["erro"]


def test_pipeline_para_na_geracao_quando_bloqueada():
    resultado = executar(_dados(), chamar_llm=lambda system, payload: "## X\nGPU 4-core.")
    assert resultado["etapa"] == "geracao"
    assert "BLOQUEADO" in resultado["geracao"]["erro"]
