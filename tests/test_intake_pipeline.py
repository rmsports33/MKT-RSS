from mkt_flow_p0.intake_pipeline import pick_auditor, insert_figures

class C:
    def available(self, p): return p in ("groq", "openrouter")

def test_auditor_diferente_automatico():
    assert pick_auditor(C(), "groq") == "openrouter"

def test_figura_na_secao_declarada():
    pkg = {"media": [{"slot": "foto", "position": "Sensor", "kind": "stock_photo",
                      "rights_status": "verified", "author": "A",
                      "credit_line": "Foto: A/Pexels", "alt_text": "foto"}]}
    out = insert_figures("# T\n\n## Sensor\n\ntexto\n\n## Fim\n\nx", pkg,
                         {"foto": "https://example.com/f.webp"})
    assert "Foto: A/Pexels" in out and out.index("Foto:") < out.index("## Fim")
