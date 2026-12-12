"""Fase 2: candidatos via SearXNG local são descoberta pendente, nunca PASS."""
from mkt_flow_p0.editorial_identity import normalizar_fontes_complementares
from mkt_flow_p0.research_candidates import descobrir_fontes_candidatas

ORIGINAL = "https://tecnoblog.net/responde/como-usar-o-celular-como-webcam-no-computador"
TITULO = "Como usar o celular como webcam no PC"


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


def _getter_ok(url, params=None, timeout=None):
    assert url == "http://127.0.0.1:8888/search"
    assert params["format"] == "json" and timeout == 8
    return _Resp({"results": [
        {"title": "DroidCam: celular como webcam no PC",
         "url": "https://droidcam.app/",
         "content": "DroidCam transforma o celular em webcam por Wi-Fi local ou USB para chamadas e OBS."},
        {"title": "Receita de bolo de chocolate fácil",
         "url": "https://example.com/receita-de-bolo",
         "content": "Aprenda a receita completa de bolo de chocolate com cobertura."},
        {"title": "Como usar o celular como webcam no PC",
         "url": "https://tecnoblog.net/responde/como-usar-o-celular-como-webcam-no-computador",
         "content": "Guia do Tecnoblog sobre webcam com celular Android ou iPhone no computador."},
        {"title": "Como usar o celular como webcam",
         "url": "http://exemplo.com/sem-https",
         "content": "Conteúdo em http que deve ser rejeitado pela validação de URL."},
    ]})


def test_searxng_gera_candidato_pendente_utilizavel():
    p = descobrir_fontes_candidatas(
        TITULO, ORIGINAL, feed_urls={}, fetcher=lambda *a, **k: {"itens": []},
        searxng_url="http://127.0.0.1:8888", searxng_getter=_getter_ok)
    assert len(p["sources"]) == 1
    fonte = p["sources"][0]
    assert fonte["url"] == "https://droidcam.app/"
    assert "SearXNG" in fonte["name"]
    assert "NÃO verificadas" in fonte["facts"][0]
    # O candidato é aceito como insumo complementar (sempre PENDING_HUMAN_REVIEW)
    normalizadas = normalizar_fontes_complementares(p)
    assert normalizadas[0]["review_status"] == "PENDING_HUMAN_REVIEW"


def test_searxng_http_fora_de_loopback_e_rejeitado():
    chamadas = []

    def getter(url, params=None, timeout=None):
        chamadas.append(url)
        return _Resp({"results": []})

    p = descobrir_fontes_candidatas(
        TITULO, ORIGINAL, feed_urls={}, fetcher=lambda *a, **k: {"itens": []},
        searxng_url="http://busca.example.com:8888", searxng_getter=getter)
    assert p == {"sources": []}
    assert chamadas == []


class _GetterSobDemanda:
    """Falha ate o autostart ligar a flag; depois responde saude e busca."""

    def __init__(self):
        self.ligado = False
        self.chamadas = []

    def __call__(self, url, params=None, timeout=None):
        self.chamadas.append(url)
        if not self.ligado:
            raise ConnectionError("down")
        if url.endswith("/search"):
            return _Resp({"results": [
                {"title": "DroidCam: celular como webcam no PC",
                 "url": "https://droidcam.app/",
                 "content": "DroidCam transforma o celular em webcam por Wi-Fi local ou USB para chamadas e OBS."}]})
        return _Resp({})


def test_autostart_sobe_searxng_parado_quando_necessario():
    getter = _GetterSobDemanda()

    def ligar(base_url, getter_inner):
        getter.ligado = True
        return True

    p = descobrir_fontes_candidatas(
        TITULO, ORIGINAL, feed_urls={}, fetcher=lambda *a, **k: {"itens": []},
        searxng_url="http://127.0.0.1:8888", searxng_getter=getter,
        searxng_autostart=ligar)
    assert len(p["sources"]) == 1
    assert p["sources"][0]["url"] == "https://droidcam.app/"


def test_sem_autostart_nao_tenta_subir():
    getter = _GetterSobDemanda()
    ligou = []

    def ligar(base_url, getter_inner):
        ligou.append(True)
        return True

    p = descobrir_fontes_candidatas(
        TITULO, ORIGINAL, feed_urls={}, fetcher=lambda *a, **k: {"itens": []},
        searxng_url="http://127.0.0.1:8888", searxng_getter=getter,
        searxng_autostart=False)
    assert p == {"sources": []}
    assert ligou == []


def test_sem_searxng_preserva_comportamento_rss():
    p = descobrir_fontes_candidatas(
        TITULO, ORIGINAL, feed_urls={}, fetcher=lambda *a, **k: {"itens": []},
        searxng_url="", searxng_getter=_getter_ok)
    assert p == {"sources": []}
