import subprocess

for i in range(10):
    result = subprocess.run(['python', '-m', 'pytest', 'tests/test_editorial_versioning_pipeline_integration.py::test_conteudo_adulterado_rejeitado', '-v', '--tb=short'], capture_output=True, text=True, cwd='C:\\Users\\LIVE2PC\\Documents\\GitHub\\MKT-RSS')
    status = "PASS" if result.returncode == 0 else "FAIL"
    print(f"Run {i+1}: {status}")
    if result.returncode != 0:
        print(f"  stdout: {result.stdout[-200:] if result.stdout else 'empty'}")
        print(f"  stderr: {result.stderr[-200:] if result.stderr else 'empty'}")
