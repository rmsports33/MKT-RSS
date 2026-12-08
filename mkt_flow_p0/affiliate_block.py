#!/usr/bin/env python3
"""Gerador do bloco final de indicacao afiliada pelo motor MKT-RSS.

O texto NAO e escrito pelo agente: vem da Groq pela mesma pilha do redator
(rewriter._get_client + provider_budget.chamar_json), com modelo, hash do
prompt e orcamento registrados. Falha de provedor ou validacao => bloqueio,
nunca texto inventado e nunca PASS.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

from mkt_flow_p0.editorial_versioning import calcular_content_sha256


TITULO_SECAO = "Onde comprar"


def _sem_acento(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", valor)
                   if unicodedata.category(c) != "Mn").casefold()


def montar_prompt_bloco(*, titulo: str, briefing: dict, limits: str,
                        fonte_nome: str, url_fonte: str) -> str:
    """Instrucao para o provedor. O texto devolvido e que vira o bloco."""
    need = (briefing or {}).get("need", "")
    reader = (briefing or {}).get("reader", "")
    return "\n".join([
        "Voce e o gerador de texto do motor MKT-RSS para o ConexoTech.",
        "Escreva SOMENTE o bloco final de indicacao de um review, em portugues brasileiro.",
        "",
        "Artigo: " + titulo[:200],
        "Fonte: " + (fonte_nome or "fonte primaria") + " " + (url_fonte or ""),
        "Necessidade do leitor: " + need[:600],
        "Leitor: " + reader[:400],
        "Limites ja declarados no artigo: " + (limits or "")[:700],
        "",
        "Regras inegociaveis:",
        "1. O bloco vai no FIM do artigo, depois da analise. Comeca com '## " + TITULO_SECAO + "'.",
        "2. Use exatamente o placeholder [LINK AFILIADO: loja — produto]. NUNCA gere URL, dominio ou link real.",
        "3. Deixe o aviso de comissao VISIVEL e junto do link: a ConexoTech pode receber comissao se o leitor comprar por ali.",
        "4. Afirme explicitamente que isso NAO altera o veredito, os contras nem as ressalvas ja apresentados.",
        "5. NAO invente preco, desconto, data de captura, medicacao propria, teste, benchmark ou experiencia de uso.",
        "6. diga que nao ha preco oficial divulgado pela fabricante ate a data do texto e que o leitor deve conferir valor e variante na loja.",
        "7. diga que nao ha medicao propria do produto. NAO mencione foto do produto.",
        "8. Sem HTML bruto. No maximo 2 paragrafos e 1200 caracteres.",
        "",
        "Responda JSON com as chaves: titulo_secao e texto_markdown (o Markdown do bloco inteiro).",
    ])


def validar_bloco(texto: str) -> dict[str, Any]:
    """Checagem fail-closed do que pode entrar no artigo."""
    erros = []
    plano = _sem_acento(texto)
    if not isinstance(texto, str) or not texto.strip():
        return {"valido": False, "erros": ["texto_vazio"]}
    if not texto.lstrip().startswith("## " + TITULO_SECAO):
        erros.append("titulo_secao_ausente")
    if "[LINK AFILIADO:" not in texto:
        erros.append("placeholder_ausente")
    if "comiss" not in plano:
        erros.append("disclosure_ausente")
    if "http" in plano or "www." in plano or "javascript:" in plano or "data:" in plano:
        erros.append("url_ou_esquema_presente")
    if "<" in texto or ">" in texto:
        erros.append("html_bruto")
    if "R$" in texto or re.search(r"\b\d+[,.]\d{2}\b", texto):
        erros.append("preco_inventado")
    if len(texto) > 1500:
        erros.append("bloco_muito_longo")
    return {"valido": not erros, "erros": erros}


def gerar_bloco(*, titulo: str, briefing: dict, limits: str,
                fonte_nome: str = "", url_fonte: str = "") -> dict[str, Any]:
    """Chama a Groq pela pilha do motor. Nunca inventa texto se falhar."""
    from mkt_flow_p0.rewriter import _get_client, _modelo
    from mkt_flow_p0.provider_budget import (BUDGET, chamar_json,
                                             modelo_disponivel)

    prompt = montar_prompt_bloco(titulo=titulo, briefing=briefing, limits=limits,
                                 fonte_nome=fonte_nome, url_fonte=url_fonte)
    prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    client, erro = _get_client()
    if erro:
        return {"status": "BLOQUEADO", "erro": erro, "prompt_sha256": prompt_sha}
    modelo = modelo_disponivel(client, _modelo())
    chamada = chamar_json(client, model=modelo, messages=[
        {"role": "system", "content": (
            "Voce gera um unico bloco editorial de indicacao afiliada. "
            "Nao altera fatos, nao inventa preco e nao gera links reais."
        )},
        {"role": "user", "content": prompt},
    ], temperature=0.2, max_tokens=600, timeout=60, budget=BUDGET)
    if "erro" in chamada:
        return {"status": "BLOQUEADO", "erro": chamada["erro"],
                "error_code": chamada.get("error_code"), "prompt_sha256": prompt_sha}

    raw = chamada.get("response")
    try:
        corpo = raw.choices[0].message.content
        dados = json.loads(re.sub(r"^```(?:json)?|```$", "", (corpo or "").strip(), flags=re.M))
    except (AttributeError, IndexError, TypeError, ValueError):
        return {"status": "BLOQUEADO", "erro": "RESPOSTA_INVALIDA",
                "prompt_sha256": prompt_sha, "modelo": modelo}

    texto = dados.get("texto_markdown") if isinstance(dados, dict) else None
    checagem = validar_bloco(texto) if isinstance(texto, str) else {
        "valido": False, "erros": ["texto_ausente"]}
    if not checagem["valido"]:
        return {"status": "BLOQUEADO", "erro": "VALIDACAO_FALHOU",
                "erros": checagem["erros"], "prompt_sha256": prompt_sha, "modelo": modelo}

    return {
        "status": "PASS",
        "generation_status": "PASS",
        "texto_markdown": texto.strip(),
        "titulo_secao": TITULO_SECAO,
        "modelo": modelo,
        "prompt_sha256": prompt_sha,
        "content_sha256": calcular_content_sha256(texto.strip()),
        "validacao": checagem,
        "provider_budget": dict(BUDGET.status()),
    }
