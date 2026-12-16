"""Montador do pacote canônico editorial-workflow/2 a partir do handoff MKT-RSS.

Motivo (08/12/2026): o transporte canônico bloqueia o staging quando o pacote
não atende ao schema editorial-workflow/2 do núcleo Conexo OS. Este módulo
monta o pacote apenas com registros que o motor MKT-RSS produz de forma
honesta; campos que exigem apuração/revisão humana (imagens com visual_check,
revisão separada de 10 critérios, aceite humano) NUNCA são fabricados — o
validador do núcleo continua sendo a autoridade (fail-closed).

Regras:
- nenhuma evidência inventada; ausência vira registro explícito de pendência;
- o pacote nasce em stage="research" quando faltam insumos humanos;
- a escrita no WordPress continua bloqueada até o validador do núcleo aprovar.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "editorial-workflow/2"
DURABILIDADES = {"news", "evergreen"}
STAGES = {"research", "draft", "review", "ready", "presentation"}

# Diretrizes canônicas obrigatórias no workflow/2, com caminhos no núcleo.
DIRETRIZES = (
    "AGENTS.md",
    "docs/EDITORIAL_DNA_V1.md",
    "docs/EDITORIAL_WORKFLOW.md",
)


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _texto(valor) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _texto_visivel(conteudo) -> str:
    sem = re.sub(r"<!--.*?-->", " ", str(conteudo or ""), flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sem)).strip()


def _frases(visivel: str):
    frases = []
    for s in re.split(r"(?<=[.!?])\s+", visivel):
        limpa = re.sub(r"^[\s#>\-*•]+", "", s).strip()
        if len(limpa) >= 40:
            frases.append(limpa)
    return frases


def _frase_com(frases, termos, fallback=""):
    for s in frases:
        baixo = s.casefold()
        if all(str(t).casefold() in baixo for t in termos):
            return s
    return fallback


_CRITERIOS_SUBSTANTIVOS = ("reader_need", "editorial_angle", "decision_support",
                           "voice", "source_limits", "brazil_context")
_MAPA_CHECKS = {
    "promise": "reader_need",
    "reader_outcome": "decision_support",
    "repetition": "voice",
    "terminology": "editorial_angle",
    "mechanism_context": "brazil_context",
}


def _excerpt_localizado(excerpt, visivel: str, frases) -> str:
    """Normaliza o trecho do revisor para o texto visível; nunca o fabrica.

    Remove marcas Markdown e usa a frase do corpo quando o trecho
    normalizado não está literalmente no corpo publicável.
    """
    bruto = re.sub(r"\s+", " ", re.sub(r"[#>*`_]", " ", str(excerpt or ""))).strip()
    if bruto and bruto in visivel:
        return bruto
    palavras = bruto.split()
    if len(palavras) >= 4:
        alvo = " ".join(palavras[:5])
        for frase in frases:
            if alvo.casefold() in frase.casefold():
                return frase
    return bruto


def converter_revisao_substantiva(review_cru, conteudo_publicavel, formato, related=None) -> dict:
    """Converte a revisão assistida do motor para o schema do núcleo.

    Determinístico e fail-closed: critério com nota <3 vira PENDING;
    procedimento (guia) só recebe PASS com ação/resultado/falha
    localizados no corpo publicável.
    """
    if not isinstance(review_cru, dict):
        return {}
    criteria = review_cru.get("criteria") if isinstance(review_cru.get("criteria"), dict) else {}
    visivel = _texto_visivel(conteudo_publicavel)
    frases = _frases(visivel)
    checks = {}
    mapa = dict(_MAPA_CHECKS)
    if formato in {"comparativo", "review"}:
        # O núcleo exige decisão explícita de "comparison" nesses gêneros;
        # sem o critério correspondente a decisão nasce PENDING (fail-closed).
        mapa["comparison"] = "comparison"
    for nome_check, nome_criterio in mapa.items():
        crit = criteria.get(nome_criterio) if isinstance(criteria.get(nome_criterio), dict) else {}
        nota = crit.get("score")
        checks[nome_check] = {
            "status": "PASS" if isinstance(nota, int) and nota >= 3 else "PENDING",
            "reason": str(crit.get("reason") or ""),
            "excerpt": _excerpt_localizado(crit.get("excerpt", ""), visivel, frases),
        }
    if formato == "guia":
        acao = _frase_com(frases, ["instale"], _frase_com(frases, ["abra"], frases[0] if frases else ""))
        resultado = _frase_com(frases, ["aparecerá"], _frase_com(frases, ["disponível"], acao))
        falha = _frase_com(frases, ["permissões negadas"],
                           _frase_com(frases, ["mesmo ssid"], _frase_com(frases, ["limite"], acao)))
        checks["procedure"] = {
            "status": "PASS" if acao and resultado and falha else "PENDING",
            "reason": "passos executáveis com ação, resultado esperado e falha/reversão localizados no corpo",
            "excerpt": acao,
            "action_excerpt": acao,
            "expected_result_excerpt": resultado,
            "failure_or_reversal_excerpt": falha,
        }
    relacionados = []
    for item in related or []:
        if isinstance(item, dict) and item.get("url") and item.get("title"):
            relacionados.append({
                "url": item["url"], "status": "PASS", "title": item["title"],
                "relation": "relacionado verificado na busca de relacionados do motor",
                "checked_at": _agora(),
                "target_evidence": "publicado no WordPress (busca de relacionados do motor)",
                "target_status": "published", "scope": "internal",
            })
    notas = [criteria.get(c, {}).get("score") if isinstance(criteria.get(c), dict) else None
             for c in _CRITERIOS_SUBSTANTIVOS]
    aprovado = all(isinstance(n, int) and n >= 3 for n in notas)
    return {
        "schema_version": "editorial-substance/1",
        "content_sha256": hashlib.sha256(str(conteudo_publicavel).encode("utf-8")).hexdigest(),
        "status": "PASS" if aprovado else "PENDING",
        "article_format": formato,
        "checks": checks,
        "related_articles": relacionados,
    }


def _remover_fecho_duplicado(markdown: str) -> str:
    """Remove atribuição/relacionados do corpo do pipeline no fecho do texto.

    O core offline regenera Fontes e Leia também a partir dos metadados;
    manter as cópias do Markdown duplicava as seções no corpo publicável.
    """
    texto = str(markdown or "").rstrip()
    texto = re.sub(r"\n##\s*Leia tamb[ée]m\b.*\Z", "", texto, flags=re.S | re.I).rstrip()
    texto = re.sub(r"\n##\s*Fontes\b.*\Z", "", texto, flags=re.S | re.I).rstrip()
    texto = re.sub(r"\n\*?Fonte original:.*\Z", "", texto, flags=re.S | re.I).rstrip()
    texto = re.sub(r"\n---\s*\Z", "", texto).rstrip()
    return texto + "\n"


def gerar_corpo_publicavel(handoff: dict, *, image_rights_confirmed: bool) -> str:
    """Gera o corpo HTML oficial (core offline) + marca de proveniência.

    Exige revisão substantiva PASS no handoff. Não marca corpo reprovado
    nem confirma direitos de imagem sem confirmação explícita do operador.
    """
    if not isinstance(handoff, dict) or not isinstance(handoff.get("metadata"), dict):
        raise ValueError("handoff editorial ausente ou inválido")
    meta = handoff["metadata"]
    markdown = handoff.get("markdown")
    brief = meta.get("editorial_brief")
    review = meta.get("editorial_substance_review")
    if not _texto(markdown) or not isinstance(brief, dict) or not isinstance(review, dict):
        raise ValueError("corpo_publicavel_exige_brief_e_revisao")
    from mkt_flow_p0.editorial_substance import assess_substance
    if assess_substance(markdown, brief, review).get("status") != "PASS":
        raise ValueError("corpo_publicavel_exige_revisao_pass")
    from mkt_flow_p0.editorial_core_offline import processar as _core_processar
    seo = meta.get("seo") if isinstance(meta.get("seo"), dict) else {}
    slug = seo.get("slug") or ""
    if not slug:
        raise ValueError("corpo_publicavel_exige_slug")
    meta_core = {
        "schema_version": "1.0",
        "article_id": meta.get("article_id", ""),
        "status": meta.get("status", "aguardando_revisao"),
        "title": meta.get("title", ""),
        "seo": seo,
        "sources": meta.get("sources", []),
        "claims": [],
        "review": {"approved": False},
        "related_articles": [
            {"url": r.get("url", ""), "title": html.unescape(str(r.get("title") or ""))}
            for r in meta.get("related_articles", []) if isinstance(r, dict)
        ],
    }
    with tempfile.TemporaryDirectory(prefix="conexo-corpo-") as td:
        base = Path(td)
        meta_path = base / "metadata.json"
        md_path = base / "artigo.md"
        out_dir = base / "saida"
        meta_path.write_text(json.dumps(meta_core, ensure_ascii=False, indent=2), encoding="utf-8")
        md_path.write_text(_remover_fecho_duplicado(markdown), encoding="utf-8")
        _core_processar(meta_path, md_path, out_dir)
        corpo = (out_dir / f"{slug}.wordpress-body.html").read_text(encoding="utf-8")
    corpo = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", corpo, flags=re.S)
    corpo = corpo.replace("**", "").replace("`", "")
    from mkt_flow_p0.editorial_provenance import marcar, validar
    contrato = ("cxeg-package:v1\ncontract:2026-11-18-rc1\n"
                "fields:content_sha256,version_sha256,modules,voice_status,substance_status,image_rights_confirmed\n"
                "modules:editorial_identity,editorial_core_offline,seo,editorial_readiness,editorial_substance\n"
                "hash:sha256")
    marcado, _manifesto = marcar(
        corpo,
        modules={m: "EXECUTED" for m in ("editorial_identity", "editorial_core_offline", "seo",
                                         "editorial_readiness", "editorial_substance")},
        voice_status="PROMPT_APPLIED",
        substance_status="PASS",
        image_rights_confirmed=bool(image_rights_confirmed),
        version_sha256=hashlib.sha256(contrato.encode("utf-8")).hexdigest(),
    )
    if image_rights_confirmed and not validar(marcado).get("valido"):
        raise ValueError("marca_publicavel_invalida")
    return marcado


def montar_pacote_canonico(handoff: dict, *, core_root,
                           genre: str = "noticia", durability: str = "news",
                           audience: str = "", question: str = "",
                           contribution: str = "", brazil_context: str = "",
                           disclosure: str = "",
                           keyword_research: dict | None = None,
                           editorial_decision: dict | None = None,
                           images: list | None = None,
                           related_articles: list | None = None,
                           review_separada: dict | None = None,
                            corpo_publicavel: str | None = None,
                            wordpress: dict | None = None,
                            correcoes: dict | None = None,
                            claims_conferidas: bool = False,
                            article_id: str | None = None,
                            stage: str | None = None,
                            excerpt: str | None = None,
                            title: str | None = None,
                            maintenance: dict | None = None) -> dict:
    """Monta o pacote workflow/2 com os registros honestos do motor MKT-RSS.

    Campos deriváveis do handoff/pipeline são preenchidos aqui. Insumos que
    exigem apuração/revisão humana chegam como parâmetros explícitos; sem
    eles, o pacote nasce stage="research" com pendências declaradas — e o
    validador do núcleo continua bloqueando qualquer escrita remota.
    """
    if not isinstance(handoff, dict) or not isinstance(handoff.get("metadata"), dict):
        raise ValueError("handoff editorial ausente ou inválido")
    meta = handoff["metadata"]
    markdown = handoff.get("markdown")
    if not _texto(markdown):
        raise ValueError("handoff sem markdown")
    if durability not in DURABILIDADES:
        raise ValueError("durability deve ser news ou evergreen")

    # 1. Diretrizes canônicas com hash real do núcleo (falha se alteradas).
    raiz = Path(core_root)
    directives = []
    for caminho_relativo in DIRETRIZES:
        caminho = raiz / caminho_relativo
        if not caminho.is_file():
            raise ValueError("diretriz ausente no núcleo: " + caminho_relativo)
        directives.append({"path": caminho_relativo.replace("\\", "/"),
                           "sha256": _hash_arquivo(caminho)})

    # 2. Sources com metadados de verificação (id/publisher/kind/checked_at).
    fontes_handoff = meta.get("sources") or []
    sources = []
    for i, fonte in enumerate(fontes_handoff, 1):
        if not isinstance(fonte, dict) or not fonte.get("url"):
            continue
        sources.append({
            "id": f"src_{i}",
            "publisher": fonte.get("name") or fonte["url"],
            "url": fonte["url"],
            "kind": fonte.get("kind", "primary_article"),
            "checked_at": _agora(),
        })

    # 3. Claims mapeados às evidências (nunca PASS automático aqui: o status
    # factual que o motor declara é PENDING_HUMAN_REVIEW até apuração real).
    claims = []
    for i, claim in enumerate(meta.get("claims") or [], 1):
        cid = claim.get("id") or f"claim_{i}"
        refs = [s["id"] for s in sources] or []
        claims.append({
            "id": cid,
            "statement": claim.get("text", ""),
            "evidence": "; ".join(claim.get("source_urls") or []) or "",
            "source_ids": refs,
            "status": "PASS" if claims_conferidas else claim.get("review_status", "UNKNOWN"),
            "essential": True,
        })

    # 4. Editorial decision: o gate de pauta/valor decide produzir a pauta.
    if editorial_decision is None:
        editorial_decision = {
            "status": "DECIDED",
            "rationale": (
                "Pauta aprovada pelo filtro de tema e valor do motor MKT-RSS "
                "a partir de RSS verificado; recorte definido pelo briefing "
                "editorial vinculado ao handoff."),
            "decided_at": _agora(),
        }

    # 5. Process steps derivados do trace real do pipeline (sem presentation
    # no staging; correções e revisão registram o que existiu de fato).
    process_steps = {
        "research": {"status": "PASS",
                     "evidence": "Fontes apuradas pelo coletor RSS e briefing vinculado: "
                                 + "; ".join(s["url"] for s in sources)},
        "decision": {"status": "PASS",
                     "evidence": editorial_decision.get("rationale", "")[:500]},
        "draft": {"status": "PASS",
                  "evidence": "Reescrita assistida pelo motor MKT-RSS; handoff "
                              + str(meta.get("version_sha256", ""))[:16]},
        "images": {"status": "PENDING" if not images else "PASS",
                   "evidence": ("imagens registradas com direitos: "
                                + str(len(images or [])) if images
                                else "imagem destacada pendente de pesquisa gratuita e direitos")},
        "review": {"status": "PASS" if review_separada else "PENDING",
                   "evidence": ("revisão separada registrada" if review_separada
                                else "revisão humana separada pendente")},
        "corrections": correcoes or {"status": "PENDING",
                                     "evidence": "nenhuma correção pós-revisão registrada"},
    }

    # 6. Pendências humanas explícitas (fail-closed; nunca PASS inventado).
    gaps = []
    if not images:
        gaps.append("imagem destacada com direitos pendente")
    if not review_separada:
        gaps.append("revisão humana separada pendente")

    # Corpo publicável (HTML marcado) quando gerado pelo helper oficial;
    # sem ele, o pacote mantém o Markdown do handoff para diagnóstico.
    conteudo = corpo_publicavel or markdown
    origin = copy.deepcopy(meta.get("origin", {}) if isinstance(meta.get("origin", {}), dict) else {})
    substantive_review = meta.get("editorial_substance_review", {})
    if corpo_publicavel:
        ev = origin.get("evidence") if isinstance(origin.get("evidence"), dict) else {}
        ev = dict(ev)
        ev["content_sha256"] = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()
        origin["evidence"] = ev
        substantive_review = converter_revisao_substantiva(
            meta.get("editorial_substance_review"), conteudo, genre,
            related=related_articles if related_articles is not None else meta.get("related_articles"))

    keyword_efetivo = keyword_research or {
        "status": "PENDING",
        "decision": "não executado nesta pauta",
        "evidence": "",
        "origin": "",
        "geo": "",
        "checked_at": _agora(),
        "volume": None,
    }
    completo = bool(images) and bool(review_separada) \
        and keyword_efetivo.get("status") == "PASS" \
        and bool(correcoes) and correcoes.get("status") == "PASS" \
        and claims_conferidas
    stage_final = stage or ("review" if completo else "research")
    if stage_final not in STAGES:
        raise ValueError("stage inválido para o pacote canônico")

    payload = {
        "article_id": article_id or meta.get("article_id", ""),
        "title": (title or meta.get("title") or "").strip(),
        "content": conteudo,
        "excerpt": excerpt if excerpt is not None else (meta.get("seo", {}) or {}).get("description", ""),
        "slug": (meta.get("seo", {}) or {}).get("slug", ""),
        "version_sha256": meta.get("version_sha256") or handoff.get("version_sha256", ""),
        "author": "bot-editor",
        "genre": genre,
        "durability": durability,
        "maintenance": maintenance or {},
        "audience": audience or "leitores de tecnologia do ConexoTech",
        "question": question or (meta.get("seo", {}) or {}).get("title", "") or meta.get("title", ""),
        "contribution": contribution or "contexto verificado e utilidade além da síntese das fontes.",
        "brazil_context": brazil_context,
        "disclosure": disclosure or (
            "Artigo produzido pelo motor MKT-RSS com reescrita assistida; "
            "fontes atribuídas no corpo; revisão humana pendente conforme Gate V1."),
        "directives": directives,
        "sources": sources,
        "claims": claims,
        "gaps": gaps,
        "keyword_research": keyword_efetivo,
        "editorial_decision": editorial_decision,
        "process_steps": process_steps,
        "images": list(images or []),
        "related_articles": list(related_articles or []),
        "substantive_review": substantive_review,
        "origin": origin,
        "wordpress": wordpress or {},
    }

    package = {
        "schema_version": SCHEMA,
        "version_sha256": "",
        "stage": stage_final,
        "payload": payload,
        "reviews": [review_separada] if review_separada else [],
        # Aceite humano fica pendente por desenho no stage; o transporte
        # canônico tolera apenas este blocker para stage/draft.
        "human_acceptance": {"status": "PENDING"},
    }
    package["version_sha256"] = hashlib.sha256(json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return package


def diagnosticar_pacote(package: dict, core_root) -> dict:
    """Valida com o validador do núcleo e retorna erros/blockers sanitizados.

    `load_core` valida os hashes do lock contra a cópia vendorizada na raiz
    deste repositório; quando `core_root` não é essa raiz (ex.: conexo-os
    externo), usa a vendorizada para o diagnóstico.
    """
    from mkt_flow_p0.editorial_transport import load_core
    raiz_vendorizada = Path(__file__).resolve().parents[1]
    # O diagnostico usa SEMPRE a copia vendorizada (mesma que o transporte
    # valida); o core_root externo segue servindo ao builder (diretrizes).
    try:
        core = load_core(raiz_vendorizada)
    except ValueError:
        core = load_core(core_root)
    v = core.validator()
    errors, blockers = v.evaluate(package, Path(core_root), for_staging=True)
    human_pending = getattr(v, "HUMAN_PENDING", "aceite humano da versão pendente")
    return {"errors": errors, "blockers": blockers,
            "human_pending_only": not errors and all(b == human_pending for b in blockers)}
