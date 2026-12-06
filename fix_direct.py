with open('tests/test_editorial_wp_link_turso_local.py', 'rb') as f:
    lines = f.read().splitlines()

# Find and fix line 2650 (0-indexed: 2649)
for i, line in enumerate(lines):
    if b'"parent_version_sha256", "version_sha256"\\]\\}' in line:
        # Replace the line with the fixed version
        lines[i] = line.replace(b'\\]\\}', b']}')
        print(f'Fixed line {i+1}')
        break

# Write back
with open('tests/test_editorial_wp_link_turso_local.py', 'wb') as f:
    f.write(b'\n'.join(lines))

print('Fixed')
