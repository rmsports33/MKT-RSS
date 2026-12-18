"""Calculador determinístico de pontuação — Contrato de Pontuação v1 (emendado).

Implementa `conexo-os/docs/SCORING_CONTRACT_V1.md` com a emenda adotada por
Reinaldo em 17/12/2026: Nota ConexoTech 0–10 documental com pesos públicos
provisórios, Índice Custo-Benefício (ICB) separado e experimental, confiança
geral e evidência por componente.

Emenda v1, em resumo:
- Consenso externo FORA da nota: peso zero, apenas informação complementar
  com fontes atribuídas (consenso só com ≥3 fontes auditáveis).
- Pesos smartphone renormalizados sem consenso: desempenho 22%, bateria 17%,
  tela 16%, câmera 17%, construção/recursos 16%, software/suporte 12%.
- Rubricas obrigatórias: subnota exige evidência, origem declarada, fonte,
  link, data e faixa da rubrica. Avaliação qualitativa fundamentada sustenta
  no máximo 8,0; elogio genérico não vira número (componente ausente).
- Separação de origens: fabricante_oficial × medicao_canal ("medido por
  [canal]") × avaliacao_audiovisual × conclusao_documental. Nunca "testamos".

Módulo isolado e fail-closed: não altera rewriter, Gate, transporte nem fluxos
RSS; não escreve no WordPress; não aprova nem publica nada. Ausência de dados
impede nota/ICB sem sustentação, nunca um artigo informativo normal. LLM não
calcula nota — esta função pura calcula, a partir de insumos com evidência.

Regras centrais:
- Sem piso D5 ou com cobertura <75% dos pesos: sem nota (ficha/guia).
- Dado ausente é "não informado": sai da conta e renormaliza, nunca inventa ponto.
- Preço sem data, conflitante ou "não divulgado" bloqueia o ICB (não a nota).
  Preço com 15–30 dias rebaixa a confiança do ICB; com mais de 30 dias,
  ICB e selo saem até reconferência datada.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Optional, Sequence

FORMULA_VERSION = "scoring-v1"
CATEGORIA_PADRAO = "smartphone"

# Pesos smartphone v1 emendados (decisão P3 emendada), provisórios até a
# validação retroativa. Soma = 1.00. Consenso externo: peso zero (P2 emendada).
PESOS_SMARTPHONE: dict[str, float] = {
    "desempenho_medido": 0.22,
    "bateria_carregamento": 0.17,
    "tela": 0.16,
    "camera": 0.17,
    "construcao_conectividade_recursos": 0.16,
    "software_suporte": 0.12,
}
PESO_CONSENSO_EXTERNO = 0.0

# Origens declaradas da evidência (Seção 2.1 do contrato).
ORIGENS_VALIDAS = {
    "fabricante_oficial",
    "medicao_canal",
    "avaliacao_audiovisual",
    "conclusao_documental",
}
# Teto de subnota sustentada só por avaliação qualitativa fundamentada (rubrica).
TETO_AVALIACAO_QUALITATIVA = 8.0

COBERTURA_MINIMA_NOTA = 0.75
COBERTURA_CONFIANCA_ALTA = 0.90
CONSENSO_MIN_FONTES = 3  # só para chamar de consenso complementar
CONSENSO_DIVERGENCIA_ALTA = 3.0  # faixa (máx-mín) normalizada 0–10

# Âncoras do ICB, fórmula v1 experimental de smartphone (decisão P4),
# a calibrar na validação. Régua por categoria: nunca única para tudo.
ICB_PRECO_ANCORA = 1500.0
ICB_NOTA_ANCORA = 7.0
ICB_INCLINACAO = 2.5

# Expiração do preço no ICB (decisão P6).
PRECO_DIAS_CONFIANCA_PLENA = 14
PRECO_DIAS_VALIDADE_MAXIMA = 30


def _round1(valor: float) -> float:
    """Arredonda a 1 casa decimal, meio para cima (convenção editorial)."""
    return float(Decimal(str(valor)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _parse_data(valor: Any) -> Optional[date]:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        return date.fromisoformat(valor.strip()[:10])
    raise ValueError(f"data inválida: {valor!r}")


def selo_icb(delta: float) -> str:
    if delta >= 0.50:
        return "excelente pelo preço"
    if delta >= 0.20:
        return "bom pelo preço"
    if delta > -0.20:
        return "preço justo"
    if delta > -0.50:
        return "caro para o que entrega"
    return "vale esperar"


def nota_esperada(preco: float) -> float:
    """E(preço) da fórmula v1 experimental (smartphone). Preço positivo."""
    if preco is None or float(preco) <= 0:
        raise ValueError("preço deve ser positivo para calcular a nota esperada")
    return ICB_NOTA_ANCORA + ICB_INCLINACAO * math.log10(float(preco) / ICB_PRECO_ANCORA)


def calcular_icb(
    nota: Optional[float],
    preco: Optional[float] = None,
    *,
    data_preco: Any = None,
    data_referencia: Any = None,
    preco_conflitante: bool = False,
    precos_vigentes: Optional[Sequence[float]] = None,
    preco_nao_divulgado: bool = False,
) -> dict[str, Any]:
    """Calcula ICB + selo a partir de nota e preço datado. Fail-closed.

    Retorna dict com `status` em {"ok", "confianca_rebaixada", "bloqueado",
    "expirado"}; quando bloqueado/expirado, `icb` e `selo` são None e
    `motivo` explica a trava. Nunca estima preço nem nota.
    """
    base: dict[str, Any] = {
        "formula_version": FORMULA_VERSION,
        "icb": None,
        "selo": None,
        "delta": None,
        "nota_esperada": None,
        "status": "bloqueado",
        "motivo": None,
        "idade_preco_dias": None,
    }
    if nota is None:
        base["motivo"] = "sem nota: ICB não se aplica (ficha/guia)"
        return base
    if not (0.0 <= float(nota) <= 10.0):
        raise ValueError(f"nota fora da faixa 0–10: {nota!r}")

    valores = [float(p) for p in (precos_vigentes or []) if p is not None]
    if preco_conflitante or len(set(valores)) > 1:
        base["motivo"] = "preço conflitante: ICB bloqueado até resolução humana"
        return base
    if preco_nao_divulgado or preco is None:
        base["motivo"] = "preço não divulgado ou ausente: ICB bloqueado"
        return base
    if float(preco) <= 0:
        raise ValueError(f"preço deve ser positivo: {preco!r}")

    captura = _parse_data(data_preco)
    if captura is None:
        base["motivo"] = "preço sem data de captura: ICB bloqueado"
        return base
    referencia = _parse_data(data_referencia) or date.today()
    idade = (referencia - captura).days
    base["idade_preco_dias"] = idade
    if idade < 0:
        base["motivo"] = "data de captura do preço no futuro: ICB bloqueado"
        return base
    if idade > PRECO_DIAS_VALIDADE_MAXIMA:
        base["status"] = "expirado"
        base["motivo"] = (
            f"preço com {idade} dias (> {PRECO_DIAS_VALIDADE_MAXIMA}): "
            "ICB e selo retirados até reconferência datada"
        )
        return base

    esperada = nota_esperada(float(preco))
    delta = float(nota) - esperada
    base.update(
        icb=_round1(min(10.0, max(0.0, 5.0 + 3.0 * delta))),
        selo=selo_icb(delta),
        delta=round(delta, 4),
        nota_esperada=round(esperada, 4),
    )
    if idade > PRECO_DIAS_CONFIANCA_PLENA:
        base["status"] = "confianca_rebaixada"
        base["motivo"] = (
            f"preço com {idade} dias (> {PRECO_DIAS_CONFIANCA_PLENA}): "
            "confiança do ICB rebaixada"
        )
    else:
        base["status"] = "ok"
    return base


def _consenso_complementar(fontes: Optional[Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    """Valida o consenso complementar. Peso zero: nunca entra na nota.

    Só é chamado de consenso com ≥3 fontes auditáveis (site, nota, escala,
    link, data). Abaixo disso, devolve as fontes válidas como individuais
    atribuídas, sem média apresentada como consenso.
    """
    validas: list[dict[str, Any]] = []
    invalidas = 0
    for fonte in fontes or []:
        try:
            nota = float(fonte["nota"])
            escala = float(fonte.get("escala", 10))
            link = str(fonte.get("link") or "").strip()
            site = str(fonte.get("site") or "").strip()
            data_coleta = _parse_data(fonte.get("data"))
        except (KeyError, TypeError, ValueError):
            invalidas += 1
            continue
        if escala <= 0 or not (0.0 <= nota <= escala) or not link or not site or data_coleta is None:
            invalidas += 1
            continue
        validas.append(
            {
                "site": site,
                "nota": nota,
                "escala": escala,
                "nota_normalizada": round(nota / escala * 10.0, 4),
                "link": link,
                "data": data_coleta.isoformat(),
            }
        )
    resultado: dict[str, Any] = {
        "peso_na_nota": PESO_CONSENSO_EXTERNO,
        "eh_consenso": False,
        "media_complementar": None,
        "fontes_validas": validas,
        "fontes_invalidas": invalidas,
        "faixa": None,
        "divergencia_alta": False,
        "motivo": None,
    }
    if len(validas) < CONSENSO_MIN_FONTES:
        resultado["motivo"] = (
            f"{len(validas)} fonte(s) auditável(is) (< {CONSENSO_MIN_FONTES}): "
            "não é consenso; no máximo fontes individuais atribuídas"
        )
        return resultado
    normalizadas = [f["nota_normalizada"] for f in validas]
    faixa = (min(normalizadas), max(normalizadas))
    resultado.update(
        eh_consenso=True,
        media_complementar=round(sum(normalizadas) / len(normalizadas), 4),
        faixa=faixa,
        divergencia_alta=(faixa[1] - faixa[0]) >= CONSENSO_DIVERGENCIA_ALTA,
    )
    return resultado


def _piso_d5_ok(piso_d5: Any) -> tuple[bool, list[str]]:
    if isinstance(piso_d5, Mapping):
        faltantes = [
            nome
            for nome in ("ficha_oficial", "video_aprovado", "preco_datado_ou_nao_divulgado")
            if not piso_d5.get(nome)
        ]
        return (not faltantes, faltantes)
    return (bool(piso_d5), [] if piso_d5 else ["piso_d5"])


def _validar_componente(nome: str, entrada: Mapping[str, Any]) -> dict[str, Any]:
    """Valida evidência/rubrica de uma subnota presente. Fail-closed.

    Exige subnota 0–10, evidência, origem declarada, fonte, link e data.
    `medicao_canal` exige `medido_por`; `avaliacao_audiovisual` tem teto de
    8,0 (rubrica). Elogio genérico não chega aqui: é componente ausente.
    """
    try:
        subnota = float(entrada["subnota"])
    except (KeyError, TypeError, ValueError):
        raise ValueError(f"subnota ausente ou inválida em {nome}")
    if not (0.0 <= subnota <= 10.0):
        raise ValueError(f"subnota fora da faixa 0–10 em {nome}: {subnota!r}")
    evidencia = str(entrada.get("evidencia") or "").strip()
    origem = str(entrada.get("origem") or "").strip()
    fonte = str(entrada.get("fonte") or "").strip()
    link = str(entrada.get("link") or "").strip()
    data_evidencia = _parse_data(entrada.get("data"))
    if not evidencia:
        raise ValueError(f"subnota sem evidência em {nome}: ponto sem evidência não entra")
    if origem not in ORIGENS_VALIDAS:
        raise ValueError(
            f"origem inválida ou ausente em {nome}: {origem!r} "
            f"(válidas: {sorted(ORIGENS_VALIDAS)})"
        )
    if not fonte or not link or data_evidencia is None:
        raise ValueError(f"subnota sem fonte/link/data em {nome}: ponto sem fonte não entra")
    medido_por = str(entrada.get("medido_por") or "").strip() or None
    if origem == "medicao_canal" and not medido_por:
        raise ValueError(f"medição sem canal em {nome}: exige 'medido por [canal]'")
    if origem == "avaliacao_audiovisual" and subnota > TETO_AVALIACAO_QUALITATIVA:
        raise ValueError(
            f"avaliação qualitativa acima do teto da rubrica em {nome}: "
            f"{subnota} > {TETO_AVALIACAO_QUALITATIVA} exige medição ou evidência equivalente"
        )
    return {
        "subnota": subnota,
        "evidencia": evidencia,
        "origem": origem,
        "fonte": fonte,
        "link": link,
        "data": data_evidencia.isoformat(),
        "medido_por": medido_por,
        "faixa_rubrica": entrada.get("faixa_rubrica"),
    }


def calcular_pontuacao(
    componentes: Mapping[str, Optional[Mapping[str, Any]]],
    *,
    piso_d5: Any,
    consenso_fontes: Optional[Sequence[Mapping[str, Any]]] = None,
    preco: Optional[float] = None,
    data_preco: Any = None,
    data_referencia: Any = None,
    preco_conflitante: bool = False,
    precos_vigentes: Optional[Sequence[float]] = None,
    preco_nao_divulgado: bool = False,
    categoria: str = CATEGORIA_PADRAO,
) -> dict[str, Any]:
    """Calcula Nota + ICB + confiança/evidência a partir de subnotas com evidência.

    `componentes`: nome -> {"subnota": 0–10, "evidencia": str, "origem": uma de
    ORIGENS_VALIDAS, "fonte": str, "link": str, "data": data, opcional
    "medido_por": canal, "faixa_rubrica": str} ou None quando ausente
    ("não informado"). Consenso externo vem de `consenso_fontes` e tem peso
    zero: sai em `consenso_complementar`, nunca na conta.

    Fail-closed: sem piso D5 ou cobertura <75% => `nota` None e `tipo`
    "ficha" (artigo informativo segue possível sem pontuação). Subnota
    presente sem evidência/origem/fonte/link/data levanta ValueError.
    """
    if categoria != CATEGORIA_PADRAO:
        raise ValueError(
            f"categoria sem tabela de pesos na fórmula v1: {categoria!r} "
            "(só smartphone; outras categorias exigem nova versão do contrato)"
        )
    desconhecidos = set(componentes) - set(PESOS_SMARTPHONE)
    if desconhecidos:
        raise ValueError(
            f"componentes desconhecidos ou fora da nota v1: {sorted(desconhecidos)} "
            "(consenso_externo não é componente: use consenso_fontes, peso zero)"
        )

    detalhe: dict[str, dict[str, Any]] = {}
    soma_ponderada = 0.0
    cobertura = 0.0
    for nome, peso in PESOS_SMARTPHONE.items():
        entrada = componentes.get(nome)
        if entrada is None:
            detalhe[nome] = {
                "peso": peso,
                "subnota": None,
                "status": "não informado",
                "evidencia_cobertura": 0.0,
            }
            continue
        validado = _validar_componente(nome, entrada)
        soma_ponderada += peso * validado["subnota"]
        cobertura += peso
        detalhe[nome] = {
            "peso": peso,
            "status": "presente",
            "evidencia_cobertura": 1.0,
            **validado,
        }

    consenso = _consenso_complementar(consenso_fontes)
    cobertura = round(cobertura, 4)
    piso_ok, piso_faltantes = _piso_d5_ok(piso_d5)
    faltantes = [n for n, d in detalhe.items() if d["subnota"] is None]

    resultado: dict[str, Any] = {
        "formula_version": FORMULA_VERSION,
        "categoria": categoria,
        "tipo": "ficha",
        "nota": None,
        "confianca": None,
        "cobertura": cobertura,
        "componentes": detalhe,
        "evidencia_por_componente": {
            nome: d["evidencia_cobertura"] for nome, d in detalhe.items()
        },
        "consenso_complementar": consenso,
        "faltantes": faltantes,
        "piso_d5_cumprido": piso_ok,
        "motivos_sem_nota": [],
        "icb": None,
    }
    if not piso_ok:
        resultado["motivos_sem_nota"].append(
            "piso D5 não cumprido: " + ", ".join(piso_faltantes)
        )
    if cobertura < COBERTURA_MINIMA_NOTA:
        resultado["motivos_sem_nota"].append(
            f"cobertura {cobertura:.0%} < {COBERTURA_MINIMA_NOTA:.0%}: sem nota"
        )
    if resultado["motivos_sem_nota"]:
        resultado["icb"] = calcular_icb(None)
        return resultado

    nota = _round1(soma_ponderada / cobertura)
    confianca = "alta" if cobertura >= COBERTURA_CONFIANCA_ALTA else "média"
    resultado.update(
        tipo="review",
        nota=nota,
        confianca=confianca,
        icb=calcular_icb(
            nota,
            preco,
            data_preco=data_preco,
            data_referencia=data_referencia,
            preco_conflitante=preco_conflitante,
            precos_vigentes=precos_vigentes,
            preco_nao_divulgado=preco_nao_divulgado,
        ),
    )
    return resultado
