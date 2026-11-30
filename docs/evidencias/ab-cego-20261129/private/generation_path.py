"""Caminho privado de geração com base control — sem dependência de reescrever_materia.

O executor é injetado. Em teste local ele é uma função determinística que NÃO é
artigo nem chama provedor. Em A3, um produtor independente fornecerá o executor real.
"""
import hashlib
import json

from private.wrapper_ab import PARAMETROS, construir_mensagens_base_control


def _canon(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def gerar_rascunho_base(titulo, texto, fonte, brief, *, executor, run_id, contexto=None):
    """Gera o rascunho-base comum a A e B e devolve registro sem texto integral."""
    mensagens = construir_mensagens_base_control(
        titulo, texto, fonte, brief, contexto=contexto)
    params = dict(PARAMETROS)
    chamada = {
        "modelo": params["modelo"],
        "mensagens": mensagens["messages"],
        "temperatura": params["temperatura"],
        "max_tokens": params["max_tokens"],
        "timeout": params["timeout_s"],
        "voice_variant": params["voice_variant"],
        "run_id": run_id,
    }
    rascunho = executor(chamada)
    if not isinstance(rascunho, str) or len(rascunho.strip()) < 50:
        raise ValueError("executor não devolveu rascunho válido")
    registro = {
        "schema": "conexo-ab-geracao-control/1",
        "run_id": run_id,
        "modelo": chamada["modelo"],
        "temperatura": chamada["temperatura"],
        "max_tokens": chamada["max_tokens"],
        "timeout_s": chamada["timeout"],
        "voice_variant": chamada["voice_variant"],
        "prompt_sha256": mensagens["prompt_sha256"],
        "parametros_sha256": _sha(_canon(params)),
        "rascunho_sha256": _sha(rascunho),
        "provedor_real": False,
        "artigo_publicavel": False,
    }
    return registro, rascunho
