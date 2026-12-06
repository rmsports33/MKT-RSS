"""Ajustes mecânicos nos testes existentes após o contrato 5.4.

Remove identidade declarada (não autenticada) de chamadas publish.
Backups .bak_fase54 já foram criados antes desta execução.
"""
edits = {
    'tests/test_4d2_integracao_operacional.py': [
        ('            operator_identity={"operator_id": "operador_01", "operator_name": "Reinaldo Mendes"},\n', ''),
    ],
    'tests/test_4d5_integracao_completa.py': [
        ('                operator_identity={"operator_id": 1, "operator_name": "Test"},\n', ''),
    ],
}

for path, replacements in edits.items():
    with open(path, 'r', encoding='utf-8') as fh:
        content = fh.read()
    for old, new in replacements:
        count = content.count(old)
        print(f'{path}: {count} ocorrencia(s) removida(s)')
        content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(content)
