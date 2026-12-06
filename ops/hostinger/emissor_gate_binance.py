#!/usr/bin/env python3
"""Emissor autorizado — rascunho Binance somente pela rota canonica do Gate.

Uso (no Hostinger, com as credenciais no ambiente):
  python ops/hostinger/emissor_gate_binance.py \
      --core-root /caminho/conexo-os \
      --pacote /home/u401421381/.local/share/conexo-os/handoffs/binance-revisao-48f1ea5be313 \
      --actor-id ID_AUTORIZADO

Variaveis de ambiente obrigatorias (NUNCA no codigo, log ou chat):
  CONEXO_EDITORIAL_GATE_KEY   chave HMAC (32+ bytes)
  WP_USER                     conta de servico MKT-RSS
  WP_APP_PASSWORD             senha de aplicativo

Regras:
  - intent="stage" -> cria PRATELEIRA privada (draft), nunca publica.
  - Um unico POST. Timeout/incerteza -> conservar nonce e inspecionar remoto.
  - Nao reutilizar emissores antigos do plugin.
  - Nao alterar posts #9708 (iPhone) nem #9744 (Binance ja publicado).
  - Chave nunca entra no pacote, no log, no GitHub ou no chat.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import requests

SITE = "https://conexotech.com.br"
ENDPOINT = f"{SITE}/wp-json/conexo/v1/editorial/write"
SNAPSHOT = f"{SITE}/wp-json/conexo/v1/editorial/snapshot/{{post_id}}"

# Valores imutaveis da issue #121
EXPECTED_VERSION_SHA = "d2ccb99e2dbe0dbc999a4b8e1fdd49d089c9299c679f5cb6200edc5db6e00fd2"
EXPECTED_CONTENT_SHA = "1969799ce2c4a1b6ad629eec62c39095ac58418695bab2f3f53efefe57448b60"
EXPECTED_MEDIA_ID = 9892
PROTECTED_POSTS = (9708, 9744)


def abortar(motivo: str) -> None:
    print("BLOQUEADO: " + motivo, file=sys.stderr)
    raise SystemExit(2)


def carregar_nucleo(core_root: Path, lock_path: Path):
    """Carrega scripts/editorial_write.py somente se os hashes conferem."""
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if lock.get("schema") != "conexo-editorial-core-lock/1":
        abortar("schema do lock inesperado")
    for nome, esperado in lock["files"].items():
        caminho = (core_root / nome).resolve()
        if not caminho.is_relative_to(core_root.resolve()) or not caminho.is_file():
            abortar("nucleo ausente: " + nome)
        atual = hashlib.sha256(caminho.read_bytes()).hexdigest()
        if atual != esperado:
            abortar("nucleo alterado: " + nome)
    spec = importlib.util.spec_from_file_location(
        "_conexo_write_autorizado", core_root / "scripts" / "editorial_write.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo, lock


def carregar_pacote(caminho: Path) -> dict:
    if not caminho.is_file():
        abortar("pacote nao encontrado: " + str(caminho))
    pkg = json.loads(caminho.read_text(encoding="utf-8"))
    # prepare_write exige o pacote completo: schema_version, stage,
    # version_sha256 e payload. Nunca reduzir ao payload.
    if not isinstance(pkg, dict) or not isinstance(pkg.get("payload"), dict):
        abortar("pacote invalido: payload ausente")
    return pkg


def validar_pacote(pkg: dict, *, fixture_teste: bool = False) -> None:
    if pkg.get("schema_version") != "editorial-workflow/2":
        abortar("schema_version divergente")
    if pkg.get("stage") not in {"review", "presentation", "ready"}:
        abortar("stage nao permite escrita")
    if not fixture_teste and pkg.get("version_sha256") != EXPECTED_VERSION_SHA:
        abortar("version_sha256 diverge da versao aprovada")
    wp = pkg.get("payload", {}).get("wordpress", {})
    if not isinstance(wp, dict):
        abortar("mapeamento WordPress ausente")
    if wp.get("post_id") != 0:
        abortar("criacao so com post_id=0")
    if wp.get("featured_media") != EXPECTED_MEDIA_ID:
        abortar("midia 9892 nao vinculada")
    if not isinstance(wp.get("author_id"), int) or wp["author_id"] <= 0:
        abortar("autor invalido")
    cats = wp.get("categories")
    if not isinstance(cats, list) or not cats or any(type(c) is not int or c <= 0 for c in cats):
        abortar("categorias invalidas")


def main() -> int:
    ap = argparse.ArgumentParser(description="Emissor autorizado do Gate - Binance #121")
    ap.add_argument("--core-root", type=Path, required=True)
    ap.add_argument("--pacote", type=Path, required=True)
    ap.add_argument("--actor-id", type=int, required=True)
    ap.add_argument("--nonce", help="Retomada: nonce ja emitido; NAO refaz o POST")
    ap.add_argument("--dry-run", action="store_true", help="So monta o envelope; nao envia")
    ap.add_argument("--fixture-teste", action="store_true",
                    help="Aceita pacote sintetico; FORCA --dry-run; nunca envia POST")
    args = ap.parse_args()
    if args.fixture_teste and not args.dry_run:
        abortar("--fixture-teste exige --dry-run; nunca envia POST")
    if args.fixture_teste:
        print("AVISO: modo FIXTURE DE TESTE — pacote sintetico, nenhum POST sera enviado")

    chave = os.environ.get("CONEXO_EDITORIAL_GATE_KEY", "").strip().encode()
    if len(chave) < 32:
        abortar("CONEXO_EDITORIAL_GATE_KEY ausente ou curta")
    usuario = os.environ.get("WP_USER", "").strip()
    senha = os.environ.get("WP_APP_PASSWORD", "").strip()
    if not usuario or not senha:
        abortar("WP_USER / WP_APP_PASSWORD ausentes")
    if args.actor_id <= 0:
        abortar("actor_id invalido")

    lock_path = Path(__file__).resolve().parents[2] / "mkt_flow_p0" / "editorial_core.lock.json"
    nucleo, lock = carregar_nucleo(args.core_root, lock_path)
    print(f"OK: nucleo verificado ({lock.get('commit', 'sem commit')})")

    pkg = carregar_pacote(args.pacote)
    validar_pacote(pkg, fixture_teste=args.fixture_teste)
    if args.fixture_teste:
        print("OK: fixture sintetico validado (hash da issue dispensado apenas no teste)")
    else:
        print("OK: pacote imutavel validado (version_sha256 e midia 9892)")

    kwargs = dict(
        package=pkg, root=str(args.core_root.resolve()), intent="stage",
        actor_id=args.actor_id, key=chave, snapshot=None,
        publication_reference=None,
    )
    if args.nonce:
        kwargs["nonce"] = args.nonce
    envelope = nucleo.prepare_write(**kwargs)
    claim_bytes = base64.urlsafe_b64decode(envelope["receipt"] + "=" * (-len(envelope["receipt"]) % 4))
    claim = json.loads(claim_bytes)
    nonce = claim["nonce"]
    print(f"OK: envelope assinado (nonce {nonce}, intent {claim['intent']}, expira em 300s)")

    if args.dry_run:
        print("DRY-RUN: nenhum POST enviado; nonce preservado para retomada")
        return 0

    # Retomada: consultar operacao anterior antes de qualquer escrita.
    if args.nonce:
        consulta = requests.get(
            f"{SITE}/wp-json/conexo/v1/editorial/operation/{nonce}",
            auth=(usuario, senha), timeout=15, allow_redirects=False)
        if consulta.status_code == 200:
            print("RETOMADA: operacao ja existe; inspecionar readback manualmente")
            return 0
        if consulta.status_code not in (404,):
            abortar("consulta de operacao inconclusiva; nao repetir POST")

    # UM UNICO POST. Nunca repetir automaticamente em timeout/incerteza.
    resposta = requests.post(ENDPOINT, json=envelope, auth=(usuario, senha),
                             timeout=30, allow_redirects=False)
    if resposta.status_code not in (200, 201):
        print(f"FALHA: servidor recusou (HTTP {resposta.status_code}); "
              f"nonce {nonce} preservado. NAO repetir POST.", file=sys.stderr)
        return 1

    resultado = resposta.json()
    post_id = resultado.get("post_id")
    if type(post_id) is not int or post_id <= 0:
        abortar("post_id invalido no retorno")
    if post_id in PROTECTED_POSTS:
        abortar("post protegido alterado (" + str(post_id) + ")")

    # Readback integral
    leitura = requests.get(SNAPSHOT.format(post_id=post_id), auth=(usuario, senha),
                           timeout=15, allow_redirects=False)
    if leitura.status_code != 200:
        abortar("readback indisponivel; inspecionar manualmente")
    snap = leitura.json().get("snapshot", {})
    if snap.get("ID") != post_id or snap.get("post_status") != "draft":
        abortar("readback divergente: ID/status")
    if snap.get("meta_input", {}).get("_thumbnail_id") != EXPECTED_MEDIA_ID:
        abortar("readback divergente: featured_media")
    if snap.get("post_name") != claim["post"]["post_name"]:
        abortar("readback divergente: slug")

    print(json.dumps({
        "status": "RASCUNHO_CRIADO_PELO_GATE",
        "post_id": post_id,
        "status_wp": "draft",
        "featured_media": EXPECTED_MEDIA_ID,
        "version_sha256": claim["version_sha256"],
        "nonce": nonce,
        "publication_authorized": False,
        "revisao_factual": "PENDENTE",
        "posts_protegidos_inalterados": list(PROTECTED_POSTS),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
