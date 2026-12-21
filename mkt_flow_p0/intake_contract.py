"""Contrato de entrada multi-IA `conexo-intake/1` — validação fail-closed.

Qualquer IA (Muse, ChatGPT, OpenCode) ou humano entrega um pacote neste
formato; o MKT-RSS valida, gera/revisa com o provedor escolhido e para em
PENDING_HUMAN_REVIEW. Não existe caminho de publicação neste contrato:
publicar é só pelo Gate humano.

Sem dependência externa: o schema JSON em schemas/conexo-intake-1.schema.json
é o contrato declarativo; este módulo impõe as mesmas regras em Python puro,
incluindo referências cruzadas (claim -> fonte) que JSON Schema não expressa.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

SCHEMA_ID = "conexo-intake/1"
ORIGIN_KINDS = frozenset(
    {"RSS_LIVE", "QUEUED_RSS", "ORIGINAL_TOPIC", "PRODUCT_DATA", "EXTERNAL_RESEARCH"}
)
GENRES = frozenset({"noticia", "evergreen_guia", "review", "comparativo", "social"})
AGENTS = frozenset({"muse", "chatgpt", "opencode", "humano", "mkt_rss"})
EVIDENCE_TYPES = frozenset(
    {"official_spec", "lab_test", "independent_review", "calculation", "editorial_synthesis"}
)
MEDIA_KINDS = frozenset({"own_art", "own_diagram", "stock_photo", "manufacturer_photo"})
RIGHTS_STATUSES = frozenset({"own_work", "verified", "candidate_unverified", "rejected"})
PROVIDERS = frozenset({"groq", "openrouter", "deepseek", "openai"})
REQUIRED_FIELDS = frozenset(
    {
        "schema", "idempotency_key", "origin_kind", "genre", "submitted_by",
        "topic", "brief", "claims", "sources", "media", "gate_requirements",
    }
)
OPTIONAL_FIELDS = frozenset(
    {"draft_markdown", "price_evidence", "video_review", "requested_provider"}
)
_CLAIM_ID = re.compile(r"^c[0-9]+$")
_SOURCE_ID = re.compile(r"^s[0-9]+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class IntakeError(ValueError):
    """Pacote rejeitado (fail-closed), com todos os motivos encontrados."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def _https_url(value) -> bool:
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    try:
        u = urlsplit(value)
    except ValueError:
        return False
    return (
        u.scheme == "https"
        and bool(u.hostname)
        and "." in u.hostname
        and not u.username
        and not u.password
        and u.port in (None, 443)
        and not u.fragment
    )


def _text(value, minimum) -> bool:
    return isinstance(value, str) and len(value.strip()) >= minimum


def validate_intake(pkg) -> dict:
    """Valida o pacote; devolve resumo com bloqueadores do Gate.

    Levanta IntakeError com todos os motivos quando o pacote é rejeitado.
    Mídia candidata não rejeita a estrutura: vira bloqueador do Gate.
    """
    errors: list[str] = []
    blockers: list[str] = []
    if not isinstance(pkg, dict):
        raise IntakeError(["pacote nao e um objeto JSON"])

    unknown = set(pkg) - REQUIRED_FIELDS - OPTIONAL_FIELDS
    if unknown:
        errors.append(f"campos desconhecidos: {sorted(unknown)}")
    missing = REQUIRED_FIELDS - set(pkg)
    if missing:
        errors.append(f"campos obrigatorios ausentes: {sorted(missing)}")
    if pkg.get("schema") != SCHEMA_ID:
        errors.append(f"schema deve ser {SCHEMA_ID}")
    if not _text(pkg.get("idempotency_key"), 8):
        errors.append("idempotency_key ausente ou curta")
    if pkg.get("origin_kind") not in ORIGIN_KINDS:
        errors.append("origin_kind invalido")
    genre = pkg.get("genre")
    if genre not in GENRES:
        errors.append("genre invalido")
    if not _text(pkg.get("topic"), 10):
        errors.append("topic ausente ou curto")

    submitted = pkg.get("submitted_by")
    if not isinstance(submitted, dict) or submitted.get("agent") not in AGENTS:
        errors.append("submitted_by.agent invalido")

    brief = pkg.get("brief")
    if not isinstance(brief, dict):
        errors.append("brief ausente")
    else:
        if not _text(brief.get("angle"), 20):
            errors.append("brief.angle ausente ou curto")
        if not _text(brief.get("audience"), 5):
            errors.append("brief.audience ausente ou curto")
        structure = brief.get("structure")
        if not isinstance(structure, list) or not structure:
            errors.append("brief.structure vazia")

    gate = pkg.get("gate_requirements")
    if not isinstance(gate, dict):
        errors.append("gate_requirements ausente")
    else:
        if gate.get("human_gate_required") is not True:
            errors.append("human_gate_required deve ser true")
        if gate.get("publish_directly") is not False:
            errors.append("publish_directly deve ser false: nao existe publicar pelo intake")
        pending = gate.get("pending_items") or []
        if isinstance(pending, list):
            blockers.extend(str(item) for item in pending)

    # Fontes
    sources = pkg.get("sources")
    source_ids: list[str] = []
    if not isinstance(sources, list) or not sources:
        errors.append("sources vazia")
        sources = []
    for source in sources:
        if not isinstance(source, dict):
            errors.append("fonte invalida")
            continue
        sid = source.get("id")
        if not isinstance(sid, str) or not _SOURCE_ID.match(sid):
            errors.append(f"fonte com id invalido: {sid!r}")
            continue
        source_ids.append(sid)
        if not _https_url(source.get("url")):
            errors.append(f"fonte {sid}: url deve ser HTTPS completa")
        if not _text(source.get("publisher"), 2):
            errors.append(f"fonte {sid}: publisher ausente")
        accessed = source.get("accessed_at")
        if not isinstance(accessed, str) or not _DATE.match(accessed):
            errors.append(f"fonte {sid}: accessed_at deve ser YYYY-MM-DD")
    if len(source_ids) != len(set(source_ids)):
        errors.append("fontes: ids duplicados")

    # Claims: sem fonte, sem afirmacao
    claims = pkg.get("claims")
    if not isinstance(claims, list) or not claims:
        errors.append("claims vazia")
        claims = []
    used: set[str] = set()
    claim_ids: list[str] = []
    for claim in claims:
        if not isinstance(claim, dict):
            errors.append("claim invalida")
            continue
        cid = claim.get("id")
        if not isinstance(cid, str) or not _CLAIM_ID.match(cid):
            errors.append(f"claim com id invalido: {cid!r}")
            continue
        claim_ids.append(cid)
        if not _text(claim.get("text"), 20):
            errors.append(f"claim {cid}: texto ausente ou curto")
        if claim.get("evidence_type") not in EVIDENCE_TYPES:
            errors.append(f"claim {cid}: evidence_type invalido")
        refs = claim.get("source_ids")
        if not isinstance(refs, list) or not refs:
            errors.append(f"claim {cid}: sem fonte, sem afirmacao")
            continue
        for sid in refs:
            used.add(sid)
            if sid not in source_ids:
                errors.append(f"claim {cid}: fonte inexistente {sid}")
    if len(claim_ids) != len(set(claim_ids)):
        errors.append("claims: ids duplicados")
    for sid in source_ids:
        if sid not in used:
            errors.append(f"fonte {sid}: declarada mas nao usada por nenhuma claim")

    # Midia: direitos verificados ou bloqueador/rejeicao
    media = pkg.get("media")
    if not isinstance(media, list):
        errors.append("media deve ser lista")
        media = []
    for item in media:
        if not isinstance(item, dict):
            errors.append("midia invalida")
            continue
        slot = item.get("slot") or "?"
        if item.get("kind") not in MEDIA_KINDS:
            errors.append(f"midia '{slot}': kind invalido")
        status = item.get("rights_status")
        if status not in RIGHTS_STATUSES:
            errors.append(f"midia '{slot}': rights_status invalido")
            continue
        if status == "rejected":
            errors.append(f"midia '{slot}': rejeitada nao pode ir no pacote")
        if status == "candidate_unverified":
            blockers.append(f"midia '{slot}': licenca ainda nao verificada na pagina")
        if item.get("kind") == "manufacturer_photo" and status not in ("verified", "rejected"):
            errors.append(
                f"midia '{slot}': foto de fabricante so verified (com permissao) ou rejected"
            )
        if status == "verified":
            for field in ("source_url", "author", "license", "credit_line"):
                if not _text(item.get(field), 2):
                    errors.append(f"midia '{slot}': verified exige {field}")
            if item.get("source_url") and not _https_url(item["source_url"]):
                errors.append(f"midia '{slot}': source_url deve ser HTTPS")

    # Piso D5
    if genre in ("review", "comparativo"):
        if not isinstance(pkg.get("price_evidence"), dict):
            errors.append("review/comparativo exige price_evidence (piso D5)")
        if not isinstance(pkg.get("video_review"), dict):
            errors.append("review/comparativo exige video_review (piso D5)")

    requested = pkg.get("requested_provider")
    if requested is not None:
        if not isinstance(requested, dict):
            errors.append("requested_provider invalido")
        elif requested.get("provider") is not None and requested["provider"] not in PROVIDERS:
            errors.append("requested_provider.provider invalido")

    if errors:
        raise IntakeError(errors)
    return {
        "schema": SCHEMA_ID,
        "idempotency_key": pkg["idempotency_key"],
        "origin_kind": pkg["origin_kind"],
        "genre": genre,
        "submitted_by": submitted["agent"],
        "claims": len(claims),
        "sources": len(sources),
        "media": len(media),
        "gate_blockers": blockers,
        "review_status": "PENDING_HUMAN_REVIEW",
    }
