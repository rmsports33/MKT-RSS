"""Validação Fase 6: execução individual, lote, repetições e ordem."""
import subprocess
import sys

PYTHON = sys.executable
TEST_FILE = 'tests/test_editorial_wp_link_turso_local.py'

def run(cmd):
    r = subprocess.run([PYTHON, '-m', 'pytest'] + cmd,
                       capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout, r.stderr

# 1. Collect
code, out, err = run([TEST_FILE, '--collect-only', '-q'])
print(f"COLLECT: exit={code}, tests={sum(1 for l in out.splitlines() if '::test_' in l)}")

# 2. Execução individual de cada cenário
code, out, err = run([TEST_FILE, '--collect-only', '-q'])
tests = [l.strip() for l in out.splitlines() if '::test_' in l]
print(f"\nINDIVIDUAL ({len(tests)} cenários):")
ok = 0
for t in tests:
    code, out, err = run([t, '-q'])
    status = 'PASS' if code == 0 else 'FAIL'
    ok += code == 0
    print(f"  {status}: {t.split('::')[-1]}")
print(f"  Total individual: {ok}/{len(tests)} PASS")

# 3. Execução conjunta (3 repetições para estabilidade)
print("\nBATCH (3 repetições):")
for i in range(3):
    code, out, err = run([TEST_FILE, '-q'])
    summary = [l for l in out.splitlines() if 'passed' in l or 'failed' in l]
    print(f"  Run {i+1}: exit={code}, {summary[-1] if summary else 'no summary'}")

# 4. Ordem invertida (-p no:randomly não aplicável; usar --ignore-order via -k)
# Testar com ordem reversa usando --collect-only + execução explícita
print("\nORDEM REVERSA:")
code, out, err = run([TEST_FILE, '--collect-only', '-q'])
tests = [l.strip() for l in out.splitlines() if '::test_' in l]
code, out, err = run(list(reversed(tests)) + ['-q'])
summary = [l for l in out.splitlines() if 'passed' in l or 'failed' in l]
print(f"  exit={code}, {summary[-1] if summary else 'no summary'}")
