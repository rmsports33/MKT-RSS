import subprocess

# Run the full suite that was mentioned to have the failure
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
    '--import-mode=append', '-v', '--tb=short']

for i in range(3):
    result = subprocess.run(cmd, capture_output=True, text=True, cwd='C:\\Users\\LIVE2PC\\Documents\\GitHub\\MKT-RSS', timeout=300)
    status = "PASS" if result.returncode == 0 else "FAIL"
    print(f"Run {i+1}: {status}")
    if result.returncode != 0:
        for line in result.stdout.split('\n'):
            if 'FAILED' in line or 'test_conteudo_adulterado_rejeitado' in line:
                print(f"  {line.strip()}")
