"""Loop de correcao pre-Gate (Fase 3): teto de 2 ciclos, diff registrado.

O auditor aponta, o motor corrige o trecho no Markdown local e para.
Defeito de estilo nao regenera: vai para o Gate humano (regra de
parada de 2026-12-22). Correcao nunca muda numero, preco, nota, fonte
ou conclusao sem claim que sustente -- validate_generated barra.
"""
from __future__ import annotations

import difflib
import json

from .intake_auditor import audit_draft
from .intake_generation import SYSTEM_PROMPT, validate_generated

MAX_CYCLES = 2


def classify(findings):
    factual = [f for f in findings if f["severity"] == "BLOCKER"
               and not f["rule_id"].startswith("intake.")]
    intake = [f for f in findings if f["rule_id"].startswith("intake.")]
    style = [f for f in findings if f not in factual and f not in intake]
    return factual, style, intake


def correct(client, writer_provider, auditor_provider, markdown, pkg,
            model=None, allow_same=False, image_urls=None,
            require_vision=False):
    if writer_provider == auditor_provider and not allow_same:
        raise ValueError("auditor precisa ser provedor diferente do "
                         "redator (ou dispensa registrada --allow-same)")
    history = []
    current = markdown
    for cycle in range(1, MAX_CYCLES + 1):
        report = audit_draft(client, auditor_provider, current, pkg,
                             writer_provider=writer_provider,
                             image_urls=image_urls,
                             require_vision=require_vision)
        factual, style, intake = classify(report["findings"])
        history.append({"cycle": cycle, "factual": len(factual),
                        "style": len(style), "intake": len(intake),
                        "fingerprint": report["fingerprint"]})
        if not factual:
            return {"markdown": current, "cycles": cycle - 1,
                    "history": history, "report": report,
                    "gate_ready": not intake, "style_for_gate": style,
                    "gate_blockers": intake}
        # A reescrita usa o MESMO SYSTEM_PROMPT da geracao (DNA + contrato
        # de forma): corrigir nao pode abandonar as diretrizes que regem o
        # texto original (prosa primeiro, H2 com movimento, sem metodo no
        # titulo/corpo, linguagem para o leitor).
        prompt = ("Corrija SOMENTE os problemas factuais listados, sem "
                  "mudar numero, preco, nota ou conclusao sem base nas "
                  "claims. Devolva o Markdown completo corrigido.\n"
                  + json.dumps(factual, ensure_ascii=False)
                  + "\n---\n" + current)
        result = client.chat(writer_provider,
                             [{"role": "system", "content": SYSTEM_PROMPT},
                              {"role": "user", "content": prompt}],
                             model=model, temperature=0.0, max_tokens=8000)
        new = result.content
        validate_generated(new, pkg)  # fail-closed
        diff = "\n".join(difflib.unified_diff(
            current.splitlines(), new.splitlines(), lineterm=""))
        history[-1]["diff_lines"] = len(diff.splitlines())
        current = new
    report = audit_draft(client, auditor_provider, current, pkg,
                         writer_provider=writer_provider,
                         image_urls=image_urls,
                         require_vision=require_vision)
    factual, style, intake = classify(report["findings"])
    return {"markdown": current, "cycles": MAX_CYCLES, "history": history,
            "report": report, "gate_ready": not factual and not intake,
            "style_for_gate": style, "gate_blockers": intake}
