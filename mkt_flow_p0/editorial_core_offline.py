"""Conexo editorial core: importacao segura, SEO e HTML offline, sem API nem WP."""
import argparse
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from mkt_flow_p0.format import markdown_para_html
from mkt_flow_p0.seo import validar_artigo_wordpress
from mkt_flow_p0.seo_contract_native import contrato_seo_nativo, contrato_seo_staging_wordpress
from mkt_flow_p0.editorial_package_handoff import vincular_seo_antes_da_revisao
from mkt_flow_p0.adaptador_contrato_editorial import normalizar_snapshot_editorial, avaliar_snapshot_editorial
from mkt_flow_p0.editorial_versioning import (
    SCHEMA as VERSION_SCHEMA,
    calcular_content_sha256,
    calcular_version_sha256,
    classificar_registro,
    gerar_run_id,
    gerar_version_id,
    LEGACY_UNLINKED,
    verificar_conteudo_inalterado,
    validar_versao,
)

MAX_BYTES = 1024 * 1024
VALID_STATES = {"aguardando_revisao", "revisado"}
REQUIRED = ("schema_version", "article_id", "status", "title", "seo", "sources", "claims", "review")


def _safe_url(value):
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        return False
    u = urlparse(value)
    try:
        return (u.scheme == "https" and bool(u.hostname) and not u.username and not u.password
                and not any(c.isspace() for c in value) and u.port in (None, 443)
                and not u.hostname.endswith(".") and "." in u.hostname)
    except ValueError:
        return False


def _safe_slug(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value))


def _string(value):
    return isinstance(value, str) and bool(value.strip())


def _escape_links(markdown):
    """Rejeita links potencialmente ativos antes de delegar ao renderizador legado."""
    # O conversor legado escapa o texto HTML; para a pre-visualizacao,
    # recusar qualquer HTML bruto evita ambiguidades e usos indevidos.
    if re.search(r"<\s*/?\s*[a-z][^>]*>", markdown, re.I):
        raise ValueError("HTML bruto nao permitido")
    for url in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", markdown):
        if not _safe_url(url):
            raise ValueError("Link Markdown deve usar HTTPS valido")
    if re.search(r"(?i)\b(?:javascript|data|vbscript)\s*:", markdown):
        raise ValueError("Esquema perigoso no artigo")


def validar_pacote(article, markdown):
    erros = []
    if not isinstance(article, dict):
        return ["Metadados devem ser objeto JSON"]
    for key in REQUIRED:
        if key not in article:
            erros.append("Campo ausente: " + key)
    if article.get("schema_version") != "1.0":
        erros.append("Versao incompatível")
    if not _string(article.get("article_id")) or not re.fullmatch(r"[a-zA-Z0-9_-]{3,64}", article.get("article_id") or ""):
        erros.append("ID invalido")
    if article.get("status") not in VALID_STATES:
        erros.append("Estado editorial invalido")
    if not _string(article.get("title")):
        erros.append("Titulo ausente")
    seo = article.get("seo")
    if not isinstance(seo, dict):
        erros.append("SEO invalido")
    else:
        if not _string(seo.get("title")) or not _string(seo.get("description")):
            erros.append("Titulo ou descricao SEO ausente")
        if not _safe_slug(seo.get("slug")):
            erros.append("Slug invalido")
    sources = article.get("sources")
    if not isinstance(sources, list) or not sources or any(not isinstance(s, dict) or not _safe_url(s.get("url")) for s in sources):
        erros.append("Fontes HTTPS obrigatorias")
    if not isinstance(article.get("claims"), list):
        erros.append("Claims invalidas")
    contract = article.get("contrato_editorial")
    if contract is not None and normalizar_snapshot_editorial(contract) is None:
        erros.append("Contrato editorial canonico invalido")
    review = article.get("review")
    if not isinstance(review, dict) or review.get("approved") is not False:
        erros.append("Pacote de pre-visualizacao exige approved=false")
    if not isinstance(markdown, str) or len(markdown.split()) < 100:
        erros.append("Texto editorial insuficiente")
    related = article.get("related_articles", [])
    if not isinstance(related, list) or len(related) > 3 or any(not isinstance(r, dict) or not _safe_url(r.get("url")) for r in related):
        erros.append("Links relacionados invalidos")
    try:
        _escape_links(markdown)
    except ValueError as exc:
        erros.append(str(exc))
    if article.get('image_resource') is not None:
        try:
            from mkt_flow_p0.image_protocol import validate_resource
            resource=validate_resource(article['image_resource'])
            for path in resource['preview_assets'].values():
                if not re.fullmatch(r'assets/cover-(desktop|mobile)\.jpg',path):raise ValueError('IMAGE_PATH_INVALID')
            if resource.get('visual_review')!='ASSISTED_VISUAL_CHECK_COMPLETED':raise ValueError('IMAGE_VISUAL_PENDING')
        except (ValueError,KeyError,TypeError):erros.append('Imagem sem licença/visual/paths validados')
    if article.get('affiliate_product_image') is not None:
        try:
            from mkt_flow_p0.image_protocol import validate_affiliate_image
            validate_affiliate_image(article['affiliate_product_image'])
        except (ValueError,KeyError,TypeError):erros.append('Figura de afiliado sem proveniência validada')
    if article.get('manufacturer_product_image') is not None:
        try:
            from mkt_flow_p0.image_protocol import validate_manufacturer_image
            validate_manufacturer_image(article['manufacturer_product_image'])
        except (ValueError,KeyError,TypeError):erros.append('Imagem do fabricante sem proveniência validada')
    return erros


def _renderizar_markdown_editorial(markdown):
    """Use the same escaped table renderer as RSS and generated drafts."""
    return markdown_para_html(markdown)


_CAIXA_OFERTA_RE = re.compile(
    r"<div[^>]*>\s*<img([^>]*)>\s*<div[^>]*>(.*?)</div>\s*</div>", re.S | re.I)


def _atributo(attrs: str, nome: str) -> str:
    m = re.search(nome + r'\s*=\s*"([^"]*)"', attrs or "", re.I)
    return html.unescape(m.group(1)).strip() if m else ""


def _texto_simples(fragmento: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragmento or "")).strip()


def _extrair_caixas_oferta(markdown):
    """Extrai caixas de oferta (imagem ao lado do link) para remontagem segura.

    Apenas o padrão específico div>img+div(p+a+p) é aceito; URLs validadas
    e estilos fixos do motor. O link da caixa precisa ser curto real de
    afiliado homologado (decisao do proprietario, 11/12/2026). Qualquer
    outro HTML bruto continua rejeitado pela validacao existente (fail-closed).
    """
    from mkt_flow_p0.affiliate_block import validar_link_curto_afiliado
    caixas = []

    def _subst(match):
        inner = match.group(2)
        src = _atributo(match.group(1), "src")
        alt = _atributo(match.group(1), "alt")
        link = re.search(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', inner, re.S | re.I)
        if not link or not _safe_url(src) or not _safe_url(html.unescape(link.group(1))):
            return match.group(0)
        href = html.unescape(link.group(1))
        if not validar_link_curto_afiliado(href):
            return match.group(0)
        texto_link = _texto_simples(link.group(2)) or "Ver oferta"
        forte = re.search(r"<strong>(.*?)</strong>", inner, re.S | re.I)
        preco = _texto_simples(forte.group(1)) if forte else ""
        paragrafos = re.findall(r"<p[^>]*>(.*?)</p>", inner, re.S | re.I)
        disclosure = _texto_simples(paragrafos[-1]) if paragrafos else ""
        if not preco or not texto_link or not disclosure:
            return match.group(0)
        caixa = (
            '<div class="conexo-oferta-box" style="border:2px solid #9aa3ad; border-radius:8px; '
            'padding:14px; display:flex; gap:16px; align-items:center;">'
            f'<img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}" '
            'style="width:150px; height:auto; border-radius:4px;">'
            "<div>"
            f'<p style="margin:0 0 8px;"><strong>{html.escape(preco)}</strong>'
            f' {_texto_simples(inner.split("</strong>", 1)[-1].split("<a ", 1)[0])}</p>'
            '<p style="margin:0;">'
            f'<a href="{html.escape(href, quote=True)}" rel="sponsored noopener noreferrer" target="_blank" '
            'style="display:inline-block; border:2px solid #ee4d2d; color:#ee4d2d; padding:8px 16px; '
            f'border-radius:6px; text-decoration:none; font-weight:bold;">{html.escape(texto_link)}</a></p>'
            f'<p style="margin:8px 0 0; font-size:0.9em;">{html.escape(disclosure)}</p>'
            "</div></div>"
        )
        token = f"@@CAIXA_OFERTA_{len(caixas)}@@"
        caixas.append(caixa)
        return f"\n\n{token}\n\n"

    return _CAIXA_OFERTA_RE.sub(_subst, markdown), caixas


def gerar_corpo_wordpress(article, markdown):
    """Fragmento editorial sem <head>, <h1> duplicado ou noindex de pre-visualizacao.

    Somente gera HTML; nao autoriza escrita e nao confere fatos automaticamente.
    """
    markdown, caixas_oferta = _extrair_caixas_oferta(markdown)
    erros = validar_pacote(article, markdown)
    if erros:
        raise ValueError("; ".join(erros))
    # Imported documents often include their display title. WordPress/theme and
    # preview already render it; remove only an identical leading H1 at render.
    lines = markdown.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is not None and lines[first].strip() == "# " + article["title"].strip():
        lines.pop(first)
    body = _renderizar_markdown_editorial("\n".join(lines))
    for i, caixa in enumerate(caixas_oferta):
        token = f"@@CAIXA_OFERTA_{i}@@"
        body = body.replace(f"<p>{token}</p>", caixa).replace(token, caixa)
    fontes = "\n".join(
        '<li><a rel="noopener noreferrer" href="' + html.escape(s["url"], quote=True) +
        '">' + html.escape(s.get("name") or s["url"]) + '</a></li>' for s in article["sources"]
    )
    related = "\n".join(
        '<li><a rel="noopener noreferrer" href="' + html.escape(r["url"], quote=True) +
        '">' + html.escape(r.get("title") or r["url"]) + '</a></li>' for r in article.get("related_articles", [])
    )
    items = [body]
    if article.get('manufacturer_product_image'):
        from mkt_flow_p0.image_protocol import manufacturer_image_figure
        items.append(manufacturer_image_figure(article['manufacturer_product_image']))
    if article.get('affiliate_product_image'):
        from mkt_flow_p0.image_protocol import affiliate_image_figure
        items.append(affiliate_image_figure(article['affiliate_product_image']))
    items.append("<h2>Fontes</h2><ul>" + fontes + "</ul>")
    if article.get('image_resource'):
        from mkt_flow_p0.image_protocol import image_figure
        resource=article['image_resource'];assets=resource['preview_assets']
        items.insert(0,image_figure(resource,assets['desktop'],assets['mobile']))
    if related:
        items.append("<h2>Leia também</h2><ul>" + related + "</ul>")
    return "\n".join(items)


def gerar_html(article, markdown):
    """Documento completo SOMENTE para pre-visualizacao offline, sempre noindex."""
    fragmento = gerar_corpo_wordpress(article, markdown)
    seo = article["seo"]
    return "\n".join([
        "<!doctype html>",
        '<html lang="pt-BR"><head><meta charset="utf-8">',
        '<meta name="robots" content="noindex,nofollow">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>" + html.escape(seo["title"]) + "</title>",
        '<meta name="description" content="' + html.escape(seo["description"], quote=True) + '">',
        "</head><body><main><article>",
        "<h1>" + html.escape(article["title"]) + "</h1>",
        fragmento,
        "</article></main></body></html>",
    ])


def processar(metadata_file, markdown_file, output_dir, editorial_package_file=None):
    metadata_file, markdown_file = Path(metadata_file), Path(markdown_file)
    if metadata_file.stat().st_size > MAX_BYTES or markdown_file.stat().st_size > MAX_BYTES:
        raise ValueError("Arquivo muito grande")
    article = json.loads(metadata_file.read_text(encoding="utf-8"))
    markdown = markdown_file.read_text(encoding="utf-8")
    rendered = gerar_html(article, markdown)
    wordpress_body = gerar_corpo_wordpress(article, markdown)
    seo_preflight = validar_artigo_wordpress(article["title"], wordpress_body,
                                           tem_capa=bool(article.get("featured_image") or article.get("image_resource")))
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / (article["seo"]["slug"] + ".html")
    path.write_text(rendered, encoding="utf-8")
    body_path = output / (article["seo"]["slug"] + ".wordpress-body.html")
    body_path.write_text(wordpress_body, encoding="utf-8")
    snapshot = article.get("contrato_editorial")
    contract_check = (avaliar_snapshot_editorial(snapshot) if snapshot is not None
                      else {"veredito": "BLOQUEADO", "motivos": ["contrato_editorial_ausente"]})
    # Vinculo consultivo, nao certificado: aponta exatamente quais claims do
    # pacote possuem IDs de fonte rastreaveis no snapshot canonico.
    fontes_can = {x.get("id"): x for x in (snapshot or {}).get("sources", [])
                   if isinstance(x, dict) and isinstance(x.get("id"), str)}
    rastreio = []
    for claim in article.get("claims", []):
        if not isinstance(claim, dict):
            rastreio.append({"claim_id": None, "status": "PENDENTE", "motivo": "claim_invalida"})
            continue
        refs = claim.get("evidence_ids")
        refs = refs if isinstance(refs, list) else []
        validas = [i for i in refs if isinstance(i, str) and i in fontes_can]
        urls = claim.get("source_urls")
        urls = urls if isinstance(urls, list) else []
        fontes_pacote = {f["url"] for f in article["sources"]}
        urls_validas = [u for u in urls if isinstance(u, str) and u in fontes_pacote]
        texto = claim.get("text") or claim.get("texto") or ""
        texto_plano = re.sub(r"!?\[([^\]]+)\]\(https://[^)]+\)", r"\1", markdown)
        no_corpo = bool(isinstance(texto, str) and texto.strip() and texto.strip() in texto_plano)
        rastreio.append({"claim_id": claim.get("id"), "status": "PENDENTE_REVISAO",
                         "evidence_ids": validas, "source_urls": urls_validas,
                         "texto_localizado": no_corpo,
                         "vinculo_completo": bool(validas and no_corpo and len(validas) == len(refs)),
                         "evidencia_aprovada": False})
    fontes_sem_vinculo = [i for i in range(len(article["sources"]))
                         if not any(article["sources"][i]["url"] == src.get("url")
                                    for src in fontes_can.values())]
    # Versioning: incorporar hashes de conteúdo e versão ao manifesto offline.
    # Registros sem campos de versão são classificados como LEGACY_UNLINKED
    # sem inventar versionamento retroativo.
    artigo_version_id = article.get("version_id")
    artigo_version_number = article.get("version_number")
    artigo_parent_version_id = article.get("parent_version_id")
    artigo_parent_version_sha256 = article.get("parent_version_sha256")
    artigo_version_sha256 = article.get("version_sha256")
    artigo_run_id = article.get("run_id")
    artigo_created_at = article.get("created_at")
    artigo_content_sha256 = article.get("content_sha256")

    versioning_classification = None
    if artigo_version_id is not None:
        # Registro com versionamento: validar integridade antes de aceitar
        versao_para_validar = {
            "schema": VERSION_SCHEMA,
            "version_id": artigo_version_id,
            "version_number": artigo_version_number,
            "article_id": article["article_id"],
            "parent_version_id": artigo_parent_version_id,
            "parent_version_sha256": artigo_parent_version_sha256,
            "content_sha256": artigo_content_sha256,
            "version_sha256": artigo_version_sha256,
            "run_id": artigo_run_id,
            "created_at": artigo_created_at,
            "metadata": {k: v for k, v in article.items()
                         if k not in ("version_id", "version_number", "parent_version_id",
                                      "parent_version_sha256", "content_sha256",
                                      "version_sha256", "run_id", "created_at")},
            "content": markdown,
        }
        # version_sha256 pode não estar no metadata (está no nível superior do handoff).
        # Quando ausente, validamos apenas campos estruturais e content_sha256.
        if artigo_version_sha256 is not None:
            relatorio_versao = validar_versao(versao_para_validar)
            if not relatorio_versao["valid"]:
                raise ValueError("VERSAO_INTEGRIDADE_INVALIDA: " + ",".join(relatorio_versao["errors"]))
        if not verificar_conteudo_inalterado(versao_para_validar):
            raise ValueError("CONTEUDO_VERSIONADO_ALTERADO")
    else:
        # Registro histórico sem vínculo de versão: classificar como legado
        classificacao = classificar_registro(article)
        versioning_classification = classificacao if classificacao == LEGACY_UNLINKED else LEGACY_UNLINKED
        # Não inventar versionamento retroativo: gerar apenas rastreamento de conteúdo
        artigo_content_sha256 = calcular_content_sha256(markdown)
        artigo_version_id = None
        artigo_version_number = None
        artigo_parent_version_id = None
        artigo_parent_version_sha256 = None
        artigo_version_sha256 = None
        artigo_run_id = None
        artigo_created_at = None

    # content_sha256 do manifesto: hash do Markdown canônico (mesmo critério do versioning)
    content_sha256_atual = calcular_content_sha256(markdown)
    if artigo_content_sha256 is not None and artigo_content_sha256 != content_sha256_atual:
        raise ValueError("CONTENT_SHA256_DIVERGENTE")

    manifest = {"article_id": article["article_id"], "status": "aguardando_revisao",
                "aprovacao_publicacao": False, "contrato_editorial": contract_check,
                "rastreabilidade_claims": rastreio,
                "fontes_sem_vinculo_canonico": fontes_sem_vinculo,
                "revisao_factual_humana_pendente": True,
                "html": str(path), "wordpress_body": str(body_path),
                "wordpress_written": False, "factual_review": "NAO_VERIFICADO",
                "seo_preflight": seo_preflight,
                "seo_native_contract": contrato_seo_nativo(article),
                "seo_wp_staging": contrato_seo_staging_wordpress(contrato_seo_nativo(article)),
                "content_sha256": content_sha256_atual,
                "version_id": artigo_version_id,
                "version_number": artigo_version_number,
                "parent_version_id": artigo_parent_version_id,
                "parent_version_sha256": artigo_parent_version_sha256,
                "version_sha256": artigo_version_sha256,
                "run_id": artigo_run_id,
                "created_at": artigo_created_at,
                "versioning_classification": versioning_classification,
                "seo": article["seo"], "source_count": len(article["sources"])}
    if editorial_package_file is not None:
        # The ChatGPT-first preview only prepares a NEW review version. It
        # cannot reuse approvals or publish through WordPress in this step.
        canonical = json.loads(Path(editorial_package_file).read_text(encoding="utf-8"))
        for_review = vincular_seo_antes_da_revisao(canonical, manifest, wordpress_body)
        handoff_path = output / (article["seo"]["slug"] + ".editorial-review.json")
        handoff_path.write_text(json.dumps(for_review, ensure_ascii=False, indent=2),
                                encoding="utf-8")
        manifest["editorial_handoff"] = str(handoff_path)
        manifest["editorial_handoff_status"] = "requires_new_review_and_acceptance"
    (output / (article["seo"]["slug"] + ".report.json")).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    p = argparse.ArgumentParser(description="Renderizador editorial offline, sem WordPress")
    p.add_argument("--metadata", required=True)
    p.add_argument("--markdown", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--editorial-package", help="Pacote canônico ainda não revisado, para vincular SEO ao hash")
    args = p.parse_args()
    print(json.dumps(processar(args.metadata, args.markdown, args.output_dir,
                                  editorial_package_file=args.editorial_package), ensure_ascii=False))


if __name__ == "__main__":
    main()
