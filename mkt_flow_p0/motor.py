"""Ponto único de acionamento do motor por qualquer modelo de IA.

Qualquer agente (ChatGPT, Claude, Gemini, OpenCode, modelo local) consegue
rodar um comando de terminal e ler JSON. Este módulo expõe um contrato
estável, sem duplicar a lógica dos fluxos:

  python -m mkt_flow_p0.motor descrever
      Devolve em JSON os gêneros, os contratos que valem, o modelo de
      artigos e os comandos disponíveis.

  python -m mkt_flow_p0.motor review --pauta PAUTA.json --saida DIR \
      (--gerar-redacao | --redacao REDACAO.json)
      Executa o fluxo de review (Fase 2) e imprime o resultado em JSON.

Nunca escreve no WordPress. O JSON de saída é o mesmo do fluxo chamado.
"""

import argparse
import json
import sys

SCHEMA = "conexo-motor-cli/1"
GENEROS = ("noticia", "guia", "analise", "comparativo", "review", "nota_breve")


def descrever():
    """Contrato legível por modelo: o que existe e o que vale."""
    return {
        "schema": SCHEMA,
        "generos": list(GENEROS),
        "comandos": {
            "descrever": "python -m mkt_flow_p0.motor descrever",
            "review": ("python -m mkt_flow_p0.motor review --pauta PAUTA.json "
                       "--saida DIR (--gerar-redacao | --redacao REDACAO.json)"),
            "rss": "python pipeline_rss.py --pauta-id ID | --fonte NOME --limit N",
            "top10": ("python research.py top10 [--segmento smartphones] "
                      "[--search-console-site https://conexotech.com.br/ --dias 28] [--trends]"),
        },
        "contratos": [
            "AGENTS.md",
            "docs/MODELO_ARTIGOS_CONEXOTECH_V1.md",
            "conexo-os/docs/CONTRATO_REVIEW_V1.md",
            "conexo-os/docs/EDITORIAL_QUALITY_CONTRACT.md",
        ],
        "regras": [
            "nada e publicado automaticamente",
            "fato sem fonte rastreavel nao entra",
            "especificacao so de fabricante; preco so datado",
            "nunca alegar teste proprio sem prova",
            "saida sempre PENDING_HUMAN_REVIEW",
        ],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mkt_flow_p0.motor", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("descrever", help="contrato em JSON")
    rv = sub.add_parser("review", help="fluxo de review da Fase 2")
    rv.add_argument("--pauta", required=True)
    rv.add_argument("--saida", required=True)
    rv.add_argument("--gerar-redacao", action="store_true")
    rv.add_argument("--redacao")
    args = ap.parse_args(argv)

    if args.cmd == "descrever":
        print(json.dumps(descrever(), ensure_ascii=False, indent=2))
        return 0

    if bool(args.gerar_redacao) == bool(args.redacao):
        print(json.dumps({"acao": "bloqueado",
                          "motivo": "informe --gerar-redacao ou --redacao"},
                         ensure_ascii=False))
        return 2
    from mkt_flow_p0.review_flow import _main_cli
    argv_fluxo = ["--pauta", args.pauta, "--output-dir", args.saida]
    argv_fluxo += ["--gerar-redacao"] if args.gerar_redacao else ["--redacao", args.redacao]
    return _main_cli(argv_fluxo)


if __name__ == "__main__":
    sys.exit(main())
