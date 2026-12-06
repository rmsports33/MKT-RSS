import tempfile, os
from mkt_flow_p0.editorial_versioning import (
    criar_primeira_versao, criar_proxima_versao, aprovar_editorial
)
from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema, criar_versao_persistida
)

with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
    path = f.name

inicializar_esquema(path)

# Criar versão pai
markdown_v1 = "# Artigo Teste\n\nConteúdo da primeira versão do artigo."
markdown_v2 = "# Artigo Teste\n\nConteúdo da segunda versão do artigo, atualizado."
run_id_v1 = "11111111-2222-3333-4444-555555555555"
run_id_v2 = "22222222-3333-4444-5555-666666666666"
artigo_id = "rss_test_article_123"

versao_nao_aprovada = criar_primeira_versao(
    article_id=artigo_id,
    content_markdown=markdown_v1,
    run_id=run_id_v1,
)

persistida = criar_versao_persistida(
    article_id=versao_nao_aprovada["article_id"],
    content_markdown=versao_nao_aprovada["content"],
    run_id=versao_nao_aprovada["run_id"],
    db_path=path,
)

print("Persisted parent:")
print(f"  version_id: {persistida['version_id']}")
print(f"  version_sha256: {persistida['version_sha256']}")
print(f"  version_number: {persistida['version_number']}")

# Aprovar
# Registrar aprovação (simulado)

# Add content to persisted parent for hash calculation
persistida_com_content = dict(persistida)
persistida_com_content["content"] = versao_nao_aprovada["content"]

# Criar filha
versao_filha = criar_proxima_versao(
    parent_version=persistida_com_content,
    content_markdown=markdown_v2,
    run_id=run_id_v2,
)

print("\nDaughter version (from criar_proxima_versao):")
print(f"  version_id: {versao_filha['version_id']}")
print(f"  version_sha256: {versao_filha['version_sha256']}")
print(f"  version_number: {versao_filha['version_number']}")
print(f"  parent_version_id: {versao_filha['parent_version_id']}")
print(f"  parent_version_sha256: {versao_filha['parent_version_sha256']}")

# Add content to persisted parent for hash calculation
persistida_com_content = dict(persistida)
persistida_com_content["content"] = versao_nao_aprovada["content"]

# Criar filha
versao_filha = criar_proxima_versao(
    parent_version=persistida_com_content,
    content_markdown=markdown_v2,
    run_id=run_id_v2,
)

print("\nDaughter version (from criar_proxima_versao):")
print(f"  version_id: {versao_filha['version_id']}")
print(f"  version_sha256: {versao_filha['version_sha256']}")
print(f"  version_number: {versao_filha['version_number']}")
print(f"  parent_version_id: {versao_filha['parent_version_id']}")
print(f"  parent_version_sha256: {versao_filha['parent_version_sha256']}")

# Try to persist daughter
try:
    filha_persistida = criar_versao_persistida(
        article_id=versao_filha["article_id"],
        content_markdown=versao_filha["content"],
        run_id=versao_filha["run_id"],
        db_path=path,
        parent_version_id=versao_filha["parent_version_id"],
        parent_version_sha256=versao_filha["parent_version_sha256"],
        version_id=versao_filha["version_id"],
        version_sha256=versao_filha["version_sha256"],
    )
    print("\nDaughter persisted successfully!")
    print(f"  version_id: {filha_persistida['version_id']}")
    print(f"  version_sha256: {filha_persistida['version_sha256']}")
    print(f"  version_number: {filha_persistida['version_number']}")
except Exception as e:
    print(f"\nError persisting daughter: {e}")

os.unlink(path)
