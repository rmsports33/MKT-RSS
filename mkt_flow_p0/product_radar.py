"""Radar de produtos: une catálogo, autocomplete, demanda e deduplicação.

Camada de composição, offline por padrão. Não busca sozinho na rede: recebe o
envelope de ``keyword_research`` ou consultas já observadas. Nenhuma saída é
pauta aprovada ou artigo; toda recomendação exige revisão humana.
"""
from datetime import datetime, timezone

from mkt_flow_p0.demand_history import comparar, anterior
from mkt_flow_p0.keyword_research import classificar_intencao, expandir_consultas
from mkt_flow_p0.opportunities import demand_report, instant
from mkt_flow_p0.opportunity_score import avaliar as avaliar_score
from mkt_flow_p0.prioridade_editorial import avaliar_pauta
from mkt_flow_p0.product_catalog import identify_in_headline, load as load_catalog, match as match_catalog, normalize
from mkt_flow_p0.search_console import avaliar_consistencia, serie_demanda

SCHEMA = "conexo-product-radar/1"
SCHEMA_TITULOS = "conexo-product-radar-titulos/1"

LIMITES = (
    "autocomplete mede sugestoes observadas, nunca volume de busca",
    "Trends mede indice relativo 0-100; Search Console mede somente o site proprio",
    "score combina sinais presentes e reduz a cobertura quando falta dado",
    "produto identificado nao significa disponibilidade, preco ou qualidade",
    "revisao humana, fontes e direitos de midia continuam obrigatorios",
)


def _tokens(texto):
    from mkt_flow_p0.related_posts import _tokens as tokens
    return tokens(texto)


def _variante_distinta(alvo, titulo_normalizado):
    """Impede que 'S26 Ultra' seja contado como cobertura de 'S26 FE'."""
    from mkt_flow_p0.product_catalog import VARIANT_SUFFIXES
    a, t = alvo.split(), titulo_normalizado.split()
    comum = 0
    while comum < min(len(a), len(t)) and a[comum] == t[comum]:
        comum += 1
    if comum < 2:
        return False
    proximo_alvo = a[comum] if comum < len(a) else None
    proximo_titulo = t[comum] if comum < len(t) else None
    return (proximo_titulo in VARIANT_SUFFIXES | {"fe"}
            and proximo_titulo != proximo_alvo)


def _envelope(consultas):
    if isinstance(consultas, dict):
        lista = [str(k) for k in consultas.get("keywords", []) if str(k).strip()]
        return {"source": consultas.get("source", "google_autocomplete"),
                "geo": consultas.get("geo", "BR"), "status": consultas.get("status",
                "SUGESTOES_OBSERVADAS" if lista else "SEM_DADOS"),
                "keywords": lista,
                "intencoes": consultas.get("intencoes") or
                {k: classificar_intencao(k) for k in lista},
                "search_volume": None, "seven_day_demand_verified": False}
    lista = [str(k).strip() for k in (consultas or []) if str(k).strip()]
    lista = list(dict.fromkeys(lista))
    return {"source": "informado", "geo": "BR",
            "status": "SUGESTOES_OBSERVADAS" if lista else "SEM_DADOS",
            "keywords": lista,
            "intencoes": {k: classificar_intencao(k) for k in lista},
            "search_volume": None, "seven_day_demand_verified": False}


def deduplicar(nome, titulos=(), urls=(), catalog=None):
    """Verifica se o produto já está coberto por título/URL existente."""
    alvo = normalize(nome)
    alvo_tokens = set(_tokens(nome))
    produto_id = None
    if catalog:
        registro = match_catalog(nome, catalog)
        if registro.get("status") == "EXISTS":
            produto_id = registro.get("product_id")
    evidencias = []
    for titulo in titulos:
        texto = str(titulo or "")
        if not texto.strip():
            continue
        if catalog and produto_id:
            ident = identify_in_headline(texto, catalog)
            if ident.get("product_id") == produto_id and ident.get("status") == "CANDIDATE_MATCH":
                evidencias.append({"tipo": "titulo", "motivo": "mesmo_produto_no_catalogo",
                                   "referencia": texto[:160]})
                continue
            if (ident.get("status") == "CANDIDATE_MATCH"
                    and ident.get("product_id") != produto_id):
                continue  # variante/modelo distinto não cobre este produto
        normalizado = normalize(texto)
        if alvo and alvo in normalizado:
            evidencias.append({"tipo": "titulo", "motivo": "nome_normalizado_presente",
                               "referencia": texto[:160]})
            continue
        tokens = set(_tokens(texto))
        if _variante_distinta(alvo, normalizado):
            continue
        if alvo_tokens and len(alvo_tokens & tokens) / float(len(alvo_tokens)) >= 0.6:
            evidencias.append({"tipo": "titulo", "motivo": "sobreposicao_de_tokens",
                               "referencia": texto[:160]})
    for url in urls:
        normalizada = normalize(url)
        if alvo and alvo in normalizada:
            evidencias.append({"tipo": "url", "motivo": "nome_normalizado_presente",
                               "referencia": str(url)[:200]})
    return {"status": "JA_COBERTO" if evidencias else "NOVO",
            "evidencias": evidencias[:5], "verificados": len(titulos) + len(urls),
            "product_id": produto_id}


def clusterizar(consultas):
    """Agrupa consultas por intenção lexical, sem chamar IA."""
    grupos = {}
    for consulta in consultas:
        grupos.setdefault(classificar_intencao(consulta), []).append(consulta)
    return [{"intencao": intencao, "quantidade": len(lista), "consultas": lista}
            for intencao, lista in sorted(grupos.items(),
                                         key=lambda par: (-len(par[1]), par[0]))]


_RANK_DEMANDA = {"SINAL_OBSERVADO": 3, "SINAL_PARCIAL_CONSISTENTE": 2,
                 "SEM_SINAL_NA_AMOSTRA": 1}


def _melhor_avaliacao(avaliacoes):
    validas = [a for a in avaliacoes if isinstance(a, dict)]
    return max(validas, key=lambda a: _RANK_DEMANDA.get(a.get("status"), 0),
               default=None)


def _melhor_consistencia(consistencias):
    validas = [c for c in consistencias if isinstance(c, dict)]

    def chave(item):
        valor = item.get("pontuacao_consistencia")
        return valor if isinstance(valor, (int, float)) and not isinstance(valor, bool) else -1

    return max(validas, key=chave, default=None)


def montar_relatorio(nome, *, catalog=None, consultas=None, fila_titulos=(),
                     publicados=(), search_console_linhas=(), demandas=(),
                     limit=20, fetcher=None, now=None, root_history=None):
    """Relatório completo do radar para UM produto."""
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("NOME_DO_PRODUTO_OBRIGATORIO")
    agora = instant(now or datetime.now(timezone.utc))
    if catalog is None:
        try:
            catalog = load_catalog()
        except (OSError, ValueError, KeyError, TypeError):
            catalog = None
    envelope = _envelope(consultas if consultas is not None
                         else expandir_consultas(nome, limit=limit, fetcher=fetcher))
    catalogo = match_catalog(nome, catalog) if catalog else {
        "status": "CATALOGO_INDISPONIVEL", "requires_review": True}
    cobertura = deduplicar(nome, list(fila_titulos) + list(publicados), catalog=catalog)
    avaliacoes = [demand_report(d, agora) for d in demandas if isinstance(d, dict)]
    por_consulta, consistencias = [], []
    for consulta in envelope["keywords"][:5]:
        if search_console_linhas:
            serie = serie_demanda(search_console_linhas, consulta, now=agora)
            consistencia = avaliar_consistencia(search_console_linhas, consulta, now=agora)
        else:
            serie = {"status": "NAO_VERIFICADA",
                     "reason": "SEM_EXPORTACAO_SEARCH_CONSOLE"}
            consistencia = None
        entrada = {"consulta": consulta,
                   "avaliacao": serie.get("avaliacao") or {
                       "status": "NAO_VERIFICADA",
                       "reason": serie.get("reason")}}
        if serie.get("demanda"):
            avaliacoes.append(serie["avaliacao"])
        if consistencia is not None:
            entrada["consistencia"] = consistencia
            consistencias.append(consistencia)
            if consistencia.get("sinal_para_score"):
                avaliacoes.append(consistencia["sinal_para_score"])
        por_consulta.append(entrada)
    melhor = _melhor_avaliacao(avaliacoes)
    nota = avaliar_pauta({"titulo": nome})
    score = avaliar_score(
        demanda=melhor, editorial=nota,
        produto=dict(catalogo, commercial_status=None) if catalog else None,
        frescor=agora.isoformat(), afiliado=None, now=agora)
    direcao = None
    if root_history is not None and melhor:
        registro_atual = {"source": melhor.get("source"), "query": melhor.get("query"),
                          "payload": melhor}
        try:
            base = anterior(melhor.get("query"), source=melhor.get("source"),
                            root=root_history)
        except (OSError, ValueError):
            base = None
        if base:
            registro_atual["schema"] = "conexo-demand-history/1"
            direcao = comparar(base, registro_atual)
    return {
        "schema": SCHEMA,
        "produto": nome,
        "consultas": envelope,
        "intencoes": envelope["intencoes"],
        "clusters": clusterizar(envelope["keywords"]),
        "catalogo": catalogo,
        "cobertura_existente": cobertura,
        "demanda": {"avaliacoes": avaliacoes, "melhor": melhor,
                    "por_consulta": por_consulta,
                    "consistencia": {"avaliacoes": consistencias,
                                     "melhor": _melhor_consistencia(consistencias)},
                    "direcao": direcao},
        "nota_editorial": nota,
        "score": score,
        "gerado_em": agora.isoformat(),
        "prioridade_heuristica": True,
        "demanda_medida": any(isinstance(a, dict) and a.get("status") == "SINAL_OBSERVADO"
                              for a in avaliacoes),
        "human_review_required": True,
        "publication_authorized": False,
        "limites": list(LIMITES),
    }


def radar_de_titulos(titulos, catalog, *, incluir_titulos=False):
    """Agrega produtos reconhecidos em títulos; aceita strings ou linhas da fila.

    Cada produto recebe a nota editorial heurística existente (nunca audiência
    medida). Quando a entrada traz ``estado``, o radar mostra a distribuição
    da fila por produto, sem alterar nenhum estado.
    """
    if not isinstance(titulos, list) or len(titulos) > 5000:
        raise ValueError("TITULOS_EXIGE_LISTA_DE_ATE_5000")
    contagem, exemplos, estados = {}, {}, {}
    ambiguos = sem_match = total = 0
    for linha in titulos:
        if isinstance(linha, dict):
            titulo = linha.get("titulo") or linha.get("title") or ""
            estado = linha.get("estado")
        else:
            titulo, estado = linha, None
        if not isinstance(titulo, str) or not titulo.strip():
            continue
        total += 1
        ident = identify_in_headline(titulo, catalog)
        if ident.get("status") == "CANDIDATE_MATCH":
            pid = ident["product_id"]
            contagem[pid] = contagem.get(pid, 0) + 1
            exemplos.setdefault(pid, []).append(titulo[:160])
            if isinstance(estado, str) and estado.strip():
                distribuicao = estados.setdefault(pid, {})
                distribuicao[estado.strip()] = distribuicao.get(estado.strip(), 0) + 1
        elif ident.get("status") == "REVIEW":
            ambiguos += 1
        else:
            sem_match += 1
    produtos = []
    for produto in catalog["products"]:
        if produto["id"] in contagem:
            nota = avaliar_pauta({"titulo": produto["brand"] + " " + produto["model"]})
            entrada = {"product_id": produto["id"], "brand": produto["brand"],
                       "model": produto["model"], "mencoes": contagem[produto["id"]],
                       "nota_editorial": {"nota": nota["nota"], "faixa": nota["faixa"],
                                          "origem": nota["origem"],
                                          "audiencia_medida": False}}
            if produto["id"] in estados:
                entrada["estados"] = estados[produto["id"]]
            if incluir_titulos:
                entrada["exemplos"] = exemplos[produto["id"]][:3]
            produtos.append(entrada)
    produtos.sort(key=lambda p: (-p["mencoes"], -p["nota_editorial"]["nota"],
                                 p["product_id"]))
    return {"schema": SCHEMA_TITULOS, "total_titulos": total,
            "produtos": produtos, "ambiguos": ambiguos,
            "sem_correspondencia": sem_match,
            "prioridade_heuristica": True, "demanda_medida": False,
            "rotulo_prioridade": "HEURISTICA_NAO_E_DEMANDA_MEDIDA",
            "publication_authorized": False,
            "requires_editorial_confirmation": True}
