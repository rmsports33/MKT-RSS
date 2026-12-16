"""Prepara autorização de escrita; reutiliza o gate, não faz rede nem publica."""
import base64
import hashlib
import hmac
import importlib.util
import json
import re
import secrets
import time
from pathlib import Path

SCHEMA = "conexo-editorial-write/1"
SITE = "https://conexotech.com.br"


def validator():
    path = Path(__file__).with_name("validate_editorial_package.py")
    spec = importlib.util.spec_from_file_location("_conexo_write_validator", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _comparativo_terms(wordpress):
    """Taxonomia ``tipo_produto`` do comparativo: {"tipo_produto": [slug]}.

    Sempre presente (lista vazia quando não declarada) para a projeção do
    snapshot bater dos dois lados. Slugs fora do formato são erro.
    """
    dados = wordpress.get("comparativo") if isinstance(wordpress.get("comparativo"), dict) else {}
    slug = dados.get("cat_slug")
    if slug in (None, ""):
        return {"tipo_produto": []}
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("cat_slug invalido")
    return {"tipo_produto": [slug]}


def _comparativo_meta(wordpress):
    """Metas do CPT comparativo, validados; espelha ``create_comparativo``.

    Limites do servidor: 3 produtos e 6 critérios. Aqui o excesso é ERRO (o
    servidor truncaria em silêncio e perderia evidência). A taxonomia
    ``tipo_produto`` não é meta e continua fora do claim.
    """
    dados = wordpress.get("comparativo")
    if not isinstance(dados, dict):
        raise ValueError("dados do comparativo ausentes")
    produtos = dados.get("produtos")
    notas = dados.get("notas")
    if not isinstance(produtos, list) or not 2 <= len(produtos) <= 3:
        raise ValueError("comparativo exige 2 ou 3 produtos")
    if not isinstance(notas, list) or len(notas) != len(produtos):
        raise ValueError("produtos e notas desalinhados")
    buys = dados.get("buys") or []
    if not isinstance(buys, list) or len(buys) != len(produtos):
        raise ValueError("produtos e links de compra desalinhados")
    meta = {}
    for indice, (nome, nota, compra) in enumerate(zip(produtos, notas, buys), 1):
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError(f"produto #{indice} sem nome")
        if isinstance(nota, bool) or not isinstance(nota, (int, float)) or not 0 <= float(nota) <= 10:
            raise ValueError(f"produto #{indice} com nota invalida")
        compra_texto = str(compra or "").strip()
        if compra_texto and not compra_texto.startswith("https://"):
            raise ValueError(f"produto #{indice} com link de compra invalido")
        meta[f"_conexo_prod_{indice}"] = nome.strip()
        meta[f"_conexo_nota_{indice}"] = str(nota)
        if compra_texto:
            meta[f"_conexo_buy_{indice}"] = compra_texto
    crits = dados.get("crits") or []
    if not isinstance(crits, list) or not 1 <= len(crits) <= 6:
        raise ValueError("comparativo exige 1 a 6 criterios")
    for linha, crit in enumerate(crits, 1):
        if not isinstance(crit, dict) or not isinstance(crit.get("label"), str) or not crit["label"].strip():
            raise ValueError(f"criterio #{linha} sem label")
        vals = crit.get("vals")
        if not isinstance(vals, list) or len(vals) != len(produtos):
            raise ValueError(f"criterio #{linha} desalinhado com os produtos")
        win = crit.get("win", -1)
        if type(win) is not int or not -1 <= win <= len(produtos) - 1:
            raise ValueError(f"criterio #{linha} com vencedor invalido")
        meta[f"_conexo_crit_{linha}_label"] = crit["label"].strip()
        for coluna, valor in enumerate(vals, 1):
            # Projeção normalizada: o snapshot do site só guarda metas não
            # vazias; valor vazio não entra no claim.
            if str(valor) != "":
                meta[f"_conexo_crit_{linha}_v{coluna}"] = str(valor)
        meta[f"_conexo_crit_{linha}_win"] = str(win)
    veredito = dados.get("veredito")
    if not isinstance(veredito, str) or not veredito.strip():
        raise ValueError("comparativo sem veredito")
    meta["_conexo_comp_veredito"] = veredito.strip()
    return meta


def snapshot_hash(snapshot):
    return hashlib.sha256(canonical(snapshot).encode()).hexdigest()


def prepare_write(package, root, *, intent, actor_id, key, snapshot=None,
                  publication_reference=None, now=None, nonce=None):
    """stage: prévia privada; draft: entrega revista; publish/schedule: aceite + ordem.

    A chave pertence ao executor confiável, fora da ficha/LLM. Referências e
    revisões declaradas ainda precisam de conferência real pelo operador.
    """
    if intent not in {"stage", "draft", "publish", "schedule"}:
        raise ValueError("intenção inválida")
    if type(actor_id) is not int or actor_id <= 0 or not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("ator/chave de assinatura ausentes")
    v = validator()
    errors, blockers = v.evaluate(package, Path(root), for_staging=intent == "stage")
    if intent in {"stage", "draft"}:
        blockers = [b for b in blockers if b != v.HUMAN_PENDING]
    if errors or blockers or package.get("schema_version") != "editorial-workflow/2":
        raise ValueError("gate editorial bloqueou: " + "; ".join(errors + blockers))
    if package.get("stage") not in {"review", "presentation", "ready"}:
        raise ValueError("etapa não permite escrita")
    if intent != "stage" and package.get("stage") not in {"presentation", "ready"}:
        raise ValueError("versão ainda não apresentada")
    p = package["payload"]
    wp = p.get("wordpress")
    if not isinstance(wp, dict):
        raise ValueError("mapeamento WordPress ausente")
    post_id = wp.get("post_id")
    if type(post_id) is not int or post_id < 0 or (post_id == 0 and intent != "stage"):
        raise ValueError("ID inválido; criação somente como prévia privada")
    if post_id and str(post_id) != p["article_id"]:
        raise ValueError("ID da ficha diverge do WordPress")
    if not post_id and snapshot is not None:
        raise ValueError("criação não aceita snapshot de outro post")
    if post_id and not isinstance(snapshot, dict):
        raise ValueError("atualização exige snapshot autenticado recente")
    post_type = wp.get("post_type", "post")
    if post_type not in {"post", "comparativo"}:
        raise ValueError("post_type invalido")
    post = {"ID": post_id, "post_type": post_type, "post_status": "draft"}
    for source, field in (("title", "post_title"), ("content", "post_content"),
                          ("excerpt", "post_excerpt"), ("slug", "post_name")):
        value = p.get(source)
        if not isinstance(value, str) or (source != "excerpt" and not value.strip()):
            raise ValueError("campo inválido: " + source)
        post[field] = value
    for field in ("author_id", "featured_media"):
        if type(wp.get(field)) is not int or wp[field] <= 0:
            raise ValueError("metadado WordPress inválido: " + field)
    cats = wp.get("categories")
    if post_type == "comparativo":
        cats = cats if cats is not None else []
        if not isinstance(cats, list) or any(type(c) is not int or c <= 0 for c in cats) or len(set(cats)) != len(cats):
            raise ValueError("categorias inválidas")
    elif not isinstance(cats, list) or not cats or any(type(c) is not int or c <= 0 for c in cats) or len(set(cats)) != len(cats):
        raise ValueError("categorias inválidas")
    meta_input = {"_thumbnail_id": wp["featured_media"]}
    if post_type == "comparativo":
        meta_input.update(_comparativo_meta(wp))
    post.update(post_author=wp["author_id"], post_category=cats,
                meta_input=meta_input)
    if post_type == "comparativo":
        post["post_terms"] = _comparativo_terms(wp)
    if snapshot is not None:
        if snapshot.get("ID") != post_id or snapshot.get("post_type") != post_type:
            raise ValueError("snapshot de outro artigo")
        # O servidor confere esta mesma projeção imediatamente antes de gravar.
        if set(snapshot) != set(post) | {"post_date_gmt"} or not isinstance(snapshot.get("post_date_gmt"), str):
            raise ValueError("snapshot exige projeção integral dos campos graváveis")
        if snapshot.get("post_status") not in {"draft", "pending", "future"} or (intent in {"stage", "draft"} and snapshot.get("post_status") == "future"):
            raise ValueError("fluxo normal não retira publicação ou agendamento")
    if p["substantive_review"]["article_format"] == "noticia" and wp.get("news_category_id", 10) not in cats:
        raise ValueError("notícia sem categoria Notícias configurada")
    if intent in {"publish", "schedule"}:
        if package.get("stage") != "ready" or not isinstance(publication_reference, str) or not publication_reference.strip():
            raise ValueError("publicação exige versão pronta e ordem explícita")
        # A promoção não pode alterar conteúdo/metadados já revisados no remoto.
        for field in post:
            if field != "post_status" and snapshot[field] != post[field]:
                raise ValueError("promoção exige nova leitura/revisão: " + field)
        post["post_status"] = "publish" if intent == "publish" else "future"
        if intent == "schedule":
            from datetime import datetime, timezone
            date = wp.get("publish_at_gmt")
            try:
                stamp = datetime.strptime(date, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            except (TypeError, ValueError):
                raise ValueError("data GMT de agendamento inválida") from None
            if stamp <= (time.time() if now is None else now) + 120:
                raise ValueError("agendamento precisa ser futuro")
            post["post_date_gmt"] = date
    now = int(time.time() if now is None else now)
    nonce = secrets.token_hex(16) if nonce is None else nonce
    if not isinstance(nonce, str) or len(nonce) != 32 or any(c not in "0123456789abcdef" for c in nonce):
        raise ValueError("nonce inválido")
    claim = {"schema": SCHEMA, "site": SITE, "actor_id": actor_id,
             "issued_at": now, "expires_at": now + 300, "nonce": nonce,
             "intent": intent, "version_sha256": package["version_sha256"],
             "expected_sha256": snapshot_hash(snapshot) if snapshot is not None else None,
             "publication_reference": publication_reference, "post": post}
    raw = canonical(claim).encode()
    return {"receipt": base64.urlsafe_b64encode(raw).decode().rstrip("="),
            "signature": hmac.new(key, raw, hashlib.sha256).hexdigest()}
