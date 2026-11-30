"""Adaptador de gêneros em memória — não altera os briefings congelados.

Converte o formato congelado (informativa / resposta_direta / entidades_fontes)
para o contrato de seis campos exigido por mkt_flow_p0.editorial_substance.
Nada é gravado em disco: a conversão existe apenas durante a execução.
"""
import re
from pathlib import Path

MAPA = {
    "informativa": "noticia",
    "resposta_direta": "guia",
    "entidades_fontes": "analise",
}


def ler_briefing_congelado(path):
    """Leitura somente; devolve os campos literais do briefing."""
    s = Path(path).read_text(encoding="utf-8")

    def campo(nome):
        m = re.search(rf"^- {re.escape(nome)}: (.+)$", s, re.M)
        if not m:
            raise ValueError(f"campo ausente: {nome}")
        return m.group(1).strip()

    def secao(inicio, fim=None):
        ini = s.index(inicio) + len(inicio)
        fim = s.index(fim, ini) if fim else len(s)
        return [l[2:].strip() for l in s[ini:fim].splitlines() if l.startswith("- ")]

    return {
        "id": Path(path).stem,
        "genero_congelado": campo("Gênero"),
        "tema": campo("Tema"),
        "objetivo": campo("Objetivo"),
        "publico": campo("Público"),
        "pergunta": campo("Pergunta central"),
        "data_referencia": campo("Data de referência"),
        "fontes": secao("## Fontes autorizadas", "## Fatos essenciais"),
        "fatos": secao("## Fatos essenciais", "## Restrições"),
        "restricoes": secao("## Restrições", "## Origem"),
    }


def para_brief_motor(br):
    """Converte em memória para o formato aceito pelo gerador.

    Todos os valores são extrações literais do briefing congelado;
    nenhum fato, público, recorte ou limite é inventado.
    """
    genero = br["genero_congelado"]
    if genero not in MAPA:
        raise ValueError(f"gênero congelado sem mapeamento: {genero}")
    return {
        "genre": MAPA[genero],
        "reader": br["publico"],
        "need": br["pergunta"],
        "angle": br["objetivo"],
        "contribution": " | ".join(br["fatos"]),
        "limits": " | ".join(br["restricoes"]),
    }
