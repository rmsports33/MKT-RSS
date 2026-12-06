"""Sonda LOCAL (sem rede) para documentar o comportamento de identidade.

Não publica, não acessa WordPress/Turso remoto. Usa mocks apenas em memória.
Objetivo: verificar se publish/schedule bloqueiam sem identidade quando db_path ausente.
"""
from unittest.mock import patch, MagicMock
from mkt_flow_p0.editorial_transport import publish_package

PACOTE = {
    "stage": "stage",
    "payload": {
        "wordpress": {"post_id": 0, "title": "Teste", "content": "x" * 200,
                      "slug": "teste", "featured_media": 0, "categories": [10]},
        "content": "x" * 200,
        "article_id": "rss_teste",
        "version_id": "v1",
        "version_sha256": "a" * 64,
        "content_sha256": "b" * 64,
        "version_number": 1,
        "substantive_review": {"article_format": "noticia"},
    },
    "trace_run_id": "trace-1",
}

COMMON = dict(
    core_root="/fake/core", wp_url="https://conexotech.com.br",
    wp_user="user", wp_password="pass", actor_id=4, timeout=5,
)


def probe(intent, db_path, operator_identity):
    with patch("mkt_flow_p0.editorial_transport.load_core") as mock_load, \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace") as mock_trace, \
         patch("mkt_flow_p0.editorial_transport.requests.post") as mock_post, \
         patch.dict("os.environ", {"CONEXO_EDITORIAL_GATE_KEY": "synthetic-test-key-never-use-in-production-123"}):
        core = MagicMock()
        validator = MagicMock()
        validator.evaluate.return_value = ([], [])
        core.validator.return_value = validator
        core.prepare_write.return_value = {"receipt": "fake", "post": {"ID": 1}}
        mock_load.return_value = core
        # Make readback snapshot match what prepare_write claims so we reach
        # the final result and can observe whether identity was enforced.
        def fake_prepare(package, root, *, intent, actor_id, key, snapshot, publication_reference, nonce):
            return {"receipt": "fake", "post": {"ID": 9752, "post_category": [10],
                    "post_date_gmt": "2026-01-01 00:00:00"}}
        core.prepare_write.side_effect = fake_prepare
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {
            "nonce": "0" * 32, "version_sha256": "a" * 64,
            "post_id": 9752, "snapshot": {"ID": 9752, "post_category": [10],
            "post_date_gmt": "2026-01-01 00:00:00"}, "status": "draft"})
        try:
            r = publish_package(PACOTE, intent=intent, db_path=db_path,
                                operator_identity=operator_identity, **COMMON)
            return "RETORNOU", f"erro={r.get('erro')!r} reason={r.get('reason')!r} acao={r.get('acao')!r}"
        except Exception as exc:
            return "EXCECAO", str(exc)[:120]


for intent in ("publish", "schedule", "stage"):
    for label, db, ident in [
        ("sem-db/sem-identidade", None, None),
        ("com-db/sem-identidade", "/fake/db", None),
        ("sem-db/identidade-livre", None, {"operator_id": 4, "operator_name": "Qualquer"}),
    ]:
        status, detail = probe(intent, db, ident)
        print(f"{intent:9} | {label:26} | {status:8} | {detail}")
