"""Testes do calculador de pontuação v1 emendado (SCORING_CONTRACT_V1.md).

Emenda adotada por Reinaldo em 17/12/2026: consenso externo fora da nota
(peso zero, só complementar), pesos 22/17/16/17/16/12, rubricas e evidência
por componente obrigatórias. Inclui o exemplo do documento como simulação
rotulada com preços antigos datados (set/out 2026) — não são preços atuais
nem notas novas. Nenhum teste aprova nota, vídeo ou preço em nome do Reinaldo.
"""

import pytest

from mkt_flow_p0.scoring_contract import (
    FORMULA_VERSION,
    PESOS_SMARTPHONE,
    calcular_icb,
    calcular_pontuacao,
    nota_esperada,
    selo_icb,
)

PISO_OK = {
    "ficha_oficial": True,
    "video_aprovado": True,
    "preco_datado_ou_nao_divulgado": True,
}


def comp(subnota, origem="fabricante_oficial", **extra):
    base = {
        "subnota": subnota,
        "evidencia": "evidência registrada na pauta (exemplo)",
        "origem": origem,
        "fonte": "ficha oficial do fabricante",
        "link": "https://exemplo.invalid/ficha",
        "data": "2026-12-10",
        "faixa_rubrica": "forte (~8)",
    }
    base.update(extra)
    return base


def medido(subnota, **extra):
    base = {
        "origem": "medicao_canal",
        "fonte": "vídeo aprovado",
        "link": "https://exemplo.invalid/video",
        "medido_por": "Canal Exemplo",
    }
    base.update(extra)
    return comp(subnota, **base)


def componentes_exemplo():
    # Produto fictício, subnotas do exemplo do documento.
    return {
        "desempenho_medido": medido(8.5),
        "bateria_carregamento": medido(9.0),
        "tela": comp(8.0),
        "camera": comp(
            7.5,
            origem="avaliacao_audiovisual",
            fonte="vídeo aprovado",
            link="https://exemplo.invalid/video",
        ),
        "construcao_conectividade_recursos": comp(8.0),
        "software_suporte": comp(9.0),
    }


def consenso_3(notas=(8.0, 8.0, 8.0)):
    return [
        {
            "site": f"Site {i}",
            "nota": nota,
            "escala": 10,
            "link": f"https://exemplo.invalid/review-{i}",
            "data": "2026-12-10",
        }
        for i, nota in enumerate(notas, start=1)
    ]


# --- Pesos emendados e conta completa ---------------------------------------


def test_pesos_emendados_somam_100_sem_consenso():
    assert PESOS_SMARTPHONE == {
        "desempenho_medido": 0.22,
        "bateria_carregamento": 0.17,
        "tela": 0.16,
        "camera": 0.17,
        "construcao_conectividade_recursos": 0.16,
        "software_suporte": 0.12,
    }
    assert sum(PESOS_SMARTPHONE.values()) == pytest.approx(1.0)
    assert "consenso_externo" not in PESOS_SMARTPHONE


def test_conta_completa_pesos_emendados():
    r = calcular_pontuacao(
        componentes_exemplo(),
        piso_d5=PISO_OK,
        preco=2293.00,
        data_preco="2026-10-02",
        data_referencia="2026-10-02",
    )
    # 0,22*8,5 + 0,17*9 + 0,16*8 + 0,17*7,5 + 0,16*8 + 0,12*9 = 8,315 -> 8,3
    assert r["formula_version"] == FORMULA_VERSION
    assert r["tipo"] == "review"
    assert r["nota"] == 8.3
    assert r["cobertura"] == 1.0
    assert r["confianca"] == "alta"
    assert r["faltantes"] == []
    assert all(v == 1.0 for v in r["evidencia_por_componente"].values())


def test_consenso_peso_zero_nao_altera_nota_nem_cobertura():
    sem = calcular_pontuacao(componentes_exemplo(), piso_d5=PISO_OK)
    com = calcular_pontuacao(
        componentes_exemplo(), piso_d5=PISO_OK, consenso_fontes=consenso_3(notas=(5.0, 5.0, 5.0))
    )
    assert com["nota"] == sem["nota"] == 8.3
    assert com["cobertura"] == sem["cobertura"] == 1.0
    assert com["confianca"] == sem["confianca"]
    consenso = com["consenso_complementar"]
    assert consenso["peso_na_nota"] == 0.0
    assert consenso["eh_consenso"] is True
    assert consenso["media_complementar"] == 5.0


def test_renormalizacao_e_evidencia_por_componente():
    componentes = componentes_exemplo()
    componentes["software_suporte"] = None  # cobertura 88%
    r = calcular_pontuacao(componentes, piso_d5=PISO_OK)
    # (8,315 - 0,12*9) / 0,88 = 7,235 / 0,88 = 8,221... -> 8,2
    assert r["nota"] == 8.2
    assert r["cobertura"] == 0.88
    assert r["confianca"] == "média"
    assert r["faltantes"] == ["software_suporte"]
    assert r["evidencia_por_componente"]["software_suporte"] == 0.0
    assert r["evidencia_por_componente"]["camera"] == 1.0
    assert r["componentes"]["software_suporte"]["status"] == "não informado"
    # Sem preço: nota existe, ICB bloqueado.
    assert r["icb"]["icb"] is None
    assert r["icb"]["status"] == "bloqueado"


def test_confianca_media_cobertura_75_a_89():
    componentes = componentes_exemplo()
    componentes["camera"] = None  # cobertura 83%
    r = calcular_pontuacao(componentes, piso_d5=PISO_OK)
    assert r["cobertura"] == 0.83
    assert r["nota"] is not None
    assert r["confianca"] == "média"
    assert "camera" in r["faltantes"]


# --- Travas fail-closed -----------------------------------------------------


def test_cobertura_insuficiente_sem_nota_mesmo_com_piso_d5():
    componentes = componentes_exemplo()
    componentes["camera"] = None
    componentes["tela"] = None  # cobertura 67%
    r = calcular_pontuacao(componentes, piso_d5=PISO_OK, preco=1000, data_preco="2026-12-17")
    assert r["tipo"] == "ficha"
    assert r["nota"] is None
    assert r["confianca"] is None
    assert r["icb"]["icb"] is None
    assert any("cobertura" in m for m in r["motivos_sem_nota"])


def test_sem_piso_d5_sem_nota():
    piso = dict(PISO_OK, video_aprovado=False)
    r = calcular_pontuacao(componentes_exemplo(), piso_d5=piso, consenso_fontes=consenso_3())
    assert r["tipo"] == "ficha"
    assert r["nota"] is None
    assert any("video_aprovado" in m for m in r["motivos_sem_nota"])


def test_subnota_sem_evidencia_nao_entra():
    componentes = componentes_exemplo()
    componentes["tela"] = comp(8.0, evidencia="")
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_subnota_sem_fonte_link_data_nao_entra():
    componentes = componentes_exemplo()
    componentes["tela"] = comp(8.0, fonte="", link="", data=None)
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_origem_invalida_ou_ausente_rejeitada():
    componentes = componentes_exemplo()
    componentes["tela"] = comp(8.0, origem="testamos_nos")
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_medicao_sem_canal_rejeitada():
    componentes = componentes_exemplo()
    componentes["desempenho_medido"] = medido(8.5, medido_por=None)
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_avaliacao_qualitativa_acima_do_teto_da_rubrica_rejeitada():
    componentes = componentes_exemplo()
    componentes["camera"] = comp(
        9.0,
        origem="avaliacao_audiovisual",
        fonte="vídeo aprovado",
        link="https://exemplo.invalid/video",
    )
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_subnota_fora_da_faixa_rejeitada():
    componentes = componentes_exemplo()
    componentes["tela"] = comp(11.0)
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_consenso_como_componente_rejeitado():
    componentes = componentes_exemplo()
    componentes["consenso_externo"] = comp(8.0)
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes, piso_d5=PISO_OK)


def test_categoria_sem_tabela_rejeitada():
    with pytest.raises(ValueError):
        calcular_pontuacao(componentes_exemplo(), piso_d5=PISO_OK, categoria="tv")


# --- Consenso complementar (fora da nota) -----------------------------------


def test_consenso_menos_de_3_fontes_nao_e_consenso():
    r = calcular_pontuacao(
        componentes_exemplo(), piso_d5=PISO_OK, consenso_fontes=consenso_3()[:2]
    )
    consenso = r["consenso_complementar"]
    assert consenso["eh_consenso"] is False
    assert consenso["media_complementar"] is None
    assert len(consenso["fontes_validas"]) == 2
    assert r["nota"] == 8.3 and r["cobertura"] == 1.0


def test_consenso_fonte_sem_link_ou_data_nao_conta():
    fontes = consenso_3()
    fontes[2] = {"site": "Site 3", "nota": 9.0, "escala": 10, "link": "", "data": None}
    r = calcular_pontuacao(componentes_exemplo(), piso_d5=PISO_OK, consenso_fontes=fontes)
    assert r["consenso_complementar"]["eh_consenso"] is False
    assert r["nota"] == 8.3


def test_consenso_escala_convertida_complementar():
    fontes = [
        {"site": "A", "nota": 80, "escala": 100, "link": "https://exemplo.invalid/a", "data": "2026-12-01"},
        {"site": "B", "nota": 4, "escala": 5, "link": "https://exemplo.invalid/b", "data": "2026-12-01"},
        {"site": "C", "nota": 8, "escala": 10, "link": "https://exemplo.invalid/c", "data": "2026-12-01"},
    ]
    r = calcular_pontuacao(componentes_exemplo(), piso_d5=PISO_OK, consenso_fontes=fontes)
    assert r["consenso_complementar"]["media_complementar"] == 8.0
    assert r["nota"] == 8.3


def test_consenso_divergencia_expoe_faixa_sem_rebaixar_confianca():
    r = calcular_pontuacao(
        componentes_exemplo(),
        piso_d5=PISO_OK,
        consenso_fontes=consenso_3(notas=(6.0, 7.5, 9.0)),
    )
    assert r["cobertura"] == 1.0
    assert r["confianca"] == "alta"  # consenso não altera confiança na v1
    assert r["consenso_complementar"]["faixa"] == (6.0, 9.0)
    assert r["consenso_complementar"]["divergencia_alta"] is True


# --- ICB, selos e preço -----------------------------------------------------


@pytest.mark.parametrize(
    "delta,selo",
    [
        (0.50, "excelente pelo preço"),
        (0.49, "bom pelo preço"),
        (0.20, "bom pelo preço"),
        (0.19, "preço justo"),
        (0.0, "preço justo"),
        (-0.19, "preço justo"),
        (-0.20, "caro para o que entrega"),
        (-0.49, "caro para o que entrega"),
        (-0.50, "vale esperar"),
    ],
)
def test_selos_por_delta(delta, selo):
    assert selo_icb(delta) == selo


def test_nota_esperada_ancoras():
    assert nota_esperada(1500.0) == pytest.approx(7.0)
    # S26 FE a R$ 2.998,99 (17/12/2026): régua espera ~7,75 — expectativa, não nota.
    assert nota_esperada(2998.99) == pytest.approx(7.75, abs=0.01)


def test_icb_preco_sem_data_bloqueado():
    r = calcular_icb(8.5, 2293.00, data_preco=None, data_referencia="2026-10-02")
    assert r["status"] == "bloqueado"
    assert r["icb"] is None and r["selo"] is None


def test_icb_preco_nao_divulgado_bloqueado():
    r = calcular_icb(8.5, None, preco_nao_divulgado=True)
    assert r["status"] == "bloqueado"
    assert r["icb"] is None


def test_icb_preco_conflitante_bloqueado():
    r = calcular_icb(
        9.2,
        5600.75,
        data_preco="2026-09-26",
        data_referencia="2026-09-26",
        precos_vigentes=[5600.75, 6813.63],
    )
    assert r["status"] == "bloqueado"
    assert r["icb"] is None


def test_icb_preco_15_a_30_dias_confianca_rebaixada():
    r = calcular_icb(8.5, 2293.00, data_preco="2026-10-02", data_referencia="2026-10-20")
    assert r["status"] == "confianca_rebaixada"
    assert r["idade_preco_dias"] == 18
    assert r["icb"] == 8.1


def test_icb_preco_mais_de_30_dias_expirado_sem_selo():
    r = calcular_icb(8.5, 2293.00, data_preco="2026-10-02", data_referencia="2026-11-15")
    assert r["status"] == "expirado"
    assert r["icb"] is None and r["selo"] is None


def test_icb_limites_0_e_10():
    barato = calcular_icb(10.0, 500.0, data_preco="2026-12-17", data_referencia="2026-12-17")
    caro = calcular_icb(5.0, 20000.0, data_preco="2026-12-17", data_referencia="2026-12-17")
    assert barato["icb"] == 10.0
    assert caro["icb"] == 0.0
    assert caro["selo"] == "vale esperar"


# --- Exemplo do documento: simulação rotulada, preços antigos datados -------


@pytest.mark.parametrize(
    "produto,nota,preco,data,icb_esperado,selo_esperado",
    [
        ("Galaxy A57", 8.5, 2293.00, "2026-10-02", 8.1, "excelente pelo preço"),
        ("iPhone 17e", 8.1, 4049.00, "2026-09-27", 5.1, "preço justo"),
        ("Galaxy A37", 7.8, 1798.00, "2026-09-26", 6.8, "excelente pelo preço"),
    ],
)
def test_exemplo_documento_icb_simulado(produto, nota, preco, data, icb_esperado, selo_esperado):
    # Simulação com nota pública atual e preço antigo datado, na data da captura.
    # ICB não depende dos pesos: números do documento seguem coerentes na emenda.
    r = calcular_icb(nota, preco, data_preco=data, data_referencia=data)
    assert r["status"] == "ok", produto
    assert r["icb"] == icb_esperado, produto
    assert r["selo"] == selo_esperado, produto


def test_exemplo_documento_s26_ultra_bloqueado_por_conflito():
    # R$ 5.600,75 datado (26/09/2026) x R$ 6.813,63 sem data: ICB oficial bloqueado.
    r = calcular_icb(
        9.2,
        5600.75,
        data_preco="2026-09-26",
        data_referencia="2026-09-26",
        preco_conflitante=True,
    )
    assert r["status"] == "bloqueado"
    assert r["icb"] is None
    # Sem o conflito, a simulação do documento daria ICB 7,3.
    simulado = calcular_icb(9.2, 5600.75, data_preco="2026-09-26", data_referencia="2026-09-26")
    assert simulado["icb"] == 7.3
    assert simulado["selo"] == "excelente pelo preço"
