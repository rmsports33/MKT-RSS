with open('tests/test_editorial_wp_link_turso_local.py', 'rb') as f:
    content = f.read()

# Fix line 2650 - missing closing brackets for the dict and list
# The issue is the string ends with "version_sha256" but needs closing brackets
content = content.replace(
    b'                              "parent_version_sha256", "version_sha256"\n',
    b'                              "parent_version_sha256", "version_sha256"}]}\n'
)

with open('tests/test_editorial_wp_link_turso_local.py', 'wb') as f:
    f.write(content)

print('Fixed line 2650')
