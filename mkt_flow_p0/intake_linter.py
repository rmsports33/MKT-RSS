"""Linter deterministico pre-Gate (Fase 1): aponta, nunca aprova.

Entrada: rascunho Markdown local + pacote conexo-intake/1.
Saida: relatorio conexo-draft-review/1 (JSON) e resumo Markdown.
Somente leitura: nao escreve no WordPress, nao corrige texto, nao
publica e nao substitui o Gate humano. Reutiliza validate_intake e
validate_generated; nao reimplementa regra de direitos de imagem.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from mkt_flow_p0.intake_contract import IntakeError, validate_intake
from mkt_flow_p0.intake_generation import GenerationError, load_package, validate_generated

SCHEMA = "conexo-draft-review/1"
PRICE_VALIDITY_DAYS = 7
MAX_INTERNAL_LINKS = 3
_PLACEHOLDER = re.compile(
    r"(?i:lorem ipsum|\[link afiliado\]|titulo aqui)|\bTODO\b|\bXXX\b")
_URL = re.compile(r"https?://[^\s)\]\"'>]+")
_INTERNAL = ("conexotech.com.br", "www.conexotech.com.br")
_METODO = re.compile(r"\b(?:m[eé]todo|metodologia)\b", re.I)
_TITULO_METODO = re.compile(
    r"\b(?:m[eé]todo|metodologia|an[aá]lise documental|documental)\b", re.I)
_LISTA = re.compile(r"^\s*(?:[-*]|\d+\.)\s+", re.M)


def _finding(rule_id, severity, where, evidence, suggested_fix):
    return {"rule_id": rule_id, "severity": severity, "where": where,
            "evidence": str(evidence)[:300], "suggested_fix": suggested_fix,
            "confidence": 1.0}


def _prices(pkg):
    out = []
    top = pkg.get("price_evidence")
    if isinstance(top, dict):
        out.append(("price_evidence", top))
    for i, s in enumerate(pkg.get("subjects") or []):
        if isinstance(s, dict) and isinstance(s.get("price_evidence"), dict):
            out.append((f"subjects[{i}].price_evidence", s["price_evidence"]))
    return out


def lint_draft(markdown: str, pkg: dict, *, today: date | None = None,
               expected_score: float | None = None) -> dict:
    """Roda as conferencias deterministicas e devolve o relatorio.

    expected_score: nota calculada pela calculadora de pontuacao, quando
    houver; o linter apenas confere se o texto a declara igual.
    """
    today = today or date.today()
    findings = []
    text = markdown if isinstance(markdown, str) else ""

    # 1. Pacote: bloqueadores do intake viram BLOCKER do relatorio.
    try:
        summary = validate_intake(pkg)
        for blocker in summary["gate_blockers"]:
            findings.append(_finding("intake.gate_blocker", "BLOCKER",
                                     "pacote", blocker,
                                     "Resolver o bloqueador no pacote antes do Gate."))
    except IntakeError as exc:
        summary = {"gate_eligible": False}
        findings.append(_finding("intake.invalido", "BLOCKER", "pacote", exc,
                                 "Corrigir o pacote ate validate_intake aceitar."))

    # 2. Referencias e URLs contra claims/fontes (regra da Fase 2).
    try:
        validate_generated(text, pkg)
        gen_errors = []
    except GenerationError as exc:
        gen_errors = str(exc).split("; ")
    for err in gen_errors:
        findings.append(_finding("texto.referencias", "BLOCKER", "rascunho", err,
                                 "Usar apenas [cN]/[sN] e URLs das fontes do pacote."))

    # 2b. Cobertura: claim nao usada e fonte orfa tambem sao achados (caso
    # v5/v6 #10027: c11 nao usada e s14 orfa passaram sem sinal). WARN para
    # nao barrar o candidato auditado; o anexo do auditor carrega as listas.
    _corpo = re.split(r"^##\s+Fontes e refer", text, flags=re.M | re.I)[0]
    _citadas_c = set(re.findall(r"\[(c\d+)\]", _corpo))
    _citadas_s = set(re.findall(r"\[(s\d+)\]", _corpo))
    for _c in pkg.get("claims") or []:
        if isinstance(_c, dict) and _c.get("id") and _c.get("id") not in _citadas_c:
            findings.append(_finding(
                "cobertura.claim_nao_usada", "WARN", "rascunho",
                f"claim {_c.get('id')} do pacote nao citada no corpo",
                "Usar a claim, justificar o recorte ou remover do pacote."))
    for _s in pkg.get("sources") or []:
        if isinstance(_s, dict) and _s.get("id") and _s.get("id") not in _citadas_s:
            findings.append(_finding(
                "cobertura.fonte_orfa", "WARN", "rascunho",
                f"fonte {_s.get('id')} sem referencia no corpo",
                "Citar no corpo ou remover das referencias."))

    # 3. Preco datado dentro da validade de 7 dias (decisao 21/12/2026).
    for where, price in _prices(pkg):
        if price.get("status") != "dated":
            continue
        checked = price.get("checked_at")
        try:
            checked_date = date.fromisoformat(str(checked))
        except ValueError:
            findings.append(_finding("preco.data_invalida", "BLOCKER", where,
                                     checked, "Recoletar o preco com data real."))
            continue
        age = (today - checked_date).days
        if age > PRICE_VALIDITY_DAYS:
            findings.append(_finding(
                "preco.vencido", "BLOCKER", where,
                f"preco conferido em {checked} ({age} dias; validade {PRICE_VALIDITY_DAYS})",
                "Recoletar o preco na loja; vencido nao e correcao automatica."))

    # 4. Links internos: no maximo 3 (D3), sem quota minima.
    internal = [u for u in _URL.findall(text)
                if urlparse(u).hostname in _INTERNAL]
    if len(internal) > MAX_INTERNAL_LINKS:
        findings.append(_finding("links.internos_excedentes", "WARN", "rascunho",
                                 f"{len(internal)} links internos",
                                 f"Manter no maximo {MAX_INTERNAL_LINKS}, so relevantes."))

    # 5. Metodo documental declarado em review/comparativo.
    if pkg.get("genre") in ("review", "comparativo"):
        low = text.lower()
        if "não foi testado em mãos" not in low and "nao foi testado em maos" not in low:
            findings.append(_finding(
                "metodo.declaracao_ausente", "BLOCKER", "rascunho",
                "sem declaracao de metodo documental",
                "Declarar: produto nao testado em maos pela ConexoTech."))
        if "medido por" not in low:
            findings.append(_finding(
                "metodo.atribuicao_ausente", "WARN", "rascunho",
                "sem atribuicao 'medido por [canal]'",
                "Atribuir medicoes de terceiro ao canal que mediu."))

    # 6. Nota no texto igual a calculada, quando informada.
    if expected_score is not None:
        declared = re.findall(r"(\d+[.,]\d+)\s*/\s*10\b", text)
        expected = f"{expected_score:.1f}".replace(".", ",")
        if not declared:
            findings.append(_finding("nota.ausente", "WARN", "rascunho",
                                     f"nota calculada {expected}/10 nao declarada",
                                     "Declarar a nota calculada ou retirar a nota."))
        elif expected not in [d.replace(".", ",") for d in declared]:
            findings.append(_finding("nota.divergente", "BLOCKER", "rascunho",
                                     f"texto declara {declared}, calculado {expected}",
                                     "Corrigir o texto para a nota calculada."))

    # 7. Estrutura minima e placeholders.
    title = re.search(r"^#\s+(.+)$", text, re.M)
    if not title or not (20 <= len(title.group(1).strip()) <= 90):
        findings.append(_finding("estrutura.titulo", "WARN", "rascunho",
                                 title.group(1).strip() if title else "sem H1",
                                 "Titulo entre 20 e 90 caracteres."))
    if len(re.findall(r"^##\s+", text, re.M)) < 2:
        findings.append(_finding("estrutura.secoes", "WARN", "rascunho",
                                 "menos de 2 secoes H2",
                                 "Estruturar o rascunho em secoes."))
    if _PLACEHOLDER.search(text):
        findings.append(_finding("estrutura.placeholder", "WARN", "rascunho",
                                 _PLACEHOLDER.search(text).group(0),
                                 "Remover placeholder antes do Gate."))

    # 8. Midia do pacote: capa presente com alt e credito.
    media = pkg.get("media") or []
    capa = [m for m in media if isinstance(m, dict) and m.get("slot") == "capa"]
    if not capa:
        findings.append(_finding("midia.sem_capa", "WARN", "pacote.media",
                                 "nenhum item no slot capa",
                                 "Adicionar capa com direitos verificados."))
    for m in media:
        if isinstance(m, dict) and not str(m.get("alt_text") or "").strip():
            findings.append(_finding("midia.sem_alt", "WARN",
                                     f"pacote.media[{m.get('slot')}]",
                                     "alt_text vazio", "Escrever alt text."))
        if isinstance(m, dict) and m.get("rights_status") in (
                "verified", "manufacturer_nominative", "generated_declared") \
                and not str(m.get("credit_line") or "").strip():
            findings.append(_finding("midia.sem_credito", "WARN",
                                     f"pacote.media[{m.get('slot')}]",
                                     "credit_line vazio", "Registrar o credito."))

    # 8a. Limiar numerico sem citacao na linha (checklist da v1/v2
    # trouxe f/1,8-2,0 e pixel <1 um sem claim, apesar do prompt).
    for line in text.splitlines():
        if re.search(r"[<>≥≤]\s*\d|f/\d", line) and "[c" not in line \
                and re.search(r"\u00b5m|polegada|f/\d|\bMP\b", line):
            findings.append(_finding(
                "texto.limiar_sem_fonte", "WARN", "rascunho",
                line.strip()[:160],
                "Citar claim [cN] que sustente o limiar ou remover o numero."))

    # 8a2. Fontes duplicadas e vocabulario interno (v3).
    if len(re.findall(r"^#{2,3}\s+Fontes", text, re.M)) > 1:
        findings.append(_finding("texto.fontes_duplicadas", "WARN",
            "rascunho", "duas secoes de fontes",
            "Remover a secao manual; o bloco automatico basta."))
    if re.search(r"\bclaims?\b", text, re.I):
        findings.append(_finding("texto.vocabulario_interno", "BLOCKER",
            "rascunho", "palavra claim no texto",
            "Escrever para o leitor, sem vocabulario do pacote."))

    # 8b. Metadado interno vazado para o artigo (primeira geracao real).
    if "bloqueadores do gate" in text.casefold():
        findings.append(_finding(
            "texto.metadado_interno", "BLOCKER", "rascunho",
            "secao 'Bloqueadores do Gate' dentro do artigo",
            "Remover: bloqueador e metadado de processo, fica no recibo."))

    # 8c. Contrato de forma editorial: estilo e WARN, nunca BLOCKER.
    titulo_forma = re.search(r"^#\s+(.+)$", text, re.M)
    if titulo_forma and _TITULO_METODO.search(titulo_forma.group(1)):
        findings.append(_finding(
            "estilo.titulo_com_metodo", "WARN", "rascunho",
            titulo_forma.group(1).strip()[:160],
            "Remover a palavra de método do título; o título promete só o que o corpo entrega."))
    # Titulo H2 copiado literalmente de brief.structure vira sumario, nao
    # movimento do argumento (v5 #10027). Comparacao normalizada sem numero.
    def _norm_titulo(t):
        t = re.sub(r"^\s*\d+\.\s*", "", str(t or "").casefold())
        return re.sub(r"[^a-zà-ÿ0-9 ]+", " ", t).strip()
    _estrutura = {( _norm_titulo(i)) for i in
                  ((pkg.get("brief") or {}).get("structure") or [])}
    for _h2 in re.findall(r"^##\s+(.+)$", text, flags=re.M):
        if _norm_titulo(_h2) in _estrutura and _norm_titulo(_h2):
            findings.append(_finding(
                "estilo.titulo_literal_estrutura", "WARN", "rascunho",
                _h2.strip()[:80],
                "Titulo copia a estrutura sugerida; reescrever como movimento do argumento."))
            break
    corpo = re.split(r"^##\s+Fontes e refer", text, maxsplit=1,
                     flags=re.M | re.I)[0]
    mencoes = _METODO.findall(corpo)
    if len(mencoes) > 1:
        findings.append(_finding(
            "estilo.metodologia", "WARN", "rascunho",
            f"{len(mencoes)} mencoes a metodo no corpo",
            "No maximo uma linha de disclosure no fim do texto."))
    itens = _LISTA.findall(corpo)
    nao_vazias = [linha for linha in corpo.splitlines() if linha.strip()]
    if len(itens) > 15 or (nao_vazias and len(itens) / len(nao_vazias) > 0.3):
        findings.append(_finding(
            "estilo.listas_demais", "WARN", "rascunho",
            f"{len(itens)} itens de lista", "Prosa primeiro; no maximo 2 listas/tabelas."))
    secoes = re.split(r"^##\s+", corpo, flags=re.M)[1:]
    if len(secoes) >= 5:
        avisos_h2 = 0
        for secao in secoes:
            nome = secao.splitlines()[0].strip()[:80]
            prosa = [l for l in secao.splitlines()[1:] if l.strip()
                     and not re.match(r"^\s*(?:[-*]|\d+\.|\||#|>)", l)]
            if len(prosa) < 2 and avisos_h2 < 5:
                avisos_h2 += 1
                findings.append(_finding(
                    "estilo.h2_sem_prosa", "WARN", "rascunho", nome,
                    "Cada H2 com pelo menos 2 paragrafos de prosa."))

    # 9. Referencias geradas das sources[] e credito nas figuras.
    if pkg.get("sources") and not re.search(
            r"^##\s+Fontes e refer", text, re.M | re.I):
        findings.append(_finding(
            "referencias.ausentes", "BLOCKER", "rascunho",
            "sem bloco 'Fontes e referencias'",
            "Gerar o bloco das sources[] com editorial_render.ensure_references."))
    for img in re.findall(r"!\[[^\]]*\]\([^)]+\)", text):
        window = text[text.find(img):text.find(img) + len(img) + 300]
        if not re.search(r"\((Imagem|Foto|Arte):", window):
            findings.append(_finding(
                "midia.figura_sem_credito", "BLOCKER", "rascunho",
                img[:120],
                "Legenda com credito gerado do manifesto (editorial_render)."))

    fingerprint = hashlib.sha256(json.dumps(
        {"markdown": text, "media": media,
         "idempotency_key": pkg.get("idempotency_key")},
        ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    blockers = [f for f in findings if f["severity"] == "BLOCKER"]
    return {
        "schema": SCHEMA,
        "idempotency_key": pkg.get("idempotency_key"),
        "fingerprint": fingerprint,
        "read_only": True,
        "publication_authorized": False,
        "human_review_required": True,
        "gate_eligible": bool(summary.get("gate_eligible")) and not blockers,
        "findings": findings,
        "counts": {"BLOCKER": len(blockers),
                   "WARN": len(findings) - len(blockers)},
    }


def render_markdown(report: dict) -> str:
    lines = [f"# Relatorio pre-Gate ({report['schema']})", "",
             f"- Fingerprint: `{report['fingerprint']}`",
             f"- Bloqueadores: {report['counts']['BLOCKER']} · "
             f"Avisos: {report['counts']['WARN']}",
             "- Publicacao autorizada: **nao** (revisor aponta, Gate decide)",
             ""]
    if not report["findings"]:
        lines.append("Nenhum achado deterministico. O Gate humano continua obrigatorio.")
    for f in report["findings"]:
        lines.append(f"- **{f['severity']}** `{f['rule_id']}` ({f['where']}): "
                     f"{f['evidence']} — {f['suggested_fix']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description="Linter deterministico pre-Gate (somente leitura).")
    parser.add_argument("--intake", required=True)
    parser.add_argument("--draft", required=True)
    parser.add_argument("--expected-score", type=float)
    parser.add_argument("--out", help="arquivo JSON do relatorio (padrao: stdout)")
    args = parser.parse_args(argv)
    pkg = load_package(args.intake)
    markdown = Path(args.draft).read_text(encoding="utf-8")
    report = lint_draft(markdown, pkg, expected_score=args.expected_score)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(render_markdown(report))
    else:
        print(payload)
    return 1 if report["counts"]["BLOCKER"] else 0


if __name__ == "__main__":
    sys.exit(main())
