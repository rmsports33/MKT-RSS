"""Posts sociais gerados pelo motor (Fase 3) — MKT-RSS / ConexoTech.

Fonte da verdade: Norma de Posts Sociais v1 (Fase 3,
conexo-os/docs/SOCIAL_POSTS_NORM_V1.md) e o Contrato Review v1 (Fase 0)
com as 5 decisões adotadas por Reinaldo em 10/12/2026:

- D1: método documental — "medido por [canal]", nunca "nós testamos".
- D2: nota pública 0-10; 0-100 só como índice interno de prontidão,
  nunca critério de publicação, nunca exibido como nota.
- D3: links internos até 3, só relevantes, sem quota mínima.
- D4: MKT-RSS é o executor canônico/publicador; ChatGPT/OpenCode só
  apoio/prévia, nunca publicam direto — nem no WordPress, nem em rede
  social.
- D5: review 100% documental permitido, com piso; abaixo do piso é
  ficha/guia, não review.

Regra central (Norma, Seção 0): post SÓ a partir de artigo publicado,
nunca com fato novo. O gerador recebe o texto do artigo publicado e
monta o post só com trechos desse texto, mais linhas fixas de modelo
(disclosure, método, CTA, nota, preço datado). Qualquer fato fora do
artigo bloqueia a geração (fail-closed).

O que este módulo NÃO faz:

- não publica em rede social (não há publicador instagram*.py /
  tiktok*.py nesta fase);
- não escreve no WordPress, não toca no Gate;
- não gera post sem artigo publicado;
- não gera para as redes da onda 2 (TikTok, X, YouTube, WhatsApp,
  LinkedIn) — recusado até decisão explícita.

Agendar ≠ publicar: `agendar_post` reutiliza `scheduler.py` +
`vault.py` e só agenda com autorização explícita E revisão humana por
versão. A publicação continua manual até a homologação (Fase 4).

Sem dependência fora da biblioteca padrão.
"""

import re
import unicodedata
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# Redes (Norma, Seções 2 e 3). Onda 1 ativa; onda 2 registrada, recusada.
# ---------------------------------------------------------------------------

REDES = {
    "instagram": {
        "ativa": True,
        "limite_caracteres": 2200,
        "link_no_corpo": False,
        "max_posts_per_day": 5,
        "imagem_obrigatoria": True,
        "max_hashtags": 10,
    },
    "pinterest": {
        "ativa": True,
        "limite_caracteres": 500,
        "link_no_corpo": True,
        "max_posts_per_day": 20,
        "imagem_obrigatoria": False,
        "max_hashtags": 10,
    },
    # Onda 2 — especificação parcial, geração recusada nesta fase.
    "tiktok": {
        "ativa": False,
        "limite_caracteres": 2200,
        "link_no_corpo": False,
        "max_posts_per_day": 10,
        "imagem_obrigatoria": False,
        "max_hashtags": 10,
    },
    "x": {
        "ativa": False,
        "limite_caracteres": 280,
        "link_no_corpo": True,
        "max_posts_per_day": 5,
        "imagem_obrigatoria": False,
        "max_hashtags": 5,
    },
    "youtube": {
        "ativa": False,
        "limite_caracteres": 5000,
        "link_no_corpo": True,
        "max_posts_per_day": 5,
        "imagem_obrigatoria": False,
        "max_hashtags": 10,
    },
    "whatsapp": {
        "ativa": False,
        "limite_caracteres": 4096,
        "link_no_corpo": True,
        "max_posts_per_day": 5,
        "imagem_obrigatoria": False,
        "max_hashtags": 0,
    },
    "linkedin": {
        "ativa": False,
        "limite_caracteres": 3000,
        "link_no_corpo": True,
        "max_posts_per_day": 1,
        "imagem_obrigatoria": False,
        "max_hashtags": 10,
    },
}

# Linhas fixas de modelo (não são fatos novos: não afirmam nada sobre o
# produto além do que a norma e o contrato já declaram).
DISCLOSURE_AFILIADO = "#publicidade — Este post tem links de afiliado. A ConexoTech pode receber comissão se você comprar por eles. Isso não altera o veredito."
LINHA_METODO = "Análise documental — sem teste em mãos."
CTA_SEM_LINK = "Link na bio — leia o review completo no site."
HASHTAG_MARCA = "#ConexoTech"

# Alegações de teste/medição/uso próprio que nunca entram num post
# documental (D1; mesma lista do review_contract.py). "medido por
# [canal]" NÃO está aqui: é a forma certa de atribuir medida de terceiro.
_FRASES_TESTE_PROPRIO = (
    "testamos",
    "testei",
    "nós testamos",
    "nos testamos",
    "medimos",
    "em nossos testes",
    "em nosso teste",
    "nossos testes",
    "assisti",
    "assistimos",
    "testado por nós",
    "testado por nos",
)

_RE_PRECO = re.compile(r"R\$\s*[\d.,]+")
_RE_NOTA = re.compile(r"(\d+(?:[.,]\d+)?)\s*/\s*10")
_RE_HASHTAG = re.compile(r"#([\wÀ-ÿ]+)")


def _norm(texto: str) -> str:
    """Normaliza para comparação de trechos: minúsculas, sem acento,
    pontuação e espaços colapsados. A checagem é por trecho, não por
    palavra — o fato precisa estar no artigo, não só as palavras."""
    if not texto:
        return ""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )
    sem_acento = sem_acento.lower()
    sem_acento = re.sub(r"[^a-z0-9]+", " ", sem_acento)
    return re.sub(r"\s+", " ", sem_acento).strip()


def _contem_trecho(texto_artigo: str, trecho: str) -> bool:
    """True se o trecho (normalizado) aparece no texto do artigo."""
    n_texto = _norm(texto_artigo)
    n_trecho = _norm(trecho)
    return bool(n_trecho) and n_trecho in n_texto


def _eh_url_conexotech(url: str) -> bool:
    if not isinstance(url, str) or not url:
        return False
    url = url.strip()
    return url.startswith("https://www.conexotech.com.br") or url.startswith(
        "https://conexotech.com.br"
    )


def _slug(titulo: str) -> str:
    palavras = [p for p in _norm(titulo).split(" ") if p]
    return "-".join(palavras[:6]) or "post"


def _formatar_nota(nota) -> str:
    return f"{float(nota):.1f}".replace(".", ",")


# ---------------------------------------------------------------------------
# Validação do artigo de origem (a entrada do gerador)
# ---------------------------------------------------------------------------

def validar_artigo_origem(artigo: dict) -> dict:
    """Valida a origem do post. Qualquer erro bloqueia a geração."""
    erros = []
    if not isinstance(artigo, dict):
        return {"ok": False, "erros": ["artigo de origem ausente ou inválido"]}
    if not (artigo.get("titulo") or "").strip():
        erros.append("artigo sem título")
    if not _eh_url_conexotech(artigo.get("url") or ""):
        erros.append("artigo sem URL válida do site (conexotech.com.br)")
    if not (artigo.get("texto") or "").strip():
        erros.append(
            "artigo sem texto publicado: post só existe a partir de "
            "artigo publicado, nunca sem ele"
        )
    if not (artigo.get("data_publicacao") or "").strip():
        erros.append("artigo sem data de publicação")
    nota = artigo.get("nota")
    if nota is not None:
        try:
            nota_f = float(nota)
        except (TypeError, ValueError):
            erros.append("nota do artigo inválida")
            nota_f = None
        else:
            if not 0 <= nota_f <= 10:
                erros.append(f"nota do artigo fora de 0-10: {nota}")
            elif _formatar_nota(nota_f) not in (artigo.get("texto") or ""):
                erros.append(
                    "nota do artigo não aparece no texto do artigo: "
                    "o post só repete a nota publicada"
                )
    preco = artigo.get("preco")
    if preco is not None:
        if not isinstance(preco, dict):
            erros.append("preço do artigo inválido")
        else:
            if not (preco.get("valor") or "").strip():
                erros.append("preço sem valor")
            if not (preco.get("data_captura") or "").strip():
                erros.append(
                    "preço sem data de captura: preço sem data não entra no post"
                )
            elif preco.get("valor") and preco["valor"] not in (artigo.get("texto") or ""):
                erros.append(
                    "preço do artigo não aparece no texto do artigo: "
                    "o post só repete o preço publicado e datado"
                )
    imagem = artigo.get("imagem")
    if imagem is not None:
        if not isinstance(imagem, dict) or not imagem.get("url"):
            erros.append("imagem do artigo inválida")
        # Direitos não confirmados NÃO bloqueiam o artigo em si: o post
        # só usa a imagem quando os direitos estão confirmados; rede que
        # exige imagem (Instagram) bloqueia na geração/validação.
    return {"ok": not erros, "erros": erros}


# ---------------------------------------------------------------------------
# Validação do post (vale para o gerado e para qualquer texto editado)
# ---------------------------------------------------------------------------

def _linhas_modelo(post_texto: str) -> set:
    """Índices das linhas que são modelo fixo, não fato do artigo."""
    linhas = post_texto.split("\n")
    modelo = set()
    for i, linha in enumerate(linhas):
        s = linha.strip()
        if not s:
            modelo.add(i)
        elif s.startswith("#publicidade"):
            modelo.add(i)
        elif s == LINHA_METODO:
            modelo.add(i)
        elif s == CTA_SEM_LINK:
            modelo.add(i)
        elif s.startswith("Leia o review completo:") or s.startswith("Leia a matéria completa:"):
            modelo.add(i)
        elif s.startswith("Nota editorial:") and s.endswith("/10."):
            modelo.add(i)
        elif s.startswith("Preço capturado:"):
            modelo.add(i)
        elif s.startswith("#") and _RE_HASHTAG.search(s):
            modelo.add(i)
    return modelo


def validar_post(post: dict, artigo: dict) -> dict:
    """Revalida um post contra o artigo de origem e a norma.

    Retorna {"ok": bool, "erros": [...]}. Qualquer erro bloqueia
    agendamento e publicação. Não publica nada.
    """
    erros = []
    if not isinstance(post, dict):
        return {"ok": False, "erros": ["post ausente ou inválido"]}
    rede = (post.get("rede") or "").lower()
    spec = REDES.get(rede)
    if spec is None:
        return {"ok": False, "erros": [f"rede desconhecida: {rede or '(vazia)'}"]}
    if not spec["ativa"]:
        return {
            "ok": False,
            "erros": [
                f"rede {rede} fora da primeira onda (Norma, Seção 2): "
                "geração recusada até decisão explícita"
            ],
        }
    origem = validar_artigo_origem(artigo)
    if not origem["ok"]:
        return {"ok": False, "erros": ["artigo de origem inválido: " + "; ".join(origem["erros"])]}

    texto = post.get("texto") or ""
    if not texto.strip():
        erros.append("post sem texto")
        return {"ok": False, "erros": erros}
    if len(texto) > spec["limite_caracteres"]:
        erros.append(
            f"post com {len(texto)} caracteres, acima do limite de "
            f"{spec['limite_caracteres']} da rede {rede}"
        )

    # Disclosure: visível desde o início quando há link de afiliado.
    tem_afiliado = bool(artigo.get("tem_link_afiliado"))
    primeira_linha = texto.split("\n", 1)[0].strip()
    if tem_afiliado and not primeira_linha.startswith("#publicidade"):
        erros.append(
            "post sem disclosure de afiliado na primeira linha: "
            "#publicidade visível desde o início é obrigatório"
        )

    # Link de volta para o artigo: sempre obrigatório; no corpo só onde
    # a rede permite link clicável.
    link_destino = post.get("link_destino") or ""
    if not link_destino:
        erros.append("post sem link de volta para o artigo")
    elif link_destino != (artigo.get("url") or ""):
        erros.append("link de volta diferente da URL do artigo de origem")
    if spec["link_no_corpo"]:
        if (artigo.get("url") or "") not in texto:
            erros.append(
                f"post no {rede} sem a URL do artigo no corpo"
            )
    else:
        if "http://" in texto or "https://" in texto:
            erros.append(
                f"post no {rede} com link no corpo: sem link clicável — "
                "use 'link na bio'"
            )
        if "link na bio" not in _norm(texto):
            erros.append(
                f"post no {rede} sem 'link na bio' no corpo"
            )

    # Imagem: obrigatória no Instagram; em qualquer rede, sem direitos
    # confirmados não há post.
    imagem = post.get("imagem")
    if spec["imagem_obrigatoria"] and not imagem:
        erros.append(f"post no {rede} sem imagem: imagem é obrigatória")
    if imagem:
        if not isinstance(imagem, dict) or not imagem.get("url"):
            erros.append("imagem do post inválida")
        elif not imagem.get("direitos_confirmados"):
            erros.append("imagem do post sem direitos confirmados")

    # D1: nenhuma alegação de teste próprio.
    n_texto = _norm(texto)
    for frase in _FRASES_TESTE_PROPRIO:
        if _norm(frase) in n_texto:
            erros.append(
                f"post com alegação de teste próprio ('{frase}'): "
                "método é documental, nunca 'nós testamos'"
            )

    # Preço: só o preço datado do artigo; nenhum outro valor monetário.
    # "R$ 2 mil" é expressão arredondada do próprio artigo, não preço
    # preciso: o regex a ignora quando seguida de "mil/milhões".
    precos = []
    for m in _RE_PRECO.finditer(texto):
        resto = texto[m.end():].lstrip().lower()
        if resto.startswith("mil"):
            continue
        precos.append(m.group(0))
    preco_artigo = artigo.get("preco") or {}
    for valor in precos:
        valor_norm = re.sub(r"\s+", "", valor)
        esperado = re.sub(r"\s+", "", preco_artigo.get("valor") or "")
        if not esperado or valor_norm != esperado:
            erros.append(
                f"post com preço '{valor}' fora do artigo ou sem data: "
                "preço só com fonte e data de captura"
            )
        elif (preco_artigo.get("data_captura") or "") not in texto:
            erros.append(
                f"post com preço '{valor}' sem a data de captura no texto"
            )

    # Nota: só a nota do artigo, em 0-10.
    for m in _RE_NOTA.finditer(texto):
        nota_txt = m.group(1).replace(",", ".")
        try:
            nota_f = float(nota_txt)
        except ValueError:
            erros.append(f"post com nota inválida: '{m.group(0)}'")
            continue
        if not 0 <= nota_f <= 10:
            erros.append(f"post com nota fora de 0-10: '{m.group(0)}'")
        elif artigo.get("nota") is None or abs(float(artigo["nota"]) - nota_f) > 0.001:
            erros.append(
                f"post com nota '{m.group(0)}' diferente da nota do artigo"
            )

    # Hashtags: só palavras do artigo/título (isoladas ou concatenadas,
    # ex.: #GalaxyA57), mais #ConexoTech e #publicidade (disclosure).
    # A checagem é sobre o texto sem espaços: a hashtag precisa ser um
    # trecho do título/texto, nunca palavra inventada.
    texto_sem_espacos = re.sub(
        r"\s+", "",
        _norm(f"{artigo.get('titulo') or ''} {artigo.get('texto') or ''}"),
    )
    for tag in _RE_HASHTAG.findall(texto):
        tag_norm = _norm(tag)
        if tag_norm in ("publicidade", "conexotech"):
            continue
        if tag_norm not in texto_sem_espacos:
            erros.append(
                f"hashtag '#{tag}' com palavra fora do artigo"
            )
    n_tags = len(_RE_HASHTAG.findall(texto))
    if n_tags > spec["max_hashtags"]:
        erros.append(
            f"post com {n_tags} hashtags, acima do máximo de "
            f"{spec['max_hashtags']} da rede {rede}"
        )

    # Fato novo: cada linha de conteúdo precisa estar no artigo.
    modelo = _linhas_modelo(texto)
    for i, linha in enumerate(texto.split("\n")):
        if i in modelo:
            continue
        conteudo = linha.strip().lstrip("•-–— ").strip()
        if not conteudo:
            continue
        if not _contem_trecho(artigo.get("texto") or "", conteudo):
            erros.append(
                f"linha fora do artigo (fato novo): '{conteudo[:80]}'"
            )

    return {"ok": not erros, "erros": erros}


# ---------------------------------------------------------------------------
# Geração (só a partir do artigo publicado)
# ---------------------------------------------------------------------------

def gerar_post(artigo: dict, rede: str, resumo: list, fatos: list,
               hashtags: list = None, versao: str = "v1") -> dict:
    """Gera um post a partir de um artigo publicado.

    `resumo`: 1 a 2 frases do artigo (trechos literais do texto).
    `fatos`: linhas de fato, cada uma trecho literal do texto do artigo.
    `hashtags`: sem '#' ou com '#', só palavras do artigo/título.
    Retorna {"ok": True, "post": {...}} ou {"ok": False, "erros": [...]}.
    O post nasce com status PENDING_HUMAN_REVIEW — nunca autoriza publicar.
    """
    rede = (rede or "").lower()
    spec = REDES.get(rede)
    if spec is None:
        return {"ok": False, "erros": [f"rede desconhecida: {rede or '(vazia)'}"]}
    if not spec["ativa"]:
        return {
            "ok": False,
            "erros": [
                f"rede {rede} fora da primeira onda (Norma, Seção 2): "
                "geração recusada até decisão explícita"
            ],
        }
    origem = validar_artigo_origem(artigo)
    if not origem["ok"]:
        return {"ok": False, "erros": origem["erros"]}

    erros = []
    texto_artigo = artigo.get("texto") or ""
    resumo = resumo or []
    fatos = fatos or []
    if not resumo or len(resumo) > 2:
        erros.append("resumo precisa de 1 a 2 frases do artigo")
    for frase in resumo:
        if not _contem_trecho(texto_artigo, frase):
            erros.append(f"resumo fora do artigo (fato novo): '{frase[:80]}'")
    for fato in fatos:
        if not _contem_trecho(texto_artigo, fato):
            erros.append(f"fato fora do artigo (fato novo): '{fato[:80]}'")
    tags = []
    for tag in (hashtags or []):
        limpa = (tag or "").strip().lstrip("#").strip()
        if not limpa:
            continue
        if " " in limpa or not re.fullmatch(r"[\wÀ-ÿ]+", limpa):
            erros.append(f"hashtag inválida: '{tag}'")
            continue
        tags.append(limpa)
    if erros:
        return {"ok": False, "erros": erros}

    linhas = []
    if artigo.get("tem_link_afiliado"):
        linhas.append(DISCLOSURE_AFILIADO)
    linhas.extend(resumo)
    for fato in fatos:
        linhas.append(f"• {fato}")
    if artigo.get("nota") is not None:
        linhas.append(f"Nota editorial: {_formatar_nota(artigo['nota'])}/10.")
    preco = artigo.get("preco")
    if preco:
        linhas.append(
            f"Preço capturado: {preco['valor']} em {preco['data_captura']}."
        )
    linhas.append(LINHA_METODO)
    if spec["link_no_corpo"]:
        genero = (artigo.get("genero") or "review").strip().lower()
        cta = "Leia o review completo" if genero == "review" else "Leia a matéria completa"
        linhas.append(f"{cta}: {artigo['url']}")
    else:
        linhas.append(CTA_SEM_LINK)
    todas_tags = list(dict.fromkeys(tags + ["ConexoTech"]))  # sem hashtag duplicada
    linhas.append(" ".join(f"#{t}" for t in todas_tags))

    texto = "\n".join(linhas)
    imagem_artigo = artigo.get("imagem")
    # A imagem só vai para o post com direitos confirmados. Sem direitos,
    # o post nasce sem imagem — e a rede que exige imagem bloqueia abaixo.
    imagem_post = imagem_artigo if (
        isinstance(imagem_artigo, dict) and imagem_artigo.get("direitos_confirmados")
    ) else None
    if spec["imagem_obrigatoria"] and imagem_post is None:
        return {
            "ok": False,
            "erros": [
                f"imagem sem direitos confirmados: sem direitos, não há post no {rede}"
            ],
        }
    post = {
        "id": f"social-{_slug(artigo.get('titulo') or 'post')}-{rede}-{versao}",
        "rede": rede,
        "texto": texto,
        "link_destino": artigo.get("url"),
        "imagem": imagem_post,
        "artigo_titulo": artigo.get("titulo"),
        "artigo_url": artigo.get("url"),
        "versao": versao,
        "status": "PENDING_HUMAN_REVIEW",
        "origem": "artigo_publicado",
    }
    check = validar_post(post, artigo)
    if not check["ok"]:
        return {"ok": False, "erros": check["erros"]}
    return {"ok": True, "post": post}


# ---------------------------------------------------------------------------
# Agendamento (agendar ≠ publicar; exige autorização explícita + revisão)
# ---------------------------------------------------------------------------

def agendar_post(post: dict, artigo: dict, rede: str, agendado_para: str = "",
                 autorizacao_explicita: bool = False, aprovacao: dict = None,
                 db_path: str = "") -> dict:
    """Agenda um post já gerado e revisado. Não publica nada.

    Exige: autorização explícita (True, não basta "agendar") e aprovação
    humana por versão (aprovacao com `revisor` e `versao` iguais aos do
    post). Respeita o limite diário da rede. A publicação continua
    manual até a homologação (Fase 4).
    """
    if not autorizacao_explicita:
        return {
            "ok": False,
            "erro": "agendamento recusado: exige autorização explícita "
                    "(agendar ≠ publicar; sem autorização não há agendamento)",
        }
    if not isinstance(aprovacao, dict) or not (aprovacao.get("revisor") or "").strip():
        return {
            "ok": False,
            "erro": "agendamento recusado: revisão humana obrigatória por "
                    "versão (falta o revisor)",
        }
    if not (aprovacao.get("versao") or "").strip():
        return {
            "ok": False,
            "erro": "agendamento recusado: revisão humana obrigatória por "
                    "versão (falta a versão revisada)",
        }
    if isinstance(post, dict) and aprovacao.get("versao") != post.get("versao"):
        return {
            "ok": False,
            "erro": "agendamento recusado: a versão revisada "
                    f"({aprovacao.get('versao')}) difere da versão do post "
                    f"({post.get('versao')})",
        }
    check = validar_post(post, artigo)
    if not check["ok"]:
        return {"ok": False, "erro": "post inválido: " + "; ".join(check["erros"])}

    rede = (rede or "").lower()
    spec = REDES.get(rede) or {}
    limite = spec.get("max_posts_per_day", 5)

    from mkt_flow_p0 import scheduler
    if db_path:
        scheduler.DB_PATH = Path(db_path)
    quando = agendado_para or datetime.now().isoformat()
    dia = quando[:10]
    try:
        vista = scheduler.get_calendar_view(f"{dia}T00:00:00", f"{dia}T23:59:59")
        ja = [p for p in vista.get("dias", {}).get(dia, [])
              if p.get("plataforma") == rede and p.get("status") == "agendado"]
        if len(ja) >= limite:
            return {
                "ok": False,
                "erro": f"limite diário da rede {rede} atingido "
                        f"({len(ja)}/{limite} em {dia})",
            }
    except Exception as exc:  # fail-closed: sem leitura do calendário, sem agendar
        return {"ok": False, "erro": f"não foi possível checar o limite diário: {exc}"}

    r = scheduler.schedule_post(
        content_id=post.get("id", ""),
        plataforma=rede,
        agendado_para=quando,
        campaign_id="",
        link_id="",
        identidade_id="",
    )
    r["ok"] = True
    r["publicacao"] = "manual — agendamento não publica (Fase 4 homologa)"
    r["revisor"] = aprovacao.get("revisor")
    r["versao"] = aprovacao.get("versao")
    return r
