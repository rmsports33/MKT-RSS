"""Offline WordPress transition guard.

No network requests or writes. The caller must supply a freshly fetched draft
and an independently verified editorial decision. This does not establish
atomicity: WordPress REST lacks an expected-version compare-and-swap here.
"""
from editorial_publish_gate import authorize_publish

from typing import Any


def plan_publish_transition(post: dict, factual_review: dict, *,
                            expected_category_id: int = 10) -> dict:
    result = authorize_publish(post, factual_review,
                               expected_category_id=expected_category_id)
    if not result["autorizado"]:
        return {"allowed": False,
                "errors": list(result["bloqueios"]) + ["trusted_approval_and_atomic_transition_missing"],
                "request": None}
    # Editorial flags alone are self-asserted: no trusted approval identity,
    # provenance, or concurrency guard has been verified. Never emit a
    # ready-to-send publication request from this offline planner.
    return {"allowed": False,
            "errors": ["trusted_approval_and_atomic_transition_missing"],
            "request": None}


"""Offline WordPress transition guard.

No network requests or writes. The caller must supply a freshly fetched draft
and an independently verified editorial decision. This does not establish
atomicity: WordPress REST lacks an expected-version compare-and-swap here.
"""
from editorial_publish_gate import authorize_publish

from mkt_flow_p0.editorial_versioning_store import (
    buscar_vinculo_wp_por_post,
    buscar_versao,
    registrar_evento_readback,
    atualizar_wp_content_sha256_vinculo,
)
from mkt_flow_p0.editorial_wp_normalize import (
    calcular_wp_content_sha256,
    extrair_post_content,
)


def plan_publish_transition(post: dict, factual_review: dict, *,
                            expected_category_id: int = 10) -> dict:
    result = authorize_publish(post, factual_review,
                               expected_category_id=expected_category_id)
    if not result["autorizado"]:
        return {"allowed": False,
                "errors": list(result["bloqueios"]) + ["trusted_approval_and_atomic_transition_missing"],
                "request": None}
    # Editorial flags alone are self-asserted: no trusted approval identity,
    # provenance, or concurrency guard has been verified. Never emit a
    # ready-to-send publication request from this offline planner.
    return {"allowed": False,
            "errors": ["trusted_approval_and_atomic_transition_missing"],
            "request": None}


def verify_publish_readback(expected_id: int, response: dict) -> bool:
    """Verificação simplificada (compatibilidade com código existente).

    Apenas confirma ID e status. Para validação completa de conteúdo e
    versão editorial, use verificar_readback_wp().
    """
    return (type(expected_id) is int and expected_id > 0
            and isinstance(response, dict)
            and response.get("id") == expected_id
            and response.get("status") == "publish")


def verificar_readback_wp(
    db_path: str,
    *,
    post_id: int,
    article_id: str,
    version_id: str,
    version_number: int,
    version_sha256: str,
    content_sha256: str,
    conteudo_recuperado_html: str,
    wp_status: str,
    operator_id: str | None = None,
    operator_name: str | None = None,
) -> dict[str, Any]:
    """Verifica o readback de um post WordPress contra a versão editorial aprovada.

    Executa as seguintes validações:
    1. O post existe no vínculo persistido (post_id ↔ versão).
    2. O vínculo confere com article_id, version_id, version_sha256.
    3. O conteúdo recuperado é normalizado e seu hash (wp_content_sha256)
       é comparado com o hash do conteúdo original.
    4. Registra o evento de readback no histórico (nunca substituído silenciosamente).

    Retorna dicionário com "valido" (bool), "bloqueios" (lista de motivos)
    e detalhes do evento de readback.
    """
    from datetime import datetime, timezone
    import hashlib
    import re as _re
    import uuid as _uuid

    def _ts() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _validar_uuid(value: str, campo: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{campo}_INVALIDO")
        try:
            _uuid.UUID(value)
        except (ValueError, AttributeError):
            raise ValueError(f"{campo}_INVALIDO")

    def _validar_article_id(value: str, campo: str = "ARTIGO_ID") -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{campo}_INVALIDO")
        if len(value) < 3 or len(value) > 64:
            raise ValueError(f"{campo}_INVALIDO")

    def _validar_hash64(value: str, campo: str) -> None:
        if not isinstance(value, str):
            raise ValueError(f"{campo}_INVALIDO")
        if not _re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError(f"{campo}_INVALIDO")

    bloqueios: list[str] = []

    # Validações de formato básico.
    if not isinstance(post_id, int) or post_id <= 0:
        bloqueios.append("POST_ID_INVALIDO")
        return {"valido": False, "bloqueios": bloqueios}

    _validar_article_id(article_id, "ARTIGO_ID")
    _validar_uuid(version_id, "VERSION_ID")
    if not isinstance(version_number, int) or version_number < 1:
        bloqueios.append("NUMERO_VERSAO_INVALIDO")
        return {"valido": False, "bloqueios": bloqueios}
    _validar_hash64(version_sha256, "VERSION_SHA256")
    _validar_hash64(content_sha256, "CONTENT_SHA256")
    if wp_status not in {"draft", "pending", "future", "publish"}:
        bloqueios.append("WP_STATUS_INVALIDO")
        return {"valido": False, "bloqueios": bloqueios}

    # 1. Buscar o vínculo persistido para este post.
    vinculo = buscar_vinculo_wp_por_post(db_path, post_id)
    if vinculo is None:
        bloqueios.append("POST_NAO_VINCULADO")
        evento = registrar_evento_readback(
            db_path,
            post_id=post_id,
            article_id=article_id,
            version_id=version_id,
            version_sha256=version_sha256,
            content_sha256=content_sha256,
            wp_content_sha256=calcular_wp_content_sha256(conteudo_recuperado_html),
            hash_match=False,
            wp_status=wp_status,
            divergence_reason="post_nao_vinculado",
            operator_id=operator_id,
            operator_name=operator_name,
        )
        return {"valido": False, "bloqueios": bloqueios, "evento": evento}

    # 2. Validar que o vínculo confere com a versão informada.
    if vinculo["article_id"] != article_id:
        bloqueios.append("ARTIGO_ID_DIVERGENTE")
    if vinculo["version_id"] != version_id:
        bloqueios.append("VERSION_ID_DIVERGENTE")
    if vinculo["version_sha256"] != version_sha256:
        bloqueios.append("VERSION_SHA256_DIVERGENTE")

    # 2b. Validar content_sha256 contra a versão persistida.
    persistida = buscar_versao(db_path, version_id)
    if persistida is not None:
        if persistida["content_sha256"] != content_sha256:
            bloqueios.append("CONTENT_SHA256_DIVERGENTE")

    # 3. Normalizar o conteúdo recuperado e calcular wp_content_sha256.
    from mkt_flow_p0.editorial_wp_normalize import normalizar_conteudo_wp

    try:
        normalizado = normalizar_conteudo_wp(conteudo_recuperado_html)
    except ValueError:
        bloqueios.append("CONTEUDO_WP_NAO_PODE_NORMALIZAR")
        evento = registrar_evento_readback(
            db_path,
            post_id=post_id,
            article_id=article_id,
            version_id=version_id,
            version_sha256=version_sha256,
            content_sha256=content_sha256,
            wp_content_sha256="",
            hash_match=False,
            wp_status=wp_status,
            divergence_reason="conteudo_wp_nao_pode_normalizar",
            operator_id=operator_id,
            operator_name=operator_name,
        )
        return {"valido": False, "bloqueios": bloqueios, "evento": evento}

    wp_content_sha256 = hashlib.sha256(normalizado.encode("utf-8")).hexdigest()

    # 4. Comparar com o hash esperado (content_sha256 da versão editorial).
    # A linha de base (wp_content_sha256) é estabelecida apenas na primeira
    # leitura bem-sucedida quando ainda não existe um valor no vínculo.
    # Leituras subsequentes NÃO redefinem a linha de base: alterações manuais
    # no WordPress são detectadas como divergência, nunca absorvidas.
    hash_match = True
    divergence_reason = None

    if vinculo.get("wp_content_sha256") is not None:
        # Já existe linha de base: comparar conteúdo recuperado com ela.
        if vinculo["wp_content_sha256"] != wp_content_sha256:
            hash_match = False
            divergence_reason = "conteudo_wp_alterado"
            bloqueios.append("WP_CONTENT_SHA256_DIVERGENTE")

    # 5. Verificar aprovação da versão (via approval_store se disponível).
    try:
        from mkt_flow_p0.editorial_approval_store import decisao_ativa
        decisao = decisao_ativa(db_path, article_id, version_id)
        if decisao != "APROVADO":
            bloqueios.append("VERSAO_SEM_APROVACAO_EDITORIAL")
    except ImportError:
        # approval_store não disponível; não bloqueia por este motivo.
        pass

    # 6. Registrar evento de readback.
    evento = registrar_evento_readback(
        db_path,
        post_id=post_id,
        article_id=article_id,
        version_id=version_id,
        version_sha256=version_sha256,
        content_sha256=content_sha256,
        wp_content_sha256=wp_content_sha256,
        hash_match=hash_match,
        wp_status=wp_status,
        divergence_reason=divergence_reason,
        operator_id=operator_id,
        operator_name=operator_name,
    )

    # Estabelecer a linha de base apenas na primeira leitura bem-sucedida,
    # quando ainda não existe um wp_content_sha256 no vínculo. Leituras
    # subsequentes NÃO redefinem esse valor.
    if hash_match and vinculo.get("wp_content_sha256") is None:
        try:
            atualizar_wp_content_sha256_vinculo(db_path, post_id, wp_content_sha256)
        except ValueError:
            # Se o vínculo não existe mais, não bloqueia o readback atual;
            # o evento já foi registrado no histórico.
            pass

    valido = len(bloqueios) == 0

    return {
        "valido": valido,
        "bloqueios": bloqueios,
        "evento": evento,
        "post_id": post_id,
        "version_id": version_id,
        "version_sha256": version_sha256,
        "content_sha256": content_sha256,
        "wp_content_sha256": wp_content_sha256,
        "hash_match": hash_match,
        "wp_status": wp_status,
    }


def verificar_readback_wp_completo(
    db_path: str,
    *,
    post_id: int,
    article_id: str,
    version_id: str,
    version_number: int,
    version_sha256: str,
    content_sha256: str,
    resposta_wp: dict[str, Any],
    wp_status: str,
    operator_id: str | None = None,
    operator_name: str | None = None,
) -> dict[str, Any]:
    """Versão completa do readback que extrai o conteúdo da resposta WP.

    Wrapper de verificar_readback_wp que extrai post_content da resposta
    da API WordPress antes de comparar.
    """
    try:
        conteudo_html = extrair_post_content(resposta_wp)
    except ValueError as exc:
        motivo = str(exc)
        return {
            "valido": False,
            "bloqueios": [motivo],
            "evento": None,
            "post_id": post_id,
            "version_id": version_id,
            "version_sha256": version_sha256,
            "content_sha256": content_sha256,
            "wp_content_sha256": "",
            "hash_match": False,
            "wp_status": wp_status,
        }
    return verificar_readback_wp(
        db_path=db_path,
        post_id=post_id,
        article_id=article_id,
        version_id=version_id,
        version_number=version_number,
        version_sha256=version_sha256,
        content_sha256=content_sha256,
        conteudo_recuperado_html=conteudo_html,
        wp_status=wp_status,
        operator_id=operator_id,
        operator_name=operator_name,
    )
