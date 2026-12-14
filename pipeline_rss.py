#!/usr/bin/env python3
"""
pipeline_rss.py — Orquestrador RSS → WP draft (P0, independência de plugin)
Fluxo: feed → gate pauta (content_filter) → full-text (extractor) →
       gate valor opt-in (M04.16D) → reescrita (rewriter) → capa
       (image_handler) → rascunho WP → rss_runs.

Uso: python pipeline_rss.py [--limit 2] [--fonte tecnoblog] [--dry-run]
Env (.env) carregado dentro do main() — nunca no import.
"""
import argparse
import hashlib
import json
import logging
import os
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("pipeline_rss")

# Import trace chain verification for Phase 2
from mkt_flow_p0.editorial_trace import verify_trace_chain

DB_PATH = Path(__file__).parent / "mkt_flow_p0.db"


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS rss_runs (
        id TEXT PRIMARY KEY, fonte TEXT, url TEXT, titulo_seo TEXT,
        palavras INTEGER, veredito TEXT, wp_post_id INTEGER, wp_link TEXT,
        custo_usd REAL DEFAULT 0, tokens_total INTEGER DEFAULT 0,
        created_at TEXT
    )""")
    # Migração suave se DB antigo não tem colunas novas
    try:
        con.execute("ALTER TABLE rss_runs ADD COLUMN custo_usd REAL DEFAULT 0")
    except Exception:
        pass
    try:
        con.execute("ALTER TABLE rss_runs ADD COLUMN tokens_total INTEGER DEFAULT 0")
    except Exception:
        pass
    con.commit()
    con.close()


def confirmar_readback_trilha(resultado: dict) -> bool:
    """A telemetry PASS requires the actual successful draft readback result."""
    return (
        isinstance(resultado, dict)
        and resultado.get("acao") == "publicado_rascunho"
        and resultado.get("status") == "draft"
        and type(resultado.get("post_id")) is int
        and resultado["post_id"] > 0
        and not resultado.get("erro")
    )


def classificar_resultado_wp(resultado: dict) -> str:
    """Only a confirmed WordPress draft counts as successful delivery."""
    if (isinstance(resultado, dict) and not resultado.get("erro")
            and resultado.get("post_id") and resultado.get("status") == "draft"):
        return "publicado_rascunho"
    return "falha"


def _diagnostic_ref(payload) -> str:
    """Stable, private diagnostic reference; never contains article text."""
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    return "pipeline-review-sha256:" + hashlib.sha256(encoded).hexdigest()


def _append_review_results(trace: dict, review_results: dict) -> None:
    """Append actual review diagnostics without implying editorial approval."""
    from mkt_flow_p0.editorial_trace import append_trace_event
    for stage, result in review_results.items():
        event = {
            "stage": stage,
            "module_id": "mkt-rss.pipeline-review",
            "module_version": "pipeline-review/1",
            "status": result["status"],
        }
        if result.get("evidence_ref"):
            event["evidence_ref"] = result["evidence_ref"]
        append_trace_event(trace, event)


# M04.16D — gate de valor no pipeline. Ativação explícita e desligada por
# padrão: sem GATE_PUBLICACAO_ENABLED o fluxo é idêntico ao anterior.
_GATE_PUBLICACAO_ENV = "GATE_PUBLICACAO_ENABLED"
_VALORES_LIGADOS = frozenset({"1", "true", "yes", "on"})


def gate_publicacao_ativo() -> bool:
    """True só com ativação explícita; qualquer outro valor mantém o gate off."""
    return os.getenv(_GATE_PUBLICACAO_ENV, "").strip().lower() in _VALORES_LIGADOS


def avaliar_gate_publicacao(titulo: str, texto: str, links: list) -> dict:
    """Roda gate_publicacao sobre o conteúdo extraído, fail-closed.

    Erro na validação vira BLOQUEADO: o pipeline nunca segue para a IA sem a
    prova de que o gate avaliou o conteúdo com sucesso.
    """
    from mkt_flow_p0.content_filter import gate_publicacao
    try:
        return gate_publicacao(titulo=titulo, texto=texto, links=links)
    except Exception as e:
        logger.warning(f"gate_publicacao falhou (fail-closed): {e}")
        return {
            "veredito": "BLOQUEADO",
            "criterios": [],
            "motivo": "erro_validacao_gate",
            "aviso": f"gate_publicacao não pôde avaliar o conteúdo: {e}",
        }


def processar_pacote_editorial(package, *, core_root, actor_id, intent="stage", publication_reference=None, operation_nonce=None, trace_run_id=None):
    """Conclusão supervisionada da pauta RSS; jamais certifica texto automaticamente."""
    from mkt_flow_p0.editorial_transport import publish_package
    payload = package.get("payload", {}) if isinstance(package, dict) else {}
    discovery = payload.get("discovery")
    if (not isinstance(discovery, dict) or not isinstance(discovery.get("pauta_id"), str)
            or len(discovery["pauta_id"]) != 32
            or any(c not in "0123456789abcdef" for c in discovery["pauta_id"])
            or not any(isinstance(s, dict) and s.get("url") == discovery.get("source_url")
                       for s in payload.get("sources", []))):
        return {"acao": "bloqueado", "erro": "origem da pauta RSS não corresponde às fontes apuradas"}
    return publish_package(package, core_root=core_root, actor_id=actor_id, intent=intent, operation_nonce=operation_nonce,
        trace_run_id=trace_run_id, publication_reference=publication_reference, wp_url=os.getenv("WP_URL", ""),
        wp_user=os.getenv("WP_USER", ""), wp_password=os.getenv("WP_APP_PASSWORD", ""))


def processar_item(item: dict, dry_run: bool = False, evidencias_aprovadas: dict = None, capturas_aprovadas: dict = None,
                   pacote_editorial=None, core_root=None, actor_id=None, contexto_complementar=None, handoff_only=False,
                   featured_media_id=None, media_rights_confirmed=False,
                   image_batch_used=None, image_batch_media_used=None,
                   origin_kind: str = "RSS_LIVE",
                   incluir_bloco_afiliado: bool = False,
                   link_afiliado_curto: str = "",
                   affiliate_product_image=None, affiliate_offer=None,
                   manufacturer_product_image=None,
                   editorial_feedback_inicial=None, rodadas_extras: int = 0,
                   max_tokens_reescrita: int = 2500) -> dict:
    """Processa RSS: rascunho WP, handoff offline ou bloqueio sem publicar.

    Oficial enriquecido: `editorial_feedback_inicial` (instrução editorial
    registrada, ex.: tutorial da pauta) vale para a 1ª tentativa;
    `rodadas_extras` (0-2, padrão 0) amplia o orçamento de revisão de
    forma explícita e auditável no `qualidade_editorial.desenvolvimento`.
    """
    if type(rodadas_extras) is not int or not 0 <= rodadas_extras <= 2:
        return {"acao": "bloqueado", "motivo": "rodadas_extras_invalidas", "escreveu": False}
    if type(max_tokens_reescrita) is not int or not 500 <= max_tokens_reescrita <= 8000:
        return {"acao": "bloqueado", "motivo": "max_tokens_invalido", "escreveu": False}
    if editorial_feedback_inicial is not None and (
            not isinstance(editorial_feedback_inicial, (str, dict))
            or len(str(editorial_feedback_inicial)) > 18000):
        return {"acao": "bloqueado", "motivo": "feedback_inicial_invalido", "escreveu": False}
    if incluir_bloco_afiliado and (link_afiliado_curto or "").strip():
        from mkt_flow_p0.affiliate_block import validar_link_curto_afiliado
        if not validar_link_curto_afiliado(link_afiliado_curto):
            return {"acao": "bloqueado", "motivo": "link_curto_afiliado_invalido",
                    "escreveu": False}
    if affiliate_product_image is not None:
        try:
            from mkt_flow_p0.image_protocol import validate_affiliate_image
            validate_affiliate_image(affiliate_product_image)
        except (ValueError, KeyError, TypeError):
            return {"acao": "bloqueado", "motivo": "imagem_afiliada_invalida",
                    "escreveu": False}
    if affiliate_offer is not None and not isinstance(affiliate_offer, dict):
        return {"acao": "bloqueado", "motivo": "evidencia_afiliada_invalida",
                "escreveu": False}
    if manufacturer_product_image is not None:
        try:
            from mkt_flow_p0.image_protocol import validate_manufacturer_image
            validate_manufacturer_image(manufacturer_product_image)
        except (ValueError, KeyError, TypeError):
            return {"acao": "bloqueado", "motivo": "imagem_fabricante_invalida",
                    "escreveu": False}
    if (featured_media_id is not None and image_batch_media_used is not None
            and featured_media_id in image_batch_media_used):
        # A one-image CLI input must not silently become multiple article covers.
        return {'acao':'bloqueado','motivo':'capa_repetida_no_lote',
                'escreveu':False}
    if pacote_editorial is not None:
        if handoff_only:
            return {"acao": "bloqueado", "erro": "handoff-only não aceita pacote de publicação"}
        discovery = pacote_editorial.get("payload", {}).get("discovery", {})
        if dry_run or discovery.get("source_url") != item.get("link"):
            return {"acao": "bloqueado", "erro": "dry-run não escreve; pauta deve corresponder ao pacote"}
        return processar_pacote_editorial(pacote_editorial, core_root=core_root, actor_id=actor_id)
    from mkt_flow_p0.content_filter import filtrar_item_rss, filtrar_conteudo, filtrar_por_tema
    from mkt_flow_p0.extractor import extrair_conteudo
    from mkt_flow_p0.rewriter import reescrever_materia, adicionar_atribuicao
    from mkt_flow_p0.image_handler import preparar_capa
    from mkt_flow_p0.format import markdown_para_html, sanitizar_url

    url_fonte = sanitizar_url(item.get("link", ""))
    # 1. Tema (whitelist tech) — antes de gastar rede/LLM
    tema = filtrar_por_tema(item.get("titulo", ""), item.get("resumo", ""))
    if tema["veredito"] == "BLOQUEADO":
        return {"acao": "bloqueado", "motivo": [tema["motivo"]], "termo": tema.get("termo",""), "url": url_fonte}

    gate = filtrar_item_rss({**item, "link": url_fonte})
    if gate["veredito"] == "BLOQUEADO":
        return {"acao": "bloqueado", "motivo": gate["categorias"], "url": url_fonte}

    ext = extrair_conteudo(url_fonte)
    if "erro" in ext:
        return {"acao": "falha", "motivo": ext["erro"], "url": url_fonte}
    if not ext.get("qualidade_ok"):
        return {"acao": "falha", "motivo": f"texto curto ({ext.get('palavras', 0)} palavras)", "url": url_fonte}

    # Revalida o corpo extraído (o excerpt do feed pode ser limpo e o corpo não)
    gate2 = filtrar_conteudo(ext.get("titulo", ""), (ext.get("texto") or "")[:4000])
    if gate2["veredito"] == "BLOQUEADO":
        return {"acao": "bloqueado", "motivo": gate2["categorias"], "url": url_fonte}

    # M04.16D: gate de valor opt-in, após a extração e antes da IA. Recebe o
    # título/texto extraídos e a URL da fonte como única evidência conhecida.
    if gate_publicacao_ativo():
        gate_valor = avaliar_gate_publicacao(
            ext.get("titulo") or item.get("titulo", ""),
            ext.get("texto") or "",
            [url_fonte] if url_fonte else [],
        )
        # Fail-closed: apenas APROVADO prossegue. Qualquer outro veredito
        # (REVISAR, BLOQUEADO, ou ausência de chave) interrompe o fluxo.
        if gate_valor.get("veredito") != "APROVADO":
            logger.info(f"gate_publicacao bloqueou {url_fonte}: {gate_valor.get('motivo') or gate_valor.get('veredito')}")
            return {
                "acao": "bloqueado",
                "motivo": gate_valor.get("motivo") or gate_valor.get("veredito") or "sem_valor_acrescentado",
                "criterios": gate_valor.get("criterios", []),
                "aviso": gate_valor.get("aviso", ""),
                "url": url_fonte,
            }

    if dry_run:
        return {"acao": "dry_run_ok", "palavras": ext["palavras"], "titulo": ext.get("titulo", "")}

    # Keywords reais (Autocomplete Google, grátis) — só após os gates passarem,
    # para não gastar autocomplete em item bloqueado. Falha aqui nunca trava a pauta.
    kws: list = []
    try:
        from mkt_flow_p0.seo import enriquecer_com_keywords
        kws = enriquecer_com_keywords(ext.get("titulo") or item.get("titulo", ""),
                                      categoria="", limit=8) or []
    except Exception as e:
        logger.warning(f"keywords puladas: {e}")
    # Registro honesto: sugestão observada NÃO é demanda nem PASS.
    from mkt_flow_p0.keyword_research import package_record
    keyword_record = package_record(kws)

    contexto_pesquisa = contexto_complementar
    if contexto_pesquisa is None and os.getenv("CONEXO_RSS_RESEARCH_FEEDS") == "1":
        from mkt_flow_p0.research_candidates import descobrir_fontes_candidatas
        try:
            contexto_pesquisa = descobrir_fontes_candidatas(
                ext.get("titulo") or item.get("titulo", ""), url_fonte,
                fonte_original=item.get("fonte", ""))
        except (ValueError, TypeError, OSError) as exc:
            logger.warning("Pesquisa RSS auxiliar indisponivel: %s", str(exc)[:100])
            contexto_pesquisa = None
    from mkt_flow_p0.editorial_development import plan_brief_with_provider, review_with_provider, ReviewProviderFailure
    from mkt_flow_p0.editorial_substance import assess_substance
    brief = item.get("editorial_brief")
    from mkt_flow_p0.editorial_substance import sugerir_genero
    genero_item = item.get("genero") or sugerir_genero(
        str(item.get("titulo", "")) + " " + str(item.get("resumo", "")))
    planning = "SUPPLIED" if brief is not None else "PENDING"
    if brief is None:
        try:
            brief = plan_brief_with_provider(ext.get("titulo") or item.get("titulo", ""),
                ext["texto"], genre=genero_item, research=contexto_pesquisa)
            planning = "PLANNED_WITH_PROVIDER"
        except ValueError:
            logger.warning("Briefing específico pendente; nova geração bloqueada")
    # Planning failure is not permission to spend a second call on unbriefed prose.
    from mkt_flow_p0.editorial_substance import normalize_brief
    try:
        brief = normalize_brief(brief)
        if brief["genre"] != genero_item:
            raise ValueError("gênero divergente")
    except (ValueError, TypeError):
        from mkt_flow_p0.editorial_trace import make_trace
        reason = "Briefing editorial ausente, inválido ou de gênero divergente; geração bloqueada"
        return {"acao": "falha", "motivo": reason, "url": url_fonte,
                "editorial_trace": make_trace(url_fonte, "", error=reason)}
    editorial_attempts = []
    feedback = editorial_feedback_inicial
    relacionados = []
    for attempt in range((2 + rodadas_extras) if brief is not None else 1):
        rw = reescrever_materia(ext.get("titulo") or item.get("titulo", ""), ext["texto"],
                                fonte_nome=item.get("fonte", ""), url_fonte=url_fonte,
                                keywords=kws, evidencias_aprovadas=evidencias_aprovadas,
                                contexto_complementar=contexto_pesquisa,
                                editorial_brief=brief, editorial_feedback=feedback,
                                max_tokens=max_tokens_reescrita,
                                genre=genero_item,
                                origin_kind=origin_kind,
                                incluir_bloco_afiliado=incluir_bloco_afiliado,
                                link_afiliado_curto=link_afiliado_curto)
        if "erro" in rw:
            from mkt_flow_p0.editorial_trace import make_trace
            trace = make_trace(url_fonte, "", error=rw["erro"])
            falha = {"acao": "falha", "motivo": rw["erro"], "url": url_fonte,
                     "editorial_trace": trace}
            bloco_falha = rw.get("bloco_afiliado") if isinstance(rw.get("bloco_afiliado"), dict) else None
            if bloco_falha:
                falha["bloco_afiliado"] = {k: bloco_falha.get(k) for k in (
                    "status", "erro", "error_code", "erros", "modelo",
                    "prompt_sha256", "validacao", "link_modo", "link_host")}
            return falha
        texto_final = adicionar_atribuicao(rw["texto_markdown"], item.get("fonte", ""), url_fonte)
        # Interligacao editorial padrao: apenas posts realmente publicados, nunca rascunhos.
        # Falha de rede = nenhum link, nao URLs inventadas nem bloqueio da geracao.
        related_mode = os.getenv("CONEXO_RSS_RELATED_LINKS")
        if (related_mode == "1" or (related_mode is None and
                os.getenv("WP_URL", "").rstrip("/") == "https://conexotech.com.br")):
            from mkt_flow_p0.related_posts import buscar_relacionados_wordpress, anexar_relacionados
            if attempt == 0:
                relacionados = buscar_relacionados_wordpress(
                    rw["titulo_seo"], "https://conexotech.com.br", timeout=5)
            if relacionados:
                texto_final = anexar_relacionados(texto_final, relacionados)
        if isinstance(rw.get("editorial_handoff"), dict):
            from mkt_flow_p0.editorial_identity import (
                atualizar_handoff_revisao, validar_handoff_chatgpt)
            try:
                validar_handoff_chatgpt(rw["editorial_handoff"])
            except ValueError:
                return {"acao": "falha", "motivo": "handoff_editorial_invalido",
                        "url": url_fonte, "escreveu": False}
            try:
                rw["editorial_handoff"] = atualizar_handoff_revisao(
                    rw["editorial_handoff"], texto_final, related_articles=relacionados,
                    featured_media_id=featured_media_id,
                    media_rights_confirmed=media_rights_confirmed,
                    affiliate_product_image=affiliate_product_image,
                    affiliate_offer=affiliate_offer,
                    manufacturer_product_image=manufacturer_product_image,
                    db_path=str(DB_PATH) if DB_PATH else None)
            except ValueError as exc:
                # Never retain the original handoff after the final Markdown changed.
                # Otherwise a successful artifact could refer to a different article.
                # Códigos do versionamento são seguros; conteúdo e segredos, não.
                logger.warning("Handoff não versionado: %s", exc, exc_info=True)
                return {"acao": "falha", "motivo": "handoff_version_update_failed",
                        "url": url_fonte, "escreveu": False}
            if rw["editorial_handoff"]["markdown"] != texto_final:
                return {"acao": "falha", "motivo": "handoff_content_mismatch",
                        "url": url_fonte, "escreveu": False}
        review = None
        review_diagnostic = "NOT_RUN_NO_BRIEF" if brief is None else "NOT_RUN_NO_VALID_HANDOFF"
        review_failure_code = None
        if brief is not None and isinstance(rw.get("editorial_handoff"), dict):
            from mkt_flow_p0.editorial_identity import validar_handoff_chatgpt, vincular_avaliacao_substantiva
            review_stage = "validate_handoff"
            try:
                validar_handoff_chatgpt(rw["editorial_handoff"])
                review_stage = "provider_review"
                review = review_with_provider(texto_final, brief)
                review_stage = "attach_review"
                rw["editorial_handoff"] = vincular_avaliacao_substantiva(
                    rw["editorial_handoff"], brief, review,
                    db_path=str(DB_PATH) if DB_PATH else None)
                review_diagnostic = "REVIEW_ATTACHED"
            except ValueError as exc:
                if review_stage == "provider_review" and isinstance(exc, ReviewProviderFailure):
                    review_failure_code = exc.code
                review_diagnostic = {
                    "validate_handoff": "HANDOFF_INVALID",
                    "provider_review": "PROVIDER_REVIEW_FAILED",
                    "attach_review": "REVIEW_ATTACHMENT_FAILED",
                }[review_stage]
                # Never mark a detached/invalid critique as successful.
                review = None
                logger.warning("Revisão substantiva pendente; etapa=%s", review_diagnostic)
        assessment = assess_substance(texto_final, brief, review)
        if review_diagnostic == "REVIEW_ATTACHED" and not assessment["review_valid"]:
            review_diagnostic = "REVIEW_CONTENT_INVALID"
        editorial_attempts.append({"attempt":attempt+1, "assessment":assessment,
                                   "review_diagnostic":review_diagnostic,
                                   "review_failure_code":review_failure_code})
        if assessment["status"] == "PASS" or not assessment["review_valid"]:
            break
        feedback = review["criteria"]
    html = markdown_para_html(texto_final)

    # Imagens externas e extraídas do RSS não são autorizadas automaticamente.
    # A pesquisa gratuita é opt-in, sem upload nem escrita WordPress.
    plano_imagem = {"status": "PESQUISA_NAO_EXECUTADA",
                    "proxima_etapa": "BUSCAR_BANCO_GRATUITO"}
    # Handoff-only blocks WP writes, not free image research. Protocol always runs.
    from mkt_flow_p0.image_protocol import plan_image, reserve_image_candidate
    if image_batch_used is None:
        plano_imagem = plan_image(rw['titulo_seo'],offline=False)
    else:
        plano_imagem = plan_image(rw['titulo_seo'], offline=False,
                                 used_image_identifiers=image_batch_used)
        # Reserve only documented catalog resources. Pending stock candidates
        # require license/content-fit checks; never treat them as approved media.
        reserve_image_candidate(plano_imagem,image_batch_used)
    # Qualquer candidata permanece pendente de licença/atribuição e de
    # revisão 1440px desktop / 390px celular. Não altera hash do artigo.
    # Diagnostico de prontidao nao bloqueia o armazenamento de rascunhos;
    # sinaliza lacunas antes da revisao humana e NUNCA autoriza publicacao.
    from mkt_flow_p0.editorial_readiness import avaliar_prontidao_editorial
    qualidade_editorial = avaliar_prontidao_editorial(
        rw.get("editorial_handoff"), html=html,
        genero=genero_item,
        featured_media_id=featured_media_id,
        direitos_imagem_confirmados=media_rights_confirmed,
        verified_related_urls=[x["url"] for x in relacionados])

    bloco_diag = rw.get("bloco_afiliado") if isinstance(rw.get("bloco_afiliado"), dict) else {}
    qualidade_editorial["desenvolvimento"] = {"planning":planning,"attempts":editorial_attempts,
        "outcome":assessment["status"],"human_acceptance":"PENDING",
        "genero_sugerido":genero_item,
        "feedback_inicial": editorial_feedback_inicial is not None,
        "rodadas_extras": rodadas_extras,
        "max_tokens_reescrita": max_tokens_reescrita,
        "afiliado": {"incluido": bool(incluir_bloco_afiliado),
                     "link_modo": bloco_diag.get("link_modo"),
                     "link_host": bloco_diag.get("link_host"),
                     "imagem_afiliada": affiliate_product_image is not None,
                     "imagem_fabricante": manufacturer_product_image is not None,
                     "oferta": affiliate_offer},
        "fontes_complementares": len(contexto_pesquisa.get("sources", [])) if isinstance(contexto_pesquisa, dict) else 0}

    # C19: nunca considerar a ausencia de alertas como aprovacao factual.
    # A integracao do contrato de evidencias permanece obrigatoria.
    from mkt_flow_p0.gate_editorial_pos_ia import validar_saida
    try:
        auditoria_pos_ia = validar_saida(ext["texto"], rw["texto_markdown"])
    except Exception as exc:
        logger.warning("Gate editorial pos-IA falhou: %s", exc)
        auditoria_pos_ia = {"veredito": "BLOQUEADO", "motivos": ["erro_gate_pos_ia"]}
    # SEM_ALERTAS significa somente ausencia dos alertas implementados.
    # Nao ha atestado independente de cada claim: manter envio WP bloqueado.
    # Se o produtor fornecer snapshot v1.0, avaliar sua rastreabilidade.
    # A ausencia do snapshot e uma falha, nunca uma aprovacao implicita.
    from mkt_flow_p0.adaptador_contrato_editorial import avaliar_snapshot_editorial
    try:
        auditoria_evidencias = avaliar_snapshot_editorial(rw.get("contrato_editorial"))
    except Exception as exc:
        logger.warning("Contrato editorial invalido: %s", exc)
        auditoria_evidencias = {"veredito": "BLOQUEADO", "motivos": ["erro_contrato_editorial"]}
    from mkt_flow_p0.lastro_offline_noticia import auditar_lastro_offline
    auditoria_lastro = auditar_lastro_offline(rw.get("contrato_editorial"), capturas_aprovadas)
    from mkt_flow_p0.auditoria_cobertura_pos_ia import auditar_cobertura_pos_ia
    try:
        auditoria_cobertura = auditar_cobertura_pos_ia(
            rw["texto_markdown"], rw.get("contrato_editorial"), capturas_aprovadas,
            referencias_traducao=rw.get("referencias_traducao"))
    except Exception as exc:
        logger.warning("Auditoria de cobertura pos-IA falhou: %s", exc)
        auditoria_cobertura = {"veredito": "BLOQUEADO", "motivos": ["erro_auditoria_cobertura"]}
    # Nenhuma análise automática certifica fatos: a publicação continua
    # condicionada à revisão humana. Porém o WordPress nativo pode receber
    # rascunhos privados para edição sem depender do novo Editorial Gate.
    verificacao_factual = "NAO_VERIFICADO"
    # Build provenance from the observed Groq response, not from an
    # imagined editorial approval. Full output gets its own content hash.
    from mkt_flow_p0.editorial_trace import make_trace, verify_trace_chain
    factual_verdicts = (
        auditoria_pos_ia.get("veredito"),
        auditoria_evidencias.get("veredito"),
        auditoria_lastro.get("veredito"),
        auditoria_cobertura.get("veredito"),
    )
    factual_status = ("FAIL" if any(
        verdict in {"BLOQUEADO", "REVISAO_SEMANTICA_PENDENTE"}
        for verdict in factual_verdicts
    ) else "UNKNOWN")
    if review_diagnostic in {"HANDOFF_INVALID", "PROVIDER_REVIEW_FAILED",
                             "REVIEW_ATTACHMENT_FAILED", "REVIEW_CONTENT_INVALID"}:
        style_status = "FAIL"
    elif review_diagnostic in {"NOT_RUN_NO_BRIEF", "NOT_RUN_NO_VALID_HANDOFF"}:
        style_status = "NOT_RUN"
    else:
        style_status = "UNKNOWN"
    seo_candidate = {}
    if isinstance(rw.get("editorial_handoff"), dict):
        seo_candidate = rw["editorial_handoff"].get("metadata", {}).get("seo", {})
        if not isinstance(seo_candidate, dict):
            seo_candidate = {}
    review_results = {
        "factual_review": {
            "status": factual_status,
            "evidence_ref": _diagnostic_ref({
                "auditoria_pos_ia": auditoria_pos_ia,
                "auditoria_evidencias": auditoria_evidencias,
                "auditoria_lastro": auditoria_lastro,
                "auditoria_cobertura": auditoria_cobertura,
            }),
        },
        "style_review": {
            "status": style_status,
            "evidence_ref": _diagnostic_ref({
                "review_diagnostic": review_diagnostic,
                "assessment": assessment,
            }),
        },
        "seo_review": {
            "status": "NOT_RUN" if not seo_candidate else "UNKNOWN",
            "evidence_ref": _diagnostic_ref(seo_candidate),
        },
    }
    trace = make_trace(url_fonte, texto_final, generated=rw,
                       readiness=qualidade_editorial)
    _append_review_results(trace, review_results)
    # Validate trace chain integrity immediately after creation
    trace_verification = verify_trace_chain(trace)
    if not trace_verification.get("chain_intact", False):
        return {"acao": "falha", "motivo": "trace_chain_broken: " + "; ".join(trace_verification.get("errors", [])), "url": url_fonte, "escreveu": False}
    if not trace_verification.get("valid", False):
        return {"acao": "falha", "motivo": "trace_invalid: " + "; ".join(trace_verification.get("errors", [])), "url": url_fonte, "escreveu": False}
    if handoff_only:
        handoff = rw.get("editorial_handoff")
        if not isinstance(handoff, dict):
            return {"acao": "falha", "motivo": "handoff_editorial_ausente",
                    "url": url_fonte, "escreveu": False}
        from mkt_flow_p0.editorial_identity import validar_handoff_chatgpt
        try:
            validar_handoff_chatgpt(handoff)
        except ValueError:
            return {"acao": "falha", "motivo": "handoff_editorial_invalido",
                    "url": url_fonte, "escreveu": False}
        return {
            "acao": "pacote_editorial_criado", "escreveu": False,
            "qualidade_editorial": qualidade_editorial,
            "editorial_handoff": handoff, "url": url_fonte,
            "editorial_trace": trace,
            "verificacao_factual": verificacao_factual,
            "auditoria_pos_ia": auditoria_pos_ia,
            "auditoria_evidencias": auditoria_evidencias,
            "auditoria_lastro": auditoria_lastro,
            "auditoria_cobertura": auditoria_cobertura,
        }
    wp_credenciais = bool(
        os.environ.get("WP_URL")
        and os.environ.get("WP_USER")
        and os.environ.get("WP_APP_PASSWORD")
    )
    if (os.environ.get("CONEXO_RSS_DRAFT") == "1"
            or os.environ.get("CONEXO_RSS_DRAFT_STAGING") == "1"
            or (wp_credenciais and not handoff_only)):
        # Drafts must carry the same verified, still-unapproved editorial
        # handoff as the no-write pipeline. No silent bypass on missing data.
        # Quando credenciais WP estao disponiveis, o artigo vai como rascunho
        # (draft) para revisao humana supervisionada — nunca publica automatico.
        handoff = rw.get("editorial_handoff")
        if not isinstance(handoff, dict):
            return {"acao": "falha", "motivo": "handoff_editorial_ausente",
                    "url": url_fonte, "escreveu": False}
        from mkt_flow_p0.editorial_identity import validar_handoff_chatgpt
        try:
            validar_handoff_chatgpt(handoff)
        except ValueError:
            return {"acao": "falha", "motivo": "handoff_editorial_invalido",
                    "url": url_fonte, "escreveu": False}
        if pacote_editorial is not None and core_root and actor_id:
            # Rascunho privado pelo transporte canônico quando o pacote existe.
            from mkt_flow_p0.editorial_transport import publish_package
            staged = publish_package(
                pacote_editorial, core_root=core_root,
                wp_url=os.environ.get("WP_URL", ""),
                wp_user=os.environ.get("WP_USER", ""),
                wp_password=os.environ.get("WP_APP_PASSWORD", ""),
                actor_id=actor_id, intent="draft", timeout=15)
        else:
            from mkt_flow_p0.wp_draft_staging import stage_rss_draft
            staged = stage_rss_draft(
                title=rw["titulo_seo"], content=html, source_url=url_fonte,
                wp_url=os.environ.get("WP_URL", ""), wp_user=os.environ.get("WP_USER", ""),
                wp_password=os.environ.get("WP_APP_PASSWORD", ""),
                featured_media_id=featured_media_id,
                media_rights_confirmed=media_rights_confirmed,
                core_root=core_root, actor_id=actor_id,
                origin_kind=origin_kind,
            )
        # Gate editorial canonico: o transporte assinado do nucleo avalia o
        # pacote (workflow/2). Sem apuracao/imagens/revisao humanas o pacote
        # nasce stage="research" com gaps explicitos e a escrita e BLOQUEADA
        # (fail-closed) — o pacote e salvo em disco para o editor completar.
        gate_editorial = None
        _motivo_staged = str(staged.get("motivo") or staged.get("reason") or "")
        if (core_root and isinstance(staged, dict)
                and _motivo_staged.startswith("transporte_editorial:")):
            try:
                from mkt_flow_p0.pacote_canonico_rss import (
                    montar_pacote_canonico, diagnosticar_pacote)
                pacote_canonico = montar_pacote_canonico(
                    handoff, core_root=core_root,
                    genre=item.get("genero", "noticia"),
                    keyword_research=keyword_record)
                gate_editorial = diagnosticar_pacote(pacote_canonico, core_root)
                saida_dir = Path(__file__).parent / "output" / "handoffs"
                saida_dir.mkdir(parents=True, exist_ok=True)
                nome = (pacote_canonico["payload"].get("article_id", "rss")
                        + "-" + pacote_canonico["version_sha256"][:12] + ".json")
                destino = saida_dir / nome
                destino.write_text(json.dumps(pacote_canonico, ensure_ascii=False,
                                              indent=2), encoding="utf-8")
                gate_editorial["pacote_salvo"] = str(destino)
                logger.warning("Gate editorial bloqueou staging; pacote canonico "
                               "salvo para o editor: %s", destino)
                staged = {**staged,
                          "gate_editorial": gate_editorial,
                          "acao": "bloqueado"}
            except (ValueError, OSError) as exc_gate:
                logger.warning("Pacote canonico nao montado: %s", exc_gate)
        if gate_editorial is not None and staged.get("acao") == "bloqueado":
            return {**staged,
                    "editorial_provenance": {
                        "origin_kind": origin_kind,
                        "producer": "mkt_rss",
                        "version_sha256": handoff.get("version_sha256"),
                        "content_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
                    },
                    "editorial_trace": trace,
                    "qualidade_editorial": qualidade_editorial,
                    "editorial_handoff": handoff,
                    "url": url_fonte,
                    "verificacao_factual": verificacao_factual,
                    "escreveu": False}
        # Vínculo auxiliar somente após readback positivo pelo adaptador WP.
        # Não tenta criar pauta nem permite publicação. Falha é auditável,
        # sem alterar recibo WordPress já confirmado.
        try:
            from mkt_flow_p0.product_links import link_verified_draft
            staged_link = (link_verified_draft(url_fonte, staged)
                           if os.getenv("CONEXO_PRODUCT_LINKS_ENABLED") == "1"
                           else {"status": "DISABLED", "publication_authorized": False})
        except (ValueError, RuntimeError, OSError, TypeError):
            staged_link = {"status": "LINK_PERSISTENCE_PENDING",
                           "publication_authorized": False}
        staged_trace = make_trace(
            url_fonte, texto_final, generated=rw, readiness=qualidade_editorial,
            post_id=staged.get("post_id") if type(staged.get("post_id")) is int else None,
            wp_readback=confirmar_readback_trilha(staged))
        _append_review_results(staged_trace, review_results)
        # Validate staged trace chain
        staged_verification = verify_trace_chain(staged_trace)
        if not staged_verification.get("chain_intact", False):
            return {"acao": "falha", "motivo": "staged_trace_chain_broken: " + "; ".join(staged_verification.get("errors", [])), "url": url_fonte, "escreveu": False}
        if not staged_verification.get("valid", False):
            return {"acao": "falha", "motivo": "staged_trace_invalid: " + "; ".join(staged_verification.get("errors", [])), "url": url_fonte, "escreveu": False}
        origem = handoff.get("metadata", {}).get("origin", {})
        return {**staged,
                "editorial_provenance": {
                    "origin_kind": origem.get("kind"),
                    "producer": origem.get("producer"),
                    "version_sha256": handoff.get("version_sha256"),
                    "content_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
                "run_id": staged_trace.get("run_id"),
                "eventos": [
                    {"stage": e.get("stage"), "module_id": e.get("module_id"),
                     "status": e.get("status"),
                     "evidence_ref": e.get("evidence_ref")}
                    for e in staged_trace.get("events", [])
                ],
                },
                "product_link": staged_link,
                "editorial_trace": staged_trace,
                "qualidade_editorial": qualidade_editorial,
                "editorial_handoff": rw.get("editorial_handoff"),
                "url": url_fonte,
                "verificacao_factual": verificacao_factual,
                "auditoria_pos_ia": auditoria_pos_ia,
                "auditoria_evidencias": auditoria_evidencias,
                "auditoria_lastro": auditoria_lastro,
                "auditoria_cobertura": auditoria_cobertura}
    # Compatibilidade: modo desligado mantém a recusa anterior e não escreve.
    return {
        "acao": "bloqueado",
        "motivo": "gate_factual_pos_ia_nao_integrado",
        "qualidade_editorial": qualidade_editorial,
        "editorial_trace": trace,
        "editorial_handoff": rw.get("editorial_handoff"),
        "url": url_fonte,
        "escreveu": False,
        "custo_usd": float(rw.get("custo_usd_estimado", 0) or 0),
        "tokens": int((rw.get("uso_tokens") or {}).get("total", 0) or 0),
        "auditoria_pos_ia": auditoria_pos_ia,
        "auditoria_evidencias": auditoria_evidencias,
        "auditoria_lastro": auditoria_lastro,
        "auditoria_cobertura": auditoria_cobertura,
        "verificacao_factual": verificacao_factual,
        "plano_imagem": plano_imagem,
        "aviso": "HTML gerado localmente; envio ao WordPress bloqueado ate certificacao factual.",
    }


def autorizar_transicao_publicacao(post_persistido: dict, revisao_factual: dict = None, *, pacote_editorial=None, core_root=None) -> dict:
    """Guard shared by any future WordPress publisher; no remote write.

    The caller must supply a freshly read WordPress post and independently
    certified editorial evidence. Never infer approval from RSS queue status.
    """
    from editorial_publish_gate import authorize_publish
    return authorize_publish(post_persistido, revisao_factual, package=pacote_editorial, core_root=core_root)


def inspecionar_rascunho_wordpress(fetch_post, post_id: int, revisao_factual: dict) -> dict:
    """Read-only persisted draft check; never writes or publishes."""
    from editorial_wordpress_adapter import inspect_wordpress_draft
    return inspect_wordpress_draft(fetch_post, post_id, revisao_factual)

def planejar_transicao_publicacao(post_persistido: dict, revisao_factual: dict) -> dict:
    """Return an offline plan only; never publish directly from RSS."""
    from editorial_publish_transition import plan_publish_transition
    return plan_publish_transition(post_persistido, revisao_factual)

def publicar_indice() -> dict:
    """Public sitemap is disabled for the draft-only RSS pipeline."""
    return {"aviso": "indice publico desativado: RSS produz apenas rascunhos"}



def resumo_seguro_cli(fonte: str, resultado: dict) -> dict:
    """Emit only operational metadata: never unpublished body, claims or evidence.

    This is particularly important for public GitHub Actions logs, which may be
    readable by third parties even when the underlying draft remains private.
    The complete handoff is stored on disk under --handoff-dir.
    """
    if not isinstance(resultado, dict):
        return {"fonte": fonte, "acao": "falha", "motivo": "resultado_invalido"}
    output = {"fonte": fonte, "acao": resultado.get("acao", "desconhecido")}
    simple = ("post_id", "status", "palavras", "escreveu",
              "verificacao_factual", "handoff_path", "trace_path",
              "central_trace_synced", "turso_trace_synced")
    for key in simple:
        value = resultado.get(key)
        if isinstance(value, (str, int, float, bool)) and not isinstance(value, complex):
            output[key] = value if not isinstance(value, str) else value[:160]
    reason = resultado.get("motivo", resultado.get("erro"))
    if isinstance(reason, str):
        # Do not print provider error bodies or HTTP secrets verbatim.
        allowed = ("GROQ_API_KEY ausente", "handoff_editorial_ausente",
                   "handoff_editorial_invalido", "erro_persistencia_handoff",
                   "handoff_version_update_failed", "handoff_content_mismatch")
        output["motivo"] = next((x for x in allowed if reason.startswith(x)), "falha_processamento")
    elif isinstance(reason, list):
        output["motivo"] = "revisao_necessaria"
    quality = resultado.get("qualidade_editorial")
    if isinstance(quality, dict):
        output["quality_status"] = quality.get("status")
        output["quality_pending"] = quality.get("pendencias", [])[:12]
        output["quality_words"] = quality.get("palavras")
        development = quality.get("desenvolvimento")
        if isinstance(development, dict):
            attempts = development.get("attempts")
            if isinstance(attempts, list):
                safe_codes = {
                    "NOT_RUN_NO_BRIEF", "NOT_RUN_NO_VALID_HANDOFF",
                    "HANDOFF_INVALID", "PROVIDER_REVIEW_FAILED",
                    "REVIEW_ATTACHMENT_FAILED", "REVIEW_CONTENT_INVALID",
                    "REVIEW_ATTACHED",
                }
                output["review_attempt_count"] = len(attempts)
                output["review_diagnostics"] = [
                    item.get("review_diagnostic")
                    if isinstance(item, dict) and item.get("review_diagnostic") in safe_codes
                    else "UNKNOWN"
                    for item in attempts[:2]
                ]
                safe_provider_codes = {
                    "CLIENT_UNAVAILABLE", "PROVIDER_AUTH", "PROVIDER_RATE_LIMIT",
                    "PROVIDER_REQUEST", "PROVIDER_TIMEOUT", "PROVIDER_EXCEPTION",
                    "RESPONSE_TRUNCATED", "RESPONSE_INVALID_JSON",
                    "RESPONSE_INVALID_CRITERIA",
                }
                output["review_failure_codes"] = [
                    item.get("review_failure_code")
                    if isinstance(item, dict) and item.get("review_failure_code") in safe_provider_codes
                    else None
                    for item in attempts[:2]
                ]
    # Identifiers only: never log unpublished content or credentials.
    trace = resultado.get("editorial_trace")
    if isinstance(trace, dict):
        run_id = trace.get("run_id")
        if isinstance(run_id, str) and len(run_id) <= 128:
            output["trace_run_id"] = run_id
        output["trace_statuses"] = {
            event["stage"]: event["status"]
            for event in trace.get("events", [])[:12]
            if isinstance(event, dict)
            and isinstance(event.get("stage"), str)
            and isinstance(event.get("status"), str)
        }
    handoff = resultado.get("editorial_handoff")
    if isinstance(handoff, dict):
        v = handoff.get("version_sha256")
        if isinstance(v, str) and len(v) == 64:
            output["handoff_sha256"] = v
        output["review_status"] = handoff.get("review_status") == "PENDING_HUMAN_REVIEW"
        m = handoff.get("metadata")
        if isinstance(m, dict):
            output["sources_count"] = len(m.get("sources", [])) if isinstance(m.get("sources"), list) else 0
            output["claims_count"] = len(m.get("claims", [])) if isinstance(m.get("claims"), list) else 0
    return output


def main():
    try:
        from dotenv import load_dotenv
        central = Path.home() / ".conexotech.env"
        if central.exists():
            load_dotenv(central, override=False)
        load_dotenv(Path(__file__).parent / ".env", override=False)
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Pipeline RSS → rascunho WP")
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--fonte", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--import-article", type=Path,
                    help="Artigo pesquisado: desenvolvimento editorial automático online; --offline preserva texto sem IA")
    ap.add_argument("--adapt-editorial", action="store_true",
                    help="Forçar nova adaptação mesmo com avaliação vigente; online já adapta artigos pendentes automaticamente")
    ap.add_argument("--image-manifest",type=Path,help="Imagem licenciada preparada; cópia local/preview sem upload")
    ap.add_argument("--offline",action="store_true",help="Sem pesquisa de imagem na rede; protocolo mantém pendências explícitas")
    ap.add_argument("--genero", choices=("noticia","guia","review","comparativo","analise","nota_breve"), default="guia")
    ap.add_argument("--queue-only", action="store_true", help="Coletar apenas pautas na fila, sem IA ou WordPress")
    ap.add_argument("--research-context", type=Path,
                    help="JSON com source_url + sources complementares para UMA pauta correspondente")
    ap.add_argument("--handoff-dir", type=Path,
                    help="Salvar pacote editorial versionado em diretório local")
    ap.add_argument("--featured-media-id", type=int,
                    help="ID de imagem ja presente no WP, autorizada explicitamente")
    ap.add_argument("--confirm-media-rights", action="store_true",
                    help="O operador confirmou os direitos de reutilizacao desta imagem")
    ap.add_argument("--handoff-only", action="store_true",
                    help="Gerar apenas pacote para revisão; nunca escrever no WordPress")
    ap.add_argument("--editorial-package", type=Path, help="Pacote canônico já apurado/revisado; sem geração automática")
    ap.add_argument("--core-root", type=Path)
    ap.add_argument("--trace-db", type=Path,
                    help="SQLite do traço central; exige --core-root com biblioteca Conexo OS")
    ap.add_argument("--trace-turso", action="store_true",
                    help="Persistir traço no Turso existente, somente host explicitamente autorizado")
    ap.add_argument("--actor-id", type=int)
    ap.add_argument("--intent", choices=("stage", "draft", "publish", "schedule"), default="stage")
    ap.add_argument("--publication-reference", help="Referência real da ordem específica de publicar/agendar")
    ap.add_argument("--operation-nonce", help="Retoma somente consulta da operação anterior; nunca repete escrita")
    ap.add_argument("--trace-run-id", help="Execução no Turso homologada para preflight de publicação assinada")
    ap.add_argument("--pauta-id", help="ID de rss_pautas para produção explícita")
    ap.add_argument("--origem-autoral", type=Path,
                    help="Pauta autoral estruturada (JSON, Fase 1); exige --handoff-dir e nunca escreve no WordPress")
    args = ap.parse_args()
    # Fluxo canonico de rascunho: core_root (nucleo editorial) e actor_id
    # podem vir de flags, de env ou de um checkout irmao do Conexo OS.
    if args.core_root is None:
        env_core = os.getenv("CONEXO_CORE_ROOT", "").strip()
        irmao = Path(__file__).resolve().parent.parent / "conexo-os"
        if env_core:
            args.core_root = Path(env_core)
        elif irmao.is_dir():
            args.core_root = irmao
    if args.actor_id is None:
        try:
            args.actor_id = int(os.getenv("CONEXO_ACTOR_ID", "") or 0) or None
        except ValueError:
            args.actor_id = None
    if args.import_article:
        # Importacao externa desabilitada: todo conteúdo deve ser gerado
        # dentro do motor MKT-RSS (RSS -> reescritor -> Gate V1).
        print(json.dumps({"status":"BLOQUEADO","motivo":"importacao_externa_desabilitada","observacao":"todo conteudo deve ser gerado pelo motor MKT-RSS (RSS_LIVE/QUEUED_RSS com producer=mkt_rss)"}, ensure_ascii=False))
        return 1
    if args.origem_autoral:
        # Fase 1 - Origem autoral: valida a pauta, planeja o briefing e grava
        # pacote + proveniencia. Nao gera artigo, nao escreve no WordPress,
        # nao toca no Gate. Exige --handoff-dir como diretorio de saida.
        if args.handoff_dir is None:
            ap.error("--origem-autoral exige --handoff-dir")
        if args.dry_run or args.queue_only or args.editorial_package or args.handoff_only:
            ap.error("--origem-autoral nao combina com --dry-run, --queue-only, --editorial-package ou --handoff-only")
        try:
            pauta = json.loads(args.origem_autoral.read_text(encoding="utf-8"))
            from mkt_flow_p0.authorial_origin import processar_pauta_autoral
            resultado = processar_pauta_autoral(pauta, output_dir=args.handoff_dir)
        except (OSError, ValueError, TypeError) as exc:
            print(json.dumps({"status": "BLOQUEADO", "motivo": "pauta_autoral_invalida",
                              "detalhe": str(exc)[:500]}, ensure_ascii=False))
            return 1
        print(json.dumps(resultado, ensure_ascii=False))
        return 0
    if args.adapt_editorial:
        ap.error("--adapt-editorial exige --import-article")
    if args.trace_db and not args.core_root:
        ap.error("--trace-db requer --core-root; sem ele só o sidecar é gravado")
    if args.handoff_only:
        if (args.editorial_package or args.queue_only or args.dry_run
                or args.handoff_dir is None):
            ap.error("--handoff-only exige --handoff-dir e não combina com --editorial-package, --queue-only ou --dry-run")
        if not args.pauta_id and (not args.fonte or args.limit != 1):
            ap.error("--handoff-only requer --fonte NOME --limit 1 (ou --pauta-id) para limitar chamadas à IA")
    if args.featured_media_id is not None or args.confirm_media_rights:
        if (args.featured_media_id is None or args.featured_media_id <= 0
                or not args.confirm_media_rights or not args.fonte or args.limit != 1
                or args.queue_only or args.handoff_only or args.dry_run
                or args.editorial_package):
            ap.error("--featured-media-id exige --confirm-media-rights, --fonte, --limit 1 e modo rascunho")
    contexto_pesquisa = None
    if args.research_context:
        if args.editorial_package:
            ap.error("--research-context exige fluxo RSS, não --editorial-package")
        if args.queue_only:
            ap.error("--research-context não combina com --queue-only")
        try:
            if args.research_context.stat().st_size > 512 * 1024:
                raise ValueError("pesquisa complementar excede 512 KiB")
            loaded = json.loads(args.research_context.read_text(encoding="utf-8"))
            if (not isinstance(loaded, dict) or (not {"source_url", "sources"}.issubset(loaded) or set(loaded) - {"source_url", "sources", "editorial_brief"})
                    or not isinstance(loaded["source_url"], str)):
                raise ValueError("formato exige source_url e sources")
            from mkt_flow_p0.editorial_identity import normalizar_fontes_complementares
            normalizar_fontes_complementares({"sources": loaded["sources"]})
            if "editorial_brief" in loaded:
                from mkt_flow_p0.editorial_substance import normalize_brief
                loaded["editorial_brief"] = normalize_brief(loaded["editorial_brief"])
            contexto_pesquisa = loaded
        except (OSError, ValueError, TypeError) as exc:
            ap.error("pesquisa complementar inválida: " + str(exc))
    if args.editorial_package:
        if args.dry_run or args.queue_only or not args.core_root or not args.actor_id:
            ap.error("pacote exige core-root/actor-id e não combina com dry-run/queue-only")
        try:
            package = json.loads(args.editorial_package.read_text(encoding="utf-8"))
            result = processar_pacote_editorial(package, core_root=args.core_root, actor_id=args.actor_id,
                intent=args.intent, publication_reference=args.publication_reference, operation_nonce=args.operation_nonce,
                trace_run_id=args.trace_run_id)
        except (ValueError, OSError, TypeError) as exc:
            result = {"erro": "pacote inválido", "reason": str(exc)}
        print(json.dumps(result, ensure_ascii=False))
        return 1 if result.get("erro") else 0
    if args.queue_only:
        if args.dry_run:
            ap.error("--queue-only e --dry-run são mutuamente exclusivos")
        if not 1 <= args.limit <= 50:
            ap.error("--limit deve estar entre 1 e 50 no modo fila")
        from rss_queue_collect import coletar
        try:
            resultado = coletar(fonte=args.fonte, limite=args.limit)
        except (ValueError, RuntimeError, OSError) as exc:
            print(json.dumps({"erro": str(exc)}, ensure_ascii=False))
            sys.exit(1)
        print(json.dumps(resultado, ensure_ascii=False))
        if resultado.get("falhas"):
            sys.exit(1)
        return

    if args.pauta_id:
        import re as _re
        if not _re.fullmatch(r"[a-f0-9]{16,64}", args.pauta_id):
            print(json.dumps({"erro": "pauta_id_invalido"}))
            sys.exit(2)
        from mkt_flow_p0 import fila_pautas
        rows, _ = fila_pautas._exec(
            "SELECT id,url,titulo,estado,fonte FROM rss_pautas WHERE id=?",
            (args.pauta_id,))
        if not rows:
            print(json.dumps({"erro": "pauta_inexistente"}))
            sys.exit(1)
        pauta_id, url_pauta, titulo_pauta, estado_pauta, fonte_pauta = rows[0]
        if estado_pauta not in ("DESCOBERTA", "SELECIONADA"):
            print(json.dumps({"erro": "pauta_ja_em_processamento", "estado": estado_pauta}))
            sys.exit(1)
        try:
            if estado_pauta == "DESCOBERTA":
                fila_pautas.mudar_estado(pauta_id, "SELECIONADA", "producao_explicita")
            fila_pautas.mudar_estado(pauta_id, "EM_PRODUCAO", "producao_explicita")
        except (ValueError, RuntimeError, KeyError) as exc:
            print(json.dumps({"erro": "conflito_estado_pauta", "detalhe": str(exc)}))
            sys.exit(1)
        item_pauta = {"link": url_pauta, "titulo": titulo_pauta,
                      "fonte": fonte_pauta or "fila", "resumo": ""}
        resultado = processar_item(item_pauta, dry_run=args.dry_run,
                                   handoff_only=args.handoff_only,
                                   origin_kind="QUEUED_RSS",
                                   core_root=args.core_root, actor_id=args.actor_id)
        # Preservar o pacote editorial gerado quando solicitado, mesmo que a
        # escrita no WordPress seja bloqueada depois.
        handoff_salvo = None
        if args.handoff_dir is not None and isinstance(resultado.get("editorial_handoff"), dict):
            from mkt_flow_p0.editorial_identity import salvar_handoff_chatgpt
            try:
                handoff_salvo = str(salvar_handoff_chatgpt(
                    resultado["editorial_handoff"], args.handoff_dir))
            except (ValueError, OSError):
                handoff_salvo = None
        destino = "BLOQUEADA" if resultado.get("acao") == "falha" or resultado.get("erro") else "EM_REVISAO"
        motivo = str(resultado.get("motivo") or "producao_explicita")[:500]
        try:
            fila_pautas.mudar_estado(pauta_id, destino, motivo)
        except (ValueError, RuntimeError, KeyError):
            destino = "TRANSICAO_PENDENTE"
        print(json.dumps({"pauta_id": pauta_id, "estado": destino,
                          "acao": resultado.get("acao"), "escreveu": resultado.get("escreveu", False),
                          "motivo": resultado.get("motivo"), "post_id": resultado.get("post_id"),
                          "handoff_salvo": handoff_salvo},
                         ensure_ascii=False))
        return 0

    from mkt_flow_p0.rss_ingestor import FEEDS_PADRAO, buscar_novidades
    alvos = {k: v for k, v in FEEDS_PADRAO.items() if not args.fonte or k == args.fonte}
    if args.fonte and args.fonte not in FEEDS_PADRAO:
        print(json.dumps({"erro": f"fonte desconhecida: {args.fonte}. Opções: {sorted(FEEDS_PADRAO)}"}))
        sys.exit(2)
    total = {"publicado_rascunho": 0, "pacote_editorial_criado": 0, "bloqueado": 0, "falha": 0, "feed_error": 0, "dry_run_ok": 0}
    # Artigos de oferta/listas longas truncam com o default (2500); o env
    # sobe o teto ate 8000 sem mudar o comportamento padrao.
    try:
        max_tokens_reescrita = int(os.getenv("CONEXO_RSS_MAX_TOKENS_REESCRITA", "") or 2500)
    except ValueError:
        max_tokens_reescrita = 2500
    max_tokens_reescrita = max(500, min(8000, max_tokens_reescrita))
    contexto_usado = False
    batch_image_used = set()
    batch_media_used = set()
    from mkt_flow_p0.rss_ingestor import marcar_visto
    for fonte, url in alvos.items():
        # dry-run nunca marca como visto (não gasta a pauta do dia)
        nov = buscar_novidades(url, fonte=fonte, limit=args.limit, marcar=False)
        if "erro" in nov:
            total["feed_error"] += 1
            print(json.dumps({"fonte": fonte, "erro": nov["erro"], "acao": "falha_feed"}, ensure_ascii=False))
            continue
        for item in nov.get("novos", []):
            enriquecimento = ({"sources": contexto_pesquisa["sources"]}
                              if contexto_pesquisa is not None
                              and item.get("link") == contexto_pesquisa["source_url"]
                              else None)
            if enriquecimento is not None:
                contexto_usado = True
                if "editorial_brief" in contexto_pesquisa:
                    item = dict(item, editorial_brief=contexto_pesquisa["editorial_brief"],
                                genero=contexto_pesquisa["editorial_brief"]["genre"])
            r = processar_item(item, dry_run=args.dry_run,
                               contexto_complementar=enriquecimento,
                               handoff_only=args.handoff_only,
                               featured_media_id=args.featured_media_id,
                               media_rights_confirmed=args.confirm_media_rights,
                               image_batch_used=batch_image_used,
                               image_batch_media_used=batch_media_used,
                               core_root=args.core_root, actor_id=args.actor_id,
                               max_tokens_reescrita=max_tokens_reescrita)
            if r.get('escreveu') is True and args.featured_media_id is not None:
                batch_media_used.add(args.featured_media_id)
            if args.handoff_dir and isinstance(r.get("editorial_handoff"), dict):
                from mkt_flow_p0.editorial_identity import salvar_handoff_chatgpt
                try:
                    r["handoff_path"] = salvar_handoff_chatgpt(
                        r["editorial_handoff"], args.handoff_dir)
                except (ValueError, OSError) as exc:
                    r["handoff_error"] = str(exc)
                    logger.warning("Falha ao persistir handoff: %s", exc)
                    if args.handoff_only:
                        r["acao"] = "falha"
                        r["motivo"] = "erro_persistencia_handoff"
                        r["escreveu"] = False
            if args.handoff_dir and isinstance(r.get("editorial_trace"), dict):
                from mkt_flow_p0.editorial_trace import save_trace
                try:
                    r["trace_path"] = save_trace(r["editorial_trace"], args.handoff_dir)
                except (OSError, ValueError) as exc:
                    logger.error("Falha ao gravar trilha editorial: %s", type(exc).__name__)
                    # Do not claim full operational trace when persistence fails.
                    r["trace_error"] = "trace_persistence_failed"
                    if r.get("acao") in ("pacote_editorial_criado", "publicado_rascunho"):
                        r["acao"] = "falha"
                        r["motivo"] = "erro_persistencia_trilha"
                        # A draft might already exist: retain its original
                        # wrote flag and post_id, never retry the POST.
            if args.trace_db and isinstance(r.get("editorial_trace"), dict):
                try:
                    # The import happens in this cloud executor, not on the user's PC.
                    core_path = str(args.core_root.resolve())
                    if core_path not in sys.path:
                        sys.path.insert(0, core_path)
                    from editorial.trace_store import TraceStore
                    from editorial.trace_ingest import ingest_envelope
                    report = ingest_envelope(TraceStore(args.trace_db),
                                             r["editorial_trace"])
                    r["central_trace_synced"] = (
                        report["run_id"] == r["editorial_trace"]["run_id"])
                except (ImportError, OSError, ValueError, sqlite3.Error) as exc:
                    logger.error("Trilha central indisponivel: %s", type(exc).__name__)
                    r["central_trace_synced"] = False
                    r["trace_error"] = "central_trace_ingestion_failed"
                    if r.get("acao") in ("pacote_editorial_criado", "publicado_rascunho"):
                        r["acao"] = "falha"
                        r["motivo"] = "erro_ingestao_trilha"
                        # Preserve post_id for reconciliation of any written draft.
            if args.trace_turso and isinstance(r.get("editorial_trace"), dict):
                from mkt_flow_p0.editorial_trace_turso import save_turso_trace
                persistence = save_turso_trace(r["editorial_trace"])
                r["turso_trace_synced"] = persistence["ok"] is True
                if not r["turso_trace_synced"]:
                    r["trace_error"] = persistence["reason"]
                    if r.get("acao") in ("pacote_editorial_criado", "publicado_rascunho"):
                        r["acao"] = "falha"
                        r["motivo"] = "erro_persistencia_trilha_cloud"
                        # Preserve any preexisting WP draft and ID for reconciliation.
            if r["acao"] == "publicado_rascunho" and not args.dry_run:
                marcar_visto(fonte, item["link"], item["titulo"])
            total[r["acao"]] = total.get(r["acao"], 0) + 1
            print(json.dumps(resumo_seguro_cli(fonte, r), ensure_ascii=False))
    if contexto_pesquisa is not None and not contexto_usado:
        print(json.dumps({"aviso": "research_context_not_matched",
                          "source_url": contexto_pesquisa["source_url"]}, ensure_ascii=False))
    print(json.dumps({"resumo": total}, ensure_ascii=False))
    # Falha da fonte deve ser visível para o executor/agendador, mesmo sem itens.
    return 1 if (total["feed_error"] or total["falha"]) else 0


if __name__ == "__main__":
    sys.exit(main())
