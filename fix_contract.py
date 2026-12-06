import re
path = 'tests/test_editorial_wp_link_turso_local.py'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read()

# Helper: add a wrapper that adapts success checks
helper = '''

def _sucesso(resultado):
    """True se a operação retornou um registro persistido (sem 'erro')."""
    return isinstance(resultado, dict) and "erro" not in resultado and any(
        k in resultado for k in ("link_id", "event_id", "version_id")
    )
'''
c = c.replace('\n\ndef _novo_artigo_id', helper + '\n\ndef _novo_artigo_id')

# Replace success assertions for vínculo/registro
c = c.replace('assert resultado.get("ok") is True', 'assert _sucesso(resultado)')

# Replace failure assertions for vínculo duplicado/mesmo post
c = c.replace('assert resultado.get("ok") is False', 'assert not _sucesso(resultado)')
c = c.replace('assert not resultado.get("ok", True)', 'assert not _sucesso(resultado)')

# Fix atualizar baseline calls: remove operator_id/operator_name (not in signature)
c = c.replace(',\n            operator_id="1", operator_name="Test")', ')')
c = c.replace(',\n            operator_id="1", operator_name="Test")', ')')
c = c.replace(', operator_id="1", operator_name="Test")', ')')
c = c.replace(', operator_id="1", operator_name="Op1")', ')')
c = c.replace(', operator_id="2", operator_name="Op2")', ')')

# Fix hash params: use 64-char hashes instead of uuid4().hex (32 chars)
c = c.replace('_uuid.uuid4().hex', '_sha256(str(_uuid.uuid4()))')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)

print('Done')
