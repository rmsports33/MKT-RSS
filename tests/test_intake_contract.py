import copy
import json
from pathlib import Path

import pytest

from mkt_flow_p0.intake_contract import IntakeError, validate_intake

EXAMPLE = (
    Path(__file__).resolve().parents[1]
    / "pautas" / "inbox" / "exemplo-evergreen-camera.intake.json"
)


@pytest.fixture()
def pacote():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_exemplo_camera_valido_com_bloqueadores(pacote):
    resumo = validate_intake(pacote)
    assert resumo["claims"] == 8
    assert resumo["review_status"] == "PENDING_HUMAN_REVIEW"
    assert resumo["gate_blockers"], "midia candidata deve bloquear o Gate"


def test_claim_sem_fonte_existente_rejeita(pacote):
    pacote["claims"][0]["source_ids"] = ["s999"]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_publish_diretamente_rejeita(pacote):
    pacote["gate_requirements"]["publish_directly"] = True
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_foto_fabricante_nao_verificada_rejeita(pacote):
    pacote["media"].append(
        {"slot": "produto", "kind": "manufacturer_photo",
         "rights_status": "candidate_unverified"}
    )
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_review_sem_piso_d5_rejeita(pacote):
    pacote = copy.deepcopy(pacote)
    pacote["genre"] = "review"
    pacote.pop("price_evidence", None)
    pacote.pop("video_review", None)
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_fonte_nao_usada_rejeita(pacote):
    pacote["sources"].append(
        {"id": "s99", "url": "https://example.com/x", "publisher": "Exemplo",
         "accessed_at": "2026-12-20"}
    )
    with pytest.raises(IntakeError):
        validate_intake(pacote)
