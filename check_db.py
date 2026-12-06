from mkt_flow_p0.editorial_versioning_store import inicializar_esquema_wp_link, inicializar_esquema
import tempfile, os, sqlite3

with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
    path = f.name

inicializar_esquema(path)
inicializar_esquema_wp_link(path)

conn = sqlite3.connect(path)
cursor = conn.cursor()
cursor.execute('SELECT name FROM sqlite_master WHERE type="table"')
print(cursor.fetchall())
os.unlink(path)
