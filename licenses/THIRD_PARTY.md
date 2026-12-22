# Componentes de terceiros

Gerado por `scripts/gerar_avisos_terceiros.py` dos metadados dos
pacotes instalados + `requirements.lock.txt`. Nao editar a mao;
rodar o script apos mudar qualquer pin. Licencas integrais dos
pacotes Python acompanham cada wheel (dist-info) na imagem; os
textos GPL-3.0/CC0-1.0/BSD-3 estao nesta pasta `licenses/`.

## Python (lock de producao)

| Pacote | Versao (lock) | Instalada no gerador | Licenca (metadados) | Estado |
|---|---|---|---|---|
| Authlib | 1.9.1 | 1.9.1 | BSD-3-Clause | ok |
| blinker | 1.9.0 | 1.9.0 | MIT License | ok |
| certifi | 2026.11.20 | 2026.11.20 | MPL-2.0 | ok |
| cffi | 2.1.1 | 2.1.1 | MIT-0 | ok |
| charset-normalizer | 3.5.3 | 3.5.3 | MIT | ok |
| chess | 1.11.2 | 1.11.2 | GPL-3.0+ | ok |
| click | 8.5.1 | 8.5.1 | BSD-3-Clause | ok |
| cryptography | 51.0.1 | 51.0.1 | Apache-2.0 OR BSD-3-Clause | ok |
| Flask | 3.1.3 | 3.1.3 | BSD-3-Clause | ok |
| gunicorn | 26.2.0 | 26.2.0 | MIT | ok |
| idna | 3.21 | 3.21 | BSD-3-Clause | ok |
| itsdangerous | 2.2.0 | 2.2.0 | BSD License | ok |
| Jinja2 | 3.1.6 | 3.1.6 | BSD License | ok |
| joserfc | 1.8.0 | 1.8.0 | BSD-3-Clause | ok |
| MarkupSafe | 3.0.4 | 3.0.4 | BSD-3-Clause | ok |
| Pillow | 13.0.0 | 13.0.0 | MIT-CMU | ok |
| psycopg2-binary | 2.9.13 | 2.9.13 | LGPL with exceptions | ok |
| pycparser | 3.12 | 3.12 | BSD-3-Clause | ok |
| python-dotenv | 1.2.4 | 1.2.4 | BSD-3-Clause | ok |
| requests | 2.34.2 | 2.34.2 | Apache-2.0 | ok |
| urllib3 | 2.8.0 | 2.8.0 | MIT | ok |
| Werkzeug | 3.1.9 | 3.1.9 | BSD-3-Clause | ok |

## Web, motor e dados

| Componente | Versao | Uso | Licenca | Estado |
|---|---|---|---|---|
| jQuery | 3.7.1 | CDN code.jquery.com | MIT | conferido |
| chessboard.js (@chrisoakman/chessboardjs) | 1.0.0 | CDN unpkg (JS+CSS) | MIT | conferido |
| chess.js | 0.10.2 | CDN cdnjs + fallback jsdelivr | BSD-2-Clause | conferido |
| canvas-confetti | 1.9.4 | CDN jsdelivr | ISC | conferido - pacote npm/GitHub do projeto (ISC) |
| Tailwind CSS | 3.4.19 | static/capybara-tailwind.css (CSS gerado do Tailwind v3.4.19) | MIT | conferido |
| Pecas cburnett (Colin M.L. Burnett) | - | static/pieces/ e base das skins | BSD-3-Clause (eleita) | conferido - tambem oferecidas sob GFDL/GPL/CC BY-SA; eleita BSD-3 |
| lichess-org/chess-openings (TSVs) | commit no cabecalho do livro | core/data/opening_book.tsv.gz | CC0-1.0 | conferido |
| Stockfish (binario do Debian bookworm) | 15.1-4 (pin no Dockerfile) | processo externo /usr/games/stockfish | GPL-3.0-or-later | conferido - copyright do pacote preservado na imagem |
| Fontes | - | nenhuma fonte embutida; pilha do sistema (Inter citada, nao servida) | - | conferido - sem arquivo de fonte no repo |
| Icones da interface | - | SVG desenhados no projeto (sem biblioteca de icones identificada) | proprietaria (arte original) | incerto - auditar origem se algum veio de fora |

Notas: `chess` (python-chess) e GPL-3.0-or-later e e a razao
central do codigo do jogo ser GPL-3.0-or-later. `psycopg2-binary`
declara LGPL com excecoes nos metadados. Divergencia lock x
instalado indica ambiente gerador desatualizado, nao licenca nova.
