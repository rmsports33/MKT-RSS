"""Pipeline ponta a ponta do comparativo: geração -> contrato -> gate -> fluxo.

Liga o que antes vivia em dois mundos: ``gerar_comparativo`` (redator) e
``processar_comparativo`` (MKT-RSS). Não coleta specs, não busca preço, não
escreve no WordPress por padrão:

    python -m src.pipeline_comparativo --entrada dados.json          # dry-run
    python -m src.pipeline_comparativo --entrada dados.json --aplicar # fluxo real

O JSON de entrada estende o do ``comparativo_flow`` com ``categoria``,
``editorial_brief`` (obrigatório: o gerador não inventa direção editorial),
``video``, ``unknown_fields`` e ``forcar``. ``--aplicar`` apenas repassa ao
fluxo, que continua exigindo ``COMPARATIVO_RASCUNHO_MCP_ENABLED`` para
escrever (e só cria rascunho, nunca publica).
"""
import argparse
import json
import sys
from pathlib import Path

# Executado de dentro de redator-artigo-blogs, o pacote mkt_flow_p0 (raiz do
# repositório) precisa estar no path. Só acrescenta; nunca sombreia o instalado.
_RAIZ = Path(__file__).resolve().parents[2]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

CAMPOS_GERACAO = ("titulo", "provedor", "suspeitas_hallucination", "revisao",
                  "auditoria", "erro", "bloqueio_specs")


def executar(dados: dict, chamar_llm=None) -> dict:
    """Roda geração + fluxo sobre um dicionário já parseado. Nunca levanta."""
    from src.generator.render import gerar_comparativo
    from mkt_flow_p0.comparativo_flow import processar_comparativo

    if not isinstance(dados, dict):
        return {"etapa": "entrada", "erro": "entrada deve ser um objeto JSON"}
    brief = dados.get("editorial_brief")
    if not isinstance(brief, dict) or not brief:
        return {"etapa": "entrada",
                "erro": "editorial_brief obrigatorio: o gerador nao inventa direcao editorial"}
    modelos = dados.get("modelos") or []
    if not modelos:
        return {"etapa": "entrada", "erro": "modelos vazio"}

    try:
        gerado = gerar_comparativo(
            modelos,
            categoria=dados.get("categoria") or "geral",
            price_history=dados.get("price_history") or {},
            chamar_llm=chamar_llm,
            unknown_fields=dados.get("unknown_fields") or [],
            video=dados.get("video"),
            forcar=bool(dados.get("forcar")),
            editorial_brief=brief,
            criterios=dados.get("criterios") or [],
            recomendacao=dados.get("recomendacao") or "",
            links_internos=dados.get("links_internos") or [],
        )
    except Exception as erro:  # noqa: BLE001
        return {"etapa": "geracao", "erro": str(erro)[:300]}
    resumo = {campo: gerado.get(campo) for campo in CAMPOS_GERACAO if campo in gerado}
    if gerado.get("erro") or not gerado.get("html"):
        return {"etapa": "geracao", "geracao": resumo}

    fluxo = processar_comparativo(
        modelos=modelos,
        price_history=dados.get("price_history") or {},
        conteudo_html=gerado["html"],
        titulo=gerado["titulo"],
        categoria=dados.get("categoria") or "",
        cat_slug=dados.get("cat_slug") or "",
        veredito=dados.get("veredito") or "",
        notas=dados.get("notas") or {},
        compras=dados.get("compras") or {},
        criterios=dados.get("criterios") or [],
        evidencia_video=dados.get("evidencia_video") or {},
        evidencia_medicao=dados.get("evidencia_medicao") or {},
        wp_url=dados.get("wp_url") or "",
        wp_user=dados.get("wp_user") or "",
        wp_app_password=dados.get("wp_app_password") or "",
        dry_run=bool(dados.get("dry_run", True)),
    )
    return {"etapa": "fluxo", "geracao": resumo, "fluxo": fluxo}


def _main_cli(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Pipeline do comparativo: gera, valida e encaminha (dry-run por padrão).")
    ap.add_argument("--entrada", required=True, help="JSON com modelos, briefing e evidências")
    ap.add_argument("--aplicar", action="store_true",
                    help="desliga o dry-run (o fluxo ainda exige a flag de publicação)")
    args = ap.parse_args(argv)
    caminho = Path(args.entrada)
    if not caminho.is_file():
        print(json.dumps({"erro": f"arquivo nao encontrado: {caminho}"}, ensure_ascii=False))
        return 2
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as erro:  # noqa: BLE001
        print(json.dumps({"erro": f"JSON invalido: {erro}"}, ensure_ascii=False))
        return 2
    if args.aplicar:
        dados = dict(dados, dry_run=False)
    resultado = executar(dados)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    if resultado.get("etapa") != "fluxo":
        return 1
    return 0 if (resultado.get("fluxo") or {}).get("acao") in ("dry_run_ok", "rascunho_criado") else 1


if __name__ == "__main__":
    raise SystemExit(_main_cli())
