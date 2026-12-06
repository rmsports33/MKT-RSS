#!/usr/bin/env python3
"""Diagnostico somente leitura do fluxo M04.16D (sem rede/API/WP)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "unit"))

import pipeline_rss as P  # noqa: E402
import test_pipeline_rss_gate_p0 as T  # noqa: E402


def main() -> int:
    for flag, gate in ((None, None), ("yes", T.GATE_OK)):
        with tempfile.TemporaryDirectory() as d:
            mp = pytest.MonkeyPatch()
            mp.delenv(T.ENV_FLAG, raising=False)
            if flag:
                mp.setenv(T.ENV_FLAG, flag)
            try:
                with T.fluxo_mockado(mp, Path(d), gate_resultado=gate):
                    r = P.processar_item(T.ITEM)
                print(json.dumps({
                    "flag": flag,
                    "acao": r.get("acao"),
                    "motivo": r.get("motivo"),
                    "erro": r.get("erro"),
                    "escreveu": r.get("escreveu"),
                    "post_id": r.get("post_id"),
                    "status": r.get("status"),
                }, ensure_ascii=False))
            finally:
                mp.undo()
    return 0


if __name__ == "__main__":
    sys.exit(main())
