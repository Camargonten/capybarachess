# Procedência dos ativos (assets)

Inventário por diretório. "Original" = desenhado para o projeto e
assinado em `<metadata>` (gate `scripts/check_asset_signatures.py`).
Incerteza marcada é pendência real, não detalhe: antes de vender ou
publicar na Play, cada incerteza precisa de confirmação do Gabriel ou
substituição do ativo.

| Caminho | Conteúdo | Procedência / licença | Estado |
|---|---|---|---|
| `static/capybara-icon.svg`, `capybara-icon-small.svg`, `camargo-*.svg`, `pentacoin.svg` | logo/personagem/moeda | Original do projeto, direitos reservados | conferido (assinado) |
| `static/avatars/` | avatares de bots/perfil | Original assinado; bots com nomes fictícios (arquivos sem nome de pessoa real) | conferido |
| `static/banners/` (49), `static/frames/` (41), `static/stickers/` (8), `static/empty/` (5), `static/minerals/` (11) | capas, molduras, adesivos, estados vazios, minerais | Original assinado | conferido |
| `static/pieces/` (12) | peças padrão | cburnett, Colin M.L. Burnett, **BSD-3-Clause eleita** | conferido, crédito no NOTICE |
| `static/skins/` (528, 44 temas) | peças recoloridas/temáticas | Derivadas do cburnett (mesmo crédito BSD-3) + temas originais do projeto | conferido quanto à base; conferir se algum tema copia arte de terceiro (ex.: referências a obras) — INCERTO por tema |
| `static/flags/` (27) | bandeiras SVG simples | Desenhadas no projeto (formas geométricas simplificadas) | INCERTO: confirmar que nenhuma foi copiada de pacote de bandeiras |
| `static/icons/` (8 PNG), `static/store/` (ícone 512, feature graphic) | ícones PWA/loja | Gerados do logo original | conferido |
| `static/*.js`, `static/js/`, `static/i18n/` | código e traduções do projeto | GPL-3.0-or-later (código); traduções idem | conferido; revisão de tradução pendente p/ venda |
| `static/capybara-tailwind.css` | CSS gerado | Tailwind CSS v3.4.19 (MIT) | conferido |
| `static/*.css` demais | CSS do projeto | GPL-3.0-or-later | conferido |
| `core/data/opening_book.tsv.gz` | livro de aberturas | lichess-org/chess-openings, CC0-1.0 | conferido |
| Ícones de interface (SVG inline no template) | botões/símbolos | Desenhados no projeto; nenhuma biblioteca identificada | INCERTO: auditar origem |
| Fontes | — | Nenhuma embutida (pilha do sistema) | conferido |
| Sons/músicas | — | Gerados por código (WebAudio): efeitos + 7 trilhas novas da Beta 358, composições do projeto; nenhum arquivo/sample de áudio no repo; playlist do aparelho fora desde a Beta 350 | conferido |
| Fotos de perfil de usuários | enviadas por usuários | Do usuário; moderação/termos tratam | fora do repo |

## Regras

1. Asset original novo entra assinado (`check_asset_signatures.py --write`).
2. Peça/skin derivada do cburnett nunca recebe assinatura do projeto.
3. Ativo de terceiro novo só entra com licença + crédito aqui e no
   `licenses/THIRD_PARTY.md` (via script quando aplicável).
4. Nome/logo/artes originais são reservados mesmo com o código GPL.
