"""Optional, private WordPress draft staging for unreviewed RSS candidates.

Never publishes, schedules, approves SEO, downloads images or bypasses a live
Editorial Gate. The independent factual review remains mandatory for publish.
"""
import hashlib
import re
import unicodedata
from urllib.parse import urlsplit, unquote

import requests
import uuid



def _post_persist_remediation(post_id):
    """Optional handoff; never changes the outcome of a persisted draft.

    Uses the existing MKT-RSS executor and dedicated authorized WP service.
    Default off until the service identity and endpoint are verified.
    """
    import os
    if os.environ.get("CONEXO_GATE_REMEDIATION_AUTO") != "1":
        return "not_configured"
    try:
        from mkt_flow_p0.conexo_remediation import run_remediation, wordpress_transport
        result = run_remediation(wordpress_transport(), apply=True,
                                 only_post_id=post_id, max_changes=1)
        return "draft_excerpt_saved" if result["writes"] == 1 else "requires_review"
    except Exception:
        # The persisted draft survives a separate bridge error.
        return "bridge_failed_inspect"

# Staging Hostinger descontinuado em 25/11/2026 — nao sera reativado.
# Nenhum destino de homologacao WordPress existe mais.
# Ver docs/STAGING_DESCONTINUADO_20261125.md
ALLOWED_SITES = frozenset(("https://conexotech.com.br",))


def _slug(title, source_url):
    """Stable source-based slug; changing an AI-generated title cannot fork a post."""
    path = unquote(urlsplit(source_url).path).strip("/").split("/")[-1]
    normalized = unicodedata.normalize("NFKD", path)
    ascii_path = normalized.encode("ascii", "ignore").decode("ascii").lower()
    prefix = re.sub(r"[^a-z0-9]+", "-", ascii_path).strip("-")[:60].strip("-")
    token = hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:12]
    return (prefix or "pauta") + "-" + token


def _legacy_slug(title, source_url):
    """Recognize drafts created by the earlier title-based algorithm."""
    normalized = unicodedata.normalize("NFKD", title)
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii").lower()
    prefix = re.sub(r"[^a-z0-9]+", "-", ascii_title).strip("-")[:60].strip("-")
    token = hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:12]
    return (prefix or "pauta") + "-" + token


def _matches_expected(post, title, content, allowed_slugs, featured_media_id=None,
                      excerpt=None, author_id=None):
    """Never report delivery success without version readback (edit context)."""
    if not isinstance(post, dict):
        return False
    if (type(post.get("id")) is not int or post["id"] <= 0
            or post.get("status") not in ("draft", "pending")
            or post.get("slug") not in allowed_slugs):
        return False
    body, heading = post.get("content"), post.get("title")
    if featured_media_id is not None and post.get("featured_media") != featured_media_id:
        return False
    if excerpt is not None and (not isinstance(post.get('excerpt'), dict)
                                or post['excerpt'].get('raw') != excerpt):
        return False
    if author_id is not None and post.get('author') != author_id:
        return False
    return (isinstance(body, dict) and body.get("raw") == content
            and isinstance(heading, dict) and heading.get("raw") == title.strip())


def _source_ok(url):
    if not isinstance(url, str) or not url or any(c.isspace() for c in url):
        return False
    try:
        u = urlsplit(url)
        return (u.scheme == "https" and bool(u.hostname) and "." in u.hostname
                and not u.username and not u.password and not u.fragment
                and u.port in (None, 443))
    except ValueError:
        return False


def stage_rss_draft(*, title, content, source_url, wp_url, wp_user, wp_password,
                    featured_media_id=None, media_rights_confirmed=False,
                    timeout=15, request_client=requests, excerpt=None, author_id=None,
                    core_root=None, actor_id=None, trace_run_id=None,
                    db_path=None, operator_identity=None, origin_kind="RSS_LIVE",
                    slug_key=None, pacote_editorial=None):
    """Create or reuse a draft by deterministic source slug, after readback.

    On network uncertainty, never issue a second create request automatically.
    Uses the canonical editorial transport for write operations.
    """
    from mkt_flow_p0.editorial_transport import publish_package
    from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao

    target = (wp_url or "").rstrip("/")
    if (target not in ALLOWED_SITES or not wp_user or not wp_password
            or not isinstance(title, str) or len(title.strip()) < 10
            or not isinstance(content, str) or len(content.strip()) < 150
            or not _source_ok(source_url)):
        return {"acao": "bloqueado", "motivo": "entrada_rascunho_invalida", "escreveu": False}
    if ((excerpt is not None and (not isinstance(excerpt, str) or not excerpt.strip()))
            or (author_id is not None and (type(author_id) is not int or author_id <= 0))):
        return {"acao": "bloqueado", "motivo": "metadados_rascunho_invalidos", "escreveu": False}
    if featured_media_id is not None:
        if (type(featured_media_id) is not int or featured_media_id <= 0
                or media_rights_confirmed is not True):
            return {"acao": "bloqueado", "motivo": "imagem_sem_direitos_ou_id",
                    "escreveu": False}
    elif media_rights_confirmed is True:
        return {"acao": "bloqueado", "motivo": "imagem_id_ausente", "escreveu": False}
    if not core_root:
        return {"acao": "bloqueado", "motivo": "core_root_obrigatorio_para_fluxo_canonico", "escreveu": False}
    if not actor_id or type(actor_id) is not int or actor_id <= 0:
        return {"acao": "bloqueado", "motivo": "actor_id_invalido", "escreveu": False}

    # Destino fail-closed (portado da sessao de 31/12, adaptado a assinatura
    # real de wp_destination.resolve): valida com as credenciais EXPLICITAS
    # do chamador antes de qualquer chamada de rede. O modo production e
    # presumido so neste ponto porque esta funcao ja exige credenciais,
    # core_root e actor explicitos; o ambiente de validacao (rss-homolog)
    # e qualquer destino fora do site canonico continuam bloqueando.
    try:
        import os as _os
        from mkt_flow_p0.wp_destination import resolve as _resolve_wp_destination
        _env = dict(_os.environ)
        _env.update({
            "WP_URL": target,
            "WP_USER": wp_user or "",
            "WP_APP_PASSWORD": wp_password or "",
            "WP_OPERATION_MODE": _env.get("WP_OPERATION_MODE") or "production",
        })
        _resolve_wp_destination("draft", env=_env)
    except ValueError as exc:
        return {"acao": "bloqueado",
                "motivo": f"destino_wp_falha_closed: {str(exc)[:120]}",
                "escreveu": False}

    slug = _slug(title, slug_key or source_url)
    article_id = f"rss_{slug}"
    content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    version_sha256 = hashlib.sha256(f"{article_id}:{content}:{slug}".encode("utf-8")).hexdigest()

    # Preflight: check for existing draft by slug (read-only)
    auth = (wp_user, wp_password)
    endpoint = (wp_url or "").rstrip("/") + "/wp-json/wp/v2/posts"
    try:
        matches = []
        slugs = {slug} if slug_key else {slug, _legacy_slug(title, source_url)}
        for candidate in dict.fromkeys(slugs):
            existing = request_client.get(
                endpoint, params={"slug": candidate, "context": "edit",
                                   "status": ["draft", "pending", "publish", "future", "private"]},
                auth=(wp_user, wp_password), timeout=timeout, allow_redirects=False)
            if existing.status_code != 200:
                return {"acao": "falha", "motivo": "consulta_wp_indisponivel", "escreveu": False,
                        "retry_automatic": False}
            found = existing.json()
            if not isinstance(found, list):
                return {"acao": "falha", "motivo": "consulta_wp_invalida", "escreveu": False,
                        "retry_automatic": False}
            matches.extend(found)
        ids = {x.get("id") for x in matches if isinstance(x, dict)}
        if matches:
            if len(ids) != 1 or not all(isinstance(x, dict) for x in matches):
                return {"acao": "bloqueado", "motivo": "slug_ja_ocupado", "escreveu": False,
                        "retry_automatic": False}
            post_id = next(iter(ids))
            if type(post_id) is not int or post_id <= 0:
                return {"acao": "bloqueado", "motivo": "resposta_wp_invalida", "escreveu": False,
                        "retry_automatic": False}
            verified = request_client.get(endpoint + "/" + str(post_id),
                                          params={"context": "edit"}, auth=(wp_user, wp_password),
                                    timeout=timeout, allow_redirects=False)
            current = verified.json() if verified.status_code == 200 else {}
            if not _matches_expected(current, title, content, slugs,
                                     featured_media_id, excerpt, author_id):
                return {"acao": "bloqueado", "motivo": "versao_rascunho_divergente",
                        "post_id": post_id, "escreveu": False, "retry_automatic": False}
            return {"acao": "publicado_rascunho", "post_id": post_id,
                    "status": current["status"], "wp_link": current.get("link"),
                    "escreveu": False, "reutilizado": True, "revisao_factual": "PENDENTE"}

        # Media validation (read-only)
        if featured_media_id is not None:
            media = request_client.get(
                (wp_url or "").rstrip("/") + "/wp-json/wp/v2/media/" + str(featured_media_id),
                params={"context": "edit", "_fields": "id,media_type,mime_type,alt_text"},
                auth=(wp_user, wp_password), timeout=timeout, allow_redirects=False)
            data = media.json() if media.status_code == 200 else {}
            if (not isinstance(data, dict) or data.get("id") != featured_media_id
                    or data.get("media_type") != "image"
                    or data.get("mime_type") not in ("image/jpeg", "image/png", "image/webp")
                    or not isinstance(data.get("alt_text"), str)
                    or not data["alt_text"].strip()):
                return {"acao": "bloqueado", "motivo": "midia_wp_nao_validada",
                        "escreveu": False, "retry_automatic": False}

        # Build editorial package for RSS draft
        version_id = str(uuid.uuid4())
        run_id = trace_run_id or str(uuid.uuid4())
        version_number = 1

        pacote = {
            "stage": "stage",
            "payload": {
                "wordpress": {
                    "post_id": 0,
                    "title": title.strip(),
                    "content": content,
                    "slug": slug,
                    "featured_media": featured_media_id or 0,
                    "categories": [10],  # default category for RSS drafts
                    "author": author_id or 0,
                    "excerpt": excerpt or "",
                },
                "content": content,
                "article_id": article_id,
                "version_id": version_id,
                "version_sha256": version_sha256,
                "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "version_number": version_number,
                "substantive_review": {"article_format": "rss_rascunho"},
                # Procedencia obrigatoria do transporte canonico: o rascunho
                # so existe porque o motor MKT-RSS gerou este conteudo a
                # partir de RSS. A evidencia de geracao acompanha o pacote;
                # a revisao factual humana continua pendente e obrigatoria.
                "origin": {
                    "producer": "mkt_rss",
                    "kind": origin_kind if origin_kind in ("RSS_LIVE", "QUEUED_RSS") else "RSS_LIVE",
                    "evidence": {
                        "generation_status": "PASS",
                        "content_sha256": content_sha256,
                    },
                },
            },
            "trace_run_id": run_id,
        }

        # Call canonical editorial transport (intent="stage" for draft)
        if pacote_editorial is not None:
            wp_map = ((pacote_editorial.get("payload") or {}).get("wordpress")
                      if isinstance(pacote_editorial, dict) else None)
            if (not isinstance(wp_map, dict)
                    or wp_map.get("title") != title.strip()
                    or wp_map.get("content") != content
                    or wp_map.get("slug") != slug
                    or (featured_media_id is not None
                        and wp_map.get("featured_media") != featured_media_id)):
                return {"acao": "bloqueado", "motivo": "pacote_editorial_divergente",
                        "escreveu": False, "retry_automatic": False}
            pacote = pacote_editorial
        try:
            resultado = publish_package(
                pacote,
                core_root=core_root,
                wp_url=wp_url,
                wp_user=wp_user,
                wp_password=wp_password,
                actor_id=actor_id,
                intent="stage",
                timeout=timeout,
                trace_run_id=trace_run_id,
                db_path=db_path,
                operator_identity=operator_identity,
            )
        except Exception as e:
            return {"acao": "falha", "motivo": f"transporte_editorial_falhou: {str(e)[:150]}",
                    "escreveu": False, "retry_automatic": False}

        if isinstance(resultado, dict) and "erro" in resultado:
            return {"acao": "bloqueado", "motivo": f"transporte_editorial: {resultado.get('reason', resultado['erro'])}",
                    "escreveu": False, "retry_automatic": False}

        post_id = resultado.get("post_id")
        if not post_id or type(post_id) is not int or post_id <= 0:
            return {"acao": "falha", "motivo": "transporte_nao_retornou_post_id_valido",
                    "escreveu": False, "retry_automatic": False}

        # Readback to confirm draft
        try:
            verified = request_client.get(
                endpoint + "/" + str(post_id),
                params={"context": "edit"}, auth=(wp_user, wp_password),
                timeout=timeout, allow_redirects=False)
            readback = verified.json() if verified.status_code == 200 else {}
            if not _matches_expected(readback, title, content, {slug}, featured_media_id, excerpt, author_id):
                return {"acao": "falha", "motivo": "readback_wp_divergente_inspecionar",
                        "post_id": post_id, "escreveu": True, "retry_automatic": False}
            if readback.get("status") != "draft":
                return {"acao": "falha", "motivo": "readback_nao_confirmou_draft",
                        "post_id": post_id, "escreveu": True, "retry_automatic": False}
        except Exception:
            return {"acao": "falha", "motivo": "readback_wp_indisponivel_inspecionar",
                    "post_id": post_id, "escreveu": True, "retry_automatic": False}

        remediation = _post_persist_remediation(post_id)
        return {"acao": "publicado_rascunho", "post_id": post_id, "status": "draft",
                "wp_link": resultado.get("link"), "escreveu": True,
                "revisao_factual": "PENDENTE", "retry_automatic": False,
                "remediation": remediation}
    except (requests.RequestException, ValueError, KeyError, TypeError) as e:
        return {"acao": "falha", "motivo": f"transporte_indeterminado: {str(e)[:120]}",
                "slug": slug, "escreveu": False, "retry_automatic": False}
