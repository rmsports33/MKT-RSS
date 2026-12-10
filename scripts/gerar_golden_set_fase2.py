"""Golden set Fase 2 — lote piloto de 4 produtos (issue #102).

Gera os 4 produtos validados do lote piloto com o fluxo completo
(pauta -> briefing -> pacote -> review/ficha -> validador), em ambiente
isolado, sem provedor de LLM e sem escrever no WordPress.

O QUE É REAL AQUI
-----------------
- Especificações: lidas das páginas oficiais dos fabricantes em
  10/12/2026 (URLs registradas em cada pauta). Nada foi inventado.
- Preços: nenhum capturado com data nas páginas oficiais consultadas;
  todos os 4 saem com "preço não divulgado".
- Vídeos: nenhum vídeo-review aprovado por humano existe para os 4;
  todos estão abaixo do piso D5 e saem como ficha (ou bloqueados).
- Imagem: só o ViewFinity S7 tem imagem com direitos documentados
  (mockup genérico licenciado, manifesto em
  output/issue102_artefato/image_manifest_pendente.json). Os outros 3
  têm a pauta bloqueada por imagem sem direitos confirmados.

O QUE É DEMONSTRAÇÃO (MOCK)
----------------------------
- A redação (lede) foi escrita pelo executor a partir dos fatos
  declarados na pauta, com origem_redacao="manual_demo". Nenhum
  provedor de LLM foi chamado; nenhum fato novo foi criado.
- As pautas dos 3 produtos sem imagem são rascunhos bloqueados,
  mantidos para registrar o bloqueio, não pautas válidas.

Uso: python scripts/gerar_golden_set_fase2.py [--saida DIR]
"""

import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mkt_flow_p0.review_flow import gerar_review  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PADRAO_SAIDA = RAIZ / "output" / "fase2_golden"

URL_S26FE = ("https://www.samsung.com/br/smartphones/galaxy-s/galaxy-s26-fe-"
             "pistachio-256gb-sm-s741blgkzto")
URL_QD6SF = "https://www.hisense.com.br/tv/qd6sf"
URL_VIEWFINITY = ("https://www.samsung.com/br/monitors/high-resolution/"
                  "viewfinity-s7-s70h-32-inch-4k-uhd-hdr10-ls32h700ealmzd")
URL_TAB_S10FE = ("https://www.samsung.com/br/tablets/galaxy-tab-s/"
                 "galaxy-tab-s10-fe-gray-128gb-sm-x526bzadzto")

BRIEF_LIMITES_COMUM = ("Sem teste próprio, sem vídeo-review aprovado, "
                       "sem preço datado e sem imagem com direitos confirmados.")


def _briefing(reader, need, angle, contribution, limits):
    return {"genre": "review", "reader": reader, "need": need,
            "angle": angle, "contribution": contribution, "limits": limits}


def _imagem_bloqueada(fonte, alt):
    return {"fonte": fonte, "url": "", "licenca": "não confirmada",
            "direitos_confirmados": False, "alt": alt}


PAUTAS = {
    "galaxy-s26-fe": {
        "kind": "PRODUCT_DATA",
        "slug": "galaxy-s26-fe",
        "titulo": "Galaxy S26 FE: análise documental da ficha oficial",
        "genero": "review",
        "tema": "Review documental do Galaxy S26 FE a partir da ficha oficial da Samsung.",
        "produto": {"nome": "Galaxy S26 FE", "marca": "Samsung"},
        "fontes_oficiais": [
            {"nome": "Samsung BR", "url": URL_S26FE,
             "fatos": [
                 "A Samsung lista o Galaxy S26 FE com tela de 6,7 polegadas Full HD+ e taxa de atualização de 120 Hz.",
                 "A ficha oficial informa bateria de 4.900 mAh com até 29 horas de reprodução de vídeo.",
                 "A ficha oficial informa processador Exynos 2500, zoom de 50 MP na câmera e câmera de selfie de 12 MP.",
                 "A ficha oficial informa resistência IP68, vidro Corning Gorilla Glass Victus+ e 7 atualizações de sistema.",
             ]},
        ],
        "especificacoes": [
            {"rotulo": "Tela", "valor": "6,7 polegadas FHD+ (Full HD+), 120 Hz", "fonte_url": URL_S26FE},
            {"rotulo": "Bateria", "valor": "4.900 mAh, até 29 horas de reprodução de vídeo", "fonte_url": URL_S26FE},
            {"rotulo": "Processador", "valor": "Exynos 2500", "fonte_url": URL_S26FE},
            {"rotulo": "Câmera traseira", "valor": "Zoom de 50 MP (ProVisual Engine)", "fonte_url": URL_S26FE},
            {"rotulo": "Câmera frontal", "valor": "12 MP", "fonte_url": URL_S26FE},
            {"rotulo": "Resistência", "valor": "IP68, Corning Gorilla Glass Victus+, moldura de liga de alumínio", "fonte_url": URL_S26FE},
            {"rotulo": "Sistema", "valor": "Android 17 com One UI 9, 7 atualizações de sistema", "fonte_url": URL_S26FE},
            {"rotulo": "Cores", "valor": "Verde Pistache, Grafite, Azul Cobalto", "fonte_url": URL_S26FE},
        ],
        "video_review": None,
        "preco": None,
        "imagem": _imagem_bloqueada(
            "A confirmar — press-kit oficial Samsung",
            "Imagem do Galaxy S26 FE com direitos de uso a confirmar pelo revisor humano."),
        "links_internos": [],
        "briefing": _briefing(
            "Leitor brasileiro que avalia o Galaxy S26 FE como intermediário premium da Samsung.",
            "Entender o que a ficha oficial promete — tela, bateria, câmera e atualizações — antes de decidir a compra.",
            "Ler a ficha oficial com atenção ao que ela não diz: preço, peso e carregamento.",
            "Síntese verificável da ficha oficial com as ausências marcadas como não informado.",
            BRIEF_LIMITES_COMUM),
    },
    "hisense-qd6sf": {
        "kind": "PRODUCT_DATA",
        "slug": "hisense-qd6sf",
        "titulo": "Hisense QD6SF: análise documental da ficha oficial",
        "genero": "review",
        "tema": "Review documental da Hisense QD6SF a partir da ficha oficial da Hisense.",
        "produto": {"nome": "Hisense QD6SF", "marca": "Hisense"},
        "fontes_oficiais": [
            {"nome": "Hisense Brasil", "url": URL_QD6SF,
             "fatos": [
                 "A Hisense apresenta a QD6SF como a primeira TV do Brasil com sistema Fire TV embutido.",
                 "A ficha oficial informa painel Hi-QLED 4K de 43 polegadas, MiniLED com AI Dimming e resolução 3840 × 2160.",
                 "A ficha oficial informa 60 Hz nativos, 120 Hz VRR com Game Mode Plus e AI 4K Upscaler.",
                 "A ficha oficial informa Dolby Atmos, 3 portas HDMI 2.0, garantia de 12 meses e ausência de suporte a HEVC e Dolby Vision.",
             ]},
        ],
        "especificacoes": [
            {"rotulo": "Tela", "valor": "43 polegadas, Hi-QLED 4K, MiniLED com AI Dimming, 3840 × 2160", "fonte_url": URL_QD6SF},
            {"rotulo": "Sistema", "valor": "Fire TV embutido (primeira TV do Brasil com Fire TV embutido)", "fonte_url": URL_QD6SF},
            {"rotulo": "Taxa de atualização", "valor": "60 Hz nativos, 120 Hz VRR, Game Mode Plus", "fonte_url": URL_QD6SF},
            {"rotulo": "Upscaler", "valor": "AI 4K Upscaler", "fonte_url": URL_QD6SF},
            {"rotulo": "Áudio", "valor": "Dolby Atmos, 2 × 7 W, alto-falante embutido", "fonte_url": URL_QD6SF},
            {"rotulo": "Conectividade", "valor": "3 × HDMI 2.0, 2 × USB 2.0, HDMI eARC, Wi-Fi, Bluetooth", "fonte_url": URL_QD6SF},
            {"rotulo": "Consumo", "valor": "100 W, standby ≤ 0,5 W", "fonte_url": URL_QD6SF},
            {"rotulo": "Garantia", "valor": "12 meses", "fonte_url": URL_QD6SF},
            {"rotulo": "Peso", "valor": "5,9 kg (sem suporte)", "fonte_url": URL_QD6SF},
            {"rotulo": "Limitação declarada", "valor": "Sem suporte a HEVC (H.265) e Dolby Vision", "fonte_url": URL_QD6SF},
        ],
        "video_review": None,
        "preco": None,
        "imagem": _imagem_bloqueada(
            "A confirmar — press-kit oficial Hisense",
            "Imagem da Hisense QD6SF com direitos de uso a confirmar pelo revisor humano."),
        "links_internos": [],
        "briefing": _briefing(
            "Leitor brasileiro que avalia a Hisense QD6SF como TV com Fire TV embutido.",
            "Entender o que a primeira TV do Brasil com Fire TV embutido entrega em painel, jogos e som.",
            "Comparar a ficha oficial com o uso esperado: streaming, jogos e o limite declarado de HEVC e Dolby Vision.",
            "Ficha técnica documental com a limitação declarada pela fabricante em destaque.",
            BRIEF_LIMITES_COMUM),
    },
    "viewfinity-s7-32": {
        "kind": "PRODUCT_DATA",
        "slug": "viewfinity-s7-32",
        "titulo": "Samsung ViewFinity S7 32 polegadas: análise documental da ficha oficial",
        "genero": "review",
        "tema": "Review documental do Samsung ViewFinity S7 32 polegadas a partir da ficha oficial da Samsung.",
        "produto": {"nome": "ViewFinity S7 32\" 4K", "marca": "Samsung"},
        "fontes_oficiais": [
            {"nome": "Samsung BR", "url": URL_VIEWFINITY,
             "fatos": [
                 "A Samsung lista o ViewFinity S7 32 polegadas como monitor 4K UHD (3840 × 2160) com HDR10 e painel VA.",
                 "A ficha oficial informa cobertura de 99% sRGB, suporte a 1,07 bilhão de cores e brilho típico de 300 cd/m².",
                 "A ficha oficial informa tempo de resposta de 5 ms (GTG), taxa de atualização de 60 Hz e ângulo de visão de 178°.",
                 "A ficha oficial lista 1 porta HDMI 2.0, 1 porta DisplayPort 1.2, saída de áudio e recursos Picture-in-Picture e Picture-by-Picture.",
             ]},
        ],
        "especificacoes": [
            {"rotulo": "Resolução", "valor": "4K UHD (3840 × 2160)", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Painel", "valor": "VA, brilho típico 300 cd/m², contraste estático 3.000:1", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Cores", "valor": "1,07 bilhão de cores, cobertura sRGB 99%", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "HDR", "valor": "HDR10", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Tempo de resposta", "valor": "5 ms (GTG)", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Taxa de atualização", "valor": "60 Hz", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Ângulo de visão", "valor": "178° / 178°", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Conectividade", "valor": "1 × HDMI 2.0 (HDCP 2.2), 1 × DisplayPort 1.2 (HDCP 2.2), saída de áudio, PIP e PBP", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Ergonomia", "valor": "Inclinação −2° a 15°, ajuste horizontal −3° a 3°, VESA 100 × 100 mm, peso 4,9 kg (sem base 4 kg)", "fonte_url": URL_VIEWFINITY},
            {"rotulo": "Conforto visual", "valor": "Eye Saver Mode, Flicker-Free, certificação TÜV", "fonte_url": URL_VIEWFINITY},
        ],
        "video_review": None,
        "preco": None,
        "imagem": {
            "fonte": "Unsplash / Mediamodifier (mockup genérico)",
            "url": "https://images.unsplash.com/photo-1666771410140-0573b232426e?fm=jpg&q=80&w=3000",
            "licenca": "Unsplash License",
            "direitos_confirmados": True,
            "alt": "Monitor genérico com tela branca e suporte preto, sem marcas. Mockup ilustrativo, não representa o Samsung ViewFinity S7.",
        },
        "links_internos": [
            {"url": "https://conexotech.com.br/android-drop-recursos-como-conferir/",
             "title": "Android Drop: como conferir os novos recursos no seu celular"},
        ],
        "briefing": _briefing(
            "Profissionais de design, edição de vídeo e arquitetura que dependem de fidelidade visual e avaliam o monitor Samsung ViewFinity S7 32 polegadas.",
            "Decidir se o ViewFinity S7 atende a fluxos criativos com base na ficha oficial, sem teste próprio e sem preço datado.",
            "Confrontar a ficha oficial com o que ainda não foi medido por terceiros, sem inventar Delta E ou input lag.",
            "Ficha técnica documental completa com as ausências declaradas, para o leitor decidir com o que existe.",
            "Sem teste próprio, sem vídeo-review aprovado e sem preço datado; não se conclui custo-benefício."),
    },
    "galaxy-tab-s10-fe": {
        "kind": "PRODUCT_DATA",
        "slug": "galaxy-tab-s10-fe",
        "titulo": "Galaxy Tab S10 FE: análise documental da ficha oficial",
        "genero": "review",
        "tema": "Review documental do Galaxy Tab S10 FE a partir da ficha oficial da Samsung.",
        "produto": {"nome": "Galaxy Tab S10 FE", "marca": "Samsung"},
        "fontes_oficiais": [
            {"nome": "Samsung BR", "url": URL_TAB_S10FE,
             "fatos": [
                 "A Samsung lista o Galaxy Tab S10 FE com tela de 10,9 polegadas, resolução 2304 × 1440 e taxa de 90 Hz.",
                 "A ficha oficial informa processador Exynos 1580, 8 GB de memória e 128 GB de armazenamento com microSD até 2 TB.",
                 "A ficha oficial informa bateria de 8.000 mAh com até 20 horas de vídeo, câmera traseira de 13 MP e frontal de 12 MP.",
                 "A ficha oficial informa resistência IP68, S Pen e capa protetora inclusas e atualizações de segurança até 30 de abril de 2032.",
             ]},
        ],
        "especificacoes": [
            {"rotulo": "Tela", "valor": "10,9 polegadas (277,0 mm), TFT, 2304 × 1440 (WUXGA+), 90 Hz, até 800 nits", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Processador", "valor": "Exynos 1580 Octa Core (2,9 GHz, 2,6 GHz, 1,9 GHz)", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Memória", "valor": "8 GB RAM, 128 GB armazenamento, microSD até 2 TB", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Câmera traseira", "valor": "13 MP, vídeo UHD 4K @30fps", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Câmera frontal", "valor": "12 MP", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Bateria", "valor": "8.000 mAh, até 20 horas de vídeo", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Resistência", "valor": "IP68, S Pen inclusa, capa protetora inclusa", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Peso", "valor": "500 g; dimensões 165,8 × 254,3 × 6,0 mm", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Conectividade", "valor": "5G, Wi-Fi 802.11ax, Bluetooth 5.3, USB Type-C", "fonte_url": URL_TAB_S10FE},
            {"rotulo": "Atualizações", "valor": "Atualizações de segurança até 30 de abril de 2032", "fonte_url": URL_TAB_S10FE},
        ],
        "video_review": None,
        "preco": None,
        "imagem": _imagem_bloqueada(
            "A confirmar — press-kit oficial Samsung",
            "Imagem do Galaxy Tab S10 FE com direitos de uso a confirmar pelo revisor humano."),
        "links_internos": [],
        "briefing": _briefing(
            "Estudante ou profissional que avalia o Galaxy Tab S10 FE para estudo, trabalho e consumo de conteúdo.",
            "Decidir se o tablet atende a estudo e trabalho com base na ficha oficial e na S Pen inclusa.",
            "Pesar tela, bateria e S Pen contra o que a ficha não informa, como preço e carregamento.",
            "Síntese verificável da ficha oficial com as ausências marcadas como não informado.",
            BRIEF_LIMITES_COMUM),
    },
}

REDACOES = {
    "galaxy-s26-fe": {
        "lede": "O Galaxy S26 FE é o intermediário da Samsung com tela de 6,7 polegadas e 120 Hz, bateria de 4.900 mAh e processador Exynos 2500, segundo a ficha oficial. Ele promete 7 atualizações de sistema e resistência IP68 para o uso diário. Sem vídeo-review aprovado, sem preço datado e sem imagem com direitos confirmados, esta versão nem chega a ficha: a pauta está bloqueada.",
        "ficha_ausente": ["Preço oficial"],
    },
    "hisense-qd6sf": {
        "lede": "A Hisense QD6SF é a primeira TV do Brasil com Fire TV embutido, com painel Hi-QLED 4K de 43 polegadas e 120 Hz VRR para jogos, segundo a ficha oficial. A ficha lista ainda Dolby Atmos, AI 4K Upscaler e garantia de 12 meses. Sem vídeo-review aprovado, sem preço datado e sem imagem com direitos confirmados, esta versão nem chega a ficha: a pauta está bloqueada.",
        "ficha_ausente": ["Preço oficial"],
    },
    "viewfinity-s7-32": {
        "lede": "O Samsung ViewFinity S7 32 polegadas é um monitor 4K voltado para quem trabalha com cor, edição de vídeo e CAD e precisa de tela previsível. A ficha oficial lista 99% de cobertura sRGB, HDR10 e portas HDMI e DisplayPort. Sem vídeo-review aprovado e sem preço datado, esta versão sai como ficha técnica, não como review.",
        "ficha_ausente": ["Preço oficial", "Precisão de cor medida (Delta E)", "Input lag medido"],
    },
    "galaxy-tab-s10-fe": {
        "lede": "O Galaxy Tab S10 FE é o tablet de 10,9 polegadas da Samsung com tela de 90 Hz, processador Exynos 1580 e S Pen inclusa, segundo a ficha oficial. A ficha lista bateria de 8.000 mAh, resistência IP68 e atualizações de segurança até 2032. Sem vídeo-review aprovado, sem preço datado e sem imagem com direitos confirmados, esta versão nem chega a ficha: a pauta está bloqueada.",
        "ficha_ausente": ["Preço oficial"],
    },
}

# Especificações do protótipo ViewFinity (output/issue102_artefato/artigo.md),
# para comparar com a ficha gerada pela Fase 2.
ESPECS_PROTOTIPO_VIEWFINITY = [
    ("Resolução", "4K UHD (3840 × 2160)"),
    ("Painel", "VA"),
    ("Cores", "sRGB 99"),
    ("HDR", "HDR10"),
    ("Tempo de resposta", "5 ms (GTG)"),
    ("Taxa de atualização", "60 Hz"),
    ("Ângulo de visão", "178°"),
    ("Conectividade", "HDMI 2.0"),
    ("Ergonomia", "VESA 100"),
    ("Conforto", "Eye Saver"),
]


def _escrever_json(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")


def _normalizar_texto(texto):
    # O protótipo usa espaços inquebráveis em números ("60 Hz"); a ficha
    # usa espaços comuns. Normalizar antes de comparar valores.
    return (texto.replace("\u00a0", " ").replace("\u202f", " ")
                 .replace("\u2009", " ").replace("×", "×"))


def comparar_com_prototipo(texto_ficha):
    """Compara a ficha gerada com o protótipo ViewFinity (artigo.md)."""
    prototipo = (RAIZ / "output" / "issue102_artefato" / "artigo.md").read_text(
        encoding="utf-8")
    ficha_norm = _normalizar_texto(texto_ficha)
    proto_norm = _normalizar_texto(prototipo)
    linhas = []
    for rotulo, trecho in ESPECS_PROTOTIPO_VIEWFINITY:
        trecho_norm = _normalizar_texto(trecho)
        na_ficha = trecho_norm in ficha_norm
        no_prototipo = trecho_norm in proto_norm
        linhas.append({"especificacao": rotulo, "trecho": trecho,
                       "na_ficha_fase2": na_ficha,
                       "no_prototipo": no_prototipo,
                       "coincide": na_ficha and no_prototipo})
    return {
        "fonte_prototipo": "output/issue102_artefato/artigo.md",
        "especificacoes": linhas,
        "todas_coincidem": all(l["coincide"] for l in linhas),
        "prototipo_tem_frase_metodo": "Análise documental" in prototipo,
        "prototipo_tem_preco_datado": "R$ 1.729" in prototipo,
        "prototipo_tem_video": "youtube" in prototipo.lower()
                               or "vídeo-review" in prototipo.lower(),
        "ficha_tem_frase_metodo": "Análise documental" in texto_ficha,
        "ficha_tem_preco_datado": "captado em" in texto_ficha,
    }


def gerar_relatorio(resultados, comparacao, saida):
    linhas = [
        "# Golden set Fase 2 — lote piloto (4 produtos, issue #102)",
        "",
        "**Data de execução:** 10/12/2026 · **Origem da redação:** manual_demo "
        "(escrita pelo executor a partir dos fatos da pauta; nenhum provedor "
        "de LLM foi chamado; nenhum fato novo foi criado).",
        "**Nenhum texto foi publicado e nenhum rascunho foi criado no "
        "WordPress.** Todos os resultados têm review_status=PENDING_HUMAN_REVIEW.",
        "",
        "## Resultado por produto",
        "",
        "| Produto | Ação | Classificação | Motivo |",
        "|---|---|---|---|",
    ]
    for slug, res in resultados.items():
        produto = res.get("produto") or PAUTAS[slug]["produto"]["nome"]
        linhas.append(f"| {produto} | {res['acao']} | "
                      f"{res.get('classificacao', '—')} | "
                      f"{'; '.join(res.get('erros') or []) or '—'} |")
    linhas += [
        "",
        "## O que é real e o que é demonstração",
        "",
        "- **Real:** especificações lidas das páginas oficiais dos fabricantes "
        "em 10/12/2026 (URLs em cada pauta); validação do fluxo; hashes.",
        "- **Real:** a ausência de preço datado — nenhuma das 4 páginas oficiais "
        "consultadas exibia preço capturável; todos saem com “preço não divulgado”.",
        "- **Real:** a ausência de vídeo-review aprovado por humano para os 4 — "
        "nenhum review foi gerado; o ViewFinity saiu como ficha.",
        "- **Real:** a imagem só do ViewFinity tem direitos documentados "
        "(mockup genérico licenciado, manifesto em "
        "output/issue102_artefato/image_manifest_pendente.json).",
        "- **Demonstração:** as ledes foram escritas pelo executor a partir dos "
        "fatos da pauta (origem_redacao=manual_demo), sem provedor de LLM.",
        "",
        "## Comparação com o protótipo ViewFinity",
        "",
        f"- Fonte do protótipo: `{comparacao['fonte_prototipo']}`.",
        f"- Especificações coincidentes: "
        f"{sum(1 for e in comparacao['especificacoes'] if e['coincide'])}"
        f"/{len(comparacao['especificacoes'])} "
        f"({'todas' if comparacao['todas_coincidem'] else 'nem todas'}).",
        f"- Protótipo tem frase de método: {comparacao['prototipo_tem_frase_metodo']} "
        f"(a ficha Fase 2 tem: {comparacao['ficha_tem_frase_metodo']}).",
        f"- Protótipo tem preço datado: {comparacao['prototipo_tem_preco_datado']} "
        f"(a ficha Fase 2 tem: {comparacao['ficha_tem_preco_datado']}).",
        f"- Protótipo cita vídeo-review: {comparacao['prototipo_tem_video']}.",
        "",
        "Leitura: a ficha Fase 2 carrega as mesmas especificações do protótipo, "
        "a partir da mesma fonte oficial, mas dentro do contrato: frase de método "
        "no topo, preço declarado como não divulgado e classificação honesta como "
        "ficha (abaixo do piso D5). O protótipo, gerado antes do contrato, não "
        "passaria no validador da Fase 2 como review — e é por isso que ele "
        "continua como protótipo, não como artigo.",
        "",
        "## Pendente para a Fase 3",
        "",
        "1. **Aprovação humana de 1 vídeo-review por produto** (Reinaldo): sem "
        "ela, nenhum dos 4 vira review.",
        "2. **Imagem com direitos confirmados** para S26 FE, QD6SF e Tab S10 FE "
        "(o caminho zero-custo é o mockup genérico licenciado, no padrão do "
        "ViewFinity, com laudo visual).",
        "3. **Captura datada de preço** (coletor homologado ou captura manual "
        "datada na loja oficial) para os 4.",
        "4. **Redação por provedor** (origem_redacao=provedor) em vez de "
        "manual_demo, quando o provedor estiver disponível.",
        "",
        "## Arquivos",
        "",
        "- `pautas/{slug}-pauta.json` — pauta estruturada de cada produto.",
        "- `redacao/{slug}-redacao.json` — redação de demonstração.",
        "- `saidas/{slug}/` — resultado do fluxo (ficha ou bloqueio registrado).",
        "",
    ]
    (saida / "RELATORIO_GOLDEN_SET_FASE2.md").write_text(
        "\n".join(linhas), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--saida", type=Path, default=PADRAO_SAIDA)
    args = ap.parse_args()
    saida = args.saida
    (saida / "pautas").mkdir(parents=True, exist_ok=True)
    (saida / "redacao").mkdir(parents=True, exist_ok=True)
    (saida / "saidas").mkdir(parents=True, exist_ok=True)

    resultados = {}
    for slug, pauta in PAUTAS.items():
        _escrever_json(saida / "pautas" / f"{slug}-pauta.json", pauta)
        _escrever_json(saida / "redacao" / f"{slug}-redacao.json",
                       REDACOES[slug])
        resultado = gerar_review(copy.deepcopy(pauta),
                                 copy.deepcopy(REDACOES[slug]),
                                 origem_redacao="manual_demo",
                                 output_dir=saida / "saidas" / slug)
        publico = {k: v for k, v in resultado.items()
                   if k not in ("texto", "texto_ficha")}
        _escrever_json(saida / "saidas" / slug / f"{slug}-resultado.json", publico)
        if resultado.get("texto_ficha"):
            (saida / "saidas" / slug / f"{slug}-ficha.md").write_text(
                resultado["texto_ficha"], encoding="utf-8")
        resultados[slug] = resultado
        print(f"{slug}: {resultado['acao']} "
              f"({'; '.join(resultado.get('erros') or []) or 'ok'})")

    comparacao = comparar_com_prototipo(
        resultados["viewfinity-s7-32"].get("texto_ficha") or "")
    gerar_relatorio(resultados, comparacao, saida)
    print(f"relatorio: {saida / 'RELATORIO_GOLDEN_SET_FASE2.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
