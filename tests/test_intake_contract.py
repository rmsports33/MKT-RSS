import copy
import datetime
import json
from pathlib import Path

import pytest

from mkt_flow_p0.intake_contract import IntakeError, validate_intake

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "pautas" / "inbox" / "exemplo-evergreen-camera.intake.json"
SCHEMA = ROOT / "schemas" / "conexo-intake-1.schema.json"
ONTEM = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()


@pytest.fixture()
def pacote():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def preco_valido():
    return {
        "status": "dated", "amount_brl": 2998.99, "store": "Magazine Luiza",
        "url": "https://www.magazineluiza.com.br/produto", "checked_at": ONTEM,
    }


def video_valido():
    return {
        "status": "human_approved", "url": "https://www.youtube.com/watch?v=abc",
        "channel": "Oficina da Net", "approved_by": "Reinaldo",
        "approved_at": ONTEM,
    }


def subject(sid="produto-a", nome="Produto A"):
    return {"id": sid, "name": nome, "price_evidence": preco_valido(),
            "video_review": video_valido()}


def como_review(pacote):
    pacote = copy.deepcopy(pacote)
    pacote["genre"] = "review"
    pacote.pop("subjects", None)
    pacote["price_evidence"] = preco_valido()
    pacote["video_review"] = video_valido()
    return pacote


# --- base ---------------------------------------------------------------

def test_exemplo_camera_valido_com_bloqueadores(pacote):
    resumo = validate_intake(pacote)
    assert resumo["claims"] == 8
    assert resumo["review_status"] == "PENDING_HUMAN_REVIEW"
    assert resumo["gate_blockers"], "midia candidata deve bloquear o Gate"
    assert resumo["gate_eligible"] is False
    assert resumo["submitted_by_verified"] is False


def test_claim_sem_fonte_existente_rejeita(pacote):
    pacote["claims"][0]["source_ids"] = ["s999"]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_publish_diretamente_rejeita(pacote):
    pacote["gate_requirements"]["publish_directly"] = True
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_fonte_nao_usada_rejeita(pacote):
    pacote["sources"].append(
        {"id": "s99", "url": "https://example.com/x", "publisher": "Exemplo",
         "accessed_at": ONTEM}
    )
    with pytest.raises(IntakeError):
        validate_intake(pacote)


# --- piso D5 real ---------------------------------------------------------

def test_review_d5_valido_topo_aceita(pacote):
    resumo = validate_intake(como_review(pacote))
    assert resumo["genre"] == "review"


def test_review_d5_valido_subjects_aceita(pacote):
    pacote = como_review(pacote)
    pacote.pop("price_evidence")
    pacote.pop("video_review")
    pacote["subjects"] = [subject()]
    resumo = validate_intake(pacote)
    assert resumo["subjects"] == 1


@pytest.mark.parametrize("preco,video", [
    ({}, {}),
    ({"status": "not_applicable"}, {"status": "pending_approval"}),
    ({"status": "not_applicable"}, video_valido()),
    (preco_valido(), {"status": "pending_approval"}),
    (preco_valido(), {"status": "not_applicable"}),
    ({"status": "dated", "amount_brl": 0, "store": "Loja",
      "url": "https://loja.example.com/p", "checked_at": ONTEM}, video_valido()),
    ({"status": "not_disclosed"}, video_valido()),  # sem motivo
    (preco_valido(), {"status": "human_approved",
                      "url": "https://www.youtube.com/watch?v=abc"}),  # sem canal/aprovador
])
def test_review_abaixo_do_piso_d5_rejeita(pacote, preco, video):
    pacote = como_review(pacote)
    pacote["price_evidence"] = preco
    pacote["video_review"] = video
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_review_preco_not_disclosed_com_motivo_aceita(pacote):
    pacote = como_review(pacote)
    pacote["price_evidence"] = {
        "status": "not_disclosed",
        "reason": "Preco nao divulgado pelo fabricante no Brasil.",
        "checked_at": ONTEM,
    }
    validate_intake(pacote)


def test_review_sem_nada_d5_rejeita(pacote):
    pacote = copy.deepcopy(pacote)
    pacote["genre"] = "review"
    pacote.pop("price_evidence", None)
    pacote.pop("video_review", None)
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_comparativo_subjects_valido_aceita(pacote):
    pacote = copy.deepcopy(pacote)
    pacote["genre"] = "comparativo"
    pacote["subjects"] = [subject("produto-a", "Produto A"),
                          subject("produto-b", "Produto B")]
    resumo = validate_intake(pacote)
    assert resumo["subjects"] == 2


def test_comparativo_sem_subjects_rejeita(pacote):
    pacote = como_review(pacote)  # so topo: nao basta para comparativo
    pacote["genre"] = "comparativo"
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_comparativo_um_produto_abaixo_do_piso_rejeita(pacote):
    pacote = copy.deepcopy(pacote)
    pacote["genre"] = "comparativo"
    ruim = subject("produto-b", "Produto B")
    ruim["video_review"] = {"status": "pending_approval"}
    pacote["subjects"] = [subject(), ruim]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


# --- midia: matriz kind x rights_status -----------------------------------

def test_foto_fabricante_candidata_bloqueia_gate(pacote):
    pacote["media"].append(
        {"slot": "produto", "kind": "manufacturer_photo",
         "rights_status": "candidate_unverified"}
    )
    resumo = validate_intake(pacote)
    assert any("produto" in b for b in resumo["gate_blockers"])
    assert resumo["gate_eligible"] is False


def test_stock_own_work_rejeita(pacote):
    pacote["media"].append(
        {"slot": "foto_x", "kind": "stock_photo", "rights_status": "own_work"}
    )
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_own_art_candidate_rejeita(pacote):
    pacote["media"].append(
        {"slot": "arte_x", "kind": "own_art", "rights_status": "candidate_unverified"}
    )
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_verified_sem_evidencia_rejeita(pacote):
    pacote["media"].append({
        "slot": "foto_y", "kind": "stock_photo", "rights_status": "verified",
        "source_url": "https://example.com/foto", "author": "Autor Qualquer",
        "license": "qualquer", "credit_line": "Foto: Autor",
    })
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_verified_com_registro_humano_aceita(pacote):
    pacote["media"] = [{
        "slot": "capa", "kind": "stock_photo", "rights_status": "verified",
        "source_url": "https://example.com/foto", "author": "Autor Qualquer",
        "license": "CC0-1.0", "credit_line": "Foto: Autor",
        "verified_by": {"name": "Reinaldo", "role": "owner"}, "verified_at": ONTEM,
        "license_evidence_url": "https://example.com/licenca",
    }]
    pacote["gate_requirements"]["pending_items"] = []
    resumo = validate_intake(pacote)
    assert resumo["gate_eligible"] is True


def test_slot_duplicado_e_ausente_rejeitam(pacote):
    pacote["media"].append(dict(pacote["media"][0]))
    with pytest.raises(IntakeError):
        validate_intake(pacote)
    pacote2 = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    del pacote2["media"][0]["slot"]
    with pytest.raises(IntakeError):
        validate_intake(pacote2)


# --- robustez ---------------------------------------------------------------

@pytest.mark.parametrize("campo,valor", [
    ("genre", []), ("origin_kind", {}), ("genre", 7),
])
def test_enum_tipo_errado_vira_intake_error(pacote, campo, valor):
    pacote[campo] = valor
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_pending_items_string_rejeita(pacote):
    pacote["gate_requirements"]["pending_items"] = "revisar"
    with pytest.raises(IntakeError):
        validate_intake(pacote)


@pytest.mark.parametrize("data", ["2026-02-30", "2999-01-01", "2026-99-99", "ontem"])
def test_data_impossivel_ou_futura_rejeita(pacote, data):
    pacote["sources"][0]["accessed_at"] = data
    with pytest.raises(IntakeError):
        validate_intake(pacote)


@pytest.mark.parametrize("mutacao", [
    lambda p: p["brief"].update(x=1),
    lambda p: p["claims"][0].update(x=1),
    lambda p: p["sources"][0].update(x=1),
    lambda p: p["media"][0].update(x=1),
    lambda p: p["submitted_by"].update(x=1),
    lambda p: p["gate_requirements"].update(x=1),
    lambda p: p.update(draft_markdown=123),
    lambda p: p.update(requested_provider={"provider": "groq", "role": "admin"}),
    lambda p: p.update(requested_provider={"provider": "groq", "model": 7}),
    lambda p: p["submitted_by"].update(model={"x": 1}),
    lambda p: p["submitted_by"].update(submitted_at="ontem"),
    lambda p: p["claims"][0].update(id="c1\n"),
    lambda p: p["claims"][0].update(source_ids=[["s1"]]),
    lambda p: p["sources"][0].update(url="https://127.0.0.1/admin"),
    lambda p: p["sources"][0].update(url="https://192.168.0.10/x"),
    lambda p: p["sources"][0].update(url="https://example.com:99999/x"),
])
def test_entrada_malformada_rejeita(pacote, mutacao):
    mutacao(pacote)
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_limites_de_itens_e_texto(pacote):
    pacote["claims"] = pacote["claims"] * 20  # 160 > 100
    with pytest.raises(IntakeError):
        validate_intake(pacote)
    pacote2 = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    pacote2["claims"][0]["text"] = "x" * 2001
    with pytest.raises(IntakeError):
        validate_intake(pacote2)


def test_claim_com_excerpt_e_locator_aceita(pacote):
    pacote["claims"][0]["evidence_excerpt"] = "trecho que sustenta a afirmacao"
    pacote["claims"][0]["locator"] = "secao 2, paragrafo 3"
    validate_intake(pacote)
    pacote["claims"][0]["locator"] = "x" * 201
    with pytest.raises(IntakeError):
        validate_intake(pacote)


# --- paridade schema x validador (casos principais) -------------------------

def test_paridade_schema_validador(pacote):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    def schema_ok(pkg):
        return not list(validator.iter_errors(pkg))

    def python_ok(pkg):
        try:
            validate_intake(copy.deepcopy(pkg))
            return True
        except IntakeError:
            return False

    casos = {"exemplo_valido": pacote}
    review_vazio = como_review(pacote)
    review_vazio["price_evidence"] = {}
    review_vazio["video_review"] = {}
    casos["review_d5_vazio"] = review_vazio
    casos["review_d5_valido"] = como_review(pacote)
    stock = copy.deepcopy(pacote)
    stock["media"].append({"slot": "foto_x", "kind": "stock_photo",
                            "rights_status": "own_work"})
    casos["stock_own_work"] = stock
    aninhado = copy.deepcopy(pacote)
    aninhado["brief"]["x"] = 1
    casos["campo_aninhado_desconhecido"] = aninhado
    pending = copy.deepcopy(pacote)
    pending["gate_requirements"]["pending_items"] = "revisar"
    casos["pending_items_string"] = pending
    comparativo = copy.deepcopy(pacote)
    comparativo["genre"] = "comparativo"
    comparativo["subjects"] = [subject("produto-a", "Produto A"),
                               subject("produto-b", "Produto B")]
    casos["comparativo_valido"] = comparativo

    for nome, pkg in casos.items():
        assert schema_ok(pkg) == python_ok(pkg), f"divergencia em {nome}"


# --- Fase 0 imagens: taxonomia e verificador humano ------------------------

def test_verified_by_texto_livre_rejeita(pacote):
    pacote["media"] = [{
        "slot": "foto_y", "kind": "stock_photo", "rights_status": "verified",
        "source_url": "https://example.com/foto", "author": "Autor Qualquer",
        "license": "CC0 1.0", "credit_line": "Foto: Autor",
        "verified_by": "opencode", "verified_at": ONTEM,
        "license_evidence_url": "https://example.com/licenca",
    }]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_fabricante_nominativo_aceita_com_credito_padrao(pacote):
    pacote["media"] = [{
        "slot": "capa", "kind": "manufacturer_photo",
        "rights_status": "manufacturer_nominative",
        "source_url": "https://www.hisense.com.br/tv/qd6sf/",
        "author": "Hisense",
        "license": "Uso editorial nominativo (fabricante)",
        "credit_line": "Imagem: Hisense/Divulgação",
        "verified_by": {"name": "Reinaldo", "role": "owner"},
        "verified_at": ONTEM,
    }]
    pacote["gate_requirements"]["pending_items"] = []
    resumo = validate_intake(pacote)
    assert resumo["gate_eligible"] is True


def test_fabricante_nominativo_credito_errado_rejeita(pacote):
    pacote["media"] = [{
        "slot": "produto", "kind": "manufacturer_photo",
        "rights_status": "manufacturer_nominative",
        "source_url": "https://www.hisense.com.br/tv/qd6sf/",
        "author": "Hisense",
        "license": "Uso editorial nominativo (fabricante)",
        "credit_line": "Foto: Hisense",
        "verified_by": {"name": "Reinaldo", "role": "owner"},
        "verified_at": ONTEM,
    }]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_ai_generated_sem_consentimento_bloqueia_gate(pacote):
    pacote["media"] = [{
        "slot": "capa", "kind": "ai_generated",
        "rights_status": "generated_declared",
        "generated_by": "modelo-x", "generated_at": ONTEM,
        "prompt": "ilustracao editorial de smartphone fotografando a noite",
        "alt_text": "Ilustracao de smartphone fotografando a noite",
        "image_is_illustrative": True, "official_product_photo": False,
    }]
    pacote["gate_requirements"]["pending_items"] = []
    resumo = validate_intake(pacote)
    assert resumo["gate_eligible"] is False
    assert any("consentimento" in b for b in resumo["gate_blockers"])


def test_ai_generated_como_foto_oficial_rejeita(pacote):
    pacote["media"] = [{
        "slot": "capa", "kind": "ai_generated",
        "rights_status": "generated_declared",
        "generated_by": "modelo-x", "generated_at": ONTEM,
        "prompt": "ilustracao editorial de smartphone fotografando a noite",
        "alt_text": "Ilustracao", "image_is_illustrative": True,
        "official_product_photo": True, "owner_consent_ref": "lote-2026-12-21",
    }]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_brief_campos_do_dna_sao_opcionais_e_validados(pacote):
    pacote["brief"].update({
        "question": "Qual celular tem a melhor camera?",
        "contribution": "Compara sensores com fontes.",
        "brazil_context": "Precos em reais no Brasil.",
    })
    assert validate_intake(pacote)["idempotency_key"]
    pacote["brief"]["question"] = "x"
    with pytest.raises(IntakeError):
        validate_intake(pacote)
