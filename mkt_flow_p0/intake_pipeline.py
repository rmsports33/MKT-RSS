"""Comando unico do intake: pauta -> rascunho privado no WordPress.

Valida, gera, linter, auditor de provedor diferente (automatico),
corretor ate 2 ciclos, figuras no corpo e rascunho privado. Dry-run
por padrao. Gate humano intocado: nada publica.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .editorial_render import figure_markdown
from .intake_contract import validate_intake
from .intake_corrector import correct
from .intake_generation import generate_from_intake, load_package
from .intake_linter import lint_draft
from .llm_client import LLMClient

PROVIDERS = ("groq", "deepseek", "openrouter", "openai")


def pick_auditor(client, writer):
    for p in PROVIDERS:
        if p != writer and client.available(p):
            return p
    return None


def insert_figures(markdown, pkg, media_urls):
    """Insere figura apos a secao declarada em media.position."""
    out = markdown
    for m in pkg.get("media") or []:
        slot, pos = m.get("slot"), m.get("position")
        if slot == "capa" or not pos or slot not in media_urls:
            continue
        fig = figure_markdown(m, media_urls[slot])
        marker = f"## {pos}"
        if marker in out:
            head, _, tail = out.partition(marker)
            end = tail.find("\n## ")
            if end == -1:
                out = head + marker + tail + "\n\n" + fig + "\n"
            else:
                out = head + marker + tail[:end] + "\n\n" + fig + tail[end:]
    return out


def run(intake, writer="groq", execute=False, client=None, out_dir=None):
    pkg = load_package(intake)
    summary = validate_intake(pkg)
    client = client or LLMClient()
    auditor = pick_auditor(client, writer)
    if auditor is None:
        raise RuntimeError("nenhum provedor diferente do redator "
                           "disponivel; auditor igual exige dispensa")
    out = Path(out_dir or "intake-pipeline-out")
    gen = generate_from_intake(intake, client, writer, out,
                               out / "ledger.jsonl", max_tokens=8000)
    markdown = Path(gen["markdown_path"]).read_text(encoding="utf-8")
    lint = lint_draft(markdown, pkg)
    fixed = correct(client, writer, auditor, markdown, pkg)
    result = {"intake": summary, "writer": writer, "auditor": auditor,
              "linter_blockers": lint["counts"]["BLOCKER"],
              "correction_cycles": fixed["cycles"],
              "gate_ready": fixed["gate_ready"],
              "style_for_gate": fixed["style_for_gate"],
              "publication_authorized": False, "execute": execute}
    # Midia versionada no repo (pautas/midia/<slug>/): arquivos .webp
    # podem estar em base64 texto; materializa decodificando.
    import base64 as _b64
    midia = out / "midia"; midia.mkdir(parents=True, exist_ok=True)
    for src in Path("pautas/midia").glob("*/*.webp"):
        data = src.read_bytes()
        try:
            decoded = _b64.b64decode(data, validate=True)
            if decoded[:4] == b"RIFF":
                data = decoded
        except Exception:
            pass
        (midia / src.name).write_bytes(data)
    if execute:
        # CLI do PR #163: mesmo caminho RSS, rascunho privado.
        import subprocess
        draft = out / "final.md"
        draft.write_text(fixed["markdown"], encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-m", "mkt_flow_p0.intake_wordpress",
             "--intake", str(intake), "--draft", str(draft),
             "--media-dir", str(out / "midia"), "--execute",
             "--out", str(out / "wordpress.json")],
            capture_output=True, text=True)
        result["wordpress_exit"] = proc.returncode
        result["wordpress_ok"] = proc.returncode == 0
        result["wordpress_stdout"] = proc.stdout[-2000:]
        if proc.returncode != 0:
            result["wordpress_stderr"] = proc.stderr[-2000:]
    return result


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description="Pipeline unico do intake.")
    ap.add_argument("--intake", required=True)
    ap.add_argument("--writer", default="groq")
    ap.add_argument("--execute", action="store_true",
                    help="sem isto, dry-run: gera e audita, nao escreve no WP")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    try:
        result = run(args.intake, writer=args.writer, execute=args.execute,
                     out_dir=args.out)
    except Exception as exc:  # fail-closed, nada aprovado
        print(f"pipeline parou fechado: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, ensure_ascii=False, indent=1, default=str)
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        Path(args.out, "pipeline.json").write_text(text, encoding="utf-8")
    print(text)
    return 0 if (result["gate_ready"]
                 and (not args.execute or result.get("wordpress_ok"))) else 1


if __name__ == "__main__":
    raise SystemExit(main())
