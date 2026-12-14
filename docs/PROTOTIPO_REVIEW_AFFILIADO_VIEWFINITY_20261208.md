# Protótipo — review com afiliado transparente (ViewFinity S7)

**Data:** 08/12/2026 · **Escopo:** material de análise para decisão do proprietário.
Nenhuma alteração no artigo publicável, nenhuma publicação, nenhuma credencial usada.

> **Atualização — decisão do proprietário (11/12/2026):** links curtos reais
> de afiliado estão adotados quando fornecidos por programa oficial/API ou
> evidência salva. Placeholder fica apenas como pendência em rascunho.
> As menções antigas a placeholder permanente neste documento estão superadas.

## 1. O que fizemos até aqui (linha de base)

O artefato do ViewFinity S7 já passou pelo motor MKT-RSS e está em
`outputs/issue102_artefato/`:

- texto gerado pelo motor, com `producer=mkt_rss`, `origin.kind=QUEUED_RSS`, `generation_status=PASS`
- `content_sha256 = 73b6ade7...` vinculado ao texto
- 8 afirmações ligadas a trechos literais de uma fonte primária (Samsung)
- contrato editorial `EVIDENCIAS_ESTRUTURADAS`
- 3 links internos publicados no ConexoTech
- capa mockup licenciada (Unsplash/Mediamodifier), sem marcas, laudo visual assinado
- `seo_preflight: SEM_ALERTAS`
- `publication_authorized: false`, `wordpress_written: false`

Falta: **revisão factual/humana e aceite da versão**. Este protótipo acrescenta o
formato de monetização, sem mexer no veredito.

## 2. Pesquisa em sites de referência

### Internacionais

| Site | Prática encontrada (fonte lida) |
|------|--------------------------------|
| **Wirecutter** (NYT) | Testa exaustivamente, recomenda com base em evidência; recebe comissão por links de afiliado, mas a recomendação vem do teste, não da comissão |
| **Tech Advisor** (`/about/affiliate-link-policy`) | "This does not affect our editorial independence, or how we review the products we recommend." Links gerados automaticamente; jornalistas **não sabem** quanto recebem; amostras são empréstimo, devolvidas; sem pré-condição de review; fabricante não lê antes de publicar |
| **Tom's Hardware** | "We subject every product we review to a rigorous set of quantifiable tests" — metodologia explícita, bench próprio |
| **Tom's Guide** (`/reference/how-we-test`) | "We look at what the manufacturer claims and, to the best of our ability, we test the accuracy of those claims" — testar a claim, não repeti-la |
| **FTC (EUA)** | "Clear and conspicuous" = difícil de não ver; disclosure perto da recomendação/link |

### Nacionais

| Site | Prática encontrada (fonte lida) |
|------|--------------------------------|
| **Tecnoblog** (`/sobre/`) | "Nossas análises de produtos **não são pagas**. Marcas não aprovam e não alteram nossos vereditos." / "Publicitário é sempre identificado (Publieditorial)" / "Testamos cada dispositivo no mundo real" / "O interesse do leitor é o único que pauta nossa redação" |
| **Canaltech** | referência interna já registrada em `docs/EDITORIAL_REFERENCE_CANALTECH_S26FE_20261110.md`: tese explícita, evidência rastreável, consequência prática, trade-offs, veredito condicionado |
| **Regra MKT-RSS** | `pesquisa-conexotech`: níveis A–E, contras reais, preço com data, placeholder de link, disclosure visível |

**Padrão convergente:** independência é demonstrada por (1) metodologia pública,
(2) veredito condicionado, (3) contras presentes, (4)ativação de afiliado **depois**
da análise e (5) transparência do relacionamento comercial.

## 3. O que NÃO copiar

- ❌ Estrutura ou texto de terceiros (referência écritério, não molde)
- ❌ "Teste próprio" que não executamos — o ViewFinity não foi testado pelo ConexoTech
- ❌ Benchmark, foto de bancada, autonomia ou posse que não existem
- ❌ Preço de vitrine sem data e variante
- ❌ marca no lugar de metodologia

## 4. Modelo próprio do ConexoTech (proposta)

A identidade do projeto permite um formato próprio, não uma cópia:

### Bloco 1 — Abertura com problema do leitor
"Quem trabalha com cor ou edição precisa de tela previsível; especificações bonitas não bastam sem dados de calibração."

### Bloco 2 — Tese condicionada
"O ViewFinity S7 entrega 4K, 99% sRGB e portas HDMI/DP; **não há ainda medição independente de Delta E nem de input lag** — a recomendação depende disso."

### Bloco 3 — Evidência por afirmação
Cada especificação vem da fonte oficial lida em 07/12, com trecho literal no contrato editorial. Nada de teste próprio inventado.

### Bloco 4 — Consequência prática
O que muda para design, vídeo, CAD; o que não muda para jogos; o que depende de calibração.

### Bloco 5 — Trade-offs e perfil de leitor
Para quem compensa; para quem não compensa; o que inverteria o veredito (medição de cor, input lag, preço real).

### Bloco 6 — Indicação com monetização declarada (novo)

```
## Indicação do produto

Para quem se enquadra no perfil acima, veja a oferta atual:
[LINK AFILIADO: loja — produto]

A ConexoTech pode receber comissão se você comprar por este link.
Isso não altera o veredito acima: as ressalvas e os contras continuam válidos.
Preço conferido em DD/MM/AAAA, variante 32", mercado BR. Sem medição própria.
```

Regras do bloco:
- vem **depois** da análise, nunca antes
- link é placeholder (skill `pesquisa-conexotech`), nunca URL real de afiliado
- disclosure visível, junto do link (FTC/Boas práticas)
- preço com data, mercado e variante; se não houver preço verificado, dizer isso
- foto do produto, quando houver, entra **aqui** como figura (`affiliate_program_image`), não como capa

### Bloco 7 — Fechamento proporcional
Veredito condicionado aos fatos, sem elogio vago, sem condenação absoluta.

## 5. Onde a monetização entra (e onde não entra)

| Elemento | Papel |
|----------|-------|
| Veredito | 100% editorial — não muda por comissão |
| Contras | obrigatórios |
| Capa | neutra (mockup CC aprovado) |
| Foto do produto | figura dentro do bloco de indicação, com proveniência de programa de afiliado |
| Link | placeholder `[LINK AFILIADO: loja — produto]` |
| Disclosure | visível, junto do link |
| Gate / aprovação humana | separados, continuam bloqueando publicação |

## 6. Checklist de homologação do protótipo

1. Manter `content_sha256` e contrato atuais — nenhuma edição no corpo analítico
2. Acrescentar somente o bloco 6 (indicação) ao pacote editorial
3. Validar com `editorial_readiness` e `avaliar_snapshot_editorial`
4. Revisão factual humana e aceite da versão — decisão do proprietário
5. Só depois:wordpress draft via rota canônica, com `intent=stage`

## 7. Decisões pendentes do proprietário

- Aprovar o formato do bloco 6 como padrão do ConexoTech
- Autorizar credenciais de afiliado e proveniência `affiliate_program_image`
- Decidir se a foto do produto entra já no protótipo ou só quando houver API
- Aprovar o disclosure exato (texto acima é proposta)

Nada foi aplicado ao artigo. Este é material de análise.
