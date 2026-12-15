#!/usr/bin/env python3
"""Confere registros editoriais offline; não certifica fatos nem publica."""
import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

CHECKS = {"facts", "contribution", "brazil", "genre", "clarity", "seo",
          "attribution", "rights", "disclosure", "presentation"}
PROCESS_STEPS = {"research", "decision", "draft", "images", "review", "corrections", "presentation"}
HUMAN_PENDING = "aceite humano da versão pendente"
REQUIRED_DIRECTIVES = {"AGENTS.md", "docs/EDITORIAL_DNA_V1.md", "docs/EDITORIAL_WORKFLOW.md"}


class ArticleHTML(HTMLParser):
    """Texto e hrefs; não é renderizador nem prova de visibilidade no tema."""
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.stack = [], set(), []
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        hidden = (tag in {"script", "style", "template", "head"} or "hidden" in attrs
                  or attrs.get("aria-hidden", "").lower() == "true")
        suppressed = hidden or any(item[1] for item in self.stack)
        if not suppressed and tag == "a" and attrs.get("href"):
            self.links.add(attrs["href"])
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, suppressed))
        self.parts.append(" ")

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break
        self.parts.append(" ")

    def handle_data(self, data):
        if not any(item[1] for item in self.stack):
            self.parts.append(data)


def visible_text(content):
    return " ".join("".join(ArticleHTML(content).parts).split())


def located(excerpt, body):
    return text(excerpt) and bool(visible_text(excerpt)) and visible_text(excerpt) in body


def substantive_blockers(payload):
    """Exige evidência localizada; não julga verdade, relevância ou qualidade sozinho."""
    result = []
    review = payload.get("substantive_review")
    if not isinstance(review, dict) or review.get("schema_version") != "editorial-substance/1":
        return ["revisão substantiva localizada ausente; PASS genérico não basta"]
    content = payload.get("content", "")
    if not isinstance(content, str):
        return ["conteúdo inválido para revisão substantiva"]
    body = visible_text(content)
    if review.get("content_sha256") != hashlib.sha256(content.encode()).hexdigest():
        result.append("revisão substantiva não corresponde ao corpo atual")
    if review.get("status") != "PASS":
        result.append("revisão substantiva pendente")
    required = {"promise", "reader_outcome", "repetition", "terminology"}
    formats = {"guia", "comparativo", "review", "noticia", "analise", "oferta"}
    article_format = review.get("article_format")
    if article_format not in formats:
        result.append("formato substantivo ausente ou desconhecido")
    genre_token = re.split(r"[\s_-]", str(payload.get("genre", "")).casefold())[0]
    genre_token = {"tutorial": "guia", "notícia": "noticia", "análise": "analise"}.get(genre_token, genre_token)
    if genre_token in formats and genre_token != article_format:
        result.append("formato substantivo diverge do gênero declarado")
    if article_format == "guia":
        required.add("procedure")
    if article_format in {"comparativo", "review"}:
        required.add("comparison")
    if article_format in {"noticia", "analise"}:
        required.add("mechanism_context")
    checks = review.get("checks")
    checks = checks if isinstance(checks, dict) else {}
    for name in sorted(required):
        check = checks.get(name)
        if not isinstance(check, dict) or check.get("status") != "PASS" or not text(check.get("reason")):
            result.append("revisão substantiva sem decisão: " + name)
            continue
        excerpt = check.get("excerpt")
        if not located(excerpt, body):
            result.append("evidência substantiva fora do texto: " + name)
        if name == "procedure" and not all(located(check.get(k), body)
                                           for k in ("action_excerpt", "expected_result_excerpt", "failure_or_reversal_excerpt")):
            result.append("procedimento sem ação/resultado/falha ou reversão localizados")
    related = review.get("related_articles")
    if not isinstance(related, list) or len(related) != 3:
        return result + ["três artigos relacionados com relevância individual obrigatórios"]
    seen = set()
    for item in related:
        if not isinstance(item, dict):
            result.append("artigo relacionado inválido")
            continue
        target = item.get("url")
        if not url(target) or target in seen:
            result.append("artigo relacionado sem URL única válida")
        elif target not in ArticleHTML(content).links:
            result.append("artigo relacionado não corresponde ao corpo")
        seen.add(target if isinstance(target, str) else None)
        if item.get("status") != "PASS" or not all(text(item.get(k)) for k in ("title", "relation", "checked_at", "target_evidence")):
            result.append("artigo relacionado sem relevância/acesso conferidos")
        if item.get("target_status") != "published":
            result.append("destino relacionado não publicado ou não confirmado")
        if item.get("scope") not in {"internal", "external"}:
            result.append("artigo relacionado sem escopo interno/externo")
    return result


def process_blockers(payload, *, for_staging=False):
    """V2: registros obrigatórios cobertos pelo hash integral do payload.

    Volume de busca é opcional e desconhecido deve ser null. Se declarado,
    exige evidência própria; o verificador não autentica medições ou execuções.
    """
    blockers = []
    keyword = payload.get("keyword_research")
    if not isinstance(keyword, dict) or keyword.get("status") != "PASS" or not all(
            text(keyword.get(k)) for k in ("decision", "evidence", "origin", "geo", "checked_at")):
        blockers.append("keyword_research sem decisão/evidência/origem/geo/data PASS")
    elif keyword.get("volume") is not None:
        volume = keyword["volume"]
        if type(volume) not in (int, float) or not 0 <= volume < float("inf") or not text(keyword.get("volume_evidence")):
            blockers.append("volume sem medição/evidência válida; desconhecido deve ser null")
    decision = payload.get("editorial_decision")
    if not isinstance(decision, dict) or decision.get("status") != "DECIDED" or not text(decision.get("rationale")):
        blockers.append("editorial_decision exige DECIDED e rationale")
    steps = payload.get("process_steps")
    if not isinstance(steps, dict):
        steps = {}
    if set(steps) - PROCESS_STEPS:
        blockers.append("process_steps contém etapa desconhecida")
    for name in sorted(PROCESS_STEPS):
        if for_staging and name == "presentation":
            continue
        step = steps.get(name)
        if not isinstance(step, dict) or step.get("status") != "PASS" or not text(step.get("evidence")):
            blockers.append("process_steps." + name + " exige PASS e evidence")
    images = payload.get("images")
    if not isinstance(images, list) or not images:
        blockers.append("images exige pelo menos uma imagem")
        images = []
    for image in images:
        if not isinstance(image, dict) or not all(text(image.get(k)) for k in ("origin", "license", "credit")) or not (
                text(image.get("alt")) or (image.get("role") == "decorative" and image.get("alt") == "")):
            blockers.append("imagem sem origem/licença/crédito/alt")
            continue
        visual = image.get("visual_check")
        if not isinstance(visual, dict) or visual.get("status") != "PASS" or not text(visual.get("evidence")):
            blockers.append("imagem sem visual_check PASS e evidence")
    return blockers


def presentation_blockers(payload):
    """Recibo da conferência no tema real; declarações ainda exigem conferência humana."""
    check = payload.get("presentation_review")
    if not isinstance(check, dict) or check.get("surface") != "wordpress_theme":
        return ["conferência no tema WordPress real ausente"]
    blockers = []
    content = payload.get("content")
    if not isinstance(content, str) or check.get("content_sha256") != hashlib.sha256(content.encode()).hexdigest():
        blockers.append("conferência visual não corresponde ao corpo atual")
    for viewport in ("desktop", "mobile"):
        record = check.get(viewport)
        if not isinstance(record, dict) or record.get("status") != "PASS" or not all(
                text(record.get(key)) for key in ("reference", "checked_at", "evidence")):
            blockers.append("conferência no tema pendente: " + viewport)
    return blockers


STAGES = {"research", "draft", "review", "ready"}
def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()

def text(value):
    return isinstance(value, str) and bool(value.strip())

def url(value):
    return isinstance(value, str) and urlparse(value).scheme in {"https", "http"} and bool(urlparse(value).netloc)

def evaluate(package, root, *, require_editorial_ready=False, require_substantive=True, for_staging=False):
    if for_staging and (require_editorial_ready or not require_substantive):
        raise ValueError("staging não é prontidão editorial nem auditoria histórica")
    errors, blockers = [], []
    if not isinstance(package, dict):
        return ["pacote deve ser objeto"], []
    version = package.get("schema_version")
    if version not in ("editorial-workflow/1", "editorial-workflow/2"):
        errors.append("schema_version inválida")
    payload = package.get("payload")
    if not isinstance(payload, dict):
        return errors + ["payload deve ser objeto"], blockers
    current = digest(payload)
    if package.get("version_sha256") != current:
        errors.append("hash da versão divergente")
    for key in ("article_id", "title", "content", "author", "genre", "durability",
                "audience", "question", "contribution", "brazil_context", "disclosure"):
        if not text(payload.get(key)):
            errors.append("payload." + key + " exige texto")
    if payload.get("durability") not in {"news", "evergreen"}:
        errors.append("durability inválida")
    directives = payload.get("directives")
    if not isinstance(directives, list) or not directives:
        errors.append("diretrizes ausentes")
    else:
        if version == "editorial-workflow/2" and not REQUIRED_DIRECTIVES.issubset(
                {item.get("path") for item in directives if isinstance(item, dict) and isinstance(item.get("path"), str)}):
            errors.append("diretrizes canônicas obrigatórias ausentes")
        for item in directives:
            if not isinstance(item, dict) or not text(item.get("path")):
                errors.append("referência de diretriz inválida")
                continue
            path = (root / item["path"]).resolve()
            if not path.is_relative_to(root.resolve()):
                errors.append("diretriz fora do repositório")
                continue
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != item.get("sha256"):
                errors.append("diretriz ausente ou alterada: " + item["path"])
    sources = payload.get("sources")
    source_ids = set()
    if not isinstance(sources, list):
        errors.append("sources deve ser lista")
        sources = []
    for source in sources:
        if not isinstance(source, dict):
            errors.append("fonte inválida")
            continue
        sid = source.get("id")
        if not text(sid) or sid in source_ids:
            errors.append("id de fonte ausente/duplicado")
        if text(sid):
            source_ids.add(sid)
        if not all(text(source.get(k)) for k in ("publisher", "checked_at", "kind")) or not url(source.get("url")):
            errors.append("fonte sem origem/data/tipo/URL")
    claims = payload.get("claims")
    if not isinstance(claims, list) or not claims:
        blockers.append("mapear alegações às evidências")
        claims = []
    claim_ids = set()
    for claim in claims:
        if not isinstance(claim, dict):
            errors.append("alegação inválida")
            continue
        cid = claim.get("id")
        if not text(cid) or cid in claim_ids:
            errors.append("id de alegação ausente/duplicado")
        if text(cid):
            claim_ids.add(cid)
        refs = claim.get("source_ids")
        if not isinstance(refs, list) or not refs or not all(isinstance(x, str) and x in source_ids for x in refs):
            errors.append("alegação sem fontes válidas")
        if not text(claim.get("statement")) or not text(claim.get("evidence")):
            errors.append("alegação sem texto/evidência")
        if claim.get("status") not in {"PASS", "FAIL", "UNKNOWN"}:
            errors.append("status factual inválido")
        if type(claim.get("essential")) is not bool:
            errors.append("essential exige booleano")
        if claim.get("status") != "PASS":
            blockers.append("alegação não conferida: " + str(cid))
    if not sources:
        blockers.append("apuração sem fontes")
    gaps = payload.get("gaps")
    if not isinstance(gaps, list) or not all(text(x) for x in gaps):
        errors.append("gaps deve ser lista de textos")
    elif gaps:
        blockers.extend(g for g in gaps if not (for_staging and g == "theme_review_pending"))
    if payload.get("durability") == "evergreen":
        maintenance = payload.get("maintenance")
        if not isinstance(maintenance, dict) or not all(text(maintenance.get(k)) for k in ("owner", "last_checked", "next_review", "reason", "triggers")):
            blockers.append("manutenção evergreen incompleta")
    if version == "editorial-workflow/2":
        blockers.extend(process_blockers(payload, for_staging=for_staging))
        if not for_staging:
            blockers.extend(presentation_blockers(payload))
    else:
        blockers.append("prontidão exige schema editorial-workflow/2; migrar metadados antigos")
    if not require_substantive:
        blockers.append("modo de auditoria histórica não libera prontidão ou exportação")
    if require_substantive or "substantive_review" in payload:
        blockers.extend(substantive_blockers(payload))
    reviews = package.get("reviews")
    valid_reviews = []
    if not isinstance(reviews, list):
        errors.append("reviews deve ser lista")
        reviews = []
    for review in reviews:
        if not isinstance(review, dict):
            errors.append("revisão inválida")
            continue
        if review.get("version_sha256") != current:
            blockers.append("revisão não corresponde à versão")
            continue
        checks = review.get("checks")
        if not isinstance(checks, dict) or set(checks) != CHECKS:
            blockers.append("revisão sem todos os critérios")
            continue
        passed = True
        for key, check in checks.items():
            if for_staging and key == "presentation" and isinstance(check, dict) and check.get("status") == "UNKNOWN" and text(check.get("evidence")):
                continue
            if not isinstance(check, dict) or check.get("status") not in {"PASS", "FAIL", "UNKNOWN", "NA"} or not text(check.get("evidence")):
                blockers.append("critério sem decisão/evidência: " + key)
                passed = False
            elif check["status"] not in {"PASS", "NA"} or (check["status"] == "NA" and key in {"facts", "contribution", "rights", "attribution", "presentation"}):
                blockers.append("critério não aprovado: " + key)
                passed = False
        if passed and review.get("mode") == "separate_context" and all(text(review.get(k)) for k in ("reviewer", "reference", "checked_at")):
            valid_reviews.append(review)
    if not valid_reviews:
        blockers.append("revisão separada da versão pendente")
    human = package.get("human_acceptance")
    if not isinstance(human, dict) or human.get("status") != "ACCEPTED" or human.get("version_sha256") != current or human.get("actor") != payload.get("author") or not text(human.get("reference")):
        blockers.append(HUMAN_PENDING)
    stage = package.get("stage")
    allowed_stages = STAGES | ({"presentation"} if version == "editorial-workflow/2" else set())
    if stage not in allowed_stages:
        errors.append("stage inválido")
    stage_blockers = ([b for b in blockers if b != HUMAN_PENDING]
                      if version == "editorial-workflow/2" else blockers)
    if stage == "ready" and stage_blockers:
        errors.append("ready declarado com pendências")
    return errors, blockers

def wordpress_request(package, snapshot, root):
    """API pública: mesma validação obrigatória do CLI antes de preparar request."""
    errors, blockers = evaluate(package, root, require_editorial_ready=True)
    if errors or any(b != HUMAN_PENDING for b in blockers) or package.get("stage") not in {"presentation", "ready"}:
        raise ValueError("exportação bloqueada: " + "; ".join(errors + blockers))
    return _format_wordpress_request(package["payload"], snapshot)


def _format_wordpress_request(payload, snapshot):
    """Prepara somente posts.update draft; snapshot é comparação local, não autenticação.

    Contrato: textos em payload; IDs nativos em payload.wordpress. Snapshot
    plano usa post_id, title/content/excerpt/slug, author, categories,
    featured_media e status. Não usar rendered como substituto de texto bruto.
    Timestamps declarados não comprovam atualidade e não são usados como gate.
    """
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot deve ser objeto")
    wordpress = payload.get("wordpress")
    if not isinstance(wordpress, dict):
        raise ValueError("payload.wordpress obrigatório")
    params = {"status": "draft"}
    for field in ("title", "content", "excerpt", "slug"):
        if field not in payload or not isinstance(payload[field], str):
            raise ValueError("payload." + field + " exige texto explícito")
        params[field] = payload[field]
    for field, source in (("post_id", "post_id"), ("author", "author_id"),
                          ("categories", "categories"), ("featured_media", "featured_media")):
        value = wordpress.get(source)
        if field == "categories":
            valid = isinstance(value, list) and all(type(x) is int and x > 0 for x in value)
        else:
            valid = type(value) is int and value > 0
        if not valid:
            raise ValueError("payload.wordpress." + source + " inválido/ausente")
        params[field] = value
    if str(params["post_id"]) != payload["article_id"]:
        raise ValueError("wordpress.post_id diverge de article_id")
    for field, value in params.items():
        if field not in snapshot or type(snapshot[field]) is not type(value) or snapshot[field] != value:
            raise ValueError("snapshot ausente/divergente: " + field)
        if field == "categories" and any(type(x) is not int for x in snapshot[field]):
            raise ValueError("snapshot categories exige IDs inteiros")
    # Snapshot usa post_id; a API posts.update recebe id.
    params["id"] = params.pop("post_id")
    return {"method": "posts.update", "params": params}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--require-ready", action="store_true")
    parser.add_argument("--require-editorial-ready", action="store_true",
                        help="exige processo v2 completo para apresentação; dispensa somente aceite humano")
    parser.add_argument("--wordpress-request", action="store_true",
                        help="emite apenas request posts.update draft offline; não concede aprovação")
    parser.add_argument("--wordpress-snapshot", type=Path,
                        help="snapshot JSON plano obrigatório para exportar; não prova autenticação ou frescor")
    args = parser.parse_args()
    if args.wordpress_request and args.wordpress_snapshot is None:
        parser.error("--wordpress-request exige --wordpress-snapshot PATH")
    if args.wordpress_snapshot is not None and not args.wordpress_request:
        parser.error("--wordpress-snapshot exige --wordpress-request")
    root = Path(__file__).resolve().parents[1]
    try:
        package = json.loads(args.package.read_text(encoding="utf-8"))
        errors, blockers = evaluate(package, root, require_editorial_ready=
                                    args.require_ready or args.require_editorial_ready or args.wordpress_request,
                                    require_substantive=True)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print(json.dumps({"result": "INVALID", "errors": [str(exc)]}, ensure_ascii=False),
              file=sys.stderr if args.wordpress_request else sys.stdout)
        return 2
    editorial_ready = (not errors and not [b for b in blockers if b != HUMAN_PENDING]
                       and package.get("schema_version") == "editorial-workflow/2"
                       and package.get("stage") in {"presentation", "ready"})
    ready = not errors and not blockers and package.get("stage") == "ready"
    if args.wordpress_request:
        if not editorial_ready or (args.require_ready and not ready):
            print(json.dumps({"errors": errors, "blockers": blockers,
                              "notice": "exportação bloqueada: prontidão exigida pendente"}, ensure_ascii=False), file=sys.stderr)
            return 2 if errors else 1
        try:
            snapshot = json.loads(args.wordpress_snapshot.read_text(encoding="utf-8"))
            request = wordpress_request(package, snapshot, root)
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            print(json.dumps({"errors": [str(exc)]}, ensure_ascii=False), file=sys.stderr)
            return 2
        print("Snapshot local: não prova autenticação recente nem atualidade remota; "
              "timestamps não certificam frescor. Aprovação deve ser fornecida fora deste request.", file=sys.stderr)
        print(json.dumps(request, ensure_ascii=False, indent=2))
        return 0
    print(json.dumps({"result": "INVALID" if errors else ("READY_RECORD" if ready else ("EDITORIAL_READY_RECORD" if editorial_ready else "INCOMPLETE")),
                      "errors": errors, "blockers": blockers,
                      "editorial_ready": editorial_ready,
                      "publication_authorized": False,
                      "notice": "Registros e trechos declarados; não autentica fontes, relevância, revisão ou aceite. Chamadas MCP diretas continuam fora deste gate."}, ensure_ascii=False, indent=2))
    return 2 if errors else (1 if ((args.require_ready and not ready) or
                                 (args.require_editorial_ready and not editorial_ready)) else 0)

if __name__ == "__main__":
    raise SystemExit(main())



