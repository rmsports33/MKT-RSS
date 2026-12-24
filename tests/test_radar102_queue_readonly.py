"""Cobertura offline da varredura somente leitura do radar #102.

Nenhuma rede, credencial ou banco real: o executor é substituído por um fake.
"""
import unittest
from unittest.mock import patch

from scripts import radar102_queue_readonly as radar


def _fake_execute(pages, *, table_rows=(("rss_pautas",),)):
    calls = []

    def execute(sql, args=()):
        calls.append((sql, args))
        if "sqlite_master" in sql:
            return {"rows": [list(r) for r in table_rows]}
        size, offset = args
        index = offset // size
        return {"rows": pages[index] if index < len(pages) else []}

    return execute, calls


class Radar102QueueReadonlyTests(unittest.TestCase):
    def test_patterns_match_products_without_escaping_bug(self):
        titles = {
            "motorola-signature-27": "Motorola Signature 27 chega ao Brasil",
            "galaxy-s26-fe": "Galaxy S26 FE: preço e ficha",
            "hisense-qd6sf": "Hisense QD6SF 65 polegadas",
            "tcl-c6k": "TCL C6K é nova TV",
            "galaxy-book4": "Galaxy Book4 Pro",
            "moto-buds-2-ultra": "Moto Buds 2 Ultra",
            "amazfit-bip-6": "Amazfit Bip 6",
            "viewfinity-s7": "ViewFinity S7 monitor",
            "galaxy-tab-s10-fe": "Galaxy Tab S10 FE",
            "ps5-slim-digital": "PlayStation 5 Slim Digital",
        }
        self.assertEqual(set(titles), set(radar.CANDIDATES))
        for key, title in titles.items():
            patterns = radar.CANDIDATES[key]
            self.assertTrue(any(pattern.search(title) for pattern in patterns), key)
            self.assertTrue(any(pattern.search(title.upper()) for pattern in patterns), key)

    def test_scan_counts_states_and_paginates(self):
        pages = [
            [["Galaxy S26 FE chega ao Brasil", "DESCOBERTA"],
             ["Outro Galaxy S26 FE", "DESCOBERTA"]],
            [["PlayStation 5 Slim Digital", "EM_PRODUCAO"],
             ["Samsung Galaxy S26 FE", "DESCOBERTA"]],
            [["Outro título sem alvo", "DESCOBERTA"]],
        ]
        execute, calls = _fake_execute(pages)
        with patch.object(radar, "connection_context", return_value={"storage": "turso"}), \
             patch.object(radar, "PAGE_SIZE", 2):
            result = radar.scan(execute=execute)
        self.assertTrue(result["read_only"])
        self.assertTrue(result["complete_scan"])
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["rows_examined"], 5)
        self.assertEqual(result["candidate_matches"]["galaxy-s26-fe"]["count"], 3)
        self.assertEqual(result["candidate_matches"]["galaxy-s26-fe"]["states"],
                         {"DESCOBERTA": 3})
        self.assertEqual(result["candidate_matches"]["ps5-slim-digital"]["count"], 1)
        self.assertEqual(result["candidate_matches"]["ps5-slim-digital"]["states"],
                         {"EM_PRODUCAO": 1})
        self.assertTrue(all(sql.startswith("SELECT ") for sql, _ in calls))
        self.assertEqual(len(calls), 4)  # schema + 3 páginas (a última encerra por tamanho)

    def test_scan_fails_closed_on_missing_table_or_invalid_response(self):
        with patch.object(radar, "connection_context", return_value={}):
            execute, _ = _fake_execute([], table_rows=())
            with self.assertRaisesRegex(ValueError, "DAILY_QUEUE_TABLE_NOT_FOUND"):
                radar.scan(execute=execute)

            def erro_schema(sql, args=()):
                return "nao-e-dict"

            with self.assertRaisesRegex(ValueError, "DAILY_QUEUE_SCHEMA_READ_FAILED"):
                radar.scan(execute=erro_schema)

            def erro(sql, args=()):
                if "sqlite_master" in sql:
                    return {"rows": [["rss_pautas"]]}
                return {"erro": "offline"}

            with self.assertRaisesRegex(ValueError, "DAILY_QUEUE_READ_FAILED"):
                radar.scan(execute=erro)

            def invalida(sql, args=()):
                if "sqlite_master" in sql:
                    return {"rows": [["rss_pautas"]]}
                return {"rows": [["apenas um campo"]]}

            with self.assertRaisesRegex(ValueError, "DAILY_QUEUE_INVALID_ROW"):
                radar.scan(execute=invalida)


if __name__ == "__main__":
    unittest.main()
