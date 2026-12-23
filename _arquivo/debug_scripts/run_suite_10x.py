import subprocess

for i in range(5):
    result = subprocess.run(['python', '-m', 'pytest', 'tests/test_editorial_versioning_pipeline_integration.py', '-v', '--tb=short'], capture_output=True, text=True, cwd='C:\\Users\\LIVE2PC\\Documents\\GitHub\\MKT-RSS')
    status = "PASS" if result.returncode == 0 else "FAIL"
    print(f"Run {i+1}: {status}")
    if result.returncode != 0:
        # Find the failure
        for line in result.stdout.split('\n'):
            if 'FAILED' in line or 'FAILURES' in line or 'AssertionError' in line:
                print(f"  {line.strip()}")
        for line in result.stderr.split('\n'):
            if 'FAILED' in line or 'FAILURES' in line or 'AssertionError' in line:
                print(f"  {line.strip()}")
