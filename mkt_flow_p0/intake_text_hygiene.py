"""Higiene textual deterministica: encoding, Unicode e pontuacao.

Aponta o que e ambiguo (mojibake, homoglifos, unidade sem espaco) e
normaliza so o que e seguro: NFC, BOM/zero-width/soft hyphen, controles,
NBSP/NB-hifen, espacos duplicados e espaco antes de pontuacao.
Nunca altera numeros, nomes de produto, URLs ou referencias.
"""
from __future__ import annotations

import re
import unicodedata

_MOJIBAKE = re.compile(r"Ã[\u0080-\u00bf]|Â[\u0080-\u00bf]|â€[\u0080-\u00bf]?|ï»¿")
_REPLACEMENT = "\ufffd"
_ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_SOFT_HYPHEN = "\u00ad"
_CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ESPACOS_ESPECIAIS = re.compile(r"[\u00a0\u2007\u202f]")
_HIFEN_ESPECIAL = "\u2011"
_MU_GREGO = re.compile(r"\u03bc(?=m)")
_REPETIDA = re.compile(r"([,;:!?])\1+|\.{2}(?!\.)")
_ESPACO_ANTES = re.compile(r"\s+([,.;:!?])")
_ESPACO_DUPLO = re.compile(r"(?<=\S) {2,}(?=\S)")
_SEM_ESPACO = re.compile(
    r"(?<=[a-zà-ÿ0-9])[!?](?=[A-ZÀ-Ý])|(?<=[,;:])(?=[A-Za-zÀ-ÿ])"
    r"|(?<=[a-zà-ÿ])\.(?=[A-ZÀ-Ý])")
_UNIDADE_COLADA = re.compile(r"(?<![\d,.])\b\d+(?:MP|GB|GHz|µm)\b")
_UNIDADE_MISTA = re.compile(r"\b\d+\s*[Mm][Pp]\b")
_DECIMAL_PONTO = re.compile(r"\d+\.\d+\s*(?:MP|µm|polegadas?|mm|cm|kg|GB)")

_CONFUSAVEIS = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d",
    "α": "a", "ε": "e", "ι": "i", "ν": "v", "ο": "o", "ρ": "p", "τ": "t",
}
_TETO_POR_REGRA = 20


def _linha(texto: str, pos: int) -> int:
    return texto.count("\n", 0, pos) + 1


def _trecho(texto: str, inicio: int, fim: int) -> str:
    return texto[max(0, inicio - 20):fim + 20].replace("\n", " ")[:160]


def _achados_texto(texto: str) -> list:
    achados = []
    contagem = {}

    def add(regra, severidade, pos, fim, sugestao):
        if contagem.get(regra, 0) >= _TETO_POR_REGRA:
            return
        contagem[regra] = contagem.get(regra, 0) + 1
        achados.append({"regra": regra, "severidade": severidade,
                        "linha": _linha(texto, pos),
                        "trecho": _trecho(texto, pos, fim),
                        "sugestao": sugestao})

    for m in re.finditer(re.escape(_REPLACEMENT), texto):
        add("HYG_REPLACEMENT_CHAR", "BLOCKER", m.start(), m.end(),
            "texto corrompido: recuperar a origem")
    for m in _MOJIBAKE.finditer(texto):
        add("HYG_MOJIBAKE", "BLOCKER", m.start(), m.end(),
            "suspeita de encoding trocado: reconverter UTF-8")
    for m in _ZERO_WIDTH.finditer(texto):
        add("HYG_ZERO_WIDTH", "WARN", m.start(), m.end(),
            "caractere invisivel: remover")
    for m in re.finditer(re.escape(_SOFT_HYPHEN), texto):
        add("HYG_SOFT_HYPHEN", "WARN", m.start(), m.end(), "hifen suave: remover")
    for m in _CONTROLE.finditer(texto):
        add("HYG_CONTROLE", "BLOCKER", m.start(), m.end(),
            "caractere de controle: remover")
    for m in _ESPACOS_ESPECIAIS.finditer(texto):
        add("HYG_ESPACO_ESPECIAL", "WARN", m.start(), m.end(),
            "espaco especial (NBSP/NNBSP): trocar por espaco comum")
    for m in re.finditer(re.escape(_HIFEN_ESPECIAL), texto):
        add("HYG_HIFEN_ESPECIAL", "WARN", m.start(), m.end(),
            "hifen nao quebravel: trocar por hifen comum")
    for i, ch in enumerate(texto):
        if ch in _CONFUSAVEIS:
            add("HYG_HOMOGLIFO", "BLOCKER", i, i + 1,
                f"caractere de outro alfabeto parecido com '{_CONFUSAVEIS[ch]}'")
    for m in _MU_GREGO.finditer(texto):
        add("HYG_MU_GREGO", "WARN", m.start(), m.end(),
            "usar o sinal de micro (µ), nao o mu grego (μ)")
    for m in _REPETIDA.finditer(texto):
        add("HYG_PONTUACAO_REPETIDA", "WARN", m.start(), m.end(),
            "pontuacao repetida")
    for m in _ESPACO_ANTES.finditer(texto):
        add("HYG_ESPACO_ANTES_PONTUACAO", "WARN", m.start(), m.end(),
            "remover espaco antes da pontuacao")
    for m in _ESPACO_DUPLO.finditer(texto):
        add("HYG_ESPACO_DUPLO", "WARN", m.start(), m.end(),
            "espaco duplicado entre palavras")
    for m in _SEM_ESPACO.finditer(texto):
        add("HYG_SEM_ESPACO", "WARN", m.start(), m.end(),
            "falta espaco depois da pontuacao")
    for m in _UNIDADE_COLADA.finditer(texto):
        add("HYG_UNIDADE_COLADA", "WARN", m.start(), m.end(),
            "separar numero e unidade (ex.: 50 MP)")
    for m in _UNIDADE_MISTA.finditer(texto):
        unidade = re.sub(r"^\d+\s*", "", m.group(0))
        if unidade != "MP":
            add("HYG_UNIDADE_MISTA", "WARN", m.start(), m.end(),
                "padronizar a unidade como MP")
    for m in _DECIMAL_PONTO.finditer(texto):
        add("HYG_DECIMAL_PONTO", "WARN", m.start(), m.end(),
            "em pt-BR o decimal usa virgula")
    if texto.startswith("\ufeff"):
        add("HYG_BOM", "WARN", 0, 1, "BOM no inicio: remover")
    if "\t" in texto:
        pos = texto.index("\t")
        add("HYG_TAB", "WARN", pos, pos + 1, "usar espacos, nao tab")
    return achados


def normalizar(texto: str) -> tuple:
    """Aplica so as correcoes seguras; devolve (texto, relatorio)."""
    texto = "" if texto is None else str(texto)
    achados = _achados_texto(texto)
    normalizado = unicodedata.normalize("NFC", texto.replace("\r\n", "\n"))
    normalizado = normalizado.lstrip("\ufeff")
    normalizado = _ZERO_WIDTH.sub("", normalizado)
    normalizado = normalizado.replace(_SOFT_HYPHEN, "")
    normalizado = _CONTROLE.sub("", normalizado)
    normalizado = _ESPACOS_ESPECIAIS.sub(" ", normalizado)
    normalizado = normalizado.replace(_HIFEN_ESPECIAL, "-")
    normalizado = _MU_GREGO.sub("\u00b5", normalizado)
    normalizado = _ESPACO_ANTES.sub(r"\1", normalizado)
    normalizado = _ESPACO_DUPLO.sub(" ", normalizado)
    contagem = {"BLOCKER": 0, "WARN": 0, "INFO": 0}
    for a in achados:
        contagem[a["severidade"]] += 1
    return normalizado, {
        "schema": "conexo-text-hygiene/1",
        "achados": achados,
        "counts": contagem,
        "mudou": normalizado != texto,
        "publication_authorized": False,
    }
