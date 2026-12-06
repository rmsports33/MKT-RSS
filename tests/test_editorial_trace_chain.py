import copy
import hashlib

import pytest

from mkt_flow_p0.editorial_trace import append_trace_event, make_trace, save_trace, verify_trace_chain
from mkt_flow_p0.editorial_trace_gate import REQUIRED, require_release_trace
from mkt_flow_p0.editorial_trace_turso import get_turso_trace, save_turso_trace
from mkt_flow_p0.editorial_trace import json_trace


def complete_packet():
    article = "An original article."
    return make_trace(
        "https://example.org/source",
        article,
        generated={"modelo": "observed-model", "texto_markdown": article},
        post_id=9769,
        wp_readback=True,
    )


def test_complete_chain_is_valid():
    result = verify_trace_chain(complete_packet())

    assert result["valid"] is True
    assert result["chain_intact"] is True
    assert result["verifiable"] is True
    assert result["stages_missing"] == []
    assert result["errors"] == []


def test_chain_valid_but_stages_not_passed():
    result = verify_trace_chain(complete_packet())

    assert result["valid"] is True
    assert result["chain_intact"] is True
    assert result["all_stages_passed"] is False
    assert result["stages_not_passed"] == [
        "factual_review", "style_review", "seo_review"
    ]
    assert "delivery_readback" not in result["stages_not_passed"]


def test_legacy_packet_is_not_verifiable():
    packet = copy.deepcopy(complete_packet())
    for event in packet["events"]:
        event.pop("receipt_hash")
        event.pop("prev_receipt_hash")

    result = verify_trace_chain(packet)

    assert result["verifiable"] is False
    assert result["valid"] is False


def test_tampered_event_breaks_chain():
    packet = copy.deepcopy(complete_packet())
    packet["events"][0]["status"] = "FAIL"

    result = verify_trace_chain(packet)

    assert result["chain_intact"] is False
    assert result["valid"] is False
    assert "receipt_hash divergente no estágio generation" in result["errors"]


def test_missing_expected_stage_is_reported():
    packet = copy.deepcopy(complete_packet())
    packet["events"] = [event for event in packet["events"]
                        if event["stage"] != "style_review"]

    result = verify_trace_chain(packet)

    assert "style_review" in result["stages_missing"]
    assert result["valid"] is False


def test_missing_stage_never_counts_as_all_passed():
    packet = complete_packet()
    packet["events"] = [event for event in packet["events"]
                        if event["stage"] != "style_review"]

    result = verify_trace_chain(packet)

    assert result["valid"] is False
    assert result["all_stages_passed"] is False
    assert "style_review" in result["stages_missing"]


def base_packet_without_delivery():
    return make_trace(
        "https://example.org/source",
        "An original article.",
        generated={"modelo": "observed-model", "texto_markdown": "An original article."},
    )


def test_appended_event_keeps_chain_intact():
    packet = base_packet_without_delivery()
    before = copy.deepcopy(packet["events"])

    append_trace_event(packet, {
        "stage": "internal_links", "module_id": "mkt-rss.related-posts",
        "module_version": "trace-helper-test/1", "status": "PASS",
        "evidence_ref": "related-posts:0",
    })

    assert packet["events"][:len(before)] == before
    result = verify_trace_chain(packet)
    assert result["valid"] is True
    assert result["chain_intact"] is True
    assert "internal_links" in result["stages_present"]


def test_appended_event_tampering_is_detected():
    packet = base_packet_without_delivery()
    append_trace_event(packet, {
        "stage": "internal_links", "module_id": "mkt-rss.related-posts",
        "module_version": "trace-helper-test/1", "status": "PASS",
        "evidence_ref": "related-posts:0",
    })
    packet["events"][-1]["status"] = "FAIL"

    result = verify_trace_chain(packet)

    assert result["chain_intact"] is False
    assert result["valid"] is False


def test_helper_rejects_event_without_required_fields():
    packet = base_packet_without_delivery()
    with pytest.raises(ValueError):
        append_trace_event(packet, {"stage": "internal_links", "status": "PASS"})


def test_helper_rejects_manual_receipt_fields():
    packet = base_packet_without_delivery()
    with pytest.raises(ValueError):
        append_trace_event(packet, {
            "stage": "internal_links", "module_id": "mkt-rss.related-posts",
            "status": "PASS", "receipt_hash": "0" * 64,
        })


def test_helper_rejects_broken_chain():
    packet = base_packet_without_delivery()
    packet["events"][0]["status"] = "FAIL"
    with pytest.raises(ValueError):
        append_trace_event(packet, {
            "stage": "internal_links", "module_id": "mkt-rss.related-posts",
            "status": "PASS",
        })


def test_non_pass_statuses_are_not_approval():
    packet = base_packet_without_delivery()
    append_trace_event(packet, {
        "stage": "human_acceptance", "module_id": "mkt-rss.owner-review",
        "status": "FAIL",
    })

    result = verify_trace_chain(packet)

    assert result["valid"] is True
    assert result["all_stages_passed"] is False
    assert {"factual_review", "style_review", "seo_review"} <= set(result["stages_not_passed"])
    assert "human_acceptance" not in result["stages_not_passed"]


def test_optional_delivery_is_not_required_by_default():
    packet = base_packet_without_delivery()

    result = verify_trace_chain(packet)

    assert result["valid"] is True
    assert result["stages_missing"] == []


def test_explicit_delivery_requirement_still_blocks_missing_stage():
    packet = base_packet_without_delivery()

    result = verify_trace_chain(packet, expected_stages=[
        "generation", "factual_review", "style_review", "seo_review",
        "delivery_readback",
    ])

    assert "delivery_readback" in result["stages_missing"]
    assert result["valid"] is False
    assert result["all_stages_passed"] is False


def release_packet():
    packet = {
        "schema": "conexo-editorial-executor-events/1",
        "run_id": "trace-release-123",
        "article_id": "wp:9768",
        "post_id": 9768,
        "content_sha256": hashlib.sha256(b"x").hexdigest(),
        "publication_authorized": False,
        "events": [],
    }
    for stage in REQUIRED:
        append_trace_event(packet, {
            "stage": stage,
            "module_id": "test",
            "module_version": "test/1",
            "status": "PASS",
            "evidence_ref": "proof_" + stage,
        })
    return packet


def test_release_gate_accepts_intact_chain():
    packet = release_packet()
    result = require_release_trace(
        {"payload": {"article_id": packet["article_id"], "content": "x",
                     "wordpress": {"post_id": packet["post_id"]}}},
        packet["run_id"],
        lookup=lambda _run_id: {"ok": True, "trace": packet},
    )
    assert result["trace_checked"] is True
    assert result["publication_authorized"] is False


def test_release_gate_rejects_tampered_event():
    packet = release_packet()
    packet["events"][0]["status"] = "FAIL"
    with pytest.raises(ValueError, match="receipt_hash divergente"):
        require_release_trace(
            {"payload": {"article_id": packet["article_id"], "content": "x",
                         "wordpress": {"post_id": packet["post_id"]}}},
            packet["run_id"],
            lookup=lambda _run_id: {"ok": True, "trace": packet},
        )


def test_release_gate_rejects_missing_receipt():
    packet = release_packet()
    packet["events"][0].pop("receipt_hash")
    with pytest.raises(ValueError, match="receipt_hash ausente"):
        require_release_trace(
            {"payload": {"article_id": packet["article_id"], "content": "x",
                         "wordpress": {"post_id": packet["post_id"]}}},
            packet["run_id"],
            lookup=lambda _run_id: {"ok": True, "trace": packet},
        )


def test_release_gate_rejects_legacy_trace_without_receipts():
    packet = release_packet()
    for event in packet["events"]:
        event.pop("receipt_hash")
        event.pop("prev_receipt_hash")
    with pytest.raises(ValueError, match="receipt_hash ausente"):
        require_release_trace(
            {"payload": {"article_id": packet["article_id"], "content": "x",
                         "wordpress": {"post_id": packet["post_id"]}}},
            packet["run_id"],
            lookup=lambda _run_id: {"ok": True, "trace": packet},
        )


@pytest.mark.parametrize("status", ["NOT_RUN", "UNKNOWN", "FAIL"])
def test_release_gate_rejects_non_pass_required_stage(status):
    packet = release_packet()
    append_trace_event(packet, {
        "stage": "editorial_approval",
        "module_id": "test",
        "module_version": "test/1",
        "status": status,
        "evidence_ref": "proof_editorial_approval",
    })
    with pytest.raises(ValueError, match="trace_incomplete"):
        require_release_trace(
            {"payload": {"article_id": packet["article_id"], "content": "x",
                         "wordpress": {"post_id": packet["post_id"]}}},
            packet["run_id"],
            lookup=lambda _run_id: {"ok": True, "trace": packet},
        )


def test_save_trace_rejects_broken_chain(tmp_path):
    packet = base_packet_without_delivery()
    packet["events"][0]["status"] = "FAIL"
    with pytest.raises(ValueError, match="trace_chain_broken"):
        save_trace(packet, tmp_path)
    assert not list(tmp_path.glob("trace-*.json"))


def test_save_turso_trace_rejects_broken_chain(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "token")
    monkeypatch.setenv("CONEXO_TRACE_TURSO_ALLOWED_HOST", "test.turso.io")
    monkeypatch.setattr("mkt_flow_p0.cloud_db.turso_enabled", lambda: True)
    packet = base_packet_without_delivery()
    packet["events"][0]["status"] = "FAIL"
    def forbidden_execute(*_args, **_kwargs):
        raise AssertionError("invalid trace reached Turso SQL")
    result = save_turso_trace(packet, execute=forbidden_execute)
    assert result["ok"] is False
    assert result["reason"].startswith("TRACE_CHAIN_BROKEN")


def test_get_turso_trace_rejects_broken_chain(monkeypatch):
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "token")
    monkeypatch.setenv("CONEXO_TRACE_TURSO_ALLOWED_HOST", "test.turso.io")
    monkeypatch.setattr("mkt_flow_p0.cloud_db.turso_enabled", lambda: True)
    packet = base_packet_without_delivery()
    packet["events"][0]["status"] = "FAIL"
    def execute(*_args, **_kwargs):
        return {"rows": [[json_trace(packet)]]}
    result = get_turso_trace(packet["run_id"], execute=execute)
    assert result["ok"] is False
    assert result["reason"].startswith("TRACE_CHAIN_BROKEN")
