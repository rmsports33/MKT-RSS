"""
Testes do redator (LLM sempre injetado/mockado — zero custo)
pytest redator-artigo-blogs/tests -v
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.generator.render import (
    _sanitizar_llm_html, _remover_alusao_teste, _detectar_hallucination,
    montar_tabela_specs, montar_pagina, gerar_comparativo,
    montar_bloco_video, videoobject_jsonld, _dados_grafico,
    _sumario, _faq, _figura_produto, _revisar_secoes, _video_da_ficha,
    _frase_metodo, _bloco_criterios, _bloco_recomendacao, _bloco_links_internos,
    _detectar_atribuicao,
)
from src.generator.prompt import montar_system_prompt


TEST_EDITORIAL_BRIEF = {
    "genre": "comparativo",
    "reader": "Leitores que precisam interpretar documentação técnica disponível.",
    "need": "Identificar consequências e limites dos fatos fornecidos nas fontes.",
    "angle": "Distinguir informação documentada de hipótese ainda não demonstrada.",
    "contribution": "Explicar critérios práticos sustentados pelos documentos fornecidos.",
    "limits": "Não inventar testes próprios, preços, medições ou experiências de uso."
}


def _modelos():
    return [
        {"nome": "Fone A", "specs": {"bateria.mah": "5000", "peso.g": "200"}, "fonte": "fab A"},
        {"nome": "Fone B", "specs": {"bateria.mah": "4000", "peso.g": "180"}, "fonte": "fab B"},
    ]


def test_prompt_tem_regras():
    s = montar_system_prompt("celular")
    assert "não informado" in s and "bancada" in s


def test_prompt_nao_manda_placeholder_em_texto():
    s = montar_system_prompt("celular")
    assert "não informada" in s and "qualquer" in s and "inches" in s


def test_sanitiza_e_filtra_fonte():
    h = _sanitizar_llm_html("## T\nTexto **forte** [fonte: fab A] [fonte: blog X]", ["fab A"])
    assert "<h2>" in h and "<strong>forte</strong>" in h
    assert "[fonte: fab A]" not in h and "blog X" not in h
    assert '<sup class="fonte-ref">[1]</sup>' in h and "fonte-list" in h


def test_fonte_nao_permitida_sai_por_completo():
    h = _sanitizar_llm_html("Texto [fonte: blog X]", ["fab A"])
    assert "fonte-list" not in h and "blog X" not in h and "fab A" not in h


def test_placeholder_marcador_eh_removido():
    h = _sanitizar_llm_html("## T\n[TABELA INSERIDA]\nTexto real [FOTO: galeria] aqui.")
    assert "[TABELA INSERIDA]" not in h and "[FOTO: galeria]" not in h
    assert "Texto real" in h and "aqui" in h and "<p>[]</p>" not in h


def test_tabela_hr_e_h2():
    h = _sanitizar_llm_html("## T\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n—\n\nTexto")
    assert h.count("<table") == 1 and "<th>a</th>" in h and "<td>1</td>" in h
    assert "<hr>" in h and "<p>---</p>" not in h and "<p>—</p>" not in h


def test_remove_bancada():
    t = _remover_alusao_teste("Testamos em bancada e gostamos. Boa bateria.")
    assert "bancada" not in t.lower() and "Boa bateria" in t


def test_detecta_numero_fora_das_specs():
    specs = {"bateria.mah": "5000"}
    sus = _detectar_hallucination("Bateria 5000 mAh e tela de 120 Hz.", specs)
    assert any("120" in s for s in sus) and not any("5000" in s for s in sus)


def test_detecta_token_spec_fora():
    specs = {"gpu": "Adreno 610", "armazenamento.tipo": "UFS 2.2"}
    sus = _detectar_hallucination("GPU Adreno 618 com UFS 3.0 e Snapdragon 685.", specs)
    assert any("Adreno 618" in s for s in sus)
    assert any("UFS 3.0" in s for s in sus)
    assert any("685" in s for s in sus)  # 685 também não está neste dict
    sus2 = _detectar_hallucination("GPU Adreno 610 com UFS 2.2.", specs)
    assert sus2 == []


def test_tabela_e_pagina():
    tab = montar_tabela_specs(_modelos())
    assert "Bateria (mAh)" in tab and "bateria.mah" not in tab
    assert "5000" in tab and "compare-table" in tab
    pag = montar_pagina("Fone A vs Fone B — Comparativo", "desc", _modelos(), "audio", "<p>corpo</p>")
    assert '"@type": "Article"' in pag and "adsense-top" in pag and "<h1>" in pag


def test_tabela_rotulo_desconhecido_fica_cru():
    tab = montar_tabela_specs([{"nome": "X", "specs": {"chave_nova": "1"}}])
    assert "chave_nova" in tab


def test_tabela_sem_valor_sai_em_dash():
    tab = montar_tabela_specs([
        {"nome": "A", "specs": {"peso.g": "200"}},
        {"nome": "B", "specs": {}},
    ])
    assert "200" in tab and "—" in tab and "não informado" not in tab


def test_grafico_escondido_sem_preco():
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>")
    assert "price-history" not in pag


def test_grafico_com_preco_tem_fallback():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": 1500.5}]}
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert "price-history" in pag and "price-fallback" in pag and "1.500,50" in pag
    assert "R$ 1500.5" not in pag


def test_preco_formatado_ptbr_e_sem_none():
    hist = {
        "Fone A": [
            {"data": "2026-09-01", "preco": 1500.5},
            {"data": "2026-09-02", "preco": 3000},
        ],
        "Fone B": [{"data": "2026-09-01", "preco": None}],
    }
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert "1.500,50" in pag and "3.000,00" in pag
    assert "R$ None" not in pag


def test_grafico_usa_numeros_e_eixo_de_todos_os_modelos():
    hist = {
        "Fone A": [{"data": "2026-09-02", "preco": "R$ 1.500,00"},
                   {"data": "2026-09-01", "preco": "R$ 1.400,00"}],
        "Fone B": [{"data": "2026-09-01", "preco": 1300}],
    }
    dados = _dados_grafico(hist)
    assert dados["labels"] == ["2026-09-01", "2026-09-02"]
    assert dados["datasets"][0]["data"] == [1400.0, 1500.0]
    assert dados["datasets"][1]["data"] == [1300.0, None]


def test_grafico_na_pagina_serializa_numero():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": "R$ 1.500,00"}]}
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert '"data": [1500.0]' in pag
    assert '"R$ 1.500,00"' not in pag  # o valor cru não vai para o Chart.js


def test_jsonld_produto_tem_oferta_de_preco_datado():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": 1500.5,
                        "fonte": "https://loja.example/p"}]}
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert '"@type": "Product"' in pag and '"price": 1500.5' in pag
    assert '"priceCurrency": "BRL"' in pag and '"url": "https://loja.example/p"' in pag
    assert "availability" not in pag  # disponibilidade não é inventada


def test_jsonld_nao_quebra_com_nome_com_aspas_e_script():
    modelos = [{"nome": 'Fone "X" </script>', "specs": {}},
               {"nome": "Fone B", "specs": {}}]
    pag = montar_pagina("t", "d", modelos, "audio", "<p>x</p>")
    assert '\\u003c/script>' in pag
    assert pag.count("</script>") == 1  # só o fechamento do próprio JSON-LD


def test_preco_string_ptbr_normalizada():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": "1.600,00"}]}
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert "1.600,00" in pag


def test_grafico_preco_nulo_nao_gera_secao():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": None}]}
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert "price-history" not in pag


def test_titulo_usa_marca():
    pag = montar_pagina("Fone A vs Fone B — Comparativo", "desc", _modelos(), "audio", "<p>corpo</p>")
    assert "| ConexoTech" in pag and "| Redator" not in pag
    assert "Reinaldo Mendes" in pag
    assert "Redação ConexoTech" not in pag


def test_gerar_comparativo_injetado():
    def fake_llm(system, payload):
        assert "specs_PASS" in payload
        return "## TL;DR\nFone A tem bateria maior. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "Fone A vs Fone B" in r["titulo"] and r["provedor"] == "injetado"
    assert r["auditoria"]["fontes"] == ["fab A", "fab B"]


def test_sem_specs_vira_nao_informado():
    tab = montar_tabela_specs([{"nome": "X", "specs": {}}])
    assert tab == ""


def _video_ok():
    return {"youtube_id": "dQw4w9WgXcQ", "titulo": "Review Fone A",
            "canal": "Canal Tech", "resumo": "Resumo do vídeo.",
            "pontos": ["Bateria dura o dia", "Tela ótima"], "duracao": "8:32"}


def test_video_id_invalido_retorna_vazio():
    for ruim in ["", "abc", "curto123", "longo Demais1234567890",
                 "com espaço12", "https://youtu.be/dQw4w9WgXcQ"]:
        assert montar_bloco_video({"youtube_id": ruim}) == ""
        assert videoobject_jsonld({"youtube_id": ruim}) == ""
    assert montar_bloco_video({}) == ""
    assert montar_bloco_video(None) == ""
    assert videoobject_jsonld({"youtube_id": "abc"}) == ""


def test_bloco_video_tem_facade_e_credito():
    b = montar_bloco_video(_video_ok())
    assert "O que dizem os reviews em vídeo" in b
    assert "youtube-nocookie" in b and "i.ytimg.com/vi/dQw4w9WgXcQ" in b
    assert "Canal Tech" in b and "watch?v=dQw4w9WgXcQ" in b
    assert "Bateria dura o dia" in b
    assert "<iframe" not in b and 'src="https://www.youtube' not in b


def test_tabela_ignora_youtube_id():
    tab = montar_tabela_specs([{"nome": "X", "specs": {"bateria.mah": "5000", "youtube_id": "dQw4w9WgXcQ"}}])
    assert "youtube_id" not in tab and "Bateria (mAh)" in tab


def test_tabela_ignora_todos_campos_youtube():
    tab = montar_tabela_specs([{"nome": "X", "specs": {"bateria.mah": "5000", "youtube_id": "dQw4w9WgXcQ",
        "youtube_titulo": "Review", "youtube_canal": "Canal", "youtube_resumo": "R"}}])
    assert "youtube" not in tab.lower() and "Review" not in tab and "Bateria (mAh)" in tab


def test_pagina_sem_video_sem_videoobject():
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>")
    assert "VideoObject" not in pag and "video-review" not in pag


def test_pagina_com_video_tem_videoobject_e_bloco():
    pag = montar_pagina("A vs B", "d", _modelos(), "audio", "<p>x</p>", video=_video_ok())
    assert '"@type": "VideoObject"' in pag and "video-review" in pag
    assert "uploadDate" not in pag  # não inventa o que não sabe


def test_gerar_comparativo_com_video_registra_auditoria():
    def fake_llm(system, payload):
        assert payload["video_review"]["youtube_id"] == "dQw4w9WgXcQ"
        return "## Resumo\nTexto. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, video=_video_ok(), editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["auditoria"]["video_id"] == "dQw4w9WgXcQ"
    assert "video-review" in r["html"]


def test_prompt_menciona_video():
    s = montar_system_prompt("celular")
    assert "VIDEO_REVIEW" in s and "assistido" in s


def test_prompt_regras_p0p1():
    s = montar_system_prompt("celular")
    assert "data_lancamento" in s and "+12 meses" in s
    assert "data de captura" in s
    assert "melhor do mercado" in s


def test_gate_bloqueia_spec_fora_da_ficha():
    def fake_llm(system, payload):
        return "## Resumo\nCom GPU 4-core e Adreno 618. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" in r and "BLOQUEADO" in r["erro"]
    assert "html" not in r and r["bloqueio_specs"]


def test_gate_override_forcar_libera_com_registro():
    def fake_llm(system, payload):
        return "## Resumo\nCom GPU 4-core. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, forcar=True, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "html" in r and r["auditoria"]["forcar"] is True


def test_gate_texto_limpo_passa():
    def fake_llm(system, payload):
        return "## Resumo\nBateria maior e preço R$ 1.709 em 19/09/2026. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "html" in r and "erro" not in r


def test_prosa_placeholder_removida():
    from src.generator.render import _sanitizar_llm_html
    h = _sanitizar_llm_html("## T\nA tabela será inserida automaticamente neste ponto.\nTexto. [fonte: fab A]",
                            ["fab A"])
    assert "será inserida automaticamente" not in h and "Texto." in h


def _modelos_com_video():
    return [
        {"nome": "Fone A", "specs": {"bateria.mah": "5000", "youtube_id": "dQw4w9WgXcQ",
         "youtube_titulo": "Review Fone A", "youtube_canal": "Canal Tech"}, "fonte": "fab A"},
        {"nome": "Fone B", "specs": {"bateria.mah": "4000"}, "fonte": "fab B"},
    ]


def test_video_automatico_vem_da_ficha():
    def fake_llm(system, payload):
        assert payload["video_review"]["youtube_id"] == "dQw4w9WgXcQ"
        return "## Resumo\nTexto. [fonte: fab A]"
    r = gerar_comparativo(_modelos_com_video(), "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["auditoria"]["video_id"] == "dQw4w9WgXcQ"
    assert "video-review" in r["html"] and "Canal Tech" in r["html"]


def test_video_explicito_vence_o_da_ficha():
    def fake_llm(system, payload):
        return "## Resumo\nTexto. [fonte: fab A]"
    outro = {"youtube_id": "ABCDEFGHIJK", "titulo": "Outro", "canal": "Outro Canal"}
    r = gerar_comparativo(_modelos_com_video(), "audio", chamar_llm=fake_llm, video=outro, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["auditoria"]["video_id"] == "ABCDEFGHIJK"
    assert "Outro Canal" in r["html"]


def test_video_da_ficha_prioriza_pt_e_depois_views():
    modelos = [
        {"nome": "A", "specs": {"youtube_id": "aaaaaaaaaaa",
                                "youtube_titulo": "Full review", "youtube_views": "9000000"}},
        {"nome": "B", "specs": {"youtube_id": "bbbbbbbbbbb",
                                "youtube_titulo": "Análise do produto", "youtube_views": "1000"}},
    ]
    assert _video_da_ficha(modelos)["youtube_id"] == "bbbbbbbbbbb"  # PT vence
    modelos[0]["specs"]["youtube_titulo"] = "Análise em português"
    modelos[0]["specs"]["youtube_views"] = "5000"
    assert _video_da_ficha(modelos)["youtube_id"] == "aaaaaaaaaaa"  # entre PT, mais views


def test_ficha_sem_video_nao_cria_bloco():
    def fake_llm(system, payload):
        assert payload["video_review"] == {}
        return "## Resumo\nTexto. [fonte: fab A]"
    r = gerar_comparativo(_modelos(), "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert r["auditoria"]["video_id"] == ""
    assert "video-review" not in r["html"]


def test_datas_lancamento_vai_ao_payload_e_nao_vaza_na_tabela():
    modelos = [
        {"nome": "Fone A", "specs": {"bateria.mah": "5000"}, "fonte": "fab A",
         "data_lancamento": "2024-01"},
        {"nome": "Fone B", "specs": {"bateria.mah": "4000"}, "fonte": "fab B"},
    ]
    def fake_llm(system, payload):
        assert payload["datas_lancamento"] == {"Fone A": "2024-01"}
        return "## Resumo\nTexto. [fonte: fab A]"
    r = gerar_comparativo(modelos, "audio", chamar_llm=fake_llm, editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "html" in r and "2024-01" not in r["html"]


def test_normaliza_qualquer_nao_informado():
    h = _sanitizar_llm_html("Bateria não informada. Preço não informado. Sem informação adicional. [fonte: fab A]",
                            ["fab A"])
    assert "não informado" not in h.lower() and "não informada" not in h.lower()
    assert h.count("não divulgado pela fabricante") == 2
    assert "Sem informação adicional" in h


def test_prompt_regra_10_contagem_camera():
    s = montar_system_prompt("celular")
    assert "tripla" in s and "única" in s


def test_prompt_nao_pede_faq_ao_llm():
    assert "NÃO escreva seção de FAQ" in montar_system_prompt("celular")


def test_prompt_regras_do_modelo_unico():
    s = montar_system_prompt("celular")
    assert "conclusão provisória" in s and "NÃO serve" in s


def test_maximo_tres_produtos():
    modelos = [{"nome": f"Fone {i}", "specs": {"bateria.mah": "5000"},
                "fonte": "fab A"} for i in range(4)]
    r = gerar_comparativo(modelos, "audio",
                          chamar_llm=lambda s, p: "## R\nTexto. [fonte: fab A]",
                          editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "erro" in r and "3 produtos" in r["erro"]


def test_frase_de_metodo_declara_o_que_nao_foi_feito():
    texto = _frase_metodo(_modelos(), {"Fone A": [{"data": "2026-09-01", "preco": 10}]})
    assert "Análise documental" in texto
    assert "não foram testados em mãos" in texto
    assert "preços datados" in texto


def test_veredito_por_criterio_nomeia_vencedor_e_valores():
    html = _bloco_criterios(_modelos(), [{"label": "Bateria",
                                          "vals": ["5000", "4000"], "win": 0}])
    assert "Veredito por critério" in html
    assert "vence Fone A" in html and "5000" in html and "Fone B: 4000" in html


def test_veredito_por_criterio_com_win_invalido_nao_destaca():
    html = _bloco_criterios(_modelos(), [{"label": "Bateria",
                                          "vals": ["5000", "4000"], "win": 9}])
    assert "vence" not in html and "Fone A: 5000" in html


def test_recomendacao_condicional_escapada():
    html = _bloco_recomendacao("Para quem <precisa> de bateria: Fone A.")
    assert "Recomendação condicional" in html
    assert "&lt;precisa&gt;" in html and "<precisa>" not in html


def test_links_internos_maximo_tres_e_so_https():
    links = [{"titulo": f"Post {i}", "url": f"https://conexotech.com.br/{i}"}
             for i in range(5)]
    links.append({"titulo": "Ruim", "url": "javascript:alert(1)"})
    html = _bloco_links_internos(links)
    assert html.count("<li>") == 3 and "javascript" not in html
    assert _bloco_links_internos([{"titulo": "Ruim", "url": "javascript:x"}]) == ""


def test_pagina_inclui_modelo_editorial_quando_recebe_campos():
    pag = montar_pagina(
        "A vs B", "d", _modelos(), "audio", "<h2>Um</h2><p>x</p>",
        criterios=[{"label": "Bateria", "vals": ["5000", "4000"], "win": 0}],
        recomendacao="Para bateria: Fone A.",
        links_internos=[{"titulo": "Outro", "url": "https://x.example/y"}])
    assert "Método:" in pag and "Veredito por critério" in pag
    assert "Recomendação condicional" in pag and "Leia também" in pag


def test_atribuicao_errada_aponta_modelo_correto():
    modelos = {"Fone A": {"gpu": "Adreno 610"}, "Fone B": {"gpu": "Adreno 618"}}
    achados = _detectar_atribuicao("O Fone A tem GPU Adreno 618.", modelos)
    assert any("Fone A" in a and "Fone B" in a for a in achados)
    assert _detectar_atribuicao("O Fone A tem GPU Adreno 610.", modelos) == []


def test_jsonld_usa_imagem_com_credito_quando_fornecida():
    modelos = [
        {"nome": "A", "specs": {}, "imagem": {
            "url": "https://fab.example/a.jpg", "credito": "Fab/Divulgação"}},
        {"nome": "B", "specs": {}},
    ]
    pag = montar_pagina("t", "d", modelos, "audio", "<p>x</p>")
    assert '"image": "https://fab.example/a.jpg"' in pag


def test_grafico_carrega_chart_com_defer_e_inicializa_no_dom():
    hist = {"Fone A": [{"data": "2026-09-01", "preco": 10}]}
    pag = montar_pagina("t", "d", _modelos(), "audio", "<p>x</p>", price_history=hist)
    assert "chart.js@4." in pag
    assert 'integrity="sha384-' in pag
    assert 'crossorigin="anonymous"' in pag
    assert "defer" in pag
    assert "DOMContentLoaded" in pag


def test_rotulos_de_novas_categorias():
    tab = montar_tabela_specs([{"nome": "X", "specs": {
        "processador": "i7", "autonomia.h": "10"}}])
    assert "Processador" in tab and "Autonomia (h)" in tab


def test_prompt_tem_guia_por_categoria():
    assert "teclado" in montar_system_prompt("notebook").lower()
    assert "curva de resposta" in montar_system_prompt("audio").lower()


def test_titulo_gerado_evita_metalinguagem():
    r = gerar_comparativo(_modelos(), "audio",
                          chamar_llm=lambda s, p: "## R\nTexto. [fonte: fab A]",
                          editorial_brief=TEST_EDITORIAL_BRIEF)
    assert "Comparativo completo" not in r["titulo"] and "qual escolher" in r["titulo"]


def test_sumario_da_id_e_evita_colisao():
    html_com_ids, nav = _sumario("<h2>Tela e Bateria</h2><p>x</p><h2>Tela e Bateria</h2>")
    assert 'id="tela-e-bateria"' in html_com_ids
    assert 'id="tela-e-bateria-2"' in html_com_ids
    assert 'href="#tela-e-bateria"' in nav and nav.count("<li>") == 2


def test_faq_so_com_diferenca_verificavel_e_preco_datado():
    modelos = [{"nome": "A", "specs": {"bateria.mah": "5000", "peso.g": "200"}},
               {"nome": "B", "specs": {"bateria.mah": "4000", "peso.g": "200"}}]
    hist = {"A": [{"data": "2026-09-01", "preco": "R$ 1.500,00"}]}
    perguntas = _faq(modelos, hist)
    textos = " ".join(p for p, _ in perguntas).lower()
    assert "bateria" in textos
    assert "peso" not in textos  # valor igual não gera pergunta
    assert any("preço do A" in p for p, _ in perguntas)


def test_faq_jsonld_entra_na_pagina_quando_ha_pergunta():
    modelos = [{"nome": "A", "specs": {"bateria.mah": "5000"}},
               {"nome": "B", "specs": {"bateria.mah": "4000"}}]
    pag = montar_pagina("A vs B", "d", modelos, "audio", "<p>x</p>")
    assert '"@type": "FAQPage"' in pag and "Perguntas frequentes" in pag


def test_imagem_so_com_url_https_e_credito():
    ok = {"nome": "A", "imagem": {"url": "https://fab.example/a.jpg",
                                 "credito": "Fab/Divulgação"}}
    figura = _figura_produto(ok)
    assert "figcaption" in figura and "Fab/Divulgação" in figura
    assert _figura_produto({"nome": "A", "imagem": {"url": "http://x/a.jpg", "credito": "X"}}) == ""
    assert _figura_produto({"nome": "A", "imagem": {"url": "https://x/a.jpg"}}) == ""
    # og_image coletado automaticamente nunca vira imagem publicada
    assert _figura_produto({"nome": "A", "og_image": "https://x/a.jpg"}) == ""


def test_revisao_aponta_pendencias_sem_reescrever():
    ruim = _revisar_secoes("<h2>Um</h2><p>texto</p>", ["fab A"])
    assert ruim["ok"] is False
    assert any("poucas seções" in p for p in ruim["pendencias"])
    assert any("nenhuma citação" in p for p in ruim["pendencias"])
    bom = _revisar_secoes(
        '<h2>a</h2><h2>b</h2><h2>c</h2><sup class="fonte-ref">[1]</sup>', ["fab A"])
    assert bom["ok"] is True and bom["pendencias"] == []
