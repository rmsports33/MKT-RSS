"""Comando unico do intake: pauta -> rascunho privado no WordPress.

Valida, gera, linter, auditor de provedor diferente (automatico),
corretor ate 2 ciclos, figuras no corpo e rascunho privado. Dry-run
por padrao. Gate humano intocado: nada publica.

Fluxo unico com auditoria obrigatoria (incidente 22-23/12/2026): o
relatorio do auditor e gravado em auditor.json, rastreado no ledger
(AUDIT_PASSED/AUDIT_FAILED/AUDIT_MISSING) e ANEXO ao rascunho via
--review-report. Sem auditoria anexada o intake_wordpress nao escreve.
Pacote honesto com pendencias de processo vira rascunho CANDIDATO
auditado (rota wp_rest_pendente, nunca publica); pacote limpo segue
pelo transporte canonico assinado. Exit 0 = fluxo completo rodou;
prontidao para o Gate e dado (gate_ready/audit_status), nao saida.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from .intake_contract import validate_intake
from .intake_corrector import correct
from .intake_generation import generate_from_intake, load_package, registrar_evento
from .intake_jobs import package_sha256
from .intake_linter import lint_draft
from .intake_wordpress import auditoria_sha256
from .llm_client import LLMClient
from .wp_draft_staging import ALLOWED_SITES

PROVIDERS = ("groq", "deepseek", "openrouter", "openai")
LOCK_CORE = Path(__file__).with_name("editorial_core.lock.json")


def _core_confere_lock(core: str) -> bool:
    """CONEXO_CORE so e valido se todos os arquivos do lock existem e batem.

    Diretorio vazio passava no preflight, gastava tokens e so falhava depois
    em load_core(). Confere o mesmo lock hash que o transporte canonico exige.
    """
    if not core:
        return False
    raiz = Path(core).resolve()
    if not raiz.is_dir() or not LOCK_CORE.is_file():
        return False
    try:
        lock = json.loads(LOCK_CORE.read_text(encoding="utf-8"))
        arquivos = lock.get("files")
        if not isinstance(arquivos, dict) or not arquivos:
            return False
        for nome, esperado in arquivos.items():
            caminho = (raiz / nome).resolve()
            if not caminho.is_relative_to(raiz) or not caminho.is_file():
                return False
            if hashlib.sha256(caminho.read_bytes()).hexdigest() != esperado:
                return False
        return (raiz / "scripts" / "editorial_write.py").is_file()
    except (OSError, ValueError, TypeError):
        return False


def _preflight_ambiente():
    """Checa o minimo para escrever com recibo ANTES de gastar token.

    Incidente 22-23/12/2026: sessoes sem CONEXO_EDITORIAL_GATE_KEY no
    ambiente gravaram rascunho e so depois falharam na assinatura
    (post #10034 sem recibo). O ambiente muda entre sessoes/modelos; o
    fluxo unico precisa falhar cedo e claro, nunca no meio da escrita.
    """
    faltando = []
    wp_url = os.getenv("WP_URL", "").rstrip("/")
    if not wp_url or wp_url not in ALLOWED_SITES:
        faltando.append("WP_URL")
    if not os.getenv("WP_USER"):
        faltando.append("WP_USER")
    if not os.getenv("WP_APP_PASSWORD"):
        faltando.append("WP_APP_PASSWORD")
    core = os.getenv("CONEXO_CORE", "")
    if not core or not Path(core).is_dir() or not _core_confere_lock(core):
        faltando.append("CONEXO_CORE")
    try:
        if int(os.getenv("CONEXO_ACTOR_ID", "") or 0) <= 0:
            raise ValueError
    except ValueError:
        faltando.append("CONEXO_ACTOR_ID")
    chave = os.getenv("CONEXO_EDITORIAL_GATE_KEY", "")
    if len(chave.encode("utf-8")) < 32:
        faltando.append("CONEXO_EDITORIAL_GATE_KEY")
    if faltando:
        raise RuntimeError("preflight_ambiente: ausente no ambiente: "
                           + ", ".join(faltando))


def _evento_auditoria(ledger, idempotency_key, pkg_hash, status, *,
                      auditor=None, cycles=0, report=None, erro=None,
                      extra=None):
    registro = {
        "idempotency_key": idempotency_key,
        "package_sha256": pkg_hash,
        "status": status,
        "auditor": auditor,
        "cycles": cycles,
    }
    if isinstance(report, dict):
        registro.update({
            "auditor_provider": report.get("auditor_provider"),
            "auditor_model": report.get("auditor_model"),
            "counts": report.get("counts"),
            "gate_eligible": report.get("gate_eligible"),
            "auditoria_sha256": auditoria_sha256(report),
        })
    if erro:
        registro["erro"] = erro
    if isinstance(extra, dict):
        registro.update(extra)
    registrar_evento(ledger, registro)


def pick_auditor(client, writer):
    for p in PROVIDERS:
        if p != writer and client.available(p):
            return p
    return None


def run(intake, writer="groq", execute=False, client=None, out_dir=None):
    if execute:
        _preflight_ambiente()
    pkg = load_package(intake)
    summary = validate_intake(pkg)
    client = client or LLMClient()
    auditor = pick_auditor(client, writer)
    if auditor is None:
        raise RuntimeError("nenhum provedor diferente do redator "
                           "disponivel; auditor igual exige dispensa")
    out = Path(out_dir or "intake-pipeline-out")
    ledger = out / "ledger.jsonl"
    pkg_hash = package_sha256(pkg)
    gen = generate_from_intake(intake, client, writer, out, ledger,
                               max_tokens=8000)
    markdown_path = gen["markdown_path"]
    markdown = Path(markdown_path).read_text(encoding="utf-8")
    lint = lint_draft(markdown, pkg)
    # Auditoria obrigatoria com trace no ledger: o fluxo unico nunca grava
    # rascunho sem auditoria anexada (incidente 22-23/12/2026).
    try:
        fixed = correct(client, writer, auditor, markdown, pkg)
    except Exception as exc:
        # Variante B (27/12/2026): sem relatorio real de auditoria NADA e
        # escrito no WordPress. A versao gerada fica preservada no caminho
        # markdown_path; o ledger registra AUDIT_MISSING e wp_write=false
        # para o operador repetir a auditoria depois, sem descartar o texto.
        _evento_auditoria(
            ledger, summary["idempotency_key"], pkg_hash, "AUDIT_MISSING",
            auditor=auditor, erro=str(exc)[:300],
            extra={"markdown_path": str(markdown_path), "wp_write": False})
        raise RuntimeError(
            "auditoria obrigatoria falhou; rascunho preservado em "
            f"{markdown_path}; nada foi escrito no WP: {exc}") from exc
    relatorio = fixed["report"]
    out.mkdir(parents=True, exist_ok=True)
    (out / "auditor.json").write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=1), encoding="utf-8")
    _evento_auditoria(
        ledger, summary["idempotency_key"], pkg_hash,
        "AUDIT_PASSED" if relatorio.get("gate_eligible") else "AUDIT_FAILED",
        auditor=auditor, cycles=fixed["cycles"], report=relatorio)
    result = {"intake": summary, "writer": writer, "auditor": auditor,
              "linter_blockers": lint["counts"]["BLOCKER"],
              "correction_cycles": fixed["cycles"],
              "gate_ready": fixed["gate_ready"],
              "style_for_gate": fixed["style_for_gate"],
              "audit_status": ("passed" if relatorio.get("gate_eligible")
                               else "failed"),
              "auditoria_sha256": auditoria_sha256(relatorio),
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
        # CLI do PR #163: mesmo caminho RSS, rascunho privado. A auditoria
        # e ANEXADA (--review-report) e o desvio rastreado (--ledger);
        # --permitir-pendente habilita a rota de candidato auditado quando o
        # gate canonico bloquear por pendencias de processo (nunca publica).
        import subprocess
        draft = out / "final.md"
        draft.write_text(fixed["markdown"], encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-m", "mkt_flow_p0.intake_wordpress",
             "--intake", str(intake), "--draft", str(draft),
             "--media-dir", str(out / "midia"), "--execute",
             "--review-report", str(out / "auditor.json"),
             "--ledger", str(ledger),
             "--permitir-pendente",
             "--out", str(out / "wordpress.json")],
            capture_output=True, text=True)
        result["wordpress_exit"] = proc.returncode
        result["wordpress_ok"] = proc.returncode == 0
        result["wordpress_stdout"] = proc.stdout[-2000:]
        if proc.returncode != 0:
            result["wordpress_stderr"] = proc.stderr[-2000:]
    return result


def _carregar_ambiente_local() -> None:
    """Carrega .env (cofre central + raiz) sem sobrescrever o ambiente."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    try:
        central = Path.home() / ".conexotech.env"
        if central.is_file():
            load_dotenv(central, override=False)
        raiz = Path(__file__).resolve().parents[1]
        for candidato in (raiz / ".env", raiz / "MKTFLOW" / ".env"):
            if candidato.is_file():
                load_dotenv(candidato, override=False)
    except Exception:
        pass


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    _carregar_ambiente_local()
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
    # Exit 0 = o fluxo completo rodou (dry-run: gerado+auditado; execute:
    # rascunho entregue ao WordPress, canonico ou candidato auditado).
    # Prontidao para o Gate e dado (gate_ready/audit_status no JSON), nao
    # codigo de saida: candidato entregue com pendencias declaradas eh
    # SUCESSO operacional do fluxo -- o Gate humano decide o resto.
    return 0 if (not args.execute or result.get("wordpress_ok")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
