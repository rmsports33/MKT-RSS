with open('tests/test_editorial_wp_link_turso_local.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find and replace the fixture
old_fixture = '''    # Patch direto no objeto do módulo para garantir que os patches funcionem
    monkeypatch.setattr("mkt_flow_p0.editorial_versioning_store.turso_enabled", lambda: True)
    monkeypatch.setattr("mkt_flow_p0.editorial_versioning_store.turso_execute", lambda sql, args=(): transport.execute(sql, args))
    monkeypatch.setattr("mkt_flow_p0.editorial_versioning_store.turso_batch", lambda ops: transport.batch(ops))
    monkeypatch.setattr("mkt_flow_p0.editorial_versioning_store._ultima_versao_artigo_turso", lambda article_id: max(
        [v for v in transport.versoes.values() if v["article_id"] == article_id],
        key=lambda v: v["version_number"],
        default=None
    ))
    monkeypatch.setattr("mkt_flow_p0.editorial_versioning_store._buscar_versao_por_id_turso", lambda vid: transport.versoes.get(vid))

    def criar_versao(artigo_id: str, markdown: str, parent_id: str | None = None, parent_sha: str | None = None):
        v = _criar_versao_turso(artigo_id, markdown, parent_id, parent_sha)
        transport.versoes[v["version_id"]] = {
            "version_id": v["version_id"],
            "article_id": v["article_id"],
            "version_number": v["version_number"],
            "parent_version_id": v.get("parent_version_id"),
            "parent_version_sha256": v.get("parent_version_sha256"),
            "version_sha256": v["version_sha256"],
            "content_sha256": v["content_sha256"],
            "run_id": v["run_id"],
            "created_at": v["created_at"],
        }
        return v

    yield transport, criar_versao'''

new_fixture = '''    # Patch direto no objeto do módulo para garantir que os patches funcionem
    monkeypatch.setattr(evs_module, "turso_enabled", lambda: True)
    monkeypatch.setattr(evs_module, "turso_execute", lambda sql, args=(): transport.execute(sql, args))
    monkeypatch.setattr(evs_module, "turso_batch", lambda ops: transport.batch(ops))
    monkeypatch.setattr(evs_module, "_ultima_versao_artigo_turso", lambda article_id: max(
        [v for v in transport.versoes.values() if v["article_id"] == article_id],
        key=lambda v: v["version_number"],
        default=None
    ))
    monkeypatch.setattr(evs_module, "_buscar_versao_por_id_turso", lambda vid: transport.versoes.get(vid))

    def criar_versao(artigo_id: str, markdown: str, parent_id: str | None = None, parent_sha: str | None = None):
        v = _criar_versao_turso(artigo_id, markdown, parent_id, parent_sha)
        transport.versoes[v["version_id"]] = {
            "version_id": v["version_id"],
            "article_id": v["article_id"],
            "version_number": v["version_number"],
            "parent_version_id": v.get("parent_version_id"),
            "parent_version_sha256": v.get("parent_version_sha256"),
            "version_sha256": v["version_sha256"],
            "content_sha256": v["content_sha256"],
            "run_id": v["run_id"],
            "created_at": v["created_at"],
        }
        return v

    yield transport, criar_versao'''

content = content.replace(old_fixture, new_fixture)

with open('tests/test_editorial_wp_link_turso_local.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Done')
