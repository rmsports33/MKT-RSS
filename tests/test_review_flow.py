"""Testes da Fase 2 — fluxo de review (puros: sem provedor, sem rede, sem WP).

Rodar na raiz do repositório: python -m pytest tests/test_review_flow.py -v

Os dados de produto abaixo são FICTÍCIOS e só existem como fixture de
teste. Nunca publicar, nunca tratar como evidência real.
"""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from mkt_flow_p0.authorial_origin import (
    criar_pacote_autoral,
    validar_pacote_autoral,
)
from mkt_flow_p0.review_contract import construir_review
from mkt_flow_p0.review_flow import (
    anexar_artigo_ao_pacote,
    bloqueio_transporte_por_conteudo,
    gerar_proveniencia_com_artigo,
    gerar_review,
    validar_pacote_com_artigo,
)
from tests.test_review_contract import (
    BRIEF_REVIEW,
    PAUTA_FIXTURE,
    REDACAO_FIXTURE,
)


class TestFluxoCompleto(unittest.TestCase):
    def test_review_gerado_com_hash_revalidado(self):
        resultado = gerar_review(copy.deepcopy(PAUTA_FIXTURE),
                                 copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "review_gerado", resultado)
        self.assertEqual(resultado["review_status"], "PENDING_HUMAN_REVIEW")
        self.assertIs(resultado["wordpress_written"], False)
        self.assertEqual(resultado["nota"], 8.5)
        self.assertEqual(
            resultado["article_sha256"],
            hashlib.sha256(resultado["texto"].encode("utf-8")).hexdigest())
        self.assertIn("Análise documental", resultado["texto"])
        self.assertNotIn("testamos", resultado["texto"].lower())

    def test_review_gerado_salva_pacote_e_proveniencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultado = gerar_review(copy.deepcopy(PAUTA_FIXTURE),
                                     copy.deepcopy(REDACAO_FIXTURE),
                                     output_dir=tmp)
            self.assertEqual(resultado["acao"], "review_gerado", resultado)
            self.assertTrue(Path(resultado["galaxy-s26-fe-teste-review.md"]).is_file())
            pacote = json.loads(Path(
                resultado["galaxy-s26-fe-teste-pacote-autoral.json"]).read_text(
                    encoding="utf-8"))
            self.assertEqual(
                validar_pacote_com_artigo(pacote)["article_sha256"],
                resultado["article_sha256"])
            proveniencia = json.loads(Path(
                resultado["galaxy-s26-fe-teste-proveniencia.json"]).read_text(
                    encoding="utf-8"))
            self.assertEqual(proveniencia["review_status"],
                             "PENDING_HUMAN_REVIEW")
            self.assertEqual(
                proveniencia["proveniencia"]["evidence"]["article_sha256"],
                resultado["article_sha256"])

    def test_fluxo_nunca_aprova_nem_publica(self):
        resultado = gerar_review(copy.deepcopy(PAUTA_FIXTURE),
                                 copy.deepcopy(REDACAO_FIXTURE))
        self.assertNotIn("wordpress", json.dumps(resultado).lower()
                         .replace("wordpress_written", ""))
        self.assertEqual(resultado["review_status"], "PENDING_HUMAN_REVIEW")


class TestAbaixoDoPiso(unittest.TestCase):
    def test_pauta_sem_video_vira_ficha(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["video_review"] = None
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "abaixo_do_piso", resultado)
        self.assertEqual(resultado["classificacao"], "ficha")
        self.assertEqual(resultado["genero_original"], "review")
        self.assertEqual(resultado["genero_saida"], "guia")
        self.assertIs(resultado["wordpress_written"], False)
        self.assertNotIn("Vídeo-review", resultado["texto_ficha"])
        self.assertNotIn("## Veredito", resultado["texto_ficha"])
        self.assertIn("não é um review", resultado["texto_ficha"])

    def test_pauta_com_video_nao_aprovado_vira_ficha(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["video_review"]["aprovado_por_humano"] = False
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "abaixo_do_piso", resultado)
        self.assertEqual(resultado["classificacao"], "ficha")

    def test_pauta_sem_video_e_sem_imagem_bloqueia(self):
        # Abaixo do piso vira ficha, mas sem imagem com direitos nem a
        # ficha passa: a trava de imagem continua valendo.
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["video_review"] = None
        pauta["imagem"]["direitos_confirmados"] = False
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "bloqueado")
        self.assertEqual(resultado["motivo"], "pauta_invalida")


class TestBloqueios(unittest.TestCase):
    def test_nota_fora_bloqueia_sem_rebaixar_para_ficha(self):
        redacao = copy.deepcopy(REDACAO_FIXTURE)
        redacao["nota"] = 12
        resultado = gerar_review(copy.deepcopy(PAUTA_FIXTURE), redacao)
        self.assertEqual(resultado["acao"], "bloqueado")
        self.assertEqual(resultado["motivo"], "review_invalido")

    def test_pauta_sem_fonte_oficial_bloqueia(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["fontes_oficiais"] = []
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "bloqueado")
        self.assertEqual(resultado["motivo"], "pauta_invalida")

    def test_genero_nao_review_bloqueia(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["genero"] = "noticia"
        pauta["briefing"] = dict(BRIEF_REVIEW, genre="noticia")
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "bloqueado")
        self.assertEqual(resultado["motivo"], "genero_nao_review")

    def test_sem_briefing_bloqueia(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        del pauta["briefing"]
        resultado = gerar_review(pauta, copy.deepcopy(REDACAO_FIXTURE))
        self.assertEqual(resultado["acao"], "bloqueado")
        self.assertEqual(resultado["motivo"], "briefing_ausente")


class TestPacoteComArtigo(unittest.TestCase):
    def _pacote_fase1(self):
        from mkt_flow_p0.authorial_origin import validar_pauta
        pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
        return criar_pacote_autoral(pauta, dict(BRIEF_REVIEW),
                                    modelo="briefing_fornecido")

    def test_anexar_artigo_revalida_hash(self):
        pacote = self._pacote_fase1()
        texto = "# Review fixture\n\nTexto de teste."
        novo = anexar_artigo_ao_pacote(pacote, texto)
        self.assertEqual(novo["review_status"], "PENDING_HUMAN_REVIEW")
        self.assertIs(novo["wordpress_written"], False)
        self.assertEqual(
            novo["artigo"]["content_sha256"],
            hashlib.sha256(texto.encode("utf-8")).hexdigest())
        validacao = validar_pacote_com_artigo(novo)
        self.assertTrue(validacao["valid"])
        # A proveniência da Fase 1 (pauta+brief) fica intacta.
        self.assertEqual(novo["content_sha256"], pacote["content_sha256"])

    def test_pacote_fase1_sem_artigo_nao_valida_com_artigo(self):
        pacote = self._pacote_fase1()
        with self.assertRaises(ValueError):
            validar_pacote_com_artigo(pacote)

    def test_texto_adulterado_invalida_pacote(self):
        pacote = self._pacote_fase1()
        novo = anexar_artigo_ao_pacote(pacote, "texto original")
        novo["artigo"]["texto"] = "texto adulterado"
        with self.assertRaises(ValueError):
            validar_pacote_com_artigo(novo)

    def test_texto_vazio_nao_anexa(self):
        pacote = self._pacote_fase1()
        with self.assertRaises(ValueError):
            anexar_artigo_ao_pacote(pacote, "   ")

    def test_origem_redacao_registrada(self):
        pacote = self._pacote_fase1()
        novo = anexar_artigo_ao_pacote(pacote, "texto", origem_redacao="provedor")
        self.assertEqual(novo["artigo"]["origem_redacao"], "provedor")
        prov = gerar_proveniencia_com_artigo(novo)
        self.assertEqual(prov["proveniencia"]["evidence"]["origem_redacao"],
                         "provedor")
        with self.assertRaises(ValueError):
            anexar_artigo_ao_pacote(pacote, "texto", origem_redacao="llm_oculto")


class TestBloqueioTransporte(unittest.TestCase):
    def test_transporte_bloqueia_pacote_fase1_sem_artigo(self):
        from mkt_flow_p0.authorial_origin import validar_pauta
        pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
        pacote = criar_pacote_autoral(pauta, dict(BRIEF_REVIEW),
                                      modelo="briefing_fornecido")
        bloqueio = bloqueio_transporte_por_conteudo(pacote)
        self.assertTrue(bloqueio["bloqueado"])
        self.assertEqual(bloqueio["motivo"], "conteudo_ausente")

    def test_transporte_nao_bloqueia_por_conteudo_com_artigo_e_hash(self):
        from mkt_flow_p0.authorial_origin import validar_pauta
        pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
        pacote = criar_pacote_autoral(pauta, dict(BRIEF_REVIEW),
                                      modelo="briefing_fornecido")
        pacote = anexar_artigo_ao_pacote(pacote, "texto do artigo")
        bloqueio = bloqueio_transporte_por_conteudo(pacote)
        self.assertFalse(bloqueio["bloqueado"])

    def test_transporte_bloqueia_hash_divergente(self):
        from mkt_flow_p0.authorial_origin import validar_pauta
        pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
        pacote = criar_pacote_autoral(pauta, dict(BRIEF_REVIEW),
                                      modelo="briefing_fornecido")
        pacote = anexar_artigo_ao_pacote(pacote, "texto do artigo")
        pacote["artigo"]["texto"] = "outro texto"
        bloqueio = bloqueio_transporte_por_conteudo(pacote)
        self.assertTrue(bloqueio["bloqueado"])
        self.assertEqual(bloqueio["motivo"], "content_sha256_divergente_do_texto")


if __name__ == "__main__":
    unittest.main()
