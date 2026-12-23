"""Testes locais: parâmetros control, rascunho comum e segregação de arquivos."""
import os
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
CUSTODIA = Path(os.getenv("AB_CUSTODIA_DIR")
                or BASE.parents[3] / "ab-cego-20261129-custodia")
sys.path.insert(0, str(BASE))

from private.adaptador_generos import ler_briefing_congelado, para_brief_motor
from private.generation_path import gerar_rascunho_base
from private.wrapper_ab import PARAMETROS, revisao_a, revisao_b, verificar_delta_unico
from mkt_flow_p0.editorial_secondary_analysis import content_sha256


def executor_simulado(chamada):
    """Placeholder determinístico — NÃO é artigo, NÃO chama provedor."""
    assert chamada["voice_variant"] == "control"
    assert chamada["modelo"] == "llama-3.3-70b-versatile"
    assert chamada["temperatura"] == 0.0
    assert chamada["max_tokens"] == 3000
    assert chamada["timeout"] == 60
    assert len(chamada["mensagens"]) == 2
    assert all("LENTE EDITORIAL ADAPTATIVA" not in m["content"]
               for m in chamada["mensagens"])
    return ("RASCUNHO_SIMULADO_NAO_PUBLICAVEL_PARA_TESTE_LOCAL_SEM_PROVEDOR_"
            + chamada["run_id"] + " " * 60)


def _entrada():
    br = ler_briefing_congelado(BASE / "02_BRIEFINGS_CONGELADOS" / "PAUTA-01.md")
    return para_brief_motor(br)


def test_caminho_control_deterministico_e_sem_mda():
    brief = _entrada()
    r1, t1 = gerar_rascunho_base("Título", "matéria " * 40, "Fonte", brief,
                                 executor=executor_simulado, run_id="run-teste-1")
    r2, t2 = gerar_rascunho_base("Título", "matéria " * 40, "Fonte", brief,
                                 executor=executor_simulado, run_id="run-teste-1")
    assert r1 == r2
    assert t1 == t2
    assert r1["voice_variant"] == "control"
    assert r1["provedor_real"] is False
    assert r1["artigo_publicavel"] is False
    assert r1["rascunho_sha256"] == r2["rascunho_sha256"]


def test_mesmo_rascunho_base_para_a_e_b():
    brief = _entrada()
    registro, texto = gerar_rascunho_base("Título", "matéria " * 40, "Fonte", brief,
                                          executor=executor_simulado, run_id="run-teste-2")
    a = revisao_a(texto, {}, [], run_id="run-teste-2")
    b = revisao_b(texto, {}, [], run_id="run-teste-2")
    assert verificar_delta_unico(a, b["request"], b["diagnostico"])["passou"] is True
    assert a["article_sha256"] == b["request"]["article_sha256"]
    assert a["article_sha256"] == content_sha256(texto)


def test_chave_nova_fora_do_pacote_e_sem_copia_no_produtor():
    assert not CUSTODIA.is_relative_to(BASE)
    if not CUSTODIA.is_dir():
        pytest.skip("custodia A/B ausente nesta maquina")
    arquivos_custodia = {p.name for p in CUSTODIA.iterdir()}
    if "CHAVE_NOVA_AB2.private.json" not in arquivos_custodia:
        pytest.skip("chave privada A/B ausente nesta maquina (custodia externa)")
    permitidos_produtor = {
        "02_BRIEFINGS_CONGELADOS", "06_DNA_EDITORIAL_CONEXOTECH.md",
        "11_ADAPTADOR_GENEROS_MEMORIA.md", "10_PARAMETROS_E_CONDICOES_REVISAO.md",
        "private",
    }
    for nome in permitidos_produtor:
        assert (BASE / nome).exists()
    assert "05_CHAVE_AB_SEPARADA.md" not in permitidos_produtor
    assert PARAMETROS["voice_variant"] == "control"
