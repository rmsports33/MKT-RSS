import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("editorial_validator", Path(__file__).resolve().parents[2] / "scripts/validate_editorial_package.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

class EditorialPackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "DNA.md").write_text("diretrizes", encoding="utf-8")
        payload = {key: "texto" for key in ("article_id", "title", "content", "author", "genre", "audience", "question", "contribution", "brazil_context", "disclosure")}
        payload.update(durability="news", directives=[{"path":"DNA.md", "sha256":v.hashlib.sha256((self.root / "DNA.md").read_bytes()).hexdigest()}],
                       sources=[{"id":"s1", "publisher":"editor", "url":"https://example.org/fonte", "checked_at":"2026-10-29", "kind":"primary"}],
                       claims=[{"id":"c1", "statement":"fato", "evidence":"trecho", "essential":True, "source_ids":["s1"], "status":"PASS"}], gaps=[], image={"media_id":1})
        self.p = {"schema_version":"editorial-workflow/1", "stage":"ready", "payload":payload}
        self.approve()

    def approve(self):
        # Evidência sintética apenas na fixture. Não representa revisão real.
        payload = self.p["payload"]
        content = payload["content"]
        for i in range(3):
            target = "https://example.org/related/" + str(i)
            if target not in content:
                content += ' <a href="' + target + '">referência de teste</a>'
        payload["content"] = content
        excerpt = v.visible_text(content)
        payload["substantive_review"] = {
            "schema_version": "editorial-substance/1", "status": "PASS",
            "article_format": "analise",
            "content_sha256": v.hashlib.sha256(content.encode()).hexdigest(),
            "checks": {key: {"status": "PASS", "excerpt": excerpt,
                        "reason": "Juízo fictício para testar somente o contrato",
                        "action_excerpt": excerpt, "expected_result_excerpt": excerpt,
                        "failure_or_reversal_excerpt": excerpt}
                       for key in ("promise", "reader_outcome", "repetition", "terminology", "procedure", "comparison", "mechanism_context")},
            "related_articles": [{"url": "https://example.org/related/" + str(i),
                                  "title": "Artigo de teste " + str(i), "scope": "external",
                                  "target_status": "published", "status": "PASS",
                                  "relation": "relação fictícia para o contrato", "checked_at": "2026-10-30",
                                  "target_evidence": "snapshot sintético"} for i in range(3)]}
        if self.p["schema_version"] == "editorial-workflow/2":
            payload["presentation_review"] = {
                "surface": "wordpress_theme",
                "content_sha256": v.hashlib.sha256(content.encode()).hexdigest(),
                **{viewport: {"status": "PASS", "reference": "recibo sintético: " + viewport,
                              "checked_at": "2026-10-30", "evidence": "conferência fictícia para teste"}
                   for viewport in ("desktop", "mobile")}}
        h = v.digest(self.p["payload"])
        self.p["version_sha256"] = h
        self.p["reviews"] = [{"version_sha256":h, "mode":"separate_context", "reviewer":"agente", "reference":"execucao real em teste ficticio", "checked_at":"2026-10-29", "checks":{key:{"status":"PASS","evidence":"evidência fictícia para teste"} for key in v.CHECKS}}]
        self.p["human_acceptance"] = {"status":"ACCEPTED", "version_sha256":h, "actor":self.p["payload"]["author"], "reference":"aceite fictício somente teste"}

    def result(self):
        return v.evaluate(self.p, self.root)

    def test_complete_records(self):
        if self.p["schema_version"] == "editorial-workflow/1":
            self.assertIn("prontidão exige schema editorial-workflow/2; migrar metadados antigos", self.result()[1])
        else:
            self.assertEqual(self.result(), ([], []))

    def test_changed_text_invalidates_reviews_and_human(self):
        self.p["payload"]["content"] += " novo"
        self.p["version_sha256"] = v.digest(self.p["payload"])
        errors, blockers = self.result()
        self.assertFalse(errors == [] and blockers == [])
        self.assertTrue(any("aceite humano" in b for b in blockers))

    def test_changed_image_invalidates_version(self):
        self.p["payload"]["image"]["media_id"] = 2
        self.assertIn("hash da versão divergente", self.result()[0])

    def test_changed_directive_invalidates(self):
        (self.root / self.p["payload"]["directives"][0]["path"]).write_text("outras regras", encoding="utf-8")
        self.assertTrue(self.result()[0])

    def test_failed_nonessential_claim_blocks(self):
        self.p["payload"]["claims"][0].update(status="FAIL", essential=False)
        self.approve()
        self.assertTrue(self.result()[1])

    def test_unknown_claim_blocks(self):
        self.p["payload"]["claims"][0]["status"] = "UNKNOWN"
        self.approve()
        self.assertTrue(self.result()[1])

    def test_unknown_source_reference_invalid(self):
        self.p["payload"]["claims"][0]["source_ids"] = ["inexistente"]
        self.approve()
        self.assertTrue(self.result()[0])

    def test_self_review_does_not_replace_separate_review(self):
        self.p["reviews"][0]["mode"] = "same_session"
        self.assertTrue(self.result()[1])

    def test_missing_essential_check_blocks(self):
        del self.p["reviews"][0]["checks"]["facts"]
        self.assertTrue(self.result()[1])

    def test_gaps_block_even_with_positive_reviews(self):
        self.p["payload"]["gaps"] = ["Brasil não conferido"]
        self.approve()
        self.assertTrue(self.result()[1])

    def test_evergreen_requires_maintenance(self):
        self.p["payload"]["durability"] = "evergreen"
        self.approve()
        self.assertTrue(self.result()[1])

    def test_malformed_records_fail_closed(self):
        for bad in (None, [], {}, {"schema_version":"editorial-workflow/1","payload":[]}):
            errors, _ = v.evaluate(bad, self.root)
            self.assertTrue(errors)

    def test_outside_directive_rejected(self):
        self.p["payload"]["directives"][0]["path"] = "../DNA.md"
        self.approve()
        self.assertTrue(self.result()[0])

    def test_cli_research_is_not_ready_even_with_complete_records(self):
        self.p["stage"] = "research"
        self.p["payload"]["directives"] = [{"path": name, "sha256": v.hashlib.sha256((Path(v.__file__).resolve().parents[1] / name).read_bytes()).hexdigest()} for name in sorted(v.REQUIRED_DIRECTIVES)]
        self.approve()
        path = self.root / "package.json"
        path.write_text(json.dumps(self.p), encoding="utf-8")
        run = subprocess.run([sys.executable, v.__file__, str(path), "--require-ready"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout)["result"], "INCOMPLETE")

    def test_cli_invalid_json_returns_two(self):
        path = self.root / "broken.json"
        path.write_text("{", encoding="utf-8")
        run = subprocess.run([sys.executable, v.__file__, str(path)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)

    def test_cli_pending_review_is_incomplete_without_structural_errors(self):
        # Fixture controlada: o artigo real pode evoluir sem alterar este contrato.
        self.p["stage"] = "review"
        self.p["payload"]["directives"] = [{"path": name, "sha256": v.hashlib.sha256((Path(v.__file__).resolve().parents[1] / name).read_bytes()).hexdigest()} for name in sorted(v.REQUIRED_DIRECTIVES)]
        self.approve()
        self.p["reviews"][0]["checks"]["presentation"] = {
            "status": "UNKNOWN", "evidence": "conferência visual bloqueada por login"}
        path = self.root / "pending.json"
        path.write_text(json.dumps(self.p), encoding="utf-8")
        run = subprocess.run([sys.executable, v.__file__, str(path), "--require-ready"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        result = json.loads(run.stdout)
        self.assertEqual(result["result"], "INCOMPLETE")
        self.assertEqual(result["errors"], [])
        self.assertIn("critério não aprovado: presentation", result["blockers"])
        self.assertFalse(result["publication_authorized"])


class EditorialV2Tests(EditorialPackageTests):
    def setUp(self):
        super().setUp()
        self.p["schema_version"] = "editorial-workflow/2"
        for name in v.REQUIRED_DIRECTIVES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("diretriz sintética para teste", encoding="utf-8")
        self.p["payload"]["directives"] = [{"path": name, "sha256": v.hashlib.sha256((self.root / name).read_bytes()).hexdigest()}
                                           for name in sorted(v.REQUIRED_DIRECTIVES)]
        self.p["payload"].update(
            keyword_research={"decision": "consulta qualitativa suficiente", "status": "PASS",
                              "evidence": "registro de consulta de teste", "origin": "fonte de teste",
                              "geo": "BR", "checked_at": "2026-10-29", "volume": None},
            editorial_decision={"status": "DECIDED", "rationale": "responder à pergunta com documentação"},
            process_steps={name: {"status": "PASS", "evidence": "execução fictícia: " + name}
                           for name in v.PROCESS_STEPS},
            images=[{"origin": "arquivo de teste", "license": "licença de teste", "credit": "autor teste",
                     "alt": "imagem do produto", "visual_check": {"status": "PASS", "evidence": "inspeção fictícia"}}])
        self.approve()

    def cli(self, *flags):
        # Atualiza apenas o hash do pacote: jamais reescreve revisão ou aceite.
        self.p["version_sha256"] = v.digest(self.p["payload"])
        path = self.root / "v2.json"
        path.write_text(json.dumps(self.p), encoding="utf-8")
        return subprocess.run([sys.executable, v.__file__, str(path), *flags], capture_output=True, text=True)

    def prepare_cli(self):
        self.p["payload"]["directives"] = [{"path": name, "sha256":
            v.hashlib.sha256((Path(v.__file__).resolve().parents[1] / name).read_bytes()).hexdigest()}
            for name in sorted(v.REQUIRED_DIRECTIVES)]
        self.approve()

    def test_every_missing_stage_blocks_despite_acceptance(self):
        for name in v.PROCESS_STEPS:
            with self.subTest(stage=name):
                saved = self.p["payload"]["process_steps"].pop(name)
                self.approve()
                self.assertIn("process_steps." + name + " exige PASS e evidence", self.result()[1])
                self.p["payload"]["process_steps"][name] = saved

    def test_steps_require_pass_and_evidence(self):
        for bad in (None, {}, {"status": "UNKNOWN", "evidence": "pendente"}, {"status": "PASS", "evidence": " "}):
            with self.subTest(value=bad):
                self.p["payload"]["process_steps"]["corrections"] = bad
                self.approve()
                self.assertTrue(self.result()[1])

    def test_keyword_fields_required_and_no_fictitious_volume_default(self):
        original = copy.deepcopy(self.p["payload"]["keyword_research"])
        for field in ("decision", "status", "evidence", "origin", "geo", "checked_at"):
            with self.subTest(field=field):
                self.p["payload"]["keyword_research"] = copy.deepcopy(original)
                del self.p["payload"]["keyword_research"][field]
                self.approve()
                self.assertTrue(self.result()[1])
        self.p["payload"]["keyword_research"] = original
        original["volume"] = 1000
        self.approve()
        self.assertTrue(self.result()[1])
        original["volume_evidence"] = "medição fictícia para teste"
        self.approve()
        self.assertEqual(self.result(), ([], []))

    def test_decision_must_be_decided_with_rationale(self):
        for decision in (None, {}, {"status": "PENDING", "rationale": "aguardando"}, {"status": "DECIDED"}):
            self.p["payload"]["editorial_decision"] = decision
            self.approve()
            self.assertTrue(self.result()[1])

    def test_image_metadata_and_visual_check_required(self):
        image = copy.deepcopy(self.p["payload"]["images"][0])
        for field in ("origin", "license", "credit", "alt", "visual_check"):
            with self.subTest(field=field):
                broken = copy.deepcopy(image)
                del broken[field]
                self.p["payload"]["images"] = [broken]
                self.approve()
                self.assertTrue(self.result()[1])
        for images in ([], None, [{**image, "visual_check": {"status": "UNKNOWN", "evidence": "pendente"}}]):
            self.p["payload"]["images"] = images
            self.approve()
            self.assertTrue(self.result()[1])

    def test_process_mutation_invalidates_hash_and_review(self):
        self.p["payload"]["process_steps"]["research"]["evidence"] += " alterada"
        self.assertIn("hash da versão divergente", self.result()[0])
        self.p["version_sha256"] = v.digest(self.p["payload"])
        self.assertIn("revisão não corresponde à versão", self.result()[1])
        self.assertIn(v.HUMAN_PENDING, self.result()[1])

    def test_cli_editorial_ready_precedes_human_acceptance(self):
        self.p["stage"] = "presentation"
        self.prepare_cli()
        del self.p["human_acceptance"]
        run = self.cli("--require-editorial-ready")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual(json.loads(run.stdout)["result"], "EDITORIAL_READY_RECORD")
        self.assertFalse(json.loads(run.stdout)["publication_authorized"])
        self.assertEqual(self.cli("--require-ready").returncode, 1)
        self.p["stage"] = "ready"
        self.approve()
        self.assertEqual(self.cli("--require-ready").returncode, 0)

    def test_ready_stage_does_not_turn_missing_acceptance_into_editorial_failure(self):
        self.prepare_cli()
        del self.p["human_acceptance"]
        self.assertEqual(self.cli("--require-editorial-ready").returncode, 0)
        self.assertEqual(self.cli("--require-ready").returncode, 1)
        self.assertEqual(self.cli("--require-ready", "--require-editorial-ready").returncode, 1)

    def test_cli_stale_reviewer_blocks_both_readiness_paths(self):
        self.p["stage"] = "presentation"
        self.prepare_cli()
        self.p["payload"]["title"] += " novo"
        for flags in (("--require-editorial-ready",), ("--require-ready",),
                      ("--require-editorial-ready", "--require-ready")):
            run = self.cli(*flags)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertFalse(json.loads(run.stdout)["editorial_ready"])

    def test_cli_old_metadata_and_missing_stage_block_all_paths(self):
        self.p["stage"] = "presentation"
        self.prepare_cli()
        self.p["payload"]["directives"][0]["sha256"] = "0" * 64
        for flag in ("--require-editorial-ready", "--require-ready"):
            self.assertEqual(self.cli(flag).returncode, 2)
        self.prepare_cli()
        del self.p["payload"]["process_steps"]["presentation"]
        self.approve()
        for flag in ("--require-editorial-ready", "--require-ready"):
            self.assertEqual(self.cli(flag).returncode, 1)

    def test_legacy_schema_cannot_bypass_readiness(self):
        self.p["schema_version"] = "editorial-workflow/1"
        self.p["stage"] = "review"
        self.prepare_cli()
        for flag in ("--require-editorial-ready", "--require-ready"):
            run = self.cli(flag)
            self.assertEqual(run.returncode, 1)
            self.assertIn("migrar metadados antigos", run.stdout)

    def prepare_wordpress(self):
        self.p["stage"] = "presentation"
        self.p["payload"].update(article_id="9711", excerpt="Resumo", slug="artigo",
            wordpress={"post_id": 9711, "author_id": 3, "categories": [10], "featured_media": 9714})
        self.prepare_cli()
        del self.p["human_acceptance"]
        self.snapshot = {"post_id": 9711, "title": self.p["payload"]["title"],
                         "content": self.p["payload"]["content"], "excerpt": "Resumo", "slug": "artigo",
                         "author": 3, "categories": [10], "featured_media": 9714, "status": "draft"}
        self.snapshot_path = self.root / "snapshot.json"
        self.save_snapshot()

    def save_snapshot(self):
        self.snapshot_path.write_text(json.dumps(self.snapshot), encoding="utf-8")

    def export_wordpress(self, *extra):
        return self.cli("--wordpress-request", "--wordpress-snapshot", str(self.snapshot_path), *extra)

    def assert_export_blocked(self, run):
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertEqual(run.stdout, "")
        self.assertTrue(run.stderr)

    def test_wordpress_exports_only_draft_request_without_approval(self):
        self.prepare_wordpress()
        before = {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        run = self.export_wordpress()
        self.assertEqual(run.returncode, 0, run.stderr)
        request = json.loads(run.stdout)
        self.assertEqual(set(request), {"method", "params"})
        self.assertEqual(request["method"], "posts.update")
        expected = {key: value for key, value in self.snapshot.items() if key != "post_id"}
        expected["id"] = self.snapshot["post_id"]
        self.assertEqual(request["params"], expected)
        self.assertNotIn("post_id", request["params"])
        self.assertNotIn("user_confirmed", run.stdout)
        self.assertNotIn("approval", request["params"])
        self.assertIn("não prova autenticação", run.stderr)
        # O helper de teste grava o pacote; o exportador não grava arquivos.
        self.assertEqual(set(p.name for p in self.root.iterdir()), set(before) | {"v2.json", "docs"})
        for name, contents in before.items():
            self.assertEqual((self.root / name).read_bytes(), contents)
        self.assert_export_blocked(self.export_wordpress("--require-ready"))

    def test_wordpress_incomplete_and_stale_review_emit_nothing(self):
        self.prepare_wordpress()
        del self.p["payload"]["process_steps"]["images"]
        self.approve()
        self.assert_export_blocked(self.export_wordpress())
        self.prepare_wordpress()
        self.p["payload"]["content"] += " alterado"
        self.snapshot["content"] = self.p["payload"]["content"]
        self.save_snapshot()
        self.assert_export_blocked(self.export_wordpress())

    def test_wordpress_each_snapshot_field_is_required_and_exact(self):
        self.prepare_wordpress()
        original = copy.deepcopy(self.snapshot)
        for field in original:
            for missing in (False, True):
                with self.subTest(field=field, missing=missing):
                    self.snapshot = copy.deepcopy(original)
                    if missing:
                        del self.snapshot[field]
                    elif field == "categories":
                        self.snapshot[field] = [11]
                    elif type(original[field]) is int:
                        self.snapshot[field] += 1
                    else:
                        self.snapshot[field] += " diferente"
                    self.save_snapshot()
                    self.assert_export_blocked(self.export_wordpress())

    def test_wordpress_never_exports_publish_or_future_status(self):
        self.prepare_wordpress()
        # Campos extras não são copiados ao request.
        self.p["payload"]["wordpress"].update(status="publish", user_confirmed=True, approval="forjada")
        self.approve()
        run = self.export_wordpress()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["params"]["status"], "draft")
        self.assertNotIn("user_confirmed", run.stdout)
        for status in ("publish", "future", "private", "pending"):
            self.snapshot["status"] = status
            self.save_snapshot()
            self.assert_export_blocked(self.export_wordpress())

    def test_wordpress_payload_mapping_missing_or_invalid_blocks(self):
        self.prepare_wordpress()
        original = copy.deepcopy(self.p["payload"])
        for field in ("post_id", "author_id", "categories", "featured_media"):
            self.p["payload"] = copy.deepcopy(original)
            del self.p["payload"]["wordpress"][field]
            self.approve()
            self.assert_export_blocked(self.export_wordpress())
        for field in ("excerpt", "slug"):
            self.p["payload"] = copy.deepcopy(original)
            del self.p["payload"][field]
            self.approve()
            self.assert_export_blocked(self.export_wordpress())
        self.p["payload"] = copy.deepcopy(original)
        self.p["payload"]["wordpress"]["post_id"] = 22
        self.snapshot["post_id"] = 22
        self.save_snapshot()
        self.approve()
        self.assert_export_blocked(self.export_wordpress())

    def test_wordpress_snapshot_required_and_malformed_rejected(self):
        self.prepare_wordpress()
        self.assert_export_blocked(self.cli("--wordpress-request"))
        for contents in ("{", "[]", "null"):
            self.snapshot_path.write_text(contents, encoding="utf-8")
            self.assert_export_blocked(self.export_wordpress())
        self.snapshot_path.unlink()
        self.assert_export_blocked(self.export_wordpress())

    def test_wordpress_unknown_presentation_blocks_even_matching_snapshot(self):
        self.prepare_wordpress()
        self.p["stage"] = "review"
        self.p["payload"]["process_steps"]["presentation"] = {
            "status": "UNKNOWN", "evidence": "prévia bloqueada por login do navegador"}
        self.approve()
        self.p["reviews"][0]["checks"]["presentation"] = {
            "status": "UNKNOWN", "evidence": "conferência visual ainda não executada"}
        errors, blockers = v.evaluate(self.p, Path(v.__file__).resolve().parents[1])
        self.assertEqual(errors, [])
        self.assertIn("process_steps.presentation exige PASS e evidence", blockers)
        run = self.export_wordpress()
        self.assert_export_blocked(run)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stderr)["errors"], [])

    def test_wordpress_changed_mapping_requires_new_review(self):
        self.prepare_wordpress()
        self.p["payload"]["wordpress"]["featured_media"] = 222
        self.snapshot["featured_media"] = 222
        self.save_snapshot()
        self.assert_export_blocked(self.export_wordpress())



class SubstantiveRegressionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = EditorialV2Tests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.payload = self.fixture.p["payload"]

    def test_located_record_has_no_structural_substance_blockers(self):
        self.assertEqual(v.substantive_blockers(self.payload), [])

    def test_old_pass_without_located_evidence_blocks(self):
        del self.payload["substantive_review"]
        run = self.fixture.cli("--require-editorial-ready")
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("PASS genérico", run.stdout)

    def test_old_pass_cannot_prepare_wordpress_request(self):
        self.fixture.prepare_wordpress()
        del self.payload["substantive_review"]
        self.fixture.assert_export_blocked(self.fixture.export_wordpress())

    def test_excerpt_not_in_article_blocks_despite_pass(self):
        self.payload["substantive_review"]["checks"]["reader_outcome"]["excerpt"] = "inexistente no artigo"
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_changed_body_requires_new_substantive_review(self):
        self.payload["content"] += " alteração factual"
        self.assertIn("revisão substantiva não corresponde ao corpo atual", v.substantive_blockers(self.payload))

    def test_guide_requires_result_and_failure_or_reversal(self):
        self.payload["genre"] = "guia"
        self.payload["substantive_review"]["article_format"] = "guia"
        del self.payload["substantive_review"]["checks"]["procedure"]["expected_result_excerpt"]
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_comparison_cannot_omit_comparative_evidence(self):
        self.payload["genre"] = "comparativo"
        self.payload["substantive_review"]["article_format"] = "comparativo"
        del self.payload["substantive_review"]["checks"]["comparison"]
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_three_urls_without_relationship_evidence_do_not_pass(self):
        for item in self.payload["substantive_review"]["related_articles"]:
            del item["relation"]
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_unpublished_related_article_blocks(self):
        self.payload["substantive_review"]["related_articles"][0]["target_status"] = "draft"
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_link_not_in_body_and_duplicate_link_block(self):
        related = self.payload["substantive_review"]["related_articles"]
        related[0]["url"] = "https://example.org/absent"
        related[1]["url"] = related[0]["url"]
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_free_text_genre_cannot_skip_guide_checks(self):
        self.payload["genre"] = "guia documental HDMI ARC"
        self.payload["substantive_review"]["article_format"] = "guia"
        del self.payload["substantive_review"]["checks"]["procedure"]
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_unknown_format_or_conflicting_format_blocks(self):
        self.payload["genre"] = "comparativo documental de tecnologias"
        for article_format in [None, "inexistente", "guia"]:
            self.payload["substantive_review"]["article_format"] = article_format
            self.assertTrue(v.substantive_blockers(self.payload))

    def test_python_api_requires_substantive_review_by_default(self):
        del self.payload["substantive_review"]
        self.fixture.p["version_sha256"] = v.digest(self.payload)
        self.assertTrue(any("PASS genérico" in b for b in self.fixture.result()[1]))

    def test_arbitrary_directive_cannot_replace_canonical_rules(self):
        self.payload["directives"] = [{"path": "DNA.md", "sha256": v.hashlib.sha256((self.fixture.root / "DNA.md").read_bytes()).hexdigest()}]
        self.fixture.p["version_sha256"] = v.digest(self.payload)
        self.assertIn("diretrizes canônicas obrigatórias ausentes", self.fixture.result()[0])

    def test_historical_opt_out_cannot_approve_current_package(self):
        _, blockers = v.evaluate(self.fixture.p, self.fixture.root, require_substantive=False)
        self.assertTrue(any("auditoria histórica" in b for b in blockers))

    def test_markup_only_excerpt_is_not_evidence(self):
        self.payload["substantive_review"]["checks"]["promise"]["excerpt"] = "<br>"
        self.assertTrue(v.substantive_blockers(self.payload))

    def test_hidden_script_or_comment_is_not_article_evidence(self):
        for markup in ('<script>segredo</script>', '<!-- segredo -->', '<style>segredo</style>',
                       '<template>segredo</template>', '<span hidden>segredo</span>'):
            with self.subTest(markup=markup):
                self.payload["content"] += markup
                self.payload["substantive_review"]["content_sha256"] = v.hashlib.sha256(self.payload["content"].encode()).hexdigest()
                self.payload["substantive_review"]["checks"]["promise"]["excerpt"] = "segredo"
                self.assertTrue(v.substantive_blockers(self.payload))

    def test_plain_url_comment_and_prefix_are_not_related_links(self):
        original = self.payload["content"]
        target = self.payload["substantive_review"]["related_articles"][0]["url"]
        for replacement in (target, '<!-- ' + target + ' -->', '<a href="' + target + '-outro">outro</a>',
                            '<a hidden href="' + target + '">oculto</a>'):
            with self.subTest(replacement=replacement):
                self.payload["content"] = original.replace('<a href="' + target + '">referência de teste</a>', replacement)
                self.payload["substantive_review"]["content_sha256"] = v.hashlib.sha256(self.payload["content"].encode()).hexdigest()
                self.assertTrue(v.substantive_blockers(self.payload))

    def test_presentation_na_cannot_replace_actual_theme(self):
        self.fixture.p["reviews"][0]["checks"]["presentation"] = {"status": "NA", "evidence": "não se aplica"}
        self.assertIn("critério não aprovado: presentation", self.fixture.result()[1])

    def test_generic_presentation_pass_needs_theme_receipt(self):
        del self.payload["presentation_review"]
        self.fixture.p["version_sha256"] = v.digest(self.payload)
        self.assertTrue(any("tema WordPress real" in b for b in self.fixture.result()[1]))

    def test_dashboard_surface_does_not_replace_wordpress_theme(self):
        self.payload["presentation_review"]["surface"] = "dashboard"
        self.assertTrue(v.presentation_blockers(self.payload))

    def test_both_viewports_and_current_body_required(self):
        original = copy.deepcopy(self.payload["presentation_review"])
        for viewport in ("desktop", "mobile"):
            self.payload["presentation_review"] = copy.deepcopy(original)
            del self.payload["presentation_review"][viewport]
            self.assertTrue(v.presentation_blockers(self.payload))
        self.payload["presentation_review"] = original
        self.payload["content"] += " novo"
        self.assertTrue(v.presentation_blockers(self.payload))

    def test_decorative_secondary_image_may_have_empty_alt(self):
        self.payload["images"][0].update(role="decorative", alt="")
        self.assertEqual(v.process_blockers(self.payload), [])
        del self.payload["images"][0]["role"]
        self.assertTrue(v.process_blockers(self.payload))

    def test_python_wordpress_api_cannot_export_incomplete_package(self):
        self.fixture.prepare_wordpress()
        del self.payload["substantive_review"]
        self.fixture.p["version_sha256"] = v.digest(self.payload)
        with self.assertRaisesRegex(ValueError, "exportação bloqueada"):
            v.wordpress_request(self.fixture.p, self.fixture.snapshot, Path(v.__file__).resolve().parents[1])

    def test_python_wordpress_api_matches_cli(self):
        self.fixture.prepare_wordpress()
        request = v.wordpress_request(self.fixture.p, self.fixture.snapshot, Path(v.__file__).resolve().parents[1])
        self.assertEqual(request, json.loads(self.fixture.export_wordpress().stdout))


if __name__ == "__main__":
    unittest.main()



