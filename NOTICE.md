# Avisos de terceiros

- Stockfish (motor de xadrez chamado como processo externo): GPLv3.
- python-chess (`chess`): GPLv3.
- Banco de aberturas `core/data/opening_book.tsv.gz`: derivado dos TSVs
  CC0 1.0 de lichess-org/chess-openings (ver AVALIACAO.md).
- Bibliotecas Python/JS de terceiros mantem suas licencas originais
  (ver requirements.txt e os CDNs citados em templates/index.html).

A licenca do codigo proprio do Capybara Chess e decisao do autor e
ainda nao foi definida neste arquivo.

- Assets SVG originais do projeto (static/avatars/, static/banners/ e
  static/capybara-icon.svg) carregam assinatura embutida em <metadata>
  (criador/direitos "Capybara Chess"), conferida no CI por
  scripts/check_asset_signatures.py (Beta 285, item 416 da
  MELHORIAS_500). Pecas e skins derivam do conjunto cburnett e mantem
  a licenca original deles, sem assinatura de autoria do projeto.
