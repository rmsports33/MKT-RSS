with open('tests/test_editorial_wp_link_turso_local.py', 'rb') as f:
    content = f.read()

# The issue is at line 2650 where we have a backslash that's being interpreted as line continuation
# We need to properly escape the backslash in the replacement
content = content.replace(
    b'                              "parent_version_sha256", "version_sha256"\\]}\\n',
    b'                              "parent_version_sha256", "version_sha256"}]}\n'
)

with open('tests/test_editorial_wp_link_turso_local.py', 'wb') as f:
    f.write(content)

print('Fixed line 2650')
