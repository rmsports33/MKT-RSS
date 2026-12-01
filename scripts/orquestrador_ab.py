#!/usr/bin/env python3
"""Orquestrador do teste A/B cego — apenas Groq, 8 artigos por produtor.

Salva progresso a cada artigo/avaliacao, pausa 60s entre chamadas e mantem
o mapa de custodia separado do pacote cego. Nao revela o mapa sem --revelar.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
AB_DIR = BASE / "docs" / "evidencias" / "ab-cego-20261129"
BRIEFINGS_DIR = AB_DIR / "briefings"
BRIEFINGS_FALLBACK = AB_DIR / "02_BRIEFINGS_CONGELADOS"
RESULTADOS_DIR = AB_DIR / "resultados"
RUBRICA = AB_DIR / "RUBRICA_AVALIACAO.md"
DNA = AB_DIR / "06_DNA_EDITORIAL_CONEXOTECH.md"
ARTIGOS_PARCIAIS = RESULTADOS_DIR / "artigos_parciais.json"
NOTAS_PARCIAIS = RESULTADOS_DIR / "notas_parciais.json"
PACOTE_CEGO = RESULTADOS_DIR / "pacote_cego.json"
MAPA_CUSTODIA = RESULTADOS_DIR / "mapa_custodia.json"
HASHES = RESULTADOS_DIR / "hashes_artigos.json"
RELATORIO = RESULTADOS_DIR / "RELATORIO_CEGO.md"

NUM_ARTIGOS_POR_PRODUTOR = 8
PAUSA_SEGUNDOS = 60

API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODELO_A = "openai/gpt-oss-120b"
MODELO_B = "qwen/qwen3.8-27b"
MODELO_JUIZ = "openai/gpt-oss-20b"

PRODUTOR_A = "produtor-a"
PRODUTOR_B = "produtor-b"
JUIZ_1 = "juiz-1"


def carregar_env() -> dict[str, str]:
    """Le .env sem imprimir valores."""
    caminho = BASE / ".env"
    if not caminho.exists():
        raise SystemExit(f".env ausente: {caminho}")
    dados: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        dados[chave.strip()] = valor.strip().strip('"').strip("'")
    return dados


def postar_chat(modelo: str, mensagens: list[dict], *, temperatura: float, max_completion_tokens: int | None = None) -> str:
    """Chama a API do Groq. Teto opcional de saida apenas quando informado."""
    chave = carregar_env().get("GROQ_API_KEY")
    if not chave:
        raise SystemExit("GROQ_API_KEY ausente no .env")
    corpo = {
        "model": modelo,
        "messages": mensagens,
        "temperature": temperatura,
    }
    if max_completion_tokens is not None:
        corpo["max_completion_tokens"] = max_completion_tokens
    requisicao = urllib.request.Request(
        API_URL,
        data=json.dumps(corpo).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json",
            "User-Agent": "ConexoOS/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(requisicao, timeout=300) as resposta:
        dados = json.loads(resposta.read().decode("utf-8"))
    return dados["choices"][0]["message"]["content"]


def pasta_briefings() -> Path:
    if BRIEFINGS_DIR.is_dir():
        return BRIEFINGS_DIR
    if BRIEFINGS_FALLBACK.is_dir():
        return BRIEFINGS_FALLBACK
    raise SystemExit(f"Pasta de briefings ausente: {BRIEFINGS_DIR} (ou {BRIEFINGS_FALLBACK})")


def carregar_briefings() -> list[dict]:
    """Usa somente os 8 primeiros briefings (PAUTA-01 a PAUTA-08)."""
    todos = sorted(pasta_briefings().glob("*.md"))
    selecionados = todos[:NUM_ARTIGOS_POR_PRODUTOR]
    if len(selecionados) < NUM_ARTIGOS_POR_PRODUTOR:
        raise SystemExit(f"Briefings insuficientes: {len(selecionados)}")
    return [
        {"id": caminho.stem, "texto": caminho.read_text(encoding="utf-8")}
        for caminho in selecionados
    ]


def gerar_artigo(agente: str, briefing: dict) -> str:
    modelos = {PRODUTOR_A: MODELO_A, PRODUTOR_B: MODELO_B}
    if agente not in modelos:
        raise SystemExit(f"Agente desconhecido: {agente}")
    instrucao = (
        "Produza o artigo completo em Markdown, seguindo o briefing e o DNA editorial. "
        "Nao comente sobre o processo, nao mencione que e um teste e nao tente identificar o outro produtor. "
        "Entregue apenas o texto do artigo, com qualidade priorizada e sem limite artificial de extensao."
    )
    dna = DNA.read_text(encoding="utf-8") if DNA.exists() else "(DNA editorial nao localizado)"
    mensagens = [
        {"role": "system", "content": instrucao},
        {"role": "user", "content": f"Briefing ({briefing['id']}):\n{briefing['texto']}\n\nDNA editorial:\n{dna}"},
    ]
    return postar_chat(modelos[agente], mensagens, temperatura=0.3, max_completion_tokens=900)


def extrair_json(texto: str) -> dict:
    limpo = texto.strip().strip("`")
    inicio, fim = limpo.find("{"), limpo.rfind("}")
    if inicio >= 0 and fim > inicio:
        try:
            return json.loads(limpo[inicio : fim + 1])
        except json.JSONDecodeError:
            pass
    return {"criterios": {}, "justificativas": {}, "nota_global": None, "resposta_bruta": texto}


def chamar_juiz(artigo: dict, rubrica_texto: str) -> dict:
    mensagens = [
        {
            "role": "system",
            "content": (
                "Voce e um avaliador cego. Nao tente inferir o produtor nem usar conhecimento externo. "
                "Responda somente com JSON: {\"criterios\": {nome: nota_1_a_5}, "
                "\"justificativas\": {nome: frase}, \"nota_global\": nota_1_a_10}."
            ),
        },
        {
            "role": "user",
            "content": f"Rubrica:\n{rubrica_texto}\n\nArtigo {artigo['codigo']}:\n{artigo['texto']}",
        },
    ]
    return extrair_json(postar_chat(MODELO_JUIZ, mensagens, temperatura=0.0))


def montar_pacote(artigos: list[dict], semente: int | None = None) -> tuple[list[dict], dict]:
    """Codifica AB2-xxx na ordem de geracao e embaralha apenas a ordem do pacote."""
    codigos = [f"AB2-{i:03d}" for i in range(1, len(artigos) + 1)]
    mapa: dict[str, dict] = {}
    itens: list[dict] = []
    for artigo, codigo in zip(artigos, codigos):
        mapa[codigo] = {"briefing_id": artigo["briefing_id"], "produtor": artigo["produtor"]}
        itens.append({"codigo": codigo, "texto": artigo["texto"]})
    random.Random(semente).shuffle(itens)
    return itens, mapa


def salvar_json(caminho: Path, dados: object) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def carregar_lista(caminho: Path) -> list:
    if not caminho.exists():
        return []
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return dados if isinstance(dados, list) else []


def emitir_relatorio(pacote: list[dict], notas: list[dict]) -> None:
    hashes = [
        {"codigo": item["codigo"], "sha256": hashlib.sha256(item["texto"].encode("utf-8")).hexdigest()}
        for item in pacote
    ]
    salvar_json(HASHES, hashes)

    por_codigo = {n.get("codigo"): n.get("notas", {}) for n in notas}
    valores = []
    for n in notas:
        valor = (n.get("notas") or {}).get("nota_global")
        if isinstance(valor, (int, float)):
            valores.append(float(valor))
    media = statistics.mean(valores) if valores else None
    mediana = statistics.median(valores) if valores else None

    linhas = [
        "# Relatório Cego — Teste A/B 2026-11-29",
        "",
        f"- Data/hora UTC da execução: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"- Artigos gerados: {len(pacote)}",
        f"- Avaliações registradas: {len(notas)}",
        f"- Média do painel (nota global): {media if media is not None else 'N/A'}",
        f"- Mediana do painel (nota global): {mediana if mediana is not None else 'N/A'}",
        "",
        "| Código | Nota global | Critérios |",
        "|---|---:|---|",
    ]
    for item in pacote:
        dados = por_codigo.get(item["codigo"], {})
        nota = dados.get("nota_global")
        criterios = dados.get("criterios", {})
        resumo = ", ".join(f"{k}:{v}" for k, v in criterios.items()) if isinstance(criterios, dict) else ""
        linhas.append(f"| {item['codigo']} | {nota if nota is not None else 'N/A'} | {resumo} |")
    linhas += [
        "",
        "## Hashes SHA-256 dos artigos",
        "",
        "| Código | SHA-256 |",
        "|---|---|",
    ]
    for h in hashes:
        linhas.append(f"| {h['codigo']} | {h['sha256']} |")
    linhas += [
        "",
        "Mapa de custódia separado em `mapa_custodia.json`; revelação requer autorização explícita do proprietário.",
        "",
        "Ressalva: o juiz `openai/gpt-oss-20b` compartilha família com o Produtor A; vitória de A é inconclusiva.",
        "",
    ]
    RESULTADOS_DIR.mkdir(parents=True, exist_ok=True)
    RELATORIO.write_text("\n".join(linhas), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Orquestrador cego do teste A/B (Groq, 8+8)")
    parser.add_argument("--dry-run", action="store_true", help="Apenas conta briefings e codigos; sem APIs")
    parser.add_argument("--revelar", action="store_true", help="Revela o mapa de custodia explicitamente")
    parser.add_argument("--retomar", action="store_true", help="Retoma a partir do progresso salvo")
    parser.add_argument("--semente", type=int, default=None, help="Semente do embaralhamento")
    args = parser.parse_args()

    if not RUBRICA.exists():
        raise SystemExit(f"Rubrica ausente: {RUBRICA}")

    briefings = carregar_briefings()
    total = len(briefings) * 2
    print(f"Briefings selecionados: {len(briefings)}")
    print(f"Codigos AB2 que serao gerados: {total}")
    if args.dry_run:
        print("Dry-run: nenhuma API foi chamada e nenhum arquivo foi escrito.")
        return 0

    artigos = carregar_lista(ARTIGOS_PARCIAIS) if args.retomar else []
    feitos = {item.get("chave") for item in artigos if isinstance(item, dict)}
    pendentes = []
    for briefing in briefings:
        for agente in (PRODUTOR_A, PRODUTOR_B):
            chave = f"{briefing['id']}|{agente}"
            if chave not in feitos:
                pendentes.append((briefing, agente, chave))

    for indice, (briefing, agente, chave) in enumerate(pendentes, start=1):
        try:
            texto = gerar_artigo(agente, briefing)
        except urllib.error.HTTPError as erro:
            corpo = erro.read().decode("utf-8", "replace")[:400].replace("\n", " ")
            print(f"FALHA {erro.code} na geracao ({indice}/{len(pendentes)}): {corpo}")
            print(f"Artigos salvos ate a falha: {len(artigos)}")
            return 1
        artigos.append({
            "chave": chave,
            "briefing_id": briefing["id"],
            "produtor": agente,
            "texto": texto,
        })
        salvar_json(ARTIGOS_PARCIAIS, artigos)
        print(f"Artigo salvo: {len(artigos)}/{total}")
        if indice < len(pendentes):
            time.sleep(PAUSA_SEGUNDOS)

    if len(artigos) < total:
        print(f"Geracao incompleta: {len(artigos)}/{total}")
        return 1

    pacote, mapa = montar_pacote(artigos, args.semente)
    salvar_json(PACOTE_CEGO, {"pacote": pacote})
    salvar_json(MAPA_CUSTODIA, mapa)

    notas = carregar_lista(NOTAS_PARCIAIS) if args.retomar else []
    avaliados = {item.get("codigo") for item in notas if isinstance(item, dict)}
    rubrica_texto = RUBRICA.read_text(encoding="utf-8")
    pendentes_juiz = [item for item in pacote if item["codigo"] not in avaliados]

    for indice, item in enumerate(pendentes_juiz, start=1):
        try:
            resultado = chamar_juiz(item, rubrica_texto)
        except urllib.error.HTTPError as erro:
            corpo = erro.read().decode("utf-8", "replace")[:400].replace("\n", " ")
            print(f"FALHA {erro.code} na avaliacao ({indice}/{len(pendentes_juiz)}): {corpo}")
            print(f"Avaliacoes salvas ate a falha: {len(notas)}")
            return 1
        notas.append({"codigo": item["codigo"], "juiz": JUIZ_1, "notas": resultado})
        salvar_json(NOTAS_PARCIAIS, notas)
        print(f"Avaliacao salva: {len(notas)}/{total}")
        if indice < len(pendentes_juiz):
            time.sleep(PAUSA_SEGUNDOS)

    salvar_json(RESULTADOS_DIR / "notas_juiz1.json", notas)
    emitir_relatorio(pacote, notas)

    if args.revelar:
        print(json.dumps(mapa, ensure_ascii=False, indent=2))
    else:
        print("Mapa de custodia salvo em arquivo separado e nao exibido.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
