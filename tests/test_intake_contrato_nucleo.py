"""Contrato intake -> nucleo pinado por hash (PR2 do incidente 22-23/12/2026).

No post #10027 o gate canonico bloqueou com uma lista de ERROS estruturais
("schema_version invalida; hash da versão divergente; payload.title exige
texto; ...") -- sintoma de que a tentativa canonica avaliou o pacote legado
de fallback do stage_rss_draft, e nao o pacote editorial-workflow/2 montado
pelo intake. Este contrato fixa a fronteira:

1. (sempre) O pacote montado pelo intake tem TODA a estrutura que o
   validador do nucleo exige como erro -- campos de texto, diretivas com
   hash, sources/claims/gaps/reviews com a forma certa, stage valido.
2. (com nucleo pinado disponivel) Rodando o validador real do checkout que
   confere com editorial_core.lock.json: errors == []. Pendencias honestas
   do processo humano aparecem SOMENTE como blockers, nunca como erros de
   schema. Se isso quebrar, o fluxo unico volta a empurrar tudo para o
   bypass -- exatamente o padrao do incidente.
"""
import hashlib
import json
import os
from pathlib import Path

import pytest

from mkt_flow_p0 import intake_wordpress as iw
from mkt_flow_p0.intake_contract import validate_intake
from mkt_flow_p0.intake_generation import load_package
from mkt_flow_p0.pacote_canonico_rss import diagnosticar_pacote, montar_pacote_canonico

ROOT = Path(__file__).resolve().parents[1]
PKG_CAMERA = ROOT / "pautas" / "inbox" / "evergreen-camera-v5.intake.json"
DRAFT_CAMERA = ROOT / "intake-pipeline-out" / "evergreen-camera-50mp-2026-12-22-v5.md"
LOCK = ROOT / "mkt_flow_p0" / "editorial_core.lock.json"

# Campos de texto obrigatorios no payload (espelho dos erros do validador).
CAMPOS_TEXTO = ("article_id", "title", "content", "author", "genre",
                "durability", "audience", "question", "contribution",
                "brazil_context", "disclosure")
DIRETRIZES_CANONICAS = {"AGENTS.md", "docs/EDITORIAL_DNA_V1.md",
                        "docs/EDITORIAL_WORKFLOW.md"}
STAGES = {"research", "draft", "review", "ready", "presentation"}


def _core_fake(base):
    base.mkdir(parents=True, exist_ok=True)
    (base / "docs").mkdir(exist_ok=True)
    (base / "AGENTS.md").write_text("diretriz", encoding="utf-8")
    (base / "docs" / "EDITORIAL_DNA_V1.md").write_text("dna", encoding="utf-8")
    (base / "docs" / "EDITORIAL_WORKFLOW.md").write_text("workflow", encoding="utf-8")
    return base


def _montar(tmp_path, pkg, markdown):
    core = _core_fake(tmp_path / "core")
    titulo = iw._titulo(markdown)
    html = iw.markdown_para_html(markdown)
    pacote = iw.pacote_canonico_intake(
        pkg=pkg, markdown=markdown, html=html, titulo=titulo,
        slug="slug-de-teste", core_root=str(core), midias={})
    return pacote


def test_pacote_intake_tem_estrutura_exigida_pelo_nucleo(tmp_path):
    pkg = load_package(str(PKG_CAMERA))
    validate_intake(pkg)
    markdown = DRAFT_CAMERA.read_text(encoding="utf-8")
    pacote = _montar(tmp_path, pkg, markdown)

    assert pacote["schema_version"] == "editorial-workflow/2"
    digest = hashlib.sha256(json.dumps(
        pacote["payload"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    assert pacote["version_sha256"] == digest
    assert pacote["stage"] in STAGES

    payload = pacote["payload"]
    for campo in CAMPOS_TEXTO:
        assert isinstance(payload.get(campo), str) and payload[campo].strip(), \
            f"payload.{campo} deve ser texto nao vazio"
    assert payload["durability"] in ("news", "evergreen")

    directives = payload["directives"]
    assert isinstance(directives, list) and directives
    assert DIRETRIZES_CANONICAS <= {d["path"] for d in directives}
    for d in directives:
        assert len(d["sha256"]) == 64

    sources = payload["sources"]
    assert isinstance(sources, list) and sources
    ids = set()
    for s in sources:
        assert s["id"] and s["id"] not in ids
        ids.add(s["id"])
        for campo in ("publisher", "checked_at", "kind"):
            assert isinstance(s.get(campo), str) and s[campo].strip()
        assert s["url"].startswith("https://")

    claims = payload["claims"]
    assert isinstance(claims, list) and claims
    for c in claims:
        assert c["id"] and c["statement"].strip()
        assert isinstance(c["source_ids"], list) and c["source_ids"]
        assert all(ref in ids for ref in c["source_ids"])
        assert c["status"] in ("PASS", "FAIL", "UNKNOWN")
        assert type(c["essential"]) is bool

    assert isinstance(payload["gaps"], list)
    assert all(isinstance(g, str) for g in payload["gaps"])
    assert isinstance(pacote["reviews"], list)


def _localizar_nucleo_pinado():
    """Core cujo checkout confere com editorial_core.lock.json, ou None."""
    if not LOCK.is_file():
        return None
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    candidatos = []
    env = os.getenv("CONEXO_CORE", "")
    if env:
        candidatos.append(Path(env))
    temp = Path(os.getenv("TEMP", r"C:\Windows\Temp")) / "opencode"
    if temp.is_dir():
        candidatos.extend(sorted(temp.glob("conexo-core-*"), reverse=True))
        candidatos.extend(sorted(temp.glob("conexo-os-core-*"), reverse=True))
    for raiz in candidatos:
        if not raiz.is_dir():
            continue
        ok = True
        for nome, esperado in lock["files"].items():
            caminho = raiz / nome
            if not caminho.is_file():
                ok = False
                break
            if hashlib.sha256(caminho.read_bytes()).hexdigest() != esperado:
                ok = False
                break
        if ok and (raiz / "scripts" / "editorial_write.py").is_file():
            return raiz
    return None


NUCLEO = _localizar_nucleo_pinado()


@pytest.mark.skipif(NUCLEO is None,
                    reason="nucleo pinado por hash nao disponivel nesta maquina")
def test_validador_real_so_da_blockers_honestos_ao_pacote_intake(tmp_path):
    pkg = load_package(str(PKG_CAMERA))
    validate_intake(pkg)
    markdown = DRAFT_CAMERA.read_text(encoding="utf-8")
    # Monta E valida contra o MESMO core_root: as diretivas no payload sao
    # hasheadas do core usado na montagem; validar contra outro core daria
    # "diretriz ausente ou alterada" (por desenho do pin por hash).
    titulo = iw._titulo(markdown)
    html = iw.markdown_para_html(markdown)
    pacote = iw.pacote_canonico_intake(
        pkg=pkg, markdown=markdown, html=html, titulo=titulo,
        slug="slug-de-teste", core_root=str(NUCLEO), midias={})
    diagnostico = diagnosticar_pacote(pacote, str(NUCLEO))

    # Estrutural: NUNCA pode haver erros de schema (sintoma do incidente
    # #10027 foi lista de erros estruturais no gate canonico).
    assert diagnostico["errors"] == [], \
        "erros estruturais no pacote intake: " + "; ".join(diagnostico["errors"])

    # Pendencias honestas do processo humano/conteudo so como blockers.
    padroes_estruturais = ("schema_version", "exige texto", "deve ser lista",
                           "stage invalido", "stage inválido", "diretrizes",
                           "hash da versão", "hash da versao")
    for b in diagnostico["blockers"]:
        assert not any(p in b for p in padroes_estruturais), \
            "blocker com cara de erro estrutural: " + b

    # O pacote intake honesto DEVE carregar pendencias reais (claims a
    # conferir, processo, imagens sem visual check). Se algum dia vier zero,
    # ou o contrato mudou ou alguien esta fabricando registro -- investigar.
    assert diagnostico["blockers"], \
        "pacote intake sem nenhum blocker: contrato mudou ou alguém está fabricando registro"


@pytest.mark.skipif(NUCLEO is None,
                    reason="nucleo pinado por hash nao disponivel nesta maquina")
def test_auditoria_nao_entra_como_revisao_separada_falsa(tmp_path):
    """O relatorio pre-Gate do intake nao e a revisao separada de 10
    criterios do nucleo: anexa-lo em reviews[] virava PASS generico
    disfarçado (o proprio nucleo rejeita: 'PASS generico nao basta')."""
    pkg = load_package(str(PKG_CAMERA))
    validate_intake(pkg)
    markdown = DRAFT_CAMERA.read_text(encoding="utf-8")
    core = _core_fake(tmp_path / "core")
    titulo = iw._titulo(markdown)
    html = iw.markdown_para_html(markdown)
    pacote = iw.pacote_canonico_intake(
        pkg=pkg, markdown=markdown, html=html, titulo=titulo,
        slug="slug-de-teste", core_root=str(core), midias={})
    assert pacote["reviews"] == []
    steps = pacote["payload"]["process_steps"]
    assert steps["review"]["status"] == "PENDING"