# Capybara Chess — licenças, créditos e oferta de código-fonte

Copyright (c) Gabriel (Capybara Chess) e contribuidores.

## Código do jogo: GPL-3.0-or-later

O código-fonte do Capybara Chess (Python, JavaScript e CSS escritos
para o projeto) é software livre: você pode redistribuí-lo e/ou
modificá-lo sob os termos da GNU General Public License, versão 3 ou
qualquer versão posterior publicada pela Free Software Foundation.
Texto integral em `LICENSE` (cópia idêntica em `licenses/GPL-3.0.txt`).
Sem garantia, nos termos da licença.

Isso decorre também do uso do python-chess (`chess`), GPL-3.0-or-later,
importado pelo servidor — não é uma escolha reversível sem trocar
essa dependência.

## O que a GPL NÃO cobre (direitos reservados)

- O nome **Capybara Chess**, o logo e a identidade visual.
- As artes originais do projeto (capivara, avatares, banners, molduras,
  adesivos, ícones e demais SVG assinados em `<metadata>`; ver
  `ASSETS.md`).
- Marcas, nomes de bots/personagens originais e textos de loja.

Esses itens não são licenciados pela GPL: reusar o código não autoriza
usar a marca nem as artes originais. Quem redistribuir uma versão
modificada deve trocar nome/logo/artes reservadas (ou obter permissão
escrita) e manter os avisos de terceiros abaixo.

## Oferta de código-fonte correspondente

O código-fonte correspondente a cada versão publicada fica no
repositório público **https://github.com/Camargonten/capybarachess**
(mesma versão/tag da versão em execução). A imagem Docker e o ZIP de
entrega carregam `LICENSE`, este `NOTICE.md`, `ASSETS.md` e a pasta
`licenses/`. O Stockfish é distribuído como binário do Debian; o
fonte correspondente é o pacote-fonte `stockfish` da mesma versão
(15.1-4 no bookworm), disponível nos repositórios do Debian
(snapshot.debian.org / sources.debian.org), e o arquivo de copyright
do pacote é preservado na imagem em `licenses/stockfish-copyright.txt`
junto da versão gravada em `STOCKFISH_VERSION.txt`.

## Terceiros (resumo; manifesto completo em licenses/THIRD_PARTY.md)

- **Stockfish** (motor, processo externo): GPL-3.0-or-later, pin
  `stockfish=15.1-4` (Debian bookworm) no Dockerfile.
- **python-chess** (`chess` 1.11.2): GPL-3.0-or-later.
- **Peças cburnett**, de Colin M.L. Burnett (Wikimedia Commons):
  eleita a **BSD-3-Clause** entre as licenças oferecidas pelo autor
  (BSD/GFDL/GPL/CC BY-SA); texto em
  `licenses/BSD-3-Clause-cburnett.txt`. As skins derivam dessas peças
  e mantêm esse crédito; não carregam assinatura de autoria do projeto.
  Artes originais do projeto carregam a assinatura em metadados SVG,
  conferida por `scripts/check_asset_signatures.py` (ver `ASSETS.md`).
- **Livro de aberturas** `core/data/opening_book.tsv.gz`: derivado dos
  TSVs CC0-1.0 de lichess-org/chess-openings (commit no cabeçalho do
  arquivo); texto em `licenses/CC0-1.0.txt`.
- **Bibliotecas Python** (Flask, Werkzeug, Authlib, Pillow etc.):
  licenças próprias listadas pacote a pacote em
  `licenses/THIRD_PARTY.md`, gerado dos metadados instalados por
  `scripts/gerar_avisos_terceiros.py`; textos integrais acompanham cada
  wheel na imagem.
- **Web via CDN**: jQuery 3.7.1 (MIT), chessboard.js 1.0.0 (MIT),
  chess.js 0.10.2 (BSD-2-Clause), canvas-confetti 1.9.4 (ISC,
  conferido no pacote npm/projeto) e Tailwind CSS v3.4.19 (MIT;
  `static/capybara-tailwind.css` é o CSS gerado dessa versão).
  Detalhes no manifesto.
- **Fontes**: nenhuma embutida; usa a pilha do sistema do aparelho.

## Trilha sonora (Beta 358)

As 7 faixas de fundo — Capivara no Tabuleiro (tema do jogo),
Funk da Lagoa, Rock do Cavalo Louco, Brisa do Pantanal, Neon do
Xeque-Mate, Samba do Peão e Arena dos Reis — são **composições
geradas por código neste projeto** (sequências WebAudio em
`MUSIC_TRACKS`, no template do jogo): nenhum arquivo de áudio,
sample ou melodia de terceiro. Os gêneros (funk, rock,
relaxante, eletrônica, samba, épica) são referência de estilo,
não cópia de artista ou música existente. Como o restante do
código do jogo, valem os termos GPL-3.0-or-later acima; os nomes
das faixas são do projeto.

Bots com nomes inspirados em personalidades do xadrez são
**paródias fictícias**, sem relação, vínculo ou endosso de
pessoas reais.

## Painel administrativo

O painel (`capybara-admin`) é software proprietário separado, não
coberto por esta licença; ele não importa python-chess nem Stockfish.
Ver `LICENSE`/`NOTICE.md` do painel.

## Compras

Compra com dinheiro real está desligada. Camarcoins e itens são
virtuais, sem valor monetário, até decisão futura registrada em
`docs/VENDA_E_PAGAMENTOS.md`.
