import ast
from collections import Counter

with open('tests/test_editorial_wp_link_turso_local.py.bak', 'rb') as f:
    raw = f.read()

# Fix the corruption virtually (in memory only - no file write)
fixed = raw.replace(b'\xef\xbf\xbd', b'256')  # replace replacement char; inspect context first

# Show context around corruption
idx = raw.find(b'\xef\xbf\xbd')
print(f"Corruption byte offset: {idx}")
print(f"Context: {raw[idx-40:idx+40]}")
print()

# Try different fixes
for replacement in [b'256', b'256"', b'256"', b'256', b'256", "content_sha256"']:
    candidate = raw.replace(b'\xef\xbf\xbd', replacement)
    try:
        text = candidate.decode('utf-8')
        tree = ast.parse(text)
        classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        tests = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
        print(f"Replacement {replacement!r}: AST OK")
        print(f"  Classes ({len(classes)}): {Counter(classes)}")
        print(f"  Tests ({len(tests)}):")
        for t in tests:
            print(f"    {t}")
        break
    except SyntaxError as e:
        print(f"Replacement {replacement!r}: FAIL line {e.lineno}: {e.msg}")
