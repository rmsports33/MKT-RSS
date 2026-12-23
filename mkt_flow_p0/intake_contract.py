"""Contrato de entrada multi-IA `conexo-intake/1` — validação fail-closed.

Qualquer IA (Muse, ChatGPT, OpenCode) ou humano entrega um pacote neste
formato; o MKT-RSS valida e para em PENDING_HUMAN_REVIEW. Não existe caminho
de publicação neste contrato: publicar é só pelo Gate humano.

Fase 1.1 (endurecimento pós-feedback externo): piso D5 real (preço datado ou
não divulgado com motivo + vídeo aprovado por humano identificado), matriz
kind x rights_status de mídia (externa nunca se autoverifica), paridade com o
schema declarativo, robustez de tipos/datas/limites e rejeição de URL com IP
privado/loopback/reservado.

Sem dependência externa: o schema JSON em schemas/conexo-intake-1.schema.json
é o contrato declarativo; este módulo impõe as mesmas regras em Python puro,
incluindo referências cruzadas (claim -> fonte) que JSON Schema não expressa.

D5 por gênero:
- review: `subjects` com exatamente 1 item OU os campos de topo
  `price_evidence` + `video_review` (ambos aceitos; se os dois vierem, os
  dois são validados).
- comparativo: `subjects` com >= 2 itens, cada um com seu preço e vídeo.
Abaixo do piso o pacote é rejeitado; nunca mantém o rótulo review/comparativo.
"""
from __future__ import annotations

import datetime
import ipaddress
import json
import re
from pathlib import Path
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
MEDIA_KINDS = frozenset(
    {"own_art", "own_diagram", "stock_photo", "manufacturer_photo", "ai_generated"}
)
OWN_KINDS = frozenset({"own_art", "own_diagram"})
RIGHTS_STATUSES = frozenset(
    {"own_work", "verified", "candidate_unverified", "rejected",
     "manufacturer_nominative", "generated_declared"}
)
# Quem pode registrar verificacao de direitos: humano identificado, nunca
# agente. verified_by e objeto {name, role}; texto livre nao prova humano.
HUMAN_VERIFIER_ROLES = frozenset({"owner", "human_reviewer"})
# Excecao documentada do proprietario (11/12/2026): imagem oficial do
# fabricante na pagina do produto, uso editorial nominativo com credito
# padrao. Nao e licenca livre e nao dispensa o Gate.
LICENCA_FABRICANTE_NOMINATIVO = "Uso editorial nominativo (fabricante)"
PROVIDERS = frozenset({"groq", "openrouter", "deepseek", "openai"})
ROLES = frozenset({"writer", "reviewer"})
REQUIRED_FIELDS = frozenset(
    {
        "schema", "idempotency_key", "origin_kind", "genre", "submitted_by",
        "topic", "brief", "claims", "sources", "media", "gate_requirements",
    }
)
OPTIONAL_FIELDS = frozenset(
    {"draft_markdown", "price_evidence", "video_review", "subjects", "requested_provider"}
)
# Campos permitidos em cada objeto aninhado (additionalProperties: false).
BRIEF_FIELDS = frozenset({"angle", "audience", "structure", "keywords",
                         "honest_limits", "question", "contribution",
                         "brazil_context"})
CLAIM_FIELDS = frozenset(
    {"id", "text", "source_ids", "evidence_type", "caveat", "evidence_excerpt", "locator"}
)
SOURCE_FIELDS = frozenset({"id", "url", "publisher", "accessed_at", "title"})
MEDIA_FIELDS = frozenset(
    {
        "slot", "kind", "rights_status", "source_url", "author", "license",
        "credit_line", "alt_text", "verified_by", "verified_at", "license_evidence_url",
        "generated_by", "generated_at", "prompt", "image_is_illustrative",
        "official_product_photo", "owner_consent_ref",
    }
)
SUBMITTED_FIELDS = frozenset({"agent", "model", "submitted_at"})
GATE_FIELDS = frozenset({"human_gate_required", "publish_directly", "pending_items"})
REQUESTED_FIELDS = frozenset({"provider", "model", "role"})
PRICE_FIELDS = frozenset({"status", "amount_brl", "store", "url", "checked_at", "reason"})
VIDEO_FIELDS = frozenset({"status", "url", "channel", "approved_by", "approved_at"})
SUBJECT_FIELDS = frozenset({"id", "name", "sku", "price_evidence", "video_review"})

MAX_CLAIMS = 100
MAX_SOURCES = 100
MAX_MEDIA = 50
MAX_SUBJECTS = 20
MAX_CLAIM_TEXT = 2000
MAX_DRAFT = 200_000

_CLAIM_ID = re.compile(r"c[0-9]+")
_SOURCE_ID = re.compile(r"s[0-9]+")
_SUBJECT_ID = re.compile(r"[a-z0-9][a-z0-9_-]{1,63}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class IntakeError(ValueError):
    """Pacote rejeitado (fail-closed), com todos os motivos encontrados."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def _enum(value, allowed) -> bool:
    """Membership seguro: tipo errado nunca vira TypeError."""
    return isinstance(value, str) and value in allowed


def _human_verifier(value) -> bool:
    """verified_by valido: {name, role} com papel humano, nada alem disso."""
    return (
        isinstance(value, dict)
        and set(value) == {"name", "role"}
        and isinstance(value.get("name"), str)
        and 2 <= len(value["name"].strip()) <= 200
        and _enum(value.get("role"), HUMAN_VERIFIER_ROLES)
    )


_REGISTRY_PATH = Path(__file__).resolve().parents[1] / "data" / "image-rights-registry.json"


def _registry() -> dict:
    try:
        return json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _fabricante_registrado(url):
    """Nome canonico se o host de url estiver em manufacturer_sources."""
    if not isinstance(url, str):
        return None
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    for domain, nome in _registry().get("manufacturer_sources", {}).items():
        if host == domain or host.endswith("." + domain):
            return nome
    return None


_CONSENT_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _consent_ref_valida(value) -> bool:
    """Referencia de consentimento com lote datado identificavel.

    Continua sendo declaracao do pacote (owner_consent_verified=false no
    resumo); isto so impede 'ok'/'xx' de limpar o bloqueador.
    """
    if not _text(value, 12, 200):
        return False
    m = _CONSENT_DATE.search(value)
    return bool(m) and _real_date(m.group(0))


def _https_url(value) -> bool:
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    try:
        u = urlsplit(value)
        port = u.port  # pode levantar ValueError em porta malformada
    except ValueError:
        return False
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        return False
    if port not in (None, 443) or u.fragment:
        return False
    host = u.hostname
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "." in host
    # IP literal: só público/global. Privado, loopback, reservado, link-local,
    # multicast e não-especificado rejeitam (defesa SSRF já na validação).
    return ip.is_global and not (
        ip.is_private or ip.is_loopback or ip.is_reserved
        or ip.is_link_local or ip.is_multicast or ip.is_unspecified
    )


def _text(value, minimum, maximum=None) -> bool:
    if not isinstance(value, str) or len(value.strip()) < minimum:
        return False
    return maximum is None or len(value) <= maximum


def _real_date(value) -> bool:
    """Data real YYYY-MM-DD, não futura."""
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        return False
    try:
        parsed = datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return parsed <= datetime.date.today()


def _unknown(obj, allowed, label, errors):
    extra = set(obj) - allowed
    if extra:
        errors.append(f"{label}: campos desconhecidos {sorted(extra)}")


def _validate_price(price, label, errors, d5_required):
    """Preço D5: dated completo ou not_disclosed com motivo.

    not_applicable só fora de review/comparativo (d5_required=False).
    """
    if not isinstance(price, dict):
        errors.append(f"{label}: price_evidence ausente ou invalido (piso D5)")
        return
    _unknown(price, PRICE_FIELDS, f"{label}.price_evidence", errors)
    status = price.get("status")
    if status == "not_applicable" and not d5_required:
        return
    if status == "dated":
        amount = price.get("amount_brl")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
            errors.append(f"{label}: price_evidence dated exige amount_brl > 0")
        if not _text(price.get("store"), 2):
            errors.append(f"{label}: price_evidence dated exige store")
        if not _https_url(price.get("url")):
            errors.append(f"{label}: price_evidence dated exige url HTTPS")
        if not _real_date(price.get("checked_at")):
            errors.append(f"{label}: price_evidence dated exige checked_at data real nao futura")
    elif status == "not_disclosed":
        if not _text(price.get("reason"), 10):
            errors.append(f"{label}: price_evidence not_disclosed exige reason")
        checked = price.get("checked_at")
        if checked is not None and not _real_date(checked):
            errors.append(f"{label}: price_evidence checked_at invalido")
    else:
        errors.append(
            f"{label}: price_evidence.status deve ser dated ou not_disclosed (piso D5)"
        )


def _validate_video(video, label, errors, d5_required):
    """Vídeo D5: human_approved com URL, canal e aprovador identificado."""
    if not isinstance(video, dict):
        errors.append(f"{label}: video_review ausente ou invalido (piso D5)")
        return
    _unknown(video, VIDEO_FIELDS, f"{label}.video_review", errors)
    status = video.get("status")
    if status == "not_applicable" and not d5_required:
        return
    if status != "human_approved":
        errors.append(
            f"{label}: video_review.status deve ser human_approved (piso D5); "
            "pending_approval/not_applicable nao sustentam review"
        )
        return
    if not _https_url(video.get("url")):
        errors.append(f"{label}: video_review exige url HTTPS")
    if not _text(video.get("channel"), 2):
        errors.append(f"{label}: video_review exige channel (medido por [canal])")
    if not _text(video.get("approved_by"), 2):
        errors.append(f"{label}: video_review exige approved_by (humano identificado)")
    if not _real_date(video.get("approved_at")):
        errors.append(f"{label}: video_review exige approved_at data real nao futura")


def validate_intake(pkg) -> dict:
    """Valida o pacote; devolve resumo com bloqueadores do Gate.

    Levanta IntakeError com todos os motivos quando o pacote é rejeitado.
    Mídia candidata não rejeita a estrutura: vira bloqueador do Gate e
    gate_eligible=False. submitted_by é autodeclarado: nunca verificado aqui.
    """
    errors: list[str] = []
    blockers: list[str] = []
    warnings: list[str] = []  # calibragem 21/12: aviso nao bloqueia o Gate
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
    if not _text(pkg.get("idempotency_key"), 8, 200):
        errors.append("idempotency_key ausente, curta ou longa demais")
    if not _enum(pkg.get("origin_kind"), ORIGIN_KINDS):
        errors.append("origin_kind invalido")
    genre = pkg.get("genre")
    if not _enum(genre, GENRES):
        errors.append("genre invalido")
        genre = None
    if not _text(pkg.get("topic"), 10, 300):
        errors.append("topic ausente, curto ou longo demais")

    draft = pkg.get("draft_markdown")
    if draft is not None and not (isinstance(draft, str) and len(draft) <= MAX_DRAFT):
        errors.append("draft_markdown deve ser texto de ate 200000 caracteres")

    submitted = pkg.get("submitted_by")
    if not isinstance(submitted, dict):
        errors.append("submitted_by ausente")
        submitted = {}
    else:
        _unknown(submitted, SUBMITTED_FIELDS, "submitted_by", errors)
        if not _enum(submitted.get("agent"), AGENTS):
            errors.append("submitted_by.agent invalido")
        model = submitted.get("model")
        if model is not None and not _text(model, 1, 200):
            errors.append("submitted_by.model deve ser texto")
        submitted_at = submitted.get("submitted_at")
        if submitted_at is not None:
            ok = isinstance(submitted_at, str)
            if ok:
                try:
                    datetime.datetime.fromisoformat(submitted_at.replace("Z", "+00:00"))
                except ValueError:
                    ok = False
            if not ok:
                errors.append("submitted_by.submitted_at deve ser data/hora ISO")

    brief = pkg.get("brief")
    if not isinstance(brief, dict):
        errors.append("brief ausente")
    else:
        _unknown(brief, BRIEF_FIELDS, "brief", errors)
        if not _text(brief.get("angle"), 20, 2000):
            errors.append("brief.angle ausente, curto ou longo demais")
        if not _text(brief.get("audience"), 5, 500):
            errors.append("brief.audience ausente ou curto")
        for campo, teto in (("question", 500), ("contribution", 1000),
                            ("brazil_context", 1000)):
            valor = brief.get(campo)
            if valor is not None and not _text(valor, 3, teto):
                errors.append(f"brief.{campo} deve ser texto de 3 a {teto}")
        structure = brief.get("structure")
        if (
            not isinstance(structure, list) or not structure or len(structure) > 50
            or not all(_text(item, 3, 300) for item in structure)
        ):
            errors.append("brief.structure deve ser lista de textos nao vazia")
        for field in ("keywords", "honest_limits"):
            value = brief.get(field)
            if value is not None and (
                not isinstance(value, list) or len(value) > 50
                or not all(_text(item, 1, 500) for item in value)
            ):
                errors.append(f"brief.{field} deve ser lista de textos")

    gate = pkg.get("gate_requirements")
    if not isinstance(gate, dict):
        errors.append("gate_requirements ausente")
    else:
        _unknown(gate, GATE_FIELDS, "gate_requirements", errors)
        if gate.get("human_gate_required") is not True:
            errors.append("human_gate_required deve ser true")
        if gate.get("publish_directly") is not False:
            errors.append("publish_directly deve ser false: nao existe publicar pelo intake")
        pending = gate.get("pending_items")
        if pending is not None:
            if (
                not isinstance(pending, list) or len(pending) > 50
                or not all(_text(item, 1, 500) for item in pending)
            ):
                errors.append("gate_requirements.pending_items deve ser lista de textos")
            else:
                blockers.extend(pending)

    # Fontes
    sources = pkg.get("sources")
    source_ids: list[str] = []
    if not isinstance(sources, list) or not sources:
        errors.append("sources vazia")
        sources = []
    elif len(sources) > MAX_SOURCES:
        errors.append(f"sources acima do limite de {MAX_SOURCES}")
    for source in sources:
        if not isinstance(source, dict):
            errors.append("fonte invalida")
            continue
        _unknown(source, SOURCE_FIELDS, "source", errors)
        sid = source.get("id")
        if not isinstance(sid, str) or not _SOURCE_ID.fullmatch(sid):
            errors.append(f"fonte com id invalido: {sid!r}")
            continue
        source_ids.append(sid)
        if not _https_url(source.get("url")):
            errors.append(f"fonte {sid}: url deve ser HTTPS publica completa")
        if not _text(source.get("publisher"), 2, 200):
            errors.append(f"fonte {sid}: publisher ausente")
        if not _real_date(source.get("accessed_at")):
            errors.append(f"fonte {sid}: accessed_at deve ser data real nao futura")
        title = source.get("title")
        if title is not None and not _text(title, 1, 500):
            errors.append(f"fonte {sid}: title deve ser texto")
    if len(source_ids) != len(set(source_ids)):
        errors.append("fontes: ids duplicados")

    # Claims: sem fonte, sem afirmacao
    claims = pkg.get("claims")
    if not isinstance(claims, list) or not claims:
        errors.append("claims vazia")
        claims = []
    elif len(claims) > MAX_CLAIMS:
        errors.append(f"claims acima do limite de {MAX_CLAIMS}")
    used: set[str] = set()
    claim_ids: list[str] = []
    for claim in claims:
        if not isinstance(claim, dict):
            errors.append("claim invalida")
            continue
        _unknown(claim, CLAIM_FIELDS, "claim", errors)
        cid = claim.get("id")
        if not isinstance(cid, str) or not _CLAIM_ID.fullmatch(cid):
            errors.append(f"claim com id invalido: {cid!r}")
            continue
        claim_ids.append(cid)
        if not _text(claim.get("text"), 20, MAX_CLAIM_TEXT):
            errors.append(f"claim {cid}: texto ausente, curto ou longo demais")
        if not _enum(claim.get("evidence_type"), EVIDENCE_TYPES):
            errors.append(f"claim {cid}: evidence_type invalido")
        caveat = claim.get("caveat")
        if caveat is not None and not _text(caveat, 1, 1000):
            errors.append(f"claim {cid}: caveat deve ser texto")
        excerpt = claim.get("evidence_excerpt")
        if excerpt is not None and not _text(excerpt, 1, 1000):
            errors.append(f"claim {cid}: evidence_excerpt deve ser texto de ate 1000")
        locator = claim.get("locator")
        if locator is not None and not _text(locator, 1, 200):
            errors.append(f"claim {cid}: locator deve ser texto de ate 200")
        refs = claim.get("source_ids")
        if not isinstance(refs, list) or not refs or len(refs) > 20:
            errors.append(f"claim {cid}: sem fonte, sem afirmacao")
            continue
        for sid in refs:
            if not isinstance(sid, str) or not _SOURCE_ID.fullmatch(sid):
                errors.append(f"claim {cid}: source_id invalido {sid!r}")
                continue
            used.add(sid)
            if sid not in source_ids:
                errors.append(f"claim {cid}: fonte inexistente {sid}")
    if len(claim_ids) != len(set(claim_ids)):
        errors.append("claims: ids duplicados")
    for sid in source_ids:
        if sid not in used:
            errors.append(f"fonte {sid}: declarada mas nao usada por nenhuma claim")

    # Midia: matriz kind x rights_status. Externa nunca se autoverifica:
    # verified exige registro de verificacao humana com evidencia da licenca.
    media = pkg.get("media")
    if not isinstance(media, list):
        errors.append("media deve ser lista")
        media = []
    elif len(media) > MAX_MEDIA:
        errors.append(f"media acima do limite de {MAX_MEDIA}")
    slots: list[str] = []
    for item in media:
        if not isinstance(item, dict):
            errors.append("midia invalida")
            continue
        _unknown(item, MEDIA_FIELDS, "media", errors)
        slot = item.get("slot")
        if not _text(slot, 3, 100):
            errors.append("midia sem slot valido")
            slot = "?"
        else:
            slots.append(slot)
        kind = item.get("kind")
        status = item.get("rights_status")
        if not _enum(kind, MEDIA_KINDS):
            errors.append(f"midia '{slot}': kind invalido")
            continue
        if not _enum(status, RIGHTS_STATUSES):
            errors.append(f"midia '{slot}': rights_status invalido")
            continue
        for field in ("author", "license", "credit_line", "alt_text"):
            value = item.get(field)
            if value is not None and not _text(value, 1, 500):
                errors.append(f"midia '{slot}': {field} deve ser texto ate 500")
        for field in ("generated_by", "prompt", "owner_consent_ref"):
            value = item.get(field)
            if value is not None and not _text(value, 1, 2000):
                errors.append(f"midia '{slot}': {field} deve ser texto")
        if item.get("verified_by") is not None and not _human_verifier(item["verified_by"]):
            errors.append(
                f"midia '{slot}': verified_by deve ser humano identificado "
                "{name, role: owner|human_reviewer}; agente nao verifica direitos"
            )
        if item.get("source_url") is not None and not _https_url(item["source_url"]):
            errors.append(f"midia '{slot}': source_url deve ser HTTPS publica")
        if status == "rejected":
            errors.append(f"midia '{slot}': rejeitada nao pode ir no pacote")
            continue
        if kind in OWN_KINDS:
            if status != "own_work":
                errors.append(f"midia '{slot}': {kind} so pode ser own_work")
            continue
        if kind == "ai_generated":
            if status != "generated_declared":
                errors.append(
                    f"midia '{slot}': ai_generated so pode ser generated_declared"
                )
                continue
            for field in ("generated_by", "alt_text"):
                if not _text(item.get(field), 2):
                    errors.append(f"midia '{slot}': ai_generated exige {field}")
            if not _text(item.get("prompt"), 10, 2000):
                errors.append(f"midia '{slot}': ai_generated exige prompt registrado")
            if not _real_date(item.get("generated_at")):
                errors.append(
                    f"midia '{slot}': ai_generated exige generated_at data real nao futura"
                )
            if item.get("image_is_illustrative") is not True:
                errors.append(
                    f"midia '{slot}': ai_generated exige image_is_illustrative=true"
                )
            if item.get("official_product_photo") is not False:
                errors.append(
                    f"midia '{slot}': ai_generated exige official_product_photo=false"
                )
            if not _consent_ref_valida(item.get("owner_consent_ref")):
                blockers.append(
                    f"midia '{slot}': imagem gerada sem consentimento do "
                    "proprietario registrado em lote datado "
                    "(owner_consent_ref com data do lote)"
                )
            continue
        # stock_photo / manufacturer_photo
        if status in ("own_work", "generated_declared"):
            errors.append(f"midia '{slot}': {kind} nao pode ser {status}")
        elif status == "candidate_unverified":
            blockers.append(f"midia '{slot}': licenca ainda nao verificada na pagina")
        elif status == "manufacturer_nominative":
            if kind != "manufacturer_photo":
                errors.append(
                    f"midia '{slot}': manufacturer_nominative so para manufacturer_photo"
                )
                continue
            for field in ("source_url", "author", "credit_line"):
                if not _text(item.get(field), 2):
                    errors.append(f"midia '{slot}': manufacturer_nominative exige {field}")
            if item.get("license") != LICENCA_FABRICANTE_NOMINATIVO:
                errors.append(
                    f"midia '{slot}': manufacturer_nominative exige license "
                    f"'{LICENCA_FABRICANTE_NOMINATIVO}'"
                )
            author = item.get("author")
            if _text(author, 2) and str(item.get("credit_line") or "").casefold() \
                    != f"Imagem: {author}/Divulgação".casefold():
                errors.append(
                    f"midia '{slot}': credito deve ser 'Imagem: {author}/Divulgação'"
                )
            # Calibragem 21/12/2026: material oficial de divulgacao com
            # credito padrao entra sem verificador declarado; o registro
            # interno (dominio, autor, credito) e a prova. verified_by/
            # verified_at, se presentes, continuam validados acima.
            registrado = _fabricante_registrado(item.get("source_url"))
            if registrado is None:
                errors.append(
                    f"midia '{slot}': manufacturer_nominative exige source_url "
                    "em dominio oficial registrado (manufacturer_sources)"
                )
            elif not (isinstance(author, str)
                      and author.casefold() == registrado.casefold()):
                errors.append(
                    f"midia '{slot}': author deve ser o fabricante registrado "
                    f"'{registrado}' para o dominio de source_url"
                )
        elif status == "verified":
            for field in ("source_url", "author", "license", "credit_line"):
                if not _text(item.get(field), 2):
                    errors.append(f"midia '{slot}': verified exige {field}")
            if not _human_verifier(item.get("verified_by")):
                errors.append(f"midia '{slot}': verified exige verified_by humano")
            if not _real_date(item.get("verified_at")):
                errors.append(f"midia '{slot}': verified exige verified_at data real nao futura")
            if not _https_url(item.get("license_evidence_url")):
                errors.append(
                    f"midia '{slot}': verified exige license_evidence_url HTTPS "
                    "(evidencia da licenca/permissao)"
                )
            if kind == "stock_photo" and \
                    item.get("license") not in _registry().get("licenses", {}):
                warnings.append(
                    f"midia '{slot}': licenca de stock fora do registry "
                    "(registrar em data/image-rights-registry.json)"
                )
    if len(slots) != len(set(slots)):
        errors.append("media: slots duplicados")
    if "capa" not in slots:
        blockers.append("midia: sem slot 'capa' (capa bloqueia publicacao)")

    # Piso D5 real
    subjects = pkg.get("subjects")
    subject_ids: list[str] = []
    if subjects is not None:
        if not isinstance(subjects, list) or not subjects or len(subjects) > MAX_SUBJECTS:
            errors.append("subjects deve ser lista nao vazia")
            subjects = []
        for subject in subjects:
            if not isinstance(subject, dict):
                errors.append("subject invalido")
                continue
            _unknown(subject, SUBJECT_FIELDS, "subject", errors)
            sid = subject.get("id")
            if not isinstance(sid, str) or not _SUBJECT_ID.fullmatch(sid):
                errors.append(f"subject com id invalido: {sid!r}")
                sid = "?"
            else:
                subject_ids.append(sid)
            label = f"subject '{sid}'"
            if not _text(subject.get("name"), 2, 200):
                errors.append(f"{label}: name ausente")
            sku = subject.get("sku")
            if sku is not None and not _text(sku, 1, 100):
                errors.append(f"{label}: sku deve ser texto")
            _validate_price(subject.get("price_evidence"), label, errors, d5_required=True)
            _validate_video(subject.get("video_review"), label, errors, d5_required=True)
        if len(subject_ids) != len(set(subject_ids)):
            errors.append("subjects: ids duplicados")

    if genre == "comparativo":
        if not subjects or len(subjects) < 2:
            errors.append(
                "comparativo exige subjects com pelo menos 2 produtos, "
                "cada um com price_evidence e video_review (piso D5)"
            )
    elif genre == "review":
        has_subject = bool(subjects) and len(subjects) == 1
        has_top = "price_evidence" in pkg or "video_review" in pkg
        if subjects and len(subjects) != 1:
            errors.append("review com subjects exige exatamente 1 produto")
        if not has_subject and not has_top:
            errors.append(
                "review exige subjects com 1 produto ou price_evidence + "
                "video_review de topo (piso D5)"
            )
        if has_top:
            _validate_price(pkg.get("price_evidence"), "review", errors, d5_required=True)
            _validate_video(pkg.get("video_review"), "review", errors, d5_required=True)
    else:
        # Fora de review/comparativo, not_applicable e aceito; qualquer outro
        # status presente precisa ser evidencia completa, nao declaracao solta.
        if "price_evidence" in pkg and pkg["price_evidence"] is not None:
            _validate_price(pkg["price_evidence"], "pacote", errors, d5_required=False)
        if "video_review" in pkg and pkg["video_review"] is not None:
            _validate_video(pkg["video_review"], "pacote", errors, d5_required=False)

    # requested_provider e dica sem efeito: roteamento e do motor (allowlist).
    requested = pkg.get("requested_provider")
    if requested is not None:
        if not isinstance(requested, dict):
            errors.append("requested_provider invalido")
        else:
            _unknown(requested, REQUESTED_FIELDS, "requested_provider", errors)
            provider = requested.get("provider")
            if provider is not None and not _enum(provider, PROVIDERS):
                errors.append("requested_provider.provider invalido")
            role = requested.get("role")
            if role is not None and not _enum(role, ROLES):
                errors.append("requested_provider.role invalido")
            model = requested.get("model")
            if model is not None and not _text(model, 1, 200):
                errors.append("requested_provider.model deve ser texto")

    if errors:
        raise IntakeError(errors)
    return {
        "schema": SCHEMA_ID,
        "idempotency_key": pkg["idempotency_key"],
        "origin_kind": pkg["origin_kind"],
        "genre": genre,
        "submitted_by": submitted["agent"],
        "submitted_by_verified": False,
        # verified_by/owner_consent_ref sao declaracoes do pacote, nao
        # prova de identidade/consentimento; a prova e o Gate autenticado.
        "verified_by_verified": False,
        "owner_consent_verified": False,
        "claims": len(claims),
        "sources": len(sources),
        "media": len(media),
        "subjects": len(subjects) if subjects else 0,
        "gate_blockers": blockers,
        "warnings": warnings,
        "gate_eligible": not blockers,
        "review_status": "PENDING_HUMAN_REVIEW",
    }
