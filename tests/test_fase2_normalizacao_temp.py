"""Teste rápido da Fase 2 - Normalização WP."""
from mkt_flow_p0.editorial_wp_normalize import (
    normalizar_conteudo_wp,
    calcular_wp_content_sha256,
    extrair_post_content,
    comparar_conteudo_wp,
    converter_markdown_para_html_comparacao,
)


def test_normalizacao_remove_atributos_wp():
    html_wp = '<p class="paragrafo" id="p1">Olá  mundo&nbsp;!</p>'
    normalizado = normalizar_conteudo_wp(html_wp)
    assert "class=" not in normalizado
    assert "id=" not in normalizado
    assert "Olá mundo !" in normalizado  # &nbsp; vira espaço, não remove
    assert "  " not in normalizado  # não deve ter espaços duplos
    print("OK: normalização remove atributos WP")


def test_extracao_post_content():
    resp = {"content": {"rendered": "<p>Conteúdo</p>"}}
    assert extrair_post_content(resp) == "<p>Conteúdo</p>"
    resp2 = {"content": "<p>Direto</p>"}
    assert extrair_post_content(resp2) == "<p>Direto</p>"
    print("OK: extração de post_content")


def test_comparacao_igual():
    r = comparar_conteudo_wp("<p>Olá mundo</p>", "<p>Olá  mundo</p>")
    assert r["igual"] is True
    assert r["hash_original"] == r["hash_recuperado"]
    print("OK: comparação igual")


def test_comparacao_diferente():
    r = comparar_conteudo_wp("<p>Olá mundo</p>", "<p>Olá outro</p>")
    assert r["igual"] is False
    assert r["hash_original"] != r["hash_recuperado"]
    print("OK: comparação diferente")


def test_conversao_markdown():
    html = converter_markdown_para_html_comparacao(
        "# Título\n\nTexto com **negrito** e [link](https://exemplo.com)."
    )
    assert "<h1>Título</h1>" in html
    assert "<strong>negrito</strong>" in html
    assert '<a href="https://exemplo.com">link</a>' in html
    print("OK: conversão markdown->html")


def test_hashes_independentes():
    md = "# Título\n\nConteúdo."
    html_md = converter_markdown_para_html_comparacao(md)
    wp_hash = calcular_wp_content_sha256(html_md)
    
    # O wp_content_sha256 deve ser diferente do content_sha256 do markdown
    import hashlib
    md_hash = hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert wp_hash != md_hash, "wp_content_sha256 não deve ser igual ao content_sha256 do markdown"
    print("OK: hashes são independentes")


if __name__ == "__main__":
    test_normalizacao_remove_atributos_wp()
    test_extracao_post_content()
    test_comparacao_igual()
    test_comparacao_diferente()
    test_conversao_markdown()
    test_hashes_independentes()
    print("\nTodos os testes da Fase 2 passaram!")
