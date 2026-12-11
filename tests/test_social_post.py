"""Testes da Fase 3 — posts sociais (mkt_flow_p0/social_post.py).

Puros, sem rede e sem publicar: nada aqui escreve no WordPress, não
chama rede social e não publica. O agendamento usa um SQLite temporário
(db_path) e só verifica o registro como "agendado" — nunca "publicado".

Fatos dos fixtures: trechos reais da homepage do site
(www.conexotech.com.br, rastreada em 10/12/2026) e URL do review do
A57 verificada no catálogo do repo (verificado em 13/11/2026). O preço
R$ 2.298 do A57 aparece no resumo da homepage SEM data de captura, por
isso o artigo-fixture não tem preço — preço sem data não entra no post.
A imagem do A57 tem direitos_confirmados=False no fixture porque os
direitos não puderam ser verificados nas fontes consultadas; o
Instagram, que exige imagem, fica bloqueado por isso (fail-closed) e o
Pinterest, que não exige, gera normalmente.
"""

import copy
import os
import tempfile
import unittest

from mkt_flow_p0.social_post import (
    agendar_post,
    gerar_post,
    validar_artigo_origem,
    validar_post,
)

# Texto real do resumo do review do A57 na homepage (10/12/2026).
TEXTO_A57 = (
    "O Galaxy A57 5G é o melhor intermediário da Samsung em 2026. "
    "Cruzamos a ficha oficial, review em vídeo e preços reais: "
    "veja se vale os R$ 2.298. Nota editorial 8,5 de 10."
)

ARTIGO_A57 = {
    "titulo": "Samsung Galaxy A57 5G: vale a pena em 2026?",
    "url": "https://conexotech.com.br/reviews/samsung-galaxy-a57-5g-vale-a-pena-em-2026/",
    "texto": TEXTO_A57,
    "data_publicacao": "2026-10-01",
    "nota": 8.5,
    "preco": None,  # R$ 2.298 sem data de captura no resumo: não entra.
    "tem_link_afiliado": True,
    "imagem": {
        "url": "https://conexotech.com.br/wp-content/uploads/2026/10/a57_release-800x525.jpg",
        "direitos_confirmados": False,  # não verificável nas fontes consultadas
        "alt": "Samsung Galaxy A57 5G",
    },
}

# Texto real do resumo do review da TCL 50P7L na homepage (10/12/2026),
# incluindo o título do cartão ("a partir de R$ 2.131") e a data de
# leitura dos preços (29/09/2026). A URL do artigo não foi localizada
# no repo nem verificada; o fixture usa a homepage como link de volta e
# o relatório do golden set registra essa lacuna.
TEXTO_TCL = (
    "TCL 50P7L: a QLED de 50 polegadas a partir de R$ 2.131. "
    "A TCL 50P7L é a única TV de 50 polegadas com painel QLED na faixa "
    "dos R$ 2 mil: 93% do gamut DCI-P3, Dolby Vision e HDR10+ ao mesmo "
    "tempo, HDMI 2.1 nas três entradas — mas 60 Hz nativos e um Google "
    "TV que não é o mais fluido das três grandes marcas. Análise com os "
    "preços das quatro lojas de afiliado lidos em 29/09/2026, sem "
    "aparelho em mãos."
)

ARTIGO_TCL = {
    "titulo": "TCL 50P7L: a QLED de 50 polegadas a partir de R$ 2.131",
    "url": "https://www.conexotech.com.br/",
    "texto": TEXTO_TCL,
    "data_publicacao": "2026-09-30",
    "nota": None,
    "preco": {"valor": "R$ 2.131", "data_captura": "29/09/2026", "loja": "lojas de afiliado"},
    "tem_link_afiliado": True,
    "imagem": None,
}

RESUMO_A57 = ["O Galaxy A57 5G é o melhor intermediário da Samsung em 2026."]
FATOS_A57 = ["Cruzamos a ficha oficial, review em vídeo e preços reais."]

RESUMO_TCL = ["A TCL 50P7L é a única TV de 50 polegadas com painel QLED na faixa dos R$ 2 mil."]
FATOS_TCL = [
    "93% do gamut DCI-P3, Dolby Vision e HDR10+ ao mesmo tempo.",
    "HDMI 2.1 nas três entradas.",
]


def post_pinterest_a57():
    r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57, FATOS_A57,
                   hashtags=["GalaxyA57", "Samsung"])
    assert r["ok"], r.get("erros")
    return r["post"]


class TestGerarPostValido(unittest.TestCase):
    def test_pinterest_a57_so_fatos_do_artigo_mais_link(self):
        # Post gerado a partir de artigo publicado contém só fatos do
        # artigo + link de volta.
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                       FATOS_A57, hashtags=["GalaxyA57", "Samsung"])
        self.assertTrue(r["ok"], r.get("erros"))
        post = r["post"]
        self.assertEqual(post["status"], "PENDING_HUMAN_REVIEW")
        self.assertIn("O Galaxy A57 5G é o melhor intermediário da Samsung em 2026.",
                      post["texto"])
        self.assertIn("Cruzamos a ficha oficial, review em vídeo e preços reais.",
                      post["texto"])
        self.assertIn("8,5/10", post["texto"])
        self.assertIn("https://conexotech.com.br/reviews/samsung-galaxy-a57-5g-vale-a-pena-em-2026/",
                      post["texto"])
        self.assertEqual(post["link_destino"], ARTIGO_A57["url"])
        # Disclosure de afiliado na primeira linha.
        self.assertTrue(post["texto"].split("\n")[0].startswith("#publicidade"))
        # Preço sem data de captura NÃO entra no post.
        self.assertNotIn("R$ 2.298", post["texto"])
        # Método documental declarado, sem teste próprio.
        self.assertIn("sem teste em mãos", post["texto"])
        self.assertNotIn("testamos", post["texto"].lower())

    def test_pinterest_tcl_com_preco_datado(self):
        r = gerar_post(copy.deepcopy(ARTIGO_TCL), "pinterest", RESUMO_TCL,
                       FATOS_TCL, hashtags=["TCL", "QLED"])
        self.assertTrue(r["ok"], r.get("erros"))
        post = r["post"]
        self.assertIn("R$ 2.131", post["texto"])
        self.assertIn("29/09/2026", post["texto"])
        self.assertIn("93% do gamut DCI-P3", post["texto"])
        self.assertIn("HDMI 2.1 nas três entradas.", post["texto"])
        # Sem nota no artigo, sem nota no post.
        self.assertNotIn("/10", post["texto"])
        self.assertIn("https://www.conexotech.com.br/", post["texto"])

    def test_instagram_com_imagem_direitos_ok(self):
        # Fixture sintético só para o caminho do Instagram: imagem com
        # direitos confirmados (declarado no fixture, não é o caso real
        # do A57, cujos direitos não foram verificáveis).
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["imagem"] = {"url": "https://exemplo.test/presskit.jpg",
                            "direitos_confirmados": True, "alt": "A57"}
        r = gerar_post(artigo, "instagram", RESUMO_A57, FATOS_A57,
                       hashtags=["GalaxyA57"])
        self.assertTrue(r["ok"], r.get("erros"))
        post = r["post"]
        self.assertIn("Link na bio", post["texto"])
        self.assertNotIn("http", post["texto"])


class TestFatoForaDoArtigo(unittest.TestCase):
    def test_fato_fora_do_artigo_bloqueado(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                       ["Bateria de 5.000 mAh para dois dias de uso."])
        self.assertFalse(r["ok"])
        self.assertTrue(any("fato novo" in e for e in r["erros"]), r.get("erros"))

    def test_resumo_fora_do_artigo_bloqueado(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest",
                       ["O Galaxy A57 5G tem a melhor câmera do mundo."],
                       FATOS_A57)
        self.assertFalse(r["ok"])
        self.assertTrue(any("fato novo" in e for e in r["erros"]), r.get("erros"))

    def test_post_sem_artigo_bloqueado(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["texto"] = ""
        r = gerar_post(artigo, "pinterest", RESUMO_A57, FATOS_A57)
        self.assertFalse(r["ok"])
        self.assertTrue(any("sem texto publicado" in e for e in r["erros"]),
                        r["erros"])

    def test_artigo_url_invalida_bloqueada(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["url"] = "https://exemplo.com/review-falso"
        r = gerar_post(artigo, "pinterest", RESUMO_A57, FATOS_A57)
        self.assertFalse(r["ok"])

    def test_linha_editada_com_fato_novo_bloqueada(self):
        post = post_pinterest_a57()
        post["texto"] += "\nE ainda vem com carregador de 65 W na caixa."
        resultado = validar_post(post, copy.deepcopy(ARTIGO_A57))
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("fato novo" in e for e in resultado["erros"]),
                        resultado["erros"])


class TestLinkEDisclosure(unittest.TestCase):
    def test_post_sem_link_bloqueado(self):
        post = post_pinterest_a57()
        post["link_destino"] = ""
        post["texto"] = post["texto"].replace(ARTIGO_A57["url"], "")
        resultado = validar_post(post, copy.deepcopy(ARTIGO_A57))
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("sem link" in e for e in resultado["erros"]),
                        resultado["erros"])

    def test_post_sem_disclosure_bloqueado(self):
        post = post_pinterest_a57()
        linhas = post["texto"].split("\n")
        self.assertTrue(linhas[0].startswith("#publicidade"))
        post["texto"] = "\n".join(linhas[1:])
        resultado = validar_post(post, copy.deepcopy(ARTIGO_A57))
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("disclosure" in e for e in resultado["erros"]),
                        resultado["erros"])

    def test_link_no_corpo_instagram_bloqueado(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["imagem"] = {"url": "https://exemplo.test/presskit.jpg",
                            "direitos_confirmados": True, "alt": "A57"}
        r = gerar_post(artigo, "instagram", RESUMO_A57, FATOS_A57)
        self.assertTrue(r["ok"], r.get("erros"))
        post = r["post"]
        post["texto"] = post["texto"].replace(
            "Link na bio — leia o review completo no site.",
            f"Leia aqui: {ARTIGO_A57['url']}")
        resultado = validar_post(post, artigo)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("link no corpo" in e for e in resultado["erros"]),
                        resultado["erros"])

    def test_instagram_sem_link_na_bio_bloqueado(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["imagem"] = {"url": "https://exemplo.test/presskit.jpg",
                            "direitos_confirmados": True, "alt": "A57"}
        r = gerar_post(artigo, "instagram", RESUMO_A57, FATOS_A57)
        post = r["post"]
        post["texto"] = post["texto"].replace("Link na bio — ", "")
        resultado = validar_post(post, artigo)
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("link na bio" in e for e in resultado["erros"]),
                        resultado["erros"])


class TestLimiteETamanho(unittest.TestCase):
    def test_post_acima_do_limite_bloqueado(self):
        # Pinterest: limite de 500 caracteres. Repetir um fato válido
        # estoura o limite sem inventar fato novo.
        fatos = FATOS_A57 * 9
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57, fatos)
        self.assertFalse(r["ok"])
        self.assertTrue(any("acima do limite" in e for e in r["erros"]),
                        r["erros"])

    def test_post_dentro_do_limite_ok(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                       FATOS_A57)
        self.assertTrue(r["ok"], r.get("erros"))
        self.assertLessEqual(len(r["post"]["texto"]), 500)


class TestRegrasD1D2D5(unittest.TestCase):
    def test_alegacao_teste_proprio_bloqueada(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["texto"] = TEXTO_A57 + " Testamos o aparelho por uma semana."
        r = gerar_post(artigo, "pinterest",
                       ["Testamos o aparelho por uma semana."], [])
        self.assertFalse(r["ok"])
        self.assertTrue(any("teste próprio" in e for e in r["erros"]),
                        r["erros"])

    def test_preco_sem_data_bloqueado(self):
        artigo = copy.deepcopy(ARTIGO_TCL)
        artigo["preco"] = {"valor": "R$ 2.131", "data_captura": "", "loja": "x"}
        r = gerar_post(artigo, "pinterest", RESUMO_TCL, FATOS_TCL)
        self.assertFalse(r["ok"])
        self.assertTrue(any("sem data de captura" in e for e in r["erros"]),
                        r["erros"])

    def test_preco_no_post_sem_preco_datado_bloqueado(self):
        post = post_pinterest_a57()
        post["texto"] += "\nSó R$ 2.298."
        resultado = validar_post(post, copy.deepcopy(ARTIGO_A57))
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("preço" in e for e in resultado["erros"]),
                        resultado["erros"])

    def test_nota_fora_de_0_10_bloqueada(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["nota"] = 11
        r = gerar_post(artigo, "pinterest", RESUMO_A57, FATOS_A57)
        self.assertFalse(r["ok"])

    def test_nota_diferente_do_artigo_bloqueada(self):
        post = post_pinterest_a57()
        post["texto"] = post["texto"].replace("8,5/10", "9,9/10")
        resultado = validar_post(post, copy.deepcopy(ARTIGO_A57))
        self.assertFalse(resultado["ok"])
        self.assertTrue(any("nota" in e for e in resultado["erros"]),
                        resultado["erros"])

    def test_imagem_sem_direitos_bloqueia_instagram(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "instagram", RESUMO_A57,
                       FATOS_A57)
        self.assertFalse(r["ok"])
        self.assertTrue(any("direitos" in e for e in r["erros"]), r.get("erros"))

    def test_hashtag_inventada_bloqueada(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                       FATOS_A57, hashtags=["MelhorCelularDoMundo"])
        self.assertFalse(r["ok"])
        self.assertTrue(any("hashtag" in e for e in r["erros"]), r.get("erros"))

    def test_rede_onda2_bloqueada(self):
        for rede in ("tiktok", "x", "youtube", "whatsapp", "linkedin"):
            r = gerar_post(copy.deepcopy(ARTIGO_A57), rede, RESUMO_A57,
                           FATOS_A57)
            self.assertFalse(r["ok"], rede)
            self.assertTrue(any("primeira onda" in e for e in r["erros"]),
                            r["erros"])

    def test_rede_desconhecida_bloqueada(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "orkut", RESUMO_A57, FATOS_A57)
        self.assertFalse(r["ok"])


class TestAgendamento(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "social_test.db")

    def tearDown(self):
        self.tmp.cleanup()

    def _post_instagram_valido(self):
        artigo = copy.deepcopy(ARTIGO_A57)
        artigo["imagem"] = {"url": "https://exemplo.test/presskit.jpg",
                            "direitos_confirmados": True, "alt": "A57"}
        r = gerar_post(artigo, "instagram", RESUMO_A57, FATOS_A57)
        assert r["ok"], r.get("erros")
        return r["post"], artigo

    def test_agendamento_sem_autorizacao_recusado(self):
        post, artigo = self._post_instagram_valido()
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T10:00:00",
                         autorizacao_explicita=False,
                         aprovacao={"revisor": "Reinaldo Mendes", "versao": "v1"},
                         db_path=self.db)
        self.assertFalse(r["ok"])
        self.assertIn("autorização explícita", r["erro"])

    def test_agendamento_sem_revisao_recusado(self):
        post, artigo = self._post_instagram_valido()
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T10:00:00",
                         autorizacao_explicita=True,
                         aprovacao=None,
                         db_path=self.db)
        self.assertFalse(r["ok"])
        self.assertIn("revisão humana", r["erro"])

    def test_agendamento_versao_diferente_recusado(self):
        post, artigo = self._post_instagram_valido()
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T10:00:00",
                         autorizacao_explicita=True,
                         aprovacao={"revisor": "Reinaldo Mendes", "versao": "v2"},
                         db_path=self.db)
        self.assertFalse(r["ok"])
        self.assertIn("versão", r["erro"])

    def test_agendamento_com_autorizacao_ok_agendar_nao_e_publicar(self):
        post, artigo = self._post_instagram_valido()
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T10:00:00",
                         autorizacao_explicita=True,
                         aprovacao={"revisor": "Reinaldo Mendes", "versao": "v1"},
                         db_path=self.db)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["status"], "agendado")
        self.assertIn("schedule_id", r)
        self.assertIn("manual", r["publicacao"])
        from mkt_flow_p0 import scheduler
        scheduler.DB_PATH = __import__("pathlib").Path(self.db)
        due = scheduler.get_due_posts("2026-12-11T10:00:00")
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]["status"], "agendado")
        self.assertEqual(due[0]["content_id"], post["id"])

    def test_agendamento_post_invalido_recusado(self):
        post, artigo = self._post_instagram_valido()
        post["texto"] += "\nBateria de 5.000 mAh."
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T10:00:00",
                         autorizacao_explicita=True,
                         aprovacao={"revisor": "Reinaldo Mendes", "versao": "v1"},
                         db_path=self.db)
        self.assertFalse(r["ok"])
        self.assertIn("inválido", r["erro"])

    def test_agendamento_limite_diario_instagram(self):
        post, artigo = self._post_instagram_valido()
        aprovacao = {"revisor": "Reinaldo Mendes", "versao": "v1"}
        for i in range(5):
            r = agendar_post(post, artigo, "instagram",
                             agendado_para=f"2026-12-11T1{i}:00:00",
                             autorizacao_explicita=True,
                             aprovacao=aprovacao, db_path=self.db)
            self.assertTrue(r["ok"], (i, r))
        r = agendar_post(post, artigo, "instagram",
                         agendado_para="2026-12-11T18:00:00",
                         autorizacao_explicita=True,
                         aprovacao=aprovacao, db_path=self.db)
        self.assertFalse(r["ok"])
        self.assertIn("limite diário", r["erro"])


class TestHashtagSemDuplicata(unittest.TestCase):
    def test_marca_nao_duplica_quando_ja_listada(self):
        r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57, FATOS_A57,
                       hashtags=["ConexoTech", "GalaxyA57"])
        self.assertTrue(r["ok"], r.get("erros"))
        texto = r["post"]["texto"]
        self.assertEqual(texto.count("#ConexoTech"), 1)
        self.assertIn("#GalaxyA57", texto)

    def test_cta_segue_o_genero(self):
        artigo = dict(copy.deepcopy(ARTIGO_A57), genero="noticia")
        r = gerar_post(artigo, "pinterest", RESUMO_A57, FATOS_A57, hashtags=["Samsung"])
        self.assertTrue(r["ok"], r.get("erros"))
        self.assertIn("Leia a matéria completa:", r["post"]["texto"])


if __name__ == "__main__":
    unittest.main()
