import copy

from mkt_flow_p0.editorial_trace import make_trace, verify_trace_chain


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
