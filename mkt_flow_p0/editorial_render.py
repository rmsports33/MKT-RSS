"""Renderizacao editorial deterministica: legenda, credito e referencias.

Fonte unica: o manifesto de midia e as sources[] do pacote
conexo-intake/1. Legenda, credito, alt e bloco de referencias sao
gerados, nunca digitados a mao, para nao divergirem do registro de
direitos. Padrao visual dos concorrentes (legenda descritiva curta +
credito entre parenteses), com credito sempre presente: a Lei
9.610/1998, art. 79, pede o nome do autor legivel mesmo quando o
banco dispensa atribuicao.
"""
from __future__ import annotations

import re


def credit_for(media: dict) -> str:
    """Credito canonico de um item de midia, a partir do manifesto."""
    kind = media.get("kind")
    status = media.get("rights_status")
    author = str(media.get("author") or "").strip()
    if status == "manufacturer_nominative":
        return f"Imagem: {author}/Divulgação"
    if kind == "ai_generated" or status == "generated_declared":
        return "Imagem gerada por IA (ilustrativa)"
    if kind in ("own_art", "own_diagram") or status == "own_work":
        return str(media.get("credit_line") or "Arte: ConexoTech").strip()
    # Banco licenciado e demais: autor sempre creditado.
    credit = str(media.get("credit_line") or "").strip()
    if credit:
        return credit
    return f"Foto: {author}" if author else "Foto: autor não informado"


def caption_for(media: dict, description: str | None = None) -> str:
    """Legenda = descricao curta + credito entre parenteses."""
    desc = (description or media.get("caption") or "").strip().rstrip(".")
    credit = credit_for(media)
    return f"{desc} ({credit})." if desc else f"({credit})."


def figure_markdown(media: dict, image_url: str,
                    description: str | None = None) -> str:
    """Figura Markdown com alt do manifesto e legenda gerada."""
    alt = str(media.get("alt_text") or "").strip()
    return (f"![{alt}]({image_url})\n"
            f"*{caption_for(media, description)}*")


def references_block(pkg: dict) -> str:
    """Bloco 'Fontes e referencias' gerado das sources[] do pacote."""
    lines = ["## Fontes e referências", ""]
    for i, s in enumerate(pkg.get("sources") or [], start=1):
        if not isinstance(s, dict):
            continue
        publisher = str(s.get("publisher") or "Fonte").strip()
        title = str(s.get("title") or "").strip()
        url = str(s.get("url") or "").strip()
        accessed = str(s.get("accessed_at") or "").strip()
        label = f"{publisher} — {title}" if title else publisher
        entry = f"{i}. [{label}]({url})" if url else f"{i}. {label}"
        if accessed:
            entry += f". Acesso em {accessed}."
        lines.append(entry)
    return "\n".join(lines) + "\n"


def ensure_references(markdown: str, pkg: dict) -> str:
    """Acrescenta o bloco de referencias se o rascunho ainda nao tem."""
    if re.search(r"^##\s+Fontes e refer", markdown, re.M | re.I):
        return markdown
    return markdown.rstrip() + "\n\n" + references_block(pkg)
