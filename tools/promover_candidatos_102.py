#!/usr/bin/env python3
"""Promove os 4 candidatos da issue #102 para a fila editorial.

Uso: python tools/promover_candidatos_102.py

Critério (docs/CURADORIA_ISSUE102_RADAR_20261206.md): somente produtos com
fonte primária identificada e evidência observada em 06/12/2026. Os 4 itens
marcados como "revisar" e o modelo distinto (TCL C6K 65) NAO entram.

Registra pautas DESCOBERTA. Nao cria artigo, nao chama IA, nao escreve no
WordPress, nao autoriza publicacao. Precos de vitrine nao sao copiados.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.fila_pautas import registrar  # noqa: E402

NOTA = ("Candidato da curadoria da issue #102 (06/12/2026). Fonte primaria "
        "identificada; exige captura integral com data antes de usar qualquer "
        "preco. Pauta para apuracao, nao artigo e nao aprovacao.")

CANDIDATOS = [
    {
        "titulo": ("Samsung Galaxy S26 FE: o que a edicao acessivel entrega e "
                   "como se compara ao S26"),
        "link": ("https://www.samsung.com/br/smartphones/galaxy-s/"
                 "galaxy-s26-fe-pistachio-256gb-sm-s741blgkzto"),
        "published": "2026-12-06",
    },
    {
        "titulo": ("Hisense QD6SF: a primeira TV com Fire TV embutido no "
                   "Brasil — Fire OS ou Google TV?"),
        "link": "https://www.hisense.com.br/tv/qd6sf",
        "published": "2026-12-06",
    },
    {
        "titulo": ("Samsung ViewFinity S7 32 polegadas 4K: o que muda na "
                   "produtividade e qual o preco certo"),
        "link": ("https://www.samsung.com/br/monitors/high-resolution/"
                 "viewfinity-s7-s70h-32-inch-4k-uhd-hdr10-ls32h700ealmzd"),
        "published": "2026-12-06",
    },
    {
        "titulo": ("Galaxy Tab S10 FE: substitui notebook para estudar?"),
        "link": "https://shop.samsung.com/br/galaxy-tab-s10-fe/p",
        "published": "2026-12-06",
    },
]


def main() -> int:
    for item in CANDIDATOS:
        dados = {**item, "fonte": "curadoria-102", "resumo": NOTA}
        status = registrar(dados)
        print(f"{status.get('motivo', 'novo')}: {item['titulo'][:68]} | id={status.get('id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
