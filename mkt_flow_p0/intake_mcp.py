"""Servidor MCP local do intake (stdio; escopo minimo; nunca publica).

Ferramentas: submit, status, generate, lint, audit e plano de rascunho.
Nao existe ferramenta de publish/schedule/shell/leitura livre de arquivo.
Credenciais ficam no processo do motor, nunca no cliente MCP.

Transporte: stdio por padrao (o cliente inicia o processo; sem porta de
rede). Se um dia houver HTTP, ele deve ser 127.0.0.1 + token.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mkt_flow_p0 import intake_jobs
from mkt_flow_p0.intake_auditor import audit_draft
from mkt_flow_p0.intake_contract import validate_intake
from mkt_flow_p0.intake_generation import generate_from_intake, load_package
from mkt_flow_p0.intake_grammar import OpenCodeClient, corrigir
from mkt_flow_p0.intake_linter import lint_draft
from mkt_flow_p0.intake_release import avaliar_release, coletar_snapshot
from mkt_flow_p0.intake_style import checar_estilo
from mkt_flow_p0.intake_wordpress import criar_rascunho_intake
from mkt_flow_p0.llm_client import LLMClient

mcp = FastMCP("conexo-intake")


def _raizes_permitidas() -> list:
    bruto = os.getenv("CONEXO_MCP_ROOTS", "")
    if bruto:
        return [Path(p).expanduser().resolve()
                for p in bruto.split(os.pathsep) if p.strip()]
    return [Path.cwd().resolve()]


def _caminho(entrada: str) -> Path:
    """Aceita so caminhos sob as raizes permitidas (escopo minimo)."""
    caminho = Path(entrada).expanduser().resolve()
    if not any(caminho == raiz or raiz in caminho.parents
               for raiz in _raizes_permitidas()):
        raise ValueError("caminho fora das raizes permitidas: " + str(caminho))
    return caminho


def _pasta_saida(job_id: str) -> Path:
    base = Path(os.getenv("CONEXO_INTAKE_OUT") or "intake-pipeline-out").resolve()
    pasta = base / job_id
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _job_pacote(job_id: str):
    job = intake_jobs.obter_job(job_id)
    if not job:
        raise ValueError("job inexistente: " + job_id)
    intake = _caminho(job["intake_path"])
    pkg = load_package(intake)
    if intake_jobs.package_sha256(pkg) != job["package_sha256"]:
        raise ValueError("pacote mudou desde o submit; reenvie o job")
    return job, intake, pkg


def submit_package(intake_path: str) -> dict:
    """Valida um pacote conexo-intake/1 e cria (ou reaproveita) um job."""
    caminho = _caminho(intake_path)
    pkg = load_package(caminho)
    resumo = validate_intake(pkg)
    job = intake_jobs.criar_job(
        intake_path=caminho, pkg=pkg,
        idempotency_key=resumo["idempotency_key"])
    return {"job_id": job["id"], "status": job["status"],
            "idempotency_key": resumo["idempotency_key"],
            "gate_eligible": resumo.get("gate_eligible"),
            "gate_blockers": resumo.get("gate_blockers") or []}


def job_status(job_id: str) -> dict:
    """Estado atual do job (sem segredos)."""
    job = intake_jobs.obter_job(job_id)
    if not job:
        raise ValueError("job inexistente: " + job_id)
    return {campo: job.get(campo) for campo in (
        "id", "idempotency_key", "status", "provider", "draft_path",
        "created_at", "updated_at", "erro")}


def generate_article(job_id: str, provider: str = "groq",
                     max_tokens: int = 8000) -> dict:
    """Gera o rascunho local do job (reaproveita se ja existe)."""
    job, intake, _pkg = _job_pacote(job_id)
    if job.get("draft_path") and Path(job["draft_path"]).is_file():
        return {"job_id": job_id, "status": job["status"], "reused": True,
                "draft_path": job["draft_path"]}
    saida = _pasta_saida(job_id)
    recibo = generate_from_intake(
        intake, LLMClient(), provider, saida, saida / "ledger.jsonl",
        max_tokens=max_tokens)
    job = intake_jobs.atualizar_job(
        job_id, status="GENERATED", provider=recibo.get("provider"),
        draft_path=recibo.get("markdown_path"),
        receipt_json=json.dumps(recibo, ensure_ascii=False))
    return {"job_id": job_id, "status": job["status"],
            "provider": recibo.get("provider"), "model": recibo.get("model"),
            "prompt_tokens": recibo.get("prompt_tokens"),
            "completion_tokens": recibo.get("completion_tokens"),
            "estimated_cost_usd": recibo.get("estimated_cost_usd"),
            "reused": recibo.get("reused"),
            "draft_path": recibo.get("markdown_path")}


def lint_article(job_id: str) -> dict:
    """Roda o linter deterministico no rascunho do job."""
    job, _intake, pkg = _job_pacote(job_id)
    if not job.get("draft_path") or not Path(job["draft_path"]).is_file():
        raise ValueError("job sem rascunho gerado")
    markdown = Path(job["draft_path"]).read_text(encoding="utf-8")
    relatorio = lint_draft(markdown, pkg)
    intake_jobs.atualizar_job(
        job_id, status="LINTED",
        linter_json=json.dumps(relatorio, ensure_ascii=False))
    return {"job_id": job_id, "fingerprint": relatorio.get("fingerprint"),
            "counts": relatorio.get("counts"),
            "rule_ids": [f.get("rule_id") for f in relatorio.get("findings", [])]}


def audit_article(job_id: str, provider: str, model: str = "",
                  writer_provider: str = "") -> dict:
    """Roda o auditor de IA no rascunho; provedor diferente e recomendado."""
    job, _intake, pkg = _job_pacote(job_id)
    if not job.get("draft_path") or not Path(job["draft_path"]).is_file():
        raise ValueError("job sem rascunho gerado")
    markdown = Path(job["draft_path"]).read_text(encoding="utf-8")
    relatorio = audit_draft(
        LLMClient(), provider, markdown, pkg, model=model or None,
        writer_provider=writer_provider or None)
    status = "AUDITED_PASSED" if relatorio.get("gate_eligible") else "AUDITED_FAILED"
    intake_jobs.atualizar_job(
        job_id, status=status,
        auditor_json=json.dumps(relatorio, ensure_ascii=False))
    return {"job_id": job_id, "status": status,
            "fingerprint": relatorio.get("fingerprint"),
            "auditor_provider": relatorio.get("auditor_provider"),
            "auditor_model": relatorio.get("auditor_model"),
            "auditor_equals_writer": relatorio.get("auditor_equals_writer"),
            "counts": relatorio.get("counts"),
            "gate_eligible": relatorio.get("gate_eligible"),
            "publication_authorized": relatorio.get("publication_authorized")}


def draft_plan(job_id: str, media_dir: str = "") -> dict:
    """Somente plano (dry-run): esta ferramenta nunca escreve no WordPress."""
    job, _intake, pkg = _job_pacote(job_id)
    if not job.get("draft_path") or not Path(job["draft_path"]).is_file():
        raise ValueError("job sem rascunho gerado")
    markdown = Path(job["draft_path"]).read_text(encoding="utf-8")
    recibo = criar_rascunho_intake(
        pkg=pkg, markdown=markdown,
        media_dir=_caminho(media_dir) if media_dir else None,
        wp_url=os.getenv("WP_URL", ""), wp_user=os.getenv("WP_USER", ""),
        wp_password=os.getenv("WP_APP_PASSWORD", ""),
        core_root=os.getenv("CONEXO_CORE", ""),
        actor_id=int(os.getenv("CONEXO_ACTOR_ID", "") or 0),
        execute=False)
    return {"job_id": job_id, "acao": recibo.get("acao"),
            "publication_authorized": recibo.get("publication_authorized"),
            "criaria": recibo.get("criaria")}


def style_check(job_id: str) -> dict:
    """Gramatica/estilo deterministico (LanguageTool + Vale) no rascunho."""
    job, _intake, _pkg = _job_pacote(job_id)
    if not job.get("draft_path") or not Path(job["draft_path"]).is_file():
        raise ValueError("job sem rascunho gerado")
    markdown = Path(job["draft_path"]).read_text(encoding="utf-8")
    return {"job_id": job_id, **checar_estilo(markdown, job["draft_path"])}


def release_status(job_id: str, post_id: int, media_id: int,
                   aceite_path: str = "") -> dict:
    """Checklist dos 4 itens do Gate; so le. Nunca assina o Gate."""
    job, _intake, _pkg = _job_pacote(job_id)
    relatorio = json.loads(job.get("linter_json") or "{}")
    fingerprint = relatorio.get("fingerprint")
    if not fingerprint:
        raise ValueError("rode lint_article antes (fingerprint ausente)")
    post, capa = coletar_snapshot(
        post_id, media_id, os.getenv("WP_URL", ""),
        os.getenv("WP_USER", ""), os.getenv("WP_APP_PASSWORD", ""))
    aceite = (json.loads(_caminho(aceite_path).read_text(encoding="utf-8"))
              if aceite_path else None)
    return {"job_id": job_id,
            **avaliar_release(post, capa, aceite, fingerprint)}


def grammar_fix(job_id: str, provider: str = "local", model: str = "") -> dict:
    """Corrige gramatica (LLM propoe, codigo valida) e grava .corrigido.md."""
    job, _intake, pkg = _job_pacote(job_id)
    if not job.get("draft_path") or not Path(job["draft_path"]).is_file():
        raise ValueError("job sem rascunho gerado")
    markdown = Path(job["draft_path"]).read_text(encoding="utf-8")
    cliente = OpenCodeClient() if provider == "local" else LLMClient()
    nome = "opencode" if provider == "local" else provider
    resultado = corrigir(markdown, cliente, nome, model=model or None, pkg=pkg)
    destino = None
    if resultado["aplicadas"] and not resultado["revertido"]:
        destino = Path(job["draft_path"]).with_suffix(".corrigido.md")
        destino.write_text(resultado["markdown"], encoding="utf-8")
    return {"job_id": job_id, "aplicadas": len(resultado["aplicadas"]),
            "descartadas": len(resultado["descartadas"]),
            "revertido": resultado["revertido"],
            "corrigido_path": str(destino) if destino else None,
            "regras": [a["regra"] for a in resultado["aplicadas"]],
            "publication_authorized": False}


for _ferramenta in (submit_package, job_status, generate_article,
                    lint_article, audit_article, draft_plan, style_check,
                    release_status, grammar_fix):
    mcp.tool()(_ferramenta)


def main() -> int:
    mcp.run()  # stdio: sem porta de rede, sem credencial no cliente
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
