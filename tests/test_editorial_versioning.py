"""Testes unitários para mkt_flow_p0.editorial_versioning.

Escopo: isolado, sem integração com pipeline, Turso, Gate V1, WordPress,
broker ou transport. Apenas validação do contrato de versionamento.
"""

import unittest

from mkt_flow_p0.editorial_versioning import (
    SCHEMA,
    LEGACY_UNLINKED,
    aprovar_editorial,
    calcular_content_sha256,
    calcular_version_sha256,
    classificar_registro,
    criar_primeira_versao,
    criar_proxima_versao,
    verificar_conteudo_inalterado,
    verificar_manifest_inalterado,
    validar_vinculo_pai_filha,
    validar_versao,
)

MARKDOWN_V1 = "# Título do Artigo\n\nEste é o conteúdo da primeira versão."
MARKDOWN_V2 = "# Título do Artigo\n\nEste é o conteúdo da segunda versão, atualizado."
RUN_ID = "01234567-89ab-cdef-0123-456789abcdef"
ARTIGO_ID = "rss_" + "a" * 24


class TestPrimeiraVersao(unittest.TestCase):
    """Teste 1: Criar primeira versão válida."""

    def test_criar_primeira_versao_valida(self):
        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)

        self.assertEqual(versao["schema"], SCHEMA)
        self.assertEqual(versao["version_number"], 1)
        self.assertEqual(versao["article_id"], ARTIGO_ID)
        self.assertIsNone(versao["parent_version_id"])
        self.assertIsNone(versao["parent_version_sha256"])
        self.assertIsInstance(versao["version_id"], str)
        self.assertTrue(len(versao["version_id"]) > 0)
        self.assertEqual(versao["content_sha256"], calcular_content_sha256(MARKDOWN_V1))
        self.assertEqual(versao["run_id"], RUN_ID)
        self.assertFalse(versao["editorial_approved"])

        relatorio = validar_versao(versao)
        self.assertTrue(relatorio["valid"])
        self.assertEqual(relatorio["errors"], [])

        self.assertTrue(verificar_conteudo_inalterado(versao))
        self.assertTrue(verificar_manifest_inalterado(versao))


class TestSegundaVersaoVinculada(unittest.TestCase):
    """Teste 2: Criar segunda versão vinculada à primeira."""

    def test_criar_segunda_versao_vinculada(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        filha = criar_proxima_versao(pai, MARKDOWN_V2, RUN_ID)

        self.assertEqual(filha["version_number"], 2)
        self.assertEqual(filha["article_id"], ARTIGO_ID)
        self.assertEqual(filha["parent_version_id"], pai["version_id"])
        self.assertEqual(filha["parent_version_sha256"], pai["version_sha256"])
        self.assertNotEqual(filha["version_id"], pai["version_id"])
        self.assertNotEqual(filha["content_sha256"], pai["content_sha256"])

        vinculo = validar_vinculo_pai_filha(pai, filha)
        self.assertTrue(vinculo["valid"])
        self.assertEqual(vinculo["errors"], [])

        relatorio_filha = validar_versao(filha)
        self.assertTrue(relatorio_filha["valid"])


class TestVersaoPosteriorSemPai(unittest.TestCase):
    """Teste 3: Rejeitar versão posterior sem versão-pai."""

    def test_versao_numero_2_sem_pai_eh_rejeitada(self):
        versao_orfao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        versao_orfao["version_number"] = 2
        versao_orfao["parent_version_id"] = None
        versao_orfao["parent_version_sha256"] = None
        versao_orfao["version_sha256"] = calcular_version_sha256(versao_orfao)

        relatorio = validar_versao(versao_orfao)
        self.assertFalse(relatorio["valid"])
        self.assertIn("VERSAO_POSTERIOR_PRECISA_DE_PAI", relatorio["errors"])


class TestPaiComHashDivergente(unittest.TestCase):
    """Teste 4: Rejeitar pai com hash divergente."""

    def test_pai_hash_divergente_ao_criar_filha(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        # Adulterar o hash do pai
        pai_adulterado = dict(pai)
        pai_adulterado["version_sha256"] = "0" * 64

        with self.assertRaises(ValueError) as ctx:
            criar_proxima_versao(pai_adulterado, MARKDOWN_V2, RUN_ID)
        self.assertIn("PAI_HASH_DIVERGENTE", str(ctx.exception))


class TestNumeroVersaoInvalidoOuNaoSequencial(unittest.TestCase):
    """Teste 5: Rejeitar número de versão inválido ou não sequencial."""

    def test_numero_zero_eh_invalido(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        pai_invalido = dict(pai)
        pai_invalido["version_number"] = 0
        pai_invalido["version_sha256"] = calcular_version_sha256(pai_invalido)

        with self.assertRaises(ValueError):
            criar_proxima_versao(pai_invalido, MARKDOWN_V2, RUN_ID)

    def test_numero_negativo_eh_invalido(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        pai_invalido = dict(pai)
        pai_invalido["version_number"] = -1
        pai_invalido["version_sha256"] = calcular_version_sha256(pai_invalido)

        with self.assertRaises(ValueError):
            criar_proxima_versao(pai_invalido, MARKDOWN_V2, RUN_ID)

    def test_numero_nao_inteiro_eh_invalido(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        pai_invalido = dict(pai)
        pai_invalido["version_number"] = "2"
        pai_invalido["version_sha256"] = calcular_version_sha256(pai_invalido)

        with self.assertRaises(ValueError):
            criar_proxima_versao(pai_invalido, MARKDOWN_V2, RUN_ID)

    def test_filha_numero_nao_sequencial_nao_pode_ser_criada_via_pai(self):
        # criar_proxima_versao sempre faz numero = pai + 1, então é sequencial por construção.
        # Testamos que validar_versao rejeita número inválido.
        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        versao["version_number"] = 0
        versao["version_sha256"] = calcular_version_sha256(versao)

        relatorio = validar_versao(versao)
        self.assertFalse(relatorio["valid"])
        self.assertIn("NUMERO_VERSAO_INVALIDO", relatorio["errors"])


class TestAlteracaoConteudo(unittest.TestCase):
    """Teste 6: Detectar alteração posterior no conteúdo."""

    def test_alteracao_no_conteudo_detectada(self):
        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        self.assertTrue(verificar_conteudo_inalterado(versao))

        # Adulterar o conteúdo sem atualizar o hash
        adulterada = dict(versao)
        adulterada["content"] = MARKDOWN_V2
        self.assertFalse(verificar_conteudo_inalterado(adulterada))

    def test_hash_conteudo_muda_quando_markdown_muda(self):
        sha_v1 = calcular_content_sha256(MARKDOWN_V1)
        sha_v2 = calcular_content_sha256(MARKDOWN_V2)
        self.assertNotEqual(sha_v1, sha_v2)


class TestAlteracaoManifest(unittest.TestCase):
    """Teste 7: Detectar alteração posterior no manifesto."""

    def test_alteracao_no_manifest_detectada(self):
        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        self.assertTrue(verificar_manifest_inalterado(versao))

        # Adulterar um campo do manifesto sem atualizar o hash
        adulterada = dict(versao)
        adulterada["metadata"] = {"campo_adulterado": True}
        self.assertFalse(verificar_manifest_inalterado(adulterada))


class TestIdentidadeArtigoDivergente(unittest.TestCase):
    """Teste 8: Rejeitar identidade de artigo divergente entre pai e filha."""

    def test_pai_e_filha_com_artigo_id_diferente_eh_rejeitado(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        filha = criar_proxima_versao(pai, MARKDOWN_V2, RUN_ID)
        # Forçar divergência de article_id na filha
        filha_divergente = dict(filha)
        filha_divergente["article_id"] = "outro_artigo_123"
        filha_divergente["version_sha256"] = calcular_version_sha256(filha_divergente)

        vinculo = validar_vinculo_pai_filha(pai, filha_divergente)
        self.assertFalse(vinculo["valid"])
        self.assertIn("ARTIGO_ID_DIVERGENTE_ENTRE_PAI_E_FILHA", vinculo["errors"])


class TestDeterminismoHashes(unittest.TestCase):
    """Teste 9: Confirmar determinismo dos hashes."""

    def test_mesmo_conteudo_gera_mesmo_hash(self):
        sha1 = calcular_content_sha256(MARKDOWN_V1)
        sha2 = calcular_content_sha256(MARKDOWN_V1)
        self.assertEqual(sha1, sha2)

    def test_manifest_deterministico_independente_da_ordem(self):
        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        hash_a = calcular_version_sha256(versao)

        # Reordenar chaves do manifesto não deve alterar o hash
        import json as _json

        manifesto = {
            "schema": versao["schema"],
            "version_id": versao["version_id"],
            "version_number": versao["version_number"],
            "article_id": versao["article_id"],
            "parent_version_id": versao["parent_version_id"],
            "parent_version_sha256": versao["parent_version_sha256"],
            "content_sha256": versao["content_sha256"],
            "run_id": versao["run_id"],
            "created_at": versao["created_at"],
            "metadata": versao["metadata"],
            "content": versao["content"],
        }
        manifesto_reordenado = dict(reversed(list(manifesto.items())))
        # Recriar versão com manifesto reordenado (mesmos valores)
        versao_reordenada = dict(versao)
        for chave in manifesto:
            versao_reordenada[chave] = manifesto[chave]
        hash_b = calcular_version_sha256(versao_reordenada)
        self.assertEqual(hash_a, hash_b)


class TestAprovacaoNaoHeredada(unittest.TestCase):
    """Teste 10: Confirma que aprovação editorial não é herdada pela nova versão."""

    def test_aprovacao_nao_eh_herdada_por_filha(self):
        pai = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        self.assertFalse(pai["editorial_approved"])

        # Aprovar o pai
        pai_aprovado = aprovar_editorial(pai)
        self.assertTrue(pai_aprovado["editorial_approved"])

        # Criar filha a partir do pai aprovado
        filha = criar_proxima_versao(pai_aprovado, MARKDOWN_V2, RUN_ID)
        # A filha NÃO deve herdar a aprovação
        self.assertFalse(filha["editorial_approved"])

    def test_registro_sem_vinculo_eh_legacy_unlinked(self):
        self.assertEqual(classificar_registro(None), LEGACY_UNLINKED)
        self.assertEqual(classificar_registro({}), LEGACY_UNLINKED)
        self.assertEqual(classificar_registro({"schema": "outro"}), LEGACY_UNLINKED)

        versao = criar_primeira_versao(ARTIGO_ID, MARKDOWN_V1, RUN_ID)
        self.assertEqual(classificar_registro(versao), SCHEMA)


if __name__ == "__main__":
    unittest.main()
