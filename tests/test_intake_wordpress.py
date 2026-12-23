"""Ligacao intake -> WordPress: dry-run, idempotencia, direitos e fail-closed."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from mkt_flow_p0 import intake_wordpress as mod
from mkt_flow_p0.conexo_receipt import verificar
from mkt_flow_p0.format import markdown_para_html
from mkt_flow_p0.wp_draft_staging import _slug

ROOT = Path(__file__).resolve().parents[1]
PKG = json.loads((ROOT / "pautas/inbox/evergreen-camera-v5.intake.json")
                 .read_text(encoding="utf-8"))
KEY = "evergreen-camera-50mp-2026-12-22-v5"
TITULO = "Hisense QD6SF: guia documental da ficha oficial"
MARKDOWN = ("# " + TITULO + "\n\n"
            + ("Texto documental apoiado nas claims do pacote [c1][s1]. " * 5))
HTML = markdown_para_html(MARKDOWN)
CRED = {"wp_url": "https://conexotech.com.br", "wp_user": "user",
        "wp_password": "synthetic-private-password", "core_root": "/fake/core",
        "actor_id": 4, "pacote_canonico": False, "gate_key": "k" * 40}


class Resp:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeHTTP:
    def __init__(self, *, media_id=None, media_slug="", post_existente=None):
        self.media_id = media_id
        self.media_slug = media_slug
        self.post_existente = post_existente
        self.gets = []
        self.posts = []

    def get(self, url, **kwargs):
        self.gets.append((url, kwargs))
        if url.endswith("/wp/v2/media"):
            itens = ([{"id": self.media_id, "slug": self.media_slug}]
                     if self.media_id else [])
            return Resp(200, itens)
        if "/wp/v2/media/" in url:
            return Resp(200, {"id": self.media_id or 501, "media_type": "image",
                              "mime_type": "image/webp", "alt_text": "Alt"})
        params = kwargs.get("params") or {}
        if "/wp/v2/posts/" in url and "slug" not in params:
            return Resp(200, self.post_existente or _post_existente())
        if url.endswith("/wp/v2/posts"):
            return Resp(200, [self.post_existente] if self.post_existente else [])
        return Resp(404, {})

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        if url.endswith("/wp/v2/media"):
            return Resp(201, {"id": 501})
        if "/wp/v2/media/" in url:
            return Resp(200, {"id": 501})
        if url.endswith("/wp/v2/posts"):
            return Resp(201, {"id": 9752})
        if "/wp/v2/posts/" in url:
            return Resp(200, {"id": 9752})
        return Resp(404, {})


def _post_existente(media_id=501):
    return {"id": 9752, "status": "draft", "slug": _slug(TITULO, KEY),
            "content": {"raw": HTML}, "title": {"raw": TITULO},
            "featured_media": media_id,
            "link": "https://conexotech.com.br/?p=9752"}


def _media_dir(tmp_path, slots=("capa",)):
    for slot in slots:
        (tmp_path / f"{slot}.webp").write_bytes(b"RIFF-fake-webp")
    return tmp_path


def _links(monkeypatch, http):
    monkeypatch.setattr(mod.requests, "get", http.get)
    monkeypatch.setattr(mod.requests, "post", http.post)


def test_dry_run_e_padrao_e_nao_escreve(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path), **CRED)
    assert r["acao"] == "dry-run"
    assert r["escreveu"] is False and r["post_id"] is None
    assert r["publication_authorized"] is False
    slots = [m["slot"] for m in r["criaria"]["midias"]]
    assert "capa" in slots
    assert http.gets == [] and http.posts == []


def test_sem_credencial_falha_fechado(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        wp_url="", wp_user="", wp_password="", core_root="/fake/core",
        actor_id=4, execute=True)
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "credenciais_wp_ausentes"
    assert http.gets == [] and http.posts == []


def test_execute_cria_uma_vez_e_reexecucao_reaproveita(tmp_path, monkeypatch):
    publish = patch("mkt_flow_p0.editorial_transport.publish_package",
                    return_value={"post_id": 9752, "status": "draft",
                                  "link": "https://conexotech.com.br/?p=9752"})
    with publish as mock_pub:
        http = FakeHTTP()
        _links(monkeypatch, http)
        r1 = mod.criar_rascunho_intake(
            pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
            execute=True, **CRED)
        assert r1["acao"] == "rascunho_criado"
        assert r1["escreveu"] is True and r1["post_id"] == 9752
        assert r1["midias"]["capa"]["media_id"] == 501
        assert mock_pub.call_count == 1

        http2 = FakeHTTP(media_id=501, media_slug=f"intake-{KEY}-capa",
                         post_existente=_post_existente())
        _links(monkeypatch, http2)
        r2 = mod.criar_rascunho_intake(
            pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
            execute=True, **CRED)
        assert r2["acao"] == "rascunho_reutilizado"
        assert r2["reutilizado"] is True and r2["escreveu"] is False
        assert mock_pub.call_count == 1  # nao cria de novo


def test_capa_sem_direitos_bloqueia(tmp_path, monkeypatch):
    plano = [{"slot": "capa", "arquivo": str(tmp_path / "capa.webp"),
              "mime": "image/webp", "alt": "Alt", "credito": "",
              "direitos": "candidate_unverified", "enviavel": True}]
    (tmp_path / "capa.webp").write_bytes(b"RIFF-fake-webp")
    monkeypatch.setattr(mod, "plano_de_midia", lambda pkg, media_dir: plano)
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=tmp_path,
        execute=True, **CRED)
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "capa_sem_direitos"
    assert http.posts == []


def test_capa_declarada_sem_arquivo_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=tmp_path,
        execute=True, **CRED)
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "capa_ausente_no_media_dir"


def _core(base):
    base.mkdir(parents=True, exist_ok=True)
    (base / "docs").mkdir(exist_ok=True)
    (base / "AGENTS.md").write_text("diretriz", encoding="utf-8")
    (base / "docs" / "EDITORIAL_DNA_V1.md").write_text("dna", encoding="utf-8")
    (base / "docs" / "EDITORIAL_WORKFLOW.md").write_text("workflow", encoding="utf-8")
    return base


def test_pacote_canonico_intake_valido(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    with patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {"post_id": 9752, "status": "draft",
                                 "link": "https://conexotech.com.br/?p=9752"}
        r = mod.criar_rascunho_intake(
            pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
            execute=True, **{**CRED, "core_root": str(core),
                             "pacote_canonico": True})
    assert r["acao"] == "rascunho_criado"
    assert r["recibo_meta"] == "gravado"
    chamada = [kw for url, kw in http.posts if url.endswith("/wp/v2/posts/9752")][0]
    assert verificar(json.loads(
        chamada["json"]["meta"]["_cxeg_signed_receipt"]), "k" * 40) is True
    pacote = mock_pub.call_args[0][0]
    assert pacote["schema_version"] == "editorial-workflow/2"
    assert pacote["stage"] == "draft"
    payload = pacote["payload"]
    assert payload["author"] == "bot-editor"
    assert payload["genre"] == PKG["genre"]
    assert payload["durability"] in ("news", "evergreen")
    assert payload["audience"]
    assert payload["disclosure"].startswith("Artigo documental")
    assert len(payload["sources"]) == len(PKG["sources"])
    assert payload["sources"][0]["url"] == PKG["sources"][0]["url"]
    assert payload["origin"]["kind"] == PKG["origin_kind"]
    assert payload["images"]
    esperado = hashlib.sha256(json.dumps(
        payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    assert pacote["version_sha256"] == esperado


def test_modo_pendente_cria_rascunho_privado_e_registra_pendencias(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    pend = ["alegação não conferida: c1", "revisão humana separada pendente"]
    monkeypatch.setattr(
        mod, "diagnosticar_pacote",
        lambda pacote, core_root: {"errors": [], "blockers": pend,
                                   "human_pending_only": False})
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_pendente_criado"
    assert r["post_id"] == 9752 and r["escreveu"] is True
    assert r["pendencias_humanas"] == pend
    assert r["publication_authorized"] is False
    assert r["recibo_meta"] == "gravado"
    chamada = [kw for url, kw in http.posts if url.endswith("/wp/v2/posts/9752")][0]
    meta = json.loads(chamada["json"]["meta"]["_cxeg_signed_receipt"])
    assert verificar(meta, "k" * 40) is True
    criacao = [kw for url, kw in http.posts if url.endswith("/wp/v2/posts")]
    assert criacao and criacao[0]["json"]["status"] == "draft"


def test_modo_pendente_schema_invalido_ainda_bloqueia(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(
        mod, "diagnosticar_pacote",
        lambda pacote, core_root: {"errors": ["schema_version invalida"],
                                   "blockers": []})
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "bloqueado"
    assert "schema_invalido" in r["motivo"]
    assert not [1 for url, _ in http.posts if url.endswith("/wp/v2/posts")]


def test_modo_pendente_reexecucao_reaproveita(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP(media_id=501, media_slug=f"intake-{KEY}-capa",
                    post_existente=_post_existente())
    _links(monkeypatch, http)
    monkeypatch.setattr(
        mod, "diagnosticar_pacote",
        lambda pacote, core_root: {"errors": [], "blockers": ["p"],
                                   "human_pending_only": False})
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_reutilizado"
    assert r["reutilizado"] is True and r["escreveu"] is False
