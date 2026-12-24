"""src.generator.render — montagem do comparativo no formato publicado.

Pipeline: LLM (seções) -> sanitiza -> remove alusão a teste -> detecta
alucinação contra specs_PASS -> monta página (head/meta/JSON-LD/tabela/
Chart.js/AdSense) + .json de auditoria.
Formato espelha o sample publicado (artigo-a54-vs-redmi.html).
"""
import html
import json
import re
import unicodedata
from datetime import datetime, timezone

ALUSOES_TESTE = [
    r"testamos em bancada", r"nossos testes mostram", r"medimos em ",
    r"mediç[ãa]o própria", r"em nossos laborat", r"unidade que testamos",
]
VALOR_NUMERICO = re.compile(r"\d[\d.,]*\s?(GB|MB|mAh|Hz|g\b|px|ppi|pol(?:egadas)?|nits?|min\b|horas?|dias?|%|R\$|x\d+)", re.IGNORECASE)
# Tokens de spec (chipset, GPU, padrão, certificação): "Adreno 618", "UFS 3.0", "IP67",
# "GPU 4-core" (núcleos fora da ficha NUNCA são legítimos — ver gate em gerar_comparativo).
TOKEN_SPEC = re.compile(r"\b(?:Adreno|Snapdragon|Exynos|Mali|Dimensity|Helio|Tensor|Oryon|Cortex|Kryo|UFS|eMMC|LPDDR|IP|Gorilla|Wi-?Fi|Bluetooth|USB)\s?[\w.-]*\d[\w.-]*|(?:GPU|CPU|NPU)\s+\d+\s*-?cores?", re.IGNORECASE)
# Placeholders em prosa (o sanitizer de [CAIXA ALTA] não pega estes).
PROSE_PLACEHOLDERS = [
    r"ser[áa] inserid[oa]s? automaticamente",
    r"tabela (comparativa )?abaixo",
    r"conforme tabela abaixo",
    r"nesta se[çc][aã]o em breve",
    r"em breve nesta se[çc][aã]o",
]
# Chaves de metadado que vivem em specs mas NUNCA viram linha de tabela.
META_SPEC_KEYS = {"youtube_id"}
# ID de vídeo YouTube: exatamente 11 chars [A-Za-z0-9_-].
YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _eh_separador_tabela(s: str) -> bool:
    cels = [c.strip() for c in s.strip().strip("|").split("|")]
    return bool(cels) and all(c and set(c) <= set("-: ") for c in cels)


def _tabela_html(linhas: list) -> str:
    """Bloco de linhas '|' -> 1 <table> (primeira linha vira th)."""
    uteis = [ln for ln in linhas if not _eh_separador_tabela(ln)]
    if not uteis:
        return ""
    head = [c.strip() for c in uteis[0].strip().strip("|").split("|")]
    thead = "<thead><tr>" + "".join(f"<th>{html.escape(c)}</th>" for c in head) + "</tr></thead>"
    corpo = ""
    for ln in uteis[1:]:
        cels = [c.strip() for c in ln.strip().strip("|").split("|")]
        corpo += "<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in cels) + "</tr>"
    return f'<table class="compare-table">\n{thead}\n<tbody>{corpo}</tbody>\n</table>'


def _sanitizar_llm_html(texto: str, fontes_permitidas: list = None) -> str:
    """Markdown residual -> HTML; mantém [fonte: X] só de fonte permitida.

    Remove marcadores de placeholder em caixa alta (ex.: [TABELA INSERIDA],
    [FOTO: X]) para nenhum rastro do prompt vazar para o leitor.
    """
    t = html.escape(texto or "")
    # Placeholders de caixa alta (ex.: [TABELA INSERIDA], [FOTO: galeria])
    # nunca chegam ao leitor. [fonte: X] fica de fora (convertido adiante).
    t = re.sub(r"\[(?!fonte:)[^\]]+\]", "", t, flags=re.IGNORECASE)
    # Placeholders em prosa (ex.: "a tabela será inserida automaticamente").
    for p in PROSE_PLACEHOLDERS:
        t = re.sub(p, "", t, flags=re.IGNORECASE)
    # Normaliza qualquer variante de "não informado" p/ o padrão honesto.
    t = re.sub(r"não informad[oa]s?", "não divulgado pela fabricante", t, flags=re.IGNORECASE)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    linhas, out, lista, tbl = t.split("\n"), [], None, []

    def _descarrega_tabela():
        if tbl:
            out.append(_tabela_html(tbl))
            tbl.clear()

    for ln in linhas:
        s = ln.strip()
        if not s:
            if lista:
                out.append(f"</{lista}>")
                lista = None
            _descarrega_tabela()
            continue
        if s in ("---", "***", "___", "—", "–"):
            if lista:
                out.append(f"</{lista}>")
                lista = None
            _descarrega_tabela()
            out.append("<hr>")
            continue
        if s.startswith("|"):
            if lista:
                out.append(f"</{lista}>")
                lista = None
            tbl.append(s)
            continue
        _descarrega_tabela()
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            if lista:
                out.append(f"</{lista}>")
                lista = None
            nivel = 2 if len(m.group(1)) <= 2 else 3
            out.append(f"<h{nivel}>{m.group(2)}</h{nivel}>")
        elif re.match(r"^(\d+[.)]|[-*])\s+", s):
            tag = "ol" if re.match(r"^\d", s) else "ul"
            if lista != tag:
                if lista:
                    out.append(f"</{lista}>")
                out.append(f"<{tag}>")
                lista = tag
            out.append("<li>" + re.sub(r"^(\d+[.)]|[-*])\s+", "", s) + "</li>")
        elif s:
            if lista:
                out.append(f"</{lista}>")
                lista = None
            out.append(f"<p>{s}</p>")
    if lista:
        out.append(f"</{lista}>")
    _descarrega_tabela()
    t = "\n".join(out)
    if fontes_permitidas is not None:
        permitidas = {f.strip().lower(): f.strip() for f in fontes_permitidas}
        ordem = []

        def _fonte(m):
            chave = m.group(1).strip().lower()
            if chave not in permitidas:
                return ""
            if chave not in ordem:
                ordem.append(chave)
            return f'<sup class="fonte-ref">[{ordem.index(chave) + 1}]</sup>'

        t = re.sub(r"\[fonte:\s*([^\]]+)\]", _fonte, t, flags=re.IGNORECASE)
        if ordem:
            lis = "".join(f'<li id="fonte-{i + 1}">{html.escape(permitidas[c])}</li>' for i, c in enumerate(ordem))
            t += f'\n<section class="fonte-list"><h3>Fontes</h3><ol>{lis}</ol></section>'
    return t


def _remover_alusao_teste(texto: str) -> str:
    """Nunca testamos nada: remove frases de bancada/uso real."""
    t = texto or ""
    for p in ALUSOES_TESTE:
        t = re.sub(p, "", t, flags=re.IGNORECASE)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _base_specs(specs) -> str:
    vals = []
    for valor in (specs or {}).values():
        vals.extend(valor if isinstance(valor, list) else [valor])
    return re.sub(r"[^a-z0-9]", "", " ".join(str(x) for x in vals).lower())


def _detectar_atribuicao(texto: str, specs_por_modelo: dict) -> list:
    """Token de spec atribuído a um modelo que NÃO o tem (mas outro tem).

    Heurística por frase: só aponta quando UM modelo é mencionado na frase.
    Alimenta avisos da auditoria; nunca bloqueia sozinha.
    """
    fichas = {str(nome): _base_specs(specs)
              for nome, specs in (specs_por_modelo or {}).items() if str(nome).strip()}
    achados = []
    for frase in re.split(r"(?<=[.!?])\s+", str(texto or "")):
        baixa = frase.lower()
        mencionados = [nome for nome in fichas if nome.lower() in baixa]
        if len(mencionados) != 1:
            continue
        alvo = mencionados[0]
        for match in list(TOKEN_SPEC.finditer(frase)) + list(VALOR_NUMERICO.finditer(frase)):
            token = match.group(0).strip()
            norm = re.sub(r"[^a-z0-9]", "", token.lower())
            if not norm or norm in fichas[alvo]:
                continue
            donos = [n for n in fichas if n != alvo and norm in fichas[n]]
            if donos:
                achados.append(f"{token} atribuido a {alvo}, mas consta em {', '.join(donos)}")
    return sorted(set(achados))[:8]


def _tokens_spec_suspeitos(texto: str, specs_pass: dict) -> list:
    """Subconjunto duro da detecção: tokens de spec (chip/GPU/padrão) ausentes
    da ficha. Um token desses fora da ficha NUNCA é legítimo (alucinação ou
    variante errada) — por isso alimenta o gate de bloqueio em gerar_comparativo.
    """
    vals = []
    for v in (specs_pass or {}).values():
        vals.extend(v if isinstance(v, list) else [v])
    base_token = re.sub(r"[^a-z0-9]", "", " ".join(str(x) for x in vals).lower())
    achados = []
    for m in TOKEN_SPEC.finditer(texto or ""):
        norm = re.sub(r"[^a-z0-9]", "", m.group(0).lower())
        if norm and norm not in base_token:
            achados.append(m.group(0).strip())
    return sorted(set(achados))


def _detectar_hallucination(texto: str, specs_pass: dict) -> list:
    """Valores numéricos E tokens de spec do texto que NÃO constam em specs_PASS.

    Limite honesto: detecta token desconhecido ("Adreno 618" com specs dizendo
    "Adreno 610"), mas não má-atribuição ("ambos têm IP67" quando só um tem).
    Aceita specs como {chave: valor} ou {chave: [valores]} (multi-modelo).
    Números (preços etc.) são SÓ aviso — o bloqueio usa _tokens_spec_suspeitos.
    """
    vals = []
    for v in (specs_pass or {}).values():
        vals.extend(v if isinstance(v, list) else [v])
    base = " ".join(str(x) for x in vals)
    base_num = re.sub(r"[^\d ]", " ", base)
    base_flat = re.sub(r"\D", "", base)  # "188,5" do texto vira 1885; "188.5" da ficha também
    base_token = re.sub(r"[^a-z0-9]", "", base.lower())
    suspeitas = []
    for m in VALOR_NUMERICO.finditer(texto or ""):
        val = m.group(0).strip()
        numero = re.sub(r"[^\d]", "", val)
        if numero and numero not in base_num and numero not in base_flat:
            suspeitas.append(f"{val} não consta em specs_PASS")
    for m in TOKEN_SPEC.finditer(texto or ""):
        tok, norm = m.group(0).strip(), re.sub(r"[^a-z0-9]", "", m.group(0).lower())
        if norm and norm not in base_token:
            suspeitas.append(f"{tok} não consta em specs_PASS")
    return sorted(set(suspeitas))


LABEL_SPEC = {
    "tela.polegadas": "Tela (pol)",
    "tela.resolucao": "Resolução",
    "tela.tipo": "Tipo de tela",
    "tela.painel": "Tipo de tela",
    "tela.hz": "Taxa de atualização (Hz)",
    "tela.brilho.nits": "Brilho (nits)",
    "tela.contraste": "Contraste",
    "tela.protecao": "Proteção da tela",
    "armazenamento.gb": "Armazenamento (GB)",
    "armazenamento.tipo": "Tipo de armazenamento",
    "ram.gb": "RAM (GB)",
    "chipset.modelo": "Chipset",
    "gpu": "GPU",
    "cpu.nucleos": "CPU núcleos",
    "so": "Sistema operacional",
    "bateria.mah": "Bateria (mAh)",
    "bateria.carregamento_w": "Carregamento (W)",
    "carregamento.w": "Carregamento com fio (W)",
    "carregamento.sem_fio.w": "Carregamento sem fio (W)",
    "peso.g": "Peso (g)",
    "dimensoes": "Dimensões (mm)",
    "dimensoes.mm": "Dimensões (mm)",
    "certificacao": "Certificação",
    "resistencia.agua": "Resistência à água",
    "protecao_agua": "Proteção",
    "expansao": "Expansão de armazenamento",
    "camera.traseira.mp": "Câmera traseira (MP)",
    "camera.frontal.mp": "Câmera frontal (MP)",
    "camera.traseira_mp": "Câmera traseira (MP)",
    "camera.frontal_mp": "Câmera frontal (MP)",
    "camera.zoom.optico": "Zoom óptico",
    "video.max": "Vídeo máximo",
    "video.resolucao": "Resolução de vídeo",
    "rede.5g": "5G",
    "wifi.padrao": "Wi-Fi",
    "bluetooth.versao": "Bluetooth",
    "nfc": "NFC",
    "usb": "USB",
    "conectividade": "Conectividade",
    "construcao": "Construção",
    "antutu": "AnTuTu (pontos)",
    "processador": "Processador",
    "memoria.ram": "RAM (GB)",
    "armazenamento": "Armazenamento",
    "tela.taxa": "Taxa de atualização (Hz)",
    "tela.taxa_atualizacao": "Taxa de atualização (Hz)",
    "tela.hdr": "HDR",
    "portas": "Portas",
    "hdmi": "HDMI",
    "usb.portas": "Portas USB",
    "potencia.w": "Potência (W)",
    "consumo.kwh": "Consumo (kWh)",
    "capacidade.l": "Capacidade (L)",
    "autonomia.h": "Autonomia (h)",
    "impedancia.ohm": "Impedância (Ω)",
    "frequencia.hz": "Frequência (Hz)",
    "cancelamento.ruido": "Cancelamento de ruído",
    "codecs": "Codecs",
    "garantia": "Garantia",
}


def _video_valido(video: dict) -> bool:
    """Só aceita dict com youtube_id de 11 chars; resto nunca quebra a página."""
    return bool(video) and bool(YOUTUBE_ID_RE.match(str(video.get("youtube_id", ""))))


def montar_bloco_video(video: dict) -> str:
    """Seção 'review em vídeo' com facade: player só carrega após o clique.

    video: {youtube_id (obrigatório, 11 chars), titulo, canal,
            resumo?, pontos? (lista, máx 4), duracao? (texto, ex. '8:32')}.
    ID inválido/ausente -> "" (sem iframe, sem schema, sem erro).
    """
    if not _video_valido(video):
        return ""
    vid = str(video["youtube_id"])
    titulo = str(video.get("titulo") or "Review em vídeo").strip()
    canal = str(video.get("canal") or "").strip()
    resumo = str(video.get("resumo") or "").strip()
    pontos = [str(p).strip() for p in (video.get("pontos") or []) if str(p).strip()][:4]
    duracao = str(video.get("duracao") or "").strip()
    thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    watch = f"https://www.youtube.com/watch?v={vid}"
    if resumo:
        paras = f"<p>{html.escape(resumo)}</p>"
    elif canal:
        paras = f"<p>Review em vídeo do canal {html.escape(canal)}: {html.escape(titulo)}.</p>"
    else:
        paras = f"<p>{html.escape(titulo)}.</p>"
    ul = "".join(f"<li>{html.escape(p)}</li>" for p in pontos)
    ul = f"<ul>{ul}</ul>" if ul else ""
    credito_nome = f"canal {html.escape(canal)}" if canal else "YouTube"
    dur = f" ({html.escape(duracao)})" if duracao else ""
    return f"""<section class="video-review">
      <h2>O que dizem os reviews em vídeo</h2>
      {paras}
      {ul}
      <div class="cxaf-video" data-video-id="{vid}">
        <button type="button" class="cxaf-video-play" aria-label="Carregar e reproduzir {html.escape(titulo)}">
          <img src="{thumb}" alt="{html.escape(titulo)}" loading="lazy" width="480" height="360">
          <span class="cxaf-video-ico" aria-hidden="true">▶</span>
        </button>
        <p class="cxaf-video-credito">Vídeo: {html.escape(titulo)}{dur} — <a href="{watch}" target="_blank" rel="noopener">Assistir no YouTube ({credito_nome})</a></p>
      </div>
      <script>
      if (!window.__cxafVideo) {{ window.__cxafVideo = true;
        document.addEventListener("click", function (ev) {{
          var btn = ev.target.closest ? ev.target.closest(".cxaf-video-play") : null;
          if (!btn) return;
          var box = btn.closest(".cxaf-video");
          var id = box && box.getAttribute("data-video-id");
          if (!id) return;
          var frame = document.createElement("iframe");
          frame.setAttribute("src", "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0");
          frame.setAttribute("title", btn.getAttribute("aria-label") || "Vídeo do YouTube");
          frame.setAttribute("allow", "accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture");
          frame.setAttribute("allowfullscreen", "");
          frame.setAttribute("loading", "lazy");
          frame.style.cssText = "position:absolute;top:0;left:0;width:100%;height:100%;border:0";
          btn.replaceWith(frame);
        }});
      }}
      </script>
    </section>"""


def videoobject_jsonld(video: dict) -> str:
    """JSON-LD VideoObject só com dados conhecidos (nunca inventa uploadDate/duração)."""
    if not _video_valido(video):
        return ""
    vid = str(video["youtube_id"])
    dados = {
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": str(video.get("titulo") or "Review em vídeo").strip(),
        "description": str(video.get("resumo") or video.get("titulo") or "Review em vídeo").strip(),
        "thumbnailUrl": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        "embedUrl": f"https://www.youtube-nocookie.com/embed/{vid}",
    }
    if str(video.get("uploadDate") or "").strip():
        dados["uploadDate"] = str(video["uploadDate"]).strip()
    if str(video.get("duracao_iso") or "").strip():
        dados["duration"] = str(video["duracao_iso"]).strip()
    return _json_ld(dados)


def montar_tabela_specs(modelos: list) -> str:
    """Tabela comparativa a partir das chaves de specs (só dados verificados).

    Chave conhecida vira rótulo pt-BR (LABEL_SPEC); chave desconhecida é
    exibida como está para não inventar nome. Valor ausente sai '—'.
    Metadados (META_SPEC_KEYS, ex. youtube_id) nunca viram linha.
    """
    chaves = []
    for m in modelos:
        for k in (m.get("specs") or {}):
            if k in META_SPEC_KEYS or k.startswith("youtube_"):
                continue
            if k not in chaves:
                chaves.append(k)
    if not chaves:
        return ""
    th = "".join(f'<th scope="col">{html.escape(m.get("nome", ""))}</th>' for m in modelos)
    trs = "".join(
        f'<tr><th scope="row">{html.escape(LABEL_SPEC.get(k, k))}</th>'
        + "".join(f"<td>{html.escape(str((m.get('specs') or {}).get(k, '—')))}</td>" for m in modelos)
        + "</tr>"
        for k in chaves
    )
    return (f'<table class="compare-table" border="1" cellpadding="8" cellspacing="0">\n'
            f'  <thead><tr><th scope="col">Especificação</th>{th}</tr></thead>\n  <tbody>{trs}\n</tbody>\n</table>')


def _preco_br(valor) -> str:
    """Formata preço em pt-BR (R$ 1.500,50). Ausente/inválido -> ''.

    Aceita número (int/float) ou string ('1600', '1.600,00', '1500.5',
    'R$ 1.600,00'). Valor nulo/None nunca vira 'R$ None'.
    """
    if valor is None:
        return ""
    if isinstance(valor, (int, float)):
        return f"{float(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    s = str(valor).strip().replace("R$", "").replace("\xa0", "").replace(" ", "")
    if not s:
        return ""
    s = re.sub(r"(?<=\d)\.(?=\d{3}(?:[.,]|$))", "", s)  # tira ponto de milhar
    s = s.replace(",", ".")
    try:
        return _preco_br(float(s))
    except ValueError:
        return str(valor).strip()


def _preco_numerico(valor) -> float:
    """Preço em float para gráfico/schema; inválido -> None."""
    texto = _preco_br(valor)
    if not texto:
        return None
    try:
        return float(texto.replace("R$", "").replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _chave_data(texto: str):
    """Chave de ordenação para datas ISO ou DD/MM/AAAA; resto vai ao fim."""
    valor = str(texto or "").strip().split("T")[0]
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return (0, datetime.strptime(valor, formato).isoformat())
        except ValueError:
            continue
    return (1, valor)


def _dados_grafico(price_history: dict) -> dict:
    """Série numérica alinhada por data: {"labels": [...], "datasets": [...]}.

    Corrige dois defeitos do gráfico anterior: o eixo usava só as datas do
    PRIMEIRO modelo (dessincronizando os demais) e os valores iam crus — o
    coletor entrega "R$ 5.999,00", que o Chart.js não trata como número.
    A união das datas de todos os modelos vira o eixo; lacuna é None.
    """
    series, datas = {}, {}
    for modelo, pontos in (price_history or {}).items():
        serie = {}
        for ponto in pontos or []:
            if not isinstance(ponto, dict):
                continue
            preco = _preco_numerico(ponto.get("preco"))
            data = str(ponto.get("data") or "").strip()
            if preco is None or not data:
                continue
            serie[data] = preco
            datas[data] = _chave_data(data)
        if serie:
            series[str(modelo)] = serie
    if not series:
        return {"labels": [], "datasets": []}
    labels = sorted(datas, key=lambda d: datas[d])
    return {
        "labels": labels,
        "datasets": [{"label": modelo, "data": [serie.get(d) for d in labels]}
                     for modelo, serie in series.items()],
    }


def _json_ld(dados: dict) -> str:
    """JSON-LD com escape seguro para dentro de <script>."""
    texto = json.dumps(dados, ensure_ascii=False)
    return ('<script type="application/ld+json">'
            + texto.replace("<", "\\u003c") + "</script>")


def _entidade_produto(modelo: dict, categoria: str, price_history: dict = None) -> dict:
    """Product JSON-LD; Offer só com preço datado e fonte verificável.

    Nunca inventa disponibilidade, validade ou imagem: o preço vem do ponto
    mais recente do histórico e a URL, do marketplace que o originou.
    """
    nome = str(modelo.get("nome") or "")
    entidade = {"@type": "Product", "name": nome, "category": categoria}
    imagem = modelo.get("imagem") if isinstance(modelo, dict) else None
    if (isinstance(imagem, dict)
            and str(imagem.get("url") or "").startswith("https://")
            and str(imagem.get("credito") or "").strip()):
        entidade["image"] = str(imagem["url"]).strip()
    ponto = _pontos_de_preco(price_history, nome)
    if ponto:
        oferta = {"@type": "Offer", "price": ponto[0], "priceCurrency": "BRL"}
        if str(ponto[2]).startswith("http"):
            oferta["url"] = ponto[2]
        entidade["offers"] = oferta
    return entidade


def _normalizar_texto(texto) -> str:
    valor = unicodedata.normalize("NFKD", str(texto or "").casefold())
    return "".join(c for c in valor if not unicodedata.combining(c))


def _sumario(secoes_html: str) -> tuple:
    """Dá id a cada <h2> e monta o sumário. Devolve (html, sumario_html)."""
    itens = []
    usados = {}

    def _troca(match):
        conteudo = match.group(1)
        texto = re.sub(r"<[^>]+>", "", conteudo).strip()
        base = re.sub(r"[^a-z0-9]+", "-", _normalizar_texto(texto)).strip("-") or "secao"
        indice = usados.get(base, 0)
        usados[base] = indice + 1
        ident = base if indice == 0 else f"{base}-{indice + 1}"
        itens.append((ident, texto))
        return f'<h2 id="{ident}">{conteudo}</h2>'

    com_ids = re.sub(r"<h2(?:\s[^>]*)?>(.*?)</h2>", _troca, secoes_html or "",
                     flags=re.IGNORECASE | re.DOTALL)
    if not itens:
        return secoes_html, ""
    lis = "".join(f'<li><a href="#{i}">{html.escape(t)}</a></li>' for i, t in itens)
    return com_ids, (f'<nav class="toc" aria-label="Sumário">'
                     f'<h2>Neste artigo</h2><ol>{lis}</ol></nav>')


def _pontos_de_preco(price_history: dict, nome: str):
    """Ponto mais recente de preço do produto: (valor numérico, data, fonte)."""
    melhor, melhor_chave = None, None
    for ponto in ((price_history or {}).get(nome) or []):
        if not isinstance(ponto, dict):
            continue
        preco = _preco_numerico(ponto.get("preco"))
        data = str(ponto.get("data") or "").strip()
        if preco is None or not data:
            continue
        fonte = ""
        for campo in ("fonte", "url", "link", "fonte_preco"):
            valor = str(ponto.get(campo) or "").strip()
            if valor.startswith("http"):
                fonte = valor
                break
        chave = (_chave_data(data), bool(fonte))
        if melhor_chave is None or chave > melhor_chave:
            melhor, melhor_chave = (preco, data, fonte), chave
    return melhor


def _faq(modelos: list, price_history: dict = None, maximo: int = 6) -> list:
    """Perguntas/respostas factuais da ficha. Nunca inventa o que não existe.

    Só gera pergunta onde há resposta verificável: especificação com valores
    DIVERGENTES entre modelos ou preço datado no histórico.
    """
    modelos = [m for m in (modelos or []) if isinstance(m, dict)]
    perguntas = []
    chaves = []
    for modelo in modelos:
        for chave in (modelo.get("specs") or {}):
            if chave in META_SPEC_KEYS or chave.startswith("youtube_") or chave in chaves:
                continue
            chaves.append(chave)
    for chave in chaves:
        valores = {}
        for modelo in modelos:
            valor = (modelo.get("specs") or {}).get(chave)
            texto = str(valor).strip() if valor is not None else ""
            if not texto or texto == "—":
                continue
            valores.setdefault(texto, []).append(str(modelo.get("nome") or "").strip())
        if len(valores) < 2:
            continue
        rotulo = LABEL_SPEC.get(chave, chave)
        resposta = "; ".join(f"{', '.join(nomes)}: {valor}"
                             for valor, nomes in valores.items())
        perguntas.append((f"Qual a diferença em {rotulo.lower()} entre os modelos?", resposta))
        if len(perguntas) >= maximo:
            break
    for modelo in modelos:
        ponto = _pontos_de_preco(price_history, str(modelo.get("nome") or ""))
        if not ponto:
            continue
        preco, data, fonte = ponto
        texto = f"R$ {_preco_br(preco)}, capturado em {data}"
        texto += f" na fonte {fonte}." if fonte else " (sem link de marketplace verificado)."
        perguntas.append((f"Qual o preço do {modelo.get('nome')}?", texto))
        if len(perguntas) >= maximo:
            break
    return perguntas[:maximo]


def _faq_html(perguntas: list) -> str:
    if not perguntas:
        return ""
    itens = "".join(
        f"<details><summary>{html.escape(p)}</summary><p>{html.escape(r)}</p></details>"
        for p, r in perguntas)
    return f'<section id="faq"><h2>Perguntas frequentes</h2>{itens}</section>'


def _faq_jsonld(perguntas: list) -> str:
    if not perguntas:
        return ""
    return _json_ld({
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": p,
                        "acceptedAnswer": {"@type": "Answer", "text": r}}
                       for p, r in perguntas],
    })


def _figura_produto(modelo: dict) -> str:
    """Imagem só com URL https, crédito e alt fornecidos pelo chamador.

    Nunca usa og_image/fotos coletados automaticamente: direito de imagem
    exige confirmação humana (hierarquia de fontes do AGENTS.md).
    """
    dado = modelo.get("imagem") if isinstance(modelo, dict) else None
    if not isinstance(dado, dict):
        return ""
    url = str(dado.get("url") or "").strip()
    credito = str(dado.get("credito") or "").strip()
    if not url.startswith("https://") or not credito:
        return ""
    alt = str(dado.get("alt") or modelo.get("nome") or "").strip()
    return (f'<figure class="produto-imagem">'
            f'<img src="{html.escape(url, quote=True)}" alt="{html.escape(alt, quote=True)}" loading="lazy">'
            f'<figcaption>{html.escape(credito)}</figcaption></figure>')


def _galeria(modelos: list) -> str:
    figuras = "".join(_figura_produto(m) for m in (modelos or []))
    if not figuras:
        return ""
    return (f'<section id="imagens"><h2>Imagens dos produtos</h2>'
            f'<div class="galeria">{figuras}</div></section>')


def _frase_metodo(modelos: list, price_history: dict = None, video: dict = None) -> str:
    """Linha de método do modelo editorial: o que foi feito e o que NÃO foi."""
    modelos = [m for m in (modelos or []) if isinstance(m, dict)]
    com_fonte = [m for m in modelos if str(m.get("fonte") or "").strip()]
    partes = []
    if com_fonte:
        partes.append("ficha de fabricante" + (" para cada modelo"
                      if len(com_fonte) == len(modelos) else " quando disponível"))
    if price_history:
        partes.append("preços datados quando disponíveis")
    if video:
        partes.append("vídeo-review indicado")
    detalhe = (": " + ", ".join(partes)) if partes else ""
    return (f'<p class="metodo"><strong>Método:</strong> '
            f'{html.escape("Análise documental" + detalhe)}. '
            "Os produtos não foram testados em mãos pela ConexoTech.</p>")


def _bloco_criterios(modelos: list, criterios: list) -> str:
    """Veredito POR CRITÉRIO a partir do vencedor declarado na entrada.

    Não infere vencedor: se ``win`` é inválido, mostra os valores sem destaque.
    """
    nomes = [str(m.get("nome") or "") for m in (modelos or []) if isinstance(m, dict)]
    itens = []
    for criterio in criterios or []:
        if not isinstance(criterio, dict):
            continue
        label = str(criterio.get("label") or "").strip()
        vals = criterio.get("vals") if isinstance(criterio.get("vals"), list) else []
        if not label or not vals:
            continue
        try:
            win = int(criterio.get("win", -1))
        except (TypeError, ValueError):
            win = -1
        if not 0 <= win < len(nomes) or win >= len(vals):
            pares = [f"{n}: {v}" for n, v in zip(nomes, vals) if str(v).strip()]
            itens.append(f"{label}: " + ("; ".join(pares) if pares else "sem valores"))
            continue
        vencedor = nomes[win]
        valor = str(vals[win]).strip()
        outros = [f"{n}: {v}" for i, (n, v) in enumerate(zip(nomes, vals))
                  if i != win and str(v).strip()]
        texto = f"{label}: vence {vencedor}" + (f" ({valor})" if valor else "")
        if outros:
            texto += "; " + "; ".join(outros)
        itens.append(texto)
    if not itens:
        return ""
    lis = "".join(f"<li>{html.escape(i)}</li>" for i in itens)
    return (f'<section id="veredito-por-criterio"><h2>Veredito por critério</h2>'
            f'<ul>{lis}</ul></section>')


def _bloco_recomendacao(texto: str) -> str:
    valor = str(texto or "").strip()
    if not valor:
        return ""
    return (f'<section id="recomendacao"><h2>Recomendação condicional</h2>'
            f'<p>{html.escape(valor)}</p></section>')


def _bloco_links_internos(links: list) -> str:
    """Até 3 links internos JÁ publicados, fornecidos pelo chamador."""
    itens = []
    for link in links or []:
        if not isinstance(link, dict):
            continue
        url = str(link.get("url") or "").strip()
        titulo = str(link.get("titulo") or "").strip()
        if not titulo or not url.startswith("https://"):
            continue
        itens.append(f'<li><a href="{html.escape(url, quote=True)}">'
                     f'{html.escape(titulo)}</a></li>')
        if len(itens) >= 3:
            break
    if not itens:
        return ""
    return f'<section id="leia-tambem"><h2>Leia também</h2><ul>{"".join(itens)}</ul></section>'


def _revisar_secoes(conteudo: str, fontes: list) -> dict:
    """Segunda passada determinística sobre o texto sanitizado.

    Não reescreve e não aprova: aponta o que exige olho humano antes do Gate.
    """
    pendencias = []
    secoes = len(re.findall(r"<h2\b", conteudo or "", re.IGNORECASE))
    if secoes < 3:
        pendencias.append(f"poucas seções ({secoes}): comparativo completo tem ao menos 3")
    if not re.search(r'class="fonte-ref"', conteudo or ""):
        pendencias.append("nenhuma citação de fonte sobreviveu à sanitização")
    if re.search(r"\[fonte:", conteudo or "", re.IGNORECASE):
        pendencias.append("marcador de fonte não resolvido no corpo")
    if re.search(r"\[[A-ZÁÉÍÓÚÇ][A-ZÁÉÍÓÚÇ0-9 :_-]+\]", conteudo or ""):
        pendencias.append("marcador de placeholder em caixa alta no texto")
    if fontes and not any(str(f).strip() for f in fontes):
        pendencias.append("lista de fontes vazia")
    return {"ok": not pendencias, "secoes": secoes, "pendencias": pendencias}


def _precos_em_texto(price_history: dict) -> str:
    """Fallback textual do gráfico de preço (a informação não some sem Chart.js).

    Ponto sem preço válido (None/vazio) é ignorado — nunca vira 'R$ None'.
    """
    itens = []
    for modelo, pontos in (price_history or {}).items():
        if not pontos:
            continue
        pedacos = []
        for p in pontos:
            pr = _preco_br(p.get("preco"))
            if not pr:
                continue
            pedacos.append(f"{p.get('data', '?')}: R$ {pr}")
        if pedacos:
            itens.append(f"<li><b>{html.escape(modelo)}</b>: {html.escape(', '.join(pedacos))}</li>")
    if not itens:
        return ""
    return (f'<details class="price-fallback"><summary>Ver histórico em texto</summary>'
            f'<ul>{"".join(itens)}</ul></details>')


def montar_pagina(titulo: str, descricao: str, modelos: list, categoria: str,
                  secoes_html: str, price_history: dict = None, data_iso: str = "",
                  video: dict = None, criterios: list = None,
                  recomendacao: str = "", links_internos: list = None) -> str:
    """Página completa no padrão publicado (head/meta/JSON-LD/Chart/AdSense).

    video: dict do bloco de review em vídeo (ver montar_bloco_video) ou None.
    criterios: [{label, vals, win}] para o veredito por critério.
    links_internos: [{titulo, url}] já publicados; no máximo 3 entram.
    """
    data_iso = data_iso or datetime.now(timezone.utc).isoformat()
    nomes = " vs ".join(m.get("nome", "") for m in modelos)
    artigo_ld = _json_ld({
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": nomes,
        "datePublished": data_iso,
        "dateModified": data_iso,
        "author": {"@type": "Person", "name": "Reinaldo Mendes"},
        "about": [_entidade_produto(m, categoria, price_history) for m in modelos],
    })
    tabela = montar_tabela_specs(modelos)
    bloco_video = montar_bloco_video(video)
    video_ld = videoobject_jsonld(video)
    secoes_com_ids, sumario = _sumario(secoes_html)
    perguntas = _faq(modelos, price_history)
    faq_html = _faq_html(perguntas)
    faq_ld = _faq_jsonld(perguntas)
    galeria = _galeria(modelos)
    metodo = _frase_metodo(modelos, price_history, video)
    criterios_html = _bloco_criterios(modelos, criterios)
    recomendacao_html = _bloco_recomendacao(recomendacao)
    links_html = _bloco_links_internos(links_internos)
    grafico = ""
    dados_grafico = _dados_grafico(price_history)
    if dados_grafico["datasets"] and _precos_em_texto(price_history):
        hist_json = json.dumps(dados_grafico, ensure_ascii=False).replace("<", "\\u003c")
        grafico = f"""
    <section id="price-history">
      <h2>Histórico de preço</h2>
      <canvas id="priceChart" width="600" height="300"></canvas>
      {_precos_em_texto(price_history)}
      <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.9/dist/chart.umd.min.js" integrity="sha384-b0GXujLkk9eYYSmcSfoyZbfyElGAQnDyY0skCHSG6w3JgTMFnz11ggrTAr7seu9f" crossorigin="anonymous" defer></script>
      <script>
        document.addEventListener('DOMContentLoaded', function () {{
          const hist = {hist_json};
          const ctx = document.getElementById('priceChart');
          if (!ctx || typeof Chart === 'undefined') return;
          const datasets = hist.datasets.map((d, i) => ({{
            label: d.label, data: d.data,
            borderColor: ['#1976d2','#d32f2f','#388e3c'][i%3], fill: false }}));
          new Chart(ctx, {{type:'line', data: {{labels: hist.labels, datasets}}, options: {{responsive:true}}}});
        }});
      </script>
    </section>"""
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(titulo)} | ConexoTech</title>
  <meta name="description" content="{html.escape(descricao)}">
  {artigo_ld}
  {faq_ld}
{video_ld}
</head>
<body>
  <article>
    <h1>{html.escape(titulo)}</h1>
    {sumario}
    {metodo}
{secoes_com_ids}
    {bloco_video}
    {galeria}
    <section id="tabela-comparativa">
      <h2>Tabela comparativa</h2>
      {tabela}
    </section>
    {criterios_html}
    {grafico}
    {faq_html}
    {recomendacao_html}
    {links_html}
    <div class="adsense"><!-- adsense-top --></div>
    <div class="adsense"><!-- adsense-middle --></div>
    <div class="adsense"><!-- adsense-bottom --></div>
  </article>
</body>
</html>"""


CAMPOS_VIDEO_FICHA = {
    "youtube_id": "youtube_id", "youtube_titulo": "titulo", "youtube_canal": "canal",
    "youtube_resumo": "resumo", "youtube_pontos": "pontos", "youtube_duracao": "duracao",
    "youtube_uploadDate": "uploadDate", "youtube_duracao_iso": "duracao_iso",
    "youtube_views": "views",
}


def _video_da_ficha(modelos: list) -> dict:
    """Monta o vídeo a partir dos campos youtube_* da ficha.

    Critério do proprietário (11-14/12/2026): português primeiro; entre os
    em português, o de MAIOR número de visualizações; outro idioma só sem
    opção em português. Sem youtube_id válido -> {}.
    """
    from src.collectors.sugerir_video import eh_pt

    candidatos = []
    for ordem, modelo in enumerate(modelos or []):
        specs = modelo.get("specs") or {}
        vid = str(specs.get("youtube_id", ""))
        if not YOUTUBE_ID_RE.match(vid):
            continue
        video = {"youtube_id": vid}
        for campo_ficha, chave in CAMPOS_VIDEO_FICHA.items():
            if chave == "youtube_id":
                continue
            valor = specs.get(campo_ficha)
            if isinstance(valor, list):
                itens = [str(p).strip() for p in valor if str(p).strip()]
                if itens:
                    video[chave] = itens
            elif valor is not None and str(valor).strip():
                video[chave] = str(valor).strip()
        video["_ordem"] = ordem
        candidatos.append(video)
    if not candidatos:
        return {}
    escolhido = max(candidatos, key=lambda v: (
        eh_pt(v.get("titulo", "")),
        int(re.sub(r"\D", "", str(v.get("views") or "0")) or 0),
        -v["_ordem"],
    ))
    escolhido.pop("_ordem", None)
    return escolhido


def gerar_comparativo(modelos: list, categoria: str = "celular", price_history: dict = None,
                      chamar_llm=None, unknown_fields: list = None, video: dict = None,
                      forcar: bool = False, editorial_brief: dict = None,
                      criterios: list = None, recomendacao: str = "",
                      links_internos: list = None) -> dict:
    """Orquestra: prompt -> LLM (injetável p/ testes) -> travas -> página + auditoria.

    modelos: [{nome, specs:{...}, fonte, data_lancamento?, imagem?}]. chamar_llm(system, user_payload) -> str.
    data_lancamento (AAAA-MM) vai ao payload p/ a regra de recência do prompt.
    video: dict do bloco de review em vídeo (ver montar_bloco_video); quando None,
    é montado automaticamente dos campos youtube_* da ficha (ver _video_da_ficha).
    criterios/recomendacao/links_internos seguem o modelo único de artigos
    (docs/MODELO_ARTIGOS_CONEXOTECH_V1.md §3.5): veredito por critério,
    recomendação condicional e no máximo 3 links já publicados.
    Nunca inventa: sem specs, seções saem com '— não informado'.
    Gate: spec fora da ficha (chip/GPU/padrão) BLOQUEIA a saída, salvo forcar=True
    (override explícito humano, registrado na auditoria).
    """
    from .prompt import montar_system_prompt
    if len(modelos or []) > 3:
        return {"erro": "comparativo aceita no maximo 3 produtos (limite do fluxo atual)"}
    specs_pass = {m.get("nome", ""): dict(m.get("specs") or {}) for m in modelos}
    fontes = sorted({m.get("fonte", "") for m in modelos if m.get("fonte")})
    datas_lancamento = {m.get("nome", ""): m.get("data_lancamento", "") for m in modelos
                        if m.get("data_lancamento")}
    if video is None:
        video = _video_da_ficha(modelos)
    system = montar_system_prompt(categoria)
    # Editorial direction reaches the actual LLM before text generation.
    # A supplied brief must be valid; no silent downgrade to generic writing.
    from mkt_flow_p0.editorial_prompt_contract import prepare_editorial_prompt
    system = prepare_editorial_prompt(system, editorial_brief, genre="comparativo")
    payload = {"modelos": [m.get("nome") for m in modelos], "categoria": categoria,
               "specs_PASS": specs_pass, "price_history": price_history or {},
               "unknown_fields": unknown_fields or [], "video_review": video or {},
               "datas_lancamento": datas_lancamento, "fontes": fontes}
    if chamar_llm is None:
        from src.evergreen import gerar_texto
        import json as _j
        r = gerar_texto(system, _j.dumps(payload, ensure_ascii=False))
        if "erro" in r:
            return {"erro": r["erro"]}
        texto_llm = r["texto"]
        provedor = r.get("provedor", "?")
    else:
        texto_llm = chamar_llm(system, payload)
        provedor = "injetado"
    texto_llm = _remover_alusao_teste(texto_llm)
    # Une specs dos modelos SEM sobrescrever (mesma chave, valores diferentes)
    uniao_specs: dict = {}
    for s in specs_pass.values():
        for k, v in (s or {}).items():
            uniao_specs.setdefault(k, []).append(v)
    suspeitas = _detectar_hallucination(texto_llm, uniao_specs)
    atribuicoes = _detectar_atribuicao(texto_llm, specs_pass)
    duras = _tokens_spec_suspeitos(texto_llm, uniao_specs)
    if duras and not forcar:
        return {"erro": "BLOQUEADO: spec fora da ficha: " + "; ".join(duras[:8]),
                "suspeitas_hallucination": suspeitas,
                "suspeitas_atribuicao": atribuicoes, "bloqueio_specs": duras,
                "auditoria": {"specs_usadas": list(uniao_specs), "fontes": fontes,
                              "unknown_fields": unknown_fields or [],
                              "video_id": (video or {}).get("youtube_id", ""),
                              "forcar": False}}
    secoes = _sanitizar_llm_html(texto_llm, fontes)
    revisao = _revisar_secoes(secoes, fontes)
    nomes = " vs ".join(m.get("nome", "") for m in modelos)
    titulo = f"{nomes}: qual escolher? ({categoria})"
    html_pag = montar_pagina(
        titulo,
        f"Comparação entre {nomes}: ficha técnica, tabela de critérios e limites da evidência disponível.",
        modelos, categoria, secoes, price_history, video=video,
        criterios=criterios, recomendacao=recomendacao, links_internos=links_internos)
    return {"titulo": titulo, "html": html_pag, "provedor": provedor,
            "suspeitas_hallucination": suspeitas,
            "suspeitas_atribuicao": atribuicoes, "revisao": revisao,
            "auditoria": {"specs_usadas": list(uniao_specs), "fontes": fontes,
                          "unknown_fields": unknown_fields or [],
                          "video_id": (video or {}).get("youtube_id", ""),
                          "forcar": forcar, "revisao_ok": revisao["ok"]}}

