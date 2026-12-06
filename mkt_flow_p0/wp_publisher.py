"""
mkt_flow_p0.wp_publisher — Publicação WordPress via REST API
Publicação de artigos exige gate assinado. Páginas de apoio podem ser rascunhos autenticados.
"""
import base64
import hashlib
import logging
import requests
import uuid

logger = logging.getLogger("wp_publisher")

def _auth_header(user: str, app_password: str) -> str:
    token = base64.b64encode(f"{user}:{app_password}".encode()).decode()
    return f"Basic {token}"


def _get_ou_criar_termo(wp_url: str, user: str, app_password: str, tipo: str, nome: str, timeout: int = 10):
    """Busca categoria/tag por nome; cria se não existir. Retorna id ou None.

    tipo: "categories" | "tags". Falha de rede → None (publica sem taxonomia).
    """
    if tipo not in {"categories", "tags"} or not wp_url or not user or not app_password:
        return None
    nome = (nome or "").strip()
    if not nome:
        return None
    base = f"{wp_url}/wp-json/wp/v2/{tipo}"
    headers = {"Authorization": _auth_header(user, app_password), "User-Agent": "MKT-Flow-P0/3.6"}
    try:
        r = requests.get(base, headers=headers, params={"search": nome, "per_page": 5}, timeout=timeout)
        if r.status_code == 200:
            for item in r.json():
                if str(item.get("name", "")).lower() == nome.lower():
                    return item.get("id")
        r = requests.post(base, headers={**headers, "Content-Type": "application/json"},
                          json={"name": nome}, timeout=timeout)
        if r.status_code in (200, 201):
            return r.json().get("id")
    except Exception as e:
        logger.warning(f"WP {tipo} '{nome}' falhou: {e}")
    return None


def garantir_categoria(wp_url: str, user: str, app_password: str, nome: str, timeout: int = 10):
    return _get_ou_criar_termo((wp_url or "").rstrip("/"), user, app_password, "categories", nome, timeout)


def garantir_tag(wp_url: str, user: str, app_password: str, nome: str, timeout: int = 10):
    return _get_ou_criar_termo((wp_url or "").rstrip("/"), user, app_password, "tags", nome, timeout)


def _aplicar_rank_math(wp_url: str, user: str, app_password: str, post_id,
                      rank_math: dict, timeout: int = 10) -> dict:
    """Meta de SEO só pelo contrato assinado na operação do gate."""
    return {"meta_aviso": "escrita SEO direta bloqueada: usar gate editorial assinado"}

def publicar_no_wordpress(
    titulo, conteudo_html, status_validacao, wp_url, wp_user, wp_app_password,
    status_desejado="draft", categoria_ids=None, tag_ids=None, imagem_url="",
    timeout=10, slug="", rank_math=None, revisao_factual=None, *, pacote_editorial=None,
    core_root=None, actor_id=None, publication_reference=None, trace_run_id=None,
):
    """Compatibilidade de chamada, sem compatibilidade de bypass.

    PASS isolado nunca autoriza rede. Texto/metadados precisam coincidir com o
    pacote revisto. Imagem já deve estar identificada por media_id no pacote;
    upload/tag/SEO posterior não pode alterar silenciosamente a versão aprovada.
    """
    if status_desejado not in {"draft", "publish"}:
        return {"erro": "status_desejado invalido; usar fluxo editorial explícito"}
    if not isinstance(pacote_editorial, dict) or not core_root:
        return {"erro": "escrita bloqueada: pacote editorial canônico obrigatório"}
    payload = pacote_editorial.get("payload", {})
    if not isinstance(payload, dict):
        return {"erro": "payload editorial inválido"}
    wp = payload.get("wordpress", {})
    if not isinstance(wp, dict):
        return {"erro": "mapeamento WordPress inválido"}
    if (titulo != payload.get("title") or conteudo_html != payload.get("content")
            or (slug and slug != payload.get("slug"))
            or (categoria_ids is not None and categoria_ids != wp.get("categories"))
            or tag_ids or imagem_url or rank_math):
        return {"erro": "escrita bloqueada: conteúdo/metadados divergem da revisão"}
    # Validate supplied editorial evidence without breaking legacy callers.
    # Missing evidence remains subject to trusted trace and canonical Gate.
    assessment = None
    assessment_data = pacote_editorial.get("editorial_assessment")
    if assessment_data is not None:
        from mkt_flow_p0.editorial_substance import assess_editorial_package
        if not isinstance(assessment_data, dict):
            return {"erro": "avaliação editorial inválida"}
        try:
            assessment = assess_editorial_package(
                pacote_editorial, assessment_data.get("brief"),
                assessment_data.get("review"), assessment_data.get("receipts"))
        except (ValueError, TypeError, KeyError) as exc:
            return {"erro": "avaliação editorial inválida", "reason": str(exc)}
        if status_desejado == "publish" and assessment["status"] == "BLOCKED":
            return {"erro": "qualidade editorial pendente",
                    "pendencias": assessment["blockers"],
                    "content_sha256": assessment["content_sha256"]}
    from mkt_flow_p0.editorial_transport import publish_package
    result = publish_package(pacote_editorial, core_root=core_root, wp_url=wp_url,
        wp_user=wp_user, wp_password=wp_app_password, actor_id=actor_id,
        intent=status_desejado, publication_reference=publication_reference,
        trace_run_id=trace_run_id, timeout=timeout)
    if isinstance(result, dict) and assessment is not None:
        result["editorial_diagnostic"] = assessment
    return result


def publicar_pagina(titulo: str, conteudo_html: str, slug: str, wp_url: str, wp_user: str,
                    wp_app_password: str, timeout: int = 10, *,
                    core_root: str = None, actor_id: int = None,
                    publication_reference: str = None, trace_run_id: str = None,
                    db_path: str = None, operator_identity: dict = None) -> dict:
    """Cria/atualiza página de apoio (rascunho) via fluxo editorial canônico.

    Páginas de apoio (índice, categorias, etc.) não passam por gate de afiliado,
    mas devem usar o transporte editorial canônico assinado para garantir
    integridade, readback e trilha de auditoria. Só rascunho (draft) é permitido.

    Retorna {"page_id":..., "link":..., "atualizada":bool} ou {"erro":...}.
    """
    import uuid
    from mkt_flow_p0.editorial_transport import publish_package
    from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao

    wp_url = (wp_url or "").rstrip("/")
    slug = (slug or "").strip()
    if not wp_url or not wp_user or not wp_app_password:
        return {"erro": "WP_URL/WP_USER/WP_APP_PASSWORD ausentes no .env"}
    if not slug:
        return {"erro": "slug obrigatorio para impedir paginas duplicadas"}
    if not core_root:
        return {"erro": "core_root obrigatorio para fluxo editorial canônico"}
    if not actor_id or type(actor_id) is not int or actor_id <= 0:
        return {"erro": "actor_id invalido"}

    # Criar pacote editorial mínimo para página de apoio
    # O conteúdo já é HTML (páginas de apoio não usam markdown)
    article_id = f"page_{slug}"
    content_sha256 = hashlib.sha256(conteudo_html.encode("utf-8")).hexdigest()
    version_sha256 = hashlib.sha256(f"{article_id}:{conteudo_html}:{slug}".encode("utf-8")).hexdigest()

    # Verificar se já existe página com este slug via preflight (read-only)
    auth = (wp_user, wp_app_password)
    try:
        busca = requests.get(f"{wp_url}/wp-json/wp/v2/pages",
                             params={"slug": slug, "status": "any", "context": "edit"},
                             auth=(wp_user, wp_app_password), timeout=timeout, allow_redirects=False)
        if busca.status_code != 200:
            return {"erro": "Falha na consulta de páginas: WordPress recusou o preflight"}
        paginas = busca.json()
        if not isinstance(paginas, list):
            return {"erro": "preflight de paginas retornou formato invalido"}
        if len(paginas) > 1:
            return {"erro": "slug ambiguo: existem multiplas paginas; revisao manual necessaria"}
        if paginas and not isinstance(paginas[0], dict):
            return {"erro": "preflight de paginas retornou entrada invalida"}
        existente = paginas[0] if paginas else None
    except Exception as e:
        return {"erro": f"Falha ao buscar página: {str(e)[:120]}"}
    if existente and existente.get("status") not in {"draft"}:
        return {"erro": "página publicada ou pendente não pode ser alterada pelo helper de rascunho"}

    # Montar pacote editorial mínimo para página de apoio
    post_id = existente.get("id") if existente else 0
    version_id = str(uuid.uuid4())
    run_id = str(uuid.uuid4())
    version_number = 1 if not existente else 2

    pacote = {
        "stage": "stage",
        "payload": {
            "wordpress": {
                "post_id": post_id,
                "title": titulo,
                "content": conteudo_html,
                "slug": slug,
                "featured_media": 0,
                "categories": [],
            },
            "content": conteudo_html,
            "article_id": article_id,
            "version_id": version_id,
            "version_sha256": version_sha256,
            "content_sha256": hashlib.sha256(conteudo_html.encode("utf-8")).hexdigest(),
            "version_number": version_number,
            "substantive_review": {"article_format": "pagina_apoio"},
        },
        "trace_run_id": trace_run_id or str(uuid.uuid4()),
    }

    # Chamar transporte editorial canônico (intent="stage" para rascunho)
    try:
        resultado = publish_package(
            pacote,
            core_root=core_root,
            wp_url=wp_url,
            wp_user=wp_user,
            wp_password=wp_app_password,
            actor_id=actor_id,
            intent="stage",
            publication_reference=publication_reference,
            timeout=timeout,
            trace_run_id=trace_run_id,
            db_path=db_path,
            operator_identity=operator_identity,
        )
    except Exception as e:
        return {"erro": f"Falha no transporte editorial: {str(e)[:150]}"}

    if isinstance(resultado, dict) and "erro" in resultado:
        return {"erro": f"Transporte editorial bloqueado: {resultado.get('reason', resultado['erro'])}"}

    # Extrair page_id do resultado
    page_id = resultado.get("post_id")
    if not page_id or type(page_id) is not int or page_id <= 0:
        return {"erro": "Transporte não retornou page_id válido"}

    # Readback para confirmar draft
    try:
        readback = requests.get(
            f"{wp_url}/wp-json/wp/v2/pages/{page_id}",
            auth=(wp_user, wp_app_password),
            params={"context": "edit"},
            timeout=timeout,
            allow_redirects=False
        )
        if readback.status_code == 200:
            data = readback.json()
            if data.get("status") != "draft":
                return {"erro": "Readback não confirmou draft; inspecionar", "page_id": page_id}
            return {"page_id": page_id, "link": data.get("link"), "atualizada": page_id != 0}
    except Exception:
        return {"page_id": page_id, "link": resultado.get("link"), "atualizada": page_id != 0}

    return {"page_id": page_id, "link": resultado.get("link"), "atualizada": page_id != 0}


# --- M04.17C: escrita de COMPARATIVO via MCP -------------------------------
# NOTÍCIAS usam apenas o fluxo editorial assinado. Escritas CPT legadas não
# podem contornar esse controle: o transporte MCP direto é somente leitura.
#
# Por que o comparativo NÃO pode ir pelo REST: o CPT `comparativo` é
# registrado com show_in_rest=true, mas SEM `meta` — ou seja, os campos
# _conexo_prod_*, _conexo_nota_*, _conexo_buy_* e _conexo_crit_* NÃO são
# graváveis pelo REST. Um comparativo criado por POST /wp/v2/comparativo
# nasceria sem a tabela que o single-comparativo.php renderiza. Quem escreve
# esses campos é o servidor MCP (create_comparativo), no PHP.
#
# Por que MCP e não uma chamada direta ao REST: o MCP valida os parâmetros
# (limites de 3 produtos e 6 critérios, sanitização, escopo de post_type) e
# grava os metas no mesmo passo. É o contrato já testado em produção (post
# 9649 criado como draft pelo create_review, com verificação anônima 401 e
# permalink 404).
#
# Sem dependência nova: requests já é dependência do projeto.

MCP_ENDPOINT = "/wp-json/conexo/v1/mcp/execute"


def executar_ferramenta_mcp(wp_url: str, wp_user: str, wp_app_password: str,
                             tool: str, params: dict = None,
                             timeout: int = 10) -> dict:
    """Executa uma ferramenta do MCP do ConexoTech.

    Retorna {"ok": True, "result": {...}} ou {"erro": "..."}. Nunca levanta:
    quem chama é um pipeline, e exceção aqui vira queda no meio do fluxo.
    """
    read_tools = {"ping", "site_info", "get_ficha", "validate_article", "get_best_price",
                  "suggest_internal_links", "seo_audit", "generate_schema", "list_drafts", "cxaf_schema"}
    if tool not in read_tools:
        return {"erro": "MCP direto de escrita bloqueado; usar fluxo editorial assinado"}
    wp_url = (wp_url or "").rstrip("/")
    if not wp_url or not wp_user or not wp_app_password:
        return {"erro": "WP_URL/WP_USER/WP_APP_PASSWORD ausentes no .env"}
    if not tool:
        return {"erro": "tool obrigatorio"}
    headers = {
        "Authorization": _auth_header(wp_user, wp_app_password),
        "Content-Type": "application/json",
        "User-Agent": "MKT-Flow-P0/3.6",
    }
    try:
        resp = requests.post(
            f"{wp_url}{MCP_ENDPOINT}",
            headers=headers,
            json={"tool": tool, "params": params or {}},
            timeout=timeout,
        )
    except requests.Timeout:
        return {"erro": f"MCP timeout após {timeout}s"}
    except Exception as e:
        return {"erro": f"Falha MCP: {str(e)[:200]}"}

    if resp.status_code not in (200, 201):
        return {"erro": f"MCP {resp.status_code}: {resp.text[:300]}"}
    try:
        data = resp.json()
    except Exception:
        return {"erro": f"MCP resposta nao-JSON: {resp.text[:200]}"}
    if not isinstance(data, dict):
        return {"erro": "MCP resposta inesperada (nao e' objeto)"}
    if not data.get("ok"):
        return {"erro": data.get("erro") or "MCP recusou a chamada",
                "resposta": data}
    return {"ok": True, "result": data.get("result") or {}}


def publicar_comparativo(contrato: dict, wp_url: str, wp_user: str,
                         wp_app_password: str, timeout: int = 10) -> dict:
    """Valida comparativo legado, mas bloqueia escrita MCP direta.

    O contrato passa por `contrato_para_mcp`, que valida a estrutura E roda o
    gate de valor por produto (M04.17A). Contrato sem evidência por produto
    NAO chega ao WordPress: nem uma requisição é feita.

    Retorna erro explícito: o contrato assinado do Gate é obrigatório.
    Nunca levanta: contrato inválido vira {"erro"} com a lista de erros.
    """
    from mkt_flow_p0.comparativo_contract import ContratoInvalido, contrato_para_mcp

    try:
        params = contrato_para_mcp(contrato)
    except ContratoInvalido as erro:
        return {"erro": "contrato invalido: " + "; ".join(erro.erros),
                "erros_contrato": erro.erros,
                "avisos_contrato": erro.avisos}

    # Fail-closed na fronteira de escrita: documento inteiro no corpo é o
    # defeito que a auditoria encontrou em producao (review 9183). Melhor
    # recusar do que mandar o post inteiro.
    conteudo = str(params.get("content") or "")
    baixo = conteudo.lower()
    if "<!doctype" in baixo or "<html" in baixo or "<head" in baixo:
        return {"erro": "content com documento HTML completo: "
                        "o post receberia o documento inteiro, nao o corpo"}

    # O MCP direto e somente leitura. Nao simular sucesso de uma escrita
    # proibida nem recorrer ao REST sem contrato editorial assinado.
    return {"erro": "MCP direto de escrita bloqueado: criar rascunho pelo transporte editorial canônico assinado",
            "status": "blocked", "retry_automatic": False}
