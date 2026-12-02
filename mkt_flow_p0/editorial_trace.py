"""Trace envelope for the existing MKT-RSS handoff, no new publisher.

Returned in existing processar_item output and optionally in the existing
versioned handoff. It contains only operational metadata and digests.
This is NOT a factual approval or a WordPress publication receipt.
"""
import hashlib
import json
import uuid

SCHEMA = "conexo-editorial-executor-events/1"

# Stages every MKT-RSS trace is expected to describe. image_review and
# delivery_readback are contextual and therefore optional by default.
BASE_TRACE_STAGES = ("generation", "factual_review", "style_review", "seo_review")
OPTIONAL_TRACE_STAGES = ("image_review", "delivery_readback")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _event_receipt_hash(event):
    payload = {key: value for key, value in event.items() if key != "receipt_hash"}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def append_trace_event(packet, event):
    """Append one event and extend the receipt chain; fail closed on invalid input.

    The caller supplies the operational event without receipt fields. This
    helper is the only sanctioned way to add events after ``make_trace``.
    """
    if (not isinstance(packet, dict) or packet.get("schema") != SCHEMA
            or packet.get("publication_authorized") is not False
            or not isinstance(packet.get("events"), list)
            or not all(isinstance(existing, dict) for existing in packet["events"])
            or not verify_trace_chain(packet, expected_stages=[])["chain_intact"]):
        raise ValueError("invalid trace packet")
    if not isinstance(event, dict) or {"receipt_hash", "prev_receipt_hash"} & event.keys():
        raise ValueError("invalid trace event")
    for key in ("stage", "module_id", "status"):
        value = event.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError("invalid trace event")
    if "module_version" in event and not isinstance(event["module_version"], str):
        raise ValueError("invalid trace event")
    events = packet["events"]
    event = dict(event)
    event["prev_receipt_hash"] = (
        events[-1]["receipt_hash"] if events else "0" * 64)
    event["receipt_hash"] = _event_receipt_hash(event)
    events.append(event)
    return packet


def make_trace(source_url, markdown, *, generated=None, readiness=None,
               post_id=None, wp_readback=False, error=None):
    if not isinstance(source_url, str) or not source_url.startswith("https://"):
        raise ValueError("invalid source URL")
    if not isinstance(markdown, str):
        raise ValueError("invalid markdown")
    generated = generated if isinstance(generated, dict) else {}
    content_sha = digest(markdown)
    article_id = "rss_" + digest(source_url)[:24]
    packet = {"schema": SCHEMA, "run_id": str(uuid.uuid4()), "article_id": article_id,
              "post_id": post_id, "content_sha256": content_sha,
              "events": [], "publication_authorized": False}
    def add(stage, module, status, evidence=None, error_code=None, model_id=None,
            prompt_sha=None):
        ev = {"stage": stage, "module_id": module, "module_version": "mkt-rss-trace/1",
              "status": status}
        if evidence:
            ev["evidence_ref"] = evidence
        if error_code:
            ev["error_code"] = error_code
        if model_id:
            ev["model_id"] = model_id
        if prompt_sha:
            ev["prompt_sha256"] = prompt_sha
        append_trace_event(packet, ev)

    if error:
        add("generation", "mkt-rss.groq", "FAIL", error_code="GENERATION_FAILED")
    elif generated.get("modelo") and generated.get("texto_markdown"):
        # Only the generation response is evidenced; no claim of factual or style review.
        add("generation", "mkt-rss.groq", "PASS",
            evidence="generated-text-sha256:" + digest(generated["texto_markdown"]),
            model_id=str(generated["modelo"])[:120],
            prompt_sha=generated.get("prompt_sha256"))
    else:
        add("generation", "mkt-rss.groq", "UNKNOWN")
    add("factual_review", "mkt-rss.editorial-readiness", "NOT_RUN")
    add("style_review", "mkt-rss.editorial-identity", "NOT_RUN")
    add("seo_review", "mkt-rss.seo-candidates", "UNKNOWN")
    if readiness and readiness.get("imagem_destacada_confirmada") is True:
        # This is readiness input only, not independent rights validation.
        add("image_review", "mkt-rss.image-candidates", "UNKNOWN")
    if post_id is not None:
        if type(post_id) is not int or post_id < 1:
            raise ValueError("invalid post id")
        add("delivery_readback", "mkt-rss.wp-draft-staging",
            "PASS" if wp_readback else "UNKNOWN",
            evidence="wp-post-id:" + str(post_id) if wp_readback else None)
    return packet


def verify_trace_chain(packet, expected_stages=None):
    """Verify event order and integrity without assessing editorial content.

    By default only the invariant base stages are required. Contextual stages
    such as ``image_review`` and ``delivery_readback`` must be requested
    explicitly by callers that require them; their absence is not a failure.
    """
    if expected_stages is None:
        expected_stages = BASE_TRACE_STAGES
    events = packet.get("events", [])
    stages_present = [event.get("stage") for event in events]
    stages_missing = [stage for stage in expected_stages
                      if stage not in stages_present]
    first_events = {}
    for event in events:
        first_events.setdefault(event.get("stage"), event)
    stages_not_passed = [
        stage for stage in expected_stages
        if stage in first_events and first_events[stage].get("status") != "PASS"
    ]
    errors = []
    verifiable = True
    chain_intact = True
    previous_receipt = "0" * 64

    for event in events:
        stage = event.get("stage", "desconhecido")
        if "receipt_hash" not in event:
            verifiable = False
            chain_intact = False
            errors.append("receipt_hash ausente no estágio " + str(stage))
            previous_receipt = None
            continue
        if (previous_receipt is not None
                and event.get("prev_receipt_hash") != previous_receipt):
            chain_intact = False
            errors.append("cadeia rompida no estágio " + str(stage))
        if event["receipt_hash"] != _event_receipt_hash(event):
            chain_intact = False
            errors.append("receipt_hash divergente no estágio " + str(stage))
        previous_receipt = event["receipt_hash"]

    for stage in stages_missing:
        errors.append("estágio esperado ausente: " + str(stage))

    return {
        "valid": verifiable and chain_intact and not stages_missing,
        "chain_intact": chain_intact,
        "all_stages_passed": stages_missing == [] and stages_not_passed == [],
        "stages_not_passed": stages_not_passed,
        "stages_present": stages_present,
        "stages_missing": stages_missing,
        "verifiable": verifiable,
        "errors": errors,
    }


def json_trace(packet):
    return json.dumps(packet, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def save_trace(packet, handoff_dir):
    """Durable per-run sidecar with exclusive create; no content or secrets.

    Validates trace chain integrity before saving. Fails closed on invalid chain.
    """
    from pathlib import Path
    # Verify chain integrity before saving
    verification = verify_trace_chain(packet)
    if not verification.get("chain_intact", False):
        raise ValueError("trace_chain_broken: " + "; ".join(verification.get("errors", [])))
    if not verification.get("valid", False):
        raise ValueError("trace_invalid: " + "; ".join(verification.get("errors", [])))

    from pathlib import Path
    directory = Path(handoff_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ("trace-" + packet["run_id"] + ".json")
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json_trace(packet) + "\n")
    return str(path)
