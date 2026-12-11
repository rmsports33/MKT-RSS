"""Origem autoral (Fase 1) — MKT-RSS / ConexoTech.

Fase 0 (Contrato Review v1, aprovado pelo Reinaldo em 10/12/2026) decidiu:

- D1: método documental — ficha oficial + vídeo-review aprovado por humano,
  "medido por [canal]", nunca "nós testamos".
- D2: nota pública 0-10; 0-100 só como índice interno de prontidão.
- D3: links internos até 3, só relevantes, sem quota mínima.
- D4: MKT-RSS é o executor canônico/publicador; ChatGPT/OpenCode só apoio.
- D5: review 100% documental permitido, com piso: ficha oficial + pelo menos
  1 vídeo-review aprovado por humano + preço datado ou "não divulgado";
  abaixo do piso é ficha/guia, não review.

Este módulo instrumenta a origem autoral no motor, sem gerar review
(Fase 2), sem posts sociais (Fase 3), sem tocar no Gate e sem escrever no
WordPress. A saída é um pacote autoral validado + proveniencia.json no
padrão do ViewFinity S7, sempre com review_status=PENDING_HUMAN_REVIEW.

Decisão documentada (Fase 1): são DOIS origin_kind novos, porque as regras
de validação diferem de forma material:

- ORIGINAL_TOPIC: pauta de tema/assunto, sem produto específico. Exige
  tema, gênero, pelo menos 1 fonte oficial e imagem licenciada. Não exige
  especificações, vídeo-review nem preço.
- PRODUCT_DATA: pauta de produto (review/comparativo). Exige tudo do
  ORIGINAL_TOPIC mais: especificações só da fonte oficial, vídeo-review
  aprovado por humano e preço datado ou "não divulgado" (piso D5).

Nada aqui relaxa os tipos existentes: RSS_LIVE, QUEUED_RSS,
EXTERNAL_PAUTA e EXTERNAL_CONTENT continuam exatamente como estavam.
O rewriter.py não é chamado nem alterado: ele continua exigindo
texto-fonte. O briefing autoral é planejado a partir dos fatos da pauta
(via plan_brief_from_pauta, em editorial_development.py), nunca a partir
de texto inventado.

Fail-closed: qualquer pauta sem fonte oficial, com preço sem data, com
alegação de teste próprio ou com imagem sem direitos confirmados é
rejeitada com ValueError e não produz pacote nem proveniência.
"""

import copy
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from mkt_flow_p0.editorial_substance import GENRES, brief_hash, normalize_brief

ORIGENS_AUTORIAS = frozenset({"ORIGINAL_TOPIC", "PRODUCT_DATA"})
# O transporte assinado anterior só aceitava RSS; a Fase 1 amplia o
# conjunto sem abrir publicação: publish_package continua exigindo
# conteúdo de artigo com content_sha256 correspondente (ver
# editorial_transport.ORIGENS_ACEITAS_TRANSPORTE).
ORIGENS_TRANSPORTE_LEGADO = frozenset({"RSS_LIVE", "QUEUED_RSS"})

SCHEMA_PACOTE_AUTORAL = "conexo-authorial-origin/1"
GENEROS_COM_PRODUTO = frozenset({"review", "comparativo"})

_FRASES_TESTE_PROPRIO = (
    "testamos",
    "testei",
    "nós testamos",
    "nos testamos",
    "medi ",
    "medimos",
    "benchmark próprio",
    "benchmark proprio",
    "uso real",
    "testado por nós",
    "testado por nos",
)


def _url_valida(value):
    """Mesmas regras de editorial_identity._url_valida, sem importar privado."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    try:
        u = urlsplit(value)
        return (u.scheme == "https" and bool(u.hostname) and "." in u.hostname
                and not u.username and not u.password and u.port in (None, 443)
                and not u.fragment and not u.hostname.endswith("."))
    except ValueError:
        return False


def _texto_obrigatorio(value, *, minimo, maximo, campo):
    if not isinstance(value, str) or not minimo <= len(value.strip()) <= maximo:
        raise ValueError(f"pauta invalida: {campo}")
    return value.strip()


def _sem_teste_proprio(texto, *, campo):
    baixo = (texto or "").lower()
    if any(frase in baixo for frase in _FRASES_TESTE_PROPRIO):
        raise ValueError(f"pauta invalida: alegacao de teste proprio em {campo}")
    return texto


def _validar_fatos(fatos, *, campo):
    if not isinstance(fatos, list) or not 1 <= len(fatos) <= 8:
        raise ValueError(f"pauta invalida: fatos de {campo}")
    limpos = []
    for fato in fatos:
        fato = _texto_obrigatorio(fato, minimo=10, maximo=600, campo=campo)
        _sem_teste_proprio(fato, campo=campo)
        limpos.append(fato)
    return limpos


def _validar_preco(preco, *, nome_produto):
    """Valida evidência de preço. Ausência (None) é válida: vira 'não divulgado'.

    Preço presente sem data, sem URL de oferta, sem marketplace, sem
    vendedor ou com produto divergente falha fechada. Nunca se usa a data
    da execução como data de captura.
    """
    if preco is None:
        return None
    if not isinstance(preco, dict):
        raise ValueError("pauta invalida: preco")
    if "coletar" in preco:
        if set(preco) != {"coletar"}:
            raise ValueError("pauta invalida: preco com coleta e evidencia misturados")
        coleta = preco["coletar"]
        if not isinstance(coleta, dict) or not isinstance(coleta.get("nome_produto"), str):
            raise ValueError("pauta invalida: coleta de preco sem nome_produto")
        from mkt_flow_p0.price_collector import coletar_preco_produto
        resultado = coletar_preco_produto(
            coleta["nome_produto"],
            asin=coleta.get("asin"),
            ml_item_id=coleta.get("ml_item_id"),
            shopee_item_id=coleta.get("shopee_item_id"),
            shopee_shop_id=coleta.get("shopee_shop_id"),
        )
        if not resultado.get("ok"):
            raise ValueError("pauta invalida: coleta de preco sem evidencia verificavel")
        preco = {
            "marketplace": resultado["marketplace"],
            "preco_br": resultado["preco_br"],
            "data_captura": resultado["data_captura"],
            "url_oferta": resultado["url_oferta"],
            "produto": coleta["nome_produto"],
            # O coletor verifica vendedor internamente, mas seu retorno
            # público não expõe o nome; registra-se o fato sem inventar nome.
            "vendedor": "verificado_pelo_coletor",
        }
    from mkt_flow_p0.price_collector import normalizar_data_captura, normalizar_preco
    if set(preco) != {"marketplace", "preco_br", "data_captura", "url_oferta",
                      "produto", "vendedor"}:
        raise ValueError("pauta invalida: campos de preco")
    preco_br = normalizar_preco(preco["preco_br"])
    data_captura = normalizar_data_captura(preco["data_captura"])
    if (not preco_br or not data_captura
            or not _url_valida(preco["url_oferta"])
            or not isinstance(preco["marketplace"], str) or not preco["marketplace"].strip()
            or not isinstance(preco["vendedor"], str) or not preco["vendedor"].strip()
            or preco["produto"] != nome_produto):
        raise ValueError("pauta invalida: preco sem evidencia (valor, data, url, vendedor ou produto)")
    return {
        "marketplace": preco["marketplace"].strip(),
        "preco_br": preco_br,
        "data_captura": data_captura,
        "url_oferta": preco["url_oferta"],
        "produto": nome_produto,
        "vendedor": preco["vendedor"].strip(),
    }


def validar_pauta(pauta):
    """Valida uma pauta estruturada autoral e devolve a cópia normalizada.

    Fail-closed (ValueError) em: pauta sem fonte oficial, preço sem data,
    teste próprio declarado ou insinuado, imagem sem direitos confirmados,
    especificação sem fonte oficial, vídeo sem aprovação humana (quando
    exigido pelo piso D5) e links internos acima de 3 ou fora do site.
    """
    if not isinstance(pauta, dict):
        raise ValueError("pauta invalida: nao e um objeto")
    permitidos = {"kind", "slug", "titulo", "genero", "tema", "produto",
                  "fontes_oficiais", "especificacoes", "video_review", "preco",
                  "imagem", "links_internos", "teste_proprio", "briefing"}
    desconhecidos = set(pauta) - permitidos
    if desconhecidos:
        raise ValueError(f"pauta invalida: campos desconhecidos {sorted(desconhecidos)}")
    kind = pauta.get("kind")
    if kind not in ORIGENS_AUTORIAS:
        raise ValueError("pauta invalida: kind deve ser ORIGINAL_TOPIC ou PRODUCT_DATA")
    genero = pauta.get("genero")
    if genero not in GENRES:
        raise ValueError("pauta invalida: genero")
    slug = pauta.get("slug")
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("pauta invalida: slug")
    titulo = _texto_obrigatorio(pauta.get("titulo"), minimo=15, maximo=250, campo="titulo")
    tema = _texto_obrigatorio(pauta.get("tema"), minimo=10, maximo=500, campo="tema")
    _sem_teste_proprio(titulo, campo="titulo")
    _sem_teste_proprio(tema, campo="tema")
    if pauta.get("teste_proprio"):
        raise ValueError("pauta invalida: teste proprio nao permitido na origem autoral")

    produto = pauta.get("produto")
    if kind == "PRODUCT_DATA":
        if not isinstance(produto, dict) or not isinstance(produto.get("nome"), str) \
                or not produto["nome"].strip():
            raise ValueError("pauta invalida: PRODUCT_DATA exige produto.nome")
        produto = {"nome": produto["nome"].strip()}
        if isinstance(pauta["produto"].get("marca"), str) and pauta["produto"]["marca"].strip():
            produto["marca"] = pauta["produto"]["marca"].strip()
    elif produto is not None:
        raise ValueError("pauta invalida: ORIGINAL_TOPIC nao aceita produto")

    fontes = pauta.get("fontes_oficiais")
    if not isinstance(fontes, list) or not fontes or len(fontes) > 8:
        raise ValueError("pauta invalida: fontes_oficiais")
    fontes_norm, urls_fontes = [], set()
    for fonte in fontes:
        if not isinstance(fonte, dict) or set(fonte) != {"nome", "url", "fatos"}:
            raise ValueError("pauta invalida: fonte oficial")
        if not _url_valida(fonte["url"]) or fonte["url"] in urls_fontes:
            raise ValueError("pauta invalida: url de fonte oficial")
        nome = _texto_obrigatorio(fonte["nome"], minimo=2, maximo=120, campo="fonte.nome")
        fontes_norm.append({"nome": nome, "url": fonte["url"],
                            "fatos": _validar_fatos(fonte["fatos"], campo="fonte.fatos")})
        urls_fontes.add(fonte["url"])

    specs = pauta.get("especificacoes") or []
    if not isinstance(specs, list) or len(specs) > 60:
        raise ValueError("pauta invalida: especificacoes")
    if kind == "PRODUCT_DATA" and not specs:
        raise ValueError("pauta invalida: PRODUCT_DATA exige especificacoes da fonte oficial")
    specs_norm = []
    for spec in specs:
        if not isinstance(spec, dict) or set(spec) != {"rotulo", "valor", "fonte_url"}:
            raise ValueError("pauta invalida: especificacao")
        if spec["fonte_url"] not in urls_fontes:
            raise ValueError("pauta invalida: especificacao sem fonte oficial declarada")
        specs_norm.append({
            "rotulo": _texto_obrigatorio(spec["rotulo"], minimo=1, maximo=80, campo="spec.rotulo"),
            "valor": _texto_obrigatorio(spec["valor"], minimo=1, maximo=300, campo="spec.valor"),
            "fonte_url": spec["fonte_url"],
        })

    video = pauta.get("video_review")
    if kind == "PRODUCT_DATA" and genero in GENEROS_COM_PRODUTO:
        if not isinstance(video, dict):
            raise ValueError("pauta invalida: PRODUCT_DATA (review/comparativo) exige video_review aprovado por humano (piso D5)")
    video_norm = None
    if video is not None:
        if not isinstance(video, dict) or set(video) != {"canal", "url", "timestamp", "fatos",
                                                         "aprovado_por_humano", "aprovador"}:
            raise ValueError("pauta invalida: video_review")
        if video.get("aprovado_por_humano") is not True:
            raise ValueError("pauta invalida: video_review sem aprovacao humana")
        if not _url_valida(video["url"]):
            raise ValueError("pauta invalida: url do video_review")
        timestamp = video.get("timestamp") or ""
        if timestamp and not re.fullmatch(r"\d{1,3}:[0-5]\d", timestamp):
            raise ValueError("pauta invalida: timestamp do video_review")
        video_norm = {
            "canal": _texto_obrigatorio(video["canal"], minimo=2, maximo=120, campo="video.canal"),
            "url": video["url"],
            "timestamp": timestamp,
            "fatos": _validar_fatos(video["fatos"], campo="video.fatos"),
            "aprovado_por_humano": True,
            "aprovador": _texto_obrigatorio(video["aprovador"], minimo=3, maximo=80, campo="video.aprovador"),
        }

    nome_produto = produto["nome"] if produto else None
    if kind != "PRODUCT_DATA" and pauta.get("preco") is not None:
        raise ValueError("pauta invalida: ORIGINAL_TOPIC nao aceita preco")
    preco_norm = _validar_preco(pauta.get("preco"), nome_produto=nome_produto) \
        if kind == "PRODUCT_DATA" else None

    imagem = pauta.get("imagem")
    if not isinstance(imagem, dict) or set(imagem) != {"fonte", "url", "licenca",
                                                       "direitos_confirmados", "alt"}:
        raise ValueError("pauta invalida: imagem licenciada")
    if imagem.get("direitos_confirmados") is not True or not _url_valida(imagem["url"]):
        raise ValueError("pauta invalida: imagem sem direitos confirmados")
    imagem_norm = {
        "fonte": _texto_obrigatorio(imagem["fonte"], minimo=2, maximo=120, campo="imagem.fonte"),
        "url": imagem["url"],
        "licenca": _texto_obrigatorio(imagem["licenca"], minimo=2, maximo=200, campo="imagem.licenca"),
        "direitos_confirmados": True,
        "alt": _texto_obrigatorio(imagem["alt"], minimo=8, maximo=200, campo="imagem.alt"),
    }

    links = pauta.get("links_internos") or []
    if not isinstance(links, list) or len(links) > 3:
        raise ValueError("pauta invalida: links_internos (maximo 3, D3)")
    links_norm = []
    for link in links:
        if not isinstance(link, dict) or set(link) != {"url", "title"}:
            raise ValueError("pauta invalida: link interno")
        if not _url_valida(link["url"]) \
                or urlsplit(link["url"]).hostname != "conexotech.com.br":
            raise ValueError("pauta invalida: link interno fora do site")
        links_norm.append({"url": link["url"],
                           "title": _texto_obrigatorio(link["title"], minimo=3, maximo=200,
                                                       campo="link.title")})

    briefing = pauta.get("briefing")
    if briefing is not None:
        briefing = normalize_brief(briefing)
        if briefing["genre"] != genero:
            raise ValueError("pauta invalida: briefing de genero divergente")

    normalizada = {
        "kind": kind,
        "slug": slug,
        "titulo": titulo,
        "genero": genero,
        "tema": tema,
        "fontes_oficiais": fontes_norm,
        "especificacoes": specs_norm,
        "video_review": video_norm,
        "preco": preco_norm,
        "imagem": imagem_norm,
        "links_internos": links_norm,
    }
    if produto is not None:
        normalizada["produto"] = produto
    if briefing is not None:
        normalizada["briefing"] = briefing
    return normalizada


def texto_fonte_da_pauta(pauta):
    """Monta o texto-fonte do briefing só com fatos declarados na pauta.

    Nenhum fato novo é criado aqui: cada seção cita a fonte. O provedor
    recebe este texto como source_text de plan_brief_with_provider, que
    continua sendo o único caminho de briefing com provedor.
    """
    linhas = [f"Tema: {pauta['tema']}", f"Título de trabalho: {pauta['titulo']}"]
    if pauta.get("produto"):
        linhas.append(f"Produto: {pauta['produto']['nome']}")
    for fonte in pauta["fontes_oficiais"]:
        linhas.append(f"\nFonte oficial ({fonte['nome']}, {fonte['url']}):")
        linhas.extend(f"- {fato}" for fato in fonte["fatos"])
    if pauta["especificacoes"]:
        linhas.append("\nEspecificações (só da fonte oficial):")
        linhas.extend(f"- {s['rotulo']}: {s['valor']} [fonte: {s['fonte_url']}]"
                      for s in pauta["especificacoes"])
    if pauta.get("video_review"):
        video = pauta["video_review"]
        linhas.append(
            f"\nVídeo-review de terceiro (canal {video['canal']}, {video['url']}"
            + (f", {video['timestamp']}" if video["timestamp"] else "")
            + ", aprovado por humano; opinião de terceiro, não teste próprio):")
        linhas.extend(f"- {fato}" for fato in video["fatos"])
    if pauta.get("preco"):
        preco = pauta["preco"]
        linhas.append(
            f"\nPreço: {preco['preco_br']} em {preco['marketplace']}, "
            f"captado em {preco['data_captura']}, {preco['url_oferta']}.")
    else:
        linhas.append("\nPreço: não divulgado.")
    return "\n".join(linhas)


def planejar_briefing(pauta_normalizada, *, brief=None):
    """Planeja o briefing da pauta. Sem provedor, exige briefing fornecido.

    Devolve {"brief": ..., "modelo": ...}. "modelo" é "briefing_fornecido"
    quando o operador entrega o briefing, ou o modelo solicitado ao
    provedor por plan_brief_from_pauta.
    """
    if brief is not None:
        return {"brief": normalize_brief(brief), "modelo": "briefing_fornecido"}
    from mkt_flow_p0.editorial_development import plan_brief_from_pauta
    return plan_brief_from_pauta(pauta_normalizada)


def _json_canonico(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def criar_pacote_autoral(pauta_normalizada, brief, *, modelo):
    """Cria o pacote autoral validado. Não gera artigo, não escreve no WP."""
    brief = normalize_brief(brief)
    if brief["genre"] != pauta_normalizada["genero"]:
        raise ValueError("briefing de genero divergente da pauta")
    conteudo = {"pauta": pauta_normalizada, "brief": brief}
    content_sha256 = hashlib.sha256(
        _json_canonico(conteudo).encode("utf-8")).hexdigest()
    pacote = {
        "schema": SCHEMA_PACOTE_AUTORAL,
        "producer": "mkt_rss",
        "origin": {
            "system": "MKT-RSS",
            "kind": pauta_normalizada["kind"],
            "producer": "mkt_rss",
            "source_url": pauta_normalizada["fontes_oficiais"][0]["url"],
            "evidence": {
                "generation_status": "PASS",
                "stage": "authorial_origin_fase1",
                "article_generated": False,
                "content_sha256": content_sha256,
                "brief_hash": brief_hash(brief),
                "modelo": modelo,
            },
        },
        "pauta": copy.deepcopy(pauta_normalizada),
        "editorial_brief": brief,
        "review_status": "PENDING_HUMAN_REVIEW",
        "wordpress_written": False,
    }
    pacote["content_sha256"] = content_sha256
    pacote["handoff_version_sha256"] = hashlib.sha256(
        _json_canonico({k: v for k, v in pacote.items()
                        if k != "handoff_version_sha256"}).encode("utf-8")).hexdigest()
    return pacote


def gerar_proveniencia(pacote):
    """Proveniência no padrão do ViewFinity S7 (output/issue102_artefato/).

    Mesma forma externa: {proveniencia: {evidence, kind, producer,
    source_url, system}, review_status, handoff_version_sha256}.
    Diferença documentada: em Fase 1 não existe artigo gerado; a evidência
    declara stage=authorial_origin_fase1 e article_generated=False, e o
    hash cobre pauta+briefing, não texto de artigo.
    """
    validar_pacote_autoral(pacote)
    origem = pacote["origin"]
    return {
        "proveniencia": {
            "evidence": copy.deepcopy(origem["evidence"]),
            "kind": origem["kind"],
            "producer": origem["producer"],
            "source_url": origem["source_url"],
            "system": origem["system"],
        },
        "review_status": "PENDING_HUMAN_REVIEW",
        "handoff_version_sha256": pacote["handoff_version_sha256"],
    }


def validar_pacote_autoral(pacote):
    """Revalida um pacote autoral do zero; falha fechada em qualquer divergência."""
    if not isinstance(pacote, dict) or pacote.get("schema") != SCHEMA_PACOTE_AUTORAL:
        raise ValueError("pacote autoral invalido: schema")
    if pacote.get("producer") != "mkt_rss" or pacote.get("review_status") != "PENDING_HUMAN_REVIEW" \
            or pacote.get("wordpress_written") is not False:
        raise ValueError("pacote autoral invalido: produtor, revisao ou escrita")
    origem = pacote.get("origin")
    if not isinstance(origem, dict) or origem.get("system") != "MKT-RSS" \
            or origem.get("kind") not in ORIGENS_AUTORIAS \
            or origem.get("producer") != "mkt_rss":
        raise ValueError("pacote autoral invalido: origem")
    pauta = validar_pauta(pacote.get("pauta"))
    if pauta["kind"] != origem["kind"]:
        raise ValueError("pacote autoral invalido: kind da pauta diverge da origem")
    if origem.get("source_url") != pauta["fontes_oficiais"][0]["url"]:
        raise ValueError("pacote autoral invalido: source_url diverge da primeira fonte oficial")
    brief = normalize_brief(pacote.get("editorial_brief"))
    if brief["genre"] != pauta["genero"]:
        raise ValueError("pacote autoral invalido: briefing de genero divergente")
    evidencia = origem.get("evidence") or {}
    if evidencia.get("generation_status") != "PASS" \
            or evidencia.get("stage") != "authorial_origin_fase1" \
            or evidencia.get("article_generated") is not False:
        raise ValueError("pacote autoral invalido: evidencia de geracao")
    esperado = hashlib.sha256(
        _json_canonico({"pauta": pauta, "brief": brief}).encode("utf-8")).hexdigest()
    if evidencia.get("content_sha256") != esperado \
            or pacote.get("content_sha256") != esperado:
        raise ValueError("pacote autoral invalido: content_sha256 divergente")
    if evidencia.get("brief_hash") != brief_hash(brief):
        raise ValueError("pacote autoral invalido: brief_hash divergente")
    esperado_versao = hashlib.sha256(
        _json_canonico({k: v for k, v in pacote.items()
                        if k != "handoff_version_sha256"}).encode("utf-8")).hexdigest()
    if pacote.get("handoff_version_sha256") != esperado_versao:
        raise ValueError("pacote autoral invalido: handoff_version_sha256 divergente")
    return {"valid": True, "origin_kind": origem["kind"], "slug": pauta["slug"],
            "review_status": "PENDING_HUMAN_REVIEW"}


def salvar_pacote_autoral(pacote, output_dir):
    """Persiste pacote + proveniência, sem substituir versão existente divergente."""
    validar_pacote_autoral(pacote)
    diretorio = Path(output_dir)
    diretorio.mkdir(parents=True, exist_ok=True)
    slug = pacote["pauta"]["slug"]
    arquivos = {
        f"{slug}-pacote-autoral.json": pacote,
        f"{slug}-proveniencia.json": gerar_proveniencia(pacote),
    }
    caminhos = {}
    for nome, conteudo in arquivos.items():
        alvo = diretorio / nome
        dados = json.dumps(conteudo, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        try:
            with alvo.open("x", encoding="utf-8") as writer:
                writer.write(dados)
        except FileExistsError:
            if alvo.read_text(encoding="utf-8").strip() != dados.strip():
                raise ValueError("arquivo da versao existente nao corresponde ao pacote") from None
        caminhos[nome] = str(alvo)
    return caminhos


def transporte_legado_aceita(origin_kind):
    """O transporte assinado anterior só aceitava RSS (teste de regressão)."""
    return origin_kind in ORIGENS_TRANSPORTE_LEGADO


def processar_pauta_autoral(pauta, *, output_dir, brief=None):
    """Fluxo completo da Fase 1: validar pauta -> briefing -> pacote -> arquivos.

    Não gera artigo, não escreve no WordPress, não toca no Gate. A saída
    é insumo validado para a Fase 2 (review gerado).
    """
    pauta_norm = validar_pauta(pauta)
    if brief is None:
        brief = pauta_norm.get("briefing")
    planejado = planejar_briefing(pauta_norm, brief=brief)
    pacote = criar_pacote_autoral(pauta_norm, planejado["brief"],
                                  modelo=planejado["modelo"])
    caminhos = salvar_pacote_autoral(pacote, output_dir)
    return {
        "status": "PACOTE_AUTORAL_CRIADO",
        "origin_kind": pauta_norm["kind"],
        "slug": pauta_norm["slug"],
        "genero": pauta_norm["genero"],
        "pacote_path": caminhos[f"{pauta_norm['slug']}-pacote-autoral.json"],
        "proveniencia_path": caminhos[f"{pauta_norm['slug']}-proveniencia.json"],
        "review_status": "PENDING_HUMAN_REVIEW",
        "wordpress_written": False,
        "content_sha256": pacote["content_sha256"],
        "handoff_version_sha256": pacote["handoff_version_sha256"],
    }
