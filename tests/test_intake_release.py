"""Checklist de release: 4 itens, leitura e nenhuma assinatura."""
from mkt_flow_p0 import intake_release as rel

FP = "a" * 64
ACEITE = {"schema": "conexo-release-acceptance/1", "actor": "Reinaldo",
          "accepted_at": "2026-12-22T12:00:00Z", "reference": "painel-1",
          "version_sha256": FP}
POST = {"excerpt": {"raw": "x" * 70}}
CAPA_STOCK = {
    "caption": {"raw": "Foto: Fulano/Pexels"},
    "description": {"raw": "Origem: https://www.pexels.com/photo/x/ "
                           "Licenca: https://www.pexels.com/license/ "
                           "Credito: Fulano"}}
CAPA_PROPRIA = {"caption": {"raw": "Arte: ConexoTech"},
                "description": {"raw": "obra propria da ConexoTech"}}


def test_aceite_vinculado_a_versao():
    assert rel.verificar_aceite(ACEITE, FP)[0] is True
    assert rel.verificar_aceite({**ACEITE, "version_sha256": "b" * 64}, FP)[0] is False
    assert rel.verificar_aceite(None, FP)[0] is False


def test_quatro_itens_e_nunca_autoriza():
    r = rel.avaliar_release(POST, CAPA_STOCK, ACEITE, FP)
    assert r["passou"] == 4 and r["pronto_para_publicar"] is True
    assert r["publication_authorized"] is False


def test_arte_propria_e_avisada_mas_gate_nao_aceita():
    r = rel.avaliar_release(POST, CAPA_PROPRIA, ACEITE, FP)
    assert r["itens"]["imagem_origem"]["ok"] is False
    assert r["itens"]["imagem_origem"]["detalhe"]["obra_propria_declarada"] is True
    assert r["pronto_para_publicar"] is False


def test_sem_aceite_ou_seo_curto_nao_pronto():
    r = rel.avaliar_release({"excerpt": {"raw": "curto"}}, CAPA_STOCK, None, FP)
    assert r["itens"]["seo"]["ok"] is False
    assert r["itens"]["aceite_humano"]["ok"] is False
