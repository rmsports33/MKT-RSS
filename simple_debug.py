import uuid
import tempfile
from pathlib import Path

# Setup
tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
db_path = str(Path(tmp_path) / 'test.db')

# Setup DB
from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema, inicializar_esquema_wp_link, 
    criar_versao_persistida, registrar_vinculo_wp_versao
)
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as init_approval_schema,
    registrar_decisao, DECISION_APPROVED
)
from mkt_flow_p0.editorial_versioning import gerar_run_id
from mkt_flow_p0.editorial_versioning_store import (
    buscar_vinculo_wp_por_post
)

inicializar_esquema(db_path)
inicializar_esquema_wp_link(db_path)
init_approval_schema(db_path)

versao = criar_versao_persistida(
    article_id='art_v5',
    content_markdown='# Título\n\nConteúdo original.',
    run_id=str(uuid.uuid4()),
    db_path=db_path,
    metadata={},
)

print(f'versao["version_sha256"] = {versao["version_sha256"]}')
print(f'versao["content_sha256"] = {versao["content_sha256"]}')
print(f'versao["version_number"] = {versao["version_number"]}')
print(f'versao["version_id"] = {versao["version_id"]}')

registrar_vinculo_wp_versao(
    db_path,
    article_id=versao['article_id'],
    version_id=versao['version_id'],
    version_sha256=versao['version_sha256'],
    post_id=5000,
    wp_status='publish',
    operator_id='operador_01',
    operator_name='Reinaldo Mendes',
)

v = buscar_vinculo_wp_por_post(db_path, 5000)
print(f"vinculo['version_sha256'] = {v['version_sha256']}")
print(f"versao['version_sha256'] = {versao['version_sha256']}")
print(f"Match: {v['version_sha256'] == versao['version_sha256']}")

# Create package matching what _criar_pacote does
pacote = {
    'stage': 'publish',
    'payload': {
        'wordpress': {
            'post_id': 5000,
            'title': 'Título',
            'content': '<p>Conteúdo</p>',
            'slug': 'titulo',
            'featured_media': 1,
            'categories': [10],
        },
        'content': '<p>Conteúdo</p>',
        'article_id': versao['article_id'],
        'version_id': versao['version_id'],
        'version_sha256': versao['version_sha256'],
        'content_sha256': versao['content_sha256'],
        'version_number': versao['version_number'],
        'substantive_review': {'article_format': 'noticia'},
    },
    'trace_run_id': str(uuid.uuid4()),
}

print(f"pacote['payload']['version_sha256'] = {pacote['payload']['version_sha256']}")
print(f"versao['version_sha256'] = {versao['version_sha256']}")
print(f"Match: {pacote['payload']['version_sha256'] == versao['version_sha256']}")