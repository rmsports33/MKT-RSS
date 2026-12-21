"""Correcoes pos-revisao OpenCode do PR #150 + autoauditoria (21/12/2026)."""
from __future__ import annotations

import copy
import datetime
import json
from pathlib import Path

import pytest

from mkt_flow_p0.image_protocol import (
    LICENCA_FABRICANTE_NOMINATIVO, manufacturer_image_figure,
    validar_imagem_fabricante, validate_manufacturer_image, validate_resource,
)
from mkt_flow_p0.intake_contract import IntakeError, validate_intake

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "pautas" / "inbox" / "exemplo-evergreen-camera.intake.json"
ONTEM = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()


def _canonico(**kw):
    r = {
        "id": "fab-1", "source_page": "https://www.hisense.com.br/tv/qd6sf/",
        "image_url": "https://www.hisense.com.br/img/qd6sf.jpg",
        "author": "Hisense", "license": LICENCA_FABRICANTE_NOMINATIVO,
        "license_url": "https://www.hisense.com.br/tv/qd6sf/",
        "checked_at": ONTEM, "alt": "TV Hisense QD6SF",
        "caption": "Imagem: Hisense/Divulgação",
        "credit": "Imagem: Hisense/Divulgação",
    }
    r.update(kw)
    return r


@pytest.mark.parametrize("url", [
    "https://cdn.exemplo.com/fake.jpg",
    "https://http2.mlstatic.com/fake.jpg",
    "https://hisense.com.br.evil.example/x.jpg",
    "https://www.samsung.com/img/outro-fabricante.jpg",
])
def test_image_url_de_terceiro_rejeita(url):
    with pytest.raises(ValueError, match="IMAGE_FABRICANTE_ORIGEM_INVALIDA"):
        validar_imagem_fabricante(_canonico(image_url=url))


def test_homepage_e_autor_nao_canonico_rejeitam():
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_canonico(
            source_page="https://www.hisense.com.br/",
            license_url="https://www.hisense.com.br/"))
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_canonico(
            author="hisense", credit="Imagem: hisense/Divulgação",
            caption="Imagem: hisense/Divulgação"))


def test_checked_at_invalido_e_fragmento_rejeitam_porta_443_aceita():
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_canonico(checked_at="ontem"))
    with pytest.raises(ValueError):
        validar_imagem_fabricante(_canonico(
            image_url="https://www.hisense.com.br/img/qd6sf.jpg#x"))
    ok = _canonico(source_page="https://www.hisense.com.br:443/tv/qd6sf/",
                   license_url="https://www.hisense.com.br:443/tv/qd6sf/")
    assert validar_imagem_fabricante(ok)["author"] == "Hisense"


def test_legado_frouxo_rejeita():
    base = {
        "id": "fab-2", "image_url": "https://www.samsung.com/img/x.jpg",
        "fabricante": "Samsung", "credit": "Imagem: Samsung/Divulgação",
        "caption": "Imagem: Samsung/Divulgação",
        "license": "uso editorial nominativo",
        "origin_url": "https://www.samsung.com/br/produto/",
    }
    assert validate_manufacturer_image(base)["fabricante"] == "Samsung"
    for kw in ({"license": "nominativo"}, {"credit": "divulga"},
               {"image_url": "https://cdn.exemplo.com/fake.jpg"},
               {"origin_url": "https://www.samsung.com/"}):
        with pytest.raises(ValueError):
            validate_manufacturer_image({**base, **kw})


def test_figure_aceita_vocabulario_canonico():
    assert "Hisense" in manufacturer_image_figure(_canonico())


def test_ia_validate_resource_exige_proveniencia():
    base = {
        "id": "ia-1", "source_type": "ai_generated", "generated_by": "modelo-x",
        "generated_at": ONTEM, "prompt": "ilustracao editorial",
        "alt": "Ilustracao", "caption": "Imagem ilustrativa gerada por IA",
        "credit": "ConexoTech", "content_fit_review": "PASS",
        "owner_consent_ref": f"lote-{ONTEM}-capa",
    }
    assert validate_resource(base)["id"] == "ia-1"
    for kw in ({"generated_at": "data-invalida"},
               {"official_product_photo": True},
               {"owner_consent_ref": ""}):
        with pytest.raises(ValueError):
            validate_resource({**base, **kw})


@pytest.fixture()
def pacote():
    p = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    p["gate_requirements"]["pending_items"] = []
    return p


def _nominativo(**kw):
    m = {
        "slot": "capa", "kind": "manufacturer_photo",
        "rights_status": "manufacturer_nominative",
        "source_url": "https://www.hisense.com.br/tv/qd6sf/",
        "author": "Hisense", "license": LICENCA_FABRICANTE_NOMINATIVO,
        "credit_line": "Imagem: Hisense/Divulgação",
        "verified_by": {"name": "Reinaldo", "role": "owner"},
        "verified_at": ONTEM,
    }
    m.update(kw)
    return m


@pytest.mark.parametrize("kw", [
    {"source_url": "https://blog-exemplo.com/produto"},
    {"source_url": "https://www.samsung.com/br/produto/"},  # autor diverge
    {"source_url": "https://www.wanbo.example/produto", "author": "Wanbo",
     "credit_line": "Imagem: Wanbo/Divulgação"},  # fora do registry
])
def test_intake_nominativo_vinculado_ao_registry(pacote, kw):
    pacote["media"] = [_nominativo(**kw)]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_nominativo_sem_verificador_e_homepage_ok(pacote):
    # Calibragem 21/12/2026: divulgacao oficial com credito padrao.
    m = _nominativo(source_url="https://www.hisense.com.br/")
    del m["verified_by"], m["verified_at"]
    pacote["media"] = [m]
    validate_intake(pacote)


def test_sem_capa_bloqueia_gate(pacote):
    pacote["media"] = []
    resumo = validate_intake(pacote)
    assert resumo["gate_eligible"] is False
    assert any("capa" in b for b in resumo["gate_blockers"])


def test_licenca_stock_fora_do_registry_vira_aviso(pacote):
    # Calibragem 21/12/2026: aviso para registro, nao bloqueio.
    pacote["media"] = [{
        "slot": "capa", "kind": "stock_photo", "rights_status": "verified",
        "source_url": "https://example.com/foto", "author": "Autor",
        "license": "Licenca Inventada 9.9", "credit_line": "Foto: Autor",
        "verified_by": {"name": "Reinaldo", "role": "owner"},
        "verified_at": ONTEM,
        "license_evidence_url": "https://example.com/licenca",
    }]
    resumo = validate_intake(pacote)
    assert any("fora do registry" in w for w in resumo["warnings"])


def test_consentimento_curto_bloqueia_e_declaracoes_rotuladas(pacote):
    pacote["media"] = [{
        "slot": "capa", "kind": "ai_generated",
        "rights_status": "generated_declared", "generated_by": "modelo-x",
        "generated_at": ONTEM,
        "prompt": "ilustracao editorial de smartphone a noite",
        "alt_text": "Ilustracao", "image_is_illustrative": True,
        "official_product_photo": False, "owner_consent_ref": "xx",
    }]
    resumo = validate_intake(pacote)
    assert resumo["gate_eligible"] is False
    assert resumo["verified_by_verified"] is False
    assert resumo["owner_consent_verified"] is False
    pacote["media"][0]["owner_consent_ref"] = f"lote-{ONTEM}-capa-evergreen"
    assert validate_intake(pacote)["gate_eligible"] is True


def test_texto_600_rejeita_como_schema(pacote):
    pacote["media"] = [_nominativo(author="H" * 600)]
    with pytest.raises(IntakeError):
        validate_intake(pacote)


def test_registry_fabricantes_categorias_do_proprietario():
    from mkt_flow_p0.image_protocol import load_registry
    ms = load_registry()["manufacturer_sources"]
    assert len(ms) >= 60
    for dominio in ("motorola.com.br", "mi.com", "tcl.com", "jbl.com.br",
                    "lenovo.com", "intelbras.com", "tp-link.com", "logitech.com"):
        assert dominio in ms
    # Amazon e varejo/marketplace, nao pagina de fabricante.
    assert "amazon.com.br" not in ms
