#!/usr/bin/env python3
"""Gera um pacote SINTETICO apenas para testar o emissor em --dry-run.

NAO e o pacote Binance real. Nao contem fatos, precos, fontes reais nem
aprovacao. Serve somente para provar que o emissor valida e monta o envelope.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "mkt_flow_p0" / "editorial_core.lock.json").read_text())

CONTENT = (
    "<p>A conectar frotas em areas sem cobertura, a empresa apresentou uma "
    "solucao que combina redes moveis e satelites de orbita terrestre baixa.</p>"
    "<p>O servico inclui instalacao, gerenciamento e monitoramento 24 horas "
    "por dia, sete dias por semana, com suporte especializado em campo.</p>"
    "<p>Nao foram divulgadas velocidades de conexao, precos ou planos "
    "comerciais; a empresa informou que a disponibilidade depende da "
    "cobertura local.</p>"
    '<p>Leia tambem: <a href="https://conexotech.com.br/a/">a</a>, '
    '<a href="https://conexotech.com.br/b/">b</a> e '
    '<a href="https://conexotech.com.br/c/">c</a>.</p>'
)

CHECKS = ("facts", "contribution", "brazil", "genre", "clarity",
          "seo", "attribution", "rights", "disclosure", "presentation")
STEPS = ("research", "decision", "draft", "images", "review", "corrections")
SUBSTANTIVE = ("promise", "reader_outcome", "repetition", "terminology",
               "mechanism_context")
EXCERPT = "Nao foram divulgadas velocidades de conexao, precos ou planos"
EXCERPT2 = "O servico inclui instalacao, gerenciamento e monitoramento 24 horas"
EXCERPT3 = "A conectar frotas em areas sem cobertura"


def check(evidence=EXCERPT):
    return {"status": "PASS", "evidence": evidence}


def main() -> int:
    payload = {
        "article_id": "fixture-emissor-teste",
        "title": "Fixture sintetico do emissor",
        "content": CONTENT,
        "excerpt": "Fixture sintetico para teste do emissor, sem fatos reais.",
        "slug": "fixture-emissor-teste",
        "author": "Teste",
        "genre": "noticia",
        "durability": "news",
        "audience": "teste",
        "question": "O emissor monta o envelope?",
        "contribution": "Validacao tecnica do codigo.",
        "brazil_context": "contexto sintetico",
        "disclosure": "pacote sintetico, sem fatos",
        "directives": [
            {"path": n, "sha256": h} for n, h in LOCK["files"].items()
            if n in ("AGENTS.md", "docs/EDITORIAL_DNA_V1.md", "docs/EDITORIAL_WORKFLOW.md")
        ],
        "sources": [{
            "id": "src-1", "publisher": "Fixture", "checked_at": "2026-12-06",
            "kind": "secundaria", "url": "https://example.com/fixture",
        }],
        "claims": [{
            "id": "c1", "source_ids": ["src-1"], "statement": "Envelope montado",
            "evidence": EXCERPT, "status": "PASS", "essential": True,
        }],
        "gaps": [],
        "keyword_research": {
            "status": "PASS", "decision": "teste", "evidence": "fixture",
            "origin": "sintetico", "geo": "BR", "checked_at": "2026-12-06",
            "volume": None,
        },
        "editorial_decision": {"status": "DECIDED", "rationale": "teste do emissor"},
        "process_steps": {n: check() for n in STEPS},
        "images": [{
            "origin": "sintetico", "license": "fixture", "credit": "teste",
            "alt": "imagem sintetica",
            "visual_check": {"status": "PASS", "evidence": "fixture"},
        }],
        "substantive_review": {
            "schema_version": "editorial-substance/1",
            "content_sha256": hashlib.sha256(CONTENT.encode()).hexdigest(),
            "status": "PASS", "article_format": "noticia",
            "checks": {n: {"status": "PASS", "reason": "fixture", "excerpt": EXCERPT}
                       for n in SUBSTANTIVE},
            "related_articles": [{
                "url": u, "title": t, "relation": "fixture",
                "checked_at": "2026-12-06", "target_evidence": "fixture",
                "status": "PASS", "target_status": "published", "scope": "internal",
            } for u, t in (("https://conexotech.com.br/a/", "A"),
                           ("https://conexotech.com.br/b/", "B"),
                           ("https://conexotech.com.br/c/", "C"))],
        },
        "substantive_review_extra": {"article_format": "noticia"},
        "wordpress": {
            "post_id": 0, "author_id": 4, "featured_media": 9892,
            "categories": [10], "news_category_id": 10,
        },
    }
    # O validador exige substantive_review.article_format dentro do payload;
    # o campo acima ja possui. O espelho abaixo e apenas legibilidade.
    payload.pop("substantive_review_extra")

    version = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode()).hexdigest()
    checks = {n: check() for n in CHECKS}
    checks["presentation"] = {"status": "UNKNOWN", "evidence": "fixture"}
    pacote = {
        "schema_version": "editorial-workflow/2",
        "version_sha256": version,
        "stage": "review",
        "payload": payload,
        "reviews": [{
            "version_sha256": version,
            "mode": "separate_context",
            "reviewer": "fixture", "reference": "fixture",
            "checked_at": "2026-12-06", "checks": checks,
        }],
        "human_acceptance": {"status": "PENDING", "version_sha256": version},
    }
    saida = ROOT / "tools" / "fixture_emissor_teste.json"
    saida.write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    print(saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
