"""Ligacao intake -> WordPress: dry-run, idempotencia, direitos e fail-closed."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from mkt_flow_p0 import intake_wordpress as mod
from mkt_flow_p0.conexo_receipt import ReceiptError, assinar, verificar
from mkt_flow_p0.format import markdown_para_html
from mkt_flow_p0.intake_linter import lint_draft
from mkt_flow_p0.wp_draft_staging import _slug

ROOT = Path(__file__).resolve().parents[1]
PKG = json.loads((ROOT / "pautas/inbox/evergreen-camera-v5.intake.json")
                 .read_text(encoding="utf-8"))
KEY = "evergreen-camera-50mp-2026-12-22-v5"
TITULO = "Hisense QD6SF: guia documental da ficha oficial"
MARKDOWN = ("# " + TITULO + "\n\n"
            + ("Texto documental apoiado nas claims do pacote [c1][s1]. " * 5))
import re as _re
HTML = _re.sub(r"\s*\[(?:c|s)\d+\]", "", markdown_para_html(MARKDOWN))
FINGERPRINT = lint_draft(MARKDOWN, PKG)["fingerprint"]
REVIEW_REPORT_PASS = {
    "schema": "conexo-draft-review/1",
    "idempotency_key": KEY,
    "fingerprint": FINGERPRINT,
    "auditor_provider": "groq",
    "writer_provider": "openrouter",
    "auditor_equals_writer": False,
    "auditor_model": "llama-test",
    "gate_eligible": True,
    "counts": {"BLOCKER": 0, "WARN": 0, "INFO": 0},
    "findings": [],
}
REVIEW_REPORT_FAIL = {
    "schema": "conexo-draft-review/1",
    "idempotency_key": KEY,
    "fingerprint": FINGERPRINT,
    "auditor_provider": "groq",
    "writer_provider": "openrouter",
    "auditor_equals_writer": False,
    "auditor_model": "llama-test",
    "gate_eligible": False,
    "counts": {"BLOCKER": 1, "WARN": 0, "INFO": 0},
    "findings": [{"rule_id": "x", "severity": "BLOCKER"}],
}
CRED = {"wp_url": "https://conexotech.com.br", "wp_user": "user",
        "wp_password": "synthetic-private-password", "core_root": "/fake/core",
        "actor_id": 4, "pacote_canonico": False, "gate_key": "k" * 40,
        "review_report": REVIEW_REPORT_PASS}


class Resp:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeHTTP:
    def __init__(self, *, media_id=None, media_slug="", post_existente=None,
                 post_readback=None, meta_status=200):
        self.media_id = media_id
        self.media_slug = media_slug
        self.post_existente = post_existente
        self.post_readback = post_readback
        self.meta_status = meta_status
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
            if self.post_readback is not None:
                return Resp(self.post_readback[0], self.post_readback[1])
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
            corpo = kwargs.get("json") or {}
            if "meta" not in corpo:
                if isinstance(self.post_existente, dict):
                    self.post_existente["content"] = {
                        "raw": corpo.get("content", "")}
                    self.post_existente["title"] = {
                        "raw": corpo.get("title", "")}
                    self.post_existente["featured_media"] = corpo.get(
                        "featured_media", 0)
                return Resp(200, {"id": 9752})
            if self.meta_status == 200 and isinstance(self.post_existente, dict):
                meta = self.post_existente.setdefault("meta", {})
                meta.update(corpo.get("meta") or {})
            return Resp(self.meta_status, {"id": 9752})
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


def test_execute_sem_auditoria_bloqueia_fail_closed(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, **{**CRED, "review_report": None})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_ausente"
    assert http.gets == [] and http.posts == []


def test_auditoria_reprovada_anexada_nao_bloqueia_escrita(tmp_path, monkeypatch):
    """Variante B (recomendacao do proprietario, 27/12): auditoria reprovada
    e Anexada ao recibo (audit_status=failed) e o artigo segue como
    candidato para o Gate humano decidir -- nao desaparece do fluxo.
    O bloqueio que importa e a AUSENCIA de auditoria (teste acima)."""
    publish = patch("mkt_flow_p0.editorial_transport.publish_package",
                    return_value={"post_id": 9752, "status": "draft",
                                  "link": "https://conexotech.com.br/?p=9752"})
    with publish:
        http = FakeHTTP()
        _links(monkeypatch, http)
        r = mod.criar_rascunho_intake(
            pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
            execute=True, **{**CRED, "review_report": REVIEW_REPORT_FAIL})
    assert r["acao"] == "rascunho_criado"
    assert r["audit_status"] == "failed"
    chamada = [kw for url, kw in http.posts
               if url.endswith("/wp/v2/posts/9752")][0]
    meta = json.loads(chamada["json"]["meta"]["_cxeg_signed_receipt"])
    assert len(meta["auditoria_sha256"]) == 64
    assert any("auditoria pre-Gate reprovada" in p for p in meta["pendencias"])


def test_sem_credencial_falha_fechado(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        wp_url="", wp_user="", wp_password="", core_root="/fake/core",
        actor_id=4, execute=True, pacote_canonico=False,
        gate_key="k" * 40, review_report=REVIEW_REPORT_PASS)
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
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: {"errors": [], "blockers": []})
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
    recibo = json.loads(chamada["json"]["meta"]["_cxeg_signed_receipt"])
    assert verificar(recibo, "k" * 40) is True
    assert len(recibo["auditoria_sha256"]) == 64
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


class _StubMidia:
    """HTTP minimo para _subir_midia: slug casa mas bytes sao de outra versao."""
    def __init__(self, arquivo_local: bytes):
        self.local = arquivo_local
        self.posts = []

    def get(self, url, **kwargs):
        if url.endswith("/wp/v2/media"):
            return Resp(200, [{"id": 10023,
                               "slug": "intake-chave-diagrama"}])
        if "/wp/v2/media/10023" in url:
            return Resp(200, {"id": 10023,
                              "source_url": "https://exemplo.invalid/x.webp"})
        if url.endswith("x.webp"):
            r = Resp(200, {})
            r.content = b"versao-antiga-defeituosa"
            return r
        return Resp(404, {})

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        if url.endswith("/wp/v2/media"):
            return Resp(201, {"id": 10048})
        return Resp(200, {"id": 10048})


def test_midia_mesmo_slug_bytes_diferentes_nao_reaproveita(tmp_path):
    arquivo = tmp_path / "diagrama.webp"
    arquivo.write_bytes(b"versao-corrigida-123456")
    http = _StubMidia(arquivo.read_bytes())
    item = {"slot": "diagrama", "arquivo": str(arquivo),
            "mime": "image/webp", "alt": "Alt", "credito": "C"}
    r = mod._subir_midia(http, "https://conexotech.com.br", {}, item,
                         "intake-chave-diagrama.webp", 15)
    assert r["media_id"] == 10048 and r["novo"] is True
    assert http.posts, "deveria ter enviado a versao corrigida"


def test_midia_reaproveita_copia_certa_entre_varias_do_mesmo_slug(tmp_path):
    class StubDuasCopias:
        def get(self, url, **kwargs):
            if url.endswith("/wp/v2/media"):
                return Resp(200, [
                    {"id": 10023, "slug": "intake-chave-diagrama"},
                    {"id": 10048, "slug": "intake-chave-diagrama-1"}])
            if "/wp/v2/media/10023" in url:
                return Resp(200, {"id": 10023,
                                  "source_url": "https://exemplo.invalid/a.webp"})
            if "/wp/v2/media/10048" in url:
                return Resp(200, {"id": 10048,
                                  "source_url": "https://exemplo.invalid/b.webp"})
            alvo = url.rsplit("/", 1)[-1]
            r = Resp(200, {})
            r.content = (b"versao-antiga" if alvo == "a.webp"
                         else b"versao-corrigida-123456")
            return r

        def post(self, url, **kwargs):
            raise AssertionError("nao deveria enviar de novo")

    arquivo = tmp_path / "diagrama.webp"
    arquivo.write_bytes(b"versao-corrigida-123456")
    item = {"slot": "diagrama", "arquivo": str(arquivo),
            "mime": "image/webp", "alt": "Alt", "credito": "C"}
    r = mod._subir_midia(StubDuasCopias(), "https://conexotech.com.br", {},
                         item, "intake-chave-diagrama.webp", 15)
    assert r == {"media_id": 10048, "novo": False}


def test_pacote_intake_carrega_artigos_relacionados_da_evidencia(tmp_path):
    core = _core(tmp_path / "core")
    relacionados = [
        {"url": "https://conexotech.com.br/artigo-a", "title": "Artigo A"},
        {"url": "https://conexotech.com.br/artigo-b", "title": "Artigo B"},
        {"url": "https://conexotech.com.br/artigo-c", "title": "Artigo C"},
    ]
    pacote = mod.pacote_canonico_intake(
        pkg=PKG, markdown=MARKDOWN, html=HTML, titulo=TITULO,
        slug="slug-teste", core_root=str(core), midias={},
        substantive_review_raw={"criteria": {}},
        related_articles=relacionados)
    subst = pacote["payload"].get("substantive_review") or {}
    urls_subst = [r.get("url") for r in subst.get("related_articles") or []]
    assert urls_subst == [r["url"] for r in relacionados]
    dump = json.dumps(pacote, ensure_ascii=False)
    assert "https://conexotech.com.br/artigo-a" in dump


PEND = ["alegação não conferida: c1", "revisão humana separada pendente"]
_HUMAN = "aceite humano da versão pendente"


def _diag(errors=(), blockers=()):
    """Diagnostico no formato do nucleo (com stage_blockers)."""
    return {"errors": list(errors), "blockers": list(blockers),
            "stage_blockers": [b for b in blockers if b != _HUMAN],
            "human_pending_only": not errors
            and all(b == _HUMAN for b in blockers)}


def test_execute_sem_auditoria_reprovada_mas_anexada_vira_candidato(tmp_path, monkeypatch):
    """Relatorio reprovado NAO bloqueia a escrita: vira candidato auditado
    (audit_status=failed) para o Gate humano decidir (politica 22/12/2026)."""
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True,
           "review_report": REVIEW_REPORT_FAIL})
    assert r["acao"] == "rascunho_pendente_criado"
    assert r["audit_status"] == "failed"
    assert r["candidato"] is True and r["via"] == "wp_rest_pendente"
    meta = json.loads([kw for url, kw in http.posts
                       if url.endswith("/wp/v2/posts/9752")][0]
                      ["json"]["meta"]["_cxeg_signed_receipt"])
    assert verificar(meta, "k" * 40) is True
    assert len(meta["auditoria_sha256"]) == 64
    # Reprovado vira pendencia DECLARADA (contrato conexo-receipt/1 e fixo:
    # audit_status nao entra no corpo assinado).
    assert any("auditoria pre-Gate reprovada" in p for p in meta["pendencias"])


def test_candidato_auditado_registra_pendencias_e_recibo(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_pendente_criado"
    assert r["post_id"] == 9752 and r["escreveu"] is True
    assert r["pendencias_humanas"] == PEND
    assert r["canonico_bloqueado"] is True
    assert r["publication_authorized"] is False
    assert r["audit_status"] == "passed"
    assert r["recibo_meta"] == "gravado"
    chamada = [kw for url, kw in http.posts if url.endswith("/wp/v2/posts/9752")][0]
    meta = json.loads(chamada["json"]["meta"]["_cxeg_signed_receipt"])
    assert verificar(meta, "k" * 40) is True
    assert len(meta["auditoria_sha256"]) == 64
    # Auditoria aprovada: nenhuma pendencia extra de auditoria no recibo.
    assert not any("reprovada" in p for p in meta["pendencias"])
    criacao = [kw for url, kw in http.posts if url.endswith("/wp/v2/posts")]
    assert criacao and criacao[0]["json"]["status"] == "draft"
    # Trace append-only no ledger: o desvio/candidato nunca e silencioso.
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    cand = [e for e in eventos if e["status"] == "CANDIDATO_PENDENTE"]
    assert len(cand) == 1
    assert cand[0]["auditoria_sha256"] == meta["auditoria_sha256"]
    assert cand[0]["audit_status"] == "passed"
    assert cand[0]["post_id"] == 9752


def test_candidato_reexecucao_reaproveita_e_rastreia(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP(media_id=501, media_slug=f"intake-{KEY}-capa",
                    post_existente=_post_existente())
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_reutilizado"
    assert r["reutilizado"] is True and r["escreveu"] is False
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert any(e["status"] == "CANDIDATO_REUTILIZADO" for e in eventos)


def test_human_pending_sozinho_usa_canonico_assinado(tmp_path, monkeypatch):
    """O aceite humano e pendente POR DESENHO no stage; o transporte
    canonico o tolera. Bloquear por ele mataria o fluxo unico (bug da WIP
    de 26/12): com so este blocker, o caminho e o canonico assinado."""
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=[_HUMAN]))
    with patch("mkt_flow_p0.editorial_transport.publish_package") as mock_pub:
        mock_pub.return_value = {"post_id": 9752, "status": "draft",
                                 "link": "https://conexotech.com.br/?p=9752"}
        r = mod.criar_rascunho_intake(
            pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
            execute=True, permitir_pendente=True,
            **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_criado"
    assert mock_pub.call_count == 1
    assert r.get("candidato") is not True


def test_gate_key_ausente_bloqueia_antes_de_qualquer_escrita(tmp_path, monkeypatch):
    """Incidente #10034: rascunho gravado no WP e so depois a assinatura
    falhou (post sem recibo). Sem chave do Gate, nada tem side effect."""
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True,
           "gate_key": None})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "gate_key_ausente"
    assert http.gets == [] and http.posts == []


def test_auditoria_sem_provedor_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True,
        **{**CRED, "review_report": {**REVIEW_REPORT_PASS,
                                      "auditor_provider": ""}})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_invalida_sem_provedor"
    assert http.gets == [] and http.posts == []


def test_auditoria_fingerprint_divergente_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True,
        **{**CRED, "review_report": {**REVIEW_REPORT_PASS,
                                      "fingerprint": "0" * 64}})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_fingerprint_divergente"
    assert http.gets == [] and http.posts == []


def test_auditoria_schema_invalido_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True,
        **{**CRED, "review_report": {**REVIEW_REPORT_PASS, "schema": "x"}})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_schema_invalido"
    assert http.gets == [] and http.posts == []


def test_auditoria_counts_divergentes_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True,
        **{**CRED, "review_report": {**REVIEW_REPORT_PASS,
                                      "counts": {"BLOCKER": 0, "WARN": 2}}})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_counts_divergentes"
    assert http.gets == [] and http.posts == []


def test_auditoria_mesmo_provedor_bloqueia(tmp_path, monkeypatch):
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True,
        **{**CRED, "review_report": {**REVIEW_REPORT_PASS,
                                      "auditor_equals_writer": True}})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "auditoria_mesmo_provedor"
    assert http.gets == [] and http.posts == []


def test_gate_key_curta_bloqueia_antes_de_qualquer_escrita(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True,
           "gate_key": "chave-curta"})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "gate_key_curta"
    assert http.gets == [] and http.posts == []


def test_erro_ao_assinar_bloqueia_sem_criar_post(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))

    def falha_assinar(*args, **kwargs):
        raise ReceiptError("falha sintetica de assinatura")

    monkeypatch.setattr(mod, "assinar", falha_assinar)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "bloqueado"
    assert "recibo_invalido" in r["motivo"]
    assert not [url for url, _ in http.posts if "/wp/v2/posts" in url]


def test_falha_meta_recibo_candidato_nao_reporta_sucesso(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP(meta_status=500)
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "falha_recibo"
    assert r["acao_rascunho"] == "rascunho_pendente_criado"
    assert r["post_id"] == 9752 and r["escreveu"] is True
    assert r["recibo_meta"].startswith("falhou:")
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    falha = [e for e in eventos if e["status"] == "CANDIDATO_RECIBO_FALHOU"]
    assert len(falha) == 1 and falha[0]["post_id"] == 9752


def test_falha_meta_recibo_canonico_nao_reporta_sucesso(tmp_path, monkeypatch):
    http = FakeHTTP(meta_status=500)
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"

    def fake_stage(**kwargs):
        return {"acao": "publicado_rascunho", "post_id": 9752,
                "status": "draft", "escreveu": True, "reutilizado": False,
                "wp_link": "https://conexotech.com.br/?p=9752"}

    monkeypatch.setattr(mod, "stage_rss_draft", fake_stage)
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, ledger_path=str(ledger), **CRED)
    assert r["acao"] == "falha_recibo"
    assert r["acao_rascunho"] == "rascunho_criado"
    assert r["recibo_meta"].startswith("falhou:")
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert any(e["status"] == "CANONICO_RECIBO_FALHOU"
               and e["post_id"] == 9752 for e in eventos)


def _post_com_recibo_assinado():
    post = _post_existente()
    post["content"] = {"raw": "<p>versao antiga do mesmo artigo</p>"}
    post["meta"] = {"_cxeg_signed_receipt": json.dumps(assinar({
        "idempotency_key": KEY,
        "version_sha256": "a" * 64,
        "package_sha256": "b" * 64,
        "auditoria_sha256": "",
        "media_ids": [501],
        "pendencias": ["antiga"],
    }, CRED["gate_key"]))}
    return post


def test_candidato_atualiza_rascunho_divergente_com_recibo_valido(
        tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    post = _post_com_recibo_assinado()
    http = FakeHTTP(post_existente=post)
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_pendente_atualizado"
    assert r["post_id"] == 9752 and r["atualizado"] is True
    assert r["escreveu"] is True and r["recibo_meta"] == "gravado"
    assert post["content"]["raw"] == HTML
    gravado = json.loads(post["meta"]["_cxeg_signed_receipt"])
    assert verificar(gravado, CRED["gate_key"]) is True
    assert gravado["auditoria_sha256"] == mod.auditoria_sha256(
        REVIEW_REPORT_PASS)
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    atual = [e for e in eventos if e["status"] == "CANDIDATO_ATUALIZADO"]
    assert len(atual) == 1 and atual[0]["post_id"] == 9752


def test_candidato_divergente_sem_recibo_valido_falha_com_post_id(
        tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    post = _post_existente()
    post["content"] = {"raw": "<p>conteudo antigo sem recibo</p>"}
    http = FakeHTTP(post_existente=post)
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "falha"
    assert r["motivo"] == "versao do rascunho divergente"
    assert r["post_id"] == 9752 and r["escreveu"] is False
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    falha = [e for e in eventos if e["status"] == "CANDIDATO_FALHA"]
    assert len(falha) == 1 and falha[0]["post_id"] == 9752


def test_readback_divergente_do_candidato_registra_post_id(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP(post_readback=(200, {"id": 9752, "status": "draft",
                                         "slug": "divergente"}))
    _links(monkeypatch, http)
    ledger = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(blockers=PEND))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True, ledger_path=str(ledger),
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "falha"
    assert r["post_id"] == 9752 and r["escreveu"] is True
    eventos = [json.loads(l) for l in
               ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    falha = [e for e in eventos if e["status"] == "CANDIDATO_FALHA"]
    assert len(falha) == 1 and falha[0]["post_id"] == 9752


def test_pacote_canonico_com_bloqueadores_sem_flag_reporta_e_nao_escreve(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(
                            blockers=["alegação não conferida: c1"]))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "bloqueado"
    assert r["motivo"] == "gate_editorial_bloqueou"
    assert r["pendencias_humanas"] == ["alegação não conferida: c1"]
    assert not [1 for url, _ in http.posts if url.endswith("/wp/v2/posts")]


def test_pacote_canonico_com_bloqueadores_com_flag_vira_candidato(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(
                            blockers=["alegação não conferida: c1"]))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "rascunho_pendente_criado"
    assert r["candidato"] is True and r["escreveu"] is True


def test_schema_invalido_nunca_escreve_mesmo_com_flag(tmp_path, monkeypatch):
    core = _core(tmp_path / "core")
    http = FakeHTTP()
    _links(monkeypatch, http)
    monkeypatch.setattr(mod, "diagnosticar_pacote",
                        lambda pacote, core_root: _diag(
                            errors=["schema_version invalida"], blockers=[]))
    r = mod.criar_rascunho_intake(
        pkg=PKG, markdown=MARKDOWN, media_dir=_media_dir(tmp_path),
        execute=True, permitir_pendente=True,
        **{**CRED, "core_root": str(core), "pacote_canonico": True})
    assert r["acao"] == "bloqueado"
    assert "schema_invalido" in r["motivo"]
    assert not [1 for url, _ in http.posts if url.endswith("/wp/v2/posts")]
