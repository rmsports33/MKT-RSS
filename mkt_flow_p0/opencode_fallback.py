"""Fallback de IA via OpenCode server local (opt-in, fail-closed).

Motivo (04/12/2026): a cota diaria (TPD) da Groq gratuita esgota e para o fluxo
editorial. O OpenCode server local expoe POST /api/experimental/generate/text
com provedores de cota separada (ex.: nvidia). Este modulo e o transporte
minimo desse fallback, ativado apenas com CONEXO_OPENCODE_FALLBACK=1.

Regras herdadas do provider_budget:
- nunca registra corpo de resposta, prompt ou segredo;
- falha de provedor preserva o insumo e vira pendencia, nunca PASS;
- erro sanitizado, sem corpo do provedor.

O CLI `opencode api` cuida de descoberta do server e autenticacao; usamos
subprocess com lista de argumentos para o quoting correto no Windows.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from types import SimpleNamespace

logger = logging.getLogger("mkt_flow_p0.opencode_fallback")

ENDPOINT = "experimental.generate.text"
# Padrao testado em 09/12/2026: responde JSON estruturado e esta no catalogo
# do servidor local. O antigo padrao (nemotron-3.5-super-vl) foi descontinuado
# no servidor (ModelNotFoundError); modelos somem com frequencia, por isso a
# cascata tem 20+ candidatos estaticos e a descoberta dinamica abaixo.
MODELO_PADRAO = "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
# Cascata estatica (ordem de preferencia): bons primeiros; ModelNotFoundError
# (descontinuado) ou erro intermitente avancam para o proximo automaticamente.
MODELOS_ALTERNATIVOS = (
    "nvidia/z-ai/glm-5.3-flash",
    "nvidia/minimaxai/minimax-m3.1-flash",
    "nvidia/mistralai/mistral-large-4-1t-a52b",
    "nvidia/moonshotai/kimi-k3.1-pro",
    "nvidia/poolside/laguna-xs-2.1",
    "nvidia/stepfun-ai/step-5-preview",
    "nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
    "nvidia/nvidia/nemotron-3-ultra-550b-a55b",
    "openrouter/nvidia/nemotron-3-super-120b-a12b",
    "nvidia/deepseek-ai/deepseek-v4.1-flash",
    "openrouter/z-ai/glm-5.3:free",
    "openrouter/nvidia/nemotron-3.5-super-vl:free",
    "openrouter/google/gemma-4-31b-it:free",
    "openrouter/google/gemma-4-26b-a4b-it:free",
    "openrouter/prime-intellect/intellect-4:free",
    "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free",
    "openrouter/nvidia/nemotron-3.5-lightning:free",
    "openrouter/recursive/flint-v1.1:free",
    "groq/qwen/qwen3.8-27b",
)
TIMEOUT_PADRAO = 180

# Descoberta automatica de modelos novos no catalogo do servidor local:
# provedores de cota separada da Groq (nvidia/openrouter gratuitos, ollama
# local). Modelos descontinuados somem da lista; os novos entram sozinhos.
_PROVEDORES_DESCOBERTA = ("nvidia", "openrouter", "ollama")
_TERMOS_EXCLUIDOS = ("safety", "guard", "translate", "calibration",
                      "paligemma", "ising", "riva", "embedding", "transcription")
_DESC_Cache = {"ts": 0.0, "refs": []}
_DESC_TTL_SEGUNDOS = 600
# Teto de descobertos na cascata: o catalogo tem centenas de modelos; sem
# teto, uma falha persistente tentaria cada um com timeout longo.
_MAX_DESCOBERTOS = 40


def _descobrir_modelos_livres(timeout: int = 30) -> list:
    """Lista modelos livres atuais via `opencode models` (cache de 10 min).

    So roda com o fallback ativo, para nao custar subprocesso em testes nem
    em fluxos que nao usam o fallback. Falha de descoberta retorna [] e a
    cascata estatica continua valendo.
    """
    if not fallback_ativo():
        return []
    agora = time.monotonic()
    if _DESC_Cache["refs"] and agora - _DESC_Cache["ts"] < _DESC_TTL_SEGUNDOS:
        return list(_DESC_Cache["refs"])
    refs = []
    try:
        proc = subprocess.run(["opencode", "models"], capture_output=True, text=True,
                              timeout=max(10, int(timeout or 30)),
                              encoding="utf-8", errors="replace")
        if proc.returncode == 0 and proc.stdout:
            for linha in proc.stdout.splitlines():
                ref = linha.strip().split()[0] if linha.strip() else ""
                if "/" not in ref:
                    continue
                provedor = ref.split("/", 1)[0].lower()
                if provedor not in _PROVEDORES_DESCOBERTA:
                    continue
                if any(termo in ref.lower() for termo in _TERMOS_EXCLUIDOS):
                    continue
                refs.append(ref)
    except Exception:
        refs = []
    _DESC_Cache["ts"] = agora
    _DESC_Cache["refs"] = refs
    return list(refs)

_VALORES_LIGADOS = frozenset({"1", "true", "yes", "on"})


def fallback_ativo() -> bool:
    """True apenas com ativacao explicita por variavel de ambiente."""
    return os.getenv("CONEXO_OPENCODE_FALLBACK", "").strip().lower() in _VALORES_LIGADOS


def modelos_candidatos() -> list[tuple[str, str]]:
    """Cascata (providerID, modelID): preferido do env, estaticos, descobertos.

    >=20 candidatos estaticos garantem profundidade mesmo sem descoberta; a
    descoberta automatica acrescenta modelos novos do catalogo ao final.
    Descontinuados sao pulados em tempo de chamada (ModelNotFoundError).
    """
    refs = []
    preferido = (os.getenv("OPENCODE_FALLBACK_MODEL", "") or MODELO_PADRAO).strip()
    if "/" not in preferido:
        preferido = MODELO_PADRAO
    refs.append(preferido)
    refs.extend(MODELOS_ALTERNATIVOS)
    refs.extend(_descobrir_modelos_livres()[:_MAX_DESCOBERTOS])
    vistos, saida = set(), []
    for ref in refs:
        provider_id, model_id = ref.split("/", 1)
        if ref in vistos:
            continue
        vistos.add(ref)
        saida.append((provider_id, model_id))
    return saida


def modelo_fallback() -> tuple[str, str]:
    """Primeiro (providerID, modelID) da lista de candidatos."""
    return modelos_candidatos()[0]


def _montar_prompt(messages) -> str:
    """Concatena messages chat em um prompt de texto unico, sem inventar regras."""
    partes = []
    for m in messages or []:
        papel = (m.get("role") or "").strip() if isinstance(m, dict) else ""
        conteudo = (m.get("content") or "").strip() if isinstance(m, dict) else ""
        if not conteudo:
            continue
        partes.append(f"### {papel or 'user'}\n{conteudo}")
    return "\n\n".join(partes)


class _RespostaShim:
    """Compativel com o consumo existente: response.choices[0].message.content."""

    def __init__(self, texto: str, prompt_tokens: int, completion_tokens: int):
        self.choices = [SimpleNamespace(
            message=SimpleNamespace(content=texto),
            finish_reason="stop")]
        self.usage = SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens)


def _tentar_modelo(provider_id, model_id, prompt, timeout):
    """Uma tentativa. {"ok": texto} | {"modelo_ausente": True} | {"erro", "error_code"}.

    Loga apenas a tag estruturada do erro (enum do servidor), nunca o corpo,
    prompt ou segredo.
    """
    body = json.dumps({
        "prompt": prompt,
        "model": {"providerID": provider_id, "id": model_id},
    }, ensure_ascii=False)
    cmd = ["opencode", "api", ENDPOINT, "--data", body]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=max(30, int(timeout or TIMEOUT_PADRAO)),
                              encoding="utf-8", errors="replace")
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return {"erro": "Fallback OpenCode indisponivel (execucao).",
                "error_code": "PROVIDER_TIMEOUT"}
    saida = (proc.stdout or "").strip()
    if proc.returncode != 0 or not saida:
        _tag = ""
        try:
            bruto = saida or (proc.stderr or "")
            ini, fim = bruto.find("{"), bruto.rfind("}")
            if 0 <= ini < fim:
                _tag = str(json.loads(bruto[ini:fim + 1]).get("_tag", ""))
        except (ValueError, AttributeError):
            _tag = ""
        logger.warning("Fallback CLI falhou: rc=%s tag=%s", proc.returncode, _tag)
        if os.getenv("CONEXO_DEBUG_FALLBACK") == "1":
            logger.warning("Fallback CLI stdout[0:500]: %r", saida[:500])
            logger.warning("Fallback CLI stderr[0:500]: %r", (proc.stderr or "")[:500])
        if _tag == "ModelNotFoundError":
            return {"modelo_ausente": True}
        return {"erro": "Fallback OpenCode falhou (execucao do CLI).",
                "error_code": "PROVIDER_EXCEPTION"}
    try:
        dados = json.loads(saida)
    except (ValueError, TypeError):
        logger.warning("Fallback CLI: resposta nao-JSON.")
        if os.getenv("CONEXO_DEBUG_FALLBACK") == "1":
            logger.warning("Fallback CLI saida[0:500]: %r", saida[:500])
        return {"erro": "Fallback OpenCode: resposta invalida do CLI.",
                "error_code": "RESPONSE_INVALID_JSON"}
    texto = ((dados.get("data") or {}).get("text") or "")
    if not texto.strip():
        return {"erro": "Fallback OpenCode: resposta vazia do modelo.",
                "error_code": "RESPONSE_INVALID_JSON"}
    return {"ok": texto, "model": f"{provider_id}/{model_id}"}


def chamar_via_opencode(*, messages, max_tokens=0, timeout=TIMEOUT_PADRAO,
                        modelo=None, budget=None, deadline=None):
    """Geracao via OpenCode server com cascata de modelos.

    Catalogos mudam (ModelNotFoundError) e o servico local pode falhar de
    forma intermitente (timeout/exception): ambos avancam para o proximo
    candidato. O erro original da Groq e preservado pelo chamador quando
    toda a cascata falha. Tokens do fallback NAO entram no budget local: a
    janela TPM protege a quota da Groq, e o gasto aqui e de outro provedor.

    `deadline` (time.monotonic) limita o tempo TOTAL da cascata; sem ele o
    comportamento antigo (um timeout por candidato) e preservado.
    """
    prompt = _montar_prompt(messages)
    if not prompt.strip():
        return {"erro": "Fallback OpenCode: mensagens vazias.", "error_code": "PROVIDER_REQUEST"}
    candidatos = [tuple(modelo)] if modelo else modelos_candidatos()
    timeout_base = max(30, int(timeout or TIMEOUT_PADRAO))
    ultimo = None
    for provider_id, model_id in candidatos:
        restante = timeout_base
        if deadline is not None:
            restante = int(deadline - time.monotonic())
            if restante <= 0:
                ultimo = {"erro": "Fallback OpenCode: tempo total esgotado.",
                          "error_code": "PROVIDER_TIMEOUT"}
                break
        resultado = _tentar_modelo(provider_id, model_id, prompt,
                                   min(timeout_base, restante))
        if resultado.get("modelo_ausente"):
            logger.warning("Fallback: modelo ausente no catalogo (%s); proximo candidato.",
                           model_id)
            ultimo = {"erro": "Fallback OpenCode: modelos indisponiveis no catalogo.",
                      "error_code": "PROVIDER_REQUEST"}
            continue
        if "ok" in resultado:
            texto = resultado["ok"]
            return {"response": _RespostaShim(texto, max(1, len(prompt) // 4),
                                              max(1, len(texto) // 4)),
                    "model": resultado.get("model")}
        logger.warning("Fallback candidato falhou (%s/%s): %s", provider_id,
                       model_id, resultado.get("error_code", "desconhecido"))
        ultimo = resultado
        # Falha intermitente: avanca para o proximo candidato.
    return ultimo or {"erro": "Fallback OpenCode falhou.",
                      "error_code": "PROVIDER_EXCEPTION"}
