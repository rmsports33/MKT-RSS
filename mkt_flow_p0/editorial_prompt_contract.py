"""Shared editorial prompt contract for every article genre.

Pure preparation step: no network, no factual certification, no approval.
Call immediately before the actual model request. Never infer missing facts.
"""
from mkt_flow_p0.editorial_substance import normalize_brief, writing_instruction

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


def prepare_editorial_prompt(system_prompt, brief, *, genre, voice_variant="mda"):
    """Fail closed for missing/invalid briefing or mismatched genre."""
    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError("prompt base editorial ausente")
    normalized = normalize_brief(brief)
    if normalized["genre"] != genre:
        raise ValueError("gênero do briefing diverge do artigo")
    return (system_prompt + "\n" + writing_instruction(normalized, voice_variant=voice_variant)
            + "\n" + REGRAS_PERMANENTES)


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
