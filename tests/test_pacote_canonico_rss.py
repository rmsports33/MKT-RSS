"""Montador do pacote canônico workflow/2: registros honestos, fail-closed."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mkt_flow_p0.pacote_canonico_rss import (
    montar_pacote_canonico, diagnosticar_pacote, DIRETRIZES)


CORE_ROOT = Path(__file__).resolve().parents[2] / "conexo-os"
CORE_OK = CORE_ROOT.is_dir() and (CORE_ROOT / "AGENTS.md").is_file()

HANDOFF = {
    "markdown": "Artigo de teste com conteudo suficiente para o pacote canonico.\n\nSegundo paragrafo com contexto.",
    "version_sha256": "a" * 64,
    "metadata": {
        "article_id": "rss_abc123def456abc123def456abc123de",
        "title": "Titulo editorial do artigo de teste",
        "seo": {"title": "Titulo SEO", "description": "Meta desc", "slug": "titulo-editorial"},
        "sources": [{"name": "Fonte X", "url": "https://exemplo.com.br/x"}],
        "claims": [{"id": "claim_1", "text": "Fato declarado pela fonte",
                    "source_urls": ["https://exemplo.com.br/x"],
                    "review_status": "UNKNOWN"}],
        "origin": {"producer": "mkt_rss", "kind": "RSS_LIVE",
                   "evidence": {"generation_status": "PASS",
                                "content_sha256": "b" * 64}},
    },
}


@pytest.mark.skipif(not CORE_OK, reason="núcleo conexo-os não disponível")
def test_monta_pacote_com_registros_honestos():
    pacote = montar_pacote_canonico(HANDOFF, core_root=CORE_ROOT)
    assert pacote["schema_version"] == "editorial-workflow/2"
    assert pacote["stage"] == "research"  # sem insumos humanos, fail-closed
    payload = pacote["payload"]
    assert payload["origin"]["producer"] == "mkt_rss"
    assert payload["durability"] == "news"
    assert len(payload["directives"]) == 3
    assert payload["images"] == []  # nunca fabrica imagem
    assert pacote["reviews"] == []  # nunca fabrica revisão separada
    assert "imagem destacada com direitos pendente" in payload["gaps"]
    # Claims herdam status factual do motor (nunca PASS automático)
    assert payload["claims"][0]["status"] == "UNKNOWN"


def test_durability_invalida_rejeita():
    with pytest.raises(ValueError, match="durability"):
        montar_pacote_canonico(HANDOFF, core_root=CORE_ROOT, durability="sempre")


def test_handoff_sem_origem_rejeita():
    with pytest.raises(ValueError, match="handoff"):
        montar_pacote_canonico({"markdown": "x"}, core_root=CORE_ROOT)


@pytest.mark.skipif(not CORE_OK, reason="núcleo conexo-os não disponível")
def test_diagnostico_usa_validador_do_nucleo():
    pacote = montar_pacote_canonico(HANDOFF, core_root=CORE_ROOT)
    resultado = diagnosticar_pacote(pacote, CORE_ROOT)
    # Fail-closed: sem imagens/revisão/claims conferidos, o validador do
    # núcleo BLOQUEIA a escrita — e isso é o comportamento correto.
    assert resultado["human_pending_only"] is False
    assert resultado["blockers"], "núcleo deve bloquear pacote sem apuração/revisão/imagens"
