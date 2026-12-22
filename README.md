# Capybara Chess — Beta 359 (0.9.0-beta.359)

Jogo de xadrez do Gabriel (Flask/Python 3.14, mobile primeiro),
com painel de administração **separado** (`capybara-admin`, Beta
360): os dois sobem **juntos**, na mesma janela — versão antiga de
um lado não conversa com a nova do outro. A explicação completa
dos dois juntos está no `ARQUITETURA.txt` (idêntico nos dois
projetos); publicação e variáveis, no `DEPLOY.md` e no
`.env.example`.

Beta 359: adesivo premium dourado em toda superfície (loja, prévia, presentes, chat e mensagens antigas; mesmo item, quem tinha não paga de novo), nome colorido com o design original aparecendo no ranking e nas demais telas, trilha escolhida tocando ao entrar e retomando ao voltar ao navegador (quem desligou continua desligado; só para ao sair do jogo) e data de aniversário mostrando a idade ao selecionar (só 6 a 99 anos). Catálogo inalterado: 171 entradas/153 IDs.

Beta 358: trilha sonora de volta como recurso **grátis** para
todos (7 faixas novas geradas por código em
Configurações → Áudio & BGM, também durante a partida; a
playlist do aparelho continua fora e quem foi reembolsado na
Beta 350 fica com os pentacoins, sem pagar de novo) e nomes
originais dos bots restaurados (paródias sem relação nem
endosso de pessoas reais; Super GM Camargo segue completo).
Catálogo inalterado: 171 entradas/153 IDs.

## Rodar local (teste, dados falsos)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r requirements.lock.txt
cp .env.example .env   # gere SECRET_KEY: openssl rand -hex 32
python app.py          # http://127.0.0.1:5000
```

Local usa SQLite; produção usa PostgreSQL (`DATABASE_URL`, Neon)
no Render (Docker, `render.yaml`). Nunca aponte o teste local
para o banco de produção nem use segredo de produção localmente.

## Estrutura

- `app.py` / `xadrez.py` — entrada WSGI (`app:app`).
- `core/` — regras, banco, configuração, motor (Stockfish).
- `blueprints/` — rotas (jogo, conta, social, API interna do painel).
- `templates/`, `static/` — tela (PWA, i18n, service worker).
- `scripts/` — empacotador, conferências de lock/segredos, backup.
- `tests/` — suítes executáveis (`python3 tests/test_....py`).

## Dependências e pacote de entrega

- Pins em `requirements.txt`; produção instala
  `requirements.lock.txt` com hashes (`--require-hashes`).
  Mudou pin: regenerar com `scripts/generate_lockfile_hashes.py`
  (exige rede) e commitar os dois juntos — inclusive em PR do
  Dependabot, que não regenera o lock sozinho. Conferir sem
  rede: `python3 scripts/check_lockfile.py`.
- ZIP de entrega só pelo empacotador, que barra banco, segredo,
  chave, backup/dump e print, e recusa symlink:
  `python3 scripts/package_beta.py <saida.zip>`.
- gunicorn 26.2.0, mesma versão do painel; 1 worker de propósito
  (limites em memória — ver `Dockerfile`/`ARQUITETURA.txt`).

## Renumeração

Próxima versão (jogo 359 + painel 360, quando o Gabriel mandar):
seguir o checklist da seção 7 do `ARQUITETURA.txt` — versão do
`/health`, docs dos dois lados, `?v=` da tela e `CACHE_NAME`
mudam juntos, e o deploy continua conjunto.

## Licença

O código do Capybara Chess é software livre sob a licença
**GPL-3.0-or-later** (ver `LICENSE` e `/creditos` no jogo). O nome
“Capybara Chess”, o logotipo e as artes originais são reservados e
não são licenciados pela GPL. Componentes de terceiros seguem as
próprias licenças (`NOTICE.md`, `ASSETS.md`,
`licenses/THIRD_PARTY.md`).
