"""Pacote editorial do comparativo: contrato -> workflow/2 -> claim assinado.

Não inventa revisão nem aceite: os registros humanos entram como argumentos;
sem eles o pacote nasce incompleto e o núcleo bloqueia a escrita remota.
"""
from pathlib import Path


def wordpress_payload(contrato: dict, *, post_id: int, author_id: int,
                      featured_media: int, categories=None) -> dict:
    """Contrato do comparativo -> payload WordPress aceito pelo núcleo.

    Inclui ``post_type=comparativo`` e a taxonomia ``tipo_produto`` via
    ``comparativo.cat_slug``. Nenhum campo é inventado: produto sem compra
    fica com link vazio (o núcleo ignora meta vazia).
    """
    produtos = [p for p in (contrato.get("produtos") or []) if isinstance(p, dict)]
    return {
        "post_id": int(post_id),
        "author_id": int(author_id),
        "categories": list(categories or []),
        "featured_media": int(featured_media),
        "post_type": "comparativo",
        "comparativo": {
            "produtos": [str(p.get("nome") or "") for p in produtos],
            "notas": [p.get("nota") for p in produtos],
            "buys": [str(p.get("compra") or "") for p in produtos],
            "crits": list(contrato.get("criterios") or []),
            "veredito": str(contrato.get("veredito") or ""),
            "cat_slug": str(contrato.get("cat_slug") or ""),
        },
    }


def montar_pacote_comparativo(contrato: dict, handoff: dict, *, core_root,
                              wordpress: dict, **kwargs) -> dict:
    """Monta o pacote workflow/2 do comparativo reutilizando o caminho canônico.

    ``kwargs`` vão para ``montar_pacote_canonico`` (images, review_separada,
    keyword_research, correcoes, claims_conferidas, related_articles, stage,
    article_id, excerpt, title...). O corpo publicável é o do contrato.
    """
    from mkt_flow_p0.pacote_canonico_rss import montar_pacote_canonico
    return montar_pacote_canonico(
        handoff, core_root=core_root, genre="comparativo",
        corpo_publicavel=contrato.get("conteudo_html") or "",
        wordpress=wordpress, **kwargs)


def diagnosticar(pacote: dict, core_root) -> dict:
    """Validação do núcleo com diagnóstico sanitizado (sem escrever nada)."""
    from mkt_flow_p0.pacote_canonico_rss import diagnosticar_pacote
    return diagnosticar_pacote(pacote, core_root)


def enviar_rascunho_assinado(pacote: dict, *, core_root, wp_url: str, wp_user: str,
                             wp_password: str, actor_id: int,
                             trace_run_id: str = None, db_path: str = None,
                             timeout: int = 15) -> dict:
    """Encaminha o pacote como rascunho pelo transporte assinado (stage).

    Nunca publica: ``intent`` é fixo em ``stage``. O transporte continua
    exigindo o Gate completo, identidade do operador quando aplicável e
    readback da versão.
    """
    from mkt_flow_p0.editorial_transport import publish_package
    return publish_package(
        pacote, core_root=core_root, wp_url=wp_url, wp_user=wp_user,
        wp_password=wp_password, actor_id=actor_id, intent="stage",
        trace_run_id=trace_run_id, db_path=db_path, timeout=timeout)
