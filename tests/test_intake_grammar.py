"""Corretor de gramatica: LLM propoe, codigo valida (golden set)."""
import json
from types import SimpleNamespace

import pytest

from mkt_flow_p0.intake_grammar import GrammarError, corrigir, validar

MARKDOWN = ("O sensor tem 50 MP e o preco e R$ 1.000. A lente e boa. "
            "O sensor tem 50 MP. [c1]")


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def chat(self, provider, messages, **kwargs):
        self.calls.append((provider, messages, kwargs))
        return SimpleNamespace(content=self.payload, model="fake")


def _payload(correcoes):
    return json.dumps({"correcoes": correcoes})


def test_golden_set_so_aplica_o_seguro():
    propostas = [
        {"original": "A lente e boa", "sugestao": "A lente é boa", "regra": "acentuacao"},
        {"original": "e boa", "sugestao": "é boa", "regra": "acentuacao"},
        {"original": "R$ 1.000", "sugestao": "R$ 2.000", "regra": "ortografia"},
        {"original": "nao existe no texto", "sugestao": "x", "regra": "ortografia"},
        {"original": "O sensor", "sugestao": "O grande sensor", "regra": "clareza"},
        {"original": "[c1]", "sugestao": "[c2]", "regra": "clareza"},
    ]
    aceitas, descartadas = validar(propostas, MARKDOWN)
    assert [a["sugestao"] for a in aceitas] == ["A lente é boa"]
    motivos = {d["sugestao"]: d["descartada"] for d in descartadas}
    assert "sobrepoe" in motivos["é boa"]
    assert "mudaria numero" in motivos["R$ 2.000"]
    assert "nao ocorre" in motivos["x"]
    assert "nao ocorre" in motivos["O grande sensor"]
    assert "mudaria numero" in motivos["[c2]"]


def test_corrigir_aplica_e_relata():
    client = FakeClient(_payload([
        {"original": "A lente e boa", "sugestao": "A lente é boa", "regra": "acentuacao"},
        {"original": "R$ 1.000", "sugestao": "R$ 2.000", "regra": "ortografia"},
    ]))
    r = corrigir(MARKDOWN, client, "groq")
    assert "A lente é boa" in r["markdown"]
    assert "R$ 1.000" in r["markdown"]
    assert len(r["aplicadas"]) == 1 and len(r["descartadas"]) == 1
    assert r["publication_authorized"] is False
    assert client.calls[0][2]["response_json"] is True


def test_saida_fora_do_contrato_falha_fechado():
    with pytest.raises(GrammarError):
        corrigir(MARKDOWN, FakeClient("texto livre"), "groq")
    with pytest.raises(GrammarError):
        corrigir(MARKDOWN, FakeClient(_payload([
            {"original": "A lente", "sugestao": "A lente", "regra": "x",
             "aprovado": True}])), "groq")
