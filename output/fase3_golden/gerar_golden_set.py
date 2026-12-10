"""Golden set Fase 3 — posts de demonstração (NUNCA publicados).

Gera posts a partir de 2 artigos já publicados (review do Galaxy A57
e review da TCL 50P7L), usando como texto-fonte os resumos reais da
homepage do site (rastreados em 10/12/2026) e a URL do A57 verificada
no catálogo do repo. Também registra as tentativas bloqueadas e o
motivo de cada bloqueio.

Limitações declaradas (não escondidas):
- O texto-fonte é o resumo da homepage, não o corpo integral do
  artigo: a leitura da página do artigo falhou por erro de rede no
  momento da geração e não foi repetida. Os fatos usados são trechos
  literais desse resumo verificado.
- A URL do artigo da TCL não foi localizada no repo nem verificada;
  o post da TCL usa a homepage como link de volta e o relatório
  marca essa lacuna.
- O preço R$ 2.298 do A57 aparece no resumo SEM data de captura, por
  isso não entra em nenhum post (preço sem data é bloqueado).
- Os direitos da imagem do A57 não puderam ser verificados nas fontes
  consultadas; o post de Instagram do A57 é bloqueado por isso.

Saída: posts_golden_set.json + RELATORIO_GOLDEN_SET_FASE3.md, neste
diretório. Nada é publicado, agendado ou enviado.
"""

import copy
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO))

from mkt_flow_p0.social_post import agendar_post, gerar_post, validar_post  # noqa: E402
from tests.test_social_post import (  # noqa: E402
    ARTIGO_A57,
    ARTIGO_TCL,
    FATOS_A57,
    FATOS_TCL,
    RESUMO_A57,
    RESUMO_TCL,
)

OUT = Path(__file__).resolve().parent


def registrar(resultados, nome, resultado, detalhe=""):
    resultados.append({"caso": nome, "ok": resultado.get("ok", False),
                       "detalhe": detalhe,
                       "erros": resultado.get("erros", []) or ([resultado.get("erro")] if resultado.get("erro") else []),
                       "post": resultado.get("post")})


def main():
    resultados = []

    # 1. A57 -> Pinterest (gerado). Imagem não vai junto porque os
    # direitos não foram confirmados; Pinterest não exige imagem.
    r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                   FATOS_A57, hashtags=["GalaxyA57", "Samsung"])
    registrar(resultados, "A57 -> Pinterest (gerado)", r,
              "Post gerado a partir do review publicado; sem preço "
              "(R$ 2.298 sem data de captura) e sem imagem (direitos "
              "não confirmados).")

    # 2. TCL 50P7L -> Pinterest (gerado), com preço datado.
    r = gerar_post(copy.deepcopy(ARTIGO_TCL), "pinterest", RESUMO_TCL,
                   FATOS_TCL, hashtags=["TCL", "QLED"])
    registrar(resultados, "TCL 50P7L -> Pinterest (gerado)", r,
              "Post gerado a partir do review publicado; preço "
              "R$ 2.131 com data de captura 29/09/2026. Link de volta: "
              "homepage (URL do artigo não verificada — lacuna).")

    # 3. A57 -> Instagram (BLOQUEADO: imagem sem direitos confirmados).
    r = gerar_post(copy.deepcopy(ARTIGO_A57), "instagram", RESUMO_A57,
                   FATOS_A57, hashtags=["GalaxyA57"])
    registrar(resultados, "A57 -> Instagram (bloqueado)", r,
              "Instagram exige imagem; os direitos da imagem do A57 "
              "não foram confirmados nas fontes consultadas.")

    # 4. Fato fora do artigo (BLOQUEADO).
    r = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                   ["Bateria de 5.000 mAh para dois dias de uso."])
    registrar(resultados, "A57 + fato inventado (bloqueado)", r,
              "Fato 'bateria de 5.000 mAh' não está no artigo.")

    # 5. Preço sem data (BLOQUEADO): tenta embutir o R$ 2.298 do resumo.
    artigo = copy.deepcopy(ARTIGO_A57)
    artigo["preco"] = {"valor": "R$ 2.298", "data_captura": "", "loja": "Amazon"}
    r = gerar_post(artigo, "pinterest", RESUMO_A57, FATOS_A57)
    registrar(resultados, "A57 + preço sem data (bloqueado)", r,
              "Preço R$ 2.298 existe no resumo, mas sem data de "
              "captura: não entra no post.")

    # 6. TikTok — onda 2 (BLOQUEADO).
    r = gerar_post(copy.deepcopy(ARTIGO_A57), "tiktok", RESUMO_A57, FATOS_A57)
    registrar(resultados, "A57 -> TikTok (bloqueado)", r,
              "TikTok está na onda 2 (Norma, Seção 2): sem gerador "
              "nesta fase.")

    # 7. Post sem disclosure (BLOQUEADO na validação).
    base = gerar_post(copy.deepcopy(ARTIGO_A57), "pinterest", RESUMO_A57,
                      FATOS_A57, hashtags=["GalaxyA57"])
    assert base["ok"], base.get("erros")
    post = copy.deepcopy(base["post"])
    post["texto"] = "\n".join(post["texto"].split("\n")[1:])
    r = validar_post(post, copy.deepcopy(ARTIGO_A57))
    registrar(resultados, "A57 sem disclosure (bloqueado)", r,
              "Disclosure #publicidade removido da primeira linha.")

    # 8. Agendamento sem autorização explícita (RECUSADO).
    r = agendar_post(base["post"], copy.deepcopy(ARTIGO_A57), "pinterest",
                     agendado_para="2026-12-11T10:00:00",
                     autorizacao_explicita=False,
                     aprovacao={"revisor": "Reinaldo Mendes", "versao": "v1"})
    registrar(resultados, "Agendamento sem autorização (recusado)",
              {"ok": r.get("ok", False), "erro": r.get("erro")},
              "Agendar exige autorização explícita; sem ela, nada é "
              "agendado.")

    posts = {c["caso"]: c.get("post") for c in resultados if c.get("post")}
    (OUT / "posts_golden_set.json").write_text(
        json.dumps({"posts": posts, "casos": resultados},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    gerados = [c for c in resultados if c["ok"] and c.get("post")]
    bloqueados = [c for c in resultados if not c["ok"]]
    linhas = [
        "# Relatório do golden set — Fase 3 (posts sociais)",
        "",
        "**Data:** 10/12/2026. **Status:** demonstração — nenhum post foi "
        "publicado, agendado ou enviado. Gerador: "
        "`mkt_flow_p0/social_post.py`, na branch `fase1-origem-autoral`.",
        "",
        "## Fonte dos fatos",
        "",
        "Texto-fonte: resumos reais dos reviews na homepage de "
        "www.conexotech.com.br (rastreados em 10/12/2026). A leitura da "
        "página integral do artigo falhou por erro de rede no momento da "
        "geração e não foi repetida; por isso o golden set usa o resumo "
        "verificado da homepage, não o corpo integral. URL do review do "
        "A57 verificada no catálogo do repo "
        "(`mkt-flow-escrita/pautas/catalogo-produtos.json`, verificado em "
        "13/11/2026).",
        "",
        "## Posts gerados (2)",
        "",
    ]
    for c in gerados:
        linhas += [f"### {c['caso']}", "", f"{c['detalhe']}", "", "```",
                   c["post"]["texto"], "```", "",
                   f"Link de volta: {c['post']['link_destino']}",
                   f"Status: {c['post']['status']} (nunca autoriza publicar)",
                   ""]
    linhas += ["## Bloqueados / recusados (%d)" % len(bloqueados), ""]
    for c in bloqueados:
        linhas += [f"### {c['caso']}", "", f"{c['detalhe']}", "",
                   "Motivo: " + "; ".join(c["erros"]), ""]
    linhas += [
        "## Lacunas e pendências registradas",
        "",
        "- URL do artigo da TCL 50P7L não verificada: o post da TCL usa "
        "a homepage como link de volta. Antes de qualquer uso real, "
        "confirmar o slug do artigo.",
        "- Preço da TCL (R$ 2.131) com captura de 29/09/2026: datado, "
        "portanto válido pela norma, mas desatualizado — rechecar antes "
        "de qualquer uso real.",
        "- Direitos da imagem do A57 não confirmados nas fontes "
        "consultadas: post de Instagram bloqueado até a confirmação "
        "(press-kit oficial ou foto própria).",
        "- Texto-fonte limitado ao resumo da homepage (ver 'Fonte dos "
        "fatos' acima).",
        "",
    ]
    (OUT / "RELATORIO_GOLDEN_SET_FASE3.md").write_text(
        "\n".join(linhas), encoding="utf-8")
    print(f"gerados={len(gerados)} bloqueados={len(bloqueados)}")
    for c in resultados:
        print(("OK  " if c["ok"] else "BLOQ"), "-", c["caso"])


if __name__ == "__main__":
    main()
