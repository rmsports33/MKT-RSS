with open('tests/test_editorial_wp_link_turso_local.py', 'rb') as f:
    content = f.read()

# The issue is the backslash before ]} is being interpreted as line continuation
# We need to use a raw string to properly escape it
old = b'                              "parent_version_sha256", "version_sha256"\\]}\\n'
new = b'                              "parent_version_sha256", "version_sha256"}]}\n'

content = content.replace(
    b'                              "parent_version_sha256", "version_sha256"\\]}\\n',
    b'                              "parent_version_sha256", "version_sha256"}]}\n'
)

with open('tests/test_editorial_wp_link_turso_local.py', 'wb') as f:
    f.write(content)

print('Fixed line 2650')
