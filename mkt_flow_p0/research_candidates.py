"""Pesquisa COMPLEMENTAR por RSS: somente candidatos, nunca facts certificados.

Reusa FEEDS_PADRAO e fetch_feed existentes; nao consulta novo provedor,
nao inventa citações nem atribui veracidade automatica aos excerpts.
"""
import html
import os
import re
from urllib.parse import urlsplit

from mkt_flow_p0.related_posts import _tokens


def _mesmo_site_feed(url, feed_url):
    if not isinstance(url, str):
        return False
    try:
        u, f = urlsplit(url), urlsplit(feed_url)
        base = (f.hostname or "").removeprefix("www.")
        host = u.hostname or ""
        return (u.scheme == "https" and u.username is None and u.password is None
                and u.port in (None, 443) and not u.fragment
                and bool(base) and bool(u.path.strip("/"))
                and (host == base or host.endswith("." + base)))
    except ValueError:
        return False


def _resumo_pendente(text):
    if not isinstance(text, str):
        return ""
    clean = html.unescape(re.sub(r"<[^>]+>", " ", text))
    clean = re.sub(r"\s+", " ", clean).strip()[:340]
    return ("Resumo pendente de apuração (alegações NÃO verificadas): " + clean
            if len(clean) >= 20 else "")


def _url_https_valida(url):
    if not isinstance(url, str) or not url or len(url) > 2048:
        return False
    try:
        u = urlsplit(url)
        return (u.scheme == "https" and bool(u.hostname) and "." in u.hostname
                and not u.username and not u.password and u.port in (None, 443)
                and not u.fragment and not u.hostname.endswith("."))
    except ValueError:
        return False


def _searxng_disponivel(getter, base) -> bool:
    for caminho in ("/healthz", "/"):
        try:
            resp = getter(base + caminho, timeout=2)
            if getattr(resp, "status_code", 200) == 200:
                return True
        except Exception:
            continue
    return False


def _subir_searxng_local(base, getter) -> bool:
    """Sobe o container local via compose do repo e aguarda a saúde."""
    import subprocess
    from pathlib import Path

    compose = Path(__file__).resolve().parents[1] / "infra" / "searxng" / "docker-compose.yml"
    if not compose.exists():
        return False
    try:
        r = subprocess.run(["docker", "compose", "-f", str(compose), "up", "-d"],
                           capture_output=True, text=True, timeout=180)
    except Exception:
        return False
    if r.returncode != 0:
        return False
    import time as _time
    for _ in range(6):
        if _searxng_disponivel(getter, base):
            return True
        _time.sleep(5)
    return False


def _candidatos_searxng(titulo, url_original, limite, seen_hosts, *,
                        base_url=None, http_get=None, autostart=None):
    """Candidatos via SearXNG local (Fase 2): descoberta, nunca aprovação.

    Só roda com CONEXO_SEARXNG_URL configurada; http só em loopback.
    Sob demanda: com CONEXO_SEARXNG_AUTOSTART=1 (ou autostart injetado),
    se o servidor estiver parado ele é subido via compose do repo e a
    busca é refeita; qualquer falha retorna [] e preserva o caminho RSS.
    """
    base = (base_url if base_url is not None
            else os.getenv("CONEXO_SEARXNG_URL", "") or "").rstrip("/")
    if not base or limite <= 0:
        return []
    try:
        u = urlsplit(base)
    except ValueError:
        return []
    loopback = u.hostname in ("127.0.0.1", "localhost", "::1")
    if (u.scheme not in ("http", "https") or not u.hostname or u.username or u.password
            or (u.scheme == "http" and not loopback)):
        return []
    getter = http_get
    if getter is None:
        import requests as _rq
        getter = _rq.get
    ligar = autostart
    if ligar is None:
        ligar = os.getenv("CONEXO_SEARXNG_AUTOSTART", "") == "1"
    if ligar:
        if not _searxng_disponivel(getter, base):
            try:
                subiu = ligar(base, getter) if callable(ligar) else _subir_searxng_local(base, getter)
            except Exception:
                subiu = False
            if not subiu:
                return []
    try:
        resp = getter(base + "/search",
                      params={"q": titulo, "format": "json", "pageno": "1"},
                      timeout=8)
        data = resp.json() if hasattr(resp, "json") else {}
    except Exception:
        return []
    resultados = data.get("results") if isinstance(data, dict) else None
    if not isinstance(resultados, list):
        return []
    try:  # heartbeat p/ o plugin do OpenCode saber que houve uso recente
        from datetime import datetime, timezone
        from pathlib import Path as _Path
        _hb = _Path(__file__).resolve().parents[1] / "output" / ".searxng_last_use"
        _hb.parent.mkdir(parents=True, exist_ok=True)
        _hb.write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")
    except Exception:
        pass
    source_host = (urlsplit(url_original or "").hostname or "").removeprefix("www.")
    terms = _tokens(titulo)
    vistos = set(seen_hosts)
    selecoes = []
    for item in resultados:
        if len(selecoes) >= limite:
            break
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not _url_https_valida(url) or url == url_original:
            continue
        host = urlsplit(url).hostname or ""
        base_host = host.removeprefix("www.")
        if not base_host or base_host == source_host or host in vistos:
            continue
        cand = _tokens(item.get("title") or "")
        shared = terms & cand
        if len(shared) < 2 or len(shared) / max(1, min(len(terms), len(cand))) < 0.50:
            continue
        raw = _resumo_pendente(item.get("content") or item.get("resumo") or "")
        if not raw:
            continue
        vistos.add(host)
        selecoes.append({
            "name": f"{base_host} via SearXNG (pendente de apuração)"[:100],
            "url": url, "facts": [raw],
        })
    return selecoes


def descobrir_fontes_candidatas(titulo, url_original, *, fonte_original="",
                               feed_urls=None, fetcher=None, max_feeds=3,
                               limite=2, searxng_url=None, searxng_getter=None,
                               searxng_autostart=None):
    """Select up to two independently sourced candidate excerpts by title.

    Structural overlap is only a discovery heuristic. Human verification must
    distinguish corroboration from multiple outlets repeating the same report.
    """
    if not 1 <= max_feeds <= 4 or not 1 <= limite <= 2:
        raise ValueError("limite de pesquisa fora do escopo")
    if feed_urls is None or fetcher is None:
        from mkt_flow_p0.rss_ingestor import FEEDS_PADRAO, fetch_feed
        feed_urls = FEEDS_PADRAO if feed_urls is None else feed_urls
        fetcher = fetch_feed if fetcher is None else fetcher
    if not isinstance(feed_urls, dict):
        raise ValueError("feeds inválidos")
    source_host = urlsplit(url_original or "").hostname
    terms = _tokens(titulo)
    if not terms or not source_host:
        return {"sources": []}
    selections, seen_sites, visited_feeds = [], set(), 0
    for name, feed_url in feed_urls.items():
        if visited_feeds >= max_feeds or len(selections) >= limite:
            break
        host = urlsplit(feed_url).hostname
        if (not isinstance(name, str) or not isinstance(feed_url, str)
                or not host or host == source_host
                or host.removeprefix("www.") == source_host.removeprefix("www.")):
            continue
        visited_feeds += 1
        try:
            outcome = fetcher(feed_url, fonte=name, max_items=8, timeout=8)
        except (ValueError, TypeError, OSError):
            continue
        if not isinstance(outcome, dict) or not isinstance(outcome.get("itens"), list):
            continue
        best = None
        for item in outcome["itens"][:8]:
            if not isinstance(item, dict):
                continue
            url, heading = item.get("link"), item.get("titulo")
            if not _mesmo_site_feed(url, feed_url) or url == url_original:
                continue
            candidate = _tokens(heading)
            shared = terms & candidate
            if len(shared) < 2 or len(shared)/max(1,min(len(terms),len(candidate))) < 0.50:
                continue
            raw = _resumo_pendente(item.get("resumo"))
            if not raw:
                continue
            score = len(shared)
            if best is None or score > best[0]:
                best = (score, url, raw)
        if best is not None and host not in seen_sites:
            seen_sites.add(host)
            selections.append({"name": name[:100] + " (RSS pendente de apuração)",
                               "url": best[1], "facts": [best[2]]})
    if len(selections) < limite:
        try:
            selections.extend(_candidatos_searxng(
                titulo, url_original, limite - len(selections), seen_sites,
                base_url=searxng_url, http_get=searxng_getter,
                autostart=searxng_autostart))
        except Exception:
            pass  # SearXNG é complemento opcional; nunca derruba o caminho RSS
    return {"sources": selections}
