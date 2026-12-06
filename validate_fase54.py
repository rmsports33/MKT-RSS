"""Validação Fase 5.4 — execuções separadas e repetidas, sem alterar suítes."""
import subprocess
import sys

PY = sys.executable
ARGS = ["-m", "pytest", "--import-mode=append", "-q", "--tb=line"]

BLOCOS = {
    "identidade_5_4": ["tests/test_fase54_identidade_bypass.py"],
    "broker": ["tests/test_broker_ordem_seguranca.py", "tests/test_editorial_broker_transport.py",
               "tests/test_publish_owner_approved.py", "tests/test_schedule_owner_approved_wordpress.py"],
    "transporte": ["tests/test_editorial_transport.py", "tests/test_seo_transport_safety.py",
                   "tests/test_transport_editorial_assessment.py", "tests/test_editorial_trace_release.py"],
    "persistencia_local": ["tests/test_editorial_wp_link_turso_local.py"],
    "regressao_4d": [
        "tests/test_4d1_linha_base_imutavel.py", "tests/test_4d2_integracao_operacional.py",
        "tests/test_wp_draft_staging.py", "tests/test_editorial_publish_gate.py",
        "tests/test_editorial_trace_release.py", "tests/test_editorial_broker_transport.py",
        "tests/test_fase4_bypass_parte1.py", "tests/test_fase4_bypass_parte2.py",
        "tests/test_fase4_bypass_parte3.py", "tests/test_fase4_bypass_parte4.py",
        "tests/test_wp_publish_no_bypass.py", "tests/test_editorial_trace_chain.py",
        "tests/test_editorial_versioning.py", "tests/test_editorial_versioning_integration.py",
        "tests/test_editorial_versioning_handoff_integration.py",
        "tests/test_editorial_versioning_pipeline_integration.py",
        "tests/test_editorial_versioning_store.py", "tests/test_editorial_wp_link_turso_local.py",
        "tests/test_4d5_integracao_completa.py",
    ],
}

def run(files):
    r = subprocess.run([PY] + ARGS + files, capture_output=True, text=True, timeout=300)
    tail = [l for l in (r.stdout + r.stderr).splitlines()
            if any(k in l for k in ("passed", "failed", "skipped", "error", "subtest"))]
    return r.returncode, tail[-1] if tail else "sem resumo"

for name, files in BLOCOS.items():
    code, summary = run(files)
    print(f"{name:20} exit={code}  {summary}")

# Repetições do bloco crítico combinado (identidade + broker + transporte)
critico = BLOCOS["identidade_5_4"] + BLOCOS["broker"] + BLOCOS["transporte"]
print("\nREPETICOES (bloco critico):")
for i in range(3):
    code, summary = run(critico)
    print(f"  run {i+1}: exit={code}  {summary}")
