"""Verificador da auditoria do plugin conexo-audit (scripts/verificar_auditoria_sessao.py)."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import verificar_auditoria_sessao as va  # noqa: E402


def _registro_base(seq, prev_chain, **dados):
    base = {
        "schema": va.SCHEMA,
        "ts": f"2026-12-15T10:00:{seq:02d}Z",
        "seq": seq,
        "prev_chain": prev_chain,
        "session_id": "ses_teste",
        "kind": "tool",
        "data": dados,
    }
    base["chain"] = va.chain_hash(base)
    return base


def escrever_cadeia(diretorio: Path, registros: list[dict]) -> Path:
    arquivo = diretorio / "ses_teste-20261215.jsonl"
    prev = va.GENESIS
    linhas = []
    for seq, dados in enumerate(registros, 1):
        rec = _registro_base(seq, prev, **dados)
        prev = rec["chain"]
        linhas.append(va.canonical(rec))
    arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arquivo


class TestVerificarAuditoria(unittest.TestCase):
    def test_cadeia_valida_retorna_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            escrever_cadeia(Path(tmp), [
                {"tool": "wordpress_create_post", "category": "wp_write", "package_markers": [
                    {"confere": True, "erro": None}]},
                {"tool": "bash", "category": "shell", "package_markers": [
                    {"confere": False, "erro": None}, {"confere": False, "erro": "manifesto_invalido"}]},
            ])
            saida = io.StringIO()
            with redirect_stdout(saida):
                codigo = va.main(["--dir", tmp, "--json"])
            relatorio = json.loads(saida.getvalue())
        self.assertEqual(codigo, 0)
        self.assertTrue(relatorio["ok"])
        self.assertEqual(relatorio["registros"], 2)
        self.assertEqual(relatorio["resumo"]["categorias"], {"wp_write": 1, "shell": 1})
        self.assertEqual(relatorio["resumo"]["marcas_cxeg"],
                         {"conferem": 1, "divergentes": 1, "invalidas": 1})

    def test_adulteracao_quebra_cadeia(self):
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = escrever_cadeia(Path(tmp), [{"tool": "a"}, {"tool": "b"}])
            linhas = arquivo.read_text(encoding="utf-8").splitlines()
            rec = json.loads(linhas[0])
            rec["data"]["tool"] = "adulterado"
            linhas[0] = json.dumps(rec, ensure_ascii=False)
            arquivo.write_text("\n".join(linhas) + "\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                codigo = va.main(["--dir", tmp, "--quiet"])
        self.assertEqual(codigo, 1)

    def test_linha_invalida_falha_sem_excecao(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "x.jsonl").write_text("{nao é json}\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                codigo = va.main(["--dir", tmp, "--quiet"])
        self.assertEqual(codigo, 1)

    def test_diretorio_ausente_retorna_dois(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo = va.main(["--dir", str(Path(tmp) / "nao-existe"), "--quiet"])
        self.assertEqual(codigo, 2)

    def test_filtro_por_sessao(self):
        with tempfile.TemporaryDirectory() as tmp:
            escrever_cadeia(Path(tmp), [{"tool": "a"}])
            (Path(tmp) / "outra-20261215.jsonl").write_text("lixo\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                codigo = va.main(["--dir", tmp, "--session", "ses_teste", "--quiet"])
        self.assertEqual(codigo, 0)


if __name__ == "__main__":
    unittest.main()
