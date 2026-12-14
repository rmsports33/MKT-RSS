"""Review gerado pelo motor (Fase 2) — MKT-RSS / ConexoTech.

Fonte da verdade: Contrato Review v1 (Fase 0, conexo-os/docs/
REVIEW_GENRE_CONTRACT_V1.md, commit e7a31b16) e as 5 decisões adotadas
por Reinaldo em 10/12/2026:

- D1: método documental — ficha oficial + vídeo-review aprovado por
  humano, "medido por [canal]", nunca "nós testamos".
- D2: nota pública 0-10; 0-100 só como índice interno de prontidão,
  nunca critério de publicação, nunca exibido como nota.
- D3: links internos até 3, só relevantes, sem quota mínima.
- D4: MKT-RSS é o executor canônico/publicador; ChatGPT/OpenCode só
  apoio/prévia, nunca publicam direto no WordPress.
- D5: review 100% documental permitido, com piso: ficha oficial +
  pelo menos 1 vídeo-review aprovado por humano + preço datado ou
  "não divulgado"; abaixo do piso é ficha/guia, não review.

Este módulo é o contrato estruturado do review — espelha
comparativo_contract.py como modelo de estrutura, sem copiar o
código dele. Ele NÃO gera prosa: a redação chega pronta (do provedor
ou de demonstração declarada) em `construir_review`, e aqui ela é
montada, validada e renderizada a partir de fatos declarados na
pauta. Nada aqui escreve no WordPress, não toca no Gate e não
publica: a saída é texto + validação, sempre com
review_status=PENDING_HUMAN_REVIEW.

Regras fail-closed (qualquer uma bloqueia o review):

- ficha SÓ de fonte do fabricante: cada especificação precisa de
  fonte_url entre as fontes oficiais declaradas na pauta; varejo,
  marketplace e agregador nunca são fonte de especificação;
  especificação ausente vira "— não informado" (tabela) ou
  "não divulgado pela fabricante" (texto corrido) — nunca chute.
- preço SÓ com evidência: produto + valor + loja + data de captura;
  preço sem data bloqueia o artigo; sem preço, o texto diz
  "preço não divulgado" e nenhum valor monetário aparece.
- vídeo SÓ aprovado por humano: sem aprovação, o artigo não tem
  seção de vídeo e não é review (cai para ficha); medida de terceiro
  entra sempre como "medido por [canal]"; "assisti" nunca aparece.
- nota pública 0-10, coerente com o veredito: fora de 0-10 rejeita;
  veredito forte exige evidência forte (ficha completa + vídeo
  aprovado + preço datado); veredito é 1 frase, no máximo.
- disclosure de afiliado visível quando há link comercial.

Sem dependência fora da biblioteca padrão.
"""

import re
from urllib.parse import urlsplit

# Frase de método obrigatória no topo de todo review (Fase 0, Seção 2).
# A redação pode variar, nunca o sentido: análise documental, sem teste
# próprio em mãos.
# Frase de método do review válido: afirma só o que o review tem.
# Vídeo aprovado é garantido pelo validador (piso D5); preço datado só
# é afirmado quando há preço com data. Sem preço, o review diz "Preço
# não divulgado." e a frase não pode afirmar preços datados (Fase 4).
FRASE_METODO = (
    "Análise documental: ficha oficial do fabricante, cruzada com "
    "vídeo-review aprovado e preços datados. Este produto não foi "
    "testado em mãos pela ConexoTech."
)


def frase_metodo_review(preco):
    """Monta a frase de método de um review a partir do que existe.

    Vídeo-review aprovado é obrigatório para o review (piso D5);
    preço datado só entra na frase quando há preço com data.
    """
    frase = ("Análise documental: ficha oficial do fabricante, cruzada "
             "com vídeo-review aprovado")
    if isinstance(preco, dict):
        frase += " e preços datados"
    return frase + ". Este produto não foi testado em mãos pela ConexoTech."


# Frase de método da ficha (abaixo do piso D5): afirma só a ficha
# oficial. Vídeo aprovado e preço datado NÃO são afirmados aqui,
# porque a ficha existe justamente quando eles faltam (Fase 4):
# afirmar "cruzada com vídeo-review aprovado e preços datados" numa
# ficha sem vídeo nem preço é afirmar o que não existe.
FRASE_METODO_FICHA = (
    "Análise documental: ficha oficial do fabricante. Este produto "
    "não foi testado em mãos pela ConexoTech."
)

# Marcadores de ausência declarada — a única forma honesta de dizer que
# um dado não existe na pauta (Fase 0, Seção 5).
AUSENCIA_TABELA = "— não informado"
AUSENCIA_TEXTO = "não divulgado pela fabricante"

# Alegações de teste/medição/uso próprio que nunca entram num review
# documental (D1). "medido por [canal]" NÃO está aqui: é a forma certa
# de atribuir medida de terceiro.
_FRASES_TESTE_PROPRIO = (
    "testamos",
    "testei",
    "nós testamos",
    "nos testamos",
    "medimos",
    "em nossos testes",
    "em nosso teste",
    "nossos testes",
    "assisti",
    "assistimos",
    "testado por nós",
    "testado por nos",
    "benchmark próprio",
    "benchmark proprio",
    "uso real",
    "testamos em mãos",
)

# Domínios que nunca são fonte de especificação (Fase 0, Seção 6):
# varejo, marketplace e agregador. A checagem é por substring do
# hostname, fail-closed: na dúvida, a fonte é rejeitada como fabricante.
_DOMINIOS_VAREJO = frozenset({
    "amazon", "mercadolivre", "mercado-livre", "shopee", "kabum",
    "magazineluiza", "magalu", "americanas", "casasbahia", "pontofrio",
    "submarino", "carrefour", "fastshop", "zoom", "buscape", "olx",
    "alibaba", "aliexpress", "ebay", "oficinadanet",
})

# Veredito forte: exige evidência forte (Fase 0, Seção 7).
_MARCADORES_VEREDITO_FORTE = (
    "vale a pena", "recomendado", "recomendo", "melhor escolha",
    "vale o investimento", "excelente escolha",
)
_MARCADORES_VEREDITO_NEGATIVO = (
    "não vale", "nao vale", "não recomendo", "nao recomendo",
    "evite", "não compensa", "nao compensa",
)
_MARCADORES_VEREDITO_CONDICIONAL = (
    "vale se", "depende", "aguarde", "para quem", "considere",
    "se você", "se voce",
)

_RE_URL = re.compile(r"^https?://", re.IGNORECASE)
_RE_FRASES = re.compile(r"[^.!?]+[.!?]", re.UNICODE)


class ContratoReviewInvalido(ValueError):
    """Review que não pode ser gerado/publicado. Carrega os erros."""

    def __init__(self, erros, avisos=None):
        self.erros = list(erros)
        self.avisos = list(avisos or [])
        super().__init__("; ".join(self.erros) if self.erros else "review invalido")


def _eh_url(valor) -> bool:
    return bool(_RE_URL.match(str(valor or "").strip()))


def _host(url) -> str:
    try:
        return (urlsplit(str(url)).hostname or "").lower()
    except ValueError:
        return ""


def _eh_fonte_varejo(url) -> bool:
    host = _host(url)
    return any(dom in host for dom in _DOMINIOS_VAREJO)


def _contem_teste_proprio(texto) -> str:
    """Devolve a frase proibida encontrada, ou ''."""
    baixo = (texto or "").lower()
    for frase in _FRASES_TESTE_PROPRIO:
        if frase in baixo:
            return frase
    return ""


def _contar_frases(texto) -> int:
    texto = (texto or "").strip()
    if not texto:
        return 0
    return len(_RE_FRASES.findall(texto))


def _eh_ausencia(valor) -> bool:
    texto = str(valor or "").strip().lower()
    return texto in {AUSENCIA_TABELA.lower(), AUSENCIA_TEXTO.lower(),
                     "não divulgado", "nao divulgado", "não informado",
                     "nao informado"}


# --- Construção do review ---------------------------------------------------

def construir_review(pauta_normalizada, redacao):
    """Monta o review estruturado a partir da pauta validada + redação.

    pauta_normalizada: saída de authorial_origin.validar_pauta (PRODUCT_DATA,
    genero "review"). redacao: {lede, criterios, pros, contras, nota,
    veredito, faq, disclosure?, ficha_ausente?} — a prosa editorial, que
    chega do provedor ou de demonstração declarada (ver review_flow).
    ficha_ausente: [rotulos] de especificações que a pauta não tem; viram
    "— não informado" na ficha, nunca chute.

    Não valida aqui: validar_review é quem decide se isto é review.
    """
    if not isinstance(pauta_normalizada, dict):
        raise ValueError("pauta invalida: nao e um objeto")
    if not isinstance(redacao, dict):
        raise ValueError("redacao invalida: nao e um objeto")
    produto = pauta_normalizada.get("produto") or {}
    ficha = []
    for spec in pauta_normalizada.get("especificacoes") or []:
        if not isinstance(spec, dict):
            continue
        ficha.append({
            "rotulo": str(spec.get("rotulo") or "").strip(),
            "valor": str(spec.get("valor") or "").strip(),
            "fonte_url": str(spec.get("fonte_url") or "").strip(),
        })
    for rotulo in redacao.get("ficha_ausente") or []:
        rotulo = str(rotulo or "").strip()
        if not rotulo:
            continue
        ficha.append({"rotulo": rotulo, "valor": AUSENCIA_TABELA,
                      "fonte_url": ""})
    criterios = []
    for criterio in redacao.get("criterios") or []:
        if not isinstance(criterio, dict):
            continue
        criterios.append({
            "nome": str(criterio.get("nome") or "").strip(),
            "avaliacao": str(criterio.get("avaliacao") or "").strip(),
        })
    preco = pauta_normalizada.get("preco")
    video = pauta_normalizada.get("video_review")
    return {
        "schema": "conexo-review/1",
        "genero": pauta_normalizada.get("genero"),
        "produto": {"nome": str(produto.get("nome") or "").strip(),
                    "marca": str(produto.get("marca") or "").strip()},
        "titulo": str(pauta_normalizada.get("titulo") or "").strip(),
        "lede": str(redacao.get("lede") or "").strip(),
        "frase_metodo": frase_metodo_review(preco),
        "ficha": ficha,
        "fontes_oficiais": [
            {"nome": str(f.get("nome") or "").strip(),
             "url": str(f.get("url") or "").strip()}
            for f in pauta_normalizada.get("fontes_oficiais") or []
            if isinstance(f, dict)
        ],
        "criterios": criterios,
        "pros": [str(p or "").strip() for p in redacao.get("pros") or []],
        "contras": [str(c or "").strip()
                    for c in redacao.get("contras") or []],
        "preco": preco,
        "video_review": video,
        "imagem": pauta_normalizada.get("imagem") or {},
        "links_internos": pauta_normalizada.get("links_internos") or [],
        "nota": redacao.get("nota"),
        "veredito": str(redacao.get("veredito") or "").strip(),
        "faq": [{"pergunta": str(f.get("pergunta") or "").strip(),
                 "resposta": str(f.get("resposta") or "").strip()}
                for f in redacao.get("faq") or []
                if isinstance(f, dict)],
        "disclosure": str(redacao.get("disclosure") or "").strip(),
        "tem_link_comercial": bool(preco and isinstance(preco, dict)
                                   and preco.get("url_oferta")),
    }


# --- Índice interno de prontidão (D2) ---------------------------------------

def indice_prontidao(review):
    """Índice interno de prontidão, 0-100. NÃO é nota e NÃO aprova nada.

    Mede completude e risco para a revisão humana. Nunca é critério de
    publicação e nunca aparece ao leitor como nota (D2).
    """
    pontos = 0
    ficha = (review or {}).get("ficha") or []
    if ficha and all(not _eh_ausencia(s.get("valor")) for s in ficha
                     if isinstance(s, dict)):
        pontos += 30
    elif ficha:
        pontos += 15
    video = (review or {}).get("video_review") or {}
    if isinstance(video, dict) and video.get("aprovado_por_humano") is True:
        pontos += 25
    preco = (review or {}).get("preco")
    if isinstance(preco, dict) and preco.get("data_captura"):
        pontos += 15
    elif preco is None:
        pontos += 15  # "não divulgado" explícito também é evidência honesta
    imagem = (review or {}).get("imagem") or {}
    if imagem.get("direitos_confirmados") is True:
        pontos += 10
    if not (review or {}).get("tem_link_comercial") \
            or (review or {}).get("disclosure"):
        pontos += 10
    if len((review or {}).get("links_internos") or []) <= 3:
        pontos += 5
    if (review or {}).get("lede") and (review or {}).get("veredito"):
        pontos += 5
    return min(100, pontos)


# --- Validação ---------------------------------------------------------------

def _evidencia_forte(review) -> bool:
    """Veredito forte exige: ficha completa + vídeo aprovado + preço datado."""
    ficha = review.get("ficha") or []
    ficha_completa = bool(ficha) and all(
        isinstance(s, dict) and s.get("valor") and not _eh_ausencia(s.get("valor"))
        for s in ficha)
    video = review.get("video_review") or {}
    video_ok = isinstance(video, dict) and video.get("aprovado_por_humano") is True
    preco = review.get("preco")
    preco_ok = isinstance(preco, dict) and bool(preco.get("data_captura"))
    return ficha_completa and video_ok and preco_ok


def validar_review(review):
    """Validação do review, fail-closed.

    Devolve {ok, erros, avisos, classificacao, indice_prontidao}.
    classificacao é "review" quando o piso D5 está completo e todas as
    regras passam; é "ficha" quando o artigo está abaixo do piso (sem
    vídeo aprovado ou sem ficha) — nesse caso ok=False como review, e
    o fluxo deve renderizar ficha, nunca review.
    """
    erros = []
    avisos = []

    if not isinstance(review, dict):
        return {"ok": False, "erros": ["review invalido: esperado dicionario"],
                "avisos": [], "classificacao": "ficha", "abaixo_do_piso": True,
                "indice_prontidao": 0}
    if review.get("schema") != "conexo-review/1":
        erros.append("review invalido: schema")
    if review.get("genero") != "review":
        erros.append("validar_review so valida genero review; "
                     f"recebido: {review.get('genero')!r}")

    produto = review.get("produto") or {}
    if not str(produto.get("nome") or "").strip():
        erros.append("produto sem nome")
    if not str(review.get("titulo") or "").strip():
        erros.append("titulo vazio")

    # Lede: 2 a 3 frases, sem alegação sem fonte (a checagem de fonte é
    # humana, no Gate; aqui valem forma e frases proibidas).
    lede = review.get("lede") or ""
    if not lede.strip():
        erros.append("lede vazia")
    elif not 2 <= _contar_frases(lede) <= 3:
        erros.append(f"lede deve ter 2 ou 3 frases (recebido: {_contar_frases(lede)})")

    # Frase de método obrigatória no topo (Fase 0, Seção 2).
    metodo = review.get("frase_metodo") or ""
    if "não foi testado em mãos" not in metodo.lower() \
            or "análise documental" not in metodo.lower():
        erros.append("frase de metodo ausente ou sem a declaracao documental")

    # Ficha: só fonte do fabricante; ausência declarada, nunca chute.
    ficha = review.get("ficha") or []
    if not ficha:
        erros.append("ficha tecnica vazia: sem ficha oficial nao ha review")
    urls_oficiais = {str(f.get("url") or "").strip()
                     for f in review.get("fontes_oficiais") or []
                     if isinstance(f, dict)}
    rotulos = set()
    for spec in ficha:
        if not isinstance(spec, dict):
            erros.append("especificacao invalida: esperado dicionario")
            continue
        rotulo = str(spec.get("rotulo") or "").strip()
        valor = str(spec.get("valor") or "").strip()
        fonte_url = str(spec.get("fonte_url") or "").strip()
        if not rotulo:
            erros.append("especificacao sem rotulo")
            continue
        if rotulo.lower() in rotulos:
            erros.append(f"especificacao repetida: {rotulo!r}")
        rotulos.add(rotulo.lower())
        if not valor:
            erros.append(f"especificacao '{rotulo}' sem valor: "
                         f"use '{AUSENCIA_TABELA}', nunca deixe vazio")
            continue
        if _eh_ausencia(valor):
            if fonte_url:
                avisos.append(f"especificacao '{rotulo}' marcada como ausente "
                              "mas com fonte_url: a ausencia nao precisa de fonte")
            continue
        if not fonte_url:
            erros.append(f"especificacao '{rotulo}' sem fonte: "
                         "ficha so entra com fonte do fabricante")
            continue
        if fonte_url not in urls_oficiais:
            erros.append(f"especificacao '{rotulo}' com fonte fora das fontes "
                         "oficiais declaradas na pauta")
        elif _eh_fonte_varejo(fonte_url):
            erros.append(f"especificacao '{rotulo}' com fonte de varejo/"
                         "marketplace: especificacao so entra do fabricante")

    # Critérios que sustentam a nota.
    criterios = review.get("criterios") or []
    if not criterios:
        erros.append("review sem criterios de avaliacao: a nota nao tem sustento")
    for criterio in criterios:
        if not isinstance(criterio, dict) \
                or not str(criterio.get("nome") or "").strip() \
                or not str(criterio.get("avaliacao") or "").strip():
            erros.append("criterio de avaliacao incompleto (nome/avaliacao)")

    # Prós e contras reais, derivados das fontes (D5/Fase 0, Seção 5).
    # Contra genérico inventado para "equilibrar" não é detectável por
    # máquina — o Gate humano continua sendo o juiz disso; aqui valem
    # presença, tamanho mínimo e frases proibidas.
    pros = review.get("pros") or []
    contras = review.get("contras") or []
    if not pros:
        erros.append("review sem pros")
    if not contras:
        erros.append("review sem contras: contra generico inventado tambem "
                     "bloqueia, e a ausencia dele esconde o trade-off")
    for rotulo, lista in (("pro", pros), ("contra", contras)):
        for item in lista:
            if not isinstance(item, str) or len(item.strip()) < 10:
                erros.append(f"{rotulo} muito curto ou vazio: {item!r}")
            elif _contem_teste_proprio(item):
                erros.append(f"{rotulo} com alegacao de teste proprio: {item!r}")

    # Preço: só com evidência (valor + data); sem data, bloqueia.
    preco = review.get("preco")
    if preco is not None:
        if not isinstance(preco, dict):
            erros.append("preco invalido: esperado dicionario ou nulo")
        else:
            from mkt_flow_p0.price_collector import (
                normalizar_data_captura, normalizar_preco)
            if not normalizar_preco(preco.get("preco_br")):
                erros.append("preco sem valor valido")
            if not normalizar_data_captura(preco.get("data_captura")):
                erros.append("preco sem data de captura: preco sem data "
                             "bloqueia o artigo")
            if not _eh_url(preco.get("url_oferta")):
                erros.append("preco sem url de oferta")
            if str(preco.get("produto") or "").strip() != str(
                    produto.get("nome") or "").strip():
                erros.append("preco de produto divergente do review")
            for campo in ("marketplace", "vendedor"):
                if not str(preco.get(campo) or "").strip():
                    erros.append(f"preco sem {campo}")

    # Vídeo: só aprovado por humano sustenta opinião e medida (piso D5).
    video = review.get("video_review")
    if video is None:
        erros.append("abaixo do piso D5: sem video-review aprovado por humano")
    elif not isinstance(video, dict):
        erros.append("video_review invalido")
    elif video.get("aprovado_por_humano") is not True:
        erros.append("abaixo do piso D5: video-review sem aprovacao humana")
    else:
        if not str(video.get("canal") or "").strip() \
                or not _eh_url(video.get("url")):
            erros.append("video-review aprovado sem canal ou url")
        if not video.get("fatos"):
            erros.append("video-review aprovado sem fatos declarados")

    # Imagem com direito verificado (piso D5, item 4).
    imagem = review.get("imagem") or {}
    if imagem.get("direitos_confirmados") is not True:
        erros.append("imagem sem direitos confirmados")

    # Links internos: até 3, só do site (D3).
    links = review.get("links_internos") or []
    if len(links) > 3:
        erros.append(f"{len(links)} links internos: o maximo e 3 (D3)")
    for link in links:
        if not isinstance(link, dict) or not _eh_url(link.get("url")) \
                or _host(link.get("url")) != "conexotech.com.br":
            erros.append(f"link interno fora do site: {link!r}")

    # Nota pública 0-10 (D2) e veredito em 1 frase, coerente (Fase 0, §7).
    nota = review.get("nota")
    nota_valor = None
    if nota is None or nota == "":
        erros.append("review sem nota publica (0-10)")
    else:
        try:
            nota_valor = float(str(nota).replace(",", "."))
        except (TypeError, ValueError):
            erros.append(f"nota invalida: {nota!r}")
        else:
            if not 0 <= nota_valor <= 10:
                erros.append(f"nota fora de 0-10: {nota_valor}")
    veredito = review.get("veredito") or ""
    if not veredito.strip():
        erros.append("veredito vazio")
    else:
        if _contar_frases(veredito) != 1:
            erros.append("veredito deve ter exatamente 1 frase")
        proibida = _contem_teste_proprio(veredito)
        if proibida:
            erros.append(f"veredito com alegacao de teste proprio ({proibida})")
        baixo = veredito.lower()
        forte = any(m in baixo for m in _MARCADORES_VEREDITO_FORTE)
        negativo = any(m in baixo for m in _MARCADORES_VEREDITO_NEGATIVO)
        if forte and nota_valor is not None and nota_valor < 5.0:
            erros.append("veredito forte ('vale a pena') com nota abaixo de 5: "
                         "nota e veredito se contradizem")
        if negativo and nota_valor is not None and nota_valor >= 8.0:
            erros.append("veredito negativo com nota 8 ou mais: "
                         "nota e veredito se contradizem")
        if forte and not _evidencia_forte(review):
            erros.append("veredito forte exige evidencia forte (ficha completa "
                         "+ video aprovado + preco datado); evidencia fraca pede "
                         "veredito condicional")

    # FAQ: só com o que as fontes sustentam (forma; conteúdo é do Gate).
    for item in review.get("faq") or []:
        if not isinstance(item, dict) \
                or not str(item.get("pergunta") or "").strip() \
                or not str(item.get("resposta") or "").strip():
            erros.append("faq incompleta (pergunta/resposta)")

    # Disclosure de afiliado quando há link comercial (Fase 0, §8).
    if review.get("tem_link_comercial"):
        disclosure = review.get("disclosure") or ""
        if not disclosure.strip():
            erros.append("link comercial sem disclosure de afiliado")
        elif "comiss" not in disclosure.lower() \
                and "afiliad" not in disclosure.lower():
            erros.append("disclosure de afiliado sem mencionar comissao/afiliado")

    # Varredura final do texto por alegação de teste próprio.
    textos = [lede] + [c.get("avaliacao", "") for c in criterios
                       if isinstance(c, dict)] + list(pros) + list(contras) \
        + [veredito] + [f.get("resposta", "") for f in review.get("faq") or []
                        if isinstance(f, dict)]
    for texto in textos:
        proibida = _contem_teste_proprio(texto)
        if proibida:
            erros.append(f"alegacao de teste proprio no texto ({proibida})")
            break

    # "medido por [canal]": a atribuição vive na seção de vídeo do texto
    # renderizado — o renderizador prefixa todo fato de vídeo com número
    # com "(medido por [canal])" (ver renderizar_review). Aqui vale a
    # garantia estrutural: fato de vídeo com número só existe quando há
    # vídeo aprovado com canal declarado (checagem do piso, acima). A
    # presença da citação no texto final é verificada por
    # texto_tem_atribuicao_medicao, sobre o texto renderizado.

    # Abaixo do piso D5 (ficha/guia, não review) é só a falta de piso:
    # sem vídeo aprovado ou sem ficha oficial. Qualquer outro erro
    # (nota fora de 0-10, preço sem data, veredito incoerente) bloqueia
    # o artigo, não o rebaixa para ficha.
    abaixo_do_piso = any(
        erro.startswith("abaixo do piso D5")
        or erro.startswith("ficha tecnica vazia")
        for erro in erros)
    classificacao = "ficha" if abaixo_do_piso else "review"
    return {"ok": not erros, "erros": erros, "avisos": avisos,
            "classificacao": classificacao,
            "abaixo_do_piso": abaixo_do_piso,
            "indice_prontidao": indice_prontidao(review)}


def texto_tem_atribuicao_medicao(texto, canal):
    """True quando o texto atribui medidas ao canal ("medido por [canal]").

    Verificação sobre o texto renderizado: todo fato de vídeo com número
    precisa da atribuição (D1). O renderizador garante isso por
    construção; esta função é o que o fluxo e os testes usam para provar.
    """
    if not canal:
        return False
    return f"medido por {canal}".lower() in (texto or "").lower()


# --- Renderização ------------------------------------------------------------

def _rotulo_fonte(url):
    """Rótulo curto e legível para a coluna Fonte (o link mantém a URL real)."""
    from urllib.parse import urlsplit
    try:
        host = (urlsplit(url).hostname or "").removeprefix("www.")
    except ValueError:
        host = ""
    return host or url


def _tabela_ficha(ficha):
    linhas = ["| Especificação | Valor | Fonte |",
              "|---|---|---|"]
    for spec in ficha:
        if not isinstance(spec, dict):
            continue
        fonte = str(spec.get("fonte_url") or "").strip()
        celula = f"[{_rotulo_fonte(fonte)}]({fonte})" if fonte else "—"
        linhas.append(f"| {spec.get('rotulo', '')} | {spec.get('valor', '')} "
                      f"| {celula} |")
    return "\n".join(linhas)


def renderizar_review(review):
    """Renderiza o texto do review em Markdown. Exige review válido."""
    validacao = validar_review(review)
    if not validacao["ok"]:
        raise ContratoReviewInvalido(validacao["erros"], validacao["avisos"])
    produto = review["produto"]
    video = review["video_review"]
    linhas = [f"# {review['titulo']}", "",
               review["lede"], "",
               f"> {review['frase_metodo']}", "",
               "## Ficha técnica", "",
               "Somente especificações da fonte oficial do fabricante.",
               "", _tabela_ficha(review["ficha"]), "",
               "## Critérios de avaliação", ""]
    for criterio in review["criterios"]:
        linhas.append(f"- **{criterio['nome']}**: {criterio['avaliacao']}")
    linhas += ["", "## Prós e contras", "", "### Prós", ""]
    linhas += [f"- {p}" for p in review["pros"]]
    linhas += ["", "### Contras", ""]
    linhas += [f"- {c}" for c in review["contras"]]
    linhas += ["", "## Preço e onde comprar", ""]
    preco = review.get("preco")
    if isinstance(preco, dict):
        linhas.append(
            f"Preço: {preco['preco_br']} em {preco['marketplace']}, "
            f"captado em {preco['data_captura']} "
            f"({preco['url_oferta']}). Variante: {preco['produto']}.")
    else:
        linhas.append("Preço não divulgado.")
    linhas += ["", "## Vídeo-review", ""]
    fatos = video.get("fatos") or []
    linhas.append(f"Vídeo-review do canal {video['canal']} "
                  f"({video['url']}"
                  + (f", {video['timestamp']}" if video.get("timestamp") else "")
                  + "), aprovado por humano. Opinião de terceiro, "
                    "não teste próprio.")
    for fato in fatos:
        prefixo = ""
        if re.search(r"\d", str(fato)):
            prefixo = f"(medido por {video['canal']}) "
        linhas.append(f"- {prefixo}{fato}")
    linhas += ["", "## Veredito", "",
               f"{review['veredito']} (nota {str(review['nota']).replace('.', ',')}/10)",
               ""]
    if review.get("faq"):
        linhas += ["## Perguntas frequentes", ""]
        for item in review["faq"]:
            linhas += [f"### {item['pergunta']}", "", item["resposta"], ""]
    if review.get("tem_link_comercial") and review.get("disclosure"):
        linhas += [review["disclosure"], ""]
    if review.get("links_internos"):
        linhas += ["## Leia também", ""]
        for link in review["links_internos"]:
            linhas.append(f"- [{link['title']}]({link['url']})")
        linhas.append("")
    return "\n".join(linhas).strip() + "\n"


def renderizar_ficha(review):
    """Renderiza a ficha/guia de um artigo abaixo do piso D5.

    Sem nota, sem veredito, sem seção de vídeo: abaixo do piso o artigo
    não se chama review. A ficha declara o que falta (vídeo aprovado,
    preço datado) em vez de preencher.
    """
    if not isinstance(review, dict):
        raise ValueError("ficha invalida: nao e um objeto")
    produto = review.get("produto") or {}
    linhas = [f"# {review.get('titulo') or produto.get('nome') or 'Ficha técnica'}",
               "",
               (review.get("lede") or "").strip()
               or "Ficha técnica documental a partir da fonte oficial do fabricante.",
               "",
               f"> {FRASE_METODO_FICHA}", "",
               "## Ficha técnica", "",
               _tabela_ficha(review.get("ficha") or []), ""]
    preco = review.get("preco")
    linhas += ["## Preço", ""]
    if isinstance(preco, dict):
        linhas.append(
            f"Preço: {preco['preco_br']} em {preco['marketplace']}, "
            f"captado em {preco['data_captura']} ({preco['url_oferta']}).")
    else:
        linhas.append("Preço não divulgado.")
    linhas += ["",
               "## Por que isto não é um review",
               "",
               "Abaixo do piso documental (Fase 0, Seção 3): este artigo "
               "não tem vídeo-review com aprovação humana e/ou não tem ficha "
               "oficial completa. Sem o piso, o artigo sai como ficha "
               "técnica, não como review — sem nota e sem veredito.",
               ""]
    return "\n".join(linhas).strip() + "\n"
