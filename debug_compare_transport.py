"""Compara comportamento do transporte antes/depois da mudança 5.4, em memória."""
import importlib.util
import os
from unittest.mock import MagicMock, patch

from mkt_flow_p0 import editorial_transport as current
from tests._identity_test_support import TEST_AUTHENTICATOR
from mkt_flow_p0 import editorial_identity_provider as eip

from importlib.machinery import SourceFileLoader
loader = SourceFileLoader("transport_backup", "mkt_flow_p0/editorial_transport.py.bak_fase54")
spec = importlib.util.spec_from_loader("transport_backup", loader)
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)

KEY = "synthetic-secret-32-bytes-offline-only-1234"
NONCE = "a" * 32
VERSION = "b" * 64

class Response:
    def __init__(self, payload):
        self.status_code = 200
        self.payload = payload
    def json(self):
        return self.payload

def package():
    return {"stage": "ready", "version_sha256": VERSION, "payload": {
        "seo": None, "slug": "materia-revisada", "wordpress": {"post_id": 9711}}}

def _core():
    core = MagicMock()
    v = core.validator.return_value
    v.HUMAN_PENDING = "human pending"
    v.evaluate.return_value = ([], [])
    core.prepare_write.return_value = {"receipt": "r", "post": {"ID": 9711}}
    return core

snapshot = {"ID": 9711, "post_content": "reviewed body"}
result = {"post_id": 9711, "status": "publish", "intent": "publish",
          "nonce": NONCE, "version_sha256": VERSION, "snapshot": snapshot}

eip.configure_authenticator(TEST_AUTHENTICATOR)
for name, mod in (("backup", backup), ("current", current)):
    gets = [Response({"state": "COMPLETE", "result": result.copy()}),
            Response({"snapshot": snapshot})]
    with patch.dict(os.environ, {"CONEXO_REQUIRE_SIGNED_SEO": "0", "CONEXO_EDITORIAL_GATE_KEY": KEY}), \
         patch.object(mod, "load_core", return_value=_core()), \
         patch("mkt_flow_p0.editorial_trace_gate.require_release_trace", return_value={"trace_checked": True}), \
         patch.object(mod.requests, "get", side_effect=gets), \
         patch.object(mod.requests, "post"):
        try:
            done = mod.publish_package(package(), core_root="/unused", wp_url=mod.SITE,
                wp_user="u", wp_password="p", actor_id=4, intent="publish", operation_nonce=NONCE)
            print(name, repr(done)[:200])
        except Exception as exc:
            print(name, "EXC", type(exc).__name__, str(exc)[:100])
