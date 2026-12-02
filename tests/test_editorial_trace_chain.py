import copy

import pytest

from mkt_flow_p0.editorial_trace import append_trace_event, make_trace, verify_trace_chain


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
