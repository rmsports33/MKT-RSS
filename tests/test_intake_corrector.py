import json
import pytest
from mkt_flow_p0.intake_corrector import correct, classify

PKG = {"genre": "evergreen_guia", "topic": "camera",
       "claims": [{"id": "c1", "text": "50 MP pode superar 200 MP",
                   "source_ids": ["s1"]}],
       "sources": [{"id": "s1", "publisher": "Canaltech"}],
       "media": [{"slot":"capa","kind":"own_art","rights_status":"own_work","author":"ConexoTech","credit_line":"Arte: ConexoTech","alt_text":"capa"}], "gate_requirements": {"pending_items": []}}
DRAFT = "# Titulo do artigo de camera\n\n" + "Texto longo sobre camera e sensor. " * 30 + "[c1]\n\n## Fontes e referências\n1. x"


class R:
    def __init__(self, c): self.content, self.model = c, "m"


class Fake:
    def __init__(self): self.n = 0
    def chat(self, provider, messages, **kw):
        if kw.get("response_json"):
            self.n += 1
            findings = ([{"rule_id": "FIDE_1", "severity": "BLOCKER",
                          "where": "x", "evidence": "e",
                          "suggested_fix": "f", "confidence": 0.9}]
                        if self.n == 1 else [])
            return R(json.dumps({"findings": findings}))
        return R(DRAFT + "\nCorrigido [c1].")


def test_auditor_igual_redator_bloqueia():
    with pytest.raises(ValueError):
        correct(Fake(), "groq", "groq", DRAFT, PKG)


def test_loop_corrige_e_para():
    out = correct(Fake(), "groq", "deepseek", DRAFT, PKG)
    assert out["cycles"] == 1
    assert "Corrigido" in out["markdown"]
    assert isinstance(out["gate_blockers"], list)


def test_estilo_vai_para_gate():
    factual, style, intake = classify([{"rule_id": "ESTILO", "severity": "WARN"}])
    assert not factual and len(style) == 1 and not intake


def test_bloqueador_de_intake_nao_vira_gate_ready():
    class FakeIntake(Fake):
        def chat(self, provider, messages, **kw):
            if kw.get("response_json"):
                return R(json.dumps({"findings": [
                    {"rule_id": "intake.gate_blocker", "severity": "BLOCKER",
                     "where": "pacote", "evidence": "e",
                     "suggested_fix": "f", "confidence": 1.0}]}))
            return R(DRAFT)

    out = correct(FakeIntake(), "groq", "deepseek", DRAFT, PKG)
    assert out["gate_ready"] is False
    assert out["gate_blockers"]
