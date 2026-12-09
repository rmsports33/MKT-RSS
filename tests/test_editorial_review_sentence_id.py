"""Revisor por sentence_id: excerpt literal extraido pelo codigo, nao copiado pelo modelo."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from mkt_flow_p0 import editorial_development as dev
from mkt_flow_p0.editorial_substance import assess_substance, normalize_brief

BRIEF = normalize_brief({
    "genre": "analise",
    "reader": "leitores interessados em tecnologia e inovacao",
    "need": "compreender o impacto de novos desenvolvimentos tecnologicos",
    "angle": "analisar como a tecnologia afeta o dia a dia das pessoas",
    "contribution": "trazer informacoes verificadas sobre o tema",
    "limits": "basear-se apenas em fontes jornalisticas verificadas",
})

MARKDOWN = (
    "# Titulo do artigo\n\n"
    "Empresas brasileiras enfrentam falhas recorrentes de conectividade em movimento nas estradas.\n\n"
    "A improvisacao com antenas precarias gera perda de dados e custos adicionais de manutencao.\n\n"
    "Nao foram divulgadas velocidades de conexao, precos ou planos comerciais ate o momento.\n\n"
    "O leitor deve separar eficiencia por operacao do consumo total de energia.\n\n"
    "A disputa pela conectividade via satelite entra em nova fase no Brasil.\n"
)

CRITERIA = ("reader_need", "editorial_angle", "decision_support", "voice", "source_limits",
            "brazil_context")


def _resposta_provider(criteria):
    payload = json.dumps({"criteria": criteria}, ensure_ascii=False)
    return {"response": SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=payload), finish_reason="stop")],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=10),
    )}


def _criteria_com_sentence_id(parafraseado=False):
    frases = dev._frases_numeradas(MARKDOWN)
    assert len(frases) >= 2
    sid = frases[0][0]
    criteria = {}
    for nome in CRITERIA:
        item = {
            "score": 3,
            "reason": "justificativa especifica do criterio com mais de trinta caracteres para o teste",
            "sentence_id": sid,
        }
        if parafraseado:
            item["excerpt"] = "trecho parafraseado que nao existe literalmente no artigo"
        criteria[nome] = item
    return criteria, frases[0][2]


def test_sentence_id_mapeia_para_trecho_literal():
    criteria, trecho_original = _criteria_com_sentence_id(parafraseado=True)
    with patch("mkt_flow_p0.rewriter._get_client", return_value=(object(), "")), \
         patch("mkt_flow_p0.provider_budget.modelo_disponivel", return_value="modelo-teste"), \
         patch("mkt_flow_p0.provider_budget.chamar_json", return_value=_resposta_provider(criteria)):
        review = dev.review_with_provider(MARKDOWN, BRIEF)
    for nome in CRITERIA:
        excerpt = review["criteria"][nome]["excerpt"]
        assert excerpt == trecho_original
        assert excerpt in MARKDOWN
    assert assess_substance(MARKDOWN, BRIEF, review)["review_valid"] is True


def test_sentence_id_invalido_continua_rejeitado():
    criteria, _ = _criteria_com_sentence_id(parafraseado=True)
    for item in criteria.values():
        item["sentence_id"] = "S999"
    with patch("mkt_flow_p0.rewriter._get_client", return_value=(object(), "")), \
         patch("mkt_flow_p0.provider_budget.modelo_disponivel", return_value="modelo-teste"), \
         patch("mkt_flow_p0.provider_budget.chamar_json", return_value=_resposta_provider(criteria)):
        with pytest.raises(dev.ReviewProviderFailure):
            dev.review_with_provider(MARKDOWN, BRIEF)


def test_frases_numeradas_preservam_substrings():
    frases = dev._frases_numeradas(MARKDOWN)
    assert frases
    for sid, _exibido, original in frases:
        assert sid.startswith("S")
        assert original in MARKDOWN
        assert 30 <= len(original) <= 1500
