import base64
import copy
import hashlib
import hmac
import importlib.util
import json
import time
import unittest
from pathlib import Path
import test_editorial_package as fixtures

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("editorial_write_test", ROOT / "scripts/editorial_write.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
KEY = b"synthetic-test-key-never-use-in-production-123"


def decode(envelope):
    return json.loads(base64.urlsafe_b64decode(envelope["receipt"] + "=" * (-len(envelope["receipt"]) % 4)))


class WriteTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.EditorialV2Tests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.p["payload"].update(article_id="9711", excerpt="Resumo sintético", slug="noticia-verificada",
            wordpress={"post_id": 9711, "author_id": 3, "categories": [10], "featured_media": 9714})
        self.f.approve()
        p = self.f.p["payload"]
        self.snapshot = {"ID": 9711, "post_type": "post", "post_status": "draft", "post_date_gmt": "2026-10-30 09:00:00",
            "post_title": p["title"], "post_content": p["content"], "post_excerpt": p["excerpt"],
            "post_name": p["slug"], "post_author": 3, "post_category": [10], "meta_input": {"_thumbnail_id": 9714}}

    def prepare(self, intent="draft", **kwargs):
        return w.prepare_write(self.f.p, self.f.root, intent=intent, actor_id=4,
            key=KEY, snapshot=self.snapshot, **kwargs)

    def test_complete_draft_is_signed_and_bound_to_version_actor_site(self):
        envelope = self.prepare()
        raw = base64.urlsafe_b64decode(envelope["receipt"] + "=" * (-len(envelope["receipt"]) % 4))
        self.assertEqual(envelope["signature"], hmac.new(KEY, raw, hashlib.sha256).hexdigest())
        claim = decode(envelope)
        self.assertEqual(claim["post"], {k:v for k,v in self.snapshot.items() if k != "post_date_gmt"})
        self.assertEqual(claim["version_sha256"], self.f.p["version_sha256"])
        self.assertEqual(claim["actor_id"], 4)
        self.assertEqual(claim["site"], "https://conexotech.com.br")

    def test_publish_needs_explicit_order_after_acceptance(self):
        with self.assertRaisesRegex(ValueError, "ordem explícita"):
            self.prepare("publish")
        claim = decode(self.prepare("publish", publication_reference="ordem sintética"))
        self.assertEqual(claim["post"]["post_status"], "publish")

    def test_publish_rejects_absent_human_acceptance(self):
        self.f.p["human_acceptance"]["status"] = "PENDING"
        with self.assertRaisesRegex(ValueError, "aceite humano"):
            self.prepare("publish", publication_reference="ordem sintética")

    def test_changed_remote_content_cannot_be_promoted(self):
        self.snapshot["post_content"] += " alterado no remoto"
        with self.assertRaisesRegex(ValueError, "promoção exige"):
            self.prepare("publish", publication_reference="ordem sintética")

    def test_stage_allows_only_theme_pending_not_other_checks(self):
        p = self.f.p["payload"]
        p["gaps"] = ["theme_review_pending"]
        p["process_steps"]["presentation"] = {"status": "UNKNOWN", "evidence": "prévia ainda não criada"}
        p["presentation_review"]["mobile"]["status"] = "UNKNOWN"
        self.f.p["version_sha256"] = self.f.v.digest(p) if hasattr(self.f, "v") else fixtures.v.digest(p)
        self.f.p["reviews"][0]["version_sha256"] = self.f.p["version_sha256"]
        self.f.p["reviews"][0]["checks"]["presentation"] = {"status": "UNKNOWN", "evidence": "prévia técnica pendente"}
        self.f.p["human_acceptance"]["status"] = "PENDING"
        claim = decode(self.prepare("stage"))
        self.assertEqual(claim["post"]["post_status"], "draft")
        with self.assertRaises(ValueError):
            self.prepare("draft")
        self.f.p["reviews"][0]["checks"]["facts"] = {"status": "UNKNOWN", "evidence": "não apurado"}
        with self.assertRaises(ValueError):
            self.prepare("stage")

    def test_stage_does_not_accept_arbitrary_gap(self):
        self.f.p["payload"]["gaps"] = ["fato não verificado"]
        self.f.approve()
        with self.assertRaisesRegex(ValueError, "fato não verificado"):
            self.prepare("stage")

    def test_create_only_stage_and_no_foreign_snapshot(self):
        self.f.p["payload"]["wordpress"]["post_id"] = 0
        self.f.p["payload"]["article_id"] = "staging:synthetic"
        self.f.approve()
        with self.assertRaises(ValueError):
            self.prepare("stage")
        envelope = w.prepare_write(self.f.p, self.f.root, intent="stage", actor_id=4, key=KEY)
        self.assertEqual(decode(envelope)["post"]["ID"], 0)
        with self.assertRaises(ValueError):
            w.prepare_write(self.f.p, self.f.root, intent="draft", actor_id=4, key=KEY)

    def test_comparative_stage_carries_validated_metas(self):
        p = self.f.p["payload"]
        p["genre"] = "comparativo"
        p["wordpress"].update(
            post_id=0, categories=[], post_type="comparativo",
            comparativo={
                "produtos": ["Fone A", "Fone B"],
                "notas": [9.0, 8.5],
                "buys": ["https://loja.example/a", "https://loja.example/b"],
                "crits": [{"label": "Preço", "vals": ["R$ 1.500,00", "R$ 1.200,00"], "win": 1}],
                "veredito": "Fone A vence em bateria; Fone B em preço.",
                "cat_slug": "celular",
            })
        p["article_id"] = "staging:comparativo-sintetico"
        self.f.approve()
        p["substantive_review"]["article_format"] = "comparativo"
        h = fixtures.v.digest(p)
        self.f.p["version_sha256"] = h
        self.f.p["reviews"][0]["version_sha256"] = h
        self.f.p["human_acceptance"]["version_sha256"] = h
        envelope = w.prepare_write(self.f.p, self.f.root, intent="stage",
                                   actor_id=4, key=KEY)
        post = decode(envelope)["post"]
        self.assertEqual(post["post_type"], "comparativo")
        self.assertEqual(post["post_category"], [])
        self.assertEqual(post["meta_input"]["_conexo_prod_1"], "Fone A")
        self.assertEqual(post["meta_input"]["_conexo_nota_2"], "8.5")
        self.assertEqual(post["meta_input"]["_conexo_crit_1_win"], "1")
        self.assertEqual(post["meta_input"]["_conexo_comp_veredito"],
                         "Fone A vence em bateria; Fone B em preço.")
        self.assertEqual(post["post_terms"], {"tipo_produto": ["celular"]})

    def test_comparative_rejects_more_than_three_products(self):
        p = self.f.p["payload"]
        p["wordpress"].update(
            post_id=0, categories=[], post_type="comparativo",
            comparativo={
                "produtos": ["A", "B", "C", "D"], "notas": [1, 2, 3, 4],
                "buys": ["https://x.example/1"] * 4,
                "crits": [{"label": "X", "vals": ["1", "2", "3", "4"], "win": 0}],
                "veredito": "v",
            })
        p["article_id"] = "staging:comparativo-invalido"
        self.f.approve()
        with self.assertRaisesRegex(ValueError, "2 ou 3 produtos"):
            w.prepare_write(self.f.p, self.f.root, intent="stage", actor_id=4, key=KEY)

    def test_missing_key_and_boolean_actor_fail(self):
        for key, actor in ((b"short", 4), (KEY, True)):
            with self.assertRaises(ValueError):
                w.prepare_write(self.f.p, self.f.root, intent="draft", actor_id=actor, key=key, snapshot=self.snapshot)

    def test_schedule_rejects_past_date(self):
        self.f.p["payload"]["wordpress"]["publish_at_gmt"] = "2020-01-01 00:00:00"
        self.f.approve()
        with self.assertRaisesRegex(ValueError, "futuro"):
            self.prepare("schedule", publication_reference="ordem sintética")

    def test_stage_never_removes_live_publication_or_schedule(self):
        for status in ("publish", "future"):
            self.snapshot["post_status"] = status
            with self.assertRaises(ValueError):
                self.prepare("stage")

    def test_historical_schema_and_optout_cannot_stage(self):
        self.f.p["schema_version"] = "editorial-workflow/1"
        with self.assertRaises(ValueError):
            self.prepare("stage")
        with self.assertRaises(ValueError):
            fixtures.v.evaluate(self.f.p, self.f.root, for_staging=True, require_substantive=False)

    def test_id_mapping_and_category_are_not_caller_flags(self):
        self.f.p["payload"]["wordpress"]["post_id"] = 42
        self.f.approve()
        with self.assertRaisesRegex(ValueError, "ID da ficha"):
            self.prepare()


if __name__ == "__main__":
    unittest.main()
