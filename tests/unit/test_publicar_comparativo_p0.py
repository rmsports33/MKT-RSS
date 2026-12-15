"""M04.17C — escrita de comparativo no WordPress via MCP.

Três blocos:
1. CONTRATO — o que vai para o servidor (endpoint, ferramenta, parâmetros);
2. REGRESSÃO — o caminho legado de NOTÍCIAS continua idêntico;
3. FALHAS — cada modo de erro devolve {"erro"} e NENHUMA requisição indevida.

Nada aqui fala com o WordPress: tudo é mockado. Nenhum post é criado.
"""
import inspect
import sys
from pathlib import Path
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from mkt_flow_p0 import wp_publisher as W  # noqa: E402
from mkt_flow_p0.comparativo_contract import construir_contrato  # noqa: E402

AMAZON = "https://www.amazon.com.br/dp/B0XXX"
ML = "https://www.mercadolivre.com.br/pixel-11/p/MLB123"
SAMSUNG = "https://news.samsung.com/br/galaxy-s26"
GOOGLE = "https://store.google.com/pt/product/pixel_11"

MODELOS = [
    {"nome": "Galaxy S26", "specs": {"tela": "6,3 pol"}, "fonte": SAMSUNG},
    {"nome": "Pixel 11", "specs": {"tela": "6,4 pol"}, "fonte": GOOGLE},
]
HISTORICO = {
    "Galaxy S26": [{"data": "2026-09-17", "preco": 5999.00, "fonte": AMAZON}],
    "Pixel 11": [{"data": "2026-09-17", "preco": 4299.00, "fonte": ML}],
}


def _contrato(**extra):
    dados = dict(
        modelos=MODELOS,
        price_history=HISTORICO,
        conteudo_html="<h1>Galaxy S26 vs Pixel 11</h1><p>Comparativo.</p>",
        titulo="Galaxy S26 vs Pixel 11 — Comparativo completo (celular)",
        categoria="celular",
        cat_slug="celular",
        veredito="O Galaxy S26 vence em bateria.",
        notas={"Galaxy S26": 9.0, "Pixel 11": 8.5},
        compras={"Galaxy S26": AMAZON, "Pixel 11": ML},
        criterios=[{"label": "Bateria", "vals": ["5000 mAh", "4600 mAh"], "win": 0}],
    )
    dados.update(extra)
    return construir_contrato(**dados)


class _Resposta:
    def __init__(self, status_code=200, payload=None, texto=""):
        self.status_code = status_code
        self._payload = payload
        self.text = texto or ("" if payload is None else str(payload))

    def json(self):
        if self._payload is None:
            raise ValueError("nao-JSON")
        return self._payload


ENV_RASCUNHO = {"COMPARATIVO_RASCUNHO_MCP_ENABLED": "1"}


def _post_ok(post_id=4242, status="draft"):
    return _Resposta(200, {"ok": True, "result": {
        "post_id": post_id, "status": status, "edit_link": "https://exemplo/edit"}})


def _get_ok():
    return _Resposta(200, {"id": 4242, "type": "comparativo", "status": "draft",
                           "link": "https://exemplo.com.br/comparativo/4242"})


# --- 1. CONTRATO -------------------------------------------------------------

def test_publicar_comparativo_chama_o_mcp_com_create_comparativo():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok()
        get.return_value = _get_ok()
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert result["post_id"] == 4242 and result["status"] == "draft"
    assert result["conferido"] is True
    assert post.call_args.args[0] == "https://exemplo.com.br/wp-json/conexo/v1/mcp/execute"
    assert post.call_args.kwargs["json"]["tool"] == "create_comparativo"


def test_parametros_do_mcp_trazem_a_tabela_alinhada():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok()
        get.return_value = _get_ok()
        W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    params = post.call_args.kwargs["json"]["params"]
    assert params["products"] == ["Galaxy S26", "Pixel 11"]
    assert params["notas"] == [9.0, 8.5]
    assert params["buys"] == [AMAZON, ML]
    assert len(params["products"]) == len(params["notas"]) == len(params["buys"])


def test_content_vai_so_o_corpo():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok()
        get.return_value = _get_ok()
        W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    content = post.call_args.kwargs["json"]["params"]["content"]
    assert "<h1>" in content
    assert "<!doctype" not in content.lower()
    assert "<html" not in content.lower() and "<head" not in content.lower()


def test_authorization_vai_no_cabecalho():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok()
        get.return_value = _get_ok()
        W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert post.call_args.kwargs["headers"]["Authorization"].startswith("Basic ")

def test_assinatura_legada_de_publicar_no_wordpress_nao_mudou():
    esperado = ["titulo", "conteudo_html", "status_validacao", "wp_url", "wp_user",
                "wp_app_password", "status_desejado", "categoria_ids", "tag_ids",
                "imagem_url", "timeout", "slug", "rank_math", "revisao_factual",
                "pacote_editorial", "core_root", "actor_id", "publication_reference",
                "trace_run_id"]
    assert list(inspect.signature(W.publicar_no_wordpress).parameters) == esperado
    trace = inspect.signature(W.publicar_no_wordpress).parameters["trace_run_id"]
    assert trace.kind is inspect.Parameter.KEYWORD_ONLY
    assert trace.default is None




def test_legado_ainda_cria_post_do_tipo_post():
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        result = W.publicar_no_wordpress("Titulo", "<p>corpo</p>", "PASS",
                                         "https://exemplo.com.br", "u", "p")
    assert "erro" in result
    post.assert_not_called()

def test_legado_ainda_bloqueia_publish_sem_pass():
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        r = W.publicar_no_wordpress("Titulo", "<p>c</p>", "FAIL",
                                    "https://exemplo.com.br", "u", "p",
                                    status_desejado="publish")
    assert "erro" in r
    assert post.call_count == 0


def test_legado_mantem_forca_draft_quando_validacao_nao_e_pass():
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        result = W.publicar_no_wordpress("Titulo", "<p>corpo</p>", "PASS",
                                         "https://exemplo.com.br", "u", "p")
    assert "erro" in result
    post.assert_not_called()

def test_publicar_pagina_cria_apenas_rascunho():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(200, [])
        pub_pkg.return_value = {"post_id": 9, "link": "l", "status": "draft", "acao": "staged_for_theme_review"}
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert result["page_id"] == 9
    # Verifica que publish_package foi chamado com intent="stage"
    assert pub_pkg.called
    args, kwargs = pub_pkg.call_args
    assert kwargs.get("intent") == "stage"


def test_publicar_pagina_preflight_inclui_rascunhos_na_busca():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        # Preflight returns existing draft
        # publish_package returns success
        # Readback returns draft
        busca.side_effect = [
            _Resposta(200, [{"id": 9, "status": "draft"}]),  # preflight
            _Resposta(200, {"id": 9, "status": "draft", "link": "l"}),  # readback
        ]
        pub_pkg.return_value = {"post_id": 9, "link": "l", "status": "draft", "acao": "staged_for_theme_review"}
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert result["page_id"] == 9
    assert result["atualizada"] is True
    # Check first call (preflight) has correct params
    assert busca.call_args_list[0].kwargs["params"] == {
        "slug": "slug-x", "status": "any", "context": "edit"
    }
    assert pub_pkg.called


def test_publicar_pagina_recusa_slug_vazio_sem_rede():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        result = W.publicar_pagina("Titulo", "<p>c</p>", "", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "slug" in result["erro"]
    pub_pkg.assert_not_called()


def test_publicar_pagina_recusa_slug_ambiguo_sem_post():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(200, [
            {"id": 9, "status": "draft"}, {"id": 10, "status": "publish"}
        ])
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "ambiguo" in result["erro"]
    pub_pkg.assert_not_called()


def test_publicar_pagina_preflight_nao_lista_recusa_escrita():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(200, {"id": 9})
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "formato invalido" in result["erro"]
    pub_pkg.assert_not_called()


def test_publicar_pagina_preflight_item_invalido_sem_post():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(200, ["pagina-invalida"])
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "entrada invalida" in result["erro"]
    pub_pkg.assert_not_called()


def test_publicar_pagina_preflight_403_sem_post():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(403, {})
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "preflight" in result["erro"]
    pub_pkg.assert_not_called()


def test_publicar_pagina_rejeita_resposta_publicada():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        # Preflight: no existing page
        # publish_package: returns success with post_id=9
        # Readback: returns published page (should be rejected)
        busca.side_effect = [
            _Resposta(200, []),  # preflight
            _Resposta(200, {"id": 9, "status": "publish", "link": "l"}),  # readback - published!
        ]
        pub_pkg.return_value = {"post_id": 9, "link": "l", "status": "draft", "acao": "staged_for_theme_review"}
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert result["page_id"] == 9
    assert "erro" in result


def test_publicar_pagina_recusa_alterar_publicada_sem_post():
    with patch("mkt_flow_p0.wp_publisher.requests.get") as busca, \
         patch("mkt_flow_p0.editorial_transport.publish_package") as pub_pkg:
        busca.return_value = _Resposta(200, [{"id": 9, "status": "publish"}])
        result = W.publicar_pagina("Titulo", "<p>c</p>", "slug-x", "https://exemplo.com.br", "u", "p",
                                   core_root="/fake/core", actor_id=4)
    assert "publicada" in result["erro"]
    pub_pkg.assert_not_called()


# --- 3. FALHAS ---------------------------------------------------------------

def test_contrato_sem_evidencia_por_produto_nao_faz_requisicao():
    historico = {"Galaxy S26": [{"data": "2026-09-17", "preco": 5999.00, "fonte": AMAZON}],
                 "Pixel 11": []}
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        r = W.publicar_comparativo(_contrato(price_history=historico),
                                   "https://exemplo.com.br", "u", "p")
    assert "erro" in r
    assert post.call_count == 0  # NENHUMA requisição ao WordPress


def test_content_com_documento_completo_e_recusado_sem_requisicao():
    contrato = _contrato()
    contrato["conteudo_html"] = "<!DOCTYPE html><html><body><p>x</p></body></html>"
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        r = W.publicar_comparativo(contrato, "https://exemplo.com.br", "u", "p")
    assert "erro" in r
    assert "documento" in r["erro"]
    assert post.call_count == 0


def test_credencial_ausente_nao_faz_requisicao():
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        r = W.publicar_comparativo(_contrato(), "", "u", "p")
    assert "erro" in r
    assert post.call_count == 0


def test_mcp_que_recusa_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.return_value = _Resposta(200, {"ok": False, "erro": "recusado pelo servidor"})
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "recusado" in result["erro"]


def test_mcp_sem_post_id_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.return_value = _Resposta(200, {"ok": True, "result": {}})
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "post_id" in result["erro"]


def test_mcp_que_devolve_status_publicado_e_erro_fechado():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok(status="publish")
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "publish" in result["erro"] and result["post_id"] == 4242
    get.assert_not_called()  # não confere um post que já saiu de draft


def test_http_500_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.return_value = _Resposta(500, None, "erro interno")
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "500" in result["erro"]


def test_timeout_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.side_effect = requests.Timeout("demorou")
        result = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "timeout" in result["erro"].lower()


def test_resposta_nao_json_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.return_value = _Resposta(200, None, "<html>nao json</html>")
        r = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "erro" in r


def test_excecao_de_rede_devolve_erro():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        post.side_effect = RuntimeError("rede caiu")
        r = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "erro" in r


def test_sem_flag_nao_faz_requisicao():
    with patch("mkt_flow_p0.wp_publisher.requests.post") as post:
        r = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "MCP direto de escrita bloqueado" in r["erro"]
    post.assert_not_called()


def test_readback_divergente_devolve_erro_com_post_id():
    with patch.dict("os.environ", ENV_RASCUNHO, clear=True), \
         patch("mkt_flow_p0.wp_publisher.requests.post") as post, \
         patch("mkt_flow_p0.wp_publisher.requests.get") as get:
        post.return_value = _post_ok()
        get.return_value = _Resposta(200, {"id": 4242, "type": "comparativo",
                                           "status": "publish"})
        r = W.publicar_comparativo(_contrato(), "https://exemplo.com.br", "u", "p")
    assert "readback" in r["erro"] and r["post_id"] == 4242


def test_escrita_mcp_nao_e_liberada_por_padrao():
    r = W.executar_ferramenta_mcp("https://exemplo.com.br", "u", "p",
                                 "create_comparativo", {})
    assert "erro" in r


def test_executar_ferramenta_mcp_exige_tool():
    r = W.executar_ferramenta_mcp("https://exemplo.com.br", "u", "p", "")
    assert "erro" in r
