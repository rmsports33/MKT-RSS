"""Adapta testes de identidade pré-existentes ao contrato 5.4."""
import io

# test_4d2: teste de identidade ausente passa a usar autenticador ausente real
p = 'tests/test_4d2_integracao_operacional.py'
c = io.open(p, encoding='utf-8').read()
c = c.replace(
    'def test_4d2_identidade_nao_autenticada_nao_aceita(tmp_path, mock_transport_env):\n'
    '    """Sem operator_identity, a escrita não pode ser aprovada."""',
    'def test_4d2_identidade_nao_autenticada_nao_aceita(tmp_path, mock_transport_env):\n'
    '    """Sem autenticador configurado, publish é bloqueado (5.4)."""')
c = c.replace(
    '            operator_identity=None,\n        )\n'
    '    assert resultado["erro"] == "fluxo editorial bloqueado"\n'
    '    assert "identidade_operador_nao_autenticada" in resultado["reason"]',
    '            operator_authenticator=DenyAllAuthenticator(),\n        )\n'
    '    assert resultado["erro"] == "fluxo editorial bloqueado"\n'
    '    assert "IDENTITY_AUTHENTICATOR_MISSING" in resultado["reason"]')
# import local
c = c.replace(
    'import pytest\n',
    'import pytest\n\n'
    'from mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator\n',
    1)
io.open(p, 'w', encoding='utf-8').write(c)

# test_4d5: remover identidade declarada do teste de aprovação
p = 'tests/test_4d5_integracao_completa.py'
c = io.open(p, encoding='utf-8').read()
c = c.replace(
    '                operator_identity={"operator_id": 1, "operator_name": "Test Operator"},\n',
    '')
c = c.replace(
    'def test_identidade_operador_ausente_bloqueia(db_path, versao_v1_aprovada, markdown_v1):\n'
    '    """4D.5.3: Transporte deve bloquear quando operator_identity não é fornecida (para publish)."""',
    'def test_identidade_operador_ausente_bloqueia(db_path, versao_v1_aprovada, markdown_v1):\n'
    '    """4D.5.3: publish bloqueia quando não há autenticador (5.4)."""')
c = c.replace(
    '                operator_identity=None,  # AUSENTE - deve bloquear\n',
    '                operator_authenticator=DenyAllAuthenticator(),  # AUSENTE\n')
c = c.replace(
    'assert "identidade_operador_nao_autenticada" in str(resultado.get("reason", ""))',
    'assert "IDENTITY_AUTHENTICATOR_MISSING" in str(resultado.get("reason", ""))')
c = c.replace(
    'def test_identidade_operador_incompleta_bloqueia(db_path, versao_v1_aprovada, markdown_v1):\n'
    '    """4D.5.4: Transporte deve bloquear quando operator_identity está incompleta."""',
    'def test_identidade_operador_incompleta_bloqueia(db_path, versao_v1_aprovada, markdown_v1):\n'
    '    """4D.5.4: identidade declarada pelo chamador nunca é autenticada."""')
c = c.replace(
    '                operator_identity={"operator_id": 1},  # INCOMPLETA (sem operator_name)\n',
    '                operator_identity={"operator_id": 1},  # DECLARADA, não autenticada\n')
c = c.replace(
    'assert "identidade_operador_incompleta" in str(resultado.get("reason", ""))',
    'assert "IDENTITY_DECLARED_NOT_AUTHENTICATED" in str(resultado.get("reason", ""))')
if 'DenyAllAuthenticator' not in c.split('\n\n', 1)[0]:
    c = c.replace('import pytest\n', 'import pytest\n\nfrom mkt_flow_p0.editorial_identity_provider import DenyAllAuthenticator\n', 1)
io.open(p, 'w', encoding='utf-8').write(c)
print('done')
