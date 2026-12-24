import copy
import json
from datetime import date
from pathlib import Path

from mkt_flow_p0.intake_linter import lint_draft, render_markdown

ROOT = Path(__file__).resolve().parents[1]
PKG = json.loads((ROOT / "pautas/inbox/hisense-qd6sf.intake.json").read_text())
DRAFT = """# Hisense QD6SF: o que a ficha oficial realmente promete

## Tela e brilho
A ficha oficial descreve o painel [c1] e a fonte confirma [s1].

## Conclusao
Guia documental, sem nota, para decidir com a ficha na mao.
"""


def rules(report):
    return {f["rule_id"] for f in report["findings"]}


def severities(report):
    return {f["rule_id"]: f["severity"] for f in report["findings"]}


def test_relatorio_nunca_autoriza_publicacao():
    r = lint_draft(DRAFT, PKG, today=date(2026, 12, 21))
    assert r["schema"] == "conexo-draft-review/1"
    assert r["publication_authorized"] is False
    assert r["read_only"] is True and r["human_review_required"] is True
    assert len(r["fingerprint"]) == 64


def test_bloqueadores_do_pacote_viram_blocker():
    r = lint_draft(DRAFT, PKG, today=date(2026, 12, 21))
    assert "intake.gate_blocker" in rules(r)
    assert r["gate_eligible"] is False


def test_preco_vencido_bloqueia_e_recente_nao():
    recente = lint_draft(DRAFT, PKG, today=date(2026, 12, 25))
    vencido = lint_draft(DRAFT, PKG, today=date(2027, 1, 15))
    assert "preco.vencido" not in rules(recente)
    assert "preco.vencido" in rules(vencido)


def test_url_fora_das_fontes_bloqueia():
    r = lint_draft(DRAFT + "\nVeja https://exemplo.com/oferta\n", PKG,
                   today=date(2026, 12, 21))
    assert "texto.referencias" in rules(r)


def test_review_sem_declaracao_documental_bloqueia():
    pkg = copy.deepcopy(PKG)
    pkg["genre"] = "review"
    r = lint_draft(DRAFT, pkg, today=date(2026, 12, 21))
    assert severities(r)["metodo.declaracao_ausente"] == "BLOCKER"
    ok = lint_draft(DRAFT + "\nEste produto não foi testado em mãos pela "
                    "ConexoTech; brilho medido por Canal X.\n", pkg,
                    today=date(2026, 12, 21))
    assert "metodo.declaracao_ausente" not in rules(ok)


def test_nota_divergente_bloqueia():
    r = lint_draft(DRAFT + "\nNota final: 9,2/10.\n", PKG,
                   today=date(2026, 12, 21), expected_score=7.9)
    assert severities(r)["nota.divergente"] == "BLOCKER"


def test_sem_capa_e_placeholder_avisam():
    pkg = copy.deepcopy(PKG)
    pkg["media"] = []
    r = lint_draft(DRAFT + "\n[LINK AFILIADO]\n", pkg, today=date(2026, 12, 21))
    assert severities(r)["midia.sem_capa"] == "WARN"
    assert severities(r)["estrutura.placeholder"] == "WARN"


def test_fontes_duplicadas_avisa_sem_bloquear():
    texto = DRAFT + "\n## Fontes\n\nmanual\n\n## Fontes e referencias\n\n[c1] [s1]\n"
    r = lint_draft(texto, PKG, today=date(2026, 12, 21))
    assert severities(r)["texto.fontes_duplicadas"] == "WARN"


def test_metodo_documental_nao_e_placeholder():
    ok = lint_draft(DRAFT + "\nMétodo documental; nenhum teste em mãos.\n",
                    PKG, today=date(2026, 12, 21))
    assert "estrutura.placeholder" not in rules(ok)
    ruim = lint_draft(DRAFT + "\nTODO: completar esta seção.\n",
                      PKG, today=date(2026, 12, 21))
    assert "estrutura.placeholder" in rules(ruim)


def test_limiar_em_tabela_sem_citacao_avisa():
    r = lint_draft(DRAFT + "\n| Baixa luz | pixel <1 µm | OIS |\n", PKG,
                   today=date(2026, 12, 21))
    assert "texto.limiar_sem_fonte" in rules(r)
    ok = lint_draft(DRAFT + "\n| Baixa luz | pixel <1 µm [c1] | OIS |\n",
                    PKG, today=date(2026, 12, 21))
    assert "texto.limiar_sem_fonte" not in rules(ok)


def test_render_markdown_legivel():
    md = render_markdown(lint_draft(DRAFT, PKG, today=date(2026, 12, 21)))
    assert "Publicacao autorizada: **nao**" in md
    assert "BLOCKER" in md


def test_contrato_de_forma_avisa_sem_bloquear():
    texto = ("# Metodo documental do celular\n\n## Um\n\nMetodo documental. [c1]\n\n"
             + "- item sem fonte\n" * 16)
    r = lint_draft(texto, PKG, today=date(2026, 12, 21))
    regras = rules(r)
    assert "estilo.titulo_com_metodo" in regras
    assert "estilo.metodologia" in regras
    assert "estilo.listas_demais" in regras
    assert all(f["severity"] == "WARN" for f in r["findings"]
               if f["rule_id"].startswith("estilo."))


def test_h2_sem_prosa_so_em_texto_longo():
    texto = "# Titulo longo o suficiente\n\n" + "".join(
        f"## Secao {i}\n\nTexto de prosa [c1].\n\n" for i in range(4)
    ) + "## Secao final\n\n- so lista\n"
    r = lint_draft(texto, PKG, today=date(2026, 12, 21))
    assert "estilo.h2_sem_prosa" in rules(r)
