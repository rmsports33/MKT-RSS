#!/usr/bin/env python3
"""Configura as credenciais Shopee de forma duradoura no executor privado.

Uso (uma vez, no terminal SSH da Hostinger):
  python tools/configurar_credenciais_shopee.py

Pede App ID e senha sem eco, grava em ~/.local/share/mkt-rss/shopee.json
com permissao 600 (pasta 700), faz readback sem mostrar valores e sai.

Nao usa rede, nao escreve no repositorio, nao cria cron, nao aciona Actions.
"""
from __future__ import print_function

import argparse
import getpass
import json
import os
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.shopee_credentials import PADRAO, carregar  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Credenciais Shopee duraveis")
    ap.add_argument("--arquivo", type=Path, default=PADRAO,
                    help="caminho privado (fora do Git e do public_html)")
    args = ap.parse_args(argv)

    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        print("BLOQUEADO: requer terminal interativo; nao cole segredos em pipelines")
        return 2

    caminho = args.arquivo.expanduser()
    if ".git" in caminho.parts or "public_html" in caminho.parts:
        print("BLOQUEADO: caminho dentro do repositorio ou area publica")
        return 2

    app_id = getpass.getpass("App ID Shopee (nao aparece no terminal): ").strip()
    chave = getpass.getpass("Senha API Shopee (nao aparece no terminal): ").strip()
    if not app_id.isdecimal() or not chave:
        print("BLOQUEADO: App ID deve ser numerico e a senha nao pode ser vazia")
        return 2

    pasta = caminho.parent
    umask_antigo = os.umask(0o077)
    try:
        pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(str(pasta), 0o700)
        fd = os.open(str(caminho), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
            json.dump({"partner_id": app_id, "partner_key": chave}, arquivo)
            arquivo.write("\n")
    except OSError as exc:
        print("BLOQUEADO: falha ao gravar arquivo privado (", type(exc).__name__, ")")
        return 3
    finally:
        os.umask(umask_antigo)

    if os.name == "posix":
        modo = caminho.stat().st_mode
        if modo & (stat.S_IRWXG | stat.S_IRWXO):
            print("BLOQUEADO: permissao do arquivo ampla demais")
            return 3

    lido = carregar()
    del app_id, chave
    if lido is None:
        print("BLOQUEADO: readback falhou; arquivo nao homologado")
        return 4

    print(json.dumps({
        "status": "CREDENCIAIS_CONFIGURADAS",
        "caminho": str(caminho),
        "permissao_posix": oct(caminho.stat().st_mode & 0o777) if os.name == "posix" else None,
        "readback": "OK",
        "valores_exibidos": False,
        "rede_acessada": False,
        "escrita_no_repositorio": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
