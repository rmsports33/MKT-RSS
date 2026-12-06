"""Transporte SQLite real em memória que implementa o contrato de `turso_execute`/`turso_batch`.

Usado exclusivamente em testes locais para validar a lógica de persistência de
`editorial_versioning_store` sem acessar Turso remoto. Simula apenas a fronteira
externa (HTTP), executando o SQL real contra um banco SQLite isolado.
"""
import sqlite3


class SQLiteTursoTransport:
    """Executa SQL contra SQLite em memória com o formato de resposta do Turso.

    Contrato:
      - execute(sql, args) -> {"cols":[...], "rows":[[...]], "affected":N} ou {"erro":...}
      - batch(operacoes)   -> {"resultados":[...], "total":N, "ok":True} ou {"erro":..., "indice":i}
    """

    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def close(self):
        self.conn.close()

    def create_schema(self, ddl_statements):
        """Cria tabelas/índices/triggers a partir de uma lista de DDL."""
        for ddl in ddl_statements:
            self.conn.execute(ddl)
        self.conn.commit()

    def execute(self, sql: str, args=()):
        try:
            cur = self.conn.execute(sql, tuple(args or ()))
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = [list(r) for r in cur.fetchall()]
            if not cur.description:
                self.conn.commit()
            return {
                "cols": cols,
                "rows": rows,
                "affected": cur.rowcount if cur.rowcount > 0 else 0,
            }
        except Exception as exc:  # noqa: BLE001 - fronteira simula erro do Turso
            return {"erro": f"SQLite SQL: {str(exc)[:150]}"}

    def batch(self, operacoes):
        """Executa operações em transação atômica (BEGIN/COMMIT/ROLLBACK)."""
        if not operacoes:
            return {"resultados": [], "total": 0, "ok": True}
        try:
            self.conn.execute("BEGIN")
            resultados = []
            for i, op in enumerate(operacoes or []):
                try:
                    cur = self.conn.execute(op.get("sql", ""), tuple(op.get("args") or ()))
                    resultados.append({"affected": cur.rowcount if cur.rowcount > 0 else 0})
                except Exception as exc:  # noqa: BLE001
                    self.conn.execute("ROLLBACK")
                    return {
                        "erro": f"SQLite SQL na op {i}: {str(exc)[:150]}",
                        "indice": i,
                        "ok": False,
                    }
            self.conn.execute("COMMIT")
            return {"resultados": resultados, "total": len(resultados), "ok": True}
        except Exception as exc:  # noqa: BLE001
            try:
                self.conn.execute("ROLLBACK")
            except Exception:  # noqa: BLE001
                pass
            return {"erro": f"SQLite batch: {str(exc)[:150]}", "indice": 0, "ok": False}
