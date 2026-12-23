from mkt_flow_p0.intake_pipeline import pick_auditor

class C:
    def available(self, p): return p in ("groq", "openrouter")

def test_auditor_diferente_automatico():
    assert pick_auditor(C(), "groq") == "openrouter"
