import ast
import sys

for path in [
    'tests/test_editorial_wp_link_turso_local.py',
    'tests/test_editorial_wp_link_turso_local.py.bak',
]:
    print(f"\n{'='*60}\nFILE: {path}")
    with open(path, 'rb') as f:
        raw = f.read()
    print(f"Size: {len(raw)} bytes")
    print(f"Has replacement char: {b'\xef\xbf\xbd' in raw}")
    try:
        text = raw.decode('utf-8')
        print(f"UTF-8 decode: OK")
    except UnicodeDecodeError as e:
        print(f"UTF-8 decode: FAIL - {e}")
        text = raw.decode('utf-8', errors='replace')
    try:
        tree = ast.parse(text)
        print(f"AST parse: OK")
        classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        funcs = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        print(f"Classes ({len(classes)}): {classes}")
        print(f"Functions ({len(funcs)}):")
        from collections import Counter
        for name, count in Counter(funcs).items():
            if count > 1:
                print(f"  DUPLICATE: {name} x{count}")
            else:
                print(f"  {name}")
        # Test methods
        tests = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
        print(f"Test methods ({len(tests)}):")
        for t in tests:
            print(f"  {t}")
    except SyntaxError as e:
        print(f"AST parse: FAIL - line {e.lineno}: {e.msg}")
