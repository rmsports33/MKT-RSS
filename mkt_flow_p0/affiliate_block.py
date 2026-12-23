#!/usr/bin/env python3
"""Gerador do bloco final de indicacao afiliada pelo motor MKT-RSS.

O texto NAO e escrito pelo agente: vem da Groq pela mesma pilha do redator
(rewriter._get_client + llm_client.chamar_json), com modelo, hash do
prompt e orcamento registrados. Falha de provedor ou validacao => bloqueio,
nunca texto inventado e nunca PASS.

Decisao do proprietario (11/12/2026): links curtos REAIS de afiliado sao
adotados quando fornecidos por programa oficial/API ou evidencia salva.
O modelo nunca inventa nem altera o token. Sem link verificado, o bloco sai
com placeholder apenas como pendencia de rascunho — nunca para publicar.
"""

import hashlib
import json
import re
import unicodedata
from typing import Any
from urllib.parse import urlsplit

# Adaptador unico direto: este consumidor nao passa mais pela fachada
# provider_budget (mesmos objetos que ela reexportava).
from mkt_flow_p0.llm_client import BUDGET, chamar_json, modelo_disponivel


TITULO_SECAO = "Onde comprar"
LINK_MARKER = "__LINK_AFILIADO_CURTO__"
# Apenas dominios curtos de programas oficiais ja homologados/configurados.
# Ampliar exige credencial do programa e registro explicito aqui.
HOSTS_CURTOS_AFILIADO = frozenset({"s.shopee.com.br"})
_TOKEN_RE = re.compile(r"^/[A-Za-z0-9_-]{4,}/?$")


def validar_link_curto_afiliado(url: str) -> bool:
    """True apenas para link curto HTTPS de programa homologado."""
    if not isinstance(url, str) or not url.strip() or url.strip() != url:
        return False
    if any(ord(c) < 32 or c.isspace() for c in url):
        return False
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in HOSTS_CURTOS_AFILIADO
                and not p.username and not p.password and p.port is None
                and not p.query and not p.fragment
                and bool(_TOKEN_RE.fullmatch(p.path or "")))
    except ValueError:
        return False


def _sem_acento(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", valor)
                   if unicodedata.category(c) != "Mn").casefold()


def montar_prompt_bloco(*, titulo: str, briefing: dict, limits: str,
                        fonte_nome: str, url_fonte: str,
                        link_afiliado_curto: str = "") -> str:
    """Instrucao para o provedor. O texto devolvido e que vira o bloco."""
    need = (briefing or {}).get("need", "")
    reader = (briefing or {}).get("reader", "")
    link = (link_afiliado_curto or "").strip()
    if link:
        regra_link = (
            "2. Escreva o link Markdown exatamente como "
            "[Ver oferta na Shopee](" + LINK_MARKER + "), uma unica vez. "
            "Nao escreva dominio nem token: o motor substitui o marcador "
            "pelo link curto verificado. Nunca invente URL."
        )
    else:
        regra_link = (
            "2. Use o placeholder [LINK AFILIADO: loja — produto] como "
            "PENDENCIA de rascunho. Nunca gere URL real: o link curto real "
            "so entra quando fornecido por programa oficial/API ou evidencia salva."
        )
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
        regra_link,
        "2b. Nao inclua nenhuma outra URL, dominio ou esquema perigoso.",
        "3. Deixe o aviso de comissao VISIVEL e junto do link: a ConexoTech pode receber comissao se o leitor comprar por ali.",
        "4. Afirme explicitamente que isso NAO altera o veredito, os contras nem as ressalvas ja apresentados.",
        "5. NAO invente preco, desconto, data de captura, medicacao propria, teste, benchmark ou experiencia de uso.",
        "6. diga que nao ha preco oficial divulgado pela fabricante ate a data do texto e que o leitor deve conferir valor e variante na loja.",
        "7. diga que nao ha medicao propria do produto. NAO mencione foto do produto.",
        "8. Sem HTML bruto. No maximo 2 paragrafos e 1200 caracteres.",
        "",
        "Responda JSON com as chaves: titulo_secao e texto_markdown (o Markdown do bloco inteiro).",
    ])


def validar_bloco(texto: str, link_afiliado_curto: str = "") -> dict:
    """Checagem fail-closed do que pode entrar no artigo.

    Com link curto fornecido: exatamente esse link, uma vez, sem placeholder
    e sem nenhuma outra URL. Sem link: placeholder pendente e nenhuma URL.
    """
    erros = []
    plano = _sem_acento(texto) if isinstance(texto, str) else ""
    if not isinstance(texto, str) or not texto.strip():
        return {"valido": False, "erros": ["texto_vazio"]}
    if not texto.lstrip().startswith("## " + TITULO_SECAO):
        erros.append("titulo_secao_ausente")
    link = (link_afiliado_curto or "").strip()
    urls = re.findall(r"https?://[^\s)\]\"'<>]+", texto)
    if link:
        if not validar_link_curto_afiliado(link):
            erros.append("link_curto_invalido")
        if "[LINK AFILIADO:" in texto:
            erros.append("placeholder_com_link_real")
        if urls != [link]:
            erros.append("link_curto_divergente_ou_ausente")
    else:
        if "[LINK AFILIADO:" not in texto:
            erros.append("placeholder_ausente")
        if urls or "www." in plano:
            erros.append("url_ou_esquema_presente")
    if re.search(r"(?i)\b(?:javascript|data|vbscript)\s*:", texto):
        erros.append("esquema_perigoso")
    if "comiss" not in plano:
        erros.append("disclosure_ausente")
    if "<" in texto or ">" in texto:
        erros.append("html_bruto")
    if "R$" in texto or re.search(r"\b\d+[,.]\d{2}\b", texto):
        erros.append("preco_inventado")
    if len(texto) > 1500:
        erros.append("bloco_muito_longo")
    return {"valido": not erros, "erros": erros,
            "link_modo": "curto_real_fornecido" if link else "placeholder_pendente"}


def gerar_bloco(*, titulo: str, briefing: dict, limits: str,
                fonte_nome: str = "", url_fonte: str = "",
                link_afiliado_curto: str = "") -> dict:
    """Chama a Groq pela pilha do motor. Nunca inventa texto se falhar."""
    from mkt_flow_p0.rewriter import _get_client, _modelo

    link = (link_afiliado_curto or "").strip()
    prompt = montar_prompt_bloco(titulo=titulo, briefing=briefing, limits=limits,
                                 fonte_nome=fonte_nome, url_fonte=url_fonte,
                                 link_afiliado_curto=link)
    if link and not validar_link_curto_afiliado(link):
        return {"status": "BLOQUEADO", "erro": "LINK_CURTO_INVALIDO",
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()}
    prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    client, erro = _get_client()
    if erro:
        return {"status": "BLOQUEADO", "erro": erro, "prompt_sha256": prompt_sha}
    modelo = modelo_disponivel(client, _modelo())
    messages = [
        {"role": "system", "content": (
            "Voce gera um unico bloco editorial de indicacao afiliada. "
            "Nao altera fatos nem inventa preco. Usa somente o link curto "
            "fornecido, sem inventar ou alterar o token."
        )},
        {"role": "user", "content": prompt},
    ]
    chamada = chamar_json(client, model=modelo, messages=messages,
                          temperature=0.2, max_tokens=600, timeout=60, budget=BUDGET)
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
    if link and isinstance(texto, str):
        texto = texto.replace(LINK_MARKER, link)
    checagem = (validar_bloco(texto, link_afiliado_curto=link)
                if isinstance(texto, str) else
                {"valido": False, "erros": ["texto_ausente"],
                 "link_modo": "curto_real_fornecido" if link else "placeholder_pendente"})
    if not checagem["valido"]:
        # Uma unica reparacao no mesmo orcamento: o provedor as vezes omite
        # o marcador ou inclui preco; corrigir apontando os erros, sem token.
        try:
            reparo = chamar_json(
                client, model=modelo,
                messages=messages + [
                    {"role": "assistant", "content": (corpo or "")[:12000]},
                    {"role": "user", "content": (
                        "A resposta anterior falhou na validacao do bloco (erros: " +
                        ", ".join(checagem["erros"]) + "). Reescreva SOMENTE o JSON "
                        "completo corrigindo: titulo exato, disclosure visivel, sem "
                        "preco/HTML/outras URLs" +
                        ("; marcador " + LINK_MARKER + " exatamente uma vez como "
                         "destino de link Markdown, sem digitar dominio nem token."
                         if link else
                         "; placeholder [LINK AFILIADO: loja — produto] presente.") +
                        " Sem texto fora do JSON.")},
                ], temperature=0, max_tokens=600, timeout=60, budget=BUDGET)
            if "response" in reparo:
                corpo_r = reparo["response"].choices[0].message.content
                dados_r = json.loads(re.sub(r"^```(?:json)?|```$", "",
                                            (corpo_r or "").strip(), flags=re.M))
                texto_r = dados_r.get("texto_markdown") if isinstance(dados_r, dict) else None
                if link and isinstance(texto_r, str):
                    texto_r = texto_r.replace(LINK_MARKER, link)
                if isinstance(texto_r, str):
                    checagem_r = validar_bloco(texto_r, link_afiliado_curto=link)
                    if checagem_r["valido"]:
                        texto, checagem = texto_r, checagem_r
        except Exception:
            pass
    if not checagem["valido"]:
        return {"status": "BLOQUEADO", "erro": "VALIDACAO_FALHOU",
                "erros": checagem["erros"], "prompt_sha256": prompt_sha, "modelo": modelo}

    return {
        "status": "PASS",
        "generation_status": "PASS",
        "texto_markdown": texto.strip(),
        "titulo_secao": TITULO_SECAO,
        "link_modo": checagem.get("link_modo"),
        "link_host": urlsplit(link).hostname if link else None,
        "modelo": modelo,
        "prompt_sha256": prompt_sha,
        "content_sha256": hashlib.sha256(texto.strip().encode("utf-8")).hexdigest(),
        "validacao": checagem,
        "provider_budget": dict(BUDGET.status()),
    }
