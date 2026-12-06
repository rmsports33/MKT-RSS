import os
from unittest.mock import MagicMock, patch
from mkt_flow_p0 import editorial_transport as transport
from tests._identity_test_support import TEST_AUTHENTICATOR
from mkt_flow_p0 import editorial_identity_provider as eip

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
get_results = [Response({"state": "COMPLETE", "result": result.copy()}),
               Response({"snapshot": snapshot})]

eip.configure_authenticator(TEST_AUTHENTICATOR)
with patch.dict(os.environ, {"CONEXO_REQUIRE_SIGNED_SEO": "0", "CONEXO_EDITORIAL_GATE_KEY": KEY}), \
     patch.object(transport, "load_core", return_value=_core()), \
     patch("mkt_flow_p0.editorial_trace_gate.require_release_trace", return_value={"trace_checked": True}), \
     patch.object(transport.requests, "get", side_effect=get_results), \
     patch.object(transport.requests, "post") as post:
    done = transport.publish_package(package(), core_root="/unused", wp_url=transport.SITE,
        wp_user="u", wp_password="p", actor_id=4, intent="publish", operation_nonce=NONCE)
print(repr(done))
