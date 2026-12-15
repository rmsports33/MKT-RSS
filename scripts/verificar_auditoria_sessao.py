#!/usr/bin/env python3
"""Verifica a cadeia de auditoria gerada pelo plugin .opencode/plugins/conexo-audit.

Lê os JSONL de output/audit, recomputa o hash encadeado de cada registro e
resume o que foi observado (ferramentas, categorias, marcadores cxeg-package).

Não aprova artigo, não substitui o Gate nem o manifesto de versão: apenas
prova se o arquivo de auditoria está íntegro e o que ele contém.

Uso:
    python scripts/verificar_auditoria_sessao.py
    python scripts/verificar_auditoria_sessao.py --dir output/audit
    python scripts/verificar_auditoria_sessao.py --session ses_abc --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "conexo-audit/1"
GENESIS = "GENESIS"


def canonical(value) -> str:
    """Mesma serialização do canonical() do audit_core.mjs."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def chain_hash(registro: dict) -> str:
    sem_chain = {k: v for k, v in registro.items() if k != "chain"}
    return hashlib.sha256(canonical(sem_chain).encode("utf-8")).hexdigest()


def verificar_arquivo(caminho: Path) -> dict:
    """Valida a cadeia de um arquivo e devolve relatório + registros."""
    erros: list[str] = []
    registros: list[dict] = []
    prev, seq = GENESIS, 0
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    for numero, linha in enumerate(texto.splitlines(), 1):
        if not linha.strip():
            continue
        try:
            registro = json.loads(linha)
        except json.JSONDecodeError:
            erros.append(f"linha {numero}: json_invalido")
            continue
        if not isinstance(registro, dict):
            erros.append(f"linha {numero}: registro_invalido")
            continue
        if registro.get("schema") != SCHEMA:
            erros.append(f"linha {numero}: schema_invalido")
        if registro.get("seq") != seq + 1:
            erros.append(f"linha {numero}: sequencia_quebrada")
        if registro.get("prev_chain") != prev:
            erros.append(f"linha {numero}: elo_quebrado")
        try:
            esperado = chain_hash(registro)
        except (TypeError, ValueError):
            esperado = None
            erros.append(f"linha {numero}: registro_nao_canonico")
        if registro.get("chain") != esperado:
            erros.append(f"linha {numero}: hash_divergente")
        prev = registro.get("chain")
        seq = registro.get("seq")
        registros.append(registro)
    return {
        "arquivo": str(caminho),
        "ok": not erros,
        "total": len(registros),
        "erros": erros,
        "registros": registros,
    }


def resumir(registros: list[dict]) -> dict:
    tipos = Counter()
    ferramentas = Counter()
    categorias = Counter()
    sessoes = Counter()
    marcas = {"conferem": 0, "divergentes": 0, "invalidas": 0}
    for registro in registros:
        tipos[str(registro.get("kind"))] += 1
        sessoes[str(registro.get("session_id"))] += 1
        dados = registro.get("data") or {}
        if registro.get("kind") == "tool":
            ferramentas[str(dados.get("tool"))] += 1
            categorias[str(dados.get("category"))] += 1
            for marca in dados.get("package_markers") or []:
                if marca.get("erro"):
                    marcas["invalidas"] += 1
                elif marca.get("confere"):
                    marcas["conferem"] += 1
                else:
                    marcas["divergentes"] += 1
    return {
        "tipos": dict(tipos),
        "sessoes": dict(sessoes),
        "ferramentas": dict(ferramentas),
        "categorias": dict(categorias),
        "marcas_cxeg": marcas,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifica a auditoria encadeada do OpenCode.")
    parser.add_argument("--dir", default="output/audit", help="diretório da auditoria (padrão: output/audit)")
    parser.add_argument("--session", default=None, help="filtra arquivos por id/traço de sessão")
    parser.add_argument("--json", action="store_true", help="imprime relatório em JSON")
    parser.add_argument("--quiet", action="store_true", help="só o código de saída")
    args = parser.parse_args(argv)

    raiz = Path(args.dir)
    if not raiz.is_dir():
        if not args.quiet:
            print(f"sem auditoria em {raiz}", file=sys.stderr)
        return 2

    arquivos = sorted(raiz.glob("*.jsonl"))
    if args.session:
        filtro = args.session.replace("\\", "/").split("/")[-1]
        arquivos = [a for a in arquivos if filtro in a.name]
    if not arquivos:
        if not args.quiet:
            print(f"nenhum arquivo .jsonl em {raiz}", file=sys.stderr)
        return 2

    relatorios = [verificar_arquivo(a) for a in arquivos]
    todos = [r for rel in relatorios for r in rel["registros"]]
    relatorio = {
        "ok": all(rel["ok"] for rel in relatorios),
        "arquivos": len(relatorios),
        "registros": len(todos),
        "resumo": resumir(todos),
        "detalhes": [
            {"arquivo": rel["arquivo"], "ok": rel["ok"], "total": rel["total"], "erros": rel["erros"]}
            for rel in relatorios
        ],
    }

    if args.json:
        print(json.dumps(relatorio, ensure_ascii=False, indent=2))
    elif not args.quiet:
        estado = "OK" if relatorio["ok"] else "FALHA"
        print(f"auditoria: {estado} ({relatorio['arquivos']} arquivo(s), {relatorio['registros']} registro(s))")
        resumo = relatorio["resumo"]
        if resumo["categorias"]:
            print("categorias:", ", ".join(f"{k}={v}" for k, v in sorted(resumo["categorias"].items())))
        marcas = resumo["marcas_cxeg"]
        print(f"marcadores cxeg: conferem={marcas['conferem']} divergentes={marcas['divergentes']} invalidos={marcas['invalidas']}")
        for detalhe in relatorio["detalhes"]:
            if detalhe["erros"]:
                print(f"\n{detalhe['arquivo']}:")
                for erro in detalhe["erros"]:
                    print("  -", erro)

    return 0 if relatorio["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
