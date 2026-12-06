#!/usr/bin/env python3
"""Validacao SOMENTE LEITURA apos migrar para OpenCode V2.

Compara o estado atual com um baseline gerado por opencode_v2_audit.py
e reporta o que mudou. Nao altera nada e nao requer credenciais.

Uso:
    python tools/opencode_v2_validate.py --baseline <baseline.json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opencode_v2_audit import audit  # noqa: E402


def _flat(cfg: dict) -> dict:
    """Achata o conteudo dos arquivos de config para comparacao semantica simples."""
    return {k: (v.get("conteudo") or "") for k, v in cfg.get("config", {}).items()}


def validate(baseline: dict, current: dict, *, pre_migration: bool = False) -> dict:
    checks = []

    def add(nome: str, ok: bool, detalhe: str) -> None:
        checks.append({"item": nome, "ok": ok, "detalhe": detalhe})

    def add_pendente(nome: str, detalhe: str) -> None:
        """Check so aplicavel apos a migracao; nao conta como falha no baseline."""
        checks.append({"item": nome, "ok": None, "detalhe": detalhe,
                       "status": "PENDENTE_ATE_MIGRACAO"})

    # 1. Versao
    v0 = baseline.get("versoes", {})
    v1 = current.get("versoes", {})
    add("versao_path_atualizada",
        bool(v1.get("path_shim_version", "").startswith("opencode v2"))
        or any(x.startswith("2.") for x in v1.get("desktop_cli_versions", [])),
        f"antes={v0.get('path_shim_version')!r} agora={v1.get('path_shim_version')!r} desktop={v1.get('desktop_cli_versions')}")

    # 2. Arquivos de configuracao preservados
    bfiles = baseline.get("config", {})
    cfiles = current.get("config", {})
    for name in ("opencode.json", "opencode.jsonc", "opencode-mem.jsonc"):
        existe = cfiles.get(name, {}).get("existe", False)
        # opencode.json pode ter sido consolidado em opencode.jsonc e renomeado
        # para .v1-bak durante a migracao — isso e preservacao, nao perda.
        consolidado = (name == "opencode.json"
                       and cfiles.get("opencode.json.v1-bak", {}).get("existe", False))
        detalhe = (f"antes={bfiles.get(name, {}).get('tamanho')} bytes, "
                   f"agora={cfiles.get(name, {}).get('tamanho')} bytes"
                   + (" (consolidado em opencode.jsonc; original em .v1-bak)"
                      if consolidado else ""))
        add(f"config_{name}_presente", existe or consolidado, detalhe)

    # 3. Instrucoes e comandos (nao devem desaparecer)
    bd = baseline.get("diretorios", {})
    cd = current.get("diretorios", {})
    for name in ("instructions", "commands", "skills", "skills-library"):
        antes = bd.get(name, {}).get("quantidade", 0)
        agora = cd.get(name, {}).get("quantidade", 0)
        add(f"diretorio_{name}_preservado", agora >= antes,
            f"antes={antes}, agora={agora}")

    # 4. Agents do projeto
    ba = baseline.get("agents_projeto", {})
    ca = current.get("agents_projeto", {})
    antes = sum(len(v) for v in ba.values())
    agora = sum(len(v) for v in ca.values())
    add("agents_projeto_preservados", agora >= antes, f"antes={antes}, agora={agora}")

    # 5. MCP: exa e jina devem continuar conectados
    mcp = current.get("mcp_list", "")
    for server in ("exa", "jina"):
        add(f"mcp_{server}_conectado", "✓" in mcp and server in mcp,
            f"linha={next((l.strip() for l in mcp.splitlines() if server in l), 'ausente')}")

    # 6. ai-memory: estado inoperante deve ser explicitamente reconhecido
    mem = current.get("memoria", {})
    add("memoria_dados_preservados", bool(mem.get("pasta_existe")),
        f"arquivos={len(mem.get('arquivos', []))}, modelo_onnx_mb={mem.get('modelo_onnx_mb')}")

    # 7. Baseline de coleta RSS: arquivos-chave intocados
    projeto = Path(__file__).resolve().parents[1]
    critical = [
        "rss_queue_collect.py", "pipeline_rss.py", "mkt_flow_p0/rss_ingestor.py",
        "mkt_flow_p0/fila_pautas.py", "mkt_flow_p0/content_filter.py",
        "mkt_flow_p0/product_catalog.py", "mkt_flow_p0/research_candidates.py",
        "rss_editorial_triage.py", ".github/workflows/daily.yml",
    ]
    faltando = [c for c in critical if not (projeto / c).exists()]
    add("modulos_coleta_rss_intactos", not faltando,
        "todos presentes" if not faltando else f"faltando: {faltando}")

    # 8. Flag de seguranca externa (V2 muda o padrao)
    raw = _flat(current).get("opencode.jsonc", "") + _flat(current).get("opencode.json", "")
    if "external_directory" in raw:
        add("external_directory_explicito", True, "regra ask/disallow presente")
    elif pre_migration:
        add_pendente("external_directory_explicito",
                     "AUSENTE hoje (V1 pedia) — staging V2 ja contem a regra; aplicar na migracao")
    else:
        add("external_directory_explicito", False,
            "AUSENTE — V2 permite acesso externo sem prompt (V1 pedia)")

    aplicaveis = [c for c in checks if c["ok"] is not None]
    passed = sum(1 for c in aplicaveis if c["ok"])
    pendentes = sum(1 for c in checks if c["ok"] is None)
    if passed == len(aplicaveis):
        resultado = "BASELINE_OK" if pre_migration else "PASS"
    else:
        resultado = "ATENCAO"
    return {
        "schema": "opencode-v2-migration-validation/1",
        "modo": "pre-migracao" if pre_migration else "pos-migracao",
        "resultado": resultado,
        "passou": passed,
        "total_aplicaveis": len(aplicaveis),
        "pendentes_ate_migracao": pendentes,
        "checks": checks,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validar migracao V1 -> V2")
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--pre-migration", action="store_true",
                    help="Usar antes de migrar: checks futuros viram PENDENTE, nao falha")
    args = ap.parse_args()
    if not args.baseline.exists():
        print(f"ERRO: baseline nao encontrado: {args.baseline}", file=sys.stderr)
        return 2
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    current = audit()
    result = validate(baseline, current, pre_migration=args.pre_migration)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["resultado"] in ("PASS", "BASELINE_OK") else 1


if __name__ == "__main__":
    sys.exit(main())
