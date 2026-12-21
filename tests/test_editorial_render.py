import json
from datetime import date
from pathlib import Path

from mkt_flow_p0.editorial_render import (
    caption_for, credit_for, ensure_references, figure_markdown,
    references_block,
)
from mkt_flow_p0.intake_linter import lint_draft

ROOT = Path(__file__).resolve().parents[1]
PKG = json.loads((ROOT / "pautas/inbox/hisense-qd6sf.intake.json").read_text())


def test_credito_fabricante_padrao_concorrentes():
    m = {"kind": "manufacturer_photo", "rights_status": "manufacturer_nominative",
         "author": "Samsung", "credit_line": "Imagem: Samsung/Divulgação"}
    assert credit_for(m) == "Imagem: Samsung/Divulgação"
    assert caption_for(m, "Galaxy S26 FE na cor azul") == \
        "Galaxy S26 FE na cor azul (Imagem: Samsung/Divulgação)."


def test_credito_banco_sempre_com_autor():
    m = {"kind": "stock_photo", "rights_status": "verified",
         "author": "Alesia Kozik", "credit_line": ""}
    assert credit_for(m) == "Foto: Alesia Kozik"


def test_credito_ia_declarada_ilustrativa():
    m = {"kind": "ai_generated", "rights_status": "generated_declared",
         "author": "ConexoTech"}
    assert "gerada por IA" in credit_for(m)


def test_figura_com_alt_e_legenda_do_manifesto():
    fig = figure_markdown(PKG["media"][0], "https://conexotech.com.br/capa.webp",
                          "Capa do guia Hisense QD6SF")
    assert fig.startswith("![Arte de capa")
    assert "(Arte: ConexoTech)." in fig


def test_referencias_geradas_das_fontes_com_acesso():
    bloco = references_block(PKG)
    assert bloco.startswith("## Fontes e referências")
    assert "Hisense Brasil" in bloco and "Acesso em 2026-12-21" in bloco
    assert "https://www.hisense.com.br/tv/qd6sf/" in bloco


def test_ensure_references_idempotente():
    draft = "# Titulo do artigo de teste aqui\n\nTexto [c1].\n"
    uma = ensure_references(draft, PKG)
    assert ensure_references(uma, PKG) == uma


def test_linter_bloqueia_sem_referencias_e_figura_sem_credito():
    draft = ("# Titulo do artigo de teste aqui\n\n## Secao um\nTexto [c1] [s1].\n\n"
             "## Secao dois\n![capa](https://conexotech.com.br/capa.webp)\n")
    r = lint_draft(draft, PKG, today=date(2026, 12, 21))
    rules = {f["rule_id"] for f in r["findings"]}
    assert "referencias.ausentes" in rules
    assert "midia.figura_sem_credito" in rules
    ok = lint_draft(ensure_references(
        draft.replace("![capa](https://conexotech.com.br/capa.webp)",
                      figure_markdown(PKG["media"][0],
                                      "https://conexotech.com.br/capa.webp",
                                      "Capa do guia")), PKG),
        PKG, today=date(2026, 12, 21))
    rules_ok = {f["rule_id"] for f in ok["findings"]}
    assert "referencias.ausentes" not in rules_ok
    assert "midia.figura_sem_credito" not in rules_ok
