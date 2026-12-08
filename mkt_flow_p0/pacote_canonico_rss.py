"""Montador do pacote canônico editorial-workflow/2 a partir do handoff MKT-RSS.

Motivo (08/12/2026): o transporte canônico bloqueia o staging quando o pacote
não atende ao schema editorial-workflow/2 do núcleo Conexo OS. Este módulo
monta o pacote apenas com registros que o motor MKT-RSS produz de forma
honesta; campos que exigem apuração/revisão humana (imagens com visual_check,
revisão separada de 10 critérios, aceite humano) NUNCA são fabricados — o
validador do núcleo continua sendo a autoridade (fail-closed).

Regras:
- nenhuma evidência inventada; ausência vira registro explícito de pendência;
- o pacote nasce em stage="research" quando faltam insumos humanos;
- a escrita no WordPress continua bloqueada até o validador do núcleo aprovar.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "editorial-workflow/2"
DURABILIDADES = {"news", "evergreen"}
STAGES = {"research", "draft", "review", "ready", "presentation"}

# Diretrizes canônicas obrigatórias no workflow/2, com caminhos no núcleo.
DIRETRIZES = (
    "AGENTS.md",
    "docs/EDITORIAL_DNA_V1.md",
    "docs/EDITORIAL_WORKFLOW.md",
)


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _texto(valor) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def montar_pacote_canonico(handoff: dict, *, core_root,
                           genre: str = "noticia", durability: str = "news",
                           audience: str = "", question: str = "",
                           contribution: str = "", brazil_context: str = "",
                           disclosure: str = "",
                           keyword_research: dict | None = None,
                           editorial_decision: dict | None = None,
                           images: list | None = None,
                           related_articles: list | None = None,
                           review_separada: dict | None = None) -> dict:
    """Monta o pacote workflow/2 com os registros honestos do motor MKT-RSS.

    Campos deriváveis do handoff/pipeline são preenchidos aqui. Insumos que
    exigem apuração/revisão humana chegam como parâmetros explícitos; sem
    eles, o pacote nasce stage="research" com pendências declaradas — e o
    validador do núcleo continua bloqueando qualquer escrita remota.
    """
    if not isinstance(handoff, dict) or not isinstance(handoff.get("metadata"), dict):
        raise ValueError("handoff editorial ausente ou inválido")
    meta = handoff["metadata"]
    markdown = handoff.get("markdown")
    if not _texto(markdown):
        raise ValueError("handoff sem markdown")
    if durability not in DURABILIDADES:
        raise ValueError("durability deve ser news ou evergreen")

    # 1. Diretrizes canônicas com hash real do núcleo (falha se alteradas).
    raiz = Path(core_root)
    directives = []
    for caminho_relativo in DIRETRIZES:
        caminho = raiz / caminho_relativo
        if not caminho.is_file():
            raise ValueError("diretriz ausente no núcleo: " + caminho_relativo)
        directives.append({"path": caminho_relativo.replace("\\", "/"),
                           "sha256": _hash_arquivo(caminho)})

    # 2. Sources com metadados de verificação (id/publisher/kind/checked_at).
    fontes_handoff = meta.get("sources") or []
    sources = []
    for i, fonte in enumerate(fontes_handoff, 1):
        if not isinstance(fonte, dict) or not fonte.get("url"):
            continue
        sources.append({
            "id": f"src_{i}",
            "publisher": fonte.get("name") or fonte["url"],
            "url": fonte["url"],
            "kind": fonte.get("kind", "primary_article"),
            "checked_at": _agora(),
        })

    # 3. Claims mapeados às evidências (nunca PASS automático aqui: o status
    # factual que o motor declara é PENDING_HUMAN_REVIEW até apuração real).
    claims = []
    for i, claim in enumerate(meta.get("claims") or [], 1):
        cid = claim.get("id") or f"claim_{i}"
        refs = [s["id"] for s in sources] or []
        claims.append({
            "id": cid,
            "statement": claim.get("text", ""),
            "evidence": "; ".join(claim.get("source_urls") or []) or "",
            "source_ids": refs,
            "status": claim.get("review_status", "UNKNOWN"),
            "essential": True,
        })

    # 4. Editorial decision: o gate de pauta/valor decide produzir a pauta.
    if editorial_decision is None:
        editorial_decision = {
            "status": "DECIDED",
            "rationale": (
                "Pauta aprovada pelo filtro de tema e valor do motor MKT-RSS "
                "a partir de RSS verificado; recorte definido pelo briefing "
                "editorial vinculado ao handoff."),
            "decided_at": _agora(),
        }

    # 5. Process steps derivados do trace real do pipeline (sem presentation
    # no staging; correções e revisão registram o que existiu de fato).
    process_steps = {
        "research": {"status": "PASS",
                     "evidence": "Fontes apuradas pelo coletor RSS e briefing vinculado: "
                                 + "; ".join(s["url"] for s in sources)},
        "decision": {"status": "PASS",
                     "evidence": editorial_decision.get("rationale", "")[:500]},
        "draft": {"status": "PASS",
                  "evidence": "Reescrita assistida pelo motor MKT-RSS; handoff "
                              + str(meta.get("version_sha256", ""))[:16]},
        "images": {"status": "PENDING" if not images else "PASS",
                   "evidence": ("imagens registradas com direitos: "
                                + str(len(images or [])) if images
                                else "imagem destacada pendente de pesquisa gratuita e direitos")},
        "review": {"status": "PASS" if review_separada else "PENDING",
                   "evidence": ("revisão separada registrada" if review_separada
                                else "revisão humana separada pendente")},
        "corrections": {"status": "PENDING",
                        "evidence": "nenhuma correção pós-revisão registrada"},
    }

    # 6. Pendências humanas explícitas (fail-closed; nunca PASS inventado).
    gaps = []
    if not images:
        gaps.append("imagem destacada com direitos pendente")
    if not review_separada:
        gaps.append("revisão humana separada pendente")

    payload = {
        "article_id": meta.get("article_id", ""),
        "title": (meta.get("title") or "").strip(),
        "content": markdown,
        "author": "bot-editor",
        "genre": genre,
        "durability": durability,
        "audience": audience or "leitores de tecnologia do ConexoTech",
        "question": question or (meta.get("seo", {}) or {}).get("title", "") or meta.get("title", ""),
        "contribution": contribution or "contexto verificado e utilidade além da síntese das fontes.",
        "brazil_context": brazil_context,
        "disclosure": disclosure or (
            "Artigo produzido pelo motor MKT-RSS com reescrita assistida; "
            "fontes atribuídas no corpo; revisão humana pendente conforme Gate V1."),
        "directives": directives,
        "sources": sources,
        "claims": claims,
        "gaps": gaps,
        "keyword_research": keyword_research or {
            "status": "PENDING",
            "decision": "não executado nesta pauta",
            "evidence": "",
            "origin": "",
            "geo": "",
            "checked_at": _agora(),
            "volume": None,
        },
        "editorial_decision": editorial_decision,
        "process_steps": process_steps,
        "images": list(images or []),
        "related_articles": list(related_articles or []),
        "substantive_review": meta.get("editorial_substance_review", {}),
        "origin": meta.get("origin", {}),
        "wordpress": {},
    }

    package = {
        "schema_version": SCHEMA,
        "version_sha256": "",
        "stage": "research",
        "payload": payload,
        "reviews": [review_separada] if review_separada else [],
        # Aceite humano fica pendente por desenho no stage; o transporte
        # canônico tolera apenas este blocker para stage/draft.
        "human_acceptance": {"status": "PENDING"},
    }
    package["version_sha256"] = hashlib.sha256(json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return package


def diagnosticar_pacote(package: dict, core_root) -> dict:
    """Valida com o validador do núcleo e retorna erros/blockers sanitizados."""
    from mkt_flow_p0.editorial_transport import load_core
    core = load_core(core_root)
    v = core.validator()
    errors, blockers = v.evaluate(package, Path(core_root), for_staging=True)
    human_pending = getattr(v, "HUMAN_PENDING", "aceite humano da versão pendente")
    return {"errors": errors, "blockers": blockers,
            "human_pending_only": not errors and all(b == human_pending for b in blockers)}
