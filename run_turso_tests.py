"""Script temporário para executar testes Turso lendo variáveis do .env.

Lê o arquivo .env local, define as variáveis de ambiente e executa os testes
da Etapa 2B. Não modifica arquivos existentes. Não imprime credenciais.
"""
import os
import sys
from pathlib import Path

env_path = Path(".env")
if env_path.exists():
    for linha in env_path.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        if "=" in linha:
            chave, valor = linha.split("=", 1)
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            if chave in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN", "CONEXO_TRACE_TURSO_ALLOWED_HOST"):
                os.environ[chave] = valor
                print(f"Variável {chave} carregada do .env")

from mkt_flow_p0.editorial_versioning_store import _turso_allowed
print(f"_turso_allowed(): {_turso_allowed()}")

if not _turso_allowed():
    print("ERRO: Turso não está configurado. Verifique o .env.")
    sys.exit(1)

import pytest
sys.exit(pytest.main(["tests/test_editorial_versioning_turso.py", "-v"]))
