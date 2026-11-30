"""Wrapper privado A/B — tratamento seletivo, sem provedor e sem artigos.

Braço A: revisão idêntica, com diagnostico=None.
Braço B: mesma revisão, acrescida do diagnóstico SEO/GEO/AEO.

Este módulo NÃO chama provedor, NÃO gera artigos e NÃO escreve em repositório,
WordPress ou Turso. Ele apenas constrói prompts e pedidos de revisão em memória.
"""
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(r"C:\Users\LIVE2PC\Documents\GitHub\MKT-RSS")
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from mkt_flow_p0.editorial_prompt_contract import prepare_editorial_prompt
from mkt_flow_p0.editorial_secondary_analysis import build_analysis_request
from mkt_flow_p0.rewriter import SYSTEM_PROMPT, montar_prompt
from mkt_flow_p0.revisor_qualidade_unico import diagnosticar_seo_geo_aeo

# Congelado para o experimento. Disponibilidade real do modelo deve ser
# confirmada no momento de A3, sem substituição silenciosa.
PARAMETROS = {
    "schema": "conexo-ab-parametros-congelados/1",
    "modelo": "llama-3.3-70b-versatile",
    "origem_modelo": "mkt_flow_p0.rewriter._modelo() / GROQ_MODEL",
    "temperatura": 0.0,
    "max_tokens": 3000,
    "timeout_s": 60,
    "semente": None,
    "voice_variant": "control",
    "rascunho_base": "um por pauta, compartilhado por A e B",
    "status": "CONGELADO_PARA_A3",
}


def construir_mensagens_base_control(titulo, texto, fonte, brief, contexto=None):
    """Monta as mensagens do rascunho-base com base control, sem MDA.

    Equivale ao par system/user de reescrever_materia, mas força
    voice_variant='control' nos dois lados. Nenhuma chamada externa.
    """
    system = prepare_editorial_prompt(
        SYSTEM_PROMPT, brief, genre=brief["genre"], voice_variant="control")
    user = montar_prompt(
        titulo, texto, fonte, editorial_brief=brief,
        contexto_complementar=contexto, voice_variant="control")
    if "LENTE EDITORIAL ADAPTATIVA" in system or "LENTE EDITORIAL ADAPTATIVA" in user:
        raise ValueError("base control contaminada com lente MDA")
    mensagens = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    sha = hashlib.sha256(json.dumps(
        mensagens, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return {"messages": mensagens, "prompt_sha256": sha, "voice_variant": "control"}


def _parecer_minimo():
    return {"schema": "conexo-article-quality/1",
            "veredito": "APTO_PARA_APROVACAO", "fingerprint": "0" * 64}


def revisao_a(artigo, dossie, paginas, *, run_id):
    """Braço A: revisão editorial com diagnostico=None."""
    return build_analysis_request(artigo, dossie, paginas, None)


def revisao_b(artigo, dossie, paginas, *, run_id, parecer=None):
    """Braço B: mesma revisão, acrescida do diagnóstico SEO/GEO/AEO."""
    diag = diagnosticar_seo_geo_aeo(
        parecer or _parecer_minimo(), artigo, dossie, paginas, run_id=run_id)
    return {"request": build_analysis_request(artigo, dossie, paginas, diag),
            "diagnostico": diag}


def _input_json(request):
    return json.loads(request["prompt"].split("INPUT_JSON:\n", 1)[1])


def verificar_delta_unico(a, b_request, b_diag):
    """Falha se A e B divergirem por qualquer coisa além do diagnóstico."""
    ja, jb = _input_json(a), _input_json(b_request)
    if "editorial_diagnostics" in ja:
        raise AssertionError("braço A recebeu diagnóstico")
    if jb.get("editorial_diagnostics") != b_diag:
        raise AssertionError("braço B não recebeu o diagnóstico calculado")
    ja_sem = {k: v for k, v in jb.items() if k != "editorial_diagnostics"}
    if ja_sem != ja:
        raise AssertionError("INPUT_JSON divergiu além do diagnóstico")
    instr_a = a["prompt"].split("\n\nINPUT_JSON:\n", 1)[0]
    instr_b = b_request["prompt"].split("\n\nINPUT_JSON:\n", 1)[0]
    if instr_a != instr_b:
        raise AssertionError("instrução da ASVE divergiu entre os braços")
    if a["editorial_diagnostics"] is not None:
        raise AssertionError("campo editorial_diagnostics do A não é None")
    if b_request["editorial_diagnostics"] != b_diag:
        raise AssertionError("campo editorial_diagnostics do B divergiu")
    chaves = set(a) | set(b_request)
    for k in chaves - {"prompt", "editorial_diagnostics"}:
        if a.get(k) != b_request.get(k):
            raise AssertionError(f"campo divergente: {k}")
    return {"delta_unico": "editorial_diagnostics", "passou": True}


def condicoes_revisao(artigo_sha256, dossie_sha256, run_id):
    """Registro das condições equivalentes de revisão."""
    return {
        "schema": "conexo-ab-condicoes-revisao/1",
        "run_id": run_id,
        "artigo_sha256": artigo_sha256,
        "dossie_sha256": dossie_sha256,
        "revisor": "Revisor Único + ASVE",
        "parecer_base": "idêntico nos dois braços",
        "paginas_publicadas": "idênticas nos dois braços",
        "diferenca_autorizada": "diagnóstico SEO/GEO/AEO somente no braço B",
        "decisao_publicacao": False,
    }
