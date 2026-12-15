"""Ranking Top 10 de produtos por segmento, sem misturar sinais incomensuráveis.

O universo vem do catálogo editorial. A demanda própria é medida pelo
Search Console; o interesse externo, pelo Google Trends em lotes comparáveis.
Autocomplete não entra na pontuação. Preço só forma faixa quando há valor e
data de captura. Nenhuma saída autoriza pauta automática ou publicação.
"""
import math
import re
from collections import defaultdict
from datetime import date, datetime, timezone

from mkt_flow_p0.opportunities import demand_report, instant
from mkt_flow_p0.product_catalog import normalize
from mkt_flow_p0.search_console import avaliar_consistencia, serie_demanda

SCHEMA = "conexo-top-produtos/1"

LIMITES = (
    "ranking por segmento; faixa de preco e relativa ao universo coletado",
    "Trends mede interesse relativo dentro do mesmo lote, nunca volume absoluto",
    "Search Console mede somente exposicao do site proprio",
    "Autocomplete nao entra na pontuacao de demanda",
    "score e orientacao editorial; revisao humana continua obrigatoria",
)

_RANK_STATUS = {
    "SINAL_OBSERVADO": 3,
    "SINAL_PARCIAL_CONSISTENTE": 2,
    "SEM_SINAL_NA_AMOSTRA": 1,
    "NAO_VERIFICADA": 0,
}
_OBRIGATORIAS = (
    "ficha_oficial", "video_aprovado", "preco_datado", "imagem_direitos",
)


def _aliases(produto):
    nomes = list(produto.get("aliases") or [])
    marca_modelo = f"{produto.get('brand') or ''} {produto.get('model') or ''}".strip()
    if marca_modelo:
        nomes.append(marca_modelo)
    vistos, saida = set(), []
    for nome in nomes:
        texto = str(nome or "").strip()
        chave = normalize(texto)
        if texto and chave and chave not in vistos:
            vistos.add(chave)
            saida.append(texto)
    return saida


def _casa(alias, consulta):
    alvo = normalize(alias)
    texto = normalize(consulta)
    return bool(alvo and re.search(
        r"(?<![a-z0-9])" + re.escape(alvo) + r"(?![a-z0-9])", texto))


def _data(valor):
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


def _resumo_search_console(produtos, linhas, agora):
    linhas = list(linhas or [])
    por_produto = {
        p["id"]: {"impressoes": 0.0, "cliques": 0.0, "dias": set(), "consultas": set()}
        for p in produtos
    }
    ambiguas = 0
    for linha in linhas:
        consulta = str(linha.get("consulta") or "")
        candidatos = []
        for produto in produtos:
            melhor = ""
            for alias in _aliases(produto):
                if _casa(alias, consulta) and len(normalize(alias)) > len(normalize(melhor)):
                    melhor = alias
            if melhor:
                candidatos.append((len(normalize(melhor)), produto["id"], melhor))
        if not candidatos:
            continue
        candidatos.sort(reverse=True)
        if len(candidatos) > 1 and candidatos[0][0] == candidatos[1][0]:
            ambiguas += 1
            continue
        resumo = por_produto[candidatos[0][1]]
        resumo["impressoes"] += float(linha.get("impressoes") or 0)
        resumo["cliques"] += float(linha.get("cliques") or 0)
        dia = _data(linha.get("data"))
        if dia:
            resumo["dias"].add(dia.isoformat())
        resumo["consultas"].add(consulta)
    saida = {}
    for produto in produtos:
        pid = produto["id"]
        resumo = por_produto[pid]
        estrita = None
        consistencias = []
        for alias in _aliases(produto):
            serie = serie_demanda(linhas, alias, now=agora) if linhas else {}
            avaliacao = serie.get("avaliacao") or {}
            if avaliacao.get("status") == "SINAL_OBSERVADO":
                estrita = avaliacao
                break
            try:
                consistencias.append(avaliar_consistencia(linhas, alias, now=agora))
            except (ValueError, TypeError):
                pass
        melhor_consistencia = None
        pontuacoes = [
            c.get("pontuacao_consistencia") for c in consistencias
            if isinstance(c.get("pontuacao_consistencia"), (int, float))
        ]
        if pontuacoes:
            melhor_consistencia = max(consistencias, key=lambda c: c["pontuacao_consistencia"])
        if not linhas:
            status = "NAO_COLETADO"
        elif estrita:
            status = "SINAL_OBSERVADO"
        elif melhor_consistencia and melhor_consistencia.get("sinal_para_score"):
            status = "SINAL_PARCIAL_CONSISTENTE"
        elif resumo["impressoes"] > 0:
            status = "OBSERVACAO_PROPRIA_SEM_SINAL_7D"
        else:
            status = "SEM_EXPOSICAO_PROPRIA"
        saida[pid] = {
            "status": status,
            "impressoes": resumo["impressoes"],
            "cliques": resumo["cliques"],
            "dias_com_dados": len(resumo["dias"]),
            "consultas_correspondentes": sorted(resumo["consultas"])[:10],
            "avaliacao_7d": estrita,
            "consistencia": melhor_consistencia,
            "linhas_ambiguas_no_recorte": ambiguas,
            "mede_somente_site_proprio": True,
            "market_search_volume": None,
        }
    return saida


def _resumo_trends(produtos, demandas, agora):
    ids = {p["id"] for p in produtos}
    avaliacoes = []
    for indice, demanda in enumerate(demandas or []):
        if not isinstance(demanda, dict):
            continue
        avaliacao = demand_report(demanda, agora)
        pid = demanda.get("_produto_id")
        if pid not in ids:
            candidatos = []
            for produto in produtos:
                for alias in _aliases(produto):
                    if _casa(alias, str(demanda.get("query") or "")):
                        candidatos.append((len(normalize(alias)), produto["id"]))
                        break
            if not candidatos:
                continue
            candidatos.sort(reverse=True)
            if len(candidatos) > 1 and candidatos[0][0] == candidatos[1][0]:
                continue
            pid = candidatos[0][1]
        lote = str(demanda.get("_lote") or demanda.get("comparison_group")
                   or demanda.get("query") or indice)
        produto_por_id = {p["id"]: p for p in produtos}
        avaliacoes.append({
            "product_id": pid,
            "segmento": (produto_por_id.get(pid) or {}).get("segmento"),
            "lote": lote,
            "status": avaliacao.get("status"),
            "metric": avaliacao.get("metric"),
            "mean": avaliacao.get("mean"),
            "reason": avaliacao.get("reason"),
        })
    lotes = defaultdict(list)
    for avaliacao in avaliacoes:
        if isinstance(avaliacao.get("mean"), (int, float)):
            lotes[avaliacao["lote"]].append(avaliacao)
    percentis = {}
    for lote, itens in lotes.items():
        valores = sorted({float(i["mean"]) for i in itens})
        maximo = max(valores) if valores else 0.0
        for item in itens:
            if maximo <= 0:
                percentil = 0.0
            elif len(itens) == 1:
                percentil = 0.5
            else:
                percentil = sum(1 for outro in itens if float(outro["mean"]) <= float(item["mean"])) / len(itens)
            chave = (item["lote"], item["product_id"])
            if chave not in percentis or percentil > percentis[chave]:
                percentis[chave] = percentil
    # Âncora repetida entre lotes permite comparar médias de lotes diferentes.
    lotes_por_produto = defaultdict(set)
    for avaliacao in avaliacoes:
        if avaliacao.get("mean") is not None:
            lotes_por_produto[avaliacao["product_id"]].add(avaliacao["lote"])
    ancoras = {}
    for produto in produtos:
        segmento = produto.get("segmento") or "sem_segmento"
        candidatos = [p for p in produtos
                      if (p.get("segmento") or "sem_segmento") == segmento]
        ancoras[segmento] = max(
            candidatos,
            key=lambda p: (len(lotes_por_produto.get(p["id"], set())), -produtos.index(p)),
        )["id"]
    medias_ancora = {}
    for avaliacao in avaliacoes:
        ancora = ancoras.get(avaliacao.get("segmento") or "sem_segmento")
        if avaliacao["product_id"] == ancora and isinstance(avaliacao.get("mean"), (int, float)):
            chave = (avaliacao.get("segmento") or "sem_segmento", avaliacao["lote"])
            medias_ancora[chave] = max(float(avaliacao["mean"]),
                                       medias_ancora.get(chave, 0.0))
    for avaliacao in avaliacoes:
        media_ancora = medias_ancora.get(
            (avaliacao.get("segmento") or "sem_segmento", avaliacao["lote"]))
        avaliacao["mean_relativa_ancora"] = (
            float(avaliacao["mean"]) / media_ancora
            if isinstance(avaliacao.get("mean"), (int, float)) and media_ancora
            else None)
    valores_segmento = {}
    for produto in produtos:
        relativos = [a["mean_relativa_ancora"] for a in avaliacoes
                     if a["product_id"] == produto["id"]
                     and a.get("mean_relativa_ancora") is not None]
        valores_segmento[produto["id"]] = max(relativos) if relativos else None
    segmentos_valores = defaultdict(list)
    for pid, valor in valores_segmento.items():
        if valor is not None:
            produto = next(p for p in produtos if p["id"] == pid)
            segmentos_valores[produto.get("segmento") or "sem_segmento"].append(valor)
    percentis_segmento = {}
    for pid, valor in valores_segmento.items():
        if valor is None:
            percentis_segmento[pid] = None
            continue
        produto = next(p for p in produtos if p["id"] == pid)
        universo = segmentos_valores[produto.get("segmento") or "sem_segmento"]
        percentis_segmento[pid] = (
            sum(1 for outro in universo if outro <= valor) / len(universo)
            if universo else None)
    saida = {}
    for produto in produtos:
        candidatos = [a for a in avaliacoes if a["product_id"] == produto["id"]]
        if not candidatos:
            saida[produto["id"]] = None
            continue
        melhor = max(candidatos, key=lambda a: (
            percentis_segmento.get(a["product_id"]) if percentis_segmento.get(a["product_id"]) is not None
            else percentis.get((a["lote"], a["product_id"]), -1),
            _RANK_STATUS.get(a.get("status"), 0),
            float(a.get("mean_relativa_ancora") or a.get("mean") or 0),
        ))
        saida[produto["id"]] = dict(
            melhor,
            percentil_no_lote=percentis.get((melhor["lote"], melhor["product_id"])),
            percentil_no_segmento=percentis_segmento.get(produto["id"]),
            comparabilidade=("segmento_via_ancora"
                             if percentis_segmento.get(produto["id"]) is not None
                             else "apenas_no_lote"),
            search_volume=None,
        )
    return saida


def _preco(pid, observacoes):
    bruto = (observacoes or {}).get(pid)
    if bruto is None:
        return None, "ausente"
    if isinstance(bruto, (int, float)) and not isinstance(bruto, bool):
        valor, data, fonte = float(bruto), None, None
    elif isinstance(bruto, dict):
        valor_bruto = bruto.get("preco", bruto.get("valor"))
        try:
            valor = float(str(valor_bruto).replace(".", "").replace(",", ".")
                          if isinstance(valor_bruto, str) and "," in valor_bruto
                          else valor_bruto)
        except (TypeError, ValueError):
            return None, "preco_invalido"
        data = bruto.get("data_captura") or bruto.get("data")
        fonte = bruto.get("fonte") or bruto.get("marketplace") or bruto.get("url_oferta")
    else:
        return None, "preco_invalido"
    if not math.isfinite(valor) or valor <= 0:
        return None, "preco_invalido"
    registro = {"preco": valor, "data_captura": str(data)[:10] if data else None,
                "fonte": fonte}
    if not data or not _data(data) or not fonte:
        return registro, "preco_sem_data_ou_fonte"
    return registro, "valido"


def _faixas(produtos, precos):
    por_segmento = defaultdict(list)
    for produto in produtos:
        por_segmento[produto.get("segmento") or "sem_segmento"].append(produto)
    faixas = {}
    for segmento, itens in por_segmento.items():
        validos = []
        registros = {}
        for produto in itens:
            registro, estado = _preco(produto["id"], precos)
            registros[produto["id"]] = (registro, estado)
            if estado == "valido":
                validos.append((registro["preco"], produto["id"]))
        validos.sort()
        posicao = {pid: i for i, (_valor, pid) in enumerate(validos)}
        for produto in itens:
            registro, estado = registros[produto["id"]]
            if estado != "valido":
                faixas[produto["id"]] = ("sem_preco_datado", registro, estado)
                continue
            if len(validos) == 1:
                faixa = "faixa_unica"
            else:
                quartil = min(3, int(posicao[produto["id"]] * 4 / len(validos)))
                faixa = f"faixa_relativa_{quartil + 1}"
            faixas[produto["id"]] = (faixa, registro, estado)
    return faixas


def _cobertura(produto):
    evidencias = [{"tipo": "article_id", "referencia": str(x)}
                  for x in produto.get("article_ids") or []]
    for link in produto.get("content_links") or []:
        if isinstance(link, dict) and link.get("url"):
            evidencias.append({
                "tipo": str(link.get("relation") or "link"),
                "status": link.get("status"),
                "referencia": str(link.get("url"))[:200],
            })
    return {"coberto": bool(evidencias), "evidencias": evidencias[:5]}


def _prontidao(pid, evidencias):
    if not isinstance(evidencias, dict) or pid not in evidencias:
        return {"estado": "desconhecido", "faltantes": ["evidencias_nao_informadas"]}
    registro = evidencias.get(pid) or {}
    faltantes = [campo for campo in _OBRIGATORIAS if registro.get(campo) is not True]
    return {"estado": "completo" if not faltantes else "incompleto",
            "faltantes": faltantes}


def montar_top10(catalog, *, search_console_linhas=(), demandas=(), precos=None,
                 evidencias=None, limite=10, now=None):
    """Monta o Top N por segmento a partir do catálogo e sinais já coletados."""
    if not isinstance(limite, int) or not 1 <= limite <= 50:
        raise ValueError("limite deve ser inteiro entre 1 e 50")
    produtos = list((catalog or {}).get("products") or [])
    if not produtos or any(not isinstance(p, dict) or not p.get("id") for p in produtos):
        raise ValueError("catalogo invalido")
    if isinstance(now, datetime):
        agora = instant(now)
    elif isinstance(now, date):
        agora = instant(datetime.combine(now, datetime.min.time(), tzinfo=timezone.utc))
    elif now:
        agora = instant(now)
    else:
        agora = instant(datetime.now(timezone.utc))
    sc = _resumo_search_console(produtos, list(search_console_linhas or []), agora)
    trends = _resumo_trends(produtos, list(demandas or []), agora)
    faixas = _faixas(produtos, precos)
    por_segmento = defaultdict(list)
    for produto in produtos:
        por_segmento[produto.get("segmento") or "sem_segmento"].append(produto)

    segmentos = []
    for segmento in sorted(por_segmento):
        itens = por_segmento[segmento]
        max_log = max((math.log1p(sc[p["id"]]["impressoes"]) for p in itens), default=0.0)
        entradas = []
        for produto in itens:
            pid = produto["id"]
            faixa, preco, estado_preco = faixas[pid]
            sinal_sc = sc[pid]
            sinal_trends = trends.get(pid)
            preliminar = produto.get(
                "editorial_score_preliminary", produto.get("editorial_score_preliminar"))
            preliminar = float(preliminar) if isinstance(
                preliminar, (int, float)) and not isinstance(preliminar, bool) else None
            componentes = {}
            pesos = {}
            if sinal_trends and (sinal_trends.get("percentil_no_segmento") is not None
                                 or sinal_trends.get("percentil_no_lote") is not None):
                componentes["trends_percentil"] = round(float(
                    sinal_trends.get("percentil_no_segmento")
                    if sinal_trends.get("percentil_no_segmento") is not None
                    else sinal_trends.get("percentil_no_lote")), 4)
                pesos["trends_percentil"] = 0.45
            if search_console_linhas:
                if max_log > 0:
                    proprio = math.log1p(sinal_sc["impressoes"]) / max_log
                else:
                    proprio = 0.0
                consistencia = sinal_sc.get("consistencia") or {}
                ponto = consistencia.get("pontuacao_consistencia")
                if isinstance(ponto, (int, float)):
                    proprio = 0.8 * proprio + 0.2 * (float(ponto) / 100.0)
                componentes["search_console_proprio"] = round(proprio, 4)
                pesos["search_console_proprio"] = 0.35
            if preliminar is not None:
                componentes["nota_editorial_preliminar"] = round(
                    max(0.0, min(10.0, preliminar)) / 10.0, 4)
                pesos["nota_editorial_preliminar"] = 0.20
            cobertura = sum(pesos.values())
            score = (round(100 * sum(componentes[k] * pesos[k] for k in pesos) / cobertura, 1)
                     if cobertura else None)
            cobertura_produto = _cobertura(produto)
            entradas.append({
                "product_id": pid,
                "brand": produto.get("brand"),
                "model": produto.get("model"),
                "aliases": _aliases(produto),
                "segmento": segmento,
                "fonte_oficial_url": produto.get("fonte_oficial_url"),
                "disponibilidade_brasil": produto.get("disponibilidade_brasil"),
                "faixa_preco": faixa,
                "preco_datado": preco if estado_preco == "valido" else None,
                "preco_estado": estado_preco,
                "sinais": {"search_console": sinal_sc, "trends": sinal_trends},
                "componentes": componentes,
                "score_orientacao": score,
                "cobertura_sinais": round(cobertura, 2),
                "nota_editorial_preliminar": preliminar,
                "cobertura": cobertura_produto,
                "prontidao_evidencias": _prontidao(pid, evidencias),
                "proxima_acao": ("atualizar_ou_usar_em_comparativo" if cobertura_produto["coberto"]
                                 else "review_individual_candidato"),
                "publication_authorized": False,
            })
        entradas.sort(key=lambda e: (
            -(e["score_orientacao"] if e["score_orientacao"] is not None else -1),
            -(e["sinais"]["search_console"]["impressoes"] or 0),
            -(e["nota_editorial_preliminar"] or -1),
            e["product_id"],
        ))
        grupos = defaultdict(list)
        for entrada in entradas:
            if entrada["faixa_preco"] != "sem_preco_datado":
                grupos[entrada["faixa_preco"]].append(entrada["product_id"])
        comparativos = [
            {"faixa_preco": faixa, "product_ids": ids}
            for faixa, ids in sorted(grupos.items()) if len(ids) >= 2
        ]
        if not comparativos:
            validos = sorted(
                (e for e in entradas if e.get("preco_datado")),
                key=lambda e: e["preco_datado"]["preco"])
            if len(validos) >= 2:
                pares = [
                    (validos[i + 1]["preco_datado"]["preco"] / validos[i]["preco_datado"]["preco"],
                     validos[i]["product_id"], validos[i + 1]["product_id"])
                    for i in range(len(validos) - 1)
                ]
                _razao, primeiro, segundo = min(pares)
                comparativos.append({
                    "faixa_preco": "faixas_adjacentes",
                    "product_ids": [primeiro, segundo],
                })
        segmentos.append({
            "segmento": segmento,
            "total_no_universo": len(entradas),
            "produtos": entradas[:limite],
            "comparativos_sugeridos": comparativos,
        })
    return {
        "schema": SCHEMA,
        "gerado_em": agora.isoformat(),
        "universo_produtos": len(produtos),
        "sinais_coletados": {
            "search_console": bool(search_console_linhas),
            "trends": bool(demandas),
            "precos_datados": any(v[2] == "valido" for v in faixas.values()),
        },
        "segmentos": segmentos,
        "limites": list(LIMITES),
        "ranking_eh_volume_absoluto": False,
        "human_review_required": True,
        "publication_authorized": False,
    }


def renderizar_markdown(relatorio):
    linhas = ["# Top produtos por segmento", "",
              f"- Universo: **{relatorio.get('universo_produtos')}** produtos",
              f"- Gerado em: {relatorio.get('gerado_em')}", ""]
    for segmento in relatorio.get("segmentos") or []:
        linhas += [f"## {segmento.get('segmento')}", "",
                   "| # | Produto | Faixa | Score | SC (imp.) | Trends | Próxima ação |",
                   "|---|---|---|---:|---:|---|---|"]
        for i, item in enumerate(segmento.get("produtos") or [], 1):
            sc = (item.get("sinais") or {}).get("search_console") or {}
            trends = (item.get("sinais") or {}).get("trends") or {}
            produto = f"{item.get('brand') or ''} {item.get('model') or ''}".strip()
            linhas.append(
                f"| {i} | {produto} | {item.get('faixa_preco')} | "
                f"{item.get('score_orientacao')} | {sc.get('impressoes', 0):.0f} | "
                f"{trends.get('status') or 'sem sinal'} | {item.get('proxima_acao')} |")
        for grupo in segmento.get("comparativos_sugeridos") or []:
            linhas += ["", f"Comparativo sugerido ({grupo.get('faixa_preco')}): "
                       + ", ".join(grupo.get("product_ids") or [])]
        linhas.append("")
    linhas += ["## Limites"]
    linhas += [f"- {limite}" for limite in relatorio.get("limites") or []]
    linhas += ["", "> Revisão humana obrigatória. Nada aqui autoriza publicação."]
    return "\n".join(linhas)
