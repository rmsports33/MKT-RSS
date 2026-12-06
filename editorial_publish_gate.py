"""Compatibilidade do guard: flags do chamador não substituem o pacote canônico."""
from pathlib import Path
from editorial_wordpress_readiness import validate_wordpress_readiness


def authorize_publish(post, factual_review=None, *, package=None, core_root=None,
                      expected_category_id=10, db_path=None, operator_identity=None):
    problems = list(validate_wordpress_readiness(post, expected_category_id=expected_category_id).errors)
    if not isinstance(package, dict) or not core_root:
        problems.append("canonical_editorial_package_missing")
        problems.append("trusted_factual_review_missing")
        if not isinstance(factual_review, dict):
            problems.append("factual_review_missing")
    else:
        try:
            from mkt_flow_p0.editorial_transport import load_core
            core = load_core(core_root)
            errors, blockers = core.validator().evaluate(package, Path(core_root), require_editorial_ready=True)
            problems.extend(errors + blockers)
            p = package["payload"]
            wp = p["wordpress"]
            if package.get("stage") != "ready":
                problems.append("version_not_ready")
            if not isinstance(post, dict) or any(post.get(key) != expected for key, expected in {
                    "id": wp["post_id"], "title": p["title"], "content": p["content"],
                    "slug": p["slug"], "featured_media": wp["featured_media"],
                    "categories": wp["categories"]}.items()):
                problems.append("remote_version_mismatch")
            # Validação da versão editorial contra a persistência (Etapa 4A).
            # Confirma que o artigo e a versão avaliados existem, são íntegros,
            # têm cadeia comprovada e aprovação vinculada à versão exata.
            try:
                editorial = package.get("editorial_assessment") or {}
                article_id = p.get("article_id") or editorial.get("article_id")
                version_id = p.get("version_id") or editorial.get("version_id")
                version_number = p.get("version_number") or editorial.get("version_number")
                version_sha256 = p.get("version_sha256") or editorial.get("version_sha256")
                content_sha256 = p.get("content_sha256") or editorial.get("content_sha256")

                if article_id and version_id and version_sha256 and content_sha256:
                    from mkt_flow_p0.editorial_approval_store import (
                        inicializar_esquema as _inicializar_esquema_aprovacao,
                        buscar_decisao, decisao_ativa,
                    )
                    from mkt_flow_p0.editorial_versioning_store import (
                        buscar_versao, validar_cadeia_completa,
                    )

                    if db_path:
                        _inicializar_esquema_aprovacao(db_path)

                        persistida = buscar_versao(db_path, version_id)
                        if persistida is None:
                            problems.append("versao_nao_persistida")
                        else:
                            if persistida["article_id"] != article_id:
                                problems.append("artigo_id_divergente")
                            if persistida["version_sha256"] != version_sha256:
                                problems.append("version_sha256_divergente")
                            if persistida["content_sha256"] != content_sha256:
                                problems.append("content_sha256_divergente")
                            if persistida["version_number"] != version_number:
                                problems.append("numero_versao_divergente")

                            # Cadeia completa e vínculos pai-filha.
                            cadeia = validar_cadeia_completa(db_path, article_id)
                            if not cadeia.get("valid", False):
                                problems.extend("cadeia_invalida:" + e for e in cadeia.get("errors", []))

                            # Aprovação vinculada à versão exata.
                            decisao = decisao_ativa(db_path, article_id, version_id)
                            if decisao != "APROVADO":
                                problems.append("versao_sem_aprovacao_editorial")

                            # Identidade do operador: somente quando autenticada.
                            if operator_identity is None:
                                problems.append("identidade_operador_nao_autenticada")
                            else:
                                op_id = operator_identity.get("operator_id")
                                op_name = operator_identity.get("operator_name")
                                if not op_id or not op_name:
                                    problems.append("identidade_operador_incompleta")
            except (ImportError, OSError, ValueError, TypeError, KeyError, RuntimeError):
                problems.append("validacao_versao_editorial_indisponivel")
        except (ImportError, OSError, ValueError, TypeError, KeyError, RuntimeError):
            problems.append("canonical_gate_unavailable_or_invalid")
    return {"autorizado": not problems, "bloqueios": problems}


def require_publish_authorization(post, factual_review=None, **kwargs):
    result = authorize_publish(post, factual_review, **kwargs)
    if not result["autorizado"]:
        raise PermissionError("publicacao_bloqueada: " + ", ".join(result["bloqueios"]))
