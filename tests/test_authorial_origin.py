"""Testes da Fase 1 — origem autoral (puros: sem provedor, sem rede, sem WP).

Rodar na raiz do repositório: python -m pytest tests/test_authorial_origin.py -v
(ou: python -m unittest tests.test_authorial_origin -v)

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
    ORIGENS_AUTORIAS,
    ORIGENS_TRANSPORTE_LEGADO,
    criar_pacote_autoral,
    gerar_proveniencia,
    processar_pauta_autoral,
    transporte_legado_aceita,
    validar_pacote_autoral,
    validar_pauta,
)

BRIEF_REVIEW = {
    "genre": "review",
    "reader": "Leitor brasileiro que quer saber se o intermediário vale o preço.",
    "need": "Decidir a compra com ficha oficial, opinião de terceiro e preço datado.",
    "angle": "Comparar a ficha oficial com o que o vídeo-review mediu, sem teste próprio.",
    "contribution": "Síntese verificável da ficha oficial com atribuição ao canal.",
    "limits": "Sem teste próprio; preço é captura datada, não garantia de oferta.",
}

PAUTA_PRODUTO = {
    "kind": "PRODUCT_DATA",
    "slug": "galaxy-s26-fe-teste",
    "titulo": "Galaxy S26 FE: vale a pena em 2026? (fixture de teste)",
    "genero": "review",
    "tema": "Review documental do Galaxy S26 FE a partir da ficha oficial.",
    "produto": {"nome": "Galaxy S26 FE", "marca": "Samsung"},
    "fontes_oficiais": [
        {"nome": "Samsung BR",
         "url": "https://www.samsung.com/br/smartphones/galaxy-s26-fe/",
         "fatos": ["Ficha oficial do Galaxy S26 FE no site da Samsung Brasil."]},
    ],
    "especificacoes": [
        {"rotulo": "Tela", "valor": "6,7 polegadas AMOLED",
         "fonte_url": "https://www.samsung.com/br/smartphones/galaxy-s26-fe/"},
    ],
    "video_review": {
        "canal": "Canal Fixture",
        "url": "https://www.youtube.com/watch?v=fixture123",
        "timestamp": "4:32",
        "fatos": ["O canal mediu a tela e considerou o brilho adequado."],
        "aprovado_por_humano": True,
        "aprovador": "Reinaldo Mendes",
    },
    "preco": {
        "marketplace": "amazon",
        "preco_br": "R$ 2.999,00",
        "data_captura": "01/12/2026",
        "url_oferta": "https://www.amazon.com.br/dp/EXEMPLO",
        "produto": "Galaxy S26 FE",
        "vendedor": "Amazon",
    },
    "imagem": {
        "fonte": "Press-kit oficial Samsung",
        "url": "https://www.samsung.com/br/imagem-fixture.jpg",
        "licenca": "Press-kit oficial, uso editorial autorizado",
        "direitos_confirmados": True,
        "alt": "Galaxy S26 FE em vista frontal sobre fundo neutro.",
    },
    "links_internos": [
        {"url": "https://conexotech.com.br/reviews/samsung-galaxy-a57-5g-vale-a-pena-em-2026/",
         "title": "Galaxy A57 5G: vale a pena em 2026?"},
    ],
    "briefing": BRIEF_REVIEW,
}

PAUTA_TEMA = {
    "kind": "ORIGINAL_TOPIC",
    "slug": "capivaos-teste",
    "titulo": "CapivaOS: o que se sabe sobre o sistema (fixture de teste)",
    "genero": "noticia",
    "tema": "Apuração documental sobre o anúncio do CapivaOS.",
    "fontes_oficiais": [
        {"nome": "Site oficial CapivaOS",
         "url": "https://www.exemplo.com.br/capivaos",
         "fatos": ["O anúncio oficial descreve o CapivaOS como sistema novo."]},
    ],
    "imagem": {
        "fonte": "Press-kit oficial",
        "url": "https://www.exemplo.com.br/imagem.jpg",
        "licenca": "Press-kit oficial, uso editorial autorizado",
        "direitos_confirmados": True,
        "alt": "Logotipo do CapivaOS sobre fundo neutro escuro.",
    },
    "briefing": {
        "genre": "noticia",
        "reader": "Leitor brasileiro curioso sobre sistemas novos no Brasil.",
        "need": "Entender o que foi anunciado e o que ainda não foi provado.",
        "angle": "Separar anúncio oficial de especulação, com fontes citadas.",
        "contribution": "Resumo fiel do anúncio com limites explícitos.",
        "limits": "Sem teste próprio e sem dados de uso real disponíveis.",
    },
}


class TestPautaValida(unittest.TestCase):
    def test_product_data_valida(self):
        pauta = validar_pauta(copy.deepcopy(PAUTA_PRODUTO))
        self.assertEqual(pauta["kind"], "PRODUCT_DATA")
        self.assertEqual(pauta["produto"]["nome"], "Galaxy S26 FE")

    def test_original_topic_valido(self):
        pauta = validar_pauta(copy.deepcopy(PAUTA_TEMA))
        self.assertEqual(pauta["kind"], "ORIGINAL_TOPIC")

    def test_preco_ausente_vira_nao_divulgado(self):
        pauta = copy.deepcopy(PAUTA_PRODUTO)
        pauta["preco"] = None
        self.assertIsNone(validar_pauta(pauta)["preco"])


class TestPautaFalhaFechada(unittest.TestCase):
    def _com_erro(self, mutacao):
        pauta = copy.deepcopy(PAUTA_PRODUTO)
        mutacao(pauta)
        with self.assertRaises(ValueError):
            validar_pauta(pauta)

    def test_sem_fonte_oficial(self):
        self._com_erro(lambda p: p.update(fontes_oficiais=[]))

    def test_preco_sem_data(self):
        self._com_erro(lambda p: p["preco"].update(data_captura=""))

    def test_preco_sem_url(self):
        self._com_erro(lambda p: p["preco"].update(url_oferta=""))

    def test_preco_de_outro_produto(self):
        self._com_erro(lambda p: p["preco"].update(produto="Outro Modelo"))

    def test_teste_proprio_declarado(self):
        self._com_erro(lambda p: p.update(teste_proprio=True))

    def test_fato_com_testamos(self):
        def mutacao(p):
            p["fontes_oficiais"][0]["fatos"] = ["Testamos o aparelho por duas semanas."]
        self._com_erro(mutacao)

    def test_imagem_sem_direitos(self):
        self._com_erro(lambda p: p["imagem"].update(direitos_confirmados=False))

    def test_spec_sem_fonte_oficial(self):
        def mutacao(p):
            p["especificacoes"][0]["fonte_url"] = "https://www.exemplo.com.br/outra"
        self._com_erro(mutacao)

    def test_video_sem_aprovacao_humana(self):
        self._com_erro(lambda p: p["video_review"].update(aprovado_por_humano=False))

    def test_product_data_sem_video(self):
        self._com_erro(lambda p: p.pop("video_review"))

    def test_links_internos_acima_de_tres(self):
        def mutacao(p):
            p["links_internos"] = [
                {"url": "https://conexotech.com.br/a/", "title": "Artigo A"},
                {"url": "https://conexotech.com.br/b/", "title": "Artigo B"},
                {"url": "https://conexotech.com.br/c/", "title": "Artigo C"},
                {"url": "https://conexotech.com.br/d/", "title": "Artigo D"},
            ]
        self._com_erro(mutacao)

    def test_kind_desconhecido(self):
        self._com_erro(lambda p: p.update(kind="TOPICO_LIVRE"))

    def test_slug_invalido(self):
        self._com_erro(lambda p: p.update(slug="Galaxy S26 FE"))

    def test_briefing_genero_divergente(self):
        def mutacao(p):
            p["briefing"] = dict(BRIEF_REVIEW, genre="guia")
        self._com_erro(mutacao)


class TestPacoteEProveniencia(unittest.TestCase):
    def _pacote(self):
        pauta = validar_pauta(copy.deepcopy(PAUTA_PRODUTO))
        return criar_pacote_autoral(pauta, copy.deepcopy(BRIEF_REVIEW),
                                    modelo="briefing_fornecido")

    def test_pacote_valido_e_pendente(self):
        pacote = self._pacote()
        relatorio = validar_pacote_autoral(pacote)
        self.assertTrue(relatorio["valid"])
        self.assertEqual(pacote["review_status"], "PENDING_HUMAN_REVIEW")
        self.assertIs(pacote["wordpress_written"], False)
        self.assertFalse(pacote["origin"]["evidence"]["article_generated"])
        self.assertEqual(pacote["origin"]["evidence"]["stage"], "authorial_origin_fase1")

    def test_proveniencia_no_padrao_viewfinity(self):
        proveniencia = gerar_proveniencia(self._pacote())
        self.assertEqual(set(proveniencia), {"proveniencia", "review_status",
                                             "handoff_version_sha256"})
        self.assertEqual(set(proveniencia["proveniencia"]),
                         {"evidence", "kind", "producer", "source_url", "system"})
        self.assertEqual(proveniencia["proveniencia"]["kind"], "PRODUCT_DATA")
        self.assertEqual(proveniencia["proveniencia"]["producer"], "mkt_rss")
        self.assertEqual(proveniencia["proveniencia"]["system"], "MKT-RSS")
        self.assertEqual(proveniencia["review_status"], "PENDING_HUMAN_REVIEW")
        self.assertRegex(proveniencia["handoff_version_sha256"], r"^[0-9a-f]{64}$")

    def test_pacote_adulterado_rejeitado(self):
        pacote = self._pacote()
        pacote["content_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            validar_pacote_autoral(pacote)

    def test_processar_pauta_cria_arquivos(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultado = processar_pauta_autoral(copy.deepcopy(PAUTA_PRODUTO),
                                                output_dir=tmp)
            self.assertEqual(resultado["status"], "PACOTE_AUTORAL_CRIADO")
            self.assertEqual(resultado["review_status"], "PENDING_HUMAN_REVIEW")
            self.assertIs(resultado["wordpress_written"], False)
            pacote = json.loads(Path(resultado["pacote_path"]).read_text(encoding="utf-8"))
            proveniencia = json.loads(
                Path(resultado["proveniencia_path"]).read_text(encoding="utf-8"))
            self.assertTrue(validar_pacote_autoral(pacote)["valid"])
            self.assertEqual(proveniencia["handoff_version_sha256"],
                             pacote["handoff_version_sha256"])
            self.assertEqual(
                proveniencia["proveniencia"]["evidence"]["content_sha256"],
                pacote["content_sha256"])

    def test_salvar_recusa_sobrescrever_divergente(self):
        with tempfile.TemporaryDirectory() as tmp:
            processar_pauta_autoral(copy.deepcopy(PAUTA_PRODUTO), output_dir=tmp)
            pacote2 = self._pacote()
            pacote2["pauta"]["titulo"] = "Outro título de trabalho aqui mesmo."
            with self.assertRaises(ValueError):
                from mkt_flow_p0.authorial_origin import salvar_pacote_autoral
                salvar_pacote_autoral(pacote2, tmp)


class TestTransporte(unittest.TestCase):
    def test_transporte_legado_rejeita_origem_autoral(self):
        self.assertFalse(transporte_legado_aceita("ORIGINAL_TOPIC"))
        self.assertFalse(transporte_legado_aceita("PRODUCT_DATA"))
        self.assertTrue(transporte_legado_aceita("RSS_LIVE"))
        self.assertTrue(transporte_legado_aceita("QUEUED_RSS"))

    def test_transporte_atual_aceita_origem_autoral(self):
        from mkt_flow_p0.editorial_transport import ORIGENS_ACEITAS_TRANSPORTE
        self.assertIn("ORIGINAL_TOPIC", ORIGENS_ACEITAS_TRANSPORTE)
        self.assertIn("PRODUCT_DATA", ORIGENS_ACEITAS_TRANSPORTE)
        self.assertIn("RSS_LIVE", ORIGENS_ACEITAS_TRANSPORTE)
        self.assertIn("QUEUED_RSS", ORIGENS_ACEITAS_TRANSPORTE)

    def test_transporte_rejeita_kind_desconhecido(self):
        # publish_package nao levanta excecao: o contrato do transporte
        # (pre-existente, ver test_editorial_broker_transport.py) devolve
        # um dicionario de erro fail-closed. A rejeicao e o que importa.
        from mkt_flow_p0.editorial_transport import publish_package
        pacote = {
            "payload": {
                "origin": {"producer": "mkt_rss", "kind": "TOPICO_LIVRE",
                           "evidence": {"generation_status": "PASS",
                                        "content_sha256": "0" * 64}},
                "content": "texto",
            }
        }
        resultado = publish_package(pacote, core_root="/tmp", wp_url="https://conexotech.com.br",
                                    wp_user="u", wp_password="p", actor_id=1, intent="stage")
        self.assertIn("erro", resultado)
        self.assertEqual(resultado["reason"], "origem_pauta_nao_rss")
        self.assertIs(resultado["retry_automatic"], False)


if __name__ == "__main__":
    unittest.main()
