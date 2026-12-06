path = 'tests/test_editorial_wp_link_turso_local.py'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read()

# Helper: schema success (has ok:True) vs record success
c = c.replace(
    'def _sucesso(resultado):\n    """True se a operação retornou um registro persistido (sem \'erro\')."""\n    return isinstance(resultado, dict) and "erro" not in resultado and any(\n        k in resultado for k in ("link_id", "event_id", "version_id")\n    )',
    'def _sucesso(resultado):\n    """True se a operação retornou um registro persistido ou ok=True."""\n    return isinstance(resultado, dict) and "erro" not in resultado and (\n        resultado.get("ok") is True or any(\n            k in resultado for k in ("link_id", "event_id", "version_id")\n        )\n    )'
)

# Fix schema tests - use ok directly
c = c.replace('assert _sucesso(resultado)\n\n    def test_inicializar_esquema_wp_link', 'assert resultado.get("ok") is True\n\n    def test_inicializar_esquema_wp_link')
c = c.replace('assert _sucesso(resultado)\n\n\nclass TestChavesEstrangeirasEIndices', 'assert resultado.get("ok") is True\n\n\nclass TestChavesEstrangeirasEIndices')

# Fix duplicate test (cenário 6) - use pytest.raises
c = c.replace(
    '''        registrar_vinculo_wp_versao_turso(**kwargs)
        resultado = registrar_vinculo_wp_versao_turso(**kwargs)
        assert not _sucesso(resultado)''',
    '''        registrar_vinculo_wp_versao_turso(**kwargs)
        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(**kwargs)'''
)

# Fix mesmo_post_diferente_versao test (cenário 10) - use pytest.raises cenario 10 first
c = c.replace(
    '''        resultado = registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v2["version_id"],
            version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft")
        assert not _sucesso(resultado)''',
    '''        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(
                article_id=artigo_id, version_id=v2["version_id"],
                version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft")'''
)

# Fix cenario 10 repeated in TestMultiplasVersoesMesmoPost
c = c.replace(
    '''        assert not registrar_vinculo_wp_versao_turso(
            article_id=artigo_id, version_id=v2["version_id"],
            version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft"
        ).get("ok", True)''',
    '''        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(
                article_id=artigo_id, version_id=v2["version_id"],
                version_sha256=v2["version_sha256"], post_id=post_id, wp_status="draft")'''
)

# Fix baseline tests - atualizar returns None on success, raises ValueError on failure
c = c.replace(
    '''        resultado = atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())))
        assert _sucesso(resultado)''',
    '''        atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())))
        vinculo = buscar_vinculo_wp_por_post_turso(post_id)
        assert vinculo["wp_content_sha256"] is not None'''
)

c = c.replace(
    '''        resultado = atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())))
        assert not _sucesso(resultado)
        assert "BASELINE_JA_ESTABELECIDA" in str(resultado.get("erro", ""))''',
    '''        with pytest.raises(ValueError, match="BASELINE_JA_ESTABELECIDA"):
            atualizar_wp_content_sha256_vinculo_turso(
                post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())))'''
)

# Fix concorrencia test - remove operator args and use raises
c = c.replace(
    '''        r1 = atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())),
            operator_id="1", operator_name="Op1")
        r2 = atualizar_wp_content_sha256_vinculo_turso(
            post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())),
            operator_id="2", operator_name="Op2")
        assert sum(1 for r in (r1, r2) if r.get("ok")) == 1''',
    '''        sucessos = 0
        for _ in range(2):
            try:
                atualizar_wp_content_sha256_vinculo_turso(
                    post_id=post_id, wp_content_sha256=_sha256(str(_uuid.uuid4())))
                sucessos += 1
            except ValueError:
                pass
        assert sucessos == 1'''
)

# Fix rollback tests - use pytest.raises
c = c.replace(
    '''        resultado = registrar_vinculo_wp_versao_turso(
            article_id="", version_id=_sha256(str(_uuid.uuid4())),
            version_sha256=_sha256(str(_uuid.uuid4())), post_id=123, wp_status="draft")
        assert not _sucesso(resultado)''',
    '''        with pytest.raises(ValueError):
            registrar_vinculo_wp_versao_turso(
                article_id="", version_id=_sha256(str(_uuid.uuid4())),
                version_sha256=_sha256(str(_uuid.uuid4())), post_id=123, wp_status="draft")'''
)

c = c.replace(
    '''        resultado = registrar_evento_readback_turso(
            post_id=999999, article_id="", version_id=_sha256(str(_uuid.uuid4())),
            version_sha256=_sha256(str(_uuid.uuid4())), content_sha256=_sha256(str(_uuid.uuid4())),
            wp_content_sha256=_sha256(str(_uuid.uuid4())), hash_match=True, wp_status="draft",
            operator_id="1", operator_name="Test")
        assert not _sucesso(resultado)''',
    '''        with pytest.raises(ValueError):
            registrar_evento_readback_turso(
                post_id=999999, article_id="", version_id=_sha256(str(_uuid.uuid4())),
                version_sha256=_sha256(str(_uuid.uuid4())), content_sha256=_sha256(str(_uuid.uuid4())),
                wp_content_sha256=_sha256(str(_uuid.uuid4())), hash_match=True, wp_status="draft",
                operator_id="1", operator_name="Test")'''
)

# Fix compat test
c = c.replace('assert vinculo.get("ok") is True', 'assert _sucesso(vinculo)')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)

print('Done')
