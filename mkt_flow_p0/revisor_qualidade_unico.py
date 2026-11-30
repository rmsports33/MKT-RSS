"""Revisor Editorial Unico: avalia snapshot WordPress sem publicar nem aprovar.

Entrada: WP MCP posts_get(context=edit) + media_get + fontes e evidencias verificadas.
Nao consulta rede, nao inventa licencas nem substitui revisor humano.
A nota de prioridade 1..10 e intencionalmente independente deste parecer.
"""
from datetime import datetime, timezone
import hashlib
import json
import re
from html import unescape
from urllib.parse import urlparse

from mkt_flow_p0.gate_editorial_pos_ia import validar_saida
from mkt_flow_p0.editorial_voice_adapter import editorial_placeholder_signals

VERSAO = "conexo-article-quality/1"
HOST = "conexotech.com.br"
VALIDOS = {"VERIFICADO", "REPROVADO", "NAO_VERIFICADO"}
REQUIRED_CHECKS = (
    "versao", "titulo", "categoria", "capa", "licenca_imagem",
    "fontes", "alegacoes", "links_internos", "seo", "html",
    "revisao_substantiva", "visual_390", "visual_1440",
)
_RE_LINK = re.compile(r'href\s*=\s*["\x27](https?://[^"\x27]+)', re.I)
_RE_TAG = re.compile(r"<[^>]+>")


def _str(value):
    if isinstance(value, dict):
        return str(value.get("raw", value.get("rendered", "")) or "")
    return str(value or "")


def _txt(raw):
    return re.sub(r"\s+", " ", unescape(_RE_TAG.sub(" ", _str(raw)))).strip()


def _post(post):
    if isinstance(post, dict) and isinstance(post.get("data"), dict):
        return post["data"]
    return post


def _sha(post):
    # Excluir status e modified: pode-se publicar sem invalidar a revisao da versao.
    # Incluir tudo que influencia o parecer, especialmente corpo, categoria e capa.
    vals = {
        "id": post.get("id"), "author": post.get("author"),
        "type": post.get("type"), "date_gmt": post.get("date_gmt"), "title": _str(post.get("title")),
        "content": _str(post.get("content")),
        "excerpt": _str(post.get("excerpt")),
        "slug": post.get("slug"), "categories": post.get("categories"),
        "featured_media": post.get("featured_media"),
    }
    raw = json.dumps(vals, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _check(state, reason="", evidence=None):
    if state not in VALIDOS:
        raise ValueError("Estado de evidencia invalido")
    return {"estado": state, "motivo": reason, "evidencia": evidence or []}


def _evidence(evidences, name, fingerprint):
    """Um parecer humano apenas vale para a versao exata, com prova consultavel."""
    e = evidences.get(name)
    if not isinstance(e, dict):
        return _check("NAO_VERIFICADO", "evidencia_ausente")
    if e.get("fingerprint") != fingerprint:
        return _check("NAO_VERIFICADO", "evidencia_de_outra_versao")
    if not isinstance(e.get("referencias"), list) or not e["referencias"]:
        return _check("NAO_VERIFICADO", "referencias_ausentes")
    if not isinstance(e.get("reviewer"), str) or not e["reviewer"].strip():
        return _check("NAO_VERIFICADO", "revisor_ausente")
    if e.get("aprovado") is not True:
        return _check("REPROVADO", "revisao_nao_aprovada", e["referencias"])
    return _check("VERIFICADO", evidence=e["referencias"])


def avaliar_artigo(post, *, media=None, fontes=None, evidencias=None,
                   titulo_original_fonte=None, corpo_original_fonte=None):
    """Analisa rascunho real, sem fazer mutacoes. Faltas de prova falham fechado.

    fontes: [{url, verificada: bool, alegacoes: [str]}].
    evidencias: revisao_substantiva, visual_390 e visual_1440,
      com fingerprint, reviewer, aprovado e referencias.
    """
    post = _post(post)
    if not isinstance(post, dict) or type(post.get("id")) is not int:
        raise ValueError("Snapshot WordPress invalido: id ausente")
    evidencias = evidencias or {}
    fontes = fontes or []
    fingerprint = _sha(post)
    checks = {}
    checks["versao"] = _check("VERIFICADO", evidence=[fingerprint])
    title = _txt(post.get("title"))
    content = _str(post.get("content"))
    excerpt = _txt(post.get("excerpt"))
    links = _RE_LINK.findall(content)
    checks["titulo"] = _check(
        "VERIFICADO" if 20 <= len(title) <= 90 and not re.search(r"(?i)\b(titulo aqui|lorem ipsum)\b", title)
        else "REPROVADO", "titulo_ausente_ou_inadequado" if not (20 <= len(title) <= 90) else "")
    cat = post.get("categories") or []
    checks["categoria"] = _check("VERIFICADO" if isinstance(cat, list) and cat and 1 not in cat
                                 else "REPROVADO", "categoria_padrao_ou_ausente" if not cat or 1 in cat else "")
    capa_id = post.get("featured_media")
    checks["capa"] = _check("VERIFICADO" if type(capa_id) is int and capa_id > 0
                           else "REPROVADO", "sem_capa" if not capa_id else "")
    med = (media.get("data", media) if isinstance(media, dict) else {}) or {}
    desc = _txt(med.get("description"))
    alt = _txt(med.get("alt_text"))
    # Metadados com link de licença sao declaracoes, nao prova de direito.
    licenca_declarada = bool(
        re.search(r"https?://\S*(?:license|licen[cs]a)", desc, re.I)
        or re.search(r"https://creativecommons\.org/publicdomain/zero/1\.0(?:[/\s?#]|$)", desc, re.I)
    )
    licenca_provada = _evidence(evidencias, "licenca_imagem", fingerprint)
    # Generated illustrations have provenance/usage evidence, not a stock license URL.
    # Metadata alone never attests rights; the human record must identify this origin.
    ia_declarada = bool(re.search(r"(?:gerad[ao]|produzid[ao]).{0,100}(?:\bIA\b|ChatGPT|intelig[eê]ncia artificial)", desc, re.I))
    origem = evidencias.get("licenca_imagem")
    origem_ia = isinstance(origem, dict) and origem.get("tipo_origem") == "gerada_ia"
    if med.get("id") != capa_id or not alt or not (licenca_declarada or ia_declarada):
        checks["licenca_imagem"] = _check("REPROVADO", "mídia_sem_alt_origem_ou_licenca_declarada")
    elif ia_declarada and not licenca_declarada and not origem_ia:
        checks["licenca_imagem"] = _check("NAO_VERIFICADO", "proveniencia_ia_sem_atestado_especifico")
    else:
        checks["licenca_imagem"] = licenca_provada
    fontes_ok = [f for f in fontes if isinstance(f, dict) and f.get("verificada") is True
                 and isinstance(f.get("url"), str) and f["url"] in links and
                 isinstance(f.get("alegacoes"), list) and f["alegacoes"]]
    checks["fontes"] = _check("VERIFICADO" if len(fontes_ok) >= 1 else "NAO_VERIFICADO",
                              "fontes_primarias_nao_evidenciadas" if not fontes_ok else "",
                              [f["url"] for f in fontes_ok])
    if corpo_original_fonte and content:
        alerta = validar_saida(_txt(corpo_original_fonte), _txt(content))
        # A numeric/style detector is not a factual verifier. Only independently
        # attested, version-bound evidence can complete this quality dimension.
        if alerta["veredito"] != "SEM_ALERTAS":
            checks["alegacoes"] = _check("REPROVADO", ",".join(alerta["motivos"]),
                                         [alerta["veredito"]])
        else:
            checks["alegacoes"] = _evidence(evidencias, "alegacoes", fingerprint)
    else:
        checks["alegacoes"] = _check("NAO_VERIFICADO", "texto_original_para_confronto_ausente")
    internos = [link for link in links if urlparse(link).hostname in (HOST, "www." + HOST)]
    # Quantidade nao comprova nem reprova relevancia. Nao ha quota minima
    # nem limite numerico; a pertinencia e a decisao deliberada de nao linkar
    # dependem de evidencia humana vinculada ao fingerprint desta versao.
    checks["links_internos"] = _evidence(evidencias, "links_internos", fingerprint)
    slug = _str(post.get("slug"))
    checks["seo"] = _check(
        "VERIFICADO" if 20 <= len(slug) <= 100 and len(excerpt) >= 80 and
        len(content.split()) >= 250 else "NAO_VERIFICADO",
        "slug_resumo_ou_conteudo_insuficiente" if not (20 <= len(slug) <= 100 and len(excerpt) >= 80) else "")
    # Analise leve; nao faz parse DOM nem substitui verificacao visual.
    integrity = editorial_placeholder_signals(_txt(content))
    placeholders = bool(integrity["signals"]) or bool(re.search(r"\[LINK AFILIADO\]|FACHADA_VIDEO|lorem ipsum", content, re.I))
    h1 = bool(re.search(r"<h1(?:\s|>)", content, re.I))
    checks["html"] = _check("REPROVADO" if placeholders or h1 else "VERIFICADO",
                             "placeholder_ou_h1_no_corpo" if placeholders or h1 else "",
                             integrity["signals"])
    for name in ("revisao_substantiva", "visual_390", "visual_1440"):
        checks[name] = _evidence(evidencias, name, fingerprint)
    falhas = [key for key in REQUIRED_CHECKS if checks[key]["estado"] == "REPROVADO"]
    sem_prova = [key for key in REQUIRED_CHECKS if checks[key]["estado"] == "NAO_VERIFICADO"]
    veredito = ("BLOQUEADO" if falhas else
                "REVISAO_NECESSARIA" if sem_prova else
                "APTO_PARA_APROVACAO")
    return {
        "schema": VERSAO, "post_id": post["id"],
        "status_wp": post.get("status"),
        "fingerprint": fingerprint,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "checks": checks, "veredito": veredito,
        "bloqueios": falhas, "pendencias": sem_prova,
        "prioridade_1a10_nao_equivale_a_qualidade": True,
        "publicacao_autorizada": False,
        "observacao": "Apto para aprovacao nao e autorizacao de publicacao; gate e revisor humano independentes.",
    }


def diagnosticar_seo_geo_aeo(parecer, artigo, dossier=None, paginas_publicadas=None,
                             *, run_id=None):
    """Diagnóstico determinístico SEO/GEO/AEO dentro do Revisor Único.

    Não cria segundo revisor, não altera veredito, não aprova e não publica.
    Apenas anexa evidência rastreável ao mesmo parecer e à ASVE.
    """
    dossier = dossier if isinstance(dossier, dict) else {}
    paginas = paginas_publicadas if isinstance(paginas_publicadas, list) else []
    texto = _txt(artigo)
    article_hash = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    html = _str(artigo)
    areas = {"seo_tecnico": [], "aeo_resposta_direta": [], "geo_entidades_e_fontes": []}

    def add(area, code, status, evidence):
        areas[area].append({"code": code, "status": status, "evidence": str(evidence)[:500]})

    # SEO técnico — componentes já existentes no motor, sem crawler/rede.
    h1 = len(re.findall(r"<h1(?:\s[^>]*)?>", html, re.I))
    h2 = len(re.findall(r"<h2(?:\s[^>]*)?>", html, re.I))
    add("seo_tecnico", "h1_unico", "PASS" if h1 == 1 else "REVIEW_REQUIRED", f"h1={h1}")
    add("seo_tecnico", "h2_presente", "PASS" if h2 >= 1 else "REVIEW_REQUIRED", f"h2={h2}")
    titulo = re.search(r"<h1(?:\s[^>]*)?>(.*?)</h1>", html, re.I | re.S)
    titulo_txt = _txt(titulo.group(1)) if titulo else ""
    add("seo_tecnico", "titulo_descritivo",
        "PASS" if 20 <= len(titulo_txt) <= 90 else "REVIEW_REQUIRED",
        f"titulo_chars={len(titulo_txt)}")
    metadados = any(marker in html.lower() for marker in
                    ('<title', 'name="description"', 'rel="canonical"', 'schema.org'))
    add("seo_tecnico", "metadados_no_documento",
        "PASS" if metadados else "INFO",
        "metadados de página detectados" if metadados else "metadados ficam no WordPress/Rank Math")
    imagens = re.findall(r"<img(?:\s[^>]*)?>", html, re.I)
    sem_alt = [img for img in imagens if not re.search(r"\balt\s*=\s*[\"'][^\"']+[\"']", img, re.I)]
    add("seo_tecnico", "imagens_com_alt",
        "PASS" if imagens and not sem_alt else ("REVIEW_REQUIRED" if sem_alt else "INFO"),
        f"imagens={len(imagens)} sem_alt={len(sem_alt)}")
    internos = [u for u in re.findall(r"https?://[^\s)\]\"'>]+", html)
                if "conexotech.com.br" in urlparse(u).netloc]
    publicados = {str(p.get("url", "")).rstrip("/") for p in paginas if isinstance(p, dict)}
    nao_publicados = [u for u in internos if u.rstrip("/") not in publicados]
    add("seo_tecnico", "links_internos_publicados",
        "PASS" if not nao_publicados else "REVIEW_REQUIRED",
        f"internos={len(internos)} nao_publicados={len(nao_publicados)}; sem quota")

    # AEO — resposta direta, P/Q e consistência, sem gerar texto.
    inicio = texto[:260]
    direta = bool(re.search(r"\b(é|são|significa|consiste|permite|indica)\b", inicio, re.I))
    add("aeo_resposta_direta", "resposta_direta_no_inicio",
        "PASS" if direta else "REVIEW_REQUIRED", inicio[:160])
    perguntas = re.findall(r"<h2(?:\s[^>]*)?>(.*?\?)\s*</h2>", html, re.I | re.S)
    add("aeo_resposta_direta", " perguntas_e_respostas".strip(),
        "PASS" if perguntas else "INFO", f"h2_pergunta={len(perguntas)}")
    status_claims = [str(c.get("verification_status", "")) for c in dossier.get("claims", [])
                     if isinstance(c, dict)]
    incerto = [s for s in status_claims if s.upper() in {"PROJETADA", "ESTIMADA", "PRELIMINAR"}]
    add("aeo_resposta_direta", "declaracoes_condicionadas",
        "REVIEW_REQUIRED" if incerto else "PASS",
        f"claims_condicionadas={len(incerto)}; total_claims={len(status_claims)}")

    # GEO — entidades, fontes, citações e sustentação.
    fontes = [f for f in dossier.get("sources", []) if isinstance(f, dict)]
    completas = [f for f in fontes if f.get("url") and f.get("publisher") and f.get("published_at")]
    add("geo_entidades_e_fontes", "fontes_com_proveniencia",
        "PASS" if fontes and len(completas) == len(fontes) else "REVIEW_REQUIRED",
        f"fontes={len(fontes)} completas={len(completas)}")
    claims = [c for c in dossier.get("claims", []) if isinstance(c, dict)]
    ligadas = [c for c in claims if c.get("source_ids")]
    add("geo_entidades_e_fontes", "claims_com_fontes",
        "PASS" if claims and len(ligadas) == len(claims) else "REVIEW_REQUIRED",
        f"claims={len(claims)} ligadas={len(ligadas)}")
    dominios = {urlparse(str(f.get("url", ""))).netloc for f in fontes}
    citadas = [d for d in dominios if d and d in html]
    add("geo_entidades_e_fontes", "citacoes_no_texto",
        "PASS" if citadas else "REVIEW_REQUIRED",
        f"dominios={len(dominios)} citados={len(citadas)}")

    return {
        "schema": "conexo-editorial-seo-geo-aeo-diagnostic/1",
        "run_id": run_id,
        "article_sha256": article_hash,
        "areas": areas,
        "publication_authorized": False,
        "factual_approval": False,
    }


def verificar_versao(parecer, post_atual):
    """Impedir uso de parecer obsoleto mesmo se WordPress modified nao mudar."""
    return bool(isinstance(parecer, dict) and
                parecer.get("schema") == VERSAO and
                parecer.get("post_id") == _post(post_atual).get("id") and
                parecer.get("fingerprint") == _sha(_post(post_atual)))


def incorporar_analise_secundaria(parecer, artigo_markdown, recibo_asve, decisoes=None):
    """Integra ASVE ao Revisor Único sem criar outro revisor ou liberar publicação.

    P0 sempre exige correção e nova verificação da versão resultante. P1 exige
    decisão vinculada à versão; P2 é pauta futura e não bloqueia. O parecer
    principal é preservado em `veredito_revisao_principal`.
    """
    from mkt_flow_p0.editorial_secondary_analysis import (
        attach_to_unique_reviewer, validate_dispositions,
    )

    combinado = attach_to_unique_reviewer(parecer, recibo_asve, artigo_markdown)
    findings = recibo_asve.get("findings", [])
    p0 = [f["finding_id"] for f in findings if f.get("priority") == "P0"]
    p1 = [f["finding_id"] for f in findings if f.get("priority") == "P1"]
    p2 = [f["finding_id"] for f in findings if f.get("priority") == "P2"]
    decision_status = None
    if decisoes is not None:
        decision_status = validate_dispositions(recibo_asve, decisoes).get("status")

    combinado["veredito_revisao_principal"] = parecer.get("veredito")
    combinado["asve_p0_blockers"] = sorted(p0)
    combinado["asve_p1_decisions_required"] = sorted(p1)
    combinado["asve_p2_future_topics"] = sorted(p2)
    combinado["asve_decision_status"] = decision_status
    if p0 or (p1 and decision_status != "CLOSED"):
        combinado["veredito"] = "REVISAO_NECESSARIA"
        combinado["secondary_analysis_status"] = "EDITORIAL_DECISION_REQUIRED"
        combinado["pendencias"] = list(combinado.get("pendencias", [])) + [
            "asve_p0_requires_correction_and_version_recheck" if p0
            else "asve_p1_requires_version_bound_editorial_decision"
        ]
    else:
        combinado["secondary_analysis_status"] = (
            "NO_MATERIAL_FINDINGS" if not findings else
            "P2_BACKLOG_ONLY" if not (p0 or p1) else
            "DECISIONS_RECORDED"
        )
    combinado["publication_authorized"] = False
    combinado["publicacao_autorizada"] = False
    return combinado


def executar_revisao_com_asve(parecer_principal, artigo, dossie_evidencias,
                              paginas_publicadas, *, analyzer=None, decisoes=None,
                              origin_article_id=None, persist_future_topics=False,
                              topic_db_path=None, recibo_existente=None, diagnostico=None):
    """Orchestrate the existing primary review plus one independent ASVE pass.

    When analyzer is omitted, the opt-in adapter uses the current MKT-RSS
    provider and shared budget. This function is not called implicitly by
    article import or WordPress; the authorized orchestrator must invoke it.
    """
    from mkt_flow_p0.editorial_secondary_analysis import (
        analisar_com_provedor_editorial_existente,
        build_analysis_request, run_secondary_analysis, validate_analysis_result,
    )
    if recibo_existente is not None:
        request = build_analysis_request(artigo, dossie_evidencias, paginas_publicadas, diagnostico)
        recibo = validate_analysis_result(recibo_existente, request)
    else:
        callback = analyzer or analisar_com_provedor_editorial_existente
        recibo = run_secondary_analysis(
            artigo, dossie_evidencias, paginas_publicadas, callback, diagnostico
        )
    combinado = incorporar_analise_secundaria(
        parecer_principal, artigo, recibo, decisoes
    )
    if diagnostico is not None:
        combinado["seo_geo_aeo_diagnostic"] = diagnostico
    registered = []
    if persist_future_topics:
        if not isinstance(origin_article_id, str) or not origin_article_id.strip():
            raise ValueError("ASVE topic registration requires an origin article ID")
        from mkt_flow_p0.fila_pautas import registrar_topico_asve
        for finding in recibo.get("findings", []):
            if finding.get("priority") == "P2":
                registered.append(registrar_topico_asve(
                    finding["future_topic"],
                    origin_article_id=origin_article_id,
                    origin_article_sha256=recibo["article_sha256"],
                    finding_id=finding["finding_id"],
                    db_path=topic_db_path,
                ))
    return {
        "review": combinado,
        "secondary_analysis": recibo,
        "future_topics_registered": registered,
        "publication_authorized": False,
        "existing_provider_invoked": recibo_existente is None and analyzer is None,
        "analyzer_injected_by_orchestrator": analyzer is not None,
        "cached_receipt_used": recibo_existente is not None,
    }
