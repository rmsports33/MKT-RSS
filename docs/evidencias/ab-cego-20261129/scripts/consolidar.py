"""Consolida avaliações preenchidas. Não altera notas nem produz aprovação."""
import csv
import statistics
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent
PESOS = {"precisao_factual": .25, "completude_relevancia": .15,
         "seo_tecnico_editorial": .15, "aeo": .15, "geo": .15,
         "clareza_legibilidade": .10, "originalidade_utilidade": .05}

with open(BASE / "04_AVALIACOES_TEMPLATE.csv", encoding="utf-8") as f:
    linhas = list(csv.DictReader(f))
if not linhas or not linhas[0]["precisao_factual"]:
    raise SystemExit("AVALIACOES_NAO_PREENCHIDAS")

by_code = {}
for r in linhas:
    notas = {k: float(r[k]) for k in PESOS}
    geral = sum(notas[k] * PESOS[k] for k in PESOS)
    by_code.setdefault(r["codigo_cego"], []).append((r["avaliador"], notas, geral))

key = {}
for line in (BASE / "05_CHAVE_AB_SEPARADA.md").read_text(encoding="utf-8").splitlines():
    if line.startswith("| ART-"):
        c, p, g = [x.strip() for x in line.strip("|").split("|")]
        key[c] = (p, g)

por_pauta = {}
for codigo, avals in by_code.items():
    pauta, grupo = key[codigo]
    medias = {k: statistics.mean(a[1][k] for a in avals) for k in PESOS}
    geral = statistics.mean(a[2] for a in avals)
    por_pauta.setdefault(pauta, {})[grupo] = (geral, medias)

print("PAUTA | A | B | DIFERENCA_B_A | FATORIAL_REGRESSAO")
for pauta, v in sorted(por_pauta.items()):
    a, b = v.get("A", (0, {}))[0], v.get("B", (0, {}))[0]
    reg = v.get("B", (0, {}))[1].get("precisao_factual", 0) < v.get("A", (0, {}))[1].get("precisao_factual", 0)
    print(f"{pauta} | {a:.2f} | {b:.2f} | {b-a:+.2f} | {'SIM' if reg else 'NAO'}")
