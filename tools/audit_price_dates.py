"""Inventário local de preços datados em reviews publicados. Somente leitura.

Uso: python tools/audit_price_dates.py

Não escreve no WordPress, não publica e não altera preços. Serve para decidir
quais capturas precisam ser refeitas com data nova.
"""
import json
import re
import urllib.request
from datetime import date, datetime

BASE = "https://conexotech.com.br/wp-json/wp/v2/review"


def main():
    url = BASE + "?per_page=50&_fields=date,title,link,content"
    with urllib.request.urlopen(url, timeout=20) as response:
        posts = json.load(response)

    hoje = date.today()
    linhas = []
    for post in posts:
        html = post.get("content", {}).get("rendered", "")
        texto = re.sub(r"<[^>]+>", " ", html)
        datas = sorted(set(re.findall(r"(\d{2}/\d{2}/\d{4})", texto)))
        if not datas:
            continue
        convertidas = []
        for valor in datas:
            try:
                dia, mes, ano = (int(x) for x in valor.split("/"))
                convertidas.append(date(ano, mes, dia))
            except ValueError:
                continue
        if not convertidas:
            continue
        antiga = min(convertidas)
        titulo = re.sub(r"<[^>]+>", "", post.get("title", {}).get("rendered", ""))
        linhas.append({
            "dias": (hoje - antiga).days,
            "data": antiga.isoformat(),
            "publicado": post.get("date", "")[:10],
            "titulo": titulo,
            "link": post.get("link", ""),
        })

    linhas.sort(key=lambda linha: -linha["dias"])
    print(f"Reviews com preço datado: {len(linhas)}")
    for linha in linhas:
        print(f"{linha['dias']:>4} dias | captura {linha['data']} | publicado {linha['publicado']}")
        print(f"      {linha['titulo'][:78]}")
        print(f"      {linha['link']}")


if __name__ == "__main__":
    main()
