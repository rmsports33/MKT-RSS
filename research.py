"""Radar de pesquisa de produtos do MKT-RSS.

Uso (sem rede por padrão):
  python research.py produto "Galaxy S26 FE"
  python research.py produto "Galaxy S26 FE" --queue --search-console export.csv
  python research.py radar --entrada titulos.json
  python research.py search-console export.csv --query "galaxy s26 fe"
  python research.py search-console --autorizar
  python research.py search-console --site "https://conexotech.com/" --dias 7
  python research.py tendencias --queue
  python research.py trends "iphone 17" "galaxy s26" --history-dir output/demand_history
  python research.py historico --termo "iphone 17"
  python research.py promover --candidate candidato.json --confirm --reviewer NOME \
      --reason "pauta validada contra a fonte oficial"

Nenhum comando publica, aprova ou altera WordPress. A fila só é lida com
``--queue`` e só é escrita por ``promover`` com confirmação humana explícita.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _agora():
    return datetime.now(timezone.utc)


def _ler_json(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8-sig"))


def _titulos_de(dados):
    if isinstance(dados, dict):
        for chave in ("titulos", "titles", "items", "pautas"):
            if isinstance(dados.get(chave), list):
                dados = dados[chave]
                break
    if not isinstance(dados, list):
        raise ValueError("arquivo exige lista de titulos")
    titulos = []
    for item in dados:
        if isinstance(item, str) and item.strip():
            titulos.append(item.strip())
        elif isinstance(item, dict):
            valor = item.get("titulo") or item.get("title")
            if isinstance(valor, str) and valor.strip():
                titulos.append(valor.strip())
    return titulos


def _publicados_de(dados):
    titulos, urls = [], []
    if isinstance(dados, dict):
        titulos = _titulos_de(dados)
        for chave in ("urls", "links"):
            if isinstance(dados.get(chave), list):
                urls.extend(str(u) for u in dados[chave] if isinstance(u, str))
    elif isinstance(dados, list):
        titulos = _titulos_de(dados)
        urls = [str(i["url"]) for i in dados if isinstance(i, dict) and isinstance(i.get("url"), str)]
    else:
        raise ValueError("arquivo de publicados invalido")
    return titulos, urls


def _fila_linhas(limite):
    from mkt_flow_p0 import fila_pautas
    return fila_pautas.listar_todas(limite=limite)


def _imprimivel(texto):
    codificacao = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        texto.encode(codificacao)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _emitir(dados, args, markdown=None):
    saida = getattr(args, "output", None)
    if saida:
        texto = json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        with Path(saida).open("x", encoding="utf-8") as stream:
            stream.write(texto)
        print(str(saida))
        return
    if getattr(args, "json", False) or markdown is None:
        texto = json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False)
        if not _imprimivel(texto):
            # Console Windows cp1252 não suporta ″, emoji etc.: JSON continua válido.
            texto = json.dumps(dados, ensure_ascii=True, indent=2, allow_nan=False)
        print(texto)
    elif _imprimivel(markdown):
        print(markdown)
    else:
        print(markdown.encode(sys.stdout.encoding, "replace").decode(sys.stdout.encoding))


def _markdown_produto(rel):
    linhas = ["# Radar de produto: " + rel["produto"], "",
              "- Consultas observadas: **%d** (%s)" % (
                  len(rel["consultas"]["keywords"]), rel["consultas"]["status"]),
              "- Catálogo: **%s**" % rel["catalogo"].get("status"),
              "- Cobertura existente: **%s** (%d verificados)" % (
                  rel["cobertura_existente"]["status"],
                  rel["cobertura_existente"]["verificados"]),
              "- Nota editorial heurística: **%s/10**" % rel["nota_editorial"]["nota"],
              "- Score multi-sinal: **%s/100** (cobertura %s%%)" % (
                  rel["score"]["score"], round(rel["score"]["cobertura"] * 100, 1)),
              ""]
    if rel["clusters"]:
        linhas.append("## Intenções")
        for cluster in rel["clusters"]:
            linhas.append("- **%s** (%d): %s" % (
                cluster["intencao"], cluster["quantidade"],
                "; ".join(cluster["consultas"][:6])))
        linhas.append("")
    melhor = rel["demanda"].get("melhor")
    linhas.append("## Demanda")
    if melhor and melhor.get("status") == "SINAL_OBSERVADO":
        linhas.append("- Demanda: SINAL_OBSERVADO (%s, media %s)" % (
            melhor.get("metric"), melhor.get("mean")))
    else:
        linhas.append("- Demanda: %s / %s" % (
            (melhor or {}).get("status", "NAO_VERIFICADA"),
            (melhor or {}).get("reason", "sem medicao")))
    cons = (rel["demanda"].get("consistencia") or {}).get("melhor")
    if cons:
        linhas.append("- Consistência: %s (%s/100, %s de %s dias)" % (
            cons.get("status"), cons.get("pontuacao_consistencia"),
            cons.get("dias_presentes"), cons.get("janela_dias")))
    if rel["demanda"].get("direcao"):
        linhas.append("- Direção: %s" % rel["demanda"]["direcao"].get("status"))
    linhas += ["", "## Limites"]
    linhas += ["- " + limite for limite in rel["limites"]]
    linhas += ["", "> Revisão humana obrigatória. Nada aqui autoriza publicação."]
    return "\n".join(linhas)


def cmd_produto(args):
    if args.cache_dir:
        os.environ["CONEXO_KEYWORD_CACHE_DIR"] = args.cache_dir
    from mkt_flow_p0.product_radar import montar_relatorio
    fila_titulos, fila_urls = [], []
    if args.queue:
        for linha in _fila_linhas(args.queue_limit):
            fila_titulos.append(linha["titulo"])
            fila_urls.append(linha["url"])
    publicados, urls = [], list(fila_urls)
    if args.publicados:
        publicados, urls_publicadas = _publicados_de(_ler_json(args.publicados))
        urls.extend(urls_publicadas)
    sc_linhas = []
    if args.search_console:
        from mkt_flow_p0.search_console import carregar_export
        sc_linhas = carregar_export(args.search_console)
    if getattr(args, "search_console_site", None):
        from mkt_flow_p0.search_console_oauth import abrir_cliente, periodo_ultimos_dias
        cliente = abrir_cliente(credential=args.credential, token_path=args.token)
        inicio, fim = periodo_ultimos_dias(args.search_console_dias)
        sc_linhas = sc_linhas + cliente.linhas(args.search_console_site, inicio, fim)
    demandas, trends_status = [], None
    if args.trends:
        from mkt_flow_p0.demand_normalization import normalize_trends
        from mkt_flow_p0.research_signals import trends
        resposta = trends([args.nome])
        trends_status = {"status": resposta.get("status"),
                         "error_type": resposta.get("error_type")}
        if resposta.get("status") == "SNAPSHOT_NAO_VALIDADO":
            normalizado = normalize_trends(resposta["raw"], args.nome, now=_agora())
            demandas.append(normalizado["demand"])
    rel = montar_relatorio(
        args.nome, consultas=(_ler_json(args.consultas) if args.consultas else None),
        fila_titulos=fila_titulos,
        publicados=publicados, search_console_linhas=sc_linhas,
        demandas=demandas, limit=args.limit, now=_agora())
    if trends_status is not None:
        rel["trends"] = trends_status
    # URLs da fila também cobrem o produto quando o slug contém o nome.
    if urls:
        from mkt_flow_p0.product_radar import deduplicar
        extra = deduplicar(args.nome, urls=urls)
        if extra["status"] == "JA_COBERTO":
            rel["cobertura_existente"]["status"] = "JA_COBERTO"
            rel["cobertura_existente"]["evidencias"].extend(extra["evidencias"])
    if args.history_dir:
        from mkt_flow_p0.demand_history import anterior, comparar, registrar
        registros = []
        for entrada in rel["demanda"]["por_consulta"]:
            consistencia = entrada.get("consistencia")
            if not consistencia or consistencia.get("pontuacao_consistencia") is None:
                continue
            base = anterior(entrada["consulta"], source="search_console",
                            root=args.history_dir)
            salvo = registrar("search_console", entrada["consulta"], consistencia,
                              root=args.history_dir)
            direcao = comparar(base, {"source": "search_console",
                                      "query": entrada["consulta"],
                                      "payload": consistencia})
            entrada["historico"] = salvo
            entrada["direcao_historico"] = direcao
            registros.append({"consulta": entrada["consulta"],
                              "direcao": direcao.get("status"),
                              "sha256": salvo.get("sha256")})
        rel["historico"] = {"dir": str(args.history_dir), "registros": registros}
    _emitir(rel, args, _markdown_produto(rel))
    return 0


def cmd_radar(args):
    from mkt_flow_p0.product_catalog import load as load_catalog
    from mkt_flow_p0.product_radar import radar_de_titulos
    if args.queue:
        # Linhas completas: o radar classifica produto e distribuição de estados.
        titulos = _fila_linhas(args.queue_limit)
    else:
        titulos = _titulos_de(_ler_json(args.entrada))
    catalog = load_catalog(args.catalogo) if getattr(args, "catalogo", None) else load_catalog()
    dados = radar_de_titulos(titulos, catalog, incluir_titulos=args.incluir_titulos)
    _emitir(dados, args)
    return 0


def cmd_search_console(args):
    from mkt_flow_p0.search_console import carregar_export, resumo_linhas, serie_demanda
    if args.autorizar:
        from mkt_flow_p0.search_console_oauth import autorizar, carregar_client_secret
        destino = autorizar(carregar_client_secret(args.credential), token_path=args.token)
        _emitir({"schema": "conexo-search-console-oauth/1", "status": "AUTORIZADO",
                 "token_arquivo": str(destino), "escopo": "somente leitura",
                 "publication_authorized": False}, args)
        return 0
    if args.listar_sites:
        from mkt_flow_p0.search_console_oauth import abrir_cliente
        cliente = abrir_cliente(credential=args.credential, token_path=args.token)
        _emitir({"schema": "conexo-search-console-api/1",
                 "sites": cliente.listar_sites(),
                 "publication_authorized": False}, args)
        return 0
    inicio = fim = None
    if args.site:
        from mkt_flow_p0.search_console_oauth import abrir_cliente, periodo_ultimos_dias
        if args.inicio or args.fim:
            if not (args.inicio and args.fim):
                raise ValueError("INFORME_INICIO_E_FIM_JUNTOS")
            inicio, fim = args.inicio, args.fim
        else:
            inicio, fim = periodo_ultimos_dias(args.dias)
        cliente = abrir_cliente(credential=args.credential, token_path=args.token)
        linhas = cliente.linhas(args.site, inicio, fim)
    elif args.arquivo:
        linhas = carregar_export(args.arquivo)
    else:
        raise ValueError("INFORME_ARQUIVO_OU_SITE")
    if args.query:
        resultado = serie_demanda(linhas, args.query, now=_agora())
        dados = {"schema": "conexo-search-console-import/1", "consulta": args.query,
                 "resultado": resultado, "publication_authorized": False}
    elif args.observacao or (args.site and args.dias != 7):
        from mkt_flow_p0.search_console import resumo_periodo
        dados = resumo_periodo(linhas, limit=args.limit, now=_agora(),
                               janela=(None if args.inicio else args.dias))
    else:
        dados = resumo_linhas(linhas, limit=args.limit, now=_agora())
    if args.site:
        dados = dict(dados, site=args.site, periodo={"inicio": inicio, "fim": fim},
                     fonte="google_search_console_api")
    if args.history_dir:
        from mkt_flow_p0.demand_history import anterior, comparar, registrar
        from mkt_flow_p0.search_console import avaliar_consistencia
        alvos = [c["consulta"] for c in dados.get("consultas", [])]
        if args.query and args.query not in alvos:
            alvos.append(args.query)
        registros = []
        for consulta in alvos:
            consistencia = avaliar_consistencia(linhas, consulta, now=_agora())
            if consistencia.get("pontuacao_consistencia") is None:
                continue
            base = anterior(consulta, source="search_console", root=args.history_dir)
            salvo = registrar("search_console", consulta, consistencia,
                              root=args.history_dir)
            direcao = comparar(base, {"source": "search_console",
                                      "query": consulta, "payload": consistencia})
            registros.append({"consulta": consulta,
                              "direcao": direcao.get("status"),
                              "sha256": salvo.get("sha256")})
        dados = dict(dados, historico={"dir": str(args.history_dir),
                                       "registros": registros})
    _emitir(dados, args)
    return 0


def cmd_mercado(args):
    from mkt_flow_p0.market_signals import consultar_varios, resumo
    provedores = tuple(args.provedor) if args.provedor else None
    dados = resumo(consultar_varios(args.termo, provedores=provedores))
    dados["termo"] = args.termo
    _emitir(dados, args)
    return 0


def cmd_trends(args):
    from mkt_flow_p0.demand_history import anterior, comparar, registrar_demanda
    from mkt_flow_p0.demand_normalization import normalize_trends
    from mkt_flow_p0.research_signals import trends
    resposta = trends(args.termos)
    dados = {"schema": "conexo-trends-run/1", "status": resposta.get("status"),
             "termos": args.termos, "geo": "BR",
             "search_volume": None, "publication_authorized": False}
    if resposta.get("status") == "SNAPSHOT_NAO_VALIDADO":
        avaliacoes, direcoes = [], {}
        for termo in args.termos:
            normalizado = normalize_trends(resposta["raw"], termo, now=_agora())
            avaliacoes.append({"termo": termo, **normalizado})
            if args.history_dir:
                base = anterior(termo, source="trends", root=args.history_dir)
                salvo = registrar_demanda(normalizado["demand"], root=args.history_dir)
                atual = {"source": "trends", "query": termo,
                         "payload": normalizado["demand"]}
                direcoes[termo] = comparar(base, atual)
                direcoes[termo]["historico"] = salvo
        dados["avaliacoes"] = avaliacoes
        dados["direcoes"] = direcoes
    else:
        dados["error_type"] = resposta.get("error_type")
        dados["motivo"] = ("provedor Trends ausente/indisponivel; instalar trendspyg "
                           "ou importar CSV/JSON manual revisado")
    _emitir(dados, args)
    return 0


def cmd_tendencias(args):
    from mkt_flow_p0.product_catalog import load as load_catalog, normalize
    from mkt_flow_p0.trending_br import coletar, filtrar
    catalog = load_catalog(args.catalogo) if getattr(args, "catalogo", None) else load_catalog()
    envelope = coletar()
    dados = filtrar(envelope, catalog, apenas_relevantes=not args.todos)
    dados["schema"] = "conexo-trending-radar/1"
    dados["termos"] = dados["termos"][:max(1, args.limit)]
    if args.queue:
        alvos = [normalize(linha["titulo"]) for linha in _fila_linhas(args.queue_limit)]
        dados["fila_verificada"] = len(alvos)
        for item in dados["termos"]:
            termo = normalize(item["termo"])
            item["cobertura_existente"] = bool(termo) and any(termo in alvo for alvo in alvos)
    dados["human_review_required"] = True
    _emitir(dados, args)
    return 0


def cmd_historico(args):
    from mkt_flow_p0.demand_history import carregar
    registros = carregar(args.dir)
    if args.termo:
        registros = [r for r in registros if r["query"] == args.termo]
    if args.source:
        registros = [r for r in registros if r["source"] == args.source]
    registros = registros[-max(1, args.limit):]
    dados = [{"query": r["query"], "source": r["source"],
              "observed_at": r["observed_at"], "sha256": r["sha256"],
              "path": r.get("_path"),
              **({"payload": r["payload"]} if args.full else {})}
             for r in registros]
    _emitir({"schema": "conexo-demand-history-consulta/1", "total": len(dados),
             "registros": dados}, args)
    return 0


def cmd_top10(args):
    from mkt_flow_p0.product_catalog import load as load_catalog, normalize
    from mkt_flow_p0.top_produtos import montar_top10, renderizar_markdown

    catalogo = load_catalog(args.catalogo) if getattr(args, "catalogo", None) else load_catalog()
    if getattr(args, "segmento", None):
        alvo = normalize(args.segmento)
        catalogo = dict(catalogo, products=[
            p for p in catalogo.get("products") or []
            if normalize(p.get("segmento") or "") == alvo])
    linhas_sc = []
    if getattr(args, "search_console_site", None):
        from mkt_flow_p0.search_console_oauth import abrir_cliente, periodo_ultimos_dias
        cliente = abrir_cliente(credential=args.credential, token_path=args.token)
        inicio, fim = periodo_ultimos_dias(args.search_console_dias)
        linhas_sc = cliente.linhas(args.search_console_site, inicio, fim)
    elif getattr(args, "search_console", None):
        from mkt_flow_p0.search_console import carregar_export
        linhas_sc = carregar_export(args.search_console)
    demandas, trends_status = [], []
    if getattr(args, "trends", False):
        from mkt_flow_p0.demand_normalization import normalize_trends
        from mkt_flow_p0.research_signals import trends
        from collections import defaultdict
        grupos = defaultdict(list)
        for produto in catalogo.get("products") or []:
            grupos[produto.get("segmento") or "sem_segmento"].append(produto)
        for segmento, itens in sorted(grupos.items()):
            ancora = itens[0]
            resto = itens[1:]
            lotes = [[ancora] + resto[i:i + 4] for i in range(0, len(resto), 4)] or [[ancora]]
            for lote_indice, lote_itens in enumerate(lotes):
                termos = [f"{p.get('brand') or ''} {p.get('model') or ''}".strip()
                          for p in lote_itens]
                resposta = trends(termos)
                lote = f"{segmento}-{lote_indice + 1}"
                registro = {"segmento": segmento, "lote": lote,
                            "status": resposta.get("status"),
                            "error_type": resposta.get("error_type")}
                trends_status.append(registro)
                if resposta.get("status") != "SNAPSHOT_NAO_VALIDADO":
                    continue
                por_termo = {f"{p.get('brand') or ''} {p.get('model') or ''}".strip(): p["id"]
                             for p in lote_itens}
                for termo in termos:
                    try:
                        normalizado = normalize_trends(resposta["raw"], termo, now=_agora())
                    except (ValueError, TypeError, KeyError):
                        continue
                    demanda = dict(normalizado["demand"])
                    demanda["_lote"] = lote
                    demanda["_produto_id"] = por_termo.get(termo)
                    demandas.append(demanda)
    rel = montar_top10(
        catalogo,
        search_console_linhas=linhas_sc,
        demandas=demandas,
        precos=_ler_json(args.precos) if getattr(args, "precos", None) else None,
        limite=args.limit,
        now=_agora())
    if trends_status:
        rel["trends"] = trends_status
    _emitir(rel, args, renderizar_markdown(rel))
    return 0


def cmd_promover(args):
    from mkt_flow_p0.pauta_promotion import propor_de_arquivo
    resultado = propor_de_arquivo(args.candidate, confirm=args.confirm,
                                  reviewer=args.reviewer, reason=args.reason)
    _emitir(resultado, args)
    return 2 if resultado.get("status") == "AGUARDA_CONFIRMACAO_HUMANA" else 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("produto", help="radar de um produto")
    p.add_argument("nome")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--queue", action="store_true", help="deduplicar contra a fila real (leitura)")
    p.add_argument("--queue-limit", type=int, default=500)
    p.add_argument("--publicados", help="JSON de titulos/URLs ja publicados")
    p.add_argument("--search-console", help="CSV/JSON exportado do Search Console")
    p.add_argument("--search-console-site", help="consulta a API OAuth (ex.: https://conexotech.com/)")
    p.add_argument("--search-console-dias", type=int, default=7)
    p.add_argument("--credential", help="JSON OAuth (client secret) baixado do Google Cloud")
    p.add_argument("--token", help="arquivo privado do token (fora do repositorio)")
    p.add_argument("--consultas", help="JSON com lista/envelope de keywords (modo offline)")
    p.add_argument("--trends", action="store_true", help="consulta Trends BR 7d (trendspyg)")
    p.add_argument("--history-dir", help="registra consistência no histórico privado")
    p.add_argument("--cache-dir")
    p.add_argument("--output", type=Path)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_produto)

    r = sub.add_parser("radar", help="produtos reconhecidos em uma lista de titulos")
    r.add_argument("--entrada", help="JSON com lista de titulos")
    r.add_argument("--queue", action="store_true", help="ler titulos da fila real")
    r.add_argument("--queue-limit", type=int, default=500)
    r.add_argument("--catalogo")
    r.add_argument("--incluir-titulos", action="store_true")
    r.add_argument("--output", type=Path)
    r.add_argument("--json", action="store_true")
    r.set_defaults(func=cmd_radar)

    s = sub.add_parser("search-console",
                       help="importar exportacao ou consultar a API do Search Console")
    s.add_argument("arquivo", nargs="?")
    s.add_argument("--query")
    s.add_argument("--limit", type=int, default=10)
    s.add_argument("--site", help="URL exata do site no Search Console")
    s.add_argument("--dias", type=int, default=7)
    s.add_argument("--inicio")
    s.add_argument("--fim")
    s.add_argument("--autorizar", action="store_true",
                   help="autoriza uma vez no navegador e salva o token privado")
    s.add_argument("--listar-sites", action="store_true")
    s.add_argument("--credential", help="JSON OAuth (client secret) baixado do Google Cloud")
    s.add_argument("--token", help="arquivo privado do token (fora do repositorio)")
    s.add_argument("--observacao", action="store_true",
                   help="resumo multi-dia complementar (nao e a serie estrita de 7)")
    s.add_argument("--history-dir", help="registra consistencia no historico privado")
    s.add_argument("--output", type=Path)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_search_console)

    m = sub.add_parser("mercado", help="sugestoes publicas de busca (proxy, nao volume)")
    m.add_argument("termo")
    m.add_argument("--provedor", action="append",
                   help="bing, duckduckgo ou youtube (pode repetir)")
    m.add_argument("--output", type=Path)
    m.add_argument("--json", action="store_true")
    m.set_defaults(func=cmd_mercado)

    t = sub.add_parser("trends", help="consulta Trends BR 7d e compara com historico")
    t.add_argument("termos", nargs="+")
    t.add_argument("--history-dir")
    t.add_argument("--output", type=Path)
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=cmd_trends)

    td = sub.add_parser("tendencias", help="termos em alta agora no Brasil (Trends RSS)")
    td.add_argument("--todos", action="store_true", help="inclui termos fora do tema")
    td.add_argument("--limit", type=int, default=30)
    td.add_argument("--queue", action="store_true", help="marca termos ja cobertos pela fila")
    td.add_argument("--queue-limit", type=int, default=500)
    td.add_argument("--catalogo")
    td.add_argument("--output", type=Path)
    td.add_argument("--json", action="store_true")
    td.set_defaults(func=cmd_tendencias)

    h = sub.add_parser("historico", help="lista snapshots privados de demanda")
    h.add_argument("--dir")
    h.add_argument("--termo")
    h.add_argument("--source", choices=("trends", "autocomplete", "search_console"))
    h.add_argument("--limit", type=int, default=20)
    h.add_argument("--full", action="store_true")
    h.add_argument("--output", type=Path)
    h.add_argument("--json", action="store_true")
    h.set_defaults(func=cmd_historico)

    tp = sub.add_parser("top10", help="ranking Top N por segmento (Search Console + Trends opcionais)")
    tp.add_argument("--catalogo")
    tp.add_argument("--segmento")
    tp.add_argument("--limit", type=int, default=10)
    tp.add_argument("--search-console", help="CSV/JSON exportado do Search Console")
    tp.add_argument("--search-console-site", help="consulta a API OAuth (ex.: https://conexotech.com.br/)")
    tp.add_argument("--search-console-dias", type=int, default=28)
    tp.add_argument("--credential", help="JSON OAuth (client secret) baixado do Google Cloud")
    tp.add_argument("--token", help="arquivo privado do token (fora do repositorio)")
    tp.add_argument("--trends", action="store_true", help="consulta Trends BR 7d em lotes de ate 5 por segmento")
    tp.add_argument("--precos", help="JSON {produto_id: {preco, data_captura, fonte}}")
    tp.add_argument("--output", type=Path)
    tp.add_argument("--json", action="store_true")
    tp.set_defaults(func=cmd_top10)

    pr = sub.add_parser("promover", help="propõe pauta a partir de candidato revisado")
    pr.add_argument("--candidate", required=True)
    pr.add_argument("--confirm", action="store_true")
    pr.add_argument("--reviewer", default="")
    pr.add_argument("--reason", default="")
    pr.add_argument("--output", type=Path)
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_promover)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, KeyError, TypeError) as erro:
        print(json.dumps({"status": "BLOQUEADO", "erro": str(erro)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
