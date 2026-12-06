with open('tests/test_editorial_wp_link_turso_local.py', 'rb') as f:
    content = f.read()

# Fix 1: line 140 - extra quote after version_sha256
content = content.replace(
    b'"parent_version_sha256", "version_sha256"", "content_sha256"',
    b'"parent_version_sha256", "version_sha256", "content_sha256"'
)

# Fix 2: line 2650 - version_sha256" -> version_sha256"
content = content.replace(
    b'"parent_version_sha256", "version_sha256',
    b'"parent_version_sha256", "version_sha256"'
)

with open('tests/test_editorial_wp_link_turso_local.py', 'wb') as f:
    f.write(content)

print('Fixed all corruptions')
