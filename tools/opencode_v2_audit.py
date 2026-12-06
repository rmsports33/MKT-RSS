#!/usr/bin/env python3
"""Auditoria SOMENTE LEITURA do estado atual do OpenCode na máquina.

Uso:
    python tools/opencode_v2_audit.py                 # imprime JSON no stdout
    python tools/opencode_v2_audit.py --out <arquivo> # salva baseline para comparar depois

Nao altera nenhum arquivo. Nao requer credenciais.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
CONFIG = HOME / ".config" / "opencode"
LOCAL = HOME / ".local" / "share" / "opencode"
MEM = HOME / ".opencode-mem"
PROJECT = Path(__file__).resolve().parents[1]


def _read(path: Path, limit: int = 20000) -> str | None:
    try:
        return path.read_text(encoding="utf-8")[:limit]
    except (OSError, UnicodeDecodeError):
        return None


def _run(args: list[str]) -> str:
    try:
        p = subprocess.run(
            args, capture_output=True, timeout=30, shell=False,
            encoding="utf-8", errors="replace",
        )
        return ((p.stdout or "") + (p.stderr or "")).strip()[:4000]
    except (OSError, subprocess.SubprocessError) as e:
        return f"ERRO: {e}"


def _version() -> dict:
    path_version = ""
    try:
        import shutil
        exe = shutil.which("opencode")
        if exe:
            path_version = _run([exe, "--version"])
    except Exception:
        pass
    desktop = HOME / "AppData" / "Roaming" / "ai.opencode.desktop" / "cli"
    versions = []
    if desktop.exists():
        versions = sorted(p.name for p in desktop.iterdir() if p.is_dir())
    return {
        "path_shim_version": path_version,
        "desktop_cli_versions": versions,
        "scoop_hint": _run(["scoop", "info", "opencode"]) if _has_scoop() else "",
    }


def _has_scoop() -> bool:
    import shutil
    return shutil.which("scoop") is not None


def _config_files() -> dict:
    out = {}
    for name in ("opencode.json", "opencode.json.v1-bak", "opencode.jsonc", "opencode-mem.jsonc", "package.json"):
        p = CONFIG / name
        out[name] = {"existe": p.exists(), "tamanho": p.stat().st_size if p.exists() else 0,
                     "conteudo": _read(p)}
    return out


def _directories() -> dict:
    result = {}
    for name in ("plugins", "commands", "instructions", "skills", "skills-library", "agents"):
        p = CONFIG / name
        if p.exists():
            try:
                entries = sorted(x.name for x in p.iterdir())
            except OSError:
                entries = []
            result[name] = {"existe": True, "quantidade": len(entries), "entradas": entries}
        else:
            result[name] = {"existe": False, "quantidade": 0, "entradas": []}
    return result


def _project_agents() -> dict:
    out = {}
    for d in (".opencode/agent", ".opencode/agents"):
        base = PROJECT / d
        if base.exists():
            out[d] = sorted(p.name for p in base.glob("*.md"))
    return out


def _mcp_list() -> str:
    import shutil
    exe = shutil.which("opencode")
    return _run([exe, "mcp", "list"]) if exe else "opencode nao encontrado no PATH"


def _memory_state() -> dict:
    state = {"pasta_existe": MEM.exists(), "arquivos": [], "modelo_onnx_mb": None}
    if MEM.exists():
        files = []
        for p in MEM.rglob("*"):
            if p.is_file():
                try:
                    files.append({"path": str(p.relative_to(MEM)), "bytes": p.stat().st_size})
                except OSError:
                    pass
        state["arquivos"] = sorted(files, key=lambda x: -x["bytes"])[:20]
        model = MEM / "data" / ".cache" / "Xenova" / "nomic-embed-text-v1" / "onnx" / "model.onnx"
        if model.exists():
            state["modelo_onnx_mb"] = round(model.stat().st_size / 1048576, 1)
    log = MEM / "opencode-mem.log"
    if log.exists():
        txt = _read(log, limit=200000) or ""
        state["log_erros"] = [ln for ln in txt.splitlines()
                              if "failed" in ln.lower() or "error" in ln.lower()][-8:]
    return state


def _ports() -> dict:
    try:
        out = _run(["powershell", "-NoProfile", "-Command",
                    "Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
                    "Where-Object { $_.LocalPort -in 49374,4747 } | "
                    "Select-Object LocalPort,OwningProcess | ConvertTo-Json -Compress"])
        return {"raw": out or "[]"}
    except Exception as e:
        return {"raw": str(e)}


def audit() -> dict:
    return {
        "schema": "opencode-v2-migration-audit/1",
        "projeto": str(PROJECT),
        "versoes": _version(),
        "config": _config_files(),
        "diretorios": _directories(),
        "agents_projeto": _project_agents(),
        "mcp_list": _mcp_list(),
        "memoria": _memory_state(),
        "portas": _ports(),
        "ambiente": {
            "USERPROFILE": os.getenv("USERPROFILE", ""),
            "GITHUB_PAT_configurado": bool(os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN", "").strip()),
            "TURSO_DATABASE_URL_configurado": bool(os.getenv("TURSO_DATABASE_URL", "").strip()),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Auditoria somente leitura do OpenCode")
    ap.add_argument("--out", type=Path, help="Salvar baseline em JSON")
    args = ap.parse_args()
    data = audit()
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"Baseline salvo em: {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
