"""Checklist de release do Gate: 4 itens, sem assinar e sem publicar.

3 itens objetivos (SEO, legenda/crédito, origem/licença) + aceite humano
verificado por hash da versão. Este modulo NAO cria aceite: so valida o
registro que o humano fornecer. Publicacao continua fora daqui.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path

import requests

CHECKS = ("seo", "imagem_legenda", "imagem_origem", "aceite_humano")
_FONTES = re.compile(
    r"https://(?:commons\.wikimedia\.org/wiki/File:|unsplash\.com/photos/|"
    r"www\.pexels\.com/photo/|pixabay\.com/)", re.I)
_LICENCAS = re.compile(
    r"(?:creativecommons\.org/licenses/|creativecommons\.org/publicdomain/|"
    r"unsplash\.com/license|pexels\.com/license|pixabay\.com/service/license-summary/)",
    re.I)
_CREDITO = re.compile(r"(?:autor|foto|credit|cr[eé]dito|arte)", re.I)
_PROPRIO_MARCA = re.compile(r"(?:obra pr[oó]pria|own[_ -]?work)", re.I)
_PROPRIO_AUTOR = re.compile(r"ConexoTech", re.I)
_ARTE = re.compile(r"(?:arte|imagem|ilustra[cç][aã]o|foto|design)", re.I)
_FABRICANTE = re.compile(
    r"https://(?:www\.)?samsung\.com/br/monitors/[^\s]*ls\d{2}", re.I)
_NOMINATIVO = re.compile(r"uso editorial nominativo", re.I)


def verificar_aceite(aceite, fingerprint: str) -> tuple:
    """Aceite humano declarado e vinculado a versao exata. Nunca inventa."""
    if not isinstance(aceite, dict):
        return False, "aceite humano ausente"
    if aceite.get("schema") != "conexo-release-acceptance/1":
        return False, "schema de aceite invalido"
    if aceite.get("version_sha256") != fingerprint:
        return False, "aceite de outra versao"
    for campo in ("actor", "accepted_at", "reference"):
        if not isinstance(aceite.get(campo), str) or not aceite[campo].strip():
            return False, f"aceite sem {campo}"
    return True, "aceite humano vinculado a versao"


def _origem(capa: dict) -> dict:
    legenda = str((capa.get("caption") or {}).get("raw")
                  if isinstance(capa.get("caption"), dict) else capa.get("caption") or "")
    descricao = str((capa.get("description") or {}).get("raw")
                    if isinstance(capa.get("description"), dict)
                    else capa.get("description") or "")
    junto = legenda + " " + descricao
    documentado = bool(_FONTES.search(descricao) and _LICENCAS.search(descricao)
                       and _CREDITO.search(junto))
    proprio = bool(_PROPRIO_MARCA.search(junto) and _PROPRIO_AUTOR.search(junto)
                   and _ARTE.search(junto))
    fabricante = bool(_FABRICANTE.search(descricao)
                      and _NOMINATIVO.search(descricao)
                      and _CREDITO.search(junto))
    return {"documentado": documentado,
            "obra_propria_declarada": proprio,
            "fabricante_nominativo": fabricante,
            "gate_aceita": documentado or fabricante or proprio}


def avaliar_release(post: dict, capa: dict, aceite, fingerprint: str) -> dict:
    """Cruza os 4 itens do Gate. Nao assina, nao publica, nao autoriza."""
    excerpt = str((post.get("excerpt") or {}).get("raw")
                  if isinstance(post.get("excerpt"), dict)
                  else post.get("excerpt") or "")
    legenda = str((capa.get("caption") or {}).get("raw")
                  if isinstance(capa.get("caption"), dict) else capa.get("caption") or "")
    origem = _origem(capa)
    aceite_ok, aceite_motivo = verificar_aceite(aceite, fingerprint)
    itens = {
        "seo": {"ok": len(excerpt) >= 60, "detalhe": f"excerpt {len(excerpt)} chars"},
        "imagem_legenda": {"ok": len(legenda) >= 12,
                           "detalhe": f"legenda {len(legenda)} chars"},
        "imagem_origem": {"ok": origem["gate_aceita"],
                          "detalhe": origem,
                          "aviso": ("arte propria declarada, mas falta credito "
                                    "ou autor no texto" if origem["obra_propria_declarada"]
                                    and not origem["gate_aceita"] else "")},
        "aceite_humano": {"ok": aceite_ok, "detalhe": aceite_motivo},
    }
    return {
        "schema": "conexo-release-review/1",
        "fingerprint": fingerprint,
        "itens": itens,
        "passou": sum(1 for i in itens.values() if i["ok"]),
        "total": len(itens),
        "pronto_para_publicar": all(i["ok"] for i in itens.values()),
        "publication_authorized": False,
        "read_only": True,
    }


def coletar_snapshot(post_id: int, media_id: int, wp_url: str, wp_user: str,
                     wp_password: str, timeout: int = 30,
                     http=requests) -> tuple:
    """Le post e capa do WordPress (somente GET)."""
    base = (wp_url or "").rstrip("/")
    if not base or not wp_user or not wp_password:
        raise ValueError("credenciais WordPress ausentes")
    token = base64.b64encode(f"{wp_user}:{wp_password}".encode()).decode()
    cab = {"Authorization": f"Basic {token}", "User-Agent": "MKT-RSS/1.0"}
    post = http.get(f"{base}/wp-json/wp/v2/posts/{int(post_id)}",
                    params={"context": "edit"}, headers=cab,
                    timeout=timeout, allow_redirects=False)
    capa = http.get(f"{base}/wp-json/wp/v2/media/{int(media_id)}",
                    params={"context": "edit"}, headers=cab,
                    timeout=timeout, allow_redirects=False)
    if post.status_code != 200 or capa.status_code != 200:
        raise ValueError("snapshot indisponivel no WordPress")
    return post.json(), capa.json()


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Checklist de release do Gate (leitura).")
    ap.add_argument("--post-id", type=int, required=True)
    ap.add_argument("--media-id", type=int, required=True)
    ap.add_argument("--fingerprint", required=True)
    ap.add_argument("--aceite", help="JSON do aceite humano")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        post, capa = coletar_snapshot(
            args.post_id, args.media_id, os.getenv("WP_URL", ""),
            os.getenv("WP_USER", ""), os.getenv("WP_APP_PASSWORD", ""))
        aceite = (json.loads(Path(args.aceite).read_text(encoding="utf-8"))
                  if args.aceite else None)
        relatorio = avaliar_release(post, capa, aceite, args.fingerprint)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1
    texto = json.dumps(relatorio, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(texto + "\n", encoding="utf-8")
    print(texto)
    return 0 if relatorio["pronto_para_publicar"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
