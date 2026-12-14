"""Shared editorial prompt contract for every article genre.

Pure preparation step: no network, no factual certification, no approval.
Call immediately before the actual model request. Never infer missing facts.
"""
import hashlib
import re
import unicodedata
from pathlib import Path

from mkt_flow_p0.editorial_substance import normalize_brief, writing_instruction

MODELO_DOC = Path(__file__).resolve().parents[1] / "docs" / "MODELO_ARTIGOS_CONEXOTECH_V1.md"
_GENEROS_DOC = {
    "review": "Review (produto)",
    "noticia": "Notícia",
    "analise": "Análise",
    "guia": "Guia",
    "comparativo": "Comparativo",
    "nota_breve": "Nota breve",
}

REGRAS_PERMANENTES = (
    "Regras permanentes ConexoTech: "
    "1) Nunca cite nome proprio de vendedor ou de loja vendedora de marketplace; "
    "refira-se genericamente a vendedor ou omita a referencia. "
    "2) Todo artigo com produto/oferta leva pelo menos 1 link de afiliado, em retangulo "
    "(bloco com borda) com a imagem do produto ao lado do link dentro de retangulo "
    "clicavel (botao); nunca link solto em lista de bullets. "
    "3) O disclosure de afiliado vai no meio ou no fim do artigo, junto da caixa de "
    "oferta — NUNCA ao lado do preco; o preco aparece limpo, com fonte e data. "
    "4) O titulo nunca menciona metodologia empregada (nada de 'analise documental', "
    "'ficha oficial' ou 'nao testado' no titulo); a frase de metodo, quando houver, "
    "fica so no corpo. "
    "5) Imagens: priorize foto propria ou banco licenciado; para foto de produto, use a "
    "imagem oficial do fabricante com legenda padrao 'Imagem: <Fabricante>/Divulgacao'; "
    "nunca foto de vendedor/marketplace, de concorrente ou extraida de RSS sem origem conhecida."
)

_ANATOMIA = (
    "Anatomia comum: titulo honesto sem metodologia; abertura com problema/tensao concreta; "
    "metodo declarado so no corpo; evidencia por afirmacao (fonte+data+contexto); preco "
    "datado ou 'preco nao divulgado'; distinguir documento oficial, opiniao de terceiro "
    "('medido por [canal]'), inferencia e teste proprio comprovado; pros/contras reais "
    "derivados das fontes; fechamento funcional (veredito proporcional ou proximo fato "
    "verificavel); ate 3 links internos relevantes; imagens com direito, credito e alt."
)


def _sem_acento(valor: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(valor))
                   if unicodedata.category(c) != "Mn").casefold()


def modelo_sha256() -> str:
    """Hash do documento-modelo (muda quando o modelo muda: rastro auditavel)."""
    try:
        return hashlib.sha256(MODELO_DOC.read_bytes()).hexdigest()
    except OSError:
        return ""


def bloco_modelo_genero(genre: str) -> str:
    """Bloco compacto do modelo do genero, extraido do documento vigente.

    Le o documento a cada chamada (arquivo pequeno): mudanca no documento
    muda o prompt na proxima geracao, sem reiniciar o processo. Sem o
    documento, devolve a anatomia comum minima.
    """
    rotulo = _GENEROS_DOC.get(genre) or _GENEROS_DOC.get(str(genre or "").casefold())
    secao = ""
    try:
        texto = MODELO_DOC.read_text(encoding="utf-8")
    except OSError:
        texto = ""
    if rotulo and texto:
        padrao = re.compile(
            r"^###[^\n]*" + re.escape(rotulo) + r"[^\n]*\n(.*?)(?=^### |^## |\Z)",
            re.M | re.S)
        m = padrao.search(texto)
        if m:
            secao = re.sub(r"\s+", " ", m.group(1)).strip()
    sha = modelo_sha256()
    return ("Modelo ConexoTech v1" + (f" (sha256:{sha[:12]})" if sha else "") + ": "
            + _ANATOMIA + ((" Perfil do genero: " + secao) if secao else ""))


def prepare_editorial_prompt(system_prompt, brief, *, genre, voice_variant="mda"):
    """Fail closed for missing/invalid briefing or mismatched genre."""
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError("prompt base editorial ausente")
    normalized = normalize_brief(brief)
    if normalized["genre"] != genre:
        raise ValueError("gênero do briefing diverge do artigo")
    return (system_prompt + "\n" + writing_instruction(normalized, voice_variant=voice_variant)
            + "\n" + bloco_modelo_genero(genre) + "\n" + REGRAS_PERMANENTES)


def prepare_editorial_request(system_prompt, user_payload, brief, *, genre,
                              voice_variant="mda"):
    """Build a model request without changing verified source inputs."""
    return {
        "system": prepare_editorial_prompt(
            system_prompt, brief, genre=genre, voice_variant=voice_variant),
        "payload": user_payload,
        "genre": genre,
        "brief": normalize_brief(brief),
    }
