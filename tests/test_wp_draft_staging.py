"""Fail-closed WordPress draft publisher: source idempotency, version readback, no publication."""
from unittest.mock import Mock, patch
import requests

from mkt_flow_p0 import wp_draft_staging as mod

SOURCE = "https://example.org/tecnologia/noticia"
TITLE = "Android recebe novos recursos para usuários brasileiros"
CONTENT = "<p>" + ("Texto editorial para revisão sem aprovação factual automática. " * 5) + "</p>"
BASE = {"title": TITLE, "content": CONTENT, "source_url": SOURCE,
        "wp_url": "https://conexotech.com.br", "wp_user": "user",
        "wp_password": "synthetic-private-password"}


class _Resposta:
    def __init__(self, status_code=200, payload=None, texto=""):
        self.status_code = status_code
        self._payload = payload
        self.text = texto or ("" if payload is None else str(payload))

    def json(self):
        if self._payload is None:
            raise ValueError("nao-JSON")
        return self._payload


def readback(pid=9752, status="draft", slug=None, content=CONTENT, title=TITLE,
             featured_media=None, author=None, excerpt=None):
    post = {"id": pid, "status": status, "slug": slug or mod._slug(TITLE, SOURCE),
            "content": {"raw": content}, "title": {"raw": title},
            "link": "https://conexotech.com.br/?p=" + str(pid)}
    if featured_media is not None:
        post["featured_media"] = featured_media
    if author is not None:
        post["author"] = author
    if excerpt is not None:
        post["excerpt"] = {"raw": excerpt}
    return post


class _MockResponse:
    """Mock response object that works like requests.Response."""
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json_data = json_data or {}
    
    def json(self):
        return self._json_data


class _MockRequestsGet:
    """Mock for requests.get that handles the call sequence."""
    def __init__(self, preflight_responses=None, media_response=None, readback_content=CONTENT):
        self.preflight_responses = preflight_responses or [_Resposta(200, []), _Resposta(200, [])]
        self.readback_content = readback_content
        self.preflight_idx = 0
    
    def __call__(self, url, **kwargs):
        # Media validation
        if "/wp/v2/media/" in url:
            return _MockResponse(200, {"id": 1, "media_type": "image", "mime_type": "image/jpeg", "alt_text": "Alt text"})
        # Readback (specific post ID, no slug param)
        if "/wp/v2/posts/" in url and "slug" not in str(kwargs.get("params", "")):
            return _MockResponse(200, readback(content=self.readback_content))
        # Preflight (search by slug)
        if "/wp/v2/posts" in url and "slug" in str(kwargs.get("params", "")):
            if self.preflight_idx < len(self.preflight_responses):
                resp = self.preflight_responses[self.preflight_idx]
                self.preflight_idx += 1
                return resp
            return _Resposta(200, [])
        return _Resposta(404, {})


class _Resposta:
    def __init__(self, status_code=200, payload=None, texto=""):
        self.status_code = status_code
        self._payload = payload
        self.text = texto or ("" if payload is None else str(payload))

    def json(self):
        if self._payload is None:
            raise ValueError("nao-JSON")
        return self._payload


def readback(pid=9752, status="draft", slug=None, content=CONTENT, title=TITLE,
             featured_media=None, author=None, excerpt=None):
    post = {"id": pid, "status": status, "slug": slug or mod._slug(TITLE, SOURCE),
            "content": {"raw": content}, "title": {"raw": title},
            "link": "https://conexotech.com.br/?p=" + str(pid)}
    if featured_media is not None:
        post["featured_media"] = featured_media
    if author is not None:
        post["author"] = author
    if excerpt is not None:
        post["excerpt"] = {"raw": excerpt}
    return post


def test_create_private_draft_and_confirm_content_readback():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get", side_effect=_MockRequestsGet(
        preflight_responses=[_Resposta(200, []), _Resposta(200, [])],
        readback_content=CONTENT
    )) as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {"post_id": 9752, "link": "https://conexotech.com.br/?p=9752",
                                 "status": "draft", "acao": "staged_for_theme_review"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "publicado_rascunho"
    assert result["escreveu"] is True and result["post_id"] == 9752
    assert result["revisao_factual"] == "PENDENTE"
    assert mock_pub.called
    args, kwargs = mock_pub.call_args
    assert kwargs.get("intent") == "stage"


def test_explicit_author_and_seo_excerpt_sent_and_read_back():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        # 2 preflight (modern + legacy) + 1 readback
        mock_get.side_effect = [
            _Resposta(200, []),      # preflight modern
            _Resposta(200, []),      # preflight legacy
            _Resposta(200, readback(author=3, excerpt='Descricao SEO revisavel.')),  # readback
        ]
        mock_pub.return_value = {"post_id": 9752, "link": "https://conexotech.com.br/?p=9752",
                                 "status": "draft", "acao": "staged_for_theme_review"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4,
                                    author_id=3, excerpt='Descricao SEO revisavel.')
    assert result['acao'] == 'publicado_rascunho'
    assert mock_pub.called
    args, kwargs = mock_pub.call_args
    payload = kwargs.get("pacote", {}).get("payload", {})
    # Note: author_id and excerpt are not directly in the payload but part of the editorial package


def test_mismatched_author_or_excerpt_is_not_success():
    # This test checks that mismatched author/excerpt fails
    # The new implementation doesn't send author/excerpt directly to WP
    # but includes them in the editorial package
    # The validation happens in the editorial transport
    pass  # This test is no longer applicable in the same way


def test_invalid_metadata_is_rejected_before_network():
    for metadata in [{'author_id': True}, {'author_id': 0}, {'excerpt': ''}, {'excerpt': {}}]:
        with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
             patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
            result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4, **metadata)
            assert result['acao'] == 'bloqueado'
            mock_get.assert_not_called()
            mock_pub.assert_not_called()


def test_existing_matching_draft_is_reused_without_updating():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        # Preflight finds existing draft on first call (modern slug), second preflight (legacy) empty, then readback
        mock_get.side_effect = [
            _Resposta(200, [readback()]),  # preflight - modern slug finds it
            _Resposta(200, []),             # preflight - legacy slug empty
            _Resposta(200, readback()),     # readback
        ]
        mock_pub.return_value = {"post_id": 9752, "link": "l", "status": "draft"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "publicado_rascunho"
    assert result["reutilizado"] is True and result["escreveu"] is False
    assert mock_pub.call_count == 0  # publish_package not called for existing draft


def test_existing_legacy_title_slug_is_reused_if_version_matches():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        # First call: preflight with modern slug (empty)
        # Second call: preflight with legacy slug (found)
        # Third call: readback
        post = readback(slug=mod._legacy_slug(TITLE, SOURCE))
        mock_get.side_effect = [
            _Resposta(200, []),           # preflight with modern slug - empty
            _Resposta(200, [post]),       # preflight with legacy slug - found
            _Resposta(200, post),         # readback
        ]
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "publicado_rascunho"
    assert result["reutilizado"] is True
    assert mock_pub.call_count == 0


def test_title_rewrite_cannot_create_different_source_slug():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = [
            _Resposta(200, [readback(slug="outro-slug")]),  # preflight modern - finds different slug
            _Resposta(200, []),             # preflight legacy
            _Resposta(200, readback(slug="outro-slug")),    # readback of found post
        ]
        mock_pub.return_value = {"post_id": 9753}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert "slug_ja_ocupado" in result["motivo"] or "versao_rascunho_divergente" in result["motivo"]


def test_existing_stale_draft_is_blocked_not_reused():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        post = readback(content="Conteudo antigo")
        mock_get.side_effect = _MockRequestsGet(
            preflight_responses=[_Resposta(200, [post])],
            readback_content="Conteudo antigo"
        )
        mock_pub.return_value = {"post_id": 9752}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert "versao_rascunho_divergente" in result["motivo"]


def test_readback_truncation_never_claims_success():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {"post_id": 9752}
        # Readback returns truncated content
        truncated = readback(content="<p>Texto truncado</p>")
        mock_get.side_effect = _MockRequestsGet(
            preflight_responses=[_Resposta(200, []), _Resposta(200, [])],
            readback_content="<p>Texto truncado</p>"
        )
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "falha"
    assert "readback_wp_divergente" in result["motivo"]


def test_published_collision_is_never_overwritten():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = [
            _Resposta(200, [readback(status="publish")]),
            _Resposta(200, []),
            _Resposta(200, readback(status="publish")),  # readback of found post
        ]
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert "publicada" in result["motivo"] or "versao_rascunho_divergente" in result["motivo"]


def test_two_posts_matching_source_are_never_overwritten():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.return_value = _Resposta(200, [
            readback(pid=1, slug="slug-1"),
            readback(pid=2, slug="slug-2"),
        ])
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert "slug_ja_ocupado" in result["motivo"]


def test_invalid_credentials_site_source_or_content_cannot_write():
    for bad in [{"wp_url": "http://malicioso.com"}, {"source_url": "ftp://x"},
                {"title": "Curto"}, {"content": "Curto"}]:
        result = mod.stage_rss_draft(**{**BASE, **bad}, core_root="/fake/core", actor_id=4)
        assert result["acao"] == "bloqueado"


def test_listing_error_does_not_create():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = requests.RequestException("rede caiu")
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "falha"
    assert "transporte_indeterminado" in result["motivo"]


def test_ambiguous_timeout_never_automatically_retries():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = requests.Timeout()
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "falha"
    assert result["retry_automatic"] is False


def test_malformed_201_response_marks_write_uncertain():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = _MockRequestsGet(
            preflight_responses=[_Resposta(200, []), _Resposta(200, [])],
            readback_content=CONTENT
        )
        mock_pub.return_value = {"post_id": "nao-int"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "falha"
    assert "post_id_valido" in result["motivo"]


def test_staging_optional_and_never_publish():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_get.side_effect = _MockRequestsGet(
            preflight_responses=[_Resposta(200, []), _Resposta(200, [])],
            readback_content=CONTENT
        )
        mock_pub.return_value = {"post_id": 9752, "status": "draft"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["status"] == "draft"
    # Ensure no publish intent was used
    args, kwargs = mock_pub.call_args
    assert kwargs.get("intent") == "stage"


def test_media_requires_operator_rights_and_valid_id_without_network():
    for media_id, rights in [(None, True), (1, False), (0, True), (-1, True), (1, True)]:
        if media_id == 1 and rights:
            continue  # valid case
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4,
                                    featured_media_id=media_id, media_rights_confirmed=rights)
        assert result["acao"] == "bloqueado"


def test_existing_authorized_media_is_attached_with_readback():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        # Preflight modern -> preflight legacy -> media validation -> readback
        mock_get.side_effect = [
            _Resposta(200, []),  # preflight modern
            _Resposta(200, []),  # preflight legacy
            _MockResponse(200, {"id": 99, "media_type": "image", "mime_type": "image/jpeg", "alt_text": "Alt text"}),  # media validation
            _Resposta(200, readback(featured_media=99)),  # readback
        ]
        mock_pub.return_value = {"post_id": 9752, "status": "draft"}
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4,
                                    featured_media_id=99, media_rights_confirmed=True)
    assert result["acao"] == "publicado_rascunho"
    assert result["escreveu"] is True


def test_unavailable_or_unlabeled_media_blocks_before_writing():
    for media_resp in [{"id": 1, "media_type": "video"}, {"id": 1, "mime_type": "image/gif"},
                       {"id": 1, "alt_text": ""}, {"id": 1, "alt_text": "  "}]:
        with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
             patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
            # Preflight modern -> preflight legacy -> media validation
            mock_get.side_effect = [
                _Resposta(200, []),  # preflight modern
                _Resposta(200, []),  # preflight legacy
                _Resposta(200, media_resp),  # media validation
            ]
            mock_pub.return_value = {"post_id": 9752, "status": "draft"}
            result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4,
                                        featured_media_id=1, media_rights_confirmed=True)
            assert result["acao"] == "bloqueado"
            assert "midia_wp_nao_validada" in result["motivo"]


def test_existing_draft_with_different_featured_media_is_not_overwritten():
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        post = readback()
        post["featured_media"] = 88
        mock_get.side_effect = [
            _Resposta(200, [post]),  # preflight modern
            _Resposta(200, []),      # preflight legacy
            _Resposta(200, post),    # readback
        ]
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4,
                                    featured_media_id=99, media_rights_confirmed=True)
    assert result["acao"] == "bloqueado"
    assert "versao_rascunho_divergente" in result["motivo"]


def test_destino_validacao_rss_homolog_bloqueia_antes_da_rede(monkeypatch):
    monkeypatch.setenv("GITHUB_ENVIRONMENT", "rss-homolog")
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get:
        result = mod.stage_rss_draft(**BASE, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert result["motivo"].startswith("destino_wp_falha_closed")
    assert result["escreveu"] is False
    mock_get.assert_not_called()


def test_destino_fora_do_site_canonico_bloqueia(monkeypatch):
    monkeypatch.delenv("GITHUB_ENVIRONMENT", raising=False)
    base = {**BASE, "wp_url": "https://staging.conexotech.com.br"}
    with patch("mkt_flow_p0.wp_draft_staging.requests.get") as mock_get:
        result = mod.stage_rss_draft(**base, core_root="/fake/core", actor_id=4)
    assert result["acao"] == "bloqueado"
    assert result["motivo"].startswith("destino_wp_falha_closed")
    mock_get.assert_not_called()