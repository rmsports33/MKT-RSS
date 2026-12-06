import uuid
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

from mkt_flow_p0.editorial_versioning_store import (
    inicializar_esquema, inicializar_esquema_wp_link,
    criar_versao_persistida, registrar_vinculo_wp_versao,
    buscar_vinculo_wp_por_post
)
from mkt_flow_p0.editorial_approval_store import (
    inicializar_esquema as init_approval_schema,
    registrar_decisao, DECISION_APPROVED
)
from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao
from mkt_flow_p0.editorial_transport import publish_package
from mkt_flow_p0.editorial_transport import criar_versao_persistida as _, crear_versao_persistida2

# Setup
tmp_path = Path(tempfile.mkdtemp(prefix='test_debug2_'))
db_path = str(tmp_path / 'test.db')

inicializar_esquema(db_path)
inicializar_esquema_wp_link(db_path)
init_approval_schema(db_path)

versao = crear_versao_persistida(
    article_id='art_v5',
    content_markdown='# Título\n\nConteúdo original.',
    run_id=str(uuid.uuid4()),
    db_path=db_path,
    metadata={},
)

print(f"versao: {versao}")
print(f"versao['version_id'] = {versao['version_id']}")
print(f"versao['version_sha256'] = {versao['version_sha256']}")
print(f"versao['content_sha256'] = {versao['content_sha256']}")
print(f"versao['version_number'] = {versao['version_number']}")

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

# Check link
from mkt_flow_p0.editorial_versioning_store import buscar_vinculo_wp_por_post
v = buscar_vinculo_wp_por_post(db_path, 5000)
print(f"vinculo: {v}")
print(f"v['version_sha256'] = {v['version_sha256']}")
print(f"versao['version_sha256'] = {versao['version_sha256']}")
print(f"Match: {v['version_sha256'] == versao['version_sha256']}")

# Create pacote like _criar_pacote does
from mkt_flow_p0.editorial_wp_normalize import converter_markdown_para_html_comparacao

html = converter_markdown_para_html_comparacao("# Título\n\nConteúdo original.")
print(f"\nhtml = {html}")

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

print(f"\npacote['payload']['version_sha256'] = {pacote['payload']['version_sha256']}")
print(f"versao['version_sha256'] = {versao['version_sha256']}")
print(f"Match: {pacote['payload']['version_sha256'] == versao['version_sha256']}")

# Try publish_package
resultado = publish_package(
    pacote,
    core_root='/tmp/fake-core',
    wp_url='https://conexotech.com.br',
    wp_user='user',
    wp_password='pass',
    actor_id=3,
    intent='publish',
    db_path=db_path,
    operator_identity={'operator_id': 'operador_01', 'operator_name': 'Reinaldo Mendes'},
)

print(f"\nResultado: {resultado}")
print(f"resultado.get('erro') = {resultado.get('erro')}")
print(f"resultado.get('acao') = {resultado.get('acao')}")