import uuid
import tempfile
from pathlib import Path

# Setup
tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
db_path = str(Path(tempfile.mkdtemp(prefix='test_')) / 'test.db')

# Setup DB
from mkt_flow_p0.editorial_versioning_store import inicializar_esquema, inicializar_esquema_wp_link, criar_versao_persistida, registrar_vinculo_wp_versao
from mkt_flow_p0.editorial_approval_store import inicializar_esquema as init_approval_schema, registrar_decisao, DECISION_APPROVED
from mkt_flow_p0.editorial_versioning import gerar_run_id
from mkt_flow_p0.editorial_versioning_store import registrar_vinculo_wp_versao, buscar_vinculo_wp_por_post

# Setup DB
tmp_path = tempfile.mkdtemp(prefix='test_')
db_path = str(Path(tmp_path) / 'test.db')

from mkt_flow_p0.editorial_versioning_store import inicializar_esquema, inicializar_esquema_wp_link
from mkt_flow_p0.editorial_approval_store import inicializar_esquema as init_approval_schema
from mkt_flow_p0.editorial_versioning import gerar_run_id
from mkt_flow_p0.editorial_versioning_store import criar_versao_persistida, registrar_vinculo_wp_versao
from mkt_flow_p0.editorial_approval_store import registrar_decisao, DECISION_APPROVED

import uuid
import tempfile
from pathlib import Path

tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
db_path = str(Path(tmp_path) / 'test.db')

from mkt_flow_p0.editorial_versioning_store import inicializar_esquema, inicializar_esquema_wp_link
from mkt_flow_p0.editorial_approval_store import inicializar_esquema as init_approval_schema
from mkt_flow_p0.editorial_versioning import gerar_run_id
from mkt_flow_p0.editorial_versioning_store import criar_versao_persistida, registrar_vinculo_wp_versao
from mkt_flow_p0.editorial_approval_store import registrar_decisao, DECISION_APPROVED

import uuid
import tempfile
from pathlib import Path

tmp_path = Path(tempfile.mkdtemp(prefix='test_'))
db_path = str(Path(tmp_path) / 'test.db')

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

print(f'Versão criada: {versao["version_id"]}')

# Register link
from mkt_flow_p0.editorial_versioning_store import registrar_vinculo_wp_versao

registrar_vinculo_wp_versao(
    db_path,
    article_id='art_v5',
    version_id=versao['version_id'],
    version_sha256=versao['version_sha256'],
    post_id=5000,
    wp_status='publish',
    operator_id='operador_01',
    operator_name='Reinaldo Mendes',
)

# Check the link
from mkt_flow_p0.editorial_versioning_store import buscar_vinculo_wp_por_post
vinculo = buscar_vinculo_wp_por_post(db_path, 5000)
print(f'Vínculo: {vinculo}')