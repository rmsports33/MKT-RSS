#!/usr/bin/env python3
"""Salva titulos de artigos sem procedencia MKT-RSS na fila de pautas.

Uso: python tools/salvar_titulos_reaproveitamento.py

Os textos foram removidos por nao apresentarem producer=mkt_rss,
origin.kind RSS_LIVE/QUEUED_RSS e content_sha256 vinculado (clausula petrea).
Aqui so os TITULOS voltam para a fila, como pautas de reaproveitamento.

Urls:
- Quando a fonte original e conhecida, usa a URL real citada no artigo.
- Quando nao ha URL, usa dominio reservado .invalid, explicitamente marcado
  como sintetico. Nao e fonte de apuracao e nao autoriza publicacao.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.fila_pautas import registrar  # noqa: E402

NOTA = ("Titulo recuperado de artigo sem procedencia MKT-RSS, removido por "
        "violacao da clausula petrea. Reaproveitamento editorial; fonte nao "
        "verificada. Publicacao exige reescrita pelo motor e aprovacao humana.")

PAUTAS = [
    {
        "titulo": ("Internet via satelite no Brasil: Hughes lanca FleetLink para "
                   "rivalizar com Starlink, e Vivo ja tem 10 milhoes conectados "
                   "pelo celular"),
        "link": ("https://canaltech.com.br/telecom/"
                 "starlink-ganha-rival-no-brasil-com-internet-que-funciona-ate-na-estrada/"),
        "fonte": "canaltech",
        "published": "2026-12-03T21:33:17+00:00",
    },
    {
        "titulo": "Anatel manda TIM desligar bloqueio de telemarketing; entenda o que muda",
        "link": "https://reaproveitamento.invalid/anatel-tim-antispam",
        "fonte": "reaproveitamento",
        "published": "2026-11-14",
    },
    {
        "titulo": "Melhor TV 65 polegadas em 2026: 13 modelos e como escolher sem erro",
        "link": "https://reaproveitamento.invalid/melhor-tv-65-2026",
        "fonte": "reaproveitamento",
        "published": "2026-11-17",
    },
    {
        "titulo": "Senado nao comprou iPhones: entenda o contrato de R$ 4,96 milhoes com a Claro",
        "link": "https://reaproveitamento.invalid/senado-claro-comodato",
        "fonte": "reaproveitamento",
        "published": "2026-11-15",
    },
]


def main() -> int:
    for item in PAUTAS:
        dados = {**item, "resumo": NOTA}
        status = registrar(dados)
        print(f"{status.get('motivo', 'novo')}: {item['titulo'][:70]} | id={status.get('id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
