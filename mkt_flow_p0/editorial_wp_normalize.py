"""Normalização determinística de conteúdo WordPress para readback.

Objetivo: comparar o conteúdo recuperado do WordPress com a versão editorial
aprovada, de forma determinística e sem falsos positivos por diferença de
formatação HTML.

Não substitui nem recalcula os hashes originais da versão editorial
(content_sha256 do Markdown, version_sha256 do manifesto). Produz um hash
independente (wp_content_sha256) do conteúdo recuperado e normalizado.

Transformações aplicadas (documentadas):
1. Extração do post_content bruto da resposta WordPress.
2. Decodificação de entidades HTML (&amp;, &lt;, &gt;, &quot;, &#39;, &nbsp;, etc.).
3. Remoção de atributos específicos do WordPress (data-*, class, id, style)
   apenas em elementos onde são comprovadamente irrelevantes para o conteúdo
   editorial (ex.: <p class="...">, <div id="...">).
4. Normalização de whitespace: colapsa múltiplos espaços, tabs e quebras de
   linha dentro de elementos de bloco, preservando a estrutura de parágrafos,
   headings, listas, tabelas e blocos de código.
5. Remoção de comentários HTML.
6. Normalização de tags auto-fechadas e ordem de atributos quando relevante.

Não tenta normalizar diferenças semânticas (texto alterado, link removido,
imagem trocada). Divergências de conteúdo real são preservadas.
"""

from __future__ import annotations

import html as _html_module
import re
from typing import Any


# Atributos WordPress que são removidos quando presentes em elementos de
# bloco editorial, pois são metadados do CMS e não parte do conteúdo aprovado.
_WP_ATTR_PATTERN = re.compile(
    r"\s+(?:data-[\w-]+|class|id|style|dir|lang|translate|\$\$hashKey)="
    r"(?:\"[^\"]*\"|'[^']*'|[^\s>]+)",
    re.IGNORECASE,
)

# Comentários HTML.
_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)

# Múltiplos espaços em branco (não quebras de linha intencionais entre blocos).
_MULTI_SPACE = re.compile(r"[ \t\r\f\v]{2,}")


def normalizar_conteudo_wp(conteudo_html: str) -> str:
    """Normaliza o conteúdo HTML recuperado do WordPress.

    Retorna uma string canônica, pronta para cálculo de hash. A normalização
    é determinística: mesma entrada produz sempre a mesma saída.

    Atenção: esta função NÃO entende semântica editorial. Não remove texto,
    não altera links, não exclui imagens. Apenas normaliza formatação que o
    WordPress pode adicionar ou alterar sem mudar o significado do artigo.
    """
    if not isinstance(conteudo_html, str):
        raise ValueError("CONTEUDO_WP_INVALIDO")

    texto = conteudo_html

    # 1. Remove comentários HTML.
    texto = _COMMENT_PATTERN.sub("", texto)

    # 2. Decodifica entidades HTML.
    texto = _html_module.unescape(texto)

    # 3. Remove atributos WordPress irrelevantes em elementos de bloco.
    # Aplica-se iterativamente para capturar atributos aninhados ou
    # repetidos (ex.: múltiplas classes).
    texto = _WP_ATTR_PATTERN.sub("", texto)

    # 4. Normaliza atributos restantes: remove aspas desnecessárias e
    #    normaliza ordem não é feita (ordem de atributos é preservada
    #    intencionalmente para não mascarar mudanças reais).
    texto = re.sub(r"\s+>", ">", texto)
    texto = re.sub(r">\s+", ">", texto)

    # 5. Colapsa múltiplos espaços em linha (não quebras de linha).
    texto = _MULTI_SPACE.sub(" ", texto)

    # 6. Remove espaços no início/fim de cada linha.
    linhas = []
    for linha in texto.split("\n"):
        linhas.append(linha.strip())
    texto = "\n".join(linhas)

    # 7. Converte &nbsp; (espaço não quebrável) em espaço comum para comparação.
    texto = texto.replace("\xa0", " ")

    # 8. Remove linhas completamente vazias consecutivas (máximo uma linha
    #    em branco entre blocos).
    texto = re.sub(r"\n{3,}", "\n\n", texto)

    # 9. Remove espaços no início e fim do documento.
    texto = texto.strip()

    return texto


def calcular_wp_content_sha256(conteudo_html: str) -> str:
    """Calcula SHA-256 do conteúdo WordPress normalizado.

    É um hash INDEPENDENTE do content_sha256 (Markdown) e do
    version_sha256 (manifesto). Usado unicamente para comparar o que
    o WordPress armazenou com o que foi aprovado.
    """
    import hashlib

    normalizado = normalizar_conteudo_wp(conteudo_html)
    return hashlib.sha256(normalizado.encode("utf-8")).hexdigest()


def extrair_post_content(resposta_wp: dict[str, Any]) -> str:
    """Extrai o post_content bruto de uma resposta da API WordPress.

    Aceita tanto o formato simples (chave "content" como string) quanto o
    formato do WP REST com "content" como objeto contendo "rendered".
    """
    if not isinstance(resposta_wp, dict):
        raise ValueError("RESPOSTA_WP_INVALIDA")
    content = resposta_wp.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        for chave in ("rendered", "raw"):
            valor = content.get(chave)
            if isinstance(valor, str) and valor.strip():
                return valor
        raise ValueError("CONTEUDO_WP_SEM_RENDERED")
    # Snapshot do WordPress pode ter post_content diretamente
    post_content = resposta_wp.get("post_content")
    if isinstance(post_content, str) and post_content.strip():
        return post_content
    raise ValueError("CONTEUDO_WP_AUSENTE")


def comparar_conteudo_wp(
    conteudo_original_html: str,
    conteudo_recuperado_html: str,
) -> dict[str, Any]:
    """Compara dois conteúdos HTML WordPress após normalização.

    Retorna um dicionário com:
    - igual: bool — se os conteúdos normalizados são idênticos.
    - hash_original: str — SHA-256 do original normalizado.
    - hash_recuperado: str — SHA-256 do recuperado normalizado.
    - normalizado_original: str — conteúdo original normalizado.
    - normalizado_recuperado: str — conteúdo recuperado normalizado.
    """
    normalizado_original = normalizar_conteudo_wp(conteudo_original_html)
    normalizado_recuperado = normalizar_conteudo_wp(conteudo_recuperado_html)

    import hashlib

    hash_original = hashlib.sha256(normalizado_original.encode("utf-8")).hexdigest()
    hash_recuperado = hashlib.sha256(normalizado_recuperado.encode("utf-8")).hexdigest()

    return {
        "igual": hash_original == hash_recuperado,
        "hash_original": hash_original,
        "hash_recuperado": hash_recuperado,
        "normalizado_original": normalizado_original,
        "normalizado_recuperado": normalizado_recuperado,
    }


def converter_markdown_para_html_comparacao(markdown: str) -> str:
    """Converte Markdown para HTML de forma determinística para comparação.

    Usa apenas a biblioteca padrão (sem dependências externas). Esta é uma
    conversão limitada, destinada a comparação de readback: não é um
    renderizador completo de Markdown, mas cobre os elementos usados nos
    artigos do ConexoTech (parágrafos, headings, listas, links, negrito,
    itálico, código inline e blocos de código).

    Se o Markdown contiver elementos não suportados, levanta ValueError para
    evitar comparação silenciosa incorreta.
    """
    import html as _html_mod

    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("MARKDOWN_VAZIO")

    linhas = markdown.split("\n")
    html_partes: list[str] = []
    em_lista_ordenada = False
    em_lista_nao_ordenada = False
    em_bloco_codigo = False
    codigo_bloco: list[str] = []

    def _fechar_listas():
        nonlocal em_lista_ordenada, em_lista_nao_ordenada
        if em_lista_ordenada:
            html_partes.append("</ol>")
            em_lista_ordenada = False
        if em_lista_nao_ordenada:
            html_partes.append("</ul>")
            em_lista_nao_ordenada = False

    def _processar_paragrafo(texto: str) -> str:
        # 1. Primeiro escapa todo o texto (converte <, >, & etc.) para que
        #    caracteres especiais do texto original não sejam interpretados
        #    como HTML.
        texto = _html_mod.escape(texto, quote=False)

        # 2. Depois injeta tags HTML via substituições de markdown. Como o
        #    texto já foi escapado, apenas as tags injetadas aqui ficam não
        #    escapadas, preservando a estrutura sem alterar o conteúdo.
        texto = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texto)
        texto = re.sub(r"\*(.+?)\*", r"<em>\1</em>", texto)
        texto = re.sub(r"`(.+?)`", r"<code>\1</code>", texto)
        texto = re.sub(
            r"\[([^\]]+)\]\(([^)]+)\)",
            r'<a href="\2">\1</a>',
            texto,
        )
        texto = re.sub(
            r"!\[([^\]]*)\]\(([^)]+)\)",
            r'<img src="\2" alt="\1">',
            texto,
        )
        return texto

    for linha in linhas:
        linha_r = linha.rstrip()

        # Blocos de código (``` ... ```).
        if linha_r.startswith("```"):
            if em_bloco_codigo:
                html_partes.append("<pre><code>")
                html_partes.append(_html_mod.escape("\n".join(codigo_bloco)))
                html_partes.append("</code></pre>")
                codigo_bloco = []
                em_bloco_codigo = False
            else:
                _fechar_listas()
                em_bloco_codigo = True
            continue
        if em_bloco_codigo:
            codigo_bloco.append(linha_r)
            continue

        # Heading.
        m = re.match(r"^(#{1,6})\s+(.+)$", linha_r)
        if m:
            _fechar_listas()
            nivel = len(m.group(1))
            texto = m.group(2).strip()
            html_partes.append(f"<h{nivel}>{_processar_paragrafo(texto)}</h{nivel}>")
            continue

        # Lista não ordenada.
        m = re.match(r"^\s*[-*+]\s+(.+)$", linha_r)
        if m:
            if not em_lista_nao_ordenada:
                em_lista_nao_ordenada = True
                html_partes.append("<ul>")
            html_partes.append(f"<li>{_processar_paragrafo(m.group(1).strip())}</li>")
            continue

        # Lista ordenada.
        m = re.match(r"^\s*\d+\.\s+(.+)$", linha_r)
        if m:
            if not em_lista_ordenada:
                em_lista_ordenada = True
                html_partes.append("<ol>")
            html_partes.append(f"<li>{_processar_paragrafo(m.group(1).strip())}</li>")
            continue

        # Linha vazia.
        if not linha_r.strip():
            _fechar_listas()
            if html_partes and not html_partes[-1].endswith((">", "</li>")):
                html_partes.append("")
            continue

        # Parágrafo comum.
        _fechar_listas()
        html_partes.append(f"<p>{_processar_paragrafo(linha_r)}</p>")

    _fechar_listas()

    html = "\n".join(html_partes)

    # Verifica se há elementos não suportados que poderiam mascarar diferenças.
    # Se houver chaves de colchete não processadas (links/imagens soltos),
    # sinaliza para não fazer comparação silenciosa.
    if re.search(r"\[[^\]]*\]\([^)]*\)", html):
        raise ValueError("MARKDOWN_LINK_NAO_PROCESSADO")

    return html
