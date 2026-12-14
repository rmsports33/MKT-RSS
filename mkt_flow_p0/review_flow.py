"""Review gerado pelo motor (Fase 2) — fluxo operacional.

Liga a pauta autoral da Fase 1 ao review:

    pauta estruturada (PRODUCT_DATA, genero "review")
        -> validar_pauta            (Fase 1, piso D5 na pauta)
        -> construir_review         (review_contract: template)
        -> validar_review           (review_contract: coerência)
        -> renderizar_review        (texto Markdown)
        -> anexar_artigo_ao_pacote  (pacote Fase 1 + texto + hash)
        -> validar_pacote_com_artigo (revalidação do hash)

O QUE ESTE MÓDULO NÃO FAZ
--------------------------
Não publica nada, não cria rascunho no WordPress, não toca no Gate,
não chama o provedor de LLM. A redação chega pronta em `redacao` —
na Fase 2 ela é fornecida pelo operador (ou por um passo de provedor
externo a este módulo) e sua origem é registrada em
`origem_redacao` ("provedor" ou "manual_demo"). Redação de
demonstração é prosa escrita a partir dos fatos declarados na pauta,
nunca fato novo: o validador continua bloqueando qualquer alegação
de teste próprio, spec sem fonte, preço sem data ou nota fora de 0-10.

ABAIXO DO PISO (D5)
-------------------
Sem vídeo-review aprovado por humano, o artigo não é review: o fluxo
devolve acao "abaixo_do_piso" com a ficha renderizada (sem nota, sem
veredito, sem seção de vídeo) e classificacao "ficha". Nada é anexado
como review.

TRANSPORTE
----------
O pacote da Fase 1 não tem artigo, e o transporte assinado
(editorial_transport.publish_package) bloqueia stage/publish por
falta de conteúdo com content_sha256 correspondente — e é assim que
deve continuar até o texto existir e o hash conferir. Este módulo
anexa o texto ao pacote e revalida o hash (article_sha256), e expõe
`bloqueio_transporte_por_conteudo`, que espelha a checagem de
conteúdo/hash do transporte sem chamá-lo e sem autorizar nada: o
envelope canônico do transporte e o Gate continuam sendo o único
caminho para stage/publish.

Sem dependência fora da biblioteca padrão.
"""

import argparse
import copy
import hashlib
import json
import os
import sys
from pathlib import Path

from mkt_flow_p0.authorial_origin import (
    criar_pacote_autoral,
    gerar_proveniencia,
    validar_pauta,
)
from mkt_flow_p0.editorial_substance import brief_hash, normalize_brief
from mkt_flow_p0.review_contract import (
    ContratoReviewInvalido,
    construir_review,
    indice_prontidao,
    renderizar_ficha,
    renderizar_review,
    texto_tem_atribuicao_medicao,
    validar_review,
)

ESTAGIO_REVIEW_GERADO = "review_generated_fase2"
ORIGENS_REDACAO = frozenset({"provedor", "manual_demo"})


def _json_canonico(valor):
    return json.dumps(valor, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def _sha256_texto(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


# --- Pacote com artigo -------------------------------------------------------

def anexar_artigo_ao_pacote(pacote, texto_artigo, *, origem_redacao="manual_demo"):
    """Anexa o texto gerado ao pacote autoral da Fase 1 e revalida o hash.

    Não altera a proveniência da Fase 1 (content_sha256 continua sendo o
    hash de pauta+briefing): o hash do artigo vive em
    origin.evidence.article_sha256 e em artigo.content_sha256, e o
    handoff_version_sha256 é recalculado sobre o pacote inteiro.
    O pacote devolvido continua com review_status=PENDING_HUMAN_REVIEW
    e wordpress_written=False — anexar texto não é aprovar nem publicar.
    """
    if origem_redacao not in ORIGENS_REDACAO:
        raise ValueError("origem_redacao invalida: provedor ou manual_demo")
    if not isinstance(texto_artigo, str) or not texto_artigo.strip():
        raise ValueError("texto do artigo vazio: nada para anexar")
    if not isinstance(pacote, dict):
        raise ValueError("pacote autoral invalido: nao e um objeto")
    from mkt_flow_p0.authorial_origin import validar_pacote_autoral
    validar_pacote_autoral(pacote)
    novo = copy.deepcopy(pacote)
    artigo_sha = _sha256_texto(texto_artigo)
    novo["artigo"] = {
        "texto": texto_artigo,
        "content_sha256": artigo_sha,
        "origem_redacao": origem_redacao,
    }
    evidencia = novo["origin"]["evidence"]
    evidencia["stage"] = ESTAGIO_REVIEW_GERADO
    evidencia["article_generated"] = True
    evidencia["article_sha256"] = artigo_sha
    evidencia["origem_redacao"] = origem_redacao
    novo["handoff_version_sha256"] = hashlib.sha256(
        _json_canonico({k: v for k, v in novo.items()
                        if k != "handoff_version_sha256"}).encode("utf-8")).hexdigest()
    validar_pacote_com_artigo(novo)
    return novo


def validar_pacote_com_artigo(pacote):
    """Revalida um pacote autoral com artigo anexado; falha fechada.

    Checa a base da Fase 1 (pauta, briefing, hashes de pacote) e o
    artigo: texto presente, article_sha256 == sha256(texto), evidência
    de geração coerente, review_status ainda PENDING_HUMAN_REVIEW e
    wordpress_written ainda False.
    """
    if not isinstance(pacote, dict):
        raise ValueError("pacote autoral invalido: nao e um objeto")
    if pacote.get("schema") != "conexo-authorial-origin/1":
        raise ValueError("pacote autoral invalido: schema")
    if pacote.get("producer") != "mkt_rss" \
            or pacote.get("review_status") != "PENDING_HUMAN_REVIEW" \
            or pacote.get("wordpress_written") is not False:
        raise ValueError("pacote autoral invalido: produtor, revisao ou escrita")
    origem = pacote.get("origin")
    if not isinstance(origem, dict) or origem.get("system") != "MKT-RSS" \
            or origem.get("producer") != "mkt_rss":
        raise ValueError("pacote autoral invalido: origem")
    pauta = validar_pauta(pacote.get("pauta"))
    if pauta["kind"] != origem.get("kind"):
        raise ValueError("pacote autoral invalido: kind da pauta diverge da origem")
    if origem.get("source_url") != pauta["fontes_oficiais"][0]["url"]:
        raise ValueError("pacote autoral invalido: source_url diverge da primeira fonte oficial")
    brief = normalize_brief(pacote.get("editorial_brief"))
    if brief["genre"] != pauta["genero"]:
        raise ValueError("pacote autoral invalido: briefing de genero divergente")
    evidencia = origem.get("evidence") or {}
    if evidencia.get("generation_status") != "PASS":
        raise ValueError("pacote autoral invalido: evidencia de geracao")
    esperado_pauta = hashlib.sha256(
        _json_canonico({"pauta": pauta, "brief": brief}).encode("utf-8")).hexdigest()
    if evidencia.get("content_sha256") != esperado_pauta \
            or pacote.get("content_sha256") != esperado_pauta:
        raise ValueError("pacote autoral invalido: content_sha256 divergente")
    if evidencia.get("brief_hash") != brief_hash(brief):
        raise ValueError("pacote autoral invalido: brief_hash divergente")
    if evidencia.get("stage") != ESTAGIO_REVIEW_GERADO \
            or evidencia.get("article_generated") is not True:
        raise ValueError("pacote autoral invalido: sem artigo gerado (Fase 2)")
    artigo = pacote.get("artigo")
    if not isinstance(artigo, dict) \
            or not isinstance(artigo.get("texto"), str) \
            or not artigo["texto"].strip():
        raise ValueError("pacote autoral invalido: artigo ausente")
    if artigo.get("content_sha256") != _sha256_texto(artigo["texto"]) \
            or evidencia.get("article_sha256") != _sha256_texto(artigo["texto"]):
        raise ValueError("pacote autoral invalido: article_sha256 divergente do texto")
    if artigo.get("origem_redacao") not in ORIGENS_REDACAO \
            or evidencia.get("origem_redacao") != artigo.get("origem_redacao"):
        raise ValueError("pacote autoral invalido: origem da redacao")
    esperado_versao = hashlib.sha256(
        _json_canonico({k: v for k, v in pacote.items()
                        if k != "handoff_version_sha256"}).encode("utf-8")).hexdigest()
    if pacote.get("handoff_version_sha256") != esperado_versao:
        raise ValueError("pacote autoral invalido: handoff_version_sha256 divergente")
    return {"valid": True, "origin_kind": origem["kind"],
            "slug": pauta["slug"],
            "review_status": "PENDING_HUMAN_REVIEW",
            "article_sha256": artigo["content_sha256"]}


def gerar_proveniencia_com_artigo(pacote):
    """Proveniência no padrão ViewFinity, com o artigo da Fase 2.

    Mesma forma externa de gerar_proveniencia (Fase 1), mais o hash do
    artigo e a origem da redação — para que qualquer leitor da
    proveniência saiba se o texto veio de provedor ou de demonstração.
    """
    validar_pacote_com_artigo(pacote)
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


def salvar_pacote_com_artigo(pacote, output_dir):
    """Persiste review + pacote + proveniência, sem WordPress."""
    validar_pacote_com_artigo(pacote)
    diretorio = Path(output_dir)
    diretorio.mkdir(parents=True, exist_ok=True)
    slug = pacote["pauta"]["slug"]
    arquivos = {
        f"{slug}-review.md": pacote["artigo"]["texto"],
        f"{slug}-pacote-autoral.json": pacote,
        f"{slug}-proveniencia.json": gerar_proveniencia_com_artigo(pacote),
    }
    caminhos = {}
    for nome, conteudo in arquivos.items():
        alvo = diretorio / nome
        dados = conteudo if nome.endswith(".md") else \
            json.dumps(conteudo, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        try:
            with alvo.open("x", encoding="utf-8") as writer:
                writer.write(dados)
        except FileExistsError:
            if alvo.read_text(encoding="utf-8").strip() != dados.strip():
                raise ValueError("arquivo da versao existente nao corresponde ao pacote") from None
        caminhos[nome] = str(alvo)
    return caminhos


def bloqueio_transporte_por_conteudo(pacote):
    """Espelha a checagem de conteúdo/hash do transporte assinado.

    editorial_transport.publish_package exige texto de artigo com
    content_sha256 correspondente; sem texto, bloqueia. Esta função
    reproduz SÓ essa checagem, sem chamar o transporte, sem credencial
    e sem autorizar stage/publish: o envelope canônico e o Gate
    continuam obrigatórios. Devolve {"bloqueado": bool, "motivo": ...}.
    """
    if not isinstance(pacote, dict):
        return {"bloqueado": True, "motivo": "pacote_invalido"}
    artigo = pacote.get("artigo")
    if not isinstance(artigo, dict) \
            or not isinstance(artigo.get("texto"), str) \
            or not artigo["texto"].strip():
        return {"bloqueado": True, "motivo": "conteudo_ausente",
                "detalhe": "pacote autoral sem artigo: o transporte exige "
                           "texto com content_sha256 correspondente"}
    if artigo.get("content_sha256") != _sha256_texto(artigo["texto"]):
        return {"bloqueado": True, "motivo": "content_sha256_divergente_do_texto"}
    return {"bloqueado": False, "motivo": None,
            "detalhe": "texto presente e hash confere; stage/publish "
                       "continuam exigindo envelope canonico e Gate"}


# --- Fluxo -------------------------------------------------------------------

def gerar_review(pauta, redacao, *, brief=None, modelo="briefing_fornecido",
                 origem_redacao="manual_demo", output_dir=None):
    """Executa o fluxo completo do review. Retorna um dicionário.

    Ações possíveis: "review_gerado", "abaixo_do_piso", "bloqueado".
    Nunca levanta, nunca escreve no WordPress, nunca toca no Gate.
    Sem briefing na pauta e sem brief fornecido, bloqueia: sem provedor
    neste módulo, o briefing precisa vir do operador.

    Abaixo do piso D5 (pauta de review sem vídeo-review aprovado por
    humano): a pauta é revalidada como guia — que não exige vídeo, mas
    mantém todas as outras travas (fontes oficiais, ficha, imagem,
    preço) — e o fluxo devolve a ficha renderizada, nunca um review.
    """
    # Abaixo do piso D5 antes de qualquer validação de review: sem vídeo
    # aprovado, a pauta de review nem entra como review. O rebaixamento
    # para guia é explícito no resultado (genero_original/genero_saida).
    video_bruto = (pauta or {}).get("video_review") \
        if isinstance(pauta, dict) else None
    video_ok = isinstance(video_bruto, dict) \
        and video_bruto.get("aprovado_por_humano") is True
    if isinstance(pauta, dict) and pauta.get("kind") == "PRODUCT_DATA" \
            and pauta.get("genero") == "review" and not video_ok:
        pauta_guia = copy.deepcopy(pauta)
        pauta_guia["genero"] = "guia"
        # Sem vídeo aprovado, o vídeo sai da pauta: vídeo não aprovado
        # não sustenta nada e não entra na ficha. O briefing de review
        # também sai: a ficha não usa briefing de gênero review.
        pauta_guia["video_review"] = None
        pauta_guia.pop("briefing", None)
        try:
            pauta_guia_norm = validar_pauta(pauta_guia)
        except (ValueError, TypeError) as exc:
            return {"acao": "bloqueado", "motivo": "pauta_invalida",
                    "erros": [str(exc)[:500]]}
        try:
            review_ficha = construir_review(pauta_guia_norm, redacao or {})
        except (ValueError, TypeError) as exc:
            return {"acao": "bloqueado", "motivo": "review_inexercivel",
                    "erros": [str(exc)[:500]]}
        texto_ficha = renderizar_ficha(review_ficha)
        resultado = {
            "acao": "abaixo_do_piso",
            "classificacao": "ficha",
            "motivo": "abaixo_do_piso_d5_sem_video",
            "genero_original": "review",
            "genero_saida": "guia",
            "slug": pauta_guia_norm["slug"],
            "produto": pauta_guia_norm["produto"]["nome"],
            "erros": ["abaixo do piso D5: sem video-review aprovado por humano"],
            "avisos": [],
            "indice_prontidao": indice_prontidao(review_ficha),
            "texto_ficha": texto_ficha,
            "review_status": "PENDING_HUMAN_REVIEW",
            "wordpress_written": False,
        }
        if output_dir:
            diretorio = Path(output_dir)
            diretorio.mkdir(parents=True, exist_ok=True)
            caminho = diretorio / f"{pauta_guia_norm['slug']}-ficha.md"
            caminho.write_text(texto_ficha, encoding="utf-8")
            resultado["ficha_path"] = str(caminho)
        return resultado

    try:
        pauta_norm = validar_pauta(pauta)
    except (ValueError, TypeError) as exc:
        return {"acao": "bloqueado", "motivo": "pauta_invalida",
                "erros": [str(exc)[:500]]}
    if pauta_norm.get("genero") != "review":
        return {"acao": "bloqueado", "motivo": "genero_nao_review",
                "erros": [f"gerar_review exige genero review; "
                          f"recebido: {pauta_norm.get('genero')!r}"]}
    if brief is None:
        brief = pauta_norm.get("briefing")
    if brief is None:
        return {"acao": "bloqueado", "motivo": "briefing_ausente",
                "erros": ["sem briefing na pauta e sem brief fornecido: "
                          "este modulo nao chama provedor"]}
    try:
        brief_norm = normalize_brief(brief)
    except (ValueError, TypeError) as exc:
        return {"acao": "bloqueado", "motivo": "briefing_invalido",
                "erros": [str(exc)[:500]]}
    if brief_norm["genre"] != "review":
        return {"acao": "bloqueado", "motivo": "briefing_invalido",
                "erros": ["briefing de genero divergente do review"]}

    try:
        review = construir_review(pauta_norm, redacao or {})
    except (ValueError, TypeError) as exc:
        return {"acao": "bloqueado", "motivo": "review_inexercivel",
                "erros": [str(exc)[:500]]}
    validacao = validar_review(review)

    if not validacao["ok"] and validacao.get("abaixo_do_piso"):
        # Abaixo do piso D5: sai como ficha, nunca como review.
        # (Via pauta, este caminho já foi tratado acima; aqui é rede de
        # segurança para qualquer falha de piso que sobreviva à pauta.)
        texto_ficha = renderizar_ficha(review)
        resultado = {
            "acao": "abaixo_do_piso",
            "classificacao": "ficha",
            "motivo": "abaixo_do_piso_d5",
            "slug": pauta_norm["slug"],
            "produto": pauta_norm["produto"]["nome"],
            "erros": validacao["erros"],
            "avisos": validacao["avisos"],
            "indice_prontidao": validacao["indice_prontidao"],
            "texto_ficha": texto_ficha,
            "review_status": "PENDING_HUMAN_REVIEW",
            "wordpress_written": False,
        }
        if output_dir:
            diretorio = Path(output_dir)
            diretorio.mkdir(parents=True, exist_ok=True)
            caminho = diretorio / f"{pauta_norm['slug']}-ficha.md"
            caminho.write_text(texto_ficha, encoding="utf-8")
            resultado["ficha_path"] = str(caminho)
        return resultado

    if not validacao["ok"]:
        return {"acao": "bloqueado", "motivo": "review_invalido",
                "erros": validacao["erros"], "avisos": validacao["avisos"],
                "indice_prontidao": validacao["indice_prontidao"]}

    try:
        texto = renderizar_review(review)
    except ContratoReviewInvalido as exc:
        return {"acao": "bloqueado", "motivo": "review_invalido",
                "erros": list(exc.erros), "avisos": list(exc.avisos)}

    video = review.get("video_review") or {}
    if video.get("fatos") and any(
            any(ch.isdigit() for ch in str(f))
            for f in video["fatos"]):
        if not texto_tem_atribuicao_medicao(
                texto, str(video.get("canal") or "").strip()):
            return {"acao": "bloqueado", "motivo": "sem_atribuicao_medicao",
                    "erros": ["fato de video com numero sem 'medido por [canal]'"]}

    try:
        pacote = criar_pacote_autoral(pauta_norm, brief_norm, modelo=modelo)
        pacote_com_artigo = anexar_artigo_ao_pacote(
            pacote, texto, origem_redacao=origem_redacao)
    except (ValueError, TypeError) as exc:
        return {"acao": "bloqueado", "motivo": "pacote_invalido",
                "erros": [str(exc)[:500]]}

    resultado = {
        "acao": "review_gerado",
        "slug": pauta_norm["slug"],
        "produto": pauta_norm["produto"]["nome"],
        "nota": review["nota"],
        "veredito": review["veredito"],
        "classificacao": "review",
        "indice_prontidao": validacao["indice_prontidao"],
        "origem_redacao": origem_redacao,
        "content_sha256": pacote_com_artigo["content_sha256"],
        "article_sha256": pacote_com_artigo["artigo"]["content_sha256"],
        "handoff_version_sha256": pacote_com_artigo["handoff_version_sha256"],
        "review_status": "PENDING_HUMAN_REVIEW",
        "wordpress_written": False,
        "texto": texto,
    }
    if output_dir:
        try:
            caminhos = salvar_pacote_com_artigo(pacote_com_artigo, output_dir)
        except (ValueError, OSError) as exc:
            return {"acao": "bloqueado", "motivo": "falha_ao_salvar",
                    "erros": [str(exc)[:500]]}
        resultado.update(caminhos)
    return resultado


# --- Geração da prosa por provedor -------------------------------------------

def gerar_redacao_com_provedor(pauta, brief=None, correcao=None):
    """Gera a redação do review por provedor autorizado, a partir da pauta.

    `correcao`: erros da tentativa anterior devolvidos ao provedor.
    O texto resultante ainda passa pelo validador do contrato: preço, ficha e
    atribuições fora da pauta são rejeitados. Nunca escreve no WordPress.
    """
    from mkt_flow_p0.rewriter import _get_client, _modelo, _parse_json_resposta
    from mkt_flow_p0.provider_budget import BUDGET, chamar_json, modelo_disponivel

    if not isinstance(pauta, dict):
        raise ValueError("pauta inválida")
    client, error = _get_client()
    if error:
        raise ValueError("provedor indisponível")
    ficha = pauta.get("especificacoes") or []
    video = pauta.get("video_review") or {}
    brief = brief or pauta.get("briefing")
    chamada = chamar_json(
        client, model=modelo_disponivel(client, _modelo()), temperature=0,
        max_tokens=2400, timeout=90, budget=BUDGET,
        messages=[
            {"role": "system", "content": (
                "Você redige a prosa de um review documental do ConexoTech a partir de uma pauta. "
                "Use SOMENTE a ficha oficial e os fatos do vídeo aprovado que estão na pauta; não invente "
                "preço, teste, medição, venda ou experiência própria. Opiniões do canal entram como "
                "'o canal ...' ou 'medido por [canal]', nunca como teste nosso. Sem preço datado, o "
                "veredito é condicional e a nota 0-10 precisa ser coerente com ele. "
                "A lede tem 2 ou 3 frases; o veredito, 1 frase. "
                "Retorne JSON com: lede (texto), criterios (lista de {nome, avaliacao}), pros (lista de texto), "
                "contras (lista de texto), nota (número 0-10), veredito (uma frase), faq (lista de "
                "{pergunta, resposta}), disclosure (texto) e ficha_ausente (lista de rótulos).")},
            {"role": "user", "content": json.dumps(
                {"pauta": pauta, "brief": brief,
                 "correcao_tentativa_anterior": list(correcao or [])}, ensure_ascii=False)}])
    if "response" not in chamada:
        raise ValueError("geração com provedor indisponível")
    response = chamada["response"]
    if getattr(response.choices[0], "finish_reason", None) == "length":
        raise ValueError("redação truncada")
    redacao = _parse_json_resposta(response.choices[0].message.content)
    if not isinstance(redacao, dict):
        raise ValueError("redação inválida")
    return redacao


# --- CLI ---------------------------------------------------------------------

def _main_cli(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Fase 2 — review gerado pelo motor. Nunca escreve no WordPress.")
    ap.add_argument("--pauta", type=Path, required=True,
                    help="pauta autoral estruturada (JSON, PRODUCT_DATA, genero review)")
    ap.add_argument("--redacao", type=Path,
                    help="JSON com lede, criterios, pros, contras, nota, veredito, faq")
    ap.add_argument("--gerar-redacao", action="store_true",
                    help="gera a prosa pelo provedor autorizado a partir da pauta (alternativa a --redacao)")
    ap.add_argument("--brief", type=Path,
                    help="briefing editorial (JSON); usa o da pauta quando ausente")
    ap.add_argument("--output-dir", type=Path, required=True,
                    help="diretorio de saida (review, pacote, proveniencia)")
    ap.add_argument("--origem-redacao", default="manual_demo",
                    choices=sorted(ORIGENS_REDACAO),
                    help="provedor (texto de LLM) ou manual_demo (demonstracao declarada)")
    args = ap.parse_args(argv)
    if bool(args.redacao) == bool(args.gerar_redacao):
        ap.error("informe --redacao OU --gerar-redacao")

    try:
        pauta = json.loads(args.pauta.read_text(encoding="utf-8"))
        if args.gerar_redacao:
            redacao = gerar_redacao_com_provedor(pauta)
            origem = "provedor"
        else:
            redacao = json.loads(args.redacao.read_text(encoding="utf-8"))
            origem = args.origem_redacao
        brief = json.loads(args.brief.read_text(encoding="utf-8")) \
            if args.brief else None
    except (OSError, ValueError) as exc:
        print(json.dumps({"acao": "bloqueado", "motivo": "entrada_invalida",
                          "erros": [str(exc)[:500]]}, ensure_ascii=False))
        return 2

    resultado = gerar_review(
        pauta, redacao, brief=brief, origem_redacao=origem,
        output_dir=args.output_dir)
    # Uma segunda tentativa com o erro devolvido ao provedor, nunca aprovando
    # o texto por conta própria: ele continua passando pelo contrato.
    if (args.gerar_redacao and resultado.get("acao") == "bloqueado"
            and resultado.get("motivo") == "review_invalido"):
        try:
            correcao = gerar_redacao_com_provedor(pauta, correcao=resultado.get("erros"))
        except (ValueError, TypeError):
            correcao = None
        if correcao is not None:
            resultado = gerar_review(
                pauta, correcao, brief=brief, origem_redacao=origem,
                output_dir=args.output_dir)
    # O texto integral vai para o arquivo, não para a saída padrão.
    saida = {k: v for k, v in resultado.items() if k not in ("texto", "texto_ficha")}
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0 if resultado.get("acao") in ("review_gerado", "abaixo_do_piso") else 1


if __name__ == "__main__":
    sys.exit(_main_cli())
