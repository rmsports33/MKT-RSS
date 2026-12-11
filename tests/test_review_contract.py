"""Testes da Fase 2 — contrato de review (puros: sem provedor, sem rede, sem WP).

Rodar na raiz do repositório: python -m pytest tests/test_review_contract.py -v

Os dados de produto abaixo são FICTÍCIOS e só existem como fixture de
teste. Nunca publicar, nunca tratar como evidência real.
"""

import copy
import unittest

from mkt_flow_p0.authorial_origin import validar_pauta
from mkt_flow_p0.review_contract import (
    AUSENCIA_TABELA,
    ContratoReviewInvalido,
    construir_review,
    indice_prontidao,
    renderizar_ficha,
    renderizar_review,
    texto_tem_atribuicao_medicao,
    validar_review,
)

BRIEF_REVIEW = {
    "genre": "review",
    "reader": "Leitor brasileiro que quer saber se o intermediário vale o preço.",
    "need": "Decidir a compra com ficha oficial, opinião de terceiro e preço datado.",
    "angle": "Comparar a ficha oficial com o que o vídeo-review mediu, sem teste próprio.",
    "contribution": "Síntese verificável da ficha oficial com atribuição ao canal.",
    "limits": "Sem teste próprio; preço é captura datada, não garantia de oferta.",
}

PAUTA_FIXTURE = {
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
        "fatos": ["O canal considerou o brilho adequado para uso externo."],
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

REDACAO_FIXTURE = {
    "lede": "O Galaxy S26 FE é o intermediário da Samsung para quem quer tela "
            "grande e bateria para o dia inteiro, sem pagar o preço do topo de "
            "linha. A ficha oficial lista tela de 6,7 polegadas com 120 Hz e "
            "bateria de 4.900 mAh.",
    "criterios": [
        {"nome": "Tela", "avaliacao": "Painel de 6,7 polegadas com 120 Hz segundo a ficha oficial."},
        {"nome": "Bateria", "avaliacao": "Bateria de 4.900 mAh com até 29 horas de vídeo segundo a ficha oficial."},
    ],
    "pros": [
        "Tela de 6,7 polegadas com 120 Hz na ficha oficial.",
        "Bateria de 4.900 mAh para o dia inteiro segundo a ficha oficial.",
    ],
    "contras": [
        "Preço de lançamento sem captura datada nesta versão.",
        "Sem medição independente de brilho máximo nesta versão.",
    ],
    "nota": 8.5,
    "veredito": "Vale a pena para quem quer tela grande e bateria longa sem pagar o topo de linha.",
    "faq": [
        {"pergunta": "O Galaxy S26 FE tem carregamento rápido?",
         "resposta": "A ficha oficial consultada não informa a potência de carregamento."},
    ],
    "disclosure": "A ConexoTech pode receber comissão se você comprar pelos links desta página. Isso não altera o veredito.",
}


def review_valido():
    pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
    return construir_review(pauta, copy.deepcopy(REDACAO_FIXTURE))


class TestReviewValido(unittest.TestCase):
    def test_review_valido_ok(self):
        review = review_valido()
        resultado = validar_review(review)
        self.assertTrue(resultado["ok"], resultado["erros"])
        self.assertEqual(resultado["classificacao"], "review")
        self.assertEqual(resultado["indice_prontidao"], 100)

    def test_texto_renderizado_tem_metodo_antes_do_veredito(self):
        review = review_valido()
        texto = renderizar_review(review)
        self.assertIn("Análise documental", texto)
        self.assertIn("não foi testado em mãos", texto)
        self.assertLess(texto.index("Análise documental"),
                        texto.index("## Veredito"))
        self.assertIn("R$ 2.999,00", texto)
        self.assertIn("01/12/2026", texto)
        self.assertIn("8,5/10", texto)

    def test_indice_prontidao_nunca_aprova(self):
        # Índice 100 com nota ausente: o review continua inválido.
        # O índice mede completude; nunca é critério de publicação.
        review = review_valido()
        review["nota"] = None
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertEqual(resultado["indice_prontidao"], 100)


class TestNota(unittest.TestCase):
    def test_nota_fora_de_0_10_rejeitada(self):
        review = review_valido()
        review["nota"] = 11
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertFalse(resultado["abaixo_do_piso"])
        self.assertTrue(any("fora de 0-10" in e for e in resultado["erros"]))

    def test_nota_negativa_rejeitada(self):
        review = review_valido()
        review["nota"] = -1
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("fora de 0-10" in e for e in resultado["erros"]))

    def test_nota_nao_numerica_rejeitada(self):
        review = review_valido()
        review["nota"] = "alta"
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])


class TestFicha(unittest.TestCase):
    def test_spec_ausente_vira_nao_informado(self):
        pauta = validar_pauta(copy.deepcopy(PAUTA_FIXTURE))
        redacao = copy.deepcopy(REDACAO_FIXTURE)
        redacao["ficha_ausente"] = ["Peso"]
        # Com spec ausente a ficha não está completa: veredito forte
        # deixaria de ser válido, então a redação usa veredito condicional.
        redacao["veredito"] = ("Para quem quer tela grande e bateria longa, "
                               "vale considerar após confirmar o peso.")
        review = construir_review(pauta, redacao)
        resultado = validar_review(review)
        self.assertTrue(resultado["ok"], resultado["erros"])
        ausentes = [s for s in review["ficha"] if s["rotulo"] == "Peso"]
        self.assertEqual(len(ausentes), 1)
        self.assertEqual(ausentes[0]["valor"], AUSENCIA_TABELA)
        self.assertIn(AUSENCIA_TABELA, renderizar_review(review))

    def test_spec_sem_fonte_bloqueia(self):
        review = review_valido()
        review["ficha"].append({"rotulo": "Peso", "valor": "190 g",
                                "fonte_url": ""})
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("sem fonte" in e for e in resultado["erros"]))

    def test_spec_sem_valor_bloqueia(self):
        review = review_valido()
        review["ficha"].append({"rotulo": "Peso", "valor": "",
                                "fonte_url": "https://www.samsung.com/br/smartphones/galaxy-s26-fe/"})
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("sem valor" in e for e in resultado["erros"]))

    def test_spec_de_varejo_bloqueia(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["fontes_oficiais"].append(
            {"nome": "Amazon BR",
             "url": "https://www.amazon.com.br/dp/EXEMPLO",
             "fatos": ["Página de venda do Galaxy S26 FE na Amazon Brasil."]})
        pauta["especificacoes"].append(
            {"rotulo": "Peso", "valor": "190 g",
             "fonte_url": "https://www.amazon.com.br/dp/EXEMPLO"})
        pauta_norm = validar_pauta(pauta)
        review = construir_review(pauta_norm, copy.deepcopy(REDACAO_FIXTURE))
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("varejo" in e for e in resultado["erros"]))

    def test_spec_com_fonte_fora_da_pauta_bloqueia(self):
        review = review_valido()
        review["ficha"].append(
            {"rotulo": "Peso", "valor": "190 g",
             "fonte_url": "https://www.samsung.com/br/outra-pagina/"})
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("fora das fontes oficiais" in e
                            for e in resultado["erros"]))


class TestPreco(unittest.TestCase):
    def test_preco_sem_data_bloqueia(self):
        review = review_valido()
        review["preco"] = dict(review["preco"])
        review["preco"]["data_captura"] = ""
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertFalse(resultado["abaixo_do_piso"])
        self.assertTrue(any("sem data de captura" in e
                            for e in resultado["erros"]))

    def test_preco_sem_url_bloqueia(self):
        review = review_valido()
        review["preco"] = dict(review["preco"])
        review["preco"]["url_oferta"] = ""
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])

    def test_preco_ausente_vira_nao_divulgado(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["preco"] = None
        pauta_norm = validar_pauta(pauta)
        redacao = copy.deepcopy(REDACAO_FIXTURE)
        redacao["disclosure"] = ""
        redacao["veredito"] = ("Para quem quer tela grande e bateria longa, "
                               "vale considerar após a confirmação do preço.")
        review = construir_review(pauta_norm, redacao)
        resultado = validar_review(review)
        self.assertTrue(resultado["ok"], resultado["erros"])
        self.assertIn("Preço não divulgado.", renderizar_review(review))
        self.assertNotIn("R$ 2.999,00", renderizar_review(review))

    def test_review_sem_preco_nao_afirma_precos_datados(self):
        # Fase 4: sem preço com data, a frase de método do review não
        # pode afirmar preços datados; o vídeo aprovado continua
        # afirmado, porque é obrigatório no piso D5.
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["preco"] = None
        pauta_norm = validar_pauta(pauta)
        redacao = copy.deepcopy(REDACAO_FIXTURE)
        redacao["disclosure"] = ""
        redacao["veredito"] = ("Para quem quer tela grande e bateria longa, "
                               "vale considerar após a confirmação do preço.")
        review = construir_review(pauta_norm, redacao)
        self.assertNotIn("preços datados", review["frase_metodo"])
        self.assertIn("vídeo-review aprovado", review["frase_metodo"])
        self.assertIn("não foi testado em mãos", review["frase_metodo"])


class TestVideo(unittest.TestCase):
    def test_video_nao_aprovado_vira_ficha_sem_secao(self):
        review = review_valido()
        review["video_review"] = dict(review["video_review"])
        review["video_review"]["aprovado_por_humano"] = False
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(resultado["abaixo_do_piso"])
        self.assertEqual(resultado["classificacao"], "ficha")
        with self.assertRaises(ContratoReviewInvalido):
            renderizar_review(review)
        ficha = renderizar_ficha(review)
        self.assertNotIn("Vídeo-review", ficha)
        self.assertNotIn("nota", ficha.lower().split("## por que")[0])
        self.assertNotIn("Veredito", ficha)

    def test_video_ausente_vira_ficha(self):
        review = review_valido()
        review["video_review"] = None
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(resultado["abaixo_do_piso"])
        self.assertEqual(resultado["classificacao"], "ficha")

    def test_ficha_nao_afirma_video_nem_preco(self):
        # Fase 4: a ficha existe justamente quando faltam vídeo aprovado
        # e preço datado; a frase de método não pode afirmar o que não
        # existe.
        review = review_valido()
        review["video_review"] = None
        ficha = renderizar_ficha(review)
        self.assertNotIn("vídeo-review aprovado", ficha)
        self.assertNotIn("preços datados", ficha)
        self.assertIn("não foi testado em mãos", ficha)

    def test_medicao_de_video_tem_atribuicao_no_texto(self):
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["video_review"]["fatos"] = [
            "O canal mediu 800 nits de brilho máximo em uso externo."]
        pauta_norm = validar_pauta(pauta)
        review = construir_review(pauta_norm, copy.deepcopy(REDACAO_FIXTURE))
        texto = renderizar_review(review)
        self.assertTrue(texto_tem_atribuicao_medicao(texto, "Canal Fixture"))
        self.assertIn("(medido por Canal Fixture) O canal mediu 800 nits",
                      texto)


class TestVeredito(unittest.TestCase):
    def test_veredito_duas_frases_rejeitado(self):
        review = review_valido()
        review["veredito"] = "Vale a pena para quem quer tela grande. E a bateria dura o dia."
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("exatamente 1 frase" in e
                            for e in resultado["erros"]))

    def test_veredito_forte_sem_evidencia_forte_rejeitado(self):
        # Sem preço datado, a evidência é fraca: veredito forte bloqueia.
        pauta = copy.deepcopy(PAUTA_FIXTURE)
        pauta["preco"] = None
        pauta_norm = validar_pauta(pauta)
        redacao = copy.deepcopy(REDACAO_FIXTURE)
        redacao["disclosure"] = ""
        review = construir_review(pauta_norm, redacao)
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("evidencia forte" in e
                            for e in resultado["erros"]))

    def test_veredito_forte_com_nota_baixa_rejeitado(self):
        review = review_valido()
        review["nota"] = 4.0
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("se contradizem" in e for e in resultado["erros"]))

    def test_veredito_negativo_com_nota_alta_rejeitado(self):
        review = review_valido()
        review["nota"] = 9.0
        review["veredito"] = "Não vale o preço para quem já tem um intermediário atual."
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("se contradizem" in e for e in resultado["erros"]))


class TestTesteProprioEDisclosure(unittest.TestCase):
    def test_assisti_bloqueia(self):
        review = review_valido()
        review["pros"] = ["Assisti ao vídeo e gostei da tela de 6,7 polegadas."]
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("teste proprio" in e for e in resultado["erros"]))

    def test_testamos_bloqueia(self):
        review = review_valido()
        review["lede"] = ("Testamos o Galaxy S26 FE por uma semana e a bateria "
                          "durou o dia inteiro sem recarga intermediária.")
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])

    def test_frase_metodo_obrigatoria(self):
        review = review_valido()
        review["frase_metodo"] = "Review completo do Galaxy S26 FE."
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("metodo" in e for e in resultado["erros"]))

    def test_disclosure_ausente_com_link_comercial_bloqueia(self):
        review = review_valido()
        review["disclosure"] = ""
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("disclosure" in e for e in resultado["erros"]))

    def test_disclosure_sem_comissao_bloqueia(self):
        review = review_valido()
        review["disclosure"] = "Veja as ofertas nas lojas abaixo."
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])


class TestForma(unittest.TestCase):
    def test_lede_uma_frase_rejeitada(self):
        review = review_valido()
        review["lede"] = "O Galaxy S26 FE é o intermediário da Samsung."
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("2 ou 3 frases" in e for e in resultado["erros"]))

    def test_links_internos_acima_de_3_rejeitado(self):
        review = review_valido()
        review["links_internos"] = [
            {"url": f"https://conexotech.com.br/reviews/item-{i}/",
             "title": f"Item {i}"} for i in range(4)]
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("maximo e 3" in e for e in resultado["erros"]))

    def test_review_sem_contras_rejeitado(self):
        review = review_valido()
        review["contras"] = []
        resultado = validar_review(review)
        self.assertFalse(resultado["ok"])

    def test_indice_prontidao_cai_sem_video(self):
        review = review_valido()
        review["video_review"] = None
        self.assertLess(indice_prontidao(review), 100)


if __name__ == "__main__":
    unittest.main()
