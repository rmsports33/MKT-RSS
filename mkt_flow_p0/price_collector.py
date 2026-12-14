"""
mkt_flow_p0.price_collector — Coleta de preços em marketplaces (M04.17E).

Por que existe: o gate de valor (M04.17D) exige `price_history` com:
  - preço no formato que o gate lê (R$ X.XXX,XX)
  - data de captura válida (DD/MM/AAAA)
  - link do marketplace (fonte verificável)
  - vínculo inequívoco com o produto

Hoje o redator NÃO produz price_history — os coletores dele BLOQUEIAM
marketplaces, e no MKT-RSS o marketplaces.json não é usado por nenhum .py.

COBERTURA REAL: somente Shopee tem coleta automática autorizada hoje. O
proprietário NÃO tem acesso a Amazon nem Mercado Livre: os coletores deles
permanecem fail-closed e não devem ser planejados como fonte até nova
autorização. Nenhuma captura oficial pode ser declarada operacional só por
existir credencial.

Fontes:
  - Shopee Affiliate API (oficial, read-only) — PARTNER_ID/PARTNER_KEY.
  - Amazon e Mercado Livre: sem acesso do proprietário; nada é coletado.

Requisitos:
- Credenciais em variáveis de ambiente (.env / GitHub Secrets)
- Respeito a rate limits e ToS de cada marketplace
- Fallback claro: sem credencial = não coleta daquele marketplace
- Evidência persistida com rastreabilidade (sem expor segredos)
"""
import os
import json
import time
import hashlib
import logging
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional, List
from urllib.parse import urlparse

import requests

logger = logging.getLogger("price_collector")

# Única loja com coleta automática autorizada hoje. As demais ficam
# fail-closed mesmo que apareça credencial: sem acesso, sem fonte.
MARKETPLACES_COM_ACESSO = frozenset({"shopee"})

# --- Configuração de credenciais (lidas uma vez) ---------------------------

class _Credenciais:
    """Carrega credenciais do ambiente uma única vez."""
    
    def __init__(self):
        self.amazon = {
            "access_key": os.getenv("AMAZON_PA_API_ACCESS_KEY", "").strip(),
            "secret_key": os.getenv("AMAZON_PA_API_SECRET_KEY", "").strip(),
            "associate_tag": os.getenv("AMAZON_PA_API_ASSOCIATE_TAG", "").strip(),
            "region": os.getenv("AMAZON_PA_API_REGION", "BR").strip().upper(),
        }
        self.mercadolivre = {
            "app_id": os.getenv("MERCADOLIVRE_APP_ID", "").strip(),
            "client_secret": os.getenv("MERCADOLIVRE_CLIENT_SECRET", "").strip(),
        }
        # Variaveis de ambiente têm precedência; na ausência, arquivo privado.
        from mkt_flow_p0.shopee_credentials import carregar as carregar_shopee
        duraveis = carregar_shopee()
        self.shopee = {
            "partner_id": (os.getenv("SHOPEE_PARTNER_ID", "").strip()
                           or (duraveis[0] if duraveis else "")),
            "partner_key": (os.getenv("SHOPEE_PARTNER_KEY", "").strip()
                            or (duraveis[1] if duraveis else "")),
        }
    
    def tem_amazon(self) -> bool:
        return all(self.amazon.values())
    
    def tem_mercadolivre(self) -> bool:
        return all(self.mercadolivre.values())
    
    def tem_shopee(self) -> bool:
        return all(self.shopee.values())
    
    def marketplaces_disponiveis(self) -> List[str]:
        disp = []
        if self.tem_amazon(): disp.append("amazon")
        if self.tem_mercadolivre(): disp.append("mercadolivre")
        if self.tem_shopee(): disp.append("shopee")
        return [m for m in disp if m in MARKETPLACES_COM_ACESSO]


_CREDS = _Credenciais()


def _tem_credencial(marketplace: str) -> bool:
    return getattr(_CREDS, f"tem_{marketplace.lower()}")()


# --- Normalizadores ---------------------------------------------------------

def normalizar_preco(valor) -> str:
    """Converte apenas valores positivos BRL sem ambiguidade.

    Aceita 1234.56, "1234.56", "1.234,56" e "R$ 1.234,56".
    Nunca interpreta 1234.56 como 123456, nem aceita NaN/Infinity.
    """
    import re
    from decimal import Decimal, InvalidOperation
    if valor is None or isinstance(valor, bool):
        return ""
    if isinstance(valor, (int, float, Decimal)):
        raw = str(valor)
    elif isinstance(valor, str):
        raw = re.sub(r"^R\$\s*", "", valor.strip(), flags=re.IGNORECASE)
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?", raw):
            raw = raw.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"\d+(?:,\d{1,2})", raw):
            raw = raw.replace(",", ".")
        elif not re.fullmatch(r"\d+(?:\.\d{1,2})?", raw):
            return ""
    else:
        return ""
    try:
        d = Decimal(raw)
        if not d.is_finite() or d <= 0 or d >= Decimal("10000000"):
            return ""
        d = d.quantize(Decimal("0.01"))
        inteiro, centavos = f"{d:.2f}".split(".")
        grupos = []
        while inteiro:
            grupos.insert(0, inteiro[-3:])
            inteiro = inteiro[:-3]
        return "R$ " + ".".join(grupos) + "," + centavos
    except (InvalidOperation, ValueError):
        return ""


def normalizar_data_captura(valor) -> str:
    """'2026-09-01' -> '01/09/2026'. Data inexistente -> ''."""
    texto = str(valor or "").strip()
    if not texto:
        return ""
    texto = texto.split("T")[0].split(" ")[0]
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(texto, formato).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return ""


def _eh_url(valor) -> bool:
    return bool(re.match(r"^https?://", str(valor or "")))


# --- Persistência local de evidência ----------------------------------------

_DB_PATH = Path(__file__).parent / "price_evidence.sqlite"


def _init_db():
    import sqlite3
    con = sqlite3.connect(str(_DB_PATH))
    con.execute("""
        CREATE TABLE IF NOT EXISTS price_evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto TEXT NOT NULL,
            marketplace TEXT NOT NULL,
            preco_br TEXT NOT NULL,
            data_captura TEXT NOT NULL,
            url_oferta TEXT NOT NULL,
            url_canonica TEXT,
            payload_bruto TEXT,
            hash_evidencia TEXT NOT NULL,
            coletado_em TEXT NOT NULL,
            UNIQUE(produto, marketplace, hash_evidencia)
        )
    """)
    con.commit()
    con.close()


def _salvar_evidencia(
    produto: str,
    marketplace: str,
    preco_br: str,
    data_captura: str,
    url_oferta: str,
    payload_bruto: dict,
) -> bool:
    """Salva evidência no SQLite local. Retorna True se inseriu (não duplicado)."""
    import sqlite3
    _init_db()
    # Hash do conteúdo para deduplicação exata
    conteudo = f"{produto}|{marketplace}|{preco_br}|{data_captura}|{url_oferta}"
    hash_ev = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()[:16]
    
    con = sqlite3.connect(str(_DB_PATH))
    try:
        con.execute("""
            INSERT INTO price_evidence (produto, marketplace, preco_br, data_captura,
                                        url_oferta, url_canonica, payload_bruto, hash_evidencia, coletado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            produto, marketplace, preco_br, data_captura,
            url_oferta, urlparse(url_oferta).netloc if _eh_url(url_oferta) else "",
            json.dumps(payload_bruto, ensure_ascii=False),
            hash_ev,
            datetime.now().isoformat(timespec="seconds"),
        ))
        con.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        con.close()


# --- Coletores por marketplace ----------------------------------------------

def _coletar_amazon(asin: str) -> Optional[dict]:
    """Coleta preço via Amazon PA-API 5.0 (GetItems). Requer credenciais."""
    if not _CREDS.tem_amazon():
        return None
    # TODO: implementar chamada assinada PA-API 5.0 (GetItems)
    # Requer assinatura V4 AWS. Fora do escopo MVP sem credenciais.
    logger.debug("Amazon PA-API não implementada (sem credenciais ou SDK)")
    return None


def _coletar_mercadolivre(item_id: str) -> Optional[dict]:
    """Coleta preço via Mercado Livre API (Items). Requer credenciais."""
    if not _CREDS.tem_mercadolivre():
        return None
    # TODO: implementar OAuth2 Client Credentials + GET /items/{id}
    # Fora do escopo MVP sem credenciais.
    logger.debug("Mercado Livre API não implementada (sem credenciais)")
    return None


def _post_shopee_graphql(query: str):
    """POST assinado read-only; retorna nodes ou None (nunca loga segredo)."""
    if not _CREDS.tem_shopee():
        return None
    creds = _CREDS.shopee
    payload = json.dumps({"query": query}, ensure_ascii=False, separators=(",", ":"))
    timestamp = int(time.time())
    signature = hashlib.sha256(
        (str(creds["partner_id"]) + str(timestamp) + payload +
         str(creds["partner_key"])).encode("utf-8")
    ).hexdigest()
    headers = {
        "Authorization": (
            "SHA256 Credential=" + str(creds["partner_id"]) +
            ", Timestamp=" + str(timestamp) + ", Signature=" + signature
        ),
        "Content-Type": "application/json",
    }
    try:
        response = requests.post(
            "https://open-api.affiliate.shopee.com.br/graphql",
            data=payload.encode("utf-8"), headers=headers, timeout=15,
        )
        response.raise_for_status()
        result = response.json()
    except (requests.RequestException, ValueError):
        logger.warning("Shopee: consulta indisponível; nenhuma evidência aceita")
        return None
    if not isinstance(result, dict) or result.get("errors"):
        logger.warning("Shopee: erro GraphQL; nenhuma evidência aceita")
        return None
    container = (result.get("data") or {}).get("productOfferV2") or {}
    nodes = container.get("nodes") or []
    return nodes if isinstance(nodes, list) else None


def _normalizar_oferta_shopee(node):
    """Valida um node productOfferV2; preco incoerente ou URL invalida => None."""
    from datetime import timezone
    if not isinstance(node, dict) or not node.get("productName") or not node.get("shopName"):
        return None
    item_id = str(node.get("itemId") or "")
    shop_id = str(node.get("shopId") or "")
    if not item_id.isdigit() or not shop_id.isdigit():
        return None
    price_min, price_max, price_current = (
        normalizar_preco(node.get("priceMin")),
        normalizar_preco(node.get("priceMax")),
        normalizar_preco(node.get("price")),
    )
    if not price_min or not price_current or price_min != price_max or price_min != price_current:
        return None
    try:
        from decimal import Decimal
        numeric = Decimal(price_min[3:].replace(".", "").replace(",", "."))
    except Exception:
        return None
    url = str(node.get("productLink") or "")
    if not url.startswith("https://"):
        return None
    imagem = str(node.get("imageUrl") or "")
    from mkt_flow_p0.affiliate_block import validar_link_curto_afiliado
    oferta = str(node.get("offerLink") or "")
    return {
        "status": "VERIFICADO_API_OFICIAL", "nome": node["productName"],
        "vendedor": node["shopName"], "moeda": "BRL",
        "preco": str(numeric), "url": url,
        "link_curto": oferta if validar_link_curto_afiliado(oferta) else None,
        "imagem_url": imagem if imagem.startswith("https://") else None,
        "data_captura": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "origem": "api_oficial_shopee", "item_id": item_id,
        "shop_id": shop_id,
    }


def _texto_match(valor):
    import unicodedata
    texto = unicodedata.normalize("NFD", str(valor or ""))
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn").casefold()
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def _coletar_shopee(item_id: str, shop_id: str) -> Optional[dict]:
    """Consulta autenticada READ-ONLY por item/loja; ambiguidade => None.

    Retorna tambem link_curto (offerLink) quando e curto homologado.
    Nao gera shortlink, nao publica e nao escreve no WordPress.
    """
    if not _CREDS.tem_shopee():
        return None
    if not str(item_id).isdigit() or not str(shop_id).isdigit():
        return None
    query = ("{ productOfferV2(itemId: " + str(int(item_id)) +
             ", shopId: " + str(int(shop_id)) +
             ", page: 1, limit: 10) { nodes { itemId shopId productName "
             "productLink offerLink price priceMin priceMax shopName imageUrl } } }")
    nodes = _post_shopee_graphql(query)
    if nodes is None:
        return None
    matches = [
        n for n in nodes if isinstance(n, dict)
        and str(n.get("itemId")) == str(int(item_id))
        and str(n.get("shopId")) == str(int(shop_id))
    ]
    if len(matches) != 1:
        return None
    return _normalizar_oferta_shopee(matches[0])


def _buscar_ofertas_shopee(termo: str):
    if not _CREDS.tem_shopee() or not str(termo or "").strip():
        return []
    termo_limpo = str(termo).strip()[:200]
    query = ("{ productOfferV2(keyword: " +
             json.dumps(termo_limpo, ensure_ascii=False) +
             ", page: 1, limit: 10) { nodes { itemId shopId productName "
             "productLink offerLink price priceMin priceMax shopName imageUrl } } }")
    nodes = _post_shopee_graphql(query) or []
    ofertas = []
    for node in nodes:
        oferta = _normalizar_oferta_shopee(node)
        if oferta is not None:
            ofertas.append(oferta)
    return ofertas


def buscar_oferta_shopee_produto(termo_busca: str = "", nome_esperado: str = "",
                                 modelo: str = "") -> Optional[dict]:
    """Busca read-only por produto; retorna UMA oferta inequívoca ou None.

    Exige nome/modelo esperado contido no productName, preco unico e coerente
    e link curto homologado. Ambiguidade => None (nunca escolhe por chute).
    """
    termo = (modelo or nome_esperado or termo_busca or "").strip()
    if not termo:
        return None
    ofertas = _buscar_ofertas_shopee(termo)
    esperado = _texto_match(modelo or nome_esperado)
    if esperado:
        exatos = [o for o in ofertas if esperado in _texto_match(o["nome"])]
    else:
        exatos = ofertas
    com_link = [o for o in exatos if o.get("link_curto")]
    if len(com_link) == 1:
        return com_link[0]
    com_imagem = [o for o in com_link if o.get("imagem_url")]
    if len(com_imagem) == 1:
        return com_imagem[0]
    return None


# --- API pública ------------------------------------------------------------

def coletar_preco_produto(
    nome_produto: str,
    asin: Optional[str] = None,
    ml_item_id: Optional[str] = None,
    shopee_item_id: Optional[str] = None,
    shopee_shop_id: Optional[str] = None,
) -> dict:
    """Coleta preço do produto nos marketplaces configurados.
    
    Retorna dict com:
      - ok: bool
      - marketplace: str
      - preco_br: str (formato gate: R$ X.XXX,XX)
      - data_captura: str (DD/MM/AAAA)
      - url_oferta: str
      - marketplace: str
      - erro: str (se ok=False)
    """
    resultados = []
    erros = []
    
    # Amazon
    if asin and _CREDS.tem_amazon():
        r = _coletar_amazon(asin)
        if r:
            resultados.append({"marketplace": "amazon", **r})
        elif r is None:
            erros.append("amazon: credenciais configuradas mas coleta não implementada")
        else:
            erros.append("amazon: falha na coleta")
    elif asin:
        erros.append("amazon: ASIN fornecido mas credenciais não configuradas")
    
    # Mercado Livre
    if ml_item_id and _CREDS.tem_mercadolivre():
        r = _coletar_mercadolivre(ml_item_id)
        if r:
            resultados.append({"marketplace": "mercadolivre", **r})
        elif r is None:
            erros.append("mercadolivre: credenciais configuradas mas coleta não implementada")
        else:
            erros.append("mercadolivre: falha na coleta")
    elif ml_item_id:
        erros.append("mercadolivre: item_id fornecido mas credenciais não configuradas")
    
    # Shopee
    if shopee_item_id and shopee_shop_id and _CREDS.tem_shopee():
        r = _coletar_shopee(shopee_item_id, shopee_shop_id)
        if r:
            resultados.append({"marketplace": "shopee", **r})
        elif r is None:
            erros.append("shopee: credenciais configuradas mas coleta não implementada")
        else:
            erros.append("shopee: falha na coleta")
    elif shopee_item_id or shopee_shop_id:
        erros.append("shopee: IDs fornecidos mas credenciais não configuradas")
    
    if not resultados:
        return {"ok": False, "erros": erros or ["nenhum marketplace configurado com credenciais válidas"]}
    
    # Nunca transformar o horário da execução em "data capturada":
    # a evidência deve trazer data, produto, vendedor e fonte confirmados.
    r = resultados[0]
    if (not isinstance(r, dict)
            or r.get("status") not in ("VERIFICADO_NA_PAGINA", "VERIFICADO_API_OFICIAL")
            or r.get("nome") != nome_produto
            or not str(r.get("vendedor") or "").strip()
            or r.get("moeda") != "BRL"):
        return {"ok": False, "erro": "fonte_produto_variante_ou_vendedor_nao_verificado"}
    preco_br = normalizar_preco(r.get("preco"))
    data_captura = normalizar_data_captura(r.get("data_captura"))
    url_oferta = r.get("url") or r.get("link") or ""
    if (not preco_br or not data_captura or not isinstance(url_oferta, str)
            or not url_oferta.startswith("https://")):
        return {"ok": False, "erro": "preco_data_ou_url_nao_verificados"}

    # Salva evidência local
    payload_bruto = {k: v for k, v in r.items() if k not in ("preco", "data", "url", "link")}
    _salvar_evidencia(
        produto=nome_produto,
        marketplace=r.get("marketplace", "desconhecido"),
        preco_br=preco_br,
        data_captura=data_captura,
        url_oferta=url_oferta,
        payload_bruto=payload_bruto,
    )
    
    return {
        "ok": True,
        "marketplace": r.get("marketplace"),
        "preco_br": preco_br,
        "data_captura": data_captura,
        "url_oferta": url_oferta,
    }


def auditar_precos_para_comparativo(modelos: list, price_history: dict) -> dict:
    """Valida se o price_history tem evidências suficientes para o gate.
    
    Não faz coleta — apenas valida o que já existe.
    Retorna estrutura compatível com comparativo_flow.auditar_precos.
    """
    # Reusa a lógica do comparativo_flow.auditar_precos
    from mkt_flow_p0.comparativo_flow import auditar_precos
    return auditar_precos(modelos, price_history)


def gerar_price_history_para_modelos(modelos: list, marketplace: str = "amazon") -> dict:
    """Helper para gerar price_history a partir de modelos com ASIN/ML_ID.
    
    Útil para testes e para o redator chamar antes de gerar o comparativo.
    
    Retorna price_history no formato esperado pelo contrato:
    {nome_produto: [{"data": "DD/MM/AAAA", "preco": "R$ X.XXX,XX", "fonte": "url"}]}
    """
    ph = {}
    for modelo in modelos:
        if not isinstance(modelo, dict):
            continue
        nome = (modelo.get("nome") or "").strip()
        if not nome:
            continue
        # Mapeia identificadores
        asin = modelo.get("asin")
        ml_id = modelo.get("ml_item_id") or modelo.get("ml_id")
        shopee_item = modelo.get("shopee_item_id") or modelo.get("shopee_item")
        shopee_shop = modelo.get("shopee_shop_id") or modelo.get("shopee_shop")
        
        r = coletar_preco_produto(nome, asin=asin, ml_item_id=ml_id, 
                                  shopee_item_id=modelo.get("shopee_item_id"),
                                  shopee_shop_id=modelo.get("shopee_shop_id"))
        if r.get("ok"):
            ph[nome] = [{
                "data": r["data_captura"],
                "preco": r["preco_br"].replace("R$ ", ""),  # salva sem R$ no histórico
                "fonte": r["url_oferta"],
            }]
    return ph


# --- CLI --------------------------------------------------------------------

def _main_cli(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Coleta de preço em marketplaces (M04.17E).")
    ap.add_argument("--produto", required=True, help="Nome do produto")
    ap.add_argument("--asin", help="ASIN Amazon")
    ap.add_argument("--ml-id", dest="ml_id", help="Item ID Mercado Livre")
    ap.add_argument("--shopee-id", dest="shopee_id", help="Item ID Shopee")
    ap.add_argument("--shopee-shop", dest="shopee_shop", help="Shop ID Shopee")
    args = ap.parse_args(argv)
    
    r = coletar_preco_produto(args.produto, asin=args.asin, ml_item_id=args.ml_id,
                              shopee_item_id=args.shopee_id, shopee_shop_id=args.shopee_shop)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    import sys
    sys.exit(_main_cli())


# Importações tardias para evitar dependência circular
import re
import sqlite3
from datetime import datetime
from urllib.parse import urlparse
from typing import Optional
import json