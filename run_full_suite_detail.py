import subprocess

cmd = ['python', '-m', 'pytest', 
    'tests/test_4d1_linha_base_imutavel.py',
    'tests/test_4d2_integracao_operacional.py',
    'tests/test_wp_draft_staging.py',
    'tests/test_editorial_publish_gate.py',
    'tests/test_editorial_trace_release.py',
    'tests/test_editorial_broker_transport.py',
    'tests/test_fase4_bypass_parte1.py',
    'tests/test_fase4_bypass_parte2.py',
    'tests/test_fase4_bypass_parte3.py',
    'tests/test_fase4_bypass_parte4.py',
    'tests/test_wp_publish_no_bypass.py',
    'tests/test_editorial_trace_chain.py',
    'tests/test_editorial_versioning.py',
    'tests/test_editorial_versioning_integration.py',
    'tests/test_editorial_versioning_handoff_integration.py',
    'tests/test_editorial_versioning_pipeline_integration.py',
    'tests/test_editorial_versioning_store.py',
    'tests/test_editorial_wp_link_turso_local.py',
    'tests/test_4d5_integracao_completa.py',
    '--import-mode=append', '-v', '--tb=long']

result = subprocess.run(cmd, capture_output=True, text=True, cwd='C:\\Users\\LIVE2PC\\Documents\\GitHub\\MKT-RSS', timeout=300)
print(f"Return code: {result.returncode}")
print("=== STDOUT (last 100 lines) ===")
for line in result.stdout.split('\n')[-100:]:
    print(line)
print("=== STDERR (last 50 lines) ===")
for line in result.stderr.split('\n')[-50:]:
    print(line)
