# Capybara Chess — Requisitos auditados

Legenda: `[x]` atendido e auditado (com evidência), `[ ]` ainda falta
confirmar ou fazer. Atualizado na Beta 337 (2026-12-15).

## Beta 337 (diplomas em pergaminho + resgatar/fixar, sobre o ZIP 336 do Gabriel)

- [x] Diplomas em pergaminho igual ao print de 14/12: card grande, rolos topo/base, gradiente por raridade, raridade em maiúsculas no canto superior direito, progresso/recompensa no canto inferior direito, bloqueado cinzento legível, botões 44px com contraste (`.diploma-scroll` em `static/capybara-beta.css`; screenshot 360px sem overflow).
- [x] Resgatar credita 1x (duplo e concorrente provados), incompleto/já-resgatado com motivos separados; fixar/desfixar respeita `showcase_limit` 3/4 e persiste; trava anti-clique-duplo do cliente sempre reseta; erro de rede com mensagem própria; render só da sub-aba ativa, sem `grayscale` (`tests/test_beta337.py`).
- [x] Login volta a funcionar: import `resolve_user_ban_status` faltante na 336 (`blueprints/auth.py`, `xadrez.py`).
- [ ] Pendente: teste do Gabriel em aparelho real após subir a 337 (produção segue na 332 até o deploy dele).

## Beta 332 (auditoria de fluidez, relogio Bullet/premove, arrasto com mouse, vitrine e diplomas)

- [x] Relogio Bullet / premove / animacao / < 1 min: `advanceClocks` e `setClocks` seguram o tempo durante a animacao da peca adversaria (`275ms`), `executePremove` envia `is_premove: true` + `client_elapsed_ms: 0`, `apply_lag_compensation` compensa premove e animacao sem quebrar testes de compatibilidade (`apply_lag_compensation(1.0, 0) == 0.75`), e `.show-ms` exibe centesimos abaixo de 60s (`tests/beta332_clock_drag_ui_test.js`, `tests/test_beta332_audit.py`).
- [x] Arrasto de pecas com o mouse (`dragstart` prevenido, limiar `6px`, sem snap-back em lance valido) e botao `#btn-return-menu` fora da area rolavel `#post-game-actions-scroll` (`tests/beta332_clock_drag_ui_test.js`, `tests/test_beta177_frontend.py`).
- [x] `core/diplomas.py`: `diploma_metrics` agregado direto no SQL (`GROUP BY`), `study_solved_user_theme_cast_idx` em `core/db.py` e `claim_diploma` idempotente com `ON CONFLICT DO NOTHING` (`tests/test_beta332_audit.py`: 3.071 linhas em `4.46ms`).
- [ ] Pendente: execucao dos testes Flask (`test_client()`) em ambiente com `Flask` instalado e validacao em aparelho real + Render/Neon (sandbox atual sem `flask`).


## Beta 312 (rodada agendada 06:51 — latencia: total de conquistas do /auth/me fundido na SELECT dos selos)

- [x] GET /auth/me com o total de conquistas na mesma SELECT dos
  selos: build_auth_payload fazia um COUNT(*) separado e depois
  a SELECT dos 100 mais recentes em toda chamada. Agora o total
  e uma subconsulta escalar `(SELECT COUNT(*) ... WHERE
  CAST(username AS TEXT) = ?)` na propria SELECT (mesmo
  predicado CAST; o total e o mesmo em todas as linhas e, sem
  nenhuma linha, 0 por definicao — o mesmo valor do COUNT).
  Quente 8 -> 7 SQL no trace (1 statement a menos na conexao do
  payload), payloads identicos campo a campo 311 vs 312 nas
  variantes quente/hash errado/sem selos/selo BLOB (sonda
  antes/depois). Ordem, LIMIT, reversao e saneamento BLOB
  intactos.
- [x] Conferencia 5x: (1) diff linha a linha vs 311 — dump AST
  funcao a funcao provou que so build_auth_payload mudou em
  auth.py; resto so repin 311->312 (249 arquivos) + docs +
  tests/test_beta312.py novo; (2) borda/corrompido provados em
  tests/test_beta312.py (14 checks): 150 selos (total 150,
  truncado, corte dos 100 mais recentes em ordem), 0 selos
  (total 0 sem linha), selo BLOB decodificado e contado, hash
  errado do cliente mantem selos/total, anonimo 401, nenhum
  COUNT solto restou no auth.py; (3) corrida/transacao:
  somente-leitura na mesma conexao/transacao de antes (agora
  num snapshot unico das duas leituras), nenhuma escrita nova;
  (4) seguranca: sem endpoint/texto novo (i18n intacto),
  valores so via placeholder (2x ?), traducao PostgreSQL
  conferida (translate_sql: ?->%s nas 2 ocorrencias e
  rowid->ctid, sem residuo); (5) regressao: suite completa +
  Node 8/8 + node --check, com os contadores de SQL do
  test_beta307 atualizados (8 -> 7, 9 -> 8) e o pino AST do
  auth.py no test_beta181 re-travado um a um (hash antigo
  conferido igual ao da 311 antes de gravar).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300
  255/45 inalteradas (nenhum item fechado nesta rodada — so
  latencia medida, sem fechar item no papel).
- [ ] Pendente: prova em producao/aparelho real (deploy/teste
  do Gabriel); proximos candidatos registrados = fundir
  lista+detalhes do GET /friends (3 statements) e sondar o
  POST do chat da partida.

## Beta 311 (rodada agendada 06:30, entregue na rodada 06:48 apos a emenda do Gabriel as 06:50 — latencia: chat da partida, partida ativa e envio de DM)

- [x] GET /game/<id>/chat e GET /game/active em 1 contexto de banco:
  os dois polls abriam um segundo get_db so para resolver as
  identidades (Beta 294) — no active, ate sem partida ativa.
  Agora as identidades sao resolvidas na mesma conexao da leitura
  principal (somente-leitura, sem SQL quando nao ha linhas):
  conexoes por chamada 3 -> 2 nos dois endpoints (auth+endpoint),
  SQL quente inalterado, payloads identicos campo a campo
  310 vs 311. Filtros de bloqueio/mute do chat, criador aguardando
  e sua vez pelo FEN intactos.
- [x] POST /messages com as 3 checagens fundidas: conta existe,
  amizade e bloqueio eram 3 SELECTs sequenciais sob a trava do
  par. Agora 1 UNION ALL rotulado (exists/friend/block, LIMIT 1
  por ramo, mesmos predicados CAST de sempre); as 3 falhas dao o
  mesmo 403 generico e a trava do par + INSERT seguem na mesma
  transacao. Envio ok 8 -> 6 SQL no trace, nao-amigo 6 -> 5.
  Evidencia: tests/test_beta311.py (bloqueio barra mesmo com
  amizade duplicada, amizade em BLOB envia, anonimo nao envia).
- [x] Revalidacao na entrega (rodada 06:48): diff 310->311 conferido
  linha a linha (so game.py/social.py de codigo + repin de versao
  e docs); tests/test_beta311.py verde e Node 8/8 na candidata
  retida; sonda extra provou busca com underscore via
  ?query=gui_unico311x e criacao do Rei da Lagoa oficial (bot 13,
  1967) com resgate Beta 298 jogando nos polls sem motor local.
  Suite completa da candidata: 490 verdes / 21 falhas frontend
  pre-existentes identicas a 310 (0 novas), medida na rodada
  06:30. Pendente: prova em producao/aparelho real; push/deploy
  e do Gabriel (subir direto a 311, que inclui 298-310).

## Beta 310 (rodada agendada 06:09 — gargalo/latência: polls de desafios e do chat)

- [x] GET /challenges/direct quente em 1 SELECT: o poll de desafios
  diretos (a cada 8 s, toda conta logada) fazia 2 SELECTs
  sequenciais (entrada e saida) por chamada na Beta 309. Agora um
  unico UNION ALL rotulado (kind 0/1) em blueprints/social.py,
  com JOIN/janela/LIMIT por ramo identicos aos anteriores
  (entrada: JOIN users, pending, TTL 30 min, LIMIT 10; saida:
  LEFT JOIN users, janela de 1 dia, LIMIT 20) e ORDER BY externo
  (kind ASC, id DESC) preservando a ordem de cada lista; a
  varredura de expiracao throttled de 1 min segue antes, intocada.
  Medido local (sonda 309 vs 310, mesma contagem das Betas
  297-309): quente 3 -> 2 SQL no trace (endpoint 2 -> 1
  statements), payload identico campo a campo. Evidencia:
  tests/test_beta310.py — entrada/saida frescas, vencido fora,
  remetente apagado fora pelo JOIN, destinatario apagado com
  fallback de nome/capa vazia pelo LEFT JOIN, status em BLOB
  aparecendo, limites 10/20 com ordem DESC apos o corte, terceiro
  sem desafios com listas vazias, anonimo 401 e varredura
  expirando o vencido.
- [x] GET /messages quente de 5 para 3 SQL no endpoint: o poll do
  chat de amigo (a cada 4 s com a conversa aberta) fazia canonico
  (Beta 128), amizade, bloqueio (Beta 147), mensagens e
  identidades (Beta 294) em 5 consultas separadas na Beta 309.
  Agora as identidades dos dois lados sao lidas primeiro com o
  nome cru do parametro (mesmas colunas e fallback do
  player_identities): no acerto exato — o caminho normal, o
  cliente manda o username da lista de amigos — essa leitura ja
  e o nome canonico e o mapa de nomes/capas/molduras, sem repetir
  a consulta no fim; amizade+bloqueio viram 1 UNION ALL com
  LIMIT 1 por ramo e os mesmos predicados CAST de
  are_friends/block_between (aqui so importa existe-ou-nao; o
  LIMIT por ramo impede que amizade duplicada esconda bloqueio,
  provado em teste com linha reciproca + bloqueio). Sem acerto
  exato (caixa/acento diferente, conta inexistente, friend
  vazio), cai no _canonical_username de sempre e as identidades
  sao resolvidas no fim pelo player_identities; o caminho frio
  paga 1 SQL a mais de leitura de identidades (so no erro/forma
  estranha, nunca no poll normal). Medido local: quente 6 -> 4
  SQL no trace (endpoint 5 -> 3), payload identico campo a campo
  nos dois ramos (ultimas 50 e ?after=). POST /messages segue
  como estava (envio nao e poll).
- [x] Perguntas novas conferidas no código: (a) o ramo de saida
  do desafio perdia o fallback de destinatario apagado na fusao?
  Nao: LEFT JOIN preservado no ramo kind=1 e provado (nome cai
  para o username gravado, capa vazia). (b) LIMIT 2 no UNION da
  checagem do chat esconderia o bloqueio atras de amizades
  duplicadas? Esconderia — por isso LIMIT 1 por ramo em
  subconsulta, nao no composto; teste com amizade reciproca +
  bloqueio segue 403. (c) Gemea TEXT+BLOB em users muda o mapa
  de identidades da leitura inicial? Nao: o CAST casa as duas e
  a ultima linha vence, exatamente como o player_identities de
  antes (mesmo loop, mesmas colunas). (d) Quem mais chama
  are_friends/block_between pagando 2 SQL por poll? POST
  /messages e outros fluxos sociais pontuais — fora do poll, nao
  entram nesta rodada; os helpers seguem intocados para todos
  os demais chamadores.
- [x] Conferencia 5x: (1) diff linha a linha vs 309 (social.py:
  list_direct_challenges fundido e ramo GET do messages; resto
  so repin de versao 309->310 em 249 arquivos, sem residuos
  fora do test_beta309 historico, changelogs e listas — a
  passada pegou o risco do LIMIT no composto do UNION, trocado
  por LIMIT 1 por ramo antes do teste); (2) borda/corrompidos
  provados no teste novo (status BLOB de amizade e de desafio,
  conta apagada dos dois lados, vencido, caixa alta no
  canonico, friend vazio, consigo mesmo, amizade reciproca
  duplicada com bloqueio); (3) corrida/transacao: GETs
  somente-leitura na mesma transacao de antes (identidades
  lidas no inicio da mesma conexao; nenhum INSERT/UPDATE novo;
  varredura throttled e o seu timestamp intocados); (4)
  seguranca: sem endpoint/texto novo (i18n intacto), valores so
  via placeholder, mesmo 403 generico sem revelar bloqueio,
  anonimo 401 nos dois endpoints; (5) regressao: suite 510
  arquivos (509 test_*.py + smoke) — 1a passada 480 verdes/30
  falhas; rerun isolado recuperou 6 pinos de changelog no topo
  (a secao 310 entrou no changelog durante a passada) e os 3
  pinos AST do social.py (test_beta178/179/180) foram
  re-travados um a um apos provar por dump de AST funcao a
  funcao que so list_direct_challenges e messages mudaram
  (hashes 697927ad->168c569f, 0691ebd5->29ff2470,
  6ba8893b->e4177d02, conferidos contra a 309 antes de gravar);
  as 21 frontend restantes rodadas contra beta309-src: 21/21
  falham iguais nas duas — pre-existentes, 0 novas. Final
  efetivo: 489 verdes / 21 pre-existentes; Node 8/8 + smoke
  verde na suite, isolado e na copia limpa do ZIP.
- Pendente: prova de latencia em producao/aparelho real apos
  deploy; proximos candidatos menores medidos endpoint por
  endpoint nas rodadas seguintes; push/deploy da 310 direto
  (inclui 298-309).

## Beta 309 (rodada agendada 05:51 — gargalo/latência: ping de presença)

- [x] presence/ping quente sem DELETE repetido da gemea BLOB: o
  POST /presence/ping (a cada ~45 s por conta logada) executava
  sempre o DELETE da linha gemea de user_presence com username em
  BLOB (Beta 119) — 5 SQL no trace no ping quente (sessao, BEGIN,
  DELETE gemea, INSERT upsert, COMMIT) na Beta 308, mesmo sem
  gemea nenhuma. Agora o DELETE roda no maximo 1x/60 s por
  conta/processo (_last_presence_twin_cleanup em
  blueprints/social.py; o 1o ping limpa a propria gemea na hora,
  contrato da Beta 119 intacto) e a varredura global da gemea
  (mesmo predicado, sem filtro de usuario) entrou no bloco
  throttled de 1 min de cleanup_ephemeral_sessions (core/db.py,
  antes da marca do timestamp da Beta 133), cobrindo quem nao
  pinga de novo e os INSERTs de presenca do ranked, que nunca
  limparam a gemea. Medido local (sonda 308 vs 309, mesma
  contagem das Betas 297-308): ping quente 5 -> 4 SQL no trace
  (endpoint 2 -> 1 statements), ping frio 12 -> 13 pela varredura
  do minuto, payloads identicos campo a campo (sonda antes/depois
  em probe309.py). Evidencia: tests/test_beta309.py (21 checks) —
  gemea sozinha normalizada no 1o ping, semantica da Beta 136
  (fresca nao regrava / velha regrava / futura corrige), gemea
  coexistente sem efeito visivel (EXISTS de online, subquery de
  clube ORDER BY DESC LIMIT 1, ranking sem duplicar — Beta 124),
  varredura removendo gemea de quem pinga e de quem nunca pingou,
  anonimo 401 sem gravar. Pinos AST do social.py re-travados um a
  um (test_beta178/179/180: 263fb589->697927ad,
  f37b5f80->0691ebd5, bc3be1f6->6ba8893b).
- [x] Perguntas novas conferidas no código: (a) quem mais grava
  presenca sem limpar gemea? Os 3 INSERTs do ranked (join/status/
  heartbeat em game.py) — nunca limparam; a varredura global de
  1 min agora cobre os tres caminhos, melhor que o desenho
  anterior (so o ping limpava). (b) Processo reinicia toda hora
  (scale-to-zero)? Throttle e timestamps zeram juntos: o 1o ping
  pos-restart limpa a propria gemea e a 1a limpeza varre tudo —
  so se perde a economia, nunca a corretude. (c) A varredura
  global sem filtro usa indice? Nao (predicado de tipo nao e
  faixa), mas user_presence tem 1 linha/conta e a varredura roda
  <=1x/60 s/processo; o DELETE por conta do ping segue no indice
  CAST existente. (d) Dict do throttle cresce sem limite? 1
  entrada/conta que pinga, com teto de 4096 (zera e recomeça —
  so antecipa limpezas).
- [x] Conferencia 5x: (1) diff linha a linha vs 308 (social.py:
  constante+dict e bloco do ping; db.py: 1 DELETE na limpeza;
  resto so repin 308->309 em 249 arquivos, grep sem residuos
  beta.308 fora do historico 308/changelogs/listas; pino 'v309'
  puro do test_beta80 corrigido) — pegou os pinos AST do
  social.py (178/179/180) re-travados um a um; (2) borda/
  corrompidos provados no teste novo (gemea sozinha, gemea velha
  coexistente, presenca fresca/velha/futura, usuario que nunca
  pingou, anonimo); (3) corrida/transacao: throttle e
  check-then-set por conta (concorrentes so repetem o DELETE
  idempotente, mesmo desenho de hoje); varredura na mesma
  transacao da limpeza e antes da marca da Beta 133 (falha nao
  marca — test_beta133 verde); ordem DELETE->INSERT do ping
  preservada quando o DELETE roda; (4) seguranca: sem
  endpoint/texto novo (i18n intacto), varredura sem entrada de
  usuario, ping segue so-sessao com rate limit; (5) regressao:
  suite 509 arquivos — 1a passada 472 verdes/37 falhas; rerun
  isolado das 16 nao-pre-existentes recuperou 16/16 (10 pinos de
  changelog no topo apos a secao 309 + 3 AST re-travados +
  beta147/time_controls/beta141 flakes de relogio sob carga);
  as 21 frontend restantes rodadas contra beta308-src: 21/21
  falham iguais nas duas — pre-existentes, 0 novas. Final
  efetivo: 488 verdes / 21 pre-existentes; Node 8/8 +
  node --check; smoke verde na suite, isolado e na copia limpa
  do ZIP.
- Pendente: prova de latencia em producao/aparelho real apos
  deploy; proximos candidatos menores medidos endpoint por
  endpoint nas rodadas seguintes; push/deploy da 309 direto
  (inclui 298-308).

## Beta 308 (rodada agendada 05:30 — gargalo/latência: poll da fila ranqueada)

- [x] ranked/status quente sem releituras: o poll de quem esta
  esperando (GET /matchmaking/ranked/status, ~2 s) fazia 10 SQL
  no endpoint na Beta 307 — SELECT da vaga no status, SELECT da
  vaga de novo no rematch, SELECT users.rating separado no
  refresh (Beta 134), SELECT DISTINCT da canonizacao de ritmos a
  cada poll e INSERT de presenca incondicional repetido (o status
  ja gravava a presenca throttled no topo, Beta 136). Agora a
  consulta da vaga traz rating/min/max + user_rating/user_exists
  (subqueries na mesma leitura/transacao); o rematch reaproveita
  a linha e o rating pre-lidos (presence_done), e a canonizacao
  no caminho do poll roda no maximo 1x/60 s por processo (propria
  vaga legada canoniza na hora por checagem local; join canoniza
  sem throttle, como sempre). Medido local (sonda 307 vs 308):
  quente esperando 13 -> 9 SQL no trace (10 -> 6 no endpoint;
  1o poll 10 com a canonizacao), payloads identicos campo a
  campo; pareamento do poll e do join provados em
  tests/test_beta308.py (20 checks), refresh +137 pelo pre-lido,
  legada propria canonizada, conta apagada = 401 sem 500.
  Conferencia 5x: (1) diff linha a linha vs 307 (game.py: status,
  _refresh, rematch, _canonicalize; resto so repin 307->308);
  (2) borda/corrompidos provados no teste novo (legado 0180,2,
  conta orfa, rating NULL via _safe_int intacto); (3)
  corrida/transacao: snapshot unico da leitura e mais fresco que
  3 leituras separadas; claim/trava do pareamento intocados;
  (4) seguranca: sem endpoint/texto novo (i18n intacto), valores
  so via placeholder, subqueries com CAST igual ao SELECT antigo;
  (5) regressao: suite 508 arquivos — 1a passada 453
  verdes/55 falhas; pinos AST do game.py (test_beta182/183 +
  184-215) re-travados um a um pelo metodo das rodadas
  anteriores; rerun isolado das 55 recuperou 34 (32 AST +
  test_beta152/test_beta169, flakes de paralelismo); restam 21
  frontend de contadores rodados contra beta307-src: 21/21
  falham iguais nas duas — pre-existentes, 0 novas. Final
  efetivo: 487 verdes / 21 pre-existentes; Node 8/8 +
  node --check; smoke verde na suite e na copia limpa do ZIP.
- Pendente: presence/ping quente (5 SQL no trace; DELETE da gemea
  BLOB a cada ping) como proximo candidato menor; prova de
  latencia em producao/aparelho real apos deploy; push/deploy da
  308 direto (inclui 298-307).

## Beta 307 (rodada agendada 05:06 — gargalo/latência: /auth/me e /state sem reler a foto)

- [x] /auth/me e adversário no /state sem reler o blob na
  chamada quente: build_auth_payload (GET /auth/me) e a
  consulta dos dois lados do GET /game/<id>/state liam
  users.avatar (base64 de até ~1 MB; no /state, dos dois
  jogadores) em toda chamada, mesmo com o cliente mandando o
  hash certo e o payload omitindo o blob (Betas 138/156) — o
  custo morava na leitura do banco e no sha256 em Python por
  poll. Agora os dois leem só users.avatar_hash (16 chars) na
  consulta principal e a foto só volta numa fase 2 pelo id, de
  quem mudou (ou sem hash gravado) — mesmo desenho das Betas
  305/306. O reparo único guardado pelo hash lido na fase 1
  ('0' = sem foto confirmado) acontece no /auth/me; no /state
  NÃO há escrita de propósito (poll somente-leitura; UPDATE de
  reparo ali travou o lance concorrente no test_beta54 —
  pego na conferência 5x desta rodada). Nos dois, a omissão
  rápida exige
  hash gravado hex16 igual ao ?avatar_hash= cru do cliente
  (sem a validação do mapa das listas): 'lixo' gravado nunca
  omite. Medido local (sonda 306 vs 307, fotos de 200 KB,
  mesma contagem das Betas 297-306): /auth/me quente 8 SQL/
  688 B nas duas, /state quente 6 SQL/1.199 B nas duas;
  consultas com a coluna avatar na quente 1 -> 0 nos dois;
  payloads idênticos campo a campo (fria/quente/sem
  parâmetro/hash errado); leitura quente de ~200 mil chars
  de blob (no /state ~400 mil) para ~16 chars de hash. Sem
  parâmetro a fase 2 soma 1 SQL no /state (sem escrita) e
  1 SQL no /auth/me (+1 do reparo só na 1ª vez). Evidência:
  tests/test_beta307.py (42 checks verdes).
- [x] Perguntas novas conferidas no código: (a) cliente manda
  hash mas não tem a cópia local? Nunca omite por conta
  própria — omitir só acontece com hash gravado hex16 igual
  ao do cliente, e o cliente só manda hash de foto que já
  guardou (Betas 156/158); sem cópia, vem a integral na
  fase 2. (b) Restou algum leitor de blob em caminho quente?
  grep em blueprints/core: não — só as fases 2 frias das
  Betas 305-307; /ranking/search nem lê a foto. (c) Escritor
  de avatar sem gravar o hash junto? grep: só user.py
  (troca/remoção/reset, avatar+hash no mesmo UPDATE) mais os
  INSERTs de conta nova (sem foto, hash vazio pelo DEFAULT);
  a guarda por fonte do test_beta307 segue valendo — e foi
  ela que provou que as simulações dos testes 92/156/181
  (foto sem hash) não representam mais nenhum escritor real.
- [x] Conferência 5x: (1) diff linha a linha contra a 306 —
  blueprints/auth.py (consulta principal + fase 1/2 no
  build_auth_payload) e blueprints/game.py (consulta dos
  dois lados + fase 2 só do adversário + hash final reusado,
  contra bot intocado), resto só repin de versão 306->307 em
  249 arquivos (grep sem resíduos fora dos testes históricos
  305/306, changelogs e listas) e re-trave dos pinos AST do
  auth.py/game.py (181-215) um a um pelo método das rodadas
  anteriores; a passada pegou as simulações de escritor dos
  testes 92/156/181 (alinhadas sem mudar asserção) e a
  contagem de uso das constantes de hash (+1 cada). (2)
  borda/corrompidos provados no teste novo: hash gravado
  'lixo' com cliente mandando 'lixo' não omite (reparo pelo
  /auth/me), foto removida pelo escritor real vira sentinela
  '0' no /auth/me, BLOB
  legado saneado com hash certo, cliente com hash velho
  recebe integral, sem foto segue vazia, login integral,
  espectador quente sem blob, contra bot sem foto. (3)
  corrida/transação: no /state não há escrita (poll
  somente-leitura provado pelo test_beta54 verde e pelo
  check 16 do teste novo); no /auth/me o reparo é UPDATE por
  id na mesma transação da leitura, guardado pelo hash lido
  na fase 1 (COALESCE(CAST(avatar_hash AS TEXT),'') = hash
  lido) — troca concorrente não é sobrescrita (provado no
  check 16); escrita só quando o hash gravado difere do
  real. (4)
  segurança: sem endpoint/texto novo (i18n intacto); o hash
  é sha256[:16] de foto que o próprio payload já expõe
  quando não omitida; ids/valores só via placeholder
  (translate_sql confere ?->%s nas statements novas, sem
  PostgreSQL real nesta VM); anônimo 401 no /auth/me e 404
  no /state sem foto nem hash provados. (5) regressão:
  suíte 507 arquivos (506 test_*.py + smoke) — 1ª passada
  443 verdes/64 falhas; rerun isolado das 64 recuperou 42
  (11 de changelog no topo, 30 pinos AST do game.py
  re-travados um a um, simulação do test_beta92 alinhada);
  a passada 5 pegou uma regressão real desta beta — o
  reparo com UPDATE dentro do poll do /state travava o
  lance concorrente no test_beta54 (database locked):
  reparo removido do poll (poll somente-leitura), pinos
  re-travados de novo e conjunto afetado 37/37 verde no
  rerun (AST 184-215, 182/183, 54, 92, 156, 181, 307).
  Restam 21 falhas frontend de contadores (!important,
  declarações, seletores #id) rodadas contra a beta306-src:
  21/21 falham iguais nas duas, mesmas mensagens — pré-
  existentes, 0 novas. Final efetivo: 486 verdes / 21
  pré-existentes; Node 8/8 + node --check nos static/*.js;
  smoke verde na suíte e na cópia limpa do ZIP (/health
  0.9.0-beta.307 + home 200).
- [ ] Pendências registradas: ranked/status quente (6 SQL a
  cada ~2 s, Beta 303) e presence/ping quente (5 SQL, sonda
  desta rodada) como próximos candidatos; prova de latência
  em produção/aparelho real após deploy; push/deploy da 307
  (direto, se 298-306 ainda não subiram — cada beta nova
  inclui a anterior).

## Beta 306 (rodada agendada 04:27 — gargalo/latência: foto fora da busca/perfil/amigos/clube)

- [x] Busca/perfil/amigos/clube sem reler o blob na chamada
  quente: o padrão de hash gravado da Beta 305 valia só no
  GET /ranking/online; GET /users/search (até 10 + passada sem
  acento de até 300 linhas), GET /players/<username>,
  GET /friends e GET /clubs/<id> (membros até 500) liam
  users.avatar (base64 de até ~900 KB/linha) em toda chamada
  com opt-in, mesmo com o payload omitindo o blob (Beta 157) —
  o custo morava na leitura do banco e no sha256 em Python.
  Agora os quatro leem só users.avatar_hash na consulta
  principal e as fotos de quem mudou (ou sem hash gravado) vêm
  numa segunda consulta só pelos ids que faltam, com reparo
  único do hash gravado ('0' = sem foto confirmado) — helper
  único _stored_avatar_fields/_fill_pending_avatars, que o
  ranking também passou a usar. Sem opt-in, blob inline como
  antes. Medido local (sonda 305 vs 306, fotos de 200 KB e
  50 KB, mesma contagem das Betas 297-305): payloads idênticos
  em bytes nas 12 variantes (search 250.490/444 B, perfil
  200.430/407 B, amigos 200.285/262 B, clube 258.911/8.865 B;
  no clube só o timestamp da sonda difere); SQL quente
  inalterado (3/9/4/33); consultas com a coluna avatar na
  quente de 1-2 por endpoint para 0; leitura quente de ~250
  mil chars de blob para ~16 chars de hash por linha. Fria
  pós-deploy paga fase 2 + reparo uma vez por usuário (search
  8 SQL, perfil 10, amigos 5, clube 38). Evidência:
  tests/test_beta306.py (42 checks verdes).
- [x] Perguntas novas conferidas no código: (a) cliente manda
  hash mas não tem a cópia local? Nunca omite por conta
  própria — omitir só acontece com hash gravado igual ao do
  cliente, e o cliente só manda hash de foto que já guardou
  (Beta 158); sem cópia, vem a integral na fase 2. (b) E os
  outros leitores de avatar (/auth/me em auth.py, adversário
  no /state em game.py)? Leem 1 linha por chamada (a própria
  foto / a do adversário), não até 500 como no clube — ficam
  como candidatos menores registrados, sem prometer. (c)
  Escritor de avatar sem gravar o hash junto? grep em todo o
  app: só user.py (troca, remoção, reset — os 3 UPDATEs da
  Beta 305, avatar+hash no mesmo UPDATE); a guarda do
  test_beta305 segue valendo.
- [x] Conferência 5x: (1) diff linha a linha contra a 305 —
  blueprints/social.py (2 helpers novos, ranking refatorado
  para o helper único sem mudar o contrato, 4 endpoints com
  coluna de avatar de duas opções fixas via placeholder),
  resto só repin de versão 305->306, grep sem resíduos beta305
  fora dos testes históricos 304/305, changelogs e listas.
  A passada pegou uma corrida no reparo do hash (ver item 3).
  (2) borda/corrompidos provados no teste novo: hash gravado
  'lixo' reparado, foto removida com hash velho vira
  sentinela, BLOB legado saneado com hash certo, cliente com
  hash velho recebe integral, sem foto segue vazia, sem
  opt-in sem campos de hash, sentinela '0' resolve sem blob.
  (3) corrida/transação: o reparo é UPDATE por id na mesma
  transação da leitura, guardado pelo hash lido na fase 1
  (COALESCE(CAST(avatar_hash AS TEXT),'') = hash lido) — troca
  de foto concorrente entre a fase 1 e o reparo não é
  sobrescrita pelo digest velho; sem casar, nada grava e a
  próxima quente busca a integral (provado no check 15);
  escrita só quando o hash gravado difere do real. (4)
  segurança: sem endpoint/texto novo (i18n intacto); o hash é
  sha256[:16] de foto já pública nos 4 endpoints; ids e
  valores só via placeholder, nome de coluna de duas opções
  fixas no código; anônimo 401 sem foto e clube privado
  não-membro 403 sem foto nem hash provados; translate_sql
  confere ?->%s na estrutura nova (sem PostgreSQL real nesta
  VM; o UPDATE guardado segue o padrão das guardas existentes
  desde a Beta 57). (5) regressão: suíte 506 arquivos
  (505 test_*.py + smoke) — 1ª passada paralela 440
  verdes/66 falhas; rerun isolado das 66 após a entrada do
  changelog e o re-trave dos pinos AST do social.py
  (test_beta178/179/180, método conferido reproduzindo os
  hashes da 305) recuperou 17 (136-141, 235-238 e 285 de
  changelog; 178/179/180 de AST; 147/152/295 de flake de
  relógio sob carga); test_time_controls falhou nas duas
  passadas sob carga e passou isolado em silêncio (flake de
  premove/tempo, sem toque em relógio nesta beta). Final:
  458 verdes / 48 falhas pré-existentes idênticas às da 305
  (as 48 rodadas contra beta305-src: 48 falham iguais, 0
  novas); Node 8/8 + node --check nos static/*.js; smoke
  verde na suíte e na cópia limpa do ZIP (test_beta306 +
  smoke verdes extraídos; /health 0.9.0-beta.306).
- [ ] Pendências registradas: leitores de 1 linha (/auth/me,
  adversário no /state) como candidatos menores; prova de
  latência em produção/aparelho real após deploy; push/deploy
  da 306 (direto, se 298-305 ainda não subiram — cada beta
  nova inclui a anterior).

## Beta 305 (rodada agendada 03:06 — gargalo/latência: ranking não relê a foto)

- [x] GET /ranking/online sem reler o blob na chamada quente: a
  consulta lia users.avatar (base64 de até ~900 KB/linha, 100
  linhas) em toda chamada, mesmo com o cliente já tendo a foto
  (payload omitido desde a Beta 157) — o custo estava na leitura
  do banco e no sha256 em Python por linha. Agora
  users.avatar_hash guarda o mesmo digest do _avatar_fields
  (sha256[:16] da foto saneada), gravado em toda troca/remoção/
  reset pela API; com opt-in, a consulta principal lê só o hash
  e as fotos de quem mudou (ou sem hash gravado) vêm numa
  segunda consulta só pelos ids que faltam, com reparo único do
  hash gravado ('0' = sem foto confirmado). Sem opt-in, blob
  inline como antes. Medido local (sonda com fotos de 200 KB e
  50 KB, mesma contagem das Betas 297-304): quente segue 3 SQL,
  payload idêntico em bytes (967) e campo a campo nas 4 variantes
  (fria/quente/sem opt-in) contra a Beta 304; a leitura do banco
  na quente cai de 250.044 chars de blob para ~64 chars de hash.
  Evidência: tests/test_beta305.py (24 checks verdes).
- [x] Pergunta nova conferida no código: cliente que manda hash
  mas não tem a cópia local da foto? O servidor nunca omite por
  conta própria — omitir só acontece quando o hash gravado é
  igual ao hash que o cliente mandou, e o cliente só manda hash
  de foto que ele já guardou em memória (Beta 158); sem cópia,
  vem a integral na fase 2. Hash gravado lixo/velho idem: cai
  para o blob, responde certo e se repara uma vez. Troca de foto
  entre a fase 1 e a fase 2 lê a foto mais nova pelo id, e toda
  troca pela API grava avatar+hash no mesmo UPDATE.
- [x] Conferência 5x: (1) diff linha a linha contra a 304 —
  1 bloco em ranking_online (social.py), coluna avatar_hash em
  core/db.py (CREATE TABLE + columns_to_add, mesmo padrão da
  Beta 149) e 3 UPDATEs em user.py (troca, remoção, reset);
  resto só repin de versão 304->305 em 248 arquivos, grep sem
  resíduos beta304 fora dos testes históricos 303/304,
  changelogs e do pino 'v304' puro do test_beta80_audit.py,
  corrigido. A passada pegou um `#` de comentário Python dentro
  do CREATE TABLE (SQL inválido, tabela não nascia) antes da
  sonda. (2) borda/corrompidos provados no teste novo: BLOB
  legado saneado com hash certo, hash gravado 'lixo' reparado,
  foto removida com hash velho vira sentinela, cliente com hash
  velho recebe integral, sem foto segue vazia, sem opt-in sem
  campos de hash. (3) corrida/transação: reparo é UPDATE por id
  na mesma transação da leitura, idempotente (concorrentes
  gravam o mesmo digest); sem trava nova; escrita só quando o
  hash gravado difere do real — uma vez por linha, nunca por
  repetição do mesmo valor. (4) segurança: sem endpoint/texto
  novo (i18n intacto); o hash é sha256[:16] de foto já pública
  no ranking; ids e valores só via placeholder, nome de coluna
  de duas opções fixas no código; translate_sql confere ?->%s
  na estrutura nova (sem PostgreSQL real nesta VM; ALTER de
  coluna nova segue o padrão em produção desde a Beta 149 e o
  boot com savepoint por statement da Beta 296). (5) regressão:
  suíte 505 arquivos — 1ª passada 452 verdes/53 falhas; rerun
  isolado recuperou o test_beta147 (flake de relógio sob carga);
  a falha real era de simulação no test_beta157 (trocava a foto
  no banco sem gravar o hash junto — nenhum escritor real faz
  isso desde esta beta): simulação alinhada aos escritores
  reais + guarda nova no test_beta305 que falha se aparecer
  escritor de avatar sem hash; pinos AST dos
  test_beta178/179/180 re-travados um a um (hashes novos
  fa3cd6d9..., a288a5d6..., 5f4392d2...). Final: 457 verdes /
  48 falhas pré-existentes idênticas às da 304 (as 48 rodadas
  contra beta304-src: 48 falham iguais, 0 novas); Node 8/8 +
  node --check nos static/*.js; smoke verde na suíte e na
  cópia limpa do ZIP (/health 0.9.0-beta.305).
- [ ] Pendências registradas: mesmo padrão nos outros usos do
  _avatar_fields (busca de jogadores, perfil, membros de clube)
  nas próximas rodadas; prova de latência em produção/aparelho
  real após deploy; push/deploy da 305 (direto, se 298-304 ainda
  não subiram — cada beta nova inclui a anterior).

## Beta 304 (rodada agendada 02:45 — gargalo/latência: caixa de avisos fundida)

- [x] GET /notifications fundido: as 7 listas da caixa (amizades
  pendentes, revanches pendentes, updates de revanche, jogo
  aceito de clube, desafio aberto de clube, desafios diretos e
  presentes) eram 7 SELECTs por chamada (+1 do middleware de
  auth = 8 SQL na chamada quente; o cliente consulta a cada
  ~60 s e em produção cada SELECT é um round-trip Render<->Neon).
  Agora 1 UNION ALL com rótulo por ramo ('kind'), os mesmos
  filtros CAST, tetos e ordens: cada ramo é subquery com LIMIT
  próprio (sem subquery o LIMIT cai no composto inteiro no
  SQLite e no PostgreSQL — provado em SQLite local antes de
  editar) e o ROW_NUMBER() do ramo guarda a ordem original;
  colunas fora do ramo são NULL com CAST TEXT/INTEGER para o
  UNION casar tipos nos dois bancos. A varredura de expirados
  (throttle de 60 s) segue intacta acima da leitura. Medido
  local (mesma contagem das Betas 297-303, sonda com as 7 listas
  semeadas): quente 8 -> 2 SQL; 1ª chamada com varredura
  14 -> 8 SQL; payload idêntico em bytes (1.269) e campo a
  campo contra a Beta 303. Evidência: tests/test_beta304.py
  (12 checks verdes, endpoint incluso).
- [x] Pergunta nova conferida no código: o fallback de nome da
  revanche lia a coluna requester — nas linhas fundidas o ramo
  grava em sender, então o fallback antigo derrubava a caixa
  inteira com 500 quando o remetente não tinha display_name.
  Corrigido para sender e provado em teste (revanche sem nome
  cai para o username). O /presence/ping quente segue 5 SQL
  (auth + DELETE da gêmea + upsert throttled + BEGIN/COMMIT) e
  o /classic/ranking de conta nova segue dominado pela
  semeadura em lotes da Beta 300 — sem fusão nova nesta rodada.
- [x] Conferência 5x: (1) diff linha a linha de
  blueprints/social.py contra a 303 (1 bloco: a fusão + 2
  ajustes de coluna no jsonify; resto só repin de versão
  303->304 em 248 arquivos, conferido por grep sem resíduos
  beta303 fora dos testes históricos 302/303, dos changelogs e
  do pino 'v303' puro do test_beta80_audit.py, corrigido) —
  conferiu coluna a coluna do superconjunto contra os 7 ramos
  (payload da sonda idêntico ao da 303, campo a campo).
  (2) Borda/corrompido provados em teste: status em BLOB entra
  pelo CAST, amizade expirada (40 d), direto além do TTL (40 min
  > 30) e presente vencido varrido ficam fora, remetente sem
  display_name cai para o username na revanche, usuário sem
  dados = 7 listas vazias com as mesmas 2 consultas, sem sessão
  = 401. (3) Corrida/transação: leitura em 1 statement
  somente-leitura, sem trava nova; a varredura throttled acima
  não muda — 1 statement é snapshot mais fresco que 7 leituras.
  (4) Permissões/segurança: sem endpoint/texto/resposta nova;
  rótulos 'kind' literais fixos, username só via placeholder
  (8 no UNION ALL, ordem conferida contra os ramos;
  translate_sql ?->%s e reescrita de datetime conferidos na
  estrutura nova, sem PG real nesta VM). (5) Regressão: suíte
  completa 504 arquivos — 437 verdes / 67 falhas na 1ª passada;
  rerun isolado das 67 (com a entrada do changelog) recuperou
  11 = 448 verdes; as 56 restantes rodadas contra a
  beta303-src: 49 falham iguais nas duas (pré-existentes, pinos
  históricos de versão/AST) e 7 passavam na 303 — todas
  tratadas: 2 eram bug real desta rodada (fallback requester
  do item acima; test_beta116/124 verdes após a correção), 2 a
  regra sem SELECT * das auditorias 154/168 (8 embrulhos
  `SELECT * FROM (subquery)` viraram lista explícita de 20
  colunas; verdes), 3 hash AST travado do social.py inteiro
  (test_beta178/179/180 re-travados sobre o código novo,
  conferidos um a um). Final: 455 verdes / 49 falhas
  pré-existentes idênticas às da 303, 0 novas. Node 8/8 verde;
  smoke local /health + home/SW 200 (smoke_api na suíte).
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (registrado desde a Beta 298).
- [ ] Prova de latência em produção (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada).

## Beta 303 (rodada agendada 02:27 — gargalo/latência: contagens de diploma fundidas)

- [x] Contagens restantes de diploma_metrics fundidas em 1 UNION
  ALL: amizades aceitas, clube, mensagens de clube, análises,
  selos distintos e diárias resgatadas eram 1 SELECT COUNT por
  tabela (6 consultas) a cada chamada em GET /achievements, claim
  de diploma e salvar vitrine. Agora 1 UNION ALL com rótulo por
  ramo e os mesmos filtros CAST de antes; nenhum ramo lê users,
  então não tem o risco de gêmea legada em subconsulta escalar
  no PostgreSQL que manteve rating/classic_rating separados na
  Beta 302. Medido local (mesma contagem das Betas 297-302):
  diploma_metrics 10 -> 5 SQL; GET /achievements quente 16 -> 11
  SQL, payload idêntico em bytes (3.695). Evidência:
  tests/test_beta303.py (18 checks verdes, endpoint incluso).
- [x] Pergunta nova conferida no código: o /ranked/status (poll
  de 2s) e o /presence/ping mereciam fusão? Não agora: as
  escritas de presença/heartbeat já têm teto de 5s da Beta 136
  (o poll não escreve a cada vez) e a varredura de expirados é
  throttled; medido 6 SQL no poll quente e 5 SQL no ping, sem
  escrita repetida. Avatar inline do ranking online segue como
  pendência registrada (o hash da Beta 157 já omite repetido).
- [x] Conferência 5x: (1) diff linha a linha de core/diplomas.py
  contra a 302 (1 bloco: UNION ALL das 6 contagens + docstring;
  resto só repin de versão 302->303 em 248 arquivos, conferido
  por grep sem resíduos beta302 fora dos testes históricos
  301/302 e dos changelogs) — pegou 2 pinos na regressão: o
  assert de contagem do test_beta302.py (10 -> 5, semântica
  intacta) e um pino 'v302' puro do test_beta80_audit.py que o
  repin não alcançava, corrigidos e reverdes isolados.
  (2) Borda/corrompido provados em teste: pedido pendente fora
  de friends, claimed 'x' (CAST=0) fora das diárias, análise de
  jogo alheio fora, usuário sem dados = zeros com os mesmos
  5 SQL; filtros CAST idênticos por ramo. (3)
  Corrida/transação: função só-leitura, sem trava nova, mesma
  conexão; 1 statement é snapshot mais fresco que 6 leituras.
  (4) Permissões/segurança: sem endpoint/texto/resposta nova;
  rótulos literais fixos, username só via placeholder (8 no
  UNION ALL, ordem conferida contra os ramos; translate_sql
  ?->%s confere, sem PG real nesta VM). (5) Regressão: suíte
  completa 503 arquivos — 444 verdes / 59 falhas na 1ª passada;
  rerun isolado das 59 recuperou 9 (audits 136-140/147/152
  rodaram antes da entrada do changelog, time_controls e o
  test_beta302 já corrigido) e +2 isolados (beta80 corrigido,
  beta141 flake de determinismo sob carga paralela já
  documentado desde a Beta 203) = 455 verdes / 48 falhas
  pré-existentes idênticas às da 302 (rodadas as mesmas 50
  contra beta302-src: 48 falham iguais, 0 novas). Node 8/8
  verde; smoke local /health 0.9.0-beta.303 + home/SW 200.
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (registrado desde a Beta 298).
- [ ] Prova de latência em produção (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada).

## Beta 302 (rodada agendada 02:12 — gargalo/latência: métricas de diploma fundidas)

- [x] diploma_metrics fundido: study_solved era lido 4x (COUNT
  DISTINCT abc, COUNT DISTINCT kids, estrelas kids, GROUP BY de
  temas) e games 3x (jogos, vitórias, mates) — 15 consultas por
  chamada em GET /achievements, claim de diploma e salvar
  vitrine. Agora 1 leitura de study_solved (DISTINCT por puzzle
  via conjunto em Python; puzzle NULL fora como no COUNT) e 1
  agregado de games com SUM(CASE) sob o filtro winner IN (...) —
  as condições de vitória/mate já exigem winner white/black, então
  o filtro não muda as contagens. Medido local (mesma contagem das
  Betas 297-301): diploma_metrics 15 -> 10 SQL; payload completo
  (metrics + claimed) 31 -> 21 SQL na mesma medição. Evidência:
  tests/test_beta302.py (16 checks verdes, endpoint incluso).
- [x] Pergunta nova conferida no código: rating e classic_rating
  poderiam virar 1 SELECT com subconsultas escalares? Não de
  propósito — no PostgreSQL subconsulta escalar com gêmea legada
  em users (2 linhas) é erro ("more than one row"), e o fetchone
  atual tolera. Ficam separados; registrado como pendência com o
  desenho exigido (tolerar gêmea antes de fundir).
- [x] Conferência 5x: (1) diff linha a linha de core/diplomas.py
  contra a 301 (1 bloco: leitura única de study_solved + agregado
  de games + helper _as_count; resto só repin de versão 301->302
  em 248 arquivos de código, conferido por grep sem resíduos e
  test_beta301.py intacto). (2) Borda/corrompido provados em
  teste: gêmea TEXT+BLOB do mesmo puzzle conta 1x no DISTINCT mas
  soma estrela 2x (idêntico ao SQL antigo); puzzle NULL fora
  (schema atual é NOT NULL — guarda é defesa); estrela 'kids:x'
  vale 0 e 'kids:5' clampa em 3; winner 'xyz' fora de
  jogos/vitórias/mates; usuário sem nada = tudo zero sem erro.
  Prefixo abc:/kids: com lower() espelha o LIKE case-insensitive
  do SQLite das consultas antigas. (3) Corrida/transação: função
  só-leitura, sem trava nova, mesma conexão; leitura única é
  snapshot mais fresco que 4+3 leituras separadas. (4)
  Permissões/segurança: sem endpoint/texto/resposta nova; mesmos
  filtros CAST por username; parâmetros sempre via placeholder
  (o f-string só repete o fragmento _win constante, 6x). (5)
  Regressão: suíte completa 501 arquivos — 442 verdes, 59
  falhas na 1ª passada; baseline rodada arquivo a arquivo contra
  a Beta 301: 49 das 59 já falham na 301 (pré-existentes), e as
  outras 11 eram só o pino do topo do changelog (audits 136-141,
  learning 235-238, asset_signature 285), corrigidas com a
  entrada da Beta 302 no BETA_CHANGELOG.md e reverificadas verdes
  uma a uma — restam 48 falhas pré-existentes idênticas às da
  301, nenhuma nova. Node 8/8 verde; smoke sem 5xx.
- [ ] Contagens restantes de diploma_metrics (amizades, clube,
  mensagens de clube, análises, selos, ratings, diárias): 6
  consultas, 1 por tabela — fundir exige desenho que tolere
  gêmea legada no PostgreSQL (ver acima).
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (registrado desde a 298).
- [ ] Prova de latência em produção (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada).

## Beta 301 (rodada agendada 01:54 — gargalo/latência: rating_peak em lote)

- [x] Leitura das missoes rating_peak do GET /missions em lote:
  o laco que restou na Beta 300 fazia 1 SELECT por missao (16 no
  total) sob a trava user:{username}, logo apos a semeadura em
  lote. Agora 1 SELECT unico com IN sobre os ids das definicoes
  rating_peak (guarda via CAST igual a do SELECT por linha),
  relido na mesma transacao/trava (Beta 115). Medido local (mesma
  contagem das Betas 297-300): 1a carga de conta nova 42 -> 27 SQL
  (16 SELECTs -> 1; os 16 UPDATEs guardados seguem, so onde o
  progresso muda); rating 2100 antes da 1a carga 58 -> 43 SQL;
  carga quente segue 6 SQL sem escrita. Evidencia:
  tests/test_beta301.py.
- [x] Pergunta nova conferida no codigo: com o rating_peak ja
  sincronizado mas outra missao faltante, o caminho de escrita
  relia as 16 missoes linha a linha (16 SELECTs, 0 UPDATEs) so
  para confirmar que nada mudava; agora relê em 1 SELECT e nao
  escreve nada (provado no teste).
- [x] Conferencia 5x: (1) diff linha a linha de user.py contra a
  300 (1 bloco: SELECT em lote + dicionario; resto so repin de
  versao 300->301 em 248 arquivos, conferido arquivo a arquivo
  fora os testes). Achado de desenho: fundir tambem o UPDATE em
  CASE perderia o rowcount por missao que decide o premio (Beta
  65) — gemea duplicada atualiza 2 linhas e nao premia; mantidos
  UPDATE guardado e premio por linha, byte a byte. (2)
  Borda/corrompido: gemea BLOB unica casa pelo CAST e nao
  duplica; gemeas duplicadas legado recebem o UPDATE nas duas e
  seguem sem premio (provado); NULL de progress/completed cura
  pela mesma guarda COALESCE da Beta 89 (provado); missao sem
  linha apos a semeadura e pulada em vez de derrubar a lista com
  500 (a semeadura na mesma transacao garante a linha hoje; o
  pulo e defesa p/ definicao futura). (3) Corrida/transacao:
  mesma trava de escopo e mesma transacao; a leitura unica e um
  snapshot mais fresco que 16 leituras separadas; a guarda por
  linha da Beta 65 segue recusando escrita sobre valor mexido
  por outra liquidacao, sem premio duplicado. (4)
  Permissoes/seguranca: sem endpoint/texto/resposta nova; ids
  sempre via placeholder (o f-string so repete CAST(? AS TEXT),
  contagem constante); traducao PG conferida via translate_sql
  (17 placeholders, IN intacto) — servidor PG real nao disponivel
  nesta VM, padrao CAST ja em producao desde as Betas 117/119.
  (5) Regressao: suite completa 501 arquivos (500 tests + smoke)
  — 453 verdes; 48 falhas pre-existentes IDENTICAS na Beta 300
  (conferido arquivo a arquivo rodando os mesmos 48 contra
  beta300-src: 0 verdes, mesmos 48, nenhum a mais, nenhum a
  menos). A 1a passada da suite marcou 97 falhas: pinos de versao
  simples ('beta300'/'v300' entre aspas em 42 testes antigos) que
  o repin inicial nao pegou + 5 logs vazios na janela em que o
  /tmp desta VM encheu (512 MB, scratch das rodadas 296-300);
  pinos corrigidos e arquivos repetidos ate os 453/48 acima.
  Node 8/8 verde; smoke local /health 0.9.0-beta.301 + home 200;
  teste novo verde tambem na copia limpa do ZIP.
- [ ] UPDATEs guardados das rating_peak em lote (16 na 1a carga
  de conta nova): segue candidato, mas exige desenho que preserve
  o rowcount por missao do premio (Beta 65) — nao fazer sem a
  prova de gemeas/rowcount.
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (registrado desde a 298).
- [ ] Prova de latencia em producao (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada).

## Beta 300 (rodada agendada 01:39 — gargalo/latência: semeadura em lote)

- [x] Semeadura de conta nova (ensure_classic_profile): bots
  (copia do blitz + semente), missoes e perfis gravados em lotes
  VALUES...WHERE NOT EXISTS (padrao Beta 290), com a mesma guarda
  via CAST das Betas 117/119/124. Medido local (mesma contagem das
  Betas 297-299): 1a carga do ranking Bermuda 2.249 -> 41 SQL
  (2.237 INSERTs -> 27 lotes de bots + 1 missoes + 1 perfis);
  ranking quente segue 10 SQL, 0 escrita. Evidencia:
  tests/test_beta300.py.
- [x] Missoes nos 3 caminhos (ensure, GET /missions, sync de
  Estudos): ~101 INSERTs -> 1 consulta por caminho. Medido:
  /missions de conta nova 142 -> 42 SQL, payload identico
  (18.714 bytes). Restam 16 SELECT+UPDATE do laco rating_peak so
  na 1a carga — candidato registrado p/ proxima rodada.
- [x] Conferencia 5x: (1) diff linha a linha de user.py contra a
  299 (2 helpers novos + 4 trocas de executemany; resto so repin
  de versao 299->300). Achado de desenho ANTES do codigo: lote
  unico copia+semente quebraria a copia — dentro de 1 INSERT o
  NOT EXISTS nao ve as linhas do proprio lote, a semente
  duplicaria/resetaria o rating copiado; corrigido com chamadas
  separadas copia->semente (provado pelo teste de reparo com
  rating 1234). (2) Borda/corrompido: gemea BLOB de missao nao
  duplica (provado); lote vazio nao emite SQL (copia vazia na
  conta nova); bots por modo 1..711 exatos, sem duplicar;
  ensure repetido idempotente; lote de 80 = 720 parametros
  (< 999 do SQLite antigo e do PG). (3) Corrida/transacao:
  mesmas travas de escopo e mesma transacao de antes
  (classic:{usuario} no ensure, user:{usuario} no /missions);
  lotes sao statements sequenciais na mesma transacao, copia
  grava antes da semente como no executemany original.
  (4) Permissoes/seguranca: sem endpoint/texto/resposta nova;
  valores sempre via placeholder (so contagem de placeholders e
  nomes de coluna constantes entram no f-string); traducao PG
  conferida via translate_sql (?->%s, WITH intacto) — servidor
  PG real nao disponivel nesta VM, padrao identico ao da Beta
  290 ja em producao. (5) Regressao: suite completa 500
  arquivos (499 tests + smoke) — 452 verdes; 48 falhas
  pre-existentes IDENTICAS na Beta 299 (conferido arquivo a
  arquivo rodando os 48 contra beta299-src: mesmos 48, nenhum
  a mais, nenhum a menos); Node 8/8 verde; smoke local
  /health 0.9.0-beta.300 + home 200.
- [ ] Laco rating_peak do /missions em lote (16 SELECT+UPDATE
  na 1a carga): proxima rodada, com o mesmo cuidado de guarda
  por linha da Beta 65.
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (registrado desde a 298).
- [ ] Prova de latencia em producao (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada).

## Beta 299 (rodada agendada 01:12 — gargalo/latência, endpoint por endpoint)

- [x] Pedido de amizade (POST /friends/request): existencia dos
  dois, bloqueio nos dois sentidos, amizade e tetos de pendentes
  fundidos em 1 consulta (antes 7 idas ao banco so nessas
  checagens). Medido local (mesma contagem das Betas 297/298):
  13 -> 8 SQL por requisicao. Ordem/textos das respostas identicos;
  bloqueio mutuo segue devolvendo o lado de quem bloqueou
  (block_between, Beta 147); reverso/existente/cooldown intactos.
  Evidencia: tests/test_beta299.py.
- [x] Ranking Bermuda (GET /classic/ranking) com simulacao
  vencida (>=10 min): a escrita da simulacao gravava 1 UPDATE por
  bot (711) mesmo sem mudanca; agora so os bots mudados, em UPDATE
  unico por lote de 80 (CASE WHEN), com a mesma guarda por bot da
  Beta 65 (rating = valor lido no inicio). Medido: rodada vencida
  de 1 dia 726 -> 20 SQL no total, 711 UPDATEs -> 5 em lote (352
  bots mudados de 711); ranking quente segue 10 SQL, 0 UPDATE.
  Evidencia: tests/test_beta299.py + sonda CASE com bot_number
  inteiro/BLOB e guarda (feita na conferencia 5x).
- [x] Conferencia 5x: (1) diff linha a linha das duas mudancas;
  pegou 1 placeholder faltando na consulta fundida (12 no SQL,
  11 fornecidos -> erro reproduzido pelo teste novo e corrigido
  antes da suite; pins de versao repinados (beta298->beta299 nos
  testes) e AST de social.py re-travado nos 3 testes que passam na
  298 (178/179/180) com o motivo Beta 299). (2) Borda/corrompido: EXISTS/COUNT fundidos sao
  deterministas (gemeas BLOB via CAST como antes); CASE casa
  bot_number int/texto/BLOB porque o parametro vem da propria
  linha lida; lote vazio nao emite UPDATE. (3) Corrida/transacao:
  trava do par segue antes da leitura fundida; contadores
  fundidos sao neutros ao UPDATE do reverso vencido (a linha do
  reverso nao conta em nenhum dos dois tetos); simulacao segue
  sob a trava classic:{usuario}:{modo} com claim guardado.
  (4) Permissoes/seguranca: sem endpoint novo, sem texto novo de
  resposta, oraculo de bloqueio preservado (404 indistinto).
  (5) Regressao: suite Python completa 498 arquivos — 450 verdes;
  48 falhas pre-existentes identicas na Beta 298 (conferido arquivo
  a arquivo: mesmos rotulos de contadores/AST antigos), nenhuma
  nova. Node 8/8 verde.
- [ ] Avatar do ranking online sem blob inline na primeira carga
  segue pendente (hash ja omite repetido desde a Beta 157/298;
  primeira carga com 100 fotos segue inline — coluna de hash/
  endpoint dedicado fica p/ rodada propria com desenho).
- [ ] Prova de latencia em producao (Render<->Neon) e em aparelho
  real: pendentes do push/deploy/teste do Gabriel.
- [x] MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas
  (nenhum item de lista fechado nesta rodada; os itens abertos
  restantes dependem do Gabriel/infra).

## Beta 298 (fluidez e partida que funciona)

- [x] Bot nunca trava: resgate 4s, backoff curto, fallback legal
  heuristico apos falhas repetidas (tests/test_beta298.py).
- [x] Relogio sem pulo: /state desconta vez do bot com teto;
  cliente monotono na mesma assinatura; desistir congela e retenta.
- [x] Desafio direto persistente 30 min p/ amigo offline/invisivel,
  sino com aceitar/recusar, Desafiar em Amigos e so p/ amigo,
  Google do destinatario no envio.
- [x] Link ?join= so sai apos sucesso; retry persistente; retoma
  apos tutorial; error_code google/active acionavel.
- [x] Latencia: travas de escopo nos POSTs sociais quentes;
  checagens do desafio 7->1 consulta; identidade 2->1.
  Pendente: avatar do ranking sem blob inline (hash ja omite
  repetido) e prova de latencia em producao.
- [x] Largura 360px: casas Kids/ABC sem min-height forcando
  largura; notacao rola no wrap; pos-partida 38dvh.
  Pendente: prova em aparelho real (Gabriel/Guilherme).

## Beta 295 (revisao da 294 + adendos dos prints)

- [x] Pacote sem banco/segredo: scripts/package_beta.py exclui
  *.db/*.db-wal/*.db-shm/.env (so .env.example) e falha se entrar.
- [x] Tailwind regenerado + teste de cobertura de classes;
  gzip tambem em /static/ (.js/.css/.svg, nunca 206/SSE);
  SW precache i18n so en + idioma ativo por mensagem.
- [x] Loja premium sem aba separada: capas/pecas/molduras nas
  abas da categoria, preco em pentacoin + selo, previas reais,
  arte lendaria distinta, nome brilhante/aura visiveis.
- [x] Diplomas: resgatar credita 1x, fixar na Vitrine (3, ou 4
  com slot premium) do diploma e da aba, chips no perfil.
- [x] Barrinha so Stockfish generico; bot nomeado na forca dele;
  Rei da Lagoa (13, 1967) jogavel na aba Bots valendo Bermuda.
- [x] Relogio: ausencia na vez do bot nao cobra o bot; na vez do
  jogador o tempo real fora conta; centesimos < 1 min; bateria
  de ritmos x incremento nos dois lados.
- [x] Coordenadas em Estudos (brancas/pretas, 11 idiomas);
  analise com descricao visivel sem rolar e tabela alinhada;
  Voltar ao Menu primeiro em todos os fins (teste enumera).
- [x] Login sem flash (so primeira vez/logout manual); ABC
  auditado (espeto corrigido); Kids so memoria embaralhada;
  problema resolvido nao repete; i18n dinamico/options sem
  residuo; musica para ao sair e comeca no primeiro gesto.
- [x] Ranks mobile: lista rola sem encolher linha (flex:none),
  altura util sem barra inferior esconder o fim.
- [ ] Teste em aparelho real, push/deploy e resgate ADM:
  pendentes do Gabriel. Listas 482/18 e 255/45 inalteradas.

## Beta 294 (nome/capa/moldura em tudo + relogio do bot)

- [x] Relogio do bot: desconto = pensamento inteiro (parede ou
  think_ms, o maior), sem teto; resgate idem; 10+5 pensou 10 s
  fecha 9:55 em todos os ritmos (tests/test_beta294_clock.py).
- [x] Renomear propaga: exibicao le display_name atual em clube,
  ranks, amigos, chat/DM, desafios, partida/espectador, replay.
- [x] Capa nos ranks (online/Bermuda), clube, amigos, partida.
- [x] Moldura nos cabecalhos da partida (online/bot/espectador).
- [x] Perfil clicavel no clube e na partida (botao/teclado).
- [x] Voltar ao Menu primeiro, grande e sempre visivel no
  pos-partida (sticky + rolagem zerada no fim; regressao em
  test_beta294_identity.py).
- [x] Resultado da analise: fases, total, performance estimada,
  contagem por mineral e descricao ao tocar (11 idiomas;
  test_beta294_analysis.py).
- [x] Missoes: resgatavel no topo, resgatada nas concluidas,
  missoes do dia 5/dia com rotacao seg-dom e resgate 1x/dia
  (test_beta294_missions.py).
- [x] Economia auditada e precos reajustados por faixa
  (total 5.700 -> 14.410, mediana 190 -> 430, teto 450 -> 1.350).
- [x] Conquistas 3 abas: Titulos | Diplomas (30) | Vitrine (ate 3
  no perfil); missoes fora da tela e do contador.
- [x] Pentacoin: catalogo 10/10/10 animado + utilidades, pacotes
  desligados, concessao rara 1x, ADM com premium automatico.
- [ ] Teste visual do Gabriel no PC/celular (clube, ranks, partida,
  pos-partida com Voltar ao Menu).

## Beta 293 (fluidez e carregamento, 6 itens)

- [x] Poll leve na minha vez (tickTakeback/pollFirstMoveState via
  pollFetchState, history_len, timeout 5 s, tbBusy liberado).
- [x] Fins de partida completos no cliente (lista do servidor).
- [x] samePosition: en passant chess.js x python-chess nao
  redesenha o tabuleiro nem corta animacao.
- [x] Tailwind estatico local (sem CDN), no SW, fora da CSP.
- [x] Traducoes em static/i18n/<idioma>.js (en + ativo no boot,
  troca sob demanda, precache offline); HTML 2,21 MB -> 1,02 MB.
- [x] Gzip no Flask para texto grande (HTML ~251 KB).

## Beta 292 (relatos do Gabriel no celular + correcao grave de conta)

- [x] ABC sem bolinhas apos concluir; exercicio so conclui apos
  todos os movimentos da demonstracao (2 passos torre/cavalo/
  dama/rei), erro nao avanca, progresso por id intacto.
- [x] Tempo personalizado somente em convite direto e link;
  bot/Bermuda/fila/clube/restore recusam no servidor; convidado
  ve o ritmo e a partida nasce com ele.
- [x] Menu de ritmo/cor/idioma abre para cima quando nao cabe,
  sem corte da bottom nav nem clip dos ancestrais.
- [x] Bots: clamp pela faixa real do Stockfish (SF 15.1 max 2850
  quebrava o Fish), Fish 3000 forca total, selecao sincronizada
  com payload, slider vale p/ bonus, bot fraco recalibrado por
  benchmark (ACPL monotonico no geral).
- [x] GRAVE: Sair da conta + Trocar de conta do Google em
  Configuracoes > Seguranca; prompt=select_account sempre;
  logout invalida sessao sem auto-login; duas contas Google
  (mock) isoladas. Evidencia: `tests/test_beta292_bugs.py`.
- [x] CI: Pillow 11.3.0 (76 vulnerabilidades, pip-audit vermelho
  no run #41 da 291) -> 13.0.0 com lock/hashes regenerados;
  pip-audit exit 0; actions repinadas node24 por SHA conferido.
- [x] Offline preservado (requisito do Gabriel): shell v292 no
  service worker, Kids/ABC no precache, assets ?v=beta292,
  sw_test verde (offline serve shell; fora da raiz nao disfarca).
- [ ] Confirmacao do Gabriel no celular apos deploy da 292
  (menu, ABC, convite personalizado, trocar de conta, Fish).
  Listas: MELHORIAS_500 482/18, MELHORIAS_300 255/45.

## Beta 291 (checklist do Claude auditado item por item; Kids aninhamento corrigido na raiz, ABC largura/numeros, Ouvir encadeado, guia Camargo sem sobras, cache beta291)

## Beta 290 (bugs do teste real do Gabriel na 289)

- [x] Mate encerra na hora na tela (relogio congela no terminal
  local, sem reenvio atras da trava, missoes em lote).
- [x] Queda das pecas do perdedor visivel (1,9 s escalonado apos a
  espada, reduced-motion/skip respeitados).
- [x] Bot forte nunca joga aleatorio; piso de busca no relogio
  baixo; forca anunciada = UCI_Elo por faixa.
- [x] Precisao sem desconto duplo; partida Gabriel x Fish como
  caso fixo do benchmark (pretas bem abaixo de 80).
- [x] PGN com nick atual; Voltar ao Menu visivel (foco/tablet/
  desktop); pooler do Neon sem options; lista de idiomas mobile
  completa, tocavel e fechando ao tocar fora.
- [x] ABC capitulo 1 com pecas; Ouvir toggle ABC/Kids; Kids/ABC
  com carregando/erro/retry (nunca vazios); voltar no topo dos
  cursos e aos Estudos; /auth/me com retry (login nao repete com
  cookie valido); guia e avatar do bot Camargo = bonequinho de
  boina em tudo.
- [ ] Confirmacao visual/tatil do Gabriel apos deploy da 290 e
  calibracao UCI_Elo (item 350, sem Stockfish nesta VM).
  Evidencia: `tests/test_beta290_bugs.py`.

## Beta 120 (rodada agendada 15 min, fila da Beta 119 + auditoria)

- [x] Jogo: calib2 negativo liquida, claim parcial libera e
  retry completa, FEN BLOB, missão negativa curada, cota de
  abortos BLOB, bot_number BLOB, fila clampada/google em
  branco, lease vazia fail-closed (300#48 fechado por desenho,
  workers=1). Evidência: `tests/test_beta120_audit.py`.
- [x] Social/auth: GET clube/missões/ranking sem trava de
  escrita quando nada vencido (300#83/138 parciais),
  homóglifos recusados sem banir alfabeto, poda remember com
  graça, farm doar+reset (top-up 1x/24h), logout só-remember
  revoga, guerra com cooldown (500#311 fechado), amizade com
  teto/cooldown (500#253 parcial). Evidência: mesmo teste.
- [x] Frontend: teclado nos tabuleiros de Estudos (setas/
  Enter/Esc + anúncio), tutorial fr/ru com gambitos e passo
  de missões completo nos 6 idiomas, studyBusy na janela de
  450 ms, daily sem pular o continuar, resize/rotação,
  estado corrompido saneado, storage bloqueado sem travar.
  Evidência: mesmo teste (estrutural/Node).
- [x] MELHORIAS_300 48 fechado (174/126); 42/83/138 parciais.
  MELHORIAS_500 311 fechado (56/444); 253 parcial.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 119 (rodada agendada 15 min, fila da Beta 118 + auditoria)

- [x] Gambitos completos nos 7 idiomas: idea de variants/
  exercises e nomes das variantes (100 ideias x 5 novos).
  Evidência: `tests/test_beta119_audit.py` + gambit_data_test.
- [x] Estudos: totais dos dados (300#286 fechado), troca de
  seleção no gambito, checkpoint sem gravar estado inteiro,
  idioma sem reiniciar puzzle/exercício em andamento.
  Evidência: mesmo teste (estrutural/Node).
- [x] Jogo: username BLOB liquida rating, semente/exibição
  clampadas, cache de análise BLOB normalizado, takeback
  com teto físico, claim_timeout repara futuro, replay
  BLOB sem 500. Evidência: HTTP+banco.
- [x] Social: JPEG entre scans sem GPS, missão/voto/
  presença/bot clássico BLOB sem duplicar, desafio/chat
  BLOB expirando, Accept-Language q em qualquer posição.
  Evidência: HTTP+banco+função.
- [x] MELHORIAS_300 286 fechado (173/127); 285/226 parciais.
  MELHORIAS_500 inalterada (55/445); 332 parcial.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 118 (rodada agendada 15 min, fila da Beta 117)

- [x] Notes dos gambitos nos 7 idiomas (es/fr/ru/de/hi novos, 41
  notas x 5); variants/exercises idea seguem pt/en (fila).
  Evidência: `tests/test_beta118_audit.py`.
- [x] Toggles de settings em fila serial no cliente (postProfileSettings):
  POSTs na ordem dos cliques, sem resposta fora de ordem gravando o
  valor velho. Evidência: mesmo teste (Node, ordem provada).
- [x] Textos dinâmicos localizados: classicModeName (ranking/selo/
  resumo), formatEloRange e brasões de clube (title/aria) nos
  7 idiomas. Evidência: mesmo teste (Node + estrutural).
- [x] Relógios com teto 86400 s (_capped_clock em state/move/settle/
  payload) e last_move_time muito no futuro reparado para agora com
  guarda pelo valor cru (skew de 5 s preservado). Evidência: HTTP+banco.
- [x] MELHORIAS_500 302, 305 e 309 fechados (55 feitos/445 abertos);
  MELHORIAS_300 inalterada (172/128). Rematch clássico amarrado à
  partida encerrada do jogador, decisão presa na sessão (sem rerrolar,
  sem login 401). Evidência: HTTP.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 117 (rodada agendada 15 min, auditoria profunda)

- [x] Jogo: claim sem queimar sem registro (#42 parcial), terminal
  antes de timeout, abort de jogador/bandeira, fila/perfis/missões/
  games.id BLOB, resgate com turn corrompido, lease com token
  (#48 parcial), anti-farm UCI válido, award CAST/rowcount,
  claim_draw BLOB, takeback assisted. Evidência:
  `tests/test_beta117_audit.py` (HTTP+banco).
- [x] Social/user/auth: cura de clubes CAST, BLOB social, WebP
  whitelist/JPEG dois SOF, tipos estritos, país ISO/q, display
  duplicado, enquete/perfil fail-closed, auth_time futuro,
  throttle casefold, desafios DESC, remover amigo, silenciado,
  girar convite, is_admin fonte única. Evidência: mesmo teste.
- [x] Frontend/tradução: mapa reverso anti-envenenamento,
  showTranslated, Estudos refreshLanguage, aria/title/alt,
  travas/escapes/guards. Evidência: mesmo teste (Node).
- [x] MELHORIAS_300 160, 238, 239, 257, 259 fechados (172/128);
  42, 48, 83, 226 parciais. MELHORIAS_500 17, 246, 254, 289
  fechados (52/448); 288, 332 parciais.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 116 (rodada agendada 15 min, auditoria profunda)

- [x] Jogo: rematch parcial sem desfazer presença (#10),
  liquidação com game_id explícito fail-closed (#45),
  idempotência BLOB, paridade sem turn, incremento clampado, selo
  fail-closed, cleanup CAST, esgotamento com aviso sem consumir
  claim (#42 parcial), lease com expurgo/teto (#48 parcial).
  Evidência: `tests/test_beta116_audit.py` (HTTP+banco).
- [x] Social/user/auth: remember fail-closed, presente
  BLOB/desconhecido, IntegrityError 409 (#78), GET clube com
  payload fresco (#83 parcial), XP/checkin/meta/mute BLOB,
  enquete/RSVP/guerra fail-closed, reset/delete/Estudos/promo
  CAST, Google CAST (#86), JPEG no primeiro EOI real.
  Evidência: mesmo teste.
- [x] Frontend/tradução: missões 101/101, ajuda 40/40, loja
  38/38 + raridades 5/5, earned_note 5/5 nos 6 idiomas; walker
  escopado, data-no-translate, setLocalizedText, setLanguage sem
  polling. Evidência: mesmo teste (Node).
- [x] MELHORIAS_300 10, 45, 73, 78, 86 fechados (167/133);
  42, 48, 83 parciais seguem abertos. MELHORIAS_500 inalterada
  (48/452).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 114 (rodada agendada 15 min, auditoria profunda)

- [x] Social/contas: estorno de presente pendente no reset/delete
  do destinatário (sem farm/duplo), login acentuado caixa alta/NFD,
  anti-impersonação NFC (display e clube), inventário BLOB nas
  guardas, clube fail-closed e tipos errados sem apagar (RSVP/
  featured). Evidência: `tests/test_beta114_audit.py` (HTTP+banco).
- [x] Frontend: Estudos saneados, inlineArg em membros, completeLogin
  saneado, storage bloqueado sem travar, safeNum no innerHTML e
  relógio sem NaN. Evidência: mesmo teste (Node + estrutural).
- [x] Jogo/rating: guardas CAST status/game_type, rating clampado,
  last_move_time BLOB, teto de ofertas de empate, anti-oráculo BLOB
  e ranked/chat/replay/claim_timeout sem 500. Evidência: mesmo teste.
- [x] MELHORIAS_500 235, 329, 436, 439 fechados (45/455);
  MELHORIAS_300 inalterada (162/138). Item 325 segue aberto
  (desbane não tratado).
- [ ] G2: history_unchanged só compara tamanho (fila; exige
  protocolo cliente/servidor).
- [x] Poll /state só omite histórico com tamanho E assinatura iguais
  (G2); divergente/sem assinatura volta integral. Evidência: Beta 115,
  HTTP + Node (assinatura JS == Python).
- [x] Identidade/status em BLOB e status desconhecido não furam
  anti-oráculo, replay, análise nem revanche (fail-closed).
  Evidência: Beta 115, HTTP/banco.
- [x] Bandeira caída/posição terminal liquidam antes de desistência
  automática da fila e nas rotas de empate/desistência.
  Evidência: Beta 115, HTTP (timeout/afogamento).
- [x] Economia social sem cunhagem: estorno clampado, expiração
  fail-closed, teto diário de guerra, reset anti-farm de Estudos,
  claim com coins texto. Evidência: Beta 115, HTTP/banco.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 113 (rodada agendada 15 min, auditoria profunda)

- [x] Frontend (MELHORIAS_300 224, 225, 233, 236, 249, 250, 254,
  255, 261, 265, 266, 270, 271, 273, 284): polls com timeout e FEN
  validado, onclick/CSRF seguros, tradutor sem texto do usuário,
  Missões sem expulsão, toast/online sem timer velho, barra
  inferior no idioma atual, dados corrompidos saneados e Estudos
  robustos. Evidência: `tests/test_beta113_audit.py`.

## Beta 112 (rodada agendada 15 min, auditoria profunda)

- [x] Sessões: login limpa só os próprios expirados e poda em lote;
  predecessor de rotação marcado (`rotated_at`), logout poupa token
  normal vencendo em <=60 s; falha ao emitir token não muta a sessão.
  Evidência: `tests/test_beta112_audit.py`.
- [x] Banco: curas legadas de calibração como migração única;
  índice único pulado por duplicado avisa no log. Evidência: mesmo
  teste.
- [x] PostgreSQL: tradutor não reescreve literal/comentário, cache
  invalidado por tabela serial nova e pool só entrega conexão
  checada. Evidência: mesmo teste.
- [x] `has_uci_format`/`has_valid_fen` com nomes honestos e apelidos
  de compatibilidade. Evidência: mesmo teste.

## Beta 111 (rodada agendada 15 min, auditoria profunda)

- [x] Motor reutilizado que falha ao reconfigurar é descartado e
  substituído; timeout vale no reuso; emergência com log.
  Evidência: `tests/test_beta111_audit.py`.
- [x] Análise sem desperdício em posição terminal, orçamento
  proporcional em partida curta e posição repetida consistente.
  Evidência: mesmo teste.
- [x] Livro: linha gigante pulada e posição inicial é teoria.
  Evidência: mesmo teste.
- [x] Rate limiter monotônico/deque, username sem só-pontuação nem
  homóglifo misturado, poda de sessões em 12 e colisão de
  ADM_PROMO_CODE com log. Evidência: mesmo teste.

## Beta 110 (rodada agendada 15 min, auditoria profunda)

- [x] Login/cadastro não restauram sessão pelo remember-token (senha
  errada não autentica nem rotaciona o token). Evidência:
  `tests/test_beta110_audit.py`.
- [x] Erros de API sempre JSON (prefixos únicos) e request_id do 500
  no log com path sanitizado. Evidência: mesmo teste.
- [x] Payload de auth: inventory como lista, selos mais recentes com
  total/truncamento explícitos. Evidência: mesmo teste.
- [x] Senha legada em texto puro troca com a senha certa e grava hash;
  username/google_sub em BLOB não barram login/Google/país.
  Evidência: mesmo teste.
- [x] auth_me sem conta apaga o cookie persistente; encerrar sessão
  num helper só; cobertura de PUBLIC_ENDPOINTS/OWNER_FIELDS.
  Evidência: mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 109 (rodada agendada 15 min, auditoria profunda)

- [x] Avatar WebP sem flags EXIF/XMP/ICC órfãs e sem chunk truncado
  gravado; PNG sem IDAT e JPEG sem scan recusados (estrutura
  completa). Evidência: `tests/test_beta109_audit.py`.
- [x] Purge de referências remove só a menção inteira do username
  ("anabela" intacta ao apagar "ana"). Evidência: mesmo teste.
- [x] Sem conta não cria perfil/missões/bots clássicos fantasma.
  Evidência: mesmo teste.
- [x] Bio recusa zero-width; saldo de moedas da resposta relido do
  banco; promo unlock_all conta no promo_count. Evidência: mesmo
  teste.
- [x] Temas de Estudos/gambitos: falha de leitura vai ao log e não
  cacheia {} para sempre. Evidência: mesmo teste.
- [x] Nota de missão pelo event_key com awarded_at decodificado;
  matchmake exclui bot anterior com bot_number em BLOB. Evidência:
  mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 108 (rodada agendada 15 min, auditoria profunda)

- [x] Feed do clube não grava mais `b'...'` quando o detalhe vem em
  BLOB do banco (nome do clube adversário na guerra). Evidência:
  `tests/test_beta108_audit.py`.
- [x] Settings do clube compara privacidade/destaque decodificados:
  colíder reenviando a privacidade atual não leva 403 e destaque
  obsoleto em BLOB não quebra o salvar. Evidência: mesmo teste.
- [x] Autor apaga a própria mensagem mesmo com `sender` em BLOB;
  membro comum segue sem apagar mensagem alheia. Evidência: mesmo
  teste.
- [x] Convites de clube com teto de 50 pendentes, expiração dos
  velhos do clube todo e lista do jogador com 50 (não esconde
  antigos válidos). Evidência: mesmo teste.
- [x] Enquete recusa opções repetidas, tem teto de 5 abertas e
  expira em 30 dias (voto recusado e payload `closed`). Evidência:
  mesmo teste.
- [x] Evento de clube com teto de 20 futuros e no máximo ~1 ano à
  frente; RSVP do payload cortado em 100 nomes com `going_count`.
  Evidência: mesmo teste.
- [x] Torneio interno vencido vira `finished` (detalhe e criação) e
  há teto de 3 ativos por clube. Evidência: mesmo teste.
- [x] Guerra pendente com `created_at` corrompido expira e libera os
  clubes; guerra ativa com `ends_at` corrompido encerra na
  sincronização. Evidência: mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 107 (rodada agendada 15 min, auditoria profunda)

- [x] Poll de 800 ms não devolve o histórico inteiro quando nada
  mudou (`?history_len=N` + `history_unchanged`; polls PvP e
  espectador mesclam o histórico local). Evidência:
  `tests/test_beta107_audit.py`.
- [x] Lock de análise espera no máximo 50 s; sem vaga, 503 para
  tentar de novo, com a referência limpa no timeout. Evidência:
  mesmo teste.
- [x] `search_users` usa o helper único `_like_escape` (sem cópia
  inline). Evidência: mesmo teste.
- [x] Busca acha nomes com e sem acento nos dois sentidos ('joao'
  acha 'JOÃO Costa'; 'Ângela' acha 'angela'). Evidência: mesmo
  teste (HTTP).
- [x] Partida encerrada com `winner` NULL é 'unknown' no histórico
  e em `stats.unknown`, não aborto nem derrota. Evidência: mesmo
  teste.
- [x] Payload extra do clube corta `members_stats` em 500, com
  `members_total`/`members_truncated`; agregados usam todos os
  membros. Evidência: mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 106 (rodada agendada 15 min, auditoria profunda)

- [x] Varredura de expirados do /notifications é global (presente e
  rematch vencidos de qualquer jogador expiram; estorno guardado por
  rowcount, sem duplicar). Evidência: `tests/test_beta106_audit.py`.
- [x] Duplicata de presente devolvida na hora do aceite e no ramo
  "já possui" (moedas do outro remetente não ficam travadas 7 dias).
  Evidência: mesmo teste.
- [x] Brasão com badge_id em BLOB mostra nome/ícone certo na lista e
  no detalhe. Evidência: mesmo teste.
- [x] Voltar a private_password exige senha nova; só a senha nova
  vale no join; reenviar a privacidade atual segue sem senha.
  Evidência: mesmo teste.
- [x] Visitante vê checkins/weekly_report e missão de check-ins com
  o total real do clube (por membro segue privado). Evidência: mesmo
  teste.
- [x] Sair/expulso cancela desafios, convites e pedidos abertos
  (convite cancelado não é aceitável; desafio cancelado não é
  aceitável). Evidência: mesmo teste.
- [x] Desafio de clube recusa modo incompatível com o ritmo na
  criação e no aceite (legado divergente também). Evidência: mesmo
  teste.
- [x] Não-membro leva 404 ao sair; líder em BLOB sai com sucessão;
  is_leader certo na lista e no detalhe. Evidência: mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 101 (rodada agendada 15 min, auditoria profunda)

- [x] `calibrated` em BLOB/texto não pula a 1ª calibração nem semeia
  o Bermuda com rating cheio (`_safe_int` nos 3 pontos de
  `core/rating.py`). Evidência: `tests/test_beta101_audit.py`.
- [x] Histórico e estatísticas do perfil com `white_user`/`winner`
  em BLOB: aparecem certos (CAST no SQL + comparações decodificadas).
  Evidência: mesmo teste (HTTP).
- [x] Guerra de clubes: partida com textos em BLOB pontua no sync
  (CAST nos JOINs/IN) e empate em BLOB vale 0,5 no payload (não
  vitória das pretas). Evidência: mesmo teste.
- [x] PGN com `winner`/`time_initial` em BLOB: resultado certo e
  TimeControl sem `b'180'`. Evidência: mesmo teste (HTTP).
- [x] Nota de missão (`earned_note`) decodificada: adversário e
  vitória/derrota certos com BLOB. Evidência: mesmo teste (HTTP).
- [x] `_settle_expired_clock` (MELHORIAS_300 #5) e participante
  decodificado em claim_draw/draw_offer/takeback/resign; revanche
  com par NULL/BLOB sem TypeError (300 #15). Evidência: mesmo teste.
- [x] Toast "PGN copiado!" no idioma escolhido + forma curta em
  espanhol. Evidência: mesmo teste (estrutural).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 100 (retomada da revisão contínua a cada 15 min)

- [x] `turn` corrompido (texto/BLOB) não joga pelo lado errado nem
  dá 500: /move, /claim_timeout e /claim_draw usam a vez efetiva do
  FEN (409 se o FEN também estiver podre). Evidência:
  `tests/test_beta100_audit.py` (HTTP antes/depois).
- [x] `classic_mode` em BLOB liquida Bermuda (rotas + core/rating).
  Evidência: mesmo teste (delta -152 com BLOB, igual ao texto).
- [x] Tradutor PostgreSQL sem resíduo COLLATE (ORDER BY vira
  LOWER()) e julianday(col) com cast seguro (texto corrompido vira
  NULL como no SQLite, sem explodir). Evidência: mesmo teste
  (translate_sql) + suíte.
- [x] theme BLOB não derruba o sync de Estudos; standings de
  torneio e cargo de clube em BLOB respondem 200 decodificado.
  Evidência: mesmo teste (HTTP).
- [x] Apagar mensagem de clube respeita a hierarquia (só autor ou
  cargo estritamente maior). Evidência: mesmo teste (vice 403,
  líder 200).
- [x] Cadastro serializado: gêmeas acentuadas simultâneas não
  escapam (BEGIN IMMEDIATE + advisory lock no PG); sequencial
  segue 409. Evidência: mesmo teste.
- [x] featurePhrases sem bloco duplicado: inglês sem espanhol
  enxertado, hindi completo (55 frases do bloco Beta 50), 6 frases
  novas nos 7 idiomas, mesmos conjuntos de chaves nos 6 idiomas.
  Evidência: mesmo teste (estrutural por bloco).
- [x] Clipboard guardado (PGN/link/e-mail com fallback), resumo do
  beta.js no idioma, travas de duplo envio nos POSTs que faltavam
  e busca de usuários traduzida. Evidência: mesmo teste +
  `node --check` externos/inline.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 99 (revisão geral final — meta das 99 betas)

- [x] Senha comum/vazada recusada no cadastro/troca (blocklist
  pt/en com dígitos finais), sem trancar conta antiga no login.
  Evidência: `tests/test_beta99_audit.py`.
- [x] Hash de senha pinado (scrypt) em todos os pontos, constante
  única. Evidência: mesmo teste (varredura dos 4 arquivos).
- [x] Headers reforçados (CSP, Permissions-Policy, CORP) e cache
  immutable real em /static/ versionado. Evidência: mesmo teste.
- [x] Avatar JPEG sem vazar EXIF/GPS após lixo ou após o EOI.
  Evidência: mesmo teste.
- [x] Banner de fim de partida e 21 frases nos 7 idiomas; pós-jogo
  mobile com teto e rolagem interna; rascunho de chat preservado;
  trava na fila ranqueada; safeDecode/safeId. Evidência: mesmo
  teste + node --check + 465 IDs sem duplicar.
- [x] Listas atualizadas sem inventar número: MELHORIAS_300 52
  feitos/248 abertos; MELHORIAS_500 41 feitos/459 abertos
  (707 abertos = roteiro futuro, não obrigação da meta).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel,
  PostgreSQL real e push/deploy (dependem dele/infraestrutura).

## Beta 98 (textos do cliente são string de verdade)

- [x] Campos de texto gravados/exibidos recusam JSON não-texto (400)
  em vez de gravar a repr do Python: senha/username no cadastro e
  login, nome de exibição, bio, nome/descrição/senha de clube,
  textos das configurações do clube, apelido/título de membro, nome
  de torneio e conteúdo de DM/chat de clube/chat de guerra.
  Evidência: `tests/test_beta98_audit.py` (reproduz cada campo por
  HTTP, confere que nada foi gravado e que o fluxo em texto segue
  funcionando).
- [x] Sem escrita parcial: apelido válido + título não-texto na mesma
  chamada não grava nada (checagem de tipo antes de qualquer UPDATE).
  Evidência: mesmo teste.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 97 (funções novas + listas)

- [x] Baixar PGN, copiar FEN final, copiar nick, atalhos de teclado e
  restaurar preferências do aparelho, escondidos em pós-jogo/
  Configurações, textos nos 7 idiomas. Evidência: `test_beta97_audit.py`.
- [x] Listas avançadas sem inventar número: MELHORIAS_300 49 feitos/
  251 abertos; MELHORIAS_500 30 feitos/470 abertos (roteiro 98–99).

## Manutenção e qualidade (Beta 95)

- [x] Varredura geral backend+frontend com lista única de 300 itens
  (`MELHORIAS_300.md`): 42 implementados, 258 `[ ]` para as próximas
  betas. Evidência: teste `test_beta95_audit.py` + suíte completa.
- [x] Comentário de módulo em português em todos os `.py` principais e
  mapa de seções do cliente. Evidência: cabeçalhos nos arquivos.
- [x] Helpers de saneamento únicos (`core/sanitize.py`), sem cópias
  divergentes em 6 módulos. Evidência: grep sem def local restante.

## Geral e fluidez

- [x] Mobile primeiro, menus claros, pouca informação na tela e sem
  explicações do que cada coisa faz na partida. Evidência: prints do
  Gabriel e ajustes das Betas 23–36.
- [x] Foco/coordenadas/vibração/animações em Configurações, não na partida.
  Evidência: Beta 8, interruptores em Acessibilidade.
- [x] Botão de voltar ao menu visível na partida e no pós-jogo.
  Evidência: Beta 36, controles pós-jogo antes da notação.
- [x] Pós-jogo no celular fixo na base da tela (mesmo lugar da barra de
  partida): resultado e Voltar ao Menu visíveis sem rolar. Evidência:
  Beta 45, CSS de `#post-game-controls` no celular.
- [x] Telas principais traduzidas nos 7 idiomas também nos textos
  montados em JS (Iniciar Partida Contra Bot, Gerar Link, Partida
  Concluída, Jogar Revanche, Cancelar proposta, Foto de perfil
  atualizada, Copiado). Evidência: Beta 45, `localizeStaticPhrase` nos
  pontos auditados e frases novas nos dicionários.
- [x] Nome/versão Beta e documento do que foi feito a cada versão
  (`BETA_CHANGELOG.md`).
- [x] Testes automatizados dos fluxos principais, do login a excluir conta.
  Evidência: suíte em `tests/` (13 arquivos na Beta 36).
- [x] Polling online sem empilhar requisições em rede lenta.
  Evidência: Beta 37, trava de consulta em andamento no PvP e espectador.
- [x] Consulta de estado da partida sem reconstruir o tabuleiro duas vezes.
  Evidência: Beta 37, `game_state` reutiliza o tabuleiro montado.
- [x] Alertas de voltar-lance/empate traduzidos nos 7 idiomas (aceitou,
  recusou, lance desfeito, "Aguardando…", proposta de empate).
  Evidência: Beta 47, `localizeStaticPhrase` nos avisos e
  `tests/test_beta47_audit.py`.
- [x] Poll de voltar-lance/empate (2 s) não duplica a consulta do poll
  principal (800 ms) na vez do adversário. Evidência: Beta 47, guarda
  `if (pvpPollInterval) return;` e barras atualizadas na resposta dele.
- [x] Sem emojis no jogo: ícones da navegação em SVG desenhado e textos
  claros nas telas. Evidência: Beta 38 e `tests/test_beta38_no_emoji.py`.
- [x] Sem dingbats com cara de emoji como ícone (raio, brilho, estrela,
  ampulheta, cronômetro, pausa): ritmos só com número, presente e
  estrela de missão em SVG, pausa/reproduzir em SVG. Evidência: Beta 45
  e `tests/test_beta44_audit.py`.
- [x] Timer do ranking desliga ao sair de Ranks e não consulta com a aba
  escondida. Evidência: Beta 45, `clearInterval(window._rankTimer)` ao
  trocar de área e guarda `document.hidden` no refresh.
- [x] Chat de amigo e painel de notificações só redesenham quando o
  conteúdo muda (rolagem e botões preservados). Evidência: Beta 45,
  assinatura de conversa e comparação de markup.
- [x] Espera de link de desafio sem empilhar consultas em rede lenta.
  Evidência: Beta 45, trava `challengeWaitInFlight` + `document.hidden`.
- [x] Resgate do bot sem lost-update: dois polls concorrentes não jogam
  o lance duas vezes. Evidência: Beta 45, guarda de turno+histórico no
  UPDATE e teste `test_beta44_audit.py`.
- [x] Análise de partida longa cabe no tempo do servidor (~40 s de
  orçamento total, em vez de 0,6 s × lances sem teto). Evidência: Beta
  44, `core/analysis.py`.
- [x] Fila ranqueada sem escrita duplicada por consulta e limpeza da
  fila no máximo 1× por minuto. Evidência: Beta 45.
- [x] Índices de limpeza e busca (`game_chat.created_at`,
  `auth_sessions.expires_at`, `games(status, game_type)`). Evidência:
  Beta 45, `core/db.py` e teste de índices no banco.
- [x] Boot sem ler todas as senhas (só legadas em texto puro). Evidência:
  Beta 45, filtro no SELECT de migração.
- [x] Sem portão de calibração no servidor: ranking e pareamento do
  modo clássico abertos para conta nova. Evidência: Beta 45, remoção
  dos dois bloqueios em `blueprints/user.py`.
- [x] Um clube = uma guerra pendente/ativa: declare bloqueia pendente
  dos dois lados e o aceite reconfere a ocupação antes de ativar.
  Evidência: Beta 78, `tests/test_beta78_audit.py` (B em 2 guerras ativas
  reproduzido antes/depois).
- [x] Rating/missões corrompidos (NULL, texto, NaN/infinito) não travam
  o fim da partida: liquidações saneiam e guardam com COALESCE.
  Evidência: Beta 78, fuzz de compute_update + `test_beta78_audit.py`.
- [x] Resgate do bot funciona em histórico legado (formato JSON antigo):
  guarda por turno + last_move_time, não pelo texto bruto. Evidência:
  Beta 78 e teste com JSON reordenado.
- [x] Análise de posição não serve de oráculo nem por conta alternativa:
  tabuleiro+vez de partida ativa que vale algo recusa (posição inicial
  pública continua livre). Evidência: Beta 78, `test_beta78_audit.py`.
- [x] Transporte do replay em SVG (sem glifos com apresentação emoji) e
  botões de Estudos sem ▶ decorativo. Evidência: Beta 78.
- [x] Inventário guardado em todas as escritas que disputam com o promo
  unlock_all: aceite de presente e compra gravam com guarda pelo
  inventário lido + releitura/união (o promo já guardava desde a Beta 66).
  Evidência: Beta 79, `tests/test_beta79_audit.py` (sequência antiga
  reproduzida em SQL: itens do promo sumiam; fluxos HTTP normais ok).
- [x] Meta semanal de clube não resgatável 2x na virada do ano: chave
  pela data da segunda-feira da semana, não por '%Y-%W'.
  Evidência: Beta 79, teste da chave em 28/12/2026–01/01/2027.
- [x] Apelido de membro respeita a hierarquia de cargos (oficial não
  edita apelido de cargo maior/igual, exceto o próprio), como o título.
  Evidência: Beta 79, teste HTTP (colíder→líder 403).
- [x] Chat de clube é interno: não-membro de clube público recebe
  `messages: []` (preview segue com nome/descrição/membros/desafios).
  Evidência: Beta 79, teste HTTP (não-membro e anônimo sem o chat).
- [x] Fila ranqueada tolera rating corrompido (NULL/texto): join saneia
  para 400 e o boot cura `rating IS NULL`. Evidência: Beta 79, teste HTTP.
- [x] Callback do Google com rate_limit (30/min, como o início do fluxo).
  Evidência: Beta 79, teste estrutural.
- [x] Tradutor PostgreSQL sem lacunas latentes conhecidas: julianday
  'now'/qualificado, MIN/MAX escalares com ?/coluna dos dois lados.
  Evidência: Beta 79, teste de `translate_sql` caso a caso.
- [x] Bandeira do perfil em SVG (não emoji), sem ▶ decorativo no
  tutorial/valores traduzidos, ping de presença com guarda de aba
  escondida, badges com trava em voo, 19 frases de diálogos/missões nos
  7 idiomas. Evidência: Beta 79, `test_beta79_audit.py` (estrutural) +
  `node --check`.
- [x] Rótulos da tela de clubes traduzidos nos 7 idiomas: estáticos
  (Ranking de clubes, Recomendados, Entrar com código, Mais do clube,
  Gerenciar clube), placeholders (busca, código, nome/descrição/senha
  do clube) e strings de JS (vazia da lista, Acessar, Senha, Aprovar,
  Aceitar/Recusar, Apelido, campos do gerenciamento, cores e
  privacidade com rótulo traduzido e valor cru preservado), letras
  V/E/D por idioma. Evidência: Beta 80, 98 frases novas nos 6 idiomas
  de `featurePhrases` + `tests/test_beta80_audit.py` (estrutural).
- [x] Textos visíveis da partida traduzidos: dicas da capivara (capyTip),
  nomes de abertura e destaques do `capybara-beta.js`, status do perfil
  (amigo/online/resultados/tipos de partida), diálogo de desistência e
  tempo personalizado. Evidência: Beta 80, `featurePhrases` +
  `window.localizeStaticPhrase` no beta.js e teste beta80.
- [x] Liquidações com rating/calib2 em texto curam o valor e liquidam
  (antes: guarda nunca casava, claim queimado perdia o rating), e o
  rating do bot Bermuda saneado não trava mais o fim da partida.
  Evidência: Beta 80, `tests/test_beta80_audit.py` (rating texto
  liquidado com 2 registros; bot Bermuda sem exceção).
- [x] Timeout detectado por espectador no `/state` é persistido e
  liquidado uma única vez (antes só variáveis locais: partida
  abandonada ficava `active` para sempre e bloqueava os dois
  jogadores). Evidência: Beta 80, teste HTTP com espectador amigo.
- [x] Dados corrompidos não derrubam mais: relógio cru no
  resign/empate/revanche, `describe_ratings`, contador de empate do
  bot, `float(last_move_time)` pós-releitura, guarda de missão com
  progress/completed NULL, xp/trophies/coins/rating de clubes e
  presentes, `item_price`/`fee` no estorno, contador de nome, rating
  dos bots clássicos e tema NULL de Estudos. Evidência: Beta 80 e
  `tests/test_beta80_audit.py`.
- [x] Mensagem fixada de clube público só para membro (a Beta 79
  fechou o histórico; a fixada vazava). Evidência: Beta 80, teste HTTP
  (não-membro `pinned_message: null`, membro lê).
- [x] Login sem DoS barato: `LoginThrottle.reset` (só roda após login
  bem-sucedido) limpa também o contador global por usuário. Evidência:
  Beta 80, teste unitário do throttle.
- [x] Sessão: token recém-emitido nunca é podado pela própria emissão
  e a emissão revalida `auth_version` (token emitido durante troca de
  senha/logout-all morre na hora). Evidência: Beta 80, estrutural +
  suíte de auth.
- [x] Tradutor PostgreSQL: `julianday(col)` com `AT TIME ZONE 'utc'`
  (não depende mais do TimeZone da sessão) e lacunas latentes
  fechadas (`datetime(col, ...)`, `julianday('literal')`, MIN/MAX com
  negativo, LIKE literal e `? = col` com COLLATE). Evidência: Beta 80,
  regressão sobre os 609 SQLs do app (só os 3 com julianday mudaram)
  + casos unitários no teste beta80. Sem PG real disponível aqui.
- [x] Aceite de revanche funciona (a Beta 80 quebrou com HTTP 500: um
  comentário dentro da tupla do INSERT engoliu o `time.time()`, com
  10 placeholders e 9 valores). Evidência: Beta 81, suíte da Beta 60
  vermelha antes (5 falhas) e verde depois +
  `tests/test_beta81_audit.py` (aceite normal/cruzado/duplicado,
  relógio texto e negativo limitados a >= 0).
- [x] `_safe_float` captura OverflowError (inteiro gigante) como as
  cópias de `_safe_int`; `/auth/me` saneia `calibration_games` e
  `display_name_changes` corrompidos em vez de devolver texto.
  Evidência: Beta 81, `tests/test_beta81_audit.py`.
- [x] Saldo NULL não perde mais prêmio: `award_game_coins` e o promo
  de moedas somam com `COALESCE(coins, 0)` (antes o prêmio sumia mas a
  idempotência/redemption já estava consumida); a guarda do unlock_all
  compara `COALESCE(coins, 0)` (antes `NULL = 0` nunca casava e o
  código respondia 400 para sempre) e a troca de nome grátis não é
  mais recusada por saldo NULL. `auth_version` sobe com
  `COALESCE(auth_version, 1) + 1` na troca de senha/logout-all/reset.
  Evidência: Beta 82, `tests/test_beta82_audit.py` (prêmio, promo,
  unlock_all e troca de nome com coins NULL por HTTP).
- [x] Relógio gigante (inteiro > 10^308) não derruba mais:
  `_normalize_history` captura OverflowError no `float()` do item e o
  `/game/restore` responde 400 "Relógios inválidos" em vez de 500.
  Evidência: Beta 82, `tests/test_beta82_audit.py`.
- [x] Inteiro gigante em string (mais de 4300 dígitos) não vira mais
  HTTP 500: `parse_bounded_integer` e `parse_request_integer` capturam
  o ValueError do limite do Python e devolvem "inválido" (400), como o
  contrato — antes ~30 endpoints respondiam 500 (ex.: /missions/claim,
  /game/create). Evidência: Beta 83, `tests/test_beta83_audit.py`.
- [x] Aceite de desafio direto valida o ritmo gravado com
  `parse_time_control` (faixa 10–7200/0–60) antes do INSERT: ritmo
  corrompido gigante estourava OverflowError no float() (500 e convite
  nunca reivindicado); fora da faixa cai no padrão 180,2. Ritmo válido
  segue preservado. Evidência: Beta 83, teste HTTP com time_control
  gigante e com 300,3.
- [x] Busca ao /missions compartilhada: badges, conquistas e missões
  reusam uma única promessa em voo (antes 2–3 GETs simultâneos com
  travas separadas), e o relógio de partida de 100 ms não escreve no
  DOM com a aba escondida. Evidência: Beta 83, estrutural no
  `test_beta83_audit.py` + `node --check`.
- [x] Tradutor PostgreSQL re-auditado contra os 891 SQLs do app
  (Betas 83): nenhum vazamento atual; latentes conhecidos (strftime,
  date(col), INSERT OR ABORT, `<> COLLATE`, datetime(col) sem
  modificador) só quebram se SQL novo usar essas formas.
  Evidência: auditoria por AST + translate_sql direto, Beta 83.
- [x] Inteiro gigante/infinito corrompido não trava mais: score gigante
  em `calib1_results` liquidava a 1ª calibração com 500 em loop
  (OverflowError no `_safe_int(score*1000)/1000.0`) — agora passa por
  `_safe_calib_score`; `get_bot_strength_profile(inf)`, identidade
  clássica com inf e os helpers numéricos da análise (`_clamp`,
  `_finite_positive`, `_finite_clamp`, `_safe_count`, mate,
  `overall_accuracy`, refinamento) capturam OverflowError; o freeze de
  relógios no boot ignora heartbeat não-finito ou downtime > 30 dias
  (antes somaria inf ao `last_move_time` de todas as partidas ativas).
  Evidência: Beta 84, `tests/test_beta84_audit.py` (liquidação real da
  calibração 1 com score de 400 dígitos; freeze com heartbeat '1e999').
- [x] Selo e modo escapados no frontend: selo do ranking online e do
  cartão de bot e modo do desafio de clube passam por `escapeHtml`
  (eram os únicos dados crus restantes nos `innerHTML` conferidos);
  botão fechar do modal de desafio com `aria-label`; 4 frases de
  tempo/foto/resumo nos 6 idiomas; revisão automática e cronômetro do
  primeiro lance pausam com a aba escondida. Evidência: Beta 84,
  `tests/test_beta84_audit.py` (estrutural) + `node --check`.
- [x] Texto corrompido em coluna inteira não vira mais 500:
  `calibration_games` em texto derrubava a liquidação da 1ª calibração
  com TypeError em loop (agora saneia e cura a linha com UPDATE
  guardado); rating de bot em texto quebrava o matchmake fora da
  janela (span saneado); `mission_awards.mission_id` em texto
  derrubava `/missions` (id saneado); SUM de guerra corrompido virava
  Infinity no placar/pontos da temporada (troféu ao clube errado +
  JSON inválido — agora `_finite_float`). `_safe_int` nas 5 cópias
  limita magnitude a 10^15 (inteiro gigante estourava no `float()`
  das liquidações); `expected_score`/`elo_expected` protegidos.
  Evidência: Beta 85, `tests/test_beta85_audit.py` (liquidação real
  com cura, matchmake e missões por HTTP, placar infinito).
- [x] Frontend traduzido/sem becos: toast de conexão passa por
  `localizeStaticPhrase`; botão do tutorial ganhou texto ("Continuar
  o guia"); poll de amigos trata a rejeição no callback; onclick de
  partida usa `encodeURIComponent`; botões × de clube e seletor de
  brasão com `aria-label`; 11 frases novas nos 6 idiomas. Evidência:
  Beta 85, `tests/test_beta85_audit.py` (estrutural) + `node --check`.
- [x] Resíduos da auditoria da Beta 85 corrigidos na Beta 86: rating
  saneado nos payloads de leitura (ranking/busca/perfil/membros/
  clássico/matchmake); resgate de missão usa conclusão efetiva
  (completed saneado OU progresso cheio) com guarda CAST — sem 409
  eterno nem duplicação; `sync_study_progress` grava guardado pelos
  valores lidos e só premia com rowcount == 1; upgrade de vagas do
  cofre grava o teto guardado pelo valor lido (CAST cura texto podre)
  com rollback se o débito falha; `apply_fide_rating_update` removido
  de core/engine.py e dos imports (elo_expected mantido — tem
  chamador na simulação clássica); pontos de guerra finitos.
  Evidência: Beta 86, `tests/test_beta86_audit.py`.
- [ ] Skin Memes usa emojis como glifo das peças (12 SVGs + banner).
  Falta: decisão do Gabriel — redesenhar as peças em vetor ou manter a
  skin temática assim.
- [x] Bot pensando (até 4 s) dentro da transação de escrita: no SQLite
  segurava o banco inteiro a cada lance de bot (reproduzido com
  "database is locked" em outra conexão durante o pensamento).
  Resolvido na Beta 76: o /move grava o lance do jogador e commita
  (guarda de status + last_move_time), pensa fora da transação e
  reaplica o lance do bot numa segunda transação curta conferindo
  histórico/vez/status/last_move_time; mudança no meio (resgate,
  desistência, timeout, takeback) devolve o estado verdadeiro sem
  duplicar. Evidência: tests/test_beta76_audit.py (escrita concorrente
  durante o pensamento, 503 com lance persistido, fim externo durante
  o pensamento, mate do bot liquidado uma vez) + suíte completa.
- [ ] Cache curto da validação de sessão (hoje 1 consulta ao banco por
  requisição autenticada, incluindo polls de 800 ms). Falta: desenho
  cuidadoso de auth (a graça da rotação já foi feita na Beta 67, abaixo).
- [x] Presença de amigo fora da fila: o ping de 45 s roda desde o login
  em qualquer tela; a janela de presença subiu para 90 s (dobro do ping)
  para um atraso de rede não piscar offline. Evidência: Beta 47,
  `blueprints/social.py` e `tests/test_beta47_audit.py` (online há 60 s
  continua online).
- [x] Polling do PvP sem buscas duplicadas ao mesmo `/state`: o principal
  (800 ms) atualiza voltar-lance/empate e o guarda do primeiro lance; os
  polls próprios (2 s e 4 s) pulam a consulta enquanto ele está ativo.
  Evidência: Beta 47 (voltar-lance/empate) e Beta 48 (primeiro lance),
  `tests/test_beta47_audit.py` e `tests/test_beta48_audit.py`.
- [x] Alertas de partida traduzidos nos 7 idiomas: lance ilegal,
  pré-lance inválido, lance rejeitado, pedido recusado/enviado, empate
  não reivindicável, bot recusando empate e erros de conexão de
  voltar-lance/empate/desistência. Evidência: Beta 48,
  `showIllegalWarning` traduz por dentro e `tests/test_beta48_audit.py`.
- [x] Botões de Estudos sem glifos decorativos (seta de avançar, menu e
  voltar em símbolo): só o texto nos 7 idiomas; símbolos das peças
  mantidos. Evidência: Beta 48, `static/capybara-studies.js` e teste novo.
- [x] Sem glifo de menu (☰) nos botões visíveis: Estudos só com a palavra
  e o botão de opções da revisão em SVG de três linhas com rótulo
  acessível. Evidência: Beta 49 e `tests/test_beta49_audit.py`.
- [x] Alertas literais do aplicativo traduzidos nos 7 idiomas: conta e
  login (criar conta, entrar, reiniciar, vínculo Google), loja e código
  (comprar, equipar, validar), partida/link (criar, copiar link, abrir,
  avaliar) e clubes (criar, desafio, sair, aceitar/recusar pedido) com
  os erros de conexão. Evidência: Beta 49, `localizeStaticPhrase` nos
  pontos auditados e `tests/test_beta49_audit.py`.
- [x] Lista de partidas de amigos ao vivo sem redesenho à toa: uma
  consulta por vez, pausa com a aba escondida e reconstrução só quando a
  assinatura muda; erro de atualização preserva a lista exibida. Evidência:
  Beta 50, `loadFriendActiveGames` e `tests/test_beta50_audit.py`.
- [x] Ranking online sem piscar "carregando" a cada atualização de 15 s:
  aviso só na primeira carga e erro de conexão preserva a lista. Evidência:
  Beta 50, `loadOnlineRanking` e `tests/test_beta50_audit.py`.
- [x] Desafios diretos (8 s) e chat de amigo (4 s) pausam com a aba
  escondida, como os demais polls. Evidência: Beta 50,
  `tests/test_beta50_audit.py`.
- [x] Título da conversa, aviso de desafio direto e vínculo Google
  traduzidos nos 7 idiomas (conversa com amigo, "desafiou você", status e
  botão do Google, carregando/erro do ranking). Evidência: Beta 50,
  `featurePhrases` e `tests/test_beta50_audit.py`.
- [x] Botão Rever do histórico sem glifo de reprodução: só a palavra.
  Evidência: Beta 50 e `tests/test_beta50_audit.py`.
- [x] Ranking clássico sem empilhar consultas nem rolar a tela a cada
  atualização: uma consulta por vez (timer de 15 s + botão Atualizar),
  rolagem até a própria linha só na primeira carga de cada modo e erro de
  conexão que preserva a lista já exibida. Evidência: Beta 51,
  `loadClassicRanking` e `tests/test_beta51_audit.py`.
- [x] Ranking online com uma consulta por vez: o timer de 15 s e o botão
  Atualizar não empilham pedidos em rede lenta. Evidência: Beta 51,
  `loadOnlineRanking` e `tests/test_beta51_audit.py`.
- [x] Busca da fila ranqueada (2 s) pausada com a aba escondida, como os
  demais polls; ao voltar, o status retoma e, se a vaga expirou, entra de
  novo na fila sozinho. Evidência: Beta 51, `pollRankedQueue` e
  `tests/test_beta51_audit.py`.
- [x] Botão de copiar link volta ao texto no idioma escolhido ("Copiar
  Link" traduzido nos 7 idiomas), em vez de sempre em português.
  Evidência: Beta 51, `copyChallengeLink`, `featurePhrases` e
  `tests/test_beta51_audit.py`.
- [x] Textos de perfil, conta e missões traduzidos nos 7 idiomas: bio
  atualizada/salvar, preparar/salvar foto, as 3 confirmações de reiniciar
  conta com os textos dos botões, "Complete a missão", coletando/
  resgatando recompensa e o botão Copiar do e-mail de suporte. Evidência:
  Beta 51, `featurePhrases` + `localizeStaticPhrase` nos pontos e
  `tests/test_beta51_audit.py`.
- [ ] Código morto da calibração antiga ainda presente no cliente
  (`calibrationAllowed` sempre falso desde a Beta 37; ramos inalcançáveis
  em `setPlayType` e afins). Falta: remover com calma numa rodada dedicada,
  testando os fluxos de bots/rankeado; hoje é só peso morto, sem efeito.
- [ ] Erros do servidor ainda chegam em português (login, online,
  clubes). Falta: traduzir as mensagens ou devolvê-las com código para
  o cliente traduzir.
- [ ] Duas navegações paralelas (barra inferior + menu do lobby) para os
  mesmos destinos. Falta: decisão do Gabriel sobre manter só uma.
- [ ] Progresso de Estudos/gambitos é confiado pelo servidor: o
  `/studies/progress` valida que os ids existem, mas aceita o "resolvido"
  declarado pelo cliente (as soluções vivem no JS do navegador, então
  conferir lance a lance no servidor exigiria endpoint novo de envio de
  lances). Hoje o ganho máximo é limitado às moedas das missões de
  Estudos, uma vez cada. Falta: decisão do Gabriel se vale o endpoint de
  conferência no servidor.
- [ ] Fluidez confirmada em aparelho real no modo online depois da Beta 39.
  Falta: teste do Gabriel no celular após o deploy.
- [ ] Sessão e dados persistentes no Render com PostgreSQL.
  Falta: confirmar `DATABASE_URL` PostgreSQL configurada; sem ela os dados
  somem em reinício/redeploy.

## Partida

- [x] Toque fluido: selecionar, recapturar e premove tocando na peça;
  cancelar premove tocando na peça de novo. Evidência: Betas 1, 8 e 23–26.
- [x] Online com cor sempre aleatória. Evidência: Beta 3 e servidor.
- [x] Empate reivindicável só com tripla repetição ou 50 lances reais.
  Evidência: `claimable_draw_reason` e testes de regras.
- [x] Capivara guia em momentos marcantes, traduzida, e tour animado
  navegando sozinha pelo app sem falar de calibração. Evidência: Beta 34.
- [x] Imersões animadas traduzidas e desligáveis. Evidência: Beta 4.
- [x] Análise sem piscar/pular ao passar os lances. Evidência: Beta 36.
- [x] Sino de notificações e idioma visíveis no cabeçalho do celular.
  Evidência: Beta 36, cabeçalho com quebra de linha.

## Rating, bots e Bermuda

- [x] Sem calibração obrigatória: rating inicial 400, ajuste grande nas
  primeiras partidas e normalização jogando. Evidência: Beta 12 e Beta 37
  removendo mensagens/payload restantes de calibração.
- [x] Grade de bots com foto, nome e rating, sem sobreposição.
  Evidência: Betas 5, 8 e 22.
- [x] Bermuda sorteia o bot dentro da faixa de rating, inclusive faixa
  aberta, sem repetir o anterior quando há alternativas. Evidência: Beta 36
  e `tests/test_beta36_fixes.py`.
- [x] Rating do bot Bermuda muda ao encerrar a partida e bots simulam
  partidas entre si. Evidência: Beta 36 e teste automatizado.
- [ ] Ranking Bermuda público confirmado na tela depois do deploy.
  Falta: print/teste do Gabriel na aba Ranks.
- [x] Rating online ranqueado liquida desde a primeira partida da conta
  nova. Evidência: Beta 52 removeu o portão legado `calibrated` da
  liquidação (a calibração 1 desligada nunca marcava a conta, e o rating
  ficava congelado em 400), cadastro/Google nascem `calibrated=1` e o boot
  marca contas antigas com base no rating atual; reproduzido antes/depois
  em `tests/test_beta52_audit.py` (400→500 vencedor, 400→300 perdedor,
  liquidação única).
- [x] Partida com histórico gravado divergente do FEN não responde erro
  interno: lance/empate/tempo/proposta ao bot usam a posição atual e o
  voltar-lance avisa sem gravar. Evidência: Beta 52, `_safe_board` e
  guardas no takeback em `blueprints/game.py`, teste com histórico podre
  no banco em `tests/test_beta52_audit.py`.
- [x] Desistência automática ao entrar na fila ranqueada segue a regra do
  mate impossível (empate contra rei pelado), como o desistir manual.
  Evidência: Beta 52, `ranked_queue_join` em `blueprints/game.py` e teste
  no `test_beta52_audit.py`.

## Estudos e gambitos

- [x] Estudos com 250 problemas por tema, 2.500 no total.
  Evidência: Beta 34 e `tests/test_puzzles.py`.
- [x] Estudos de gambitos: 10 gambitos, lição com capivara guia, repetição
  obrigatória da ordem, variantes/subvariantes e 50 exercícios de cada.
  Evidência: Beta 35 e `tests/test_gambits.py`.
- [x] Missões de Estudos e de gambitos sincronizadas por conta.
  Evidência: Betas 34–35 e testes de missões.

## Avaliação de partida (só no final, em Revisar partida)

- [x] Stockfish real, barrinha de vantagem e precisão calibrada.
  Evidência: Betas 7–8 e `tests/test_analysis.py`.
- [x] Precisão redesenhada na Beta 73: duas passadas com tempo
  adaptativo, perda medida na mesma busca, mate por distância, perda
  efetiva contextual, precisão sem ajuste arbitrário e cache
  invalidado. Evidência: `AVALIACAO.md` e `tests/test_beta73_analysis.py`.
- [x] Livro por posição com banco real de teoria (3.865 linhas
  nomeadas CC0, 7.982 posições, até 36 meios-lances, 99 KB separado do
  código), transposição conta e revisão mostra ECO/nome. Evidência:
  Beta 73, `core/opening_book.py` e teste de linha profunda
  (Najdorf B97/Ruy Lopez) em `tests/test_beta73_analysis.py`.
- [x] Revisão 5x da avaliação na Beta 74: mate entregue com precisão
  100, mate forçado acima de qualquer vantagem em cp, candidatos sem
  desempate por UCI, volatilidade sem a própria queda, Livro só em
  transição teórica, refinamento concentrado nas críticas, cache com
  formato validado e exploração sem sobrescrever a análise. Evidência:
  `tests/test_beta74_analysis_review.py`.
- [x] Segunda revisão 5x da avaliação na Beta 75: tetos de raridade
  no quase-melhor, mate adiado/apressado calibrado, saneamento
  numérico, MultiPV incompleto sem fingir escassez, cache profundo com
  hash do histórico, exploração sem resposta fora de ordem e 12
  melhorias numeradas no `BETA_CHANGELOG.md`. Evidência:
  `tests/test_beta75_analysis_review.py`.
- [ ] Teoria além do fim da linha nomeada mais profunda volta ao motor
  (não é Livro). Limite conhecido do banco, registrado em
  `AVALIACAO.md`.
- [x] Ícone de mineral sobre a peça jogada, sem texto embaixo e sem números.
  Evidência: Betas 9–14.
- [x] Minerais pela dificuldade de achar o lance: livro, diamante rosa,
  diamante, diamante preto, rubi, esmeralda, ouro, cobre, ferro, carvão e
  pedra, com formas diferentes. Evidência: Betas 10–14.
- [x] Seta do melhor lance para brancas e pretas. Evidência: Beta 10.
- [x] Explorar a posição na avaliação tocando nas peças. Evidência: Beta 14.
- [x] Traduções conferidas nos textos das telas, conquistas, missões de
  Estudos/Gambitos e navegação nos 7 idiomas. Evidência: Beta 39,
  auditoria de textos estáticos e `tests/test_beta39_i18n.py`.
- [ ] Revisão humana de todas as frases dinâmicas antigas nos 7 idiomas.
  Falta: as mensagens de erro que vêm do servidor (login, online,
  clubes) ainda chegam em português; os alertas montados no aplicativo
  foram traduzidos nas Betas 47 (voltar-lance/empate), 48
  (lance/premove/empate/desistência) e 49 (conta, loja, clubes e
  conexão).

## Conta, loja e social

- [x] Conta só com nome e senha, sem obrigar Google; Google só para online.
  Evidência: Betas 18 e 21.
- [x] Foto de perfil de qualquer tamanho, reduzida sozinha.
  Evidência: Betas 5 e 23.
- [x] Botões Atualizar reais, capas inteiras no celular e abas de
  Configurações separadas. Evidência: Beta 4.
- [x] Código ADM resgatável uma única vez pela primeira conta.
  Evidência: Betas 5 e 24.
- [ ] Gabriel resgatar o código ADM na conta dele antes de divulgar.
  Falta: confirmação dele; o código some depois do primeiro resgate.
- [x] Segurança: CSRF, sessões revogáveis, rate limit e validação no
  servidor. Evidência: Beta 1, Beta 6 e testes de hardening.
- [ ] Compatibilidade confirmada em iPhone/Safari real.
  Falta: teste em aparelho Apple depois do deploy.
- [x] Lance de resgate do bot que encerra a partida (mate, afogamento...)
  grava o fim e liquida moedas/missões/rating uma única vez, em vez de
  deixar a partida "ativa" travada numa posição terminal. Evidência:
  Beta 53, resgate no `/state` em `blueprints/game.py` e
  `tests/test_beta53_audit.py` (mate de resgate reproduzido antes/depois).
- [x] Vitória por tempo contra o bot paga moedas e conta o selo ao
  flagrar na consulta de estado ou ao reivindicar o tempo, como no fim
  pelo lance. Evidência: Beta 53 e `tests/test_beta53_audit.py`.
- [x] Proposta de empate ao bot só avalia a resposta quando a ação é
  "propor"; cancelar/recusar não consome proposta nem encerra a partida.
  Evidência: Beta 53 e `tests/test_beta53_audit.py`.
- [x] Lance jogado no limite do relógio (dentro da graça) não é
  atropelado por um poll antigo do adversário: o encerramento por tempo
  e o aborto automático do primeiro lance só valem se a partida não
  mudou desde a leitura (guarda por `last_move_time`); se mudou, nada
  liquida e a resposta mostra o estado verdadeiro. Evidência: Beta 54,
  corridas reproduzidas com threads em `tests/test_beta54_audit.py`.
- [x] Tradução PostgreSQL cobre os dois formatos de diferença de tempo
  usados no app (minutos `*1440` e segundos `*86400`, fila ranqueada):
  sem `julianday` residual que quebraria a fila com a `DATABASE_URL`
  configurada. Evidência: Beta 54, `core/db_postgres.py` e teste de
  `translate_sql` no `test_beta54_audit.py`.
- [x] Desistência (`/resign`) usa a posição atual do FEN para a regra do
  mate impossível, como os demais fins desde a Beta 52: com histórico
  divergente, desistir contra rei pelado virava derrota em vez de empate.
  Evidência: Beta 55, `_safe_board` no resign em `blueprints/game.py` e
  `tests/test_beta55_audit.py` (reproduzido antes/depois).
- [x] Empate contra bot por desistência (rei pelado) ou por relógio
  estourado no próprio lance paga as moedas do empate e devolve
  `earned_coins`, como nos demais fins corrigidos na Beta 53.
  Evidência: Beta 55 e `tests/test_beta55_audit.py`.
- [x] Pareamento da fila ranqueada não duplica partidas: o join
  reivindica a vaga do adversário atomicamente (guarda de status,
  `rowcount` conferido) antes de criar a partida; se o poll de status
  já pareou com ele, o join volta para a fila esperando. No
  PostgreSQL (READ COMMITTED) o mesmo adversário podia ser pareado
  duas vezes ao mesmo tempo e ficar em duas partidas ativas.
  Evidência: Beta 56, `blueprints/game.py` (ranked_queue_join) e
  `tests/test_beta56_audit.py` (sequência de SQL reproduzida).
- [x] Uma partida encerra e liquida uma única vez mesmo com pedidos
  simultâneos: todo UPDATE de fim/alteração (resign, claim_draw,
  draw_offer, claim_timeout, /move, takeback, aborto e desistência
  automática do join) exige `status = 'active'` e o `last_move_time`
  lido, com `rowcount` conferido antes de liquidar. Sem a guarda, o
  poll `/state` (que não toma a trava por jogo) podia liquidar o
  timeout no meio de uma desistência no PostgreSQL: o UPDATE cego
  sobrescrevia o fim e pagava os dois vencedores, com rating de um
  caminho e resultado de outro.
  Evidência: Beta 57, `blueprints/game.py` e
  `tests/test_beta57_audit.py` (sequência antiga reproduzida: dois
  pagamentos de 30 moedas e rating de derrota com winner de
  desistência; fluxos normais liquidando uma vez).
- [x] Tradução PostgreSQL cobre `LIKE ? ESCAPE '\' COLLATE NOCASE` (busca
  de jogadores) virando `LOWER()` dos dois lados com o ESCAPE mantido, e
  o MAX escalar de dois argumentos virando GREATEST (simétrico ao MIN
  escalar): sem collation "nocase" residual nem `MAX(a, b)` que o
  PostgreSQL rejeitaria assim que a `DATABASE_URL` for configurada.
  Evidência: Beta 58, `core/db_postgres.py` e
  `tests/test_beta58_audit.py` (traduções conferidas direto em
  `translate_sql` e busca funcionando no SQLite).
- [x] Responder pedido de amizade vale uma única vez: aceitar e recusar ao
  mesmo tempo (duplo toque, duas abas) não apaga a amizade recém-aceita.
  O `/friends/respond` era a única resposta sem trava nem guarda de
  status; agora roda em transação serializada e aceitar/recusar só valem
  sobre o pedido ainda pendente (segunda resposta: 404 "já respondido").
  Evidência: Beta 59, `blueprints/social.py` e
  `tests/test_beta59_audit.py` (sequência antiga reproduzida no SQL,
  fluxos HTTP e corrida com threads aceitar×recusar com um só vencedor).
- [x] Aceite de desafio direto e estorno de presente seguem a mesma regra
  de reivindicação única: o UPDATE final do aceite só vale sobre convite
  pendente (rollback da partida criada se já respondido) e as moedas do
  presente só voltam ao remetente quando a atualização reivindicou o
  presente (`rowcount == 1`), na varredura de expirados e nos três ramos
  do responder. Evidência: Beta 59, `blueprints/social.py` e guardas
  estruturais no `test_beta59_audit.py`.
- [x] Cadastro protegido contra nome duplicado só com caixa diferente
  mesmo simultâneo: o índice único funcional `users_username_lower_unique`
  sobre `LOWER(username)` rejeita o segundo INSERT e o cadastro responde
  "Nome de usuário já está em uso". Evidência: Beta 59, reprodução na
  sequência de SQL em `tests/test_beta59_audit.py` (conferido, sem
  alteração de código).
- [x] Aceite de revanche não coloca o jogador em duas partidas ativas: o
  `/game/rematch/respond` era o único caminho PvP sem conferir partida
  ativa; agora recusa com 409 ("Um dos jogadores já está em uma partida
  ativa", como o aceite de desafio direto) e o pedido continua pendente.
  Evidência: Beta 60, `blueprints/game.py` e
  `tests/test_beta60_audit.py` (reproduzido antes/depois por HTTP).
- [x] Pedidos de revanche cruzados do mesmo par não criam duas partidas:
  a trava do aceite passou de por-pedido (`rematch:{id}`) para pelo par
  ordenado de jogadores (`rematch-pair:{a}:{b}`), com conferência de
  partida ativa dentro da trava e UPDATE final só sobre `pending`
  (rowcount conferido, rollback da partida criada se falhar).
  Evidência: Beta 60 e `tests/test_beta60_audit.py`.
- [x] Restaurar partida (`/game/restore`) uma única vez mesmo com envios
  simultâneos: lance do bot calculado fora da transação e conferência de
  partida ativa refeita sob trava por usuário (`user-games:{username}`)
  junto do INSERT; o segundo envio recebe 409. Evidência: Beta 60,
  `blueprints/game.py` e `tests/test_beta60_audit.py` (duas threads com
  bot lento no meio: antes [200, 200], depois um 200 e um 409).
- [x] Precache do service worker na mesma versão dos assets do jogo: a
  lista `APP_SHELL` estava presa em `?v=beta54` desde a Beta 54 (o HTML já
  pedia `?v=beta59`), então a instalação nunca pré-carregava os arquivos
  da versão atual. Evidência: Beta 60, `static/sw.js` e teste comparando
  as versões do SW com as do template em `tests/test_beta60_audit.py`.
- [x] Reset e exclusão de conta apagam também os Estudos resolvidos
  (`study_solved`): sem isso, o sync seguinte recalculava as missões de
  Estudos/gambitos das linhas sobreviventes, completando de novo missões
  já resgatadas e pagando as moedas outra vez a cada reset; e uma conta
  nova com o mesmo nome herdava o progresso de quem excluiu. No reset
  também foram incluídos `club_messages`, `club_challenges` e `game_chat`
  (mesma classe). Evidência: Beta 61, `blueprints/user.py` e
  `tests/test_beta61_audit.py` (reproduzido por HTTP antes/depois).
- [x] Criar partida respeita o limite de 3 ativas mesmo com envios
  simultâneos: a trava do `/game/create` era pelo id recém-gerado (ninguém
  mais toma esse escopo); no PostgreSQL dois POSTs liam o mesmo
  `active_count`. Agora a trava é por usuário (`user-games:{username}`),
  a mesma do `/game/restore`. Evidência: Beta 61, `blueprints/game.py` e
  `tests/test_beta61_audit.py` (guarda estrutural + 4ª criação recusada
  com 409 por HTTP).
- [x] Entrar pelo link do desafio já em outra partida ativa é recusado
  (409, como direto/clube/revanche): o `/game/<id>/join` era o único
  caminho PvP sem essa conferência e colocava o jogador em duas partidas
  ativas; vale para o entrante e para o criador, e a partida do link
  continua `waiting`. Evidência: Beta 62, `blueprints/game.py` e
  `tests/test_beta62_audit.py` (reproduzido por HTTP antes/depois;
  testes beta52/beta54 ajustados para encerrar as partidas anteriores
  dos cenários, que dependiam do comportamento antigo).
- [x] Poll da fila ranqueada não pareia quem já está em partida PvP
  ativa: a busca excluía o adversário ativo, mas não o próprio jogador —
  quem enfileirava e entrava por outro caminho era pareado numa segunda
  partida ativa no poll seguinte. Agora `rematch_waiting_player` recusa
  parear enquanto o próprio jogador estiver ativo (a vaga continua na
  fila). Evidência: Beta 62 e `tests/test_beta62_audit.py`.
- [x] Reset de conta apaga também `game_aborts` (a exclusão já apagava):
  a contagem diária de abandonos não sobrevive mais a um reinício
  completo da conta. Evidência: Beta 62, `blueprints/user.py` e
  `tests/test_beta62_audit.py`.
- [x] Troca de senha com teto de tentativas: o `/account/password` era o
  único POST autenticado sensível sem rate limit — com uma sessão válida,
  a senha atual podia ser testada sem limite (8 tentativas, nenhuma
  bloqueada). Agora são 5 tentativas por minuto por conta+endpoint.
  Evidência: Beta 69, `blueprints/auth.py` e
  `tests/test_beta69_audit.py` (5×403 e depois 429; troca correta ok).
- [x] Cota diária de abortos (7 em 24 h) conferida sob a trava da conta:
  era conferida sob a trava por jogo, e abortar dois jogos ao mesmo tempo
  lia a mesma contagem nas duas transações (8 abortos no dia no
  PostgreSQL). Agora a contagem roda sob `user-games:{username}`.
  Evidência: Beta 69, `blueprints/game.py` e
  `tests/test_beta69_audit.py` (sequência antiga em SQL + cota por HTTP).
- [x] Dica do treino só na própria partida, calculada pelo servidor: o
  `/bot_move` aceitava qualquer FEN do cliente e qualquer conta logada
  obtinha o lance do motor (rating até 3000) para posição arbitrária —
  inclusive copiada de uma partida ranqueada em andamento. Agora exige o
  `game_id` da própria partida contra bot (não ranqueada, não clássica/
  Bermuda, ativa, na vez do dono) e usa o FEN gravado, ignorando o do
  cliente; a tela manda só o id. Evidência: Beta 63, `blueprints/game.py`,
  `templates/index.html/index.html` e `tests/test_beta63_audit.py`
  (oráculo por FEN recusado, dica no treino funcionando, partida alheia/
  ranqueada/PvP/fora da vez recusadas).
- [x] Desistência automática ao entrar na fila ranqueada só liquida com a
  posição lida: o UPDATE de encerramento guardava só `status = 'active'`;
  um lance do adversário no meio (corrida no PostgreSQL) deixava a
  posição velha e a regra do mate impossível saía errada. Agora exige
  também `COALESCE(last_move_time, -1) = COALESCE(?, -1)`, como nos
  demais fins desde a Beta 57. Evidência: Beta 63, `ranked_queue_join`
  em `blueprints/game.py` e sequência de SQL reproduzida no
  `test_beta63_audit.py`.
- [x] Restaurar partida cujo lance pendente do bot dá mate é recusado
  (400 "A partida já terminou") em vez de nascer ativa numa posição
  terminal sem lance legal — mesma classe do resgate da Beta 53.
  Evidência: Beta 63, `/game/restore` em `blueprints/game.py` e teste
  com o mate f3/e5/g4/Qh4 no `test_beta63_audit.py`.
- [x] Saldo e inventário não são atropelados por gasto concorrente com
  trava por escopo (corrida só visível no PostgreSQL, onde a trava por
  conta da compra não serializa com a trava global): enviar presente só
  vale com o débito reivindicado (`rowcount == 1`, senão presente grátis),
  a troca de nome debita com guarda de saldo (sem saldo negativo) e o
  prêmio do código promocional soma atômico (`coins + ?`, sem apagar
  compra concorrente). Evidência: Beta 64, `blueprints/social.py` e
  `blueprints/user.py`, sequência de SQL reproduzida e fluxos HTTP em
  `tests/test_beta64_audit.py`.
- [x] Aceite de presente reivindica antes de entregar o item (UPDATE com
  `rowcount == 1` antes de gravar o inventário, como recusa/expirado da
  Beta 59) e aceite de presente/resgate de missão usam a trava por
  usuário da compra (`user:{username}`), que serializa os três fluxos
  que leem-e-gravam o inventário — item pago não some mais por
  sobrescrita. Evidência: Beta 64 e `tests/test_beta64_audit.py`.
- [x] Liquidação de rating não perde variação quando duas partidas do
  mesmo jogador terminam juntas (corrida só visível no PostgreSQL, onde
  as travas `game:{id}` são diferentes): as liquidações online, Bermuda,
  Bermuda PvP, calibração 1 e do bot escrevem guardadas pelo
  rating/calib2_games lidos e, sem casar, releem a linha e recalculam; a
  simulação dos bots grava guardada pelo rating inicial. Evidência:
  Beta 65, `core/rating.py` e `blueprints/user.py`, sequência antiga
  reproduzida e liquidação externa injetada entre leitura e escrita em
  `tests/test_beta65_audit.py`.
- [x] Progresso de missão soma partidas simultâneas: escrita guardada
  pelo progresso lido (+ `completed = 0`), com nova leitura e recálculo
  se outra partida gravou no meio; a conquista só é registrada uma vez
  (a lista de missões do recorde de rating ganhou a mesma guarda).
  Evidência: Beta 65, `update_missions_progress` em `blueprints/game.py`
  e `list_missions` em `blueprints/user.py`, teste com injeção em
  `tests/test_beta65_audit.py`.
- [x] Pedido/cancelamento/recusa de voltar-lance só gravam em partida
  ativa (`status = 'active'`), como os demais fins desde a Beta 57 — o
  poll sem trava não deixa pedido renascer em partida encerrada.
  Evidência: Beta 65, `/game/<id>/takeback` em `blueprints/game.py` e
  teste estrutural em `tests/test_beta65_audit.py`.
- [x] Código promocional de liberação total (`unlock_all`) não apaga
  compra concorrente: inventário e saldo são gravados guardados pelos
  valores lidos; sem casar, relê a linha, refaz a união do inventário e
  preserva a variação de saldo sobre o `set_coins`. Evidência: Beta 66,
  `/redeem_promo` em `blueprints/user.py`, sequência antiga reproduzida e
  compra injetada entre leitura e escrita em
  `tests/test_beta66_audit.py`.
- [x] Rotação do remember-me com janela de graça: ao restaurar a sessão, o
  token antigo não é apagado na hora — a validade dele é encurtada para
  60 s (`rotate_remember_token`), então requisições concorrentes com o
  cookie antigo (página + poll ao reabrir o app, duas abas) restauram
  normalmente em vez de receber 401 e apagar o cookie bom (logout
  involuntário). Logout e sessão inválida seguem revogando na hora.
  Evidência: Beta 67, `core/auth_sessions.py` e `xadrez.py`, reproduzido
  antes/depois por HTTP em `tests/test_beta67_audit.py` (concorrente com
  token antigo: 401 → 200; graça expirada volta a 401; logout imediato).
- [x] Criar partida PvP ativa por caminhos diferentes ao mesmo tempo não
  duplica: cada caminho (link, fila, poll da fila, revanche, direto,
  clube) conferia "sem partida ativa" sob a própria trava — e o poll, sob
  nenhuma; no PostgreSQL dois caminhos liam "sem ativa" juntos e criavam
  duas ativas para o mesmo jogador. Agora todos tomam a trava comum do
  par (`lock_user_games_pair`: `user-games:{a}` + `user-games:{b}` em
  ordem) antes da conferência, o poll reconfere dentro da trava e a
  reivindicação das vagas guarda partida ativa na mesma declaração.
  Evidência: Beta 68, `core/db.py`, `blueprints/game.py` e
  `blueprints/social.py`, sequência antiga reproduzida em SQL com duas
  conexões e fluxos HTTP normais em `tests/test_beta68_audit.py`.
- [x] Consulta de desafios diretos (poll de 8 s) sem escrita a cada
  chamada: a varredura de expiração roda no máximo 1x/min no processo
  (padrão da Beta 47) e a entrada filtra os convites com mais de 2 minutos
  direto no SELECT — a mesma janela do `/respond`. Antes, cada poll de
  cada pessoa online executava um UPDATE global, sem rate limit (130
  chamadas seguidas: todas 200). Evidência: Beta 70, `list_direct_challenges`
  em `blueprints/social.py` e `tests/test_beta70_audit.py` (convite vencido
  some da lista mesmo com a varredura dentro da janela de throttle).
- [x] Um membro só tem um desafio de clube aberto por vez: a criação roda
  serializada (BEGIN IMMEDIATE), expira os desafios vencidos do clube
  (regra de 1 dia do aceite) e recusa o segundo desafio aberto do mesmo
  criador com 409 e o id do existente; cancelar libera criar de novo. O
  detalhe do clube só lista desafios dentro da janela de 1 dia (antes,
  vencidos apareciam como abertos e o aceite falhava). Evidência: Beta 70,
  `clubs_challenge`/`clubs_detail` em `blueprints/social.py` e
  `tests/test_beta70_audit.py` (dois POSTs: 200 e 409; vencido fora da lista).
- [x] Todos os GETs do app com teto de repetição: amigos, partidas de
  amigos, lista/detalhe de clubes, ranking clássico, missões, catálogo da
  loja, /auth/me e /auth/config eram os restantes sem rate limit. Tetos de
  60–120/min por conta+endpoint, folgados sobre os polls reais (mais
  rápido: 15 s = 4/min). Evidência: Beta 70, decoradores em
  `blueprints/social.py`, `blueprints/user.py` e `blueprints/auth.py`,
  429 reproduzido por HTTP no `tests/test_beta70_audit.py`.

## Beta 71 — upgrade de clubes

- [x] Cargos líder/vice-líder/colíder/membro com permissões no servidor
  (promover/rebaixar/expulsar/banir/silenciar/transferir/editar/aprovar
  pedidos/declarar e aceitar guerra). Evidência: Beta 71,
  `CLUB_ROLE_RANK`/`_club_require` em `blueprints/social.py` e
  `tests/test_beta71_clubs.py` (membro comum recebe 403; vice não cria vice).
- [x] Guerras de clubes de ponta a ponta: declarar, aceitar/recusar,
  elenco congelado, placar por partidas encerradas sem duplicar
  (`club_war_games` com chave guerra+partida), MVP, chat, render,
  histórico e troféu/XP uma única vez. Evidência: Beta 71,
  `_club_sync_war`/`_club_finish_war` e teste com placar 1,5 x 0,5.
- [x] Mais de 50 utilidades de clube implementadas (lista numerada de 71
  itens na entrada da Beta 71 do `BETA_CHANGELOG.md`), com endpoints
  próprios, rate limit e tela mobile recolhida. Evidência: Beta 71,
  endpoints `/clubs/...` em `blueprints/social.py` e teste HTTP.
- [x] Migração segura de clubes antigos: colunas/tabelas novas idempotentes
  no boot, dono atual vira líder/fundador. Evidência: Beta 71, `core/db.py`.
- [ ] Escalação manual do elenco da guerra, prorrogação de guerra e várias
  guerras simultâneas por clube (hoje: elenco automático, duração fixa e
  uma guerra pendente/ativa por clube).
- [ ] Torneio interno mata-mata automático (hoje: tabela por pontos no
  período), loja exclusiva do clube e brasão com imagem enviada.
- [ ] Notificações push de clube e permissões personalizadas por cargo.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel (sem navegador
  local nesta rodada; servidor local e testes HTTP apenas).

## Beta 72 — auditoria completa do backend

- [x] Backend inteiro auditado arquivo por arquivo a partir do ZIP
  enviado por Gabriel, com bugs reproduzidos antes da correção quando
  viável. Evidência: `tests/test_beta72_backend_audit.py` e entrada da
  Beta 72 no `BETA_CHANGELOG.md` (22 grupos de correções).
- [x] Oráculo de análise, farm de moedas/troféu/XP, boot apagando
  calibração, reset de líder desfeito no boot e vazamentos de clube
  corrigidos com testes HTTP. Evidência: testes beta72 game/social/user.
- [ ] Validação de lance de Estudos/gambitos no servidor (hoje o cliente
  declara resolvidos; mitigado com teto de IDs novos e fast_ids
  subconjunto dos resolvidos).
- [ ] Deadlock teórico fila ranqueada x poll no PostgreSQL: não
  reproduzido sem PostgreSQL real nesta rodada.

## Beta 77 — verificação 5x da Beta 76

- [x] Retry após 503 idempotente, UCI do motor validado, resgate sem
  500 por falha do motor, empate/takeback durante o pensamento
  preservados e reaplicação com comparação completa. Evidência:
  `tests/test_beta77_audit.py`.
- [x] Conexão devolvida durante o pensamento do bot e lease por
  partida contra chamada duplicada ao motor. Evidência: Beta 77,
  `blueprints/game.py`, `core/db.py`, `core/db_postgres.py`.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real no Render (sem navegador/PostgreSQL local nesta
  rodada; servidor local e testes HTTP apenas).

## Beta 87 — varredura completa e lista única de bugs

- [x] Varredura completa das 5 áreas em paralelo, só bugs confirmados,
  lista única em `LISTA_DE_BUGS.md` (32 itens: 13 média, 19 baixa).
  Evidência: `LISTA_DE_BUGS.md` e `tests/test_beta87_audit.py`.
- [x] Todos os 32 itens corrigidos e marcados [x] na lista, com
  conferência 5x registrada no `BETA_CHANGELOG.md`.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 88 — resíduos B5 e erros traduzidos

- [x] `member_count`/`min_rating` de clube em texto não vazam mais
  como string nem lideram ranking/lista: CAST na consulta +
  `_safe_int` no payload (ranking, lista e detalhe), como
  trophies/xp desde a Beta 87 (B5); rating do "recomendados" saneado.
  Evidência: Beta 88, `tests/test_beta88_audit.py` (reproduzido por
  HTTP antes/depois).
- [x] Export CSV de membros: ordena pelo rating com CAST e a célula
  sai saneada (texto podre vira o padrão 400, como nos payloads).
  Evidência: Beta 88 e teste novo.
- [x] Erros do servidor exibidos no idioma escolhido: ~32 pontos de
  exibição (alertas, status, feedback) passam por
  `localizeStaticPhrase` com fallback seguro; 6 frases novas nos 6
  idiomas de `featurePhrases`. Evidência: Beta 88, teste estrutural
  no `test_beta88_audit.py` + `node --check` (externos e inline).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 89 — resíduos das famílias 80-88 e fora de ordem no frontend

- [x] Freeze de relógios no boot não corrompe `last_move_time` em
  texto: só congela epoch plausível (CAST BETWEEN 1973-2100); texto
  'abc' fica intacto e partida boa é empurrada normalmente.
  Evidência: Beta 89, `tests/test_beta89_audit.py` (freeze real com
  heartbeat de 1h atrás).
- [x] `rated` em texto não liquida rating oficial: todos os usos em
  game.py/social.py passam por `_safe_int(..., 0)` (falha fechada).
  Evidência: Beta 89, amigável com rated BLOB '0' termina sem
  `game_rating_results` e sem mexer no rating, por HTTP.
- [x] Aceite de guerra com `duration_hours` corrompida não é mais
  500: saneia para 1-168h (padrão 24); payload da guerra saneado.
  Evidência: Beta 89, teste HTTP (aceite 200 com duração texto).
- [x] Missão `rating_peak` com progress/completed NULL conclui e
  resgata: guarda COALESCE+CAST (padrão Beta 86) cura a linha e o
  prêmio sai uma vez. Evidência: Beta 89, teste HTTP.
- [x] Payloads saneados: resumo de rating, tempos de
  `/game/active`/replay/histórico/amigos, `item_price`/`fee` de
  notificações, `my_vote` de enquete e flags do `/auth/me`.
  Evidência: Beta 89, testes HTTP item a item.
- [x] Frontend sem resposta fora de ordem: chat de amigo (limpa ao
  trocar e ignora resposta do amigo anterior), polls PvP/espectador
  e sync (guarda de partida), fila ranqueada cancelada (flag) e
  ranking clássico por modo. Evidência: Beta 89, estrutural no
  teste novo + `node --check`.
- [x] Textos de JS restantes traduzidos: Coletar tudo, feedbacks de
  missão, bio vazia, Selo do bot, linha de versão do login, selos
  em Configurações e notas de calibração (11 frases novas nos 6
  idiomas). Evidência: Beta 89, teste novo.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 90 — curas BLOB, flags crus e guardas de replay/dica

- [x] Curas de liquidação cobrem BLOB/NULL/float, não só texto
  (`not isinstance(..., int)` nas 5 curas de `core/rating.py`).
  Evidência: Beta 90, rating BLOB de vencedor e de bot e
  `calibration_games` BLOB curados e liquidados no teste novo.
- [x] `friendly`/`recruiting_open` saneados com `_safe_int`:
  troféu pago com friendly em texto e join negado (403) com
  recruiting_open em texto (falha fechada). Evidência: Beta 90,
  teste novo (função + HTTP).
- [x] `/profile/settings` espelha o `/auth/me` da Beta 89
  (bgm_choice inteiro 1-4, flags saneadas); ranking online com
  `calibrated` saneado e contagem "à frente" com CAST; `bot_number`
  inteiro nos payloads do clássico. Evidência: Beta 90, HTTP.
- [x] Replay: botão Avaliar reseta ao abrir outra partida, análise
  descartada se outra partida abriu durante o cálculo (~40 s) e
  `openGameReplay` com sequência; `loadFriends`/`loadClubInvites`
  com sequência; dica descartada se a posição mudou. Evidência:
  Beta 90, estrutural no teste novo + `node --check`.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 91 — flags restored/assisted, fila ranqueada, badge_id e presença

- [x] Partida normal com `restored`/`assisted` em BLOB/texto '0' não
  perde mais moedas/missões/selo: `_current_game_is_restored` saneia
  com `_safe_int` (antes `row['restored'] or row['assisted']` crus —
  '0' é truthy e suprimia tudo em silêncio). Evidência: Beta 91,
  função com BLOB 0 (False) e BLOB 1 (True, segue restaurada).
- [x] Contagem de vitórias do selo de bot usa CAST em
  restored/assisted: vitória com BLOB '0' conta; vitória restaurada
  (1) segue fora. Evidência: Beta 91, `award_bot_seal_if_earned`.
- [x] `is_admin` em texto/BLOB '1' é admin na porta e no payload
  (antes o `/auth/me` dizia true e `is_user_admin` negava).
  Evidência: Beta 91, função + HTTP.
- [x] Poll da fila ranqueada pareia com rating em texto na fila:
  CAST em rating/min/max do BETWEEN e do ORDER BY + parâmetros da
  própria vaga saneados. Evidência: Beta 91, HTTP status matched.
- [x] Clubes recomendados ordenam pelo `recruiting_open` com CAST:
  clube fechado com texto não abre mais a lista. Evidência: Beta 91,
  HTTP (aberto antes do fechado).
- [x] `badge_id` inteiro nos 4 payloads de clubes (lista, detalhe,
  adversário da guerra e ranking). Evidência: Beta 91, HTTP.
- [x] Detalhe do clube não derruba (HTTP 500) com `last_seen_at` em
  BLOB: presença não-texto vira offline e `last_seen_at` None.
  Evidência: Beta 91, HTTP 200 + membro offline.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 92 — CAST restante, BLOB em senha/textos e guardas de partida

- [x] Join da fila ranqueada pareia com vaga em texto/BLOB: CAST em
  rating/min/max do BETWEEN e do ABS (a Beta 91 pôs só no poll).
  Evidência: Beta 92, HTTP join matched.
- [x] Matchmake clássico sorteia bot com rating em texto/BLOB: CAST no
  BETWEEN principal e no span MIN/MAX. Evidência: Beta 92, consulta exata
  do endpoint (inclui os dois bots em BLOB; a crua excluía os dois).
- [x] Revogação de selo no boot não apaga selo legítimo: CAST em
  restored/assisted, simétrico à concessão da Beta 91. Evidência: Beta 92,
  `revoke_unearned_seals` mantém/apaga conforme as vitórias limpas.
- [x] Promo unlock_all com coins em texto/BLOB aplica (sem 400 eterno):
  guarda com CAST. Evidência: Beta 92, HTTP redeem 200 + saldo 2000.
- [x] Guardas de débito (troca de nome e compra) com CAST: texto não casa
  a guarda em corrida. Evidência: Beta 92, HTTP compra recusada + estrutural.
- [x] Senha em BLOB não derruba login, troca de senha nem o boot:
  `_as_text` no auth e decodificação na migração de legadas do boot.
  Evidência: Beta 92, HTTP login/troca 200 com hash em BLOB.
- [x] `/auth/me` com textos em BLOB responde 200 decodificado (sem 500 no
  jsonify). Evidência: Beta 92, HTTP com display_name/bio/inventory/avatar
  em BLOB.
- [x] `muted_until` em BLOB não derruba o chat e texto inválido não
  silencia para sempre; silêncio válido segue 403. Evidência: Beta 92,
  HTTP nos três casos.
- [x] Senha do clube em BLOB: errada 403, correta entra (sem 500).
  Evidência: Beta 92, HTTP join.
- [x] Histórico: classic_mode BLOB/texto '0' é amigável; modo real
  ('blitz') segue Bermuda. Evidência: Beta 92, HTTP perfil + suíte
  (test_online_features).
- [x] Presença em BLOB antiga não aparece online (busca, ranking, amigos,
  desafio direto, filas): CAST(... AS TEXT) nas comparações.
  Evidência: Beta 92, HTTP busca offline.
- [x] Frontend: POSTs de partida ignoram resposta de outra partida
  (timeout/empate/takeback/desistência/aborto com guarda de gameId);
  entradas com `gameEntrySeq`; desafio em partida não marca lançado;
  poll do link respeita modal fechado; amizade com sequência; travas de
  duplo envio; conquistas sem piscada nem "visto" falso.
  Evidência: Beta 92, estrutural no teste novo + `node --check`.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 93 — BLOB nos textos da partida, cofre com CAST e retry na partida certa

- [x] /state (poll de 800 ms) responde 200 com classic_mode/bot_seal/fen/
  winner/termination_reason em BLOB: `_as_text` na leitura de game_state,
  payload do /move, /game/active, replay e describe_ratings.
  Evidência: Beta 93, HTTP nos cinco campos (era 500 em loop).
- [x] Empate contra bot e desistência com white_user em BLOB: sem 500 e
  resign liquida (status sai de active). Evidência: Beta 93, HTTP
  draw_offer 200 + resign 200 com liquidação.
- [x] Replay com created_at em BLOB responde 200. Evidência: Beta 93, HTTP.
- [x] Anti-oráculo não super-bloqueia treino amigável com rated em BLOB
  b'0' (CAST nos dois filtros); ranqueada/Bermuda seguem bloqueadas.
  Evidência: Beta 93, HTTP (200/503 motor local, nunca 409 indevido).
- [x] Fila ranqueada preserva queued_at no re-join com min/max em BLOB
  (_safe_int na igualdade). Evidência: Beta 93, HTTP queued_at inalterado.
- [x] Rating negativo do adversário curado para 400 nas liquidações
  online e Bermuda PvP (mesma regra da Beta 87 para o rating próprio).
  Evidência: Beta 93, unitário compute_update (delta igual ao de 400).
- [x] Doação ao cofre com coins em texto rejeitada (400) sem cunhar
  moedas; upgrade do cofre com treasury em texto rejeitado (400) sem
  sair grátis. CAST nas guardas e débitos. Evidência: Beta 93, HTTP.
- [x] /auth/me (selo), /players (bio e histórico) e /clubs/list (nome)
  com BLOB respondem 200 decodificado. Evidência: Beta 93, HTTP.
- [x] Senha com surrogate (JSON \ud800) rejeitada sem 500: policy exige
  UTF-8 encodável; login responde 401. Evidência: Beta 93, HTTP
  register 400 + login 401.
- [x] Desequipar/equipar com inventory NULL funciona (guarda COALESCE).
  Evidência: Beta 93, HTTP equip 200 (era 409 eterno).
- [x] Frontend: retry do /move captura o gameId e aborta retry/resposta
  se a partida mudou; criar bot/link com gameEntrySeq; chats restauram o
  texto se o envio falha; clubAction com trava de duplo clique;
  _rankTimer desligado fora do lobby/logout; active_frame validado antes
  de virar classe. Evidência: Beta 93, estrutural no teste novo +
  `node --check`.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 94 — BLOB nos textos sociais e privacy decodificada

- [x] /ranking/online e /friends com avatar/display_name/active_frame/
  active_banner/selo em BLOB respondem 200 decodificado (eram 500 em
  loop). Evidência: Beta 94, HTTP nos dois endpoints + busca de usuários.
- [x] /clubs/<id> com textos do clube, nickname/title/avatar de membro,
  mensagens, polls, eventos, torneios, feed, fixada, bans, convites e
  partidas ao vivo/recentes em BLOB responde 200 (eram 500 via campos
  crus e dict(r)/dict(row) crus). Evidência: Beta 94, HTTP campo a campo.
- [x] /clubs/ranking com nome/tag/líder em BLOB responde 200.
  Evidência: Beta 94, HTTP.
- [x] Notificações, mensagens diretas, desafios diretos, chat da partida
  e ranking clássico com textos em BLOB respondem 200 decodificado.
  Evidência: Beta 94, HTTP nos cinco.
- [x] Privacy do clube em BLOB não inverte a lógica: 'private_password'
  exige a senha no join (403 com senha errada, 200 com a certa),
  'private_approval' volta a pedir aprovação, 'public' abre a prévia e
  o seguir recusa clube privado a não-membro. Evidência: Beta 94, HTTP.
- [x] Export CSV de membros sem "b'...'" em célula BLOB; resposta de
  sucesso do join (nome/boas-vindas) decodificada. Evidência: Beta 94,
  HTTP (CSV 200 limpo; join 200 com privacy BLOB).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 96 — auditoria de seguranca + 500 melhorias

- [x] SEGURANCA.md com checklist completo e anti-pirataria realista.
- [x] MELHORIAS_500.md: 500 itens novos, 19 [x] nesta leva, 481 [ ].
- [x] Falhas confirmadas de maior risco corrigidas (ver BETA_CHANGELOG).
  Evidencia: tests/test_beta96_audit.py + suite completa.
- [ ] 481 itens restantes e validacao aparelho real/PostgreSQL real.

## Beta 102 — status em BLOB nas rotas de escrita e join validado

- [x] Resign com status em BLOB liquida de verdade (200, banco
  resigned/black): `_as_text` na leitura, `CAST(status AS TEXT)`
  na guarda do UPDATE e `fresh` decodificado na resposta (era
  400 e, na 2ª tentativa de correção, HTTP 500 no jsonify).
  Evidência: Beta 102, HTTP + banco no teste novo.
- [x] claim_draw, takeback e claim_timeout com status em BLOB
  chegam na regra correta (não "não está ativa"/"sem relógio");
  claim_timeout reconhece participante com white_user em BLOB
  (era 403 indevido). Evidência: Beta 102, HTTP nos quatro.
- [x] Join por link com status BLOB 'waiting' entra (200) e os
  perfis Bermuda só são criados depois de validar
  status/participante (MELHORIAS_300 #13 fechado).
  Evidência: Beta 102, HTTP + estrutural no teste novo.
- [x] Guerra de clubes/torneio: status e winner em BLOB
  decodificados (empate em BLOB não vira mais vitória das
  pretas nos pontos). Evidência: Beta 102, estrutural.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).


## Beta 103 — poll liquida terminal, ratings frescos e bandeira no resign

- [x] FEN terminal com status active liquida no poll /state
  (checkmate/black no banco, segundo poll estável), com guarda
  por last_move_time (MELHORIAS_300 #7 fechado).
  Evidência: Beta 103, HTTP + banco no teste novo.
- [x] Resposta do poll que liquida timeout mostra
  display_ratings igual ao banco (#6 fechado); pendentes de
  empate/volta somem do payload e do banco no timeout (#8
  fechado); turn corrompido cai para a vez do FEN no poll
  (#21 fechado) e releituras fresh decodificadas (#4 fechado).
  Evidência: Beta 103, HTTP nos quatro.
- [x] Resign liquida a bandeira caída do adversário antes de
  desistir (409 timeout/brancas, #2 fechado); resign normal
  continua resigned. Evidência: Beta 103, HTTP + banco.
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).

## Beta 104 — fila sem legado, revanche Bermuda, dica do servidor

- [x] Fila ranqueada encerra TODAS as partidas legadas ativas/waiting do
  jogador (lotes de 20, mais antigas primeiro, teto de 10 lotes) antes de
  enfileirar (MELHORIAS_300 #12 fechado).
  Evidência: Beta 104, HTTP + banco no teste novo (25 legadas -> 0).
- [x] Join em partida contra bot ativa só para jogadores/criador;
  convidado e terceiro recebem 403 (sem spectator falso que o /state
  recusava). Amigo continua assistindo pelo /state (#14 fechado).
  Evidência: Beta 104, HTTP nos três casos.
- [x] Revanche preserva `classic_mode` da partida original (Bermuda
  continua Bermuda); rated segue 0 (revanche online casual) (#16 fechado).
  Evidência: Beta 104, HTTP + banco (classic_mode='blitz' na nova partida).
- [x] Restore recusa relógio bool e zero em partida cronometrada (400)
  e não infla mais com piso de 5 s (#22 fechado).
  Evidência: Beta 104, HTTP (bool/zero 400, válido 200 com o valor exato).
- [x] Convidado do cookie aborta a própria partida contra bot; cancelar
  desafio waiting não consome a cota diária de abortos (#23 fechado).
  Evidência: Beta 104, HTTP + banco (game_aborts inalterado no waiting).
- [x] `calib_base_rating` gigante volta ao rating atual na calibração 2:
  a derrota volta a tirar pontos (#28 fechado).
  Evidência: Beta 104, função (delta -100 com base 10^15).
- [x] `games_played` soma com COALESCE nos dois UPDATEs Bermuda e o teto
  da migração clássica alinha com CALIB2_GAMES=10 (#27 fechado;
  estrutural — no schema atual a coluna é NOT NULL, o COALESCE cobre
  banco legado/PostgreSQL antigo).
  Evidência: Beta 104, estrutural no teste novo.
- [x] Dica: força vem do `bot_rating` gravado (o `rating` do cliente é
  ignorado) e o lance só é entregue se o FEN não mudou durante o cálculo
  (#17 fechado).
  Evidência: Beta 104, HTTP com motor substituído (motor 500 com cliente
  pedindo 3000; FEN mudado no cálculo -> 400).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel e
  PostgreSQL real (sem navegador/PostgreSQL local nesta rodada;
  servidor local e testes HTTP apenas).
- [x] Beta 121: teclado no tabuleiro principal, amizade expira em
  30 dias (500#253), retry de liquidacao no /state (#42 parcial),
  farm de alts limitado (IP + moedas iniciais travadas 24h).
  Evidencia: tests/test_beta121_audit.py.
- [x] Beta 122: conta Google nova com marca welcome_coins (trava
  anti-farm 24h igual cadastro senha); helpers award/claim de
  partida inexistente nao pagam/consomem e amount corrompido
  falha fechado; aria-expanded/controls sincronizados nos menus
  idioma/cor/ritmo/notificacoes e folha Mais (300#274 fechado,
  #227 parcial), Esc fecha menu picker.
  Evidencia: tests/test_beta122_audit.py.
- [x] Beta 123: award/settle so para participantes de partida
  real (sem moeda/rating fantasma); travas de clube nao vazam;
  guerra BLOB nao cancela; desafio de clube futuro expira;
  missao BLOB no payload; menus picker com roles/setas
  (300#227 fechado, #43 parcial).
  Evidencia: tests/test_beta123_audit.py.
- [x] Beta 124: revanche Bermuda deterministica por HMAC
  (sem rerrolagem por expulsao de sessao; status corrompido
  fail-closed), rematches futuros nao escondem legitimos
  nas notificacoes, ensure_classic_profile repara bots
  faltantes com contagem inflada, presenca/perfil gemeos
  TEXT+BLOB nao duplicam ranking/busca/clube/Bermuda
  (300#126, #143 e #180 fechados).
  Evidencia: tests/test_beta124_audit.py.
- [x] Beta 125: auto-abort nao preempta bandeira em ritmo
  <20s; adiar mate conta o lance jogado; livro corrompido
  com cache negativo; sync Estudos em lotes; juiz com
  timeout/NaN/mate 0; clubes gemeos sem dobrar meta/guerra/
  RSVP/torneio/stats e check-in paga XP; Tab preso no
  uiDialog, gesto por pointerId, guia respeita vibracao e
  primeira vitoria por conta (300#246, #264, #272, #278
  fechados; #290 parcial).
  Evidencia: tests/test_beta125_audit.py.
- [x] Beta 126: falas de personalidade dos 12 bots nos 7
  idiomas (ru/de/hi nao caem mais no ingles; 300#267
  fechado); PGN do replay sem injecao/500 por newline
  corrompido em nome/motivo; 4 puzzles mate3 com linha
  resistente de 5 lances (antes mate em 2 cooperativo) e
  guarda de comprimento; pausar Estudos congela timers da
  licao/resposta e retoma ao voltar (300#289 fechado);
  funcoes mortas toggleBotList/syncBotSelection removidas
  (300#230 parcial).
  Evidencia: tests/test_beta126_audit.py + test_puzzles.py.
- [x] Beta 127: ritmo canonico na fila ranqueada (zeros a
  esquerda casam, vagas legadas normalizadas); lag forjado
  fora da janela de 2 s ignorado (500#105 parcial); claim de
  empate nao vale em posicao terminal; chat de amigos mostra
  ultimas 50; limpeza preserva chat active/waiting; handler
  de excecao em pt com Allow/request_id; SW zera CSRF em
  qualquer ordem; funcoes mortas removidas (500#12, #44, #53,
  #59, #78, #177, #209, #257, #346, #454 fechados).
  Evidencia: tests/test_beta127_audit.py.
- [x] Beta 128: core defensivo (padrao corrompido, json_dict
  copia, book_info None, teto de precisao, wait saneado,
  timeout invalido, fetchmany 0); chat has_more + pagina no
  cliente; cooldown de revanche recusada; guardas aborto/
  empate/takeback; presente sem 500/sucesso falso; amigos
  sem duplicar/apagado; destinatario case-insensitive;
  settings estrito; earned_note de terceiros omitido;
  frontend incremento/lastSanOf/avatar/perfil/copia;
  utcnow fora e mineralSvg sem color (300#91, #148, #258;
  500#144, #148, #151, #156-159, #242, #251, #255, #259,
  #324, #334, #345, #353, #371, #373, #389, #397, #398,
  #437, #457, #466, #482, #483, #490 fechados).
  Evidencia: tests/test_beta128_audit.py.
- [x] Beta 129: senha com parser/migracao/timing, spraying por IP,
  logout CSRF+Clear-Site-Data, origem/CSP/PKCE/Google/config;
  graca do relogio, takeback, empate do bot, missoes reais/
  reconstruidas, selo validado, elegibilidade join/revanche, fila,
  lease, random, move encerrada, cache analise; clube (senha apos
  ban, internos so membro, convite fechado, cap, curtida, mute,
  role, evento), saldo relido, amigos identidade; SQLite/PG/
  geradores; frontend logout/perfil/idioma (500#64 itens fechados:
  157/343; 300 segue 192/108).
  Evidencia: tests/test_beta129_audit.py.
- [x] Beta 130: pensamento do bot limitado perto dos 20 s com
  think_ms coerente, chat so em ativa/encerrada (gg), erro classico
  especifico, decisoes sessao/HSTS/enumeracao documentadas e prova
  de itens ja corrigidos (500#26, #51, #73, #130, #146, #180, #181,
  #348, #359, #399, #415 fechados: 168/332; 300 segue 192/108).
  Evidencia: tests/test_beta130_audit.py.
- [x] Beta 131: resign sem lance sem rating, graca do bot, empate/
  takeback com lances validos, cooldown empate PvP, analise 1000,
  incremento <= inicial; social (eventos, reset/ban/presente,
  canonicalizacao, pedido/convite expirados, enquetes, ranking,
  busca, bidi, settings estrito, guerra friendly/elenco, mute sem
  voto); frontend chat/logout/payloads corrompidos (500#107, #116,
  #121, #122, #131, #178, #185, #188, #234, #240, #269, #279, #284,
  #293, #294, #299, #310, #313, #325, #340, #430, #462, #463
  fechados: 191/309; 300 segue 192/108).
  Evidencia: tests/test_beta131_audit.py.
- [x] Benchmark da avaliacao ampliado de 282 para 288 casos
  em tools/eval_benchmark.py (6 casos novos provados pelas
  regras com python-chess antes de cobrar da heuristica:
  cavalo branco x peao coluna g KN insuficiente cp 0, bispo
  preto x cavalo diagonal longa KB insuficiente cp 0, peao
  preto x bispo fileira 3 cp -100, dama branca x cavalo
  fileira 5 cp 900, torre preta x peao coluna h cp -500 e
  mate torre a1 fileira 1 (pretas) mate -1); --strict
  288/288, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens corrigidas com motivo
  registrado no teste (KN/KB insuficientes = cp 0; peao x
  bispo = material restante -100). Evidencia:
  tests/test_beta276_eval.py (+ testes das Betas 239 a 275
  repinados para 288 casos).
- [x] Fatia 37 dos +4 idiomas: verbo de vitoria (beat) ganhou
  pt='venceu' e fr='a battu' (antes os dois mostravam 'beat'
  em ingles) e describeBoardSquare ganhou fallback PT nos
  nomes de pecas em vez de {} (que anunciaria undefined na
  cor); fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta276_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 37).
- [x] Benchmark ampliado de 288 para 296 posicoes (Beta 277):
  promocao mate g8=D defendida pelo bispo (mate 1), mate da
  erudita Qxf2# (pretas) (mate -1), bispo branco toma peao
  preto diagonal curta KB insuficiente (cp 0), cavalo preto
  toma peao branco fileira 2 KN insuficiente (cp 0), dama
  branca toma torre preta diagonal longa (cp 900), peao
  preto toma peao branco fileira 4 (cp -100), cavalo branco
  toma bispo preto restando peao (cp 420) e dama branca
  toma peao preto restando cavalo preto (cp 580); sondado
  com python-chess antes de cobrar da heuristica; --strict
  296/296, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (FENs duplicadas; bispo x torre
  restando peao avancado em a2 divergiu do material puro
  por valor posicional legitimo do peao passado — pista
  registrada, sem correcao sem referencia profunda).
  Evidencia: tests/test_beta277_eval.py (+ testes das Betas
  239 a 276 repinados para 296 casos).
- [x] Fatia 38 dos +4 idiomas: os 3 acessos a
  sealDescriptionsFr ganharam fallback para a descricao
  localizada (selo novo sem traducao fr nao quebra a area
  de conquistas no split, nao mostra undefined no tooltip
  do lobby nem titulo vazio) e cleanBoardTooltips +
  describeBoardSquare ganharam fallback PT por chave de
  peca/cor (idioma futuro com mapa parcial nao anuncia
  undefined no alt/aria do tabuleiro); hoje os mapas estao
  completos (fr 12/12 selos; pecas 8 chaves x 11 idiomas),
  entao nada muda visualmente; fallback PT dos 7 idiomas
  e frases dinamicas seguem registrados (item 500#497
  parcial). Evidencia: tests/test_beta277_i18n.py.
- [x] Benchmark Beta 278: bateria 296 -> 304 casos (dama x
  torre coluna a fileira 8 com xeque cp 900, promocao
  bxa8=D captura torre com xeque cp 900, dama preta x peao
  fileira 2 cp -900, peao x peao fileira 6 cp 100, torre
  preta x torre coluna a com xeque cp -500, bispo x peao
  diagonal longa KB insuf cp 0, promocao b8=C KN insuf
  cp 0, cavalo x peao fileira 3 KN insuf cp 0); sondado
  com python-chess antes de cobrar da heuristica; --strict
  304/304, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (afogamentos sem xeque, lances sem
  captura na geometria montada, peoes para tras ilegais,
  FENs ja na bateria — nao eram bug provado).
  Evidencia: tests/test_beta278_eval.py (+ testes das Betas
  239 a 277 repinados para 304 casos).
- [x] Fatia 39 dos +4 idiomas: localizeSealDescription
  traduzida de verdade em frances (12 titulos; antes o
  retorno antecipado da fatia 30 mostrava a descricao em
  portugues cru) com fallback para os nomes em ingles em
  idioma futuro sem mapa; indices de pagePhrases undefined
  em zh/uk/tr/ar conferidos OK (guardas !== undefined);
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta278_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 39).
- [x] Benchmark Beta 279: bateria 304 -> 312 casos (torre x
  peao fileira 7 coluna d cp 500, peao preto x peao fileira
  5 cp -100, bispo preto x peao diagonal curta KB insuf
  cp 0, cavalo preto x peao fileira 5 KN insuf cp 0,
  promocao a1=C KN insuf cp 0, dama x cavalo fileira 1
  coluna c cp 900, peao x bispo fileira 4 cp 100, dama
  preta x peao fileira 8 com xeque cp -900); sondado com
  python-chess antes de cobrar da heuristica; --strict
  312/312, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (recapturas de graca, peao para tras
  ilegal, nao-mates montados confirmados por python-chess,
  KN insuficiente — nao eram bug provado).
  Evidencia: tests/test_beta279_eval.py (+ testes das Betas
  239 a 278 repinados para 312 casos).
- [x] Fatia 40 dos +4 idiomas: bandeira do perfil com
  guarda por chave (Object.assign sobre o pt) — idioma
  futuro com mapa parcial nao mostra undefined em
  label/linked/refresh/unlinked/note; hoje os 11 idiomas
  estao completos (5 chaves x 11), sem mudanca visual;
  acessos [currentLanguage] sem || restantes conferidos
  OK (guardados a jusante); fallback PT dos 7 idiomas e
  frases dinamicas seguem registrados (item 500#497
  parcial). Evidencia: tests/test_beta279_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 40).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  (leitor de tela nos menus) e PostgreSQL real.

- [x] Beta 132: primeiro lance limitado ao ritmo, repeticao com
  contadores divergentes, waiting_creator, motor sem lance aleatorio
  valendo selo/Bermuda/rating, takeback pelo turn, analise caixa
  alta/dict e mate 0, record_result preserva o primeiro, busca id
  exato, migrate quote, fila keepalive CSRF, premove repinta,
  allowlists frontend, inventario normalizado, previa escopada.
  MELHORIAS_300 240/241/244/253 (196/104); MELHORIAS_500 16 itens
  (207/293). Evidencia: tests/test_beta132_audit.py.
- [ ] Beta 132: validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real no Render.

- [x] Beta 133: fantasma social, ja-membro consome pendente,
  sucessao/transferencia com conta, alvo clube canonicalizado,
  chat guerra elenco/ativa, google_sub saneado, item missao
  conferido, guerra/ranking BLOB; resgate proporcional, restore
  teto fisico, configure fallback, livro canonico, limpeza retry,
  gerador analise, missoes participante, tradutor PG CAST;
  avatar allowlist, drag/cancel, poll backoff, lazy, online/
  offline. MELHORIAS_300 154 (197/103); MELHORIAS_500 18 itens
  (225/275). Evidencia: tests/test_beta133_audit.py.
- [ ] Beta 133: validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real no Render.

- [x] Beta 134: state autoriza antes de avatar/ratings, fila
  refresca rating/faixa, mission_awards unico parcial, lockout
  clube por IP+alvo, clube privado sem metadados na lista,
  cancelar presente com estorno unico, ranking sem calibrated,
  ADM curto recusado, reset/delete Clear-Site-Data, Estudos lazy,
  logout limpa dados locais da conta, CI sobe container/health.
  MELHORIAS_300 46/222 (199/101); MELHORIAS_500 18 itens
  (243/257). Evidencia: tests/test_beta134_audit.py.
- [ ] Beta 134: validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real no Render.
- [x] Beta 135: semaforo scrypt, balde IP sensivel, auth_version
  sem cookie condenado, historico ilegal sem recompensa, convidado
  que loga mantem bot, indices CAST, desafio de clube no sino,
  premove/desafio direto/fim de jogo frontend. MELHORIAS_300 56
  (200/100); MELHORIAS_500 47 itens (290/210). Evidencia:
  tests/test_beta135_audit.py.
- [ ] Beta 135: validacao em aparelho real e PostgreSQL no Render.
- [x] Beta 136: ProxyFix condicional, ALLOWED_HOSTS, rotacao
  SECRET_KEY, CSRF fora JSON, logout so token proprio, indices
  anti-oraculo/fila, Estudos GET, bio sem link, avatar PNG
  CRC/zlib. MELHORIAS_500 327/173; MELHORIAS_300 209/91.
  Evidencia: tests/test_beta136_audit.py.
- [ ] Beta 136: validacao em aparelho real e PostgreSQL no Render;
  se hospedar fora do Render atras de proxy, definir TRUST_PROXY.
- [x] Beta 137: throttle backoff, intencao/metodo Google, migrate
  sem perda silenciosa, cache analise versionado, teto analises,
  deadline analise, lease bot renovada, catalogo metadados,
  prompts clube, tabs acessiveis, relogios espectador/turno.
  MELHORIAS_500 344/156; MELHORIAS_300 214/86.
  Evidencia: tests/test_beta137_audit.py.
- [ ] Beta 137: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 138: auth/infra (google_email mascarado, matriz
  seguranca, quick_check, endpoints mortos, purga unica, health
  minimo, core preguicoso, missoes nomeadas), jogo/social (bots
  fonte unica, claim FIDE, restore sem oraculo, espectador cache,
  aborto por contexto, clube nao-membro, blunder ponderado, avatar
  hash), frontend (premove encadeado, toque longo, reset interacao,
  validacao pre-mutacao, Menu confirma, trava criacao, revanche
  countdown, calibracao morta fora). MELHORIAS_500 371/129;
  MELHORIAS_300 224/76. Evidencia: tests/test_beta138_audit.py.
- [ ] Beta 138: validacao em aparelho real e PostgreSQL no Render;
  CI pip-audit/SBOM conferir na primeira execucao.
- [x] Beta 139: clube/guerra (missoes semanais, sync total, counted_at, vencedor invalido), anti-oraculo sucessora, familia de sessao remember, claim corrompido, legado de analise fora, fallback chess.js, premove/toque, livro teto fisico, infra/CI/CodeQL/backup SQLite (500#35/103/303/307/308/314/317/332/381/446/451, 300#190/191/221; parciais 500#92/382/406/497, 300#300).
- [ ] Beta 139: validacao em aparelho real, PostgreSQL no Render e primeira execucao do CodeQL/CI no GitHub;
- [x] Beta 140: diminishing moedas PvP par/dia e bot fraco, cores/
  winner da linha, join anti-oraculo, tetos clube/meta/XP, auditoria
  clube/auth, transferencia com frescor, promocao escolhida em
  premove/exploracao, robots/rate/scanner/SW/manifest/44px
  (500#123/125/132/155/266/286/295/296/298/417/455, 300#245/256;
  parciais 500#76/92/145/225/282/499/500, 300#237/292/295/300).
  MELHORIAS_500 393/107; MELHORIAS_300 229/71.
  Evidencia: tests/test_beta140_audit.py.
- [ ] Beta 140: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 141: dica anti-oraculo vizinha, faixa fila/Bermuda com
  offset 0, diminishing pelo rating do modo, selo 10 meios-lances/
  mate, refinamento sem EPD repetido, stats clube PvP/Estudos,
  sucessao no delete, apagar propria mensagem, nome corrompido
  fail-closed, icones SVG/promocao colorida, CSP report-to, warmup
  motor, backup/scanner/SW (500#48/119/304/322/326/355/374/375/376,
  300#35/192; parciais 500#92/127/258/263/339/382/470/499/500).
  MELHORIAS_500 402/98; MELHORIAS_300 231/69.
  Evidencia: tests/test_beta141_audit.py.
- [ ] Beta 141: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 142: refinamento saida livro/estimada, orcamento env,
  features cache, minerais centralizados, logout mata copia,
  desvincular Google, feed clube retencao, paginacao clube backend,
  promocao Estudos, Voltar telas, timers Estudos, jQuery 3.7.1 SRI
  (500#23/55/65/282/306/366/377/379, 300#94/102/194/195/237/285/287/290;
  parciais 500#24/56/270/469/470/497/499, 300#196/201/252).
  MELHORIAS_500 410/90; MELHORIAS_300 239/61.
  Evidencia: tests/test_beta142_game.py, test_beta142_social.py,
  test_beta142_frontend.py.
- [ ] Beta 142: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 143: mate em 1 na heuristica + teto busca 10s
  (PRECISION_VERSION 8), rating piso proporcional, guerra teto por
  jogador/rendicao 20 meios-lances/XP perdedor, clube paginado na
  tela, aceite de termos registrado, cookies __Host-, a11y auth
  (500#25/128/270/315/316/320/469; parciais 500#67/499, 300#295).
  MELHORIAS_500 417/83; MELHORIAS_300 239/61.
  Evidencia: tests/test_beta143_eval.py, test_beta143_game.py,
  test_beta143_front.py.
- [ ] Beta 143: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 144: empate automatico na heuristica (PRECISION_VERSION
  9), sessao 30d/remember 180d separados, payload analise so nomes
  claros + cliente lendo, calibrated/cor mortos fora, regra do
  relogio promocao/confirmacao + elapsed congelado no retry
  (500#34/441, 300#36/201).
  MELHORIAS_500 419/81; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta144.py.
- [ ] Beta 144: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 145: empate reclamavel + SEE-lite capturas na heuristica
  (PRECISION_VERSION 10), resgate do bot com backoff, boot clubes/
  selos sem N+1, content-visibility ranking, 44px Foco/Dica/chip,
  teste i18n no CI (500#171/214; parciais 500#497/499, 300#292/295/300).
  MELHORIAS_500 421/79; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta145.py, tests/i18n_coverage_test.js.
- [ ] Beta 145: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 146: mate em 1 sem captura + promocao sem captura na
  heuristica (PRECISION_VERSION 11), torneio sem resign curto/
  retroativo/sobreposto, livro-razao anti-farm XP clube, editar/
  denunciar DM backend + fila admin, barra mobile 44px, CSS morto
  fora, relogio/traducao sem reescrita igual, SW waitUntil, CodeQL JS
  (500#301/328; parciais 500#92/258/470/499/500, 300#252/292/295/297).
  MELHORIAS_500 423/77; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta146_eval.py, test_beta146_backend.py,
  test_beta146_front.py.
- [ ] Beta 146: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 147: xeque que ganha peca + mate em 2 com xeque na
  heuristica (PRECISION_VERSION 12), orcamento acumulado de lag,
  bloqueio social backend, botoes editar/denunciar DM 7 idiomas
  (500#105/258; parciais 500#92/147/244/265/470/499/500,
  300#252/292/295/297).
  MELHORIAS_500 425/75; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta147_eval.py, test_beta147_backend.py,
  test_beta147_frontend.py.
- [ ] Beta 147: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 148: defensor cravado fora da recaptura na heuristica
  (PRECISION_VERSION 13), botoes bloquear/desbloquear + lista de
  bloqueados 7 idiomas, opt-out de desafio e mute do chat da
  partida no backend (500#265; parciais 500#92/147/244/470/499/500,
  300#252/292/295/297).
  MELHORIAS_500 426/74; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta148_eval.py, test_beta148_backend.py,
  test_beta148_frontend.py.
- [ ] Beta 148: validacao em aparelho real e PostgreSQL no Render;
  botoes de opt-out/mute na tela.

- [x] Beta 149: garfo silencioso na heuristica (PRECISION_VERSION
  14), interruptor nao-receber-desafios e botoes silenciar chat na
  tela 7 idiomas, presenca invisivel e sessoes por aparelho no
  backend (500#147; parciais 500#29/92/244/263/470/499/500,
  300#252/292/295/297).
  MELHORIAS_500 427/73; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta149_eval.py, test_beta149_backend.py,
  test_beta149_frontend.py.
- [ ] Beta 149: validacao em aparelho real e PostgreSQL no Render;
  botoes de presenca invisivel e sessoes na tela.

- [x] Beta 150: cravada silenciosa na heuristica (PRECISION_VERSION
  15), presenca invisivel e aparelhos conectados na tela 7 idiomas,
  reuso de token antigo revoga familia do aparelho e trilha de
  auditoria persistente sem PII (500#28/29/76/263; parciais
  500#92/244/470/499/500, 300#252/292/295/297).
  MELHORIAS_500 431/69; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta150_eval.py, test_beta150_backend.py,
  test_beta150_frontend.py.
- [ ] Beta 150: validacao em aparelho real e PostgreSQL no Render.

- [x] Beta 151: espeto silencioso na heuristica (PRECISION_VERSION
  16), ADMIN_USERS nao concede mais admin (migracao preserva quem ja
  era) e promos escassas so por hash com rotacao por env
  (500#81/134; parciais 500#92/222/244/470/499/500,
  300#252/292/295/297 — relogio adaptativo, CSS morto, a11y).
  MELHORIAS_500 433/67; MELHORIAS_300 241/59.
  Evidencia: tests/test_beta151_eval.py, test_beta151_backend.py,
  test_beta151_frontend.py.
- [ ] Beta 151: validacao em aparelho real e PostgreSQL no Render;
  confirmar ADMIN_USERS no Render no 1o boot e rotacionar promos
  legadas por codigos fortes nas envs PROMO_CODE_*.

- [x] Beta 152: guia do tutorial e o Camargo (SVG desenhado no codigo
  a partir da foto dele, boina escura e camiseta cinza-azulada; anda,
  pula, vira de lado e aponta nos passos, reduced-motion respeitado;
  textos 19 passos 7 idiomas como Camargo; Capivara Carinhosa segue como bot),
  ameaca de promocao na setima precificada na heuristica
  (PRECISION_VERSION 17), alerta de rajada de erros no log (500#77) e
  simulacao dos bots ~10x mais rapida (300#128).
  MELHORIAS_500 434/66; MELHORIAS_300 242/58.
  Evidencia: tests/test_beta152_tutorial.py, test_beta152_eval.py,
  test_beta152_backend.py.
- [ ] Beta 152: validacao visual do guia Camargo e do tutorial em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 153: peca encurralada sem fuga precificada na heuristica
  (PRECISION_VERSION 18), leituras de partida/presentes com colunas
  explicitas (300#51/#101 parcial) e alvos 44px no chat do clube e
  summaries (300#295/500#499 parcial).
  MELHORIAS_500 434/66; MELHORIAS_300 242/58.
  Evidencia: tests/test_beta153_eval.py, test_beta153_backend.py,
  test_beta153_frontend.py.
- [ ] Beta 153: validacao visual (guia Camargo, alvos 44px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 154: ameaca silenciosa de mate em 1 precificada na
  heuristica (PRECISION_VERSION 19), SELECT * zerado no backend
  (300#101 fechado; 51 parcial), 12 metadados 10px->12px e CSS
  duplicado fora (500#499/300#292/#297 parciais).
  MELHORIAS_500 434/66; MELHORIAS_300 243/57.
  Evidencia: tests/test_beta154_eval.py, test_beta154_backend.py,
  test_beta154_frontend.py.
- [ ] Beta 154: validacao visual (guia Camargo, texto 12px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 155: ataque descoberto silencioso com perna de peao
  precificado na heuristica (PRECISION_VERSION 20), calibracao 1
  morta removida (300#44 fechado) e 11 textos fora da partida
  10px->12px (500#499 parcial; restam 6 em selos/contador/replay).
  MELHORIAS_500 434/66; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta155_eval.py, test_beta155_backend.py,
  test_beta155_frontend.py.
- [ ] Beta 155: validacao visual (guia Camargo, texto 12px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 156: ataque duplo silencioso com perna de peao
  precificado na heuristica e contra-captura sem contar quem
  captura/quem e capturado (PRECISION_VERSION 21), /auth/me sem
  foto quando inalterada com cliente adotando (300#149 parcial) e
  ultimos 6 textos 10px->12px, 10px zerado (500#499 parcial).
  MELHORIAS_500 434/66; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta156_eval.py, test_beta156_backend.py,
  test_beta156_frontend.py.
- [ ] Beta 156: validacao visual (guia Camargo, texto 12px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 157: cravada relativa explorada por atacante barato
  precificada na heuristica (PRECISION_VERSION 22), listas
  sociais omitem avatar com hash conhecido (300#149 parcial;
  falta cliente enviar mapa) e 18 textos fora da partida
  11px->12px (500#499 parcial; restam 55 text-[11px]).
  MELHORIAS_500 434/66; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta157_eval.py, test_beta157_backend.py,
  test_beta157_frontend.py.
- [ ] Beta 157: validacao visual (guia Camargo, texto 12px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 158: defensor sobrecarregado (desvio) precificado na
  heuristica (PRECISION_VERSION 23), cliente adota
  ?avatar_hashes= nas 5 listas com copia em memoria (300#149
  parcial; resta foto na linha users), FEN inicial unico
  INITIAL_FEN (300#41/#95 parcial; resta helper de INSERT) e 17
  textos fora da partida 11px->12px (500#499 parcial; restam 38
  text-[11px]). MELHORIAS_500 434/66; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta158_eval.py, test_beta158_backend.py,
  test_beta158_frontend.py.
- [ ] Beta 158: validacao visual (guia Camargo, texto 12px) em
  aparelho real (Gabriel) e PostgreSQL no Render.

- [x] Beta 159: decisoes de Gabriel (2026-12-11) implementadas —
  desafio direto exige amizade confirmada no envio e no aceite,
  erro claro nos 7 idiomas, bloqueio/opt-out/invisivel com 404
  indistinto (500#244 fechado); espectador livre p/ logado
  descobrir/assistir/rever qualquer partida, analise de terceiro
  so em cache, anonimo/waiting/invisivel/bloqueio guardados
  (500#142/#145 fechados); interferencia precificada na
  heuristica (PRECISION_VERSION 24). MELHORIAS_500 437/63;
  MELHORIAS_300 244/56.
  Evidencia: tests/test_beta159_backend.py,
  test_beta159_frontend.py, test_beta159_eval.py.
- [ ] Beta 159: testar em aparelho real (desafio entre amigos,
  espectador livre) e PostgreSQL no Render.

- [x] Beta 160: codigo de convite de clube com validade 30 dias
  e teto 50 usos, carencia p/ legado, 404 generico sem oraculo
  (500#225 fechado); remocao do defensor unico precificada na
  heuristica (PRECISION_VERSION 25); 36 textos 11px->12px fora
  da partida + 44px (500#499 parcial; restam 2 na partida).
  MELHORIAS_500 438/62; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta160_backend.py,
  test_beta160_frontend.py, test_beta160_eval.py.
- [ ] Beta 160: testar em aparelho real (convite de clube, texto
  12px) e PostgreSQL no Render.

- [x] Beta 161: antifarm de par no rating online (500#140
  fechado, rendimento decrescente 24h simetrico); colider sem
  poder sobre notas internas/regras de entrada (500#277
  fechado, frase 7 idiomas); a11y completa (500#499 fechado:
  piso 12px total, 42 alvos 44px, label do dialogo); ataque ao
  defensor unico precificado (PRECISION_VERSION 26).
  MELHORIAS_500 441/59; MELHORIAS_300 244/56.
  Evidencia: tests/test_beta161_backend.py,
  test_beta161_frontend.py, test_beta161_eval.py.
- [ ] Beta 161: testar em aparelho real (revanche repetida,
  colider no clube, texto 12px na partida) e PostgreSQL Render.

- [x] Beta 162: defesa cruzada precificada na heuristica
  (PRECISION_VERSION 27); timeout de bandeira em helper unico
  nas 3 rotas (300#39 fechado); piso 44px largura/altura global
  (300#295 fechado, visual em aparelho pendente).
  MELHORIAS_500 441/59; MELHORIAS_300 246/54.
  Evidencia: tests/test_beta162_backend.py,
  test_beta162_frontend.py, test_beta162_eval.py.
- [ ] Beta 162: testar em aparelho real (alvos 44px, bandeira
  caida) e PostgreSQL no Render.

- [x] Beta 163: desobstrucao dupla precificada na heuristica
  (PRECISION_VERSION 28); aceite de termos com versao/instante/via
  no Google e login de conta antiga (500#67 fechado); CSS morto/
  duplicado fora (300#292/#297 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 246/54.
  Evidencia: tests/test_beta163_backend.py,
  test_beta163_frontend.py, test_beta163_eval.py.
- [ ] Beta 163: testar em aparelho real (login Google, visual
  inalterado) e PostgreSQL no Render.

- [x] Beta 164: outro ritmo na fila so com consentimento dos
  dois apos 10s (300#11 fechado, checkbox 7 idiomas desligado
  por padrao); desobstrucao com defesa cruzada precificada
  (PRECISION_VERSION 29); CSS anulado fora e translate de skin
  agrupado (300#292/#294/#297 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 247/53.
  Evidencia: tests/test_beta164_backend.py,
  test_beta164_frontend.py, test_beta164_eval.py.
- [ ] Beta 164: testar em aparelho real (checkbox de outro
  ritmo, visual inalterado) e PostgreSQL no Render.

- [x] Beta 165: fila ranqueada em helpers unicos (300#40
  fechado); sobrecarga do defensor da casa de promocao
  precificada (PRECISION_VERSION 30); CSS anulado agrupado
  fora e custom.css fundido (300#292/#293/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 248/52.
  Evidencia: tests/test_beta165_backend.py,
  test_beta165_frontend.py, test_beta165_eval.py.
- [ ] Beta 165: testar em aparelho real (fila ranqueada,
  visual inalterado) e PostgreSQL no Render.

- [x] Beta 166: helper unico insert_game (300#41/#95
  fechados); desobstrucao en passant precificada
  (PRECISION_VERSION 31); 47 !important fora do beta.css
  67->20 (300#293 parcial).
  MELHORIAS_500 442/58; MELHORIAS_300 250/50.
  Evidencia: tests/test_beta166_backend.py,
  test_beta166_frontend.py, test_beta166_eval.py.
- [ ] Beta 166: testar em aparelho real (criar partida,
  desafio, visual inalterado) e PostgreSQL no Render.

- [x] Beta 167: docstring de contrato/permissao nas 138
  rotas (300#98 fechado); ataque ao controlador unico da
  casa de promocao precificado (PRECISION_VERSION 32);
  z-index dos CSS em variaveis --z-* (300#293 fechado).
  MELHORIAS_500 442/58; MELHORIAS_300 252/48.
  Evidencia: tests/test_beta167_backend.py,
  test_beta167_frontend.py, test_beta167_eval.py.
- [ ] Beta 167: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 168: ultimas checagens de coluna mortas fora
  (300#51 fechado); remocao do controlador unico da casa
  de promocao precificada (PRECISION_VERSION 33); CSS
  morto fora com cascata identica (300#292/#297/#300
  parciais). MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta168_backend.py,
  test_beta168_frontend.py, test_beta168_eval.py.
- [ ] Beta 168: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 169: constantes nomeadas de presenca/desafio
  direto (300#100 parcial); interferencia na casa de
  promocao precificada (PRECISION_VERSION 34); regras
  CSS adjacentes fundidas com cascata identica
  (300#292/#300 parciais). MELHORIAS_500 442/58;
  MELHORIAS_300 253/47.
  Evidencia: tests/test_beta169_backend.py,
  test_beta169_frontend.py, test_beta169_eval.py.
- [ ] Beta 169: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 170: constantes nomeadas do Classico/Bermuda
  (300#100 parcial); desobstrucao da casa de promocao
  precificada (PRECISION_VERSION 35); regras CSS gemeas
  nao-adjacentes fundidas com cascata identica
  (300#292/#297/#300 parciais). MELHORIAS_500 442/58;
  MELHORIAS_300 253/47.
  Evidencia: tests/test_beta170_backend.py,
  test_beta170_frontend.py, test_beta170_eval.py.
- [ ] Beta 170: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 171: constantes nomeadas de perfil/avatar
  (300#100 parcial); defesa cruzada da promocao
  precificada (PRECISION_VERSION 36); regras CSS gemeas
  de Estudos/gambitos fundidas e declaracao morta fora
  com cascata identica (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta171_backend.py,
  test_beta171_frontend.py, test_beta171_eval.py.
- [ ] Beta 171: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 172: constantes nomeadas de loja/promo
  (300#100 parcial); peao na outra perna da defesa
  cruzada da promocao precificado (PRECISION_VERSION 37).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta172_backend.py,
  test_beta172_eval.py.
- [ ] Beta 172: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 173: constantes nomeadas de estudos/missoes
  (300#100 parcial); desobstrucao na defesa cruzada da
  promocao precificada (PRECISION_VERSION 38); regras CSS
  gemeas fundidas e prefixos Safari (300#292/#297/#300
  parciais). MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta173_backend.py,
  test_beta173_eval.py, test_beta173_frontend.py.
- [ ] Beta 173: testar em aparelho real (visual inalterado,
  promocao na avaliacao, desfoque no iPhone) e PostgreSQL
  no Render.

- [x] Beta 174: constantes nomeadas da economia do clube
  (300#100 parcial); desobstrucao en passant na defesa
  cruzada da promocao precificada (PRECISION_VERSION 39);
  regras CSS gemeas fundidas e auditoria de CSS invalido
  (300#292/#297/#300 parciais). MELHORIAS_500 442/58;
  MELHORIAS_300 253/47.
  Evidencia: tests/test_beta174_backend.py,
  test_beta174_eval.py, test_beta174_frontend.py.
- [ ] Beta 174: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 175: constantes nomeadas de presentes/amigos/
  mensagens (300#100 parcial); outra perna de rei na defesa
  cruzada da promocao precificada (PRECISION_VERSION 40);
  regras CSS gemeas fundidas e auditoria estrutural nova
  (300#292/#297/#300 parciais). MELHORIAS_500 442/58;
  MELHORIAS_300 253/47.
  Evidencia: tests/test_beta175_backend.py,
  test_beta175_eval.py, test_beta175_frontend.py.
- [ ] Beta 175: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 176: constantes nomeadas de bloqueio/silencio/
  privacidade (300#100 parcial); desobstrucao na defesa
  cruzada da promocao com rei na outra perna precificada
  (PRECISION_VERSION 41); CSS comum fatorado e auditoria
  estrutural nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta176_backend.py,
  test_beta176_eval.py, test_beta176_frontend.py.
- [ ] Beta 176: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 177: constantes nomeadas de guerras de clube
  (300#100 parcial); desobstrucao en passant na defesa
  cruzada da promocao com rei na outra perna precificada
  (PRECISION_VERSION 42); CSS comum fatorado e auditoria
  estrutural nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta177_backend.py,
  test_beta177_eval.py, test_beta177_frontend.py.
- [ ] Beta 177: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 178: constantes nomeadas de clubes nao-economicos
  (300#100 parcial); peao movido desobstruindo na defesa
  cruzada da promocao com rei na outra perna precificado
  (PRECISION_VERSION 43); CSS comum fatorado e auditoria
  estrutural nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta178_backend.py,
  test_beta178_eval.py, test_beta178_frontend.py.
- [ ] Beta 178: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 179: constantes nomeadas de chat/desafio interno/
  enquetes/eventos/torneios/export do clube (300#100 parcial);
  peao chegando a setima desobstruindo na defesa cruzada da
  promocao com rei na outra perna precificado
  (PRECISION_VERSION 44); CSS comum fatorado e auditoria
  estrutural nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta179_backend.py,
  test_beta179_eval.py, test_beta179_frontend.py.
- [ ] Beta 179: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 180: constantes nomeadas do payload extra do
  clube (300#100 parcial); defesa da casa de promocao com
  rei adversario unico controlador precificada
  (PRECISION_VERSION 45); CSS comum fatorado e auditoria
  estrutural ARIA nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta180_backend.py,
  test_beta180_eval.py, test_beta180_frontend.py.
- [ ] Beta 180: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 181: constantes nomeadas de auth.py inteiro
  (300#100 parcial); rei movido defendendo a casa de
  promocao com rei adversario unico controlador
  precificado (PRECISION_VERSION 46); CSS comum fatorado
  e auditoria HTML silencioso II nova
  (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta181_backend.py,
  test_beta181_eval.py, test_beta181_frontend.py.
- [ ] Beta 181: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 182: constantes nomeadas dos rate limits das
  23 rotas de partida em game.py (300#100 parcial); peao
  movido defendendo a casa de promocao com rei adversario
  unico controlador precificado (PRECISION_VERSION 47);
  CSS comum fatorado e auditoria de referencia silenciosa
  III nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta182_backend.py,
  test_beta182_eval.py, test_beta182_frontend.py.
- [ ] Beta 182: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 183: constantes nomeadas do saneamento de
  ritmo/historico em game.py (300#100 parcial); defesa
  descoberta da casa de promocao com rei adversario unico
  controlador precificada (PRECISION_VERSION 48); CSS comum
  fatorado e auditoria de alvo inexistente IV nova
  (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta183_backend.py,
  test_beta183_eval.py, test_beta183_frontend.py.
- [ ] Beta 183: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 184: constantes nomeadas dos tempos do resgate
  do bot no /state em game.py (300#100 parcial); defesa
  descoberta da casa de promocao capturando o segundo
  controlador precificada (PRECISION_VERSION 49); CSS do
  tablet fatorado e auditoria de atributo silencioso V nova
  (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta184_backend.py,
  test_beta184_eval.py, test_beta184_frontend.py.
- [ ] Beta 184: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 185: constantes nomeadas da faixa da fila
  ranqueada e do clamp de rating plausivel em game.py
  (300#100 parcial); remocao do controlador unico da diagonal
  de promocao com a frente ocupada precificada
  (PRECISION_VERSION 50); CSS do modo foco/cabecalho fatorado
  e auditoria de interacao silenciosa VI nova
  (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta185_backend.py,
  test_beta185_eval.py, test_beta185_frontend.py.
- [ ] Beta 185: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 186: padrao de rating de bot (500) e reserva do
  perfil classico (1200) nomeados em game.py, faixa do bot
  reusando BOT_RATING_MIN/MAX de core.rating (300#100 parcial);
  remocao do defensor unico com o rei adversario impedido pela
  defesa precificada (PRECISION_VERSION 51); CSS de
  Estudos/gambitos/setas/reduced-motion fatorado e auditoria
  de consulta por classe VII nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta186_backend.py,
  test_beta186_eval.py, test_beta186_frontend.py.
- [ ] Beta 186: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.
- [x] Beta 187: tetos de criacao de partida nomeados em
  game.py — 3 ativas e ativas + waiting ate 10
  (GAME_ACTIVE_GAMES_MAX / GAME_CREATION_PENDING_MAX)
  (300#100 parcial); peao encurralado sem nenhum lance legal
  precificado na avaliacao/minerais (PRECISION_VERSION 52);
  CSS do padding das areas/#friends-screen fundido e auditoria
  de referencia ARIA VIII nova (300#292/#297/#300 parciais).
  MELHORIAS_500 442/58; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta187_backend.py,
  test_beta187_eval.py, test_beta187_frontend.py.
- [ ] Beta 187: testar em aparelho real (visual inalterado,
  peao encurralado na avaliacao) e PostgreSQL no Render.
- [x] Beta 188: contrato de traducao PostgreSQL das rotas de
  partida fechado (500#213) — tradutor sem vazamentos de
  julianday/datetime com CAST/COALESCE, julianday('now',
  modificador) e rowid; captura do defensor unico do alvo
  encurralado precificada na avaliacao/minerais
  (PRECISION_VERSION 53); versoes beta188 alinhadas e auditoria
  de IDs estaticos em teste (489, sem duplicados).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta188_backend.py,
  test_beta188_eval.py, test_beta188_frontend.py.
- [ ] Beta 188: testar em aparelho real (visual inalterado,
  captura do defensor na avaliacao) e PostgreSQL no Render.
- [x] Beta 189: premios de partida nomeados em blueprints/game.py
  (tabelas bot/PvP por ritmo e teto do premio 100000; AST
  normalizado identico desde a Beta 185; piso do bot
  documentado igual ao PvP) (300#100 parcial); remocao do
  defensor unico com rei impedido e atacante que so ataca
  depois precificada na avaliacao/minerais
  (PRECISION_VERSION 54); versoes beta189 alinhadas e
  auditoria estrutural IX de assets /static/ existentes
  (300#292/#297/#300 parciais, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta189_backend.py,
  test_beta189_eval.py, test_beta189_frontend.py.
- [ ] Beta 189: testar em aparelho real (visual inalterado,
  defensor removido na avaliacao) e PostgreSQL no Render.
- [x] Beta 190: faixas do numero do bot e limiares do ritmo
  longo do primeiro lance nomeados em blueprints/game.py
  (bot oficial ate 12, bonus desde 701, ritmo 900/1800 s com
  limites 60/120 s; AST normalizado identico desde a Beta 185)
  (300#100 parcial); remocao do defensor unico com rei
  impedido e a propria movida como novo atacante precificada
  na avaliacao/minerais (PRECISION_VERSION 55); versoes
  beta190 alinhadas e auditoria estrutural X de seletores
  [data-...] (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta190_backend.py,
  test_beta190_eval.py, test_beta190_frontend.py.
- [ ] Beta 190: testar em aparelho real (visual inalterado,
  avaliacao da movida-atacante) e PostgreSQL no Render.
- [x] Beta 191: tetos do restore (600 lances, teoria publica
  ate 2 meios-lances) e timeout da trava de analise (50 s)
  nomeados em blueprints/game.py, mesmos valores e AST
  normalizado identico desde a Beta 185 (300#100 parcial);
  peao com lances legais mas todos os destinos atacados
  precificado como encurralado na avaliacao/minerais
  (PRECISION_VERSION 56; caso sem lance legal da Beta 187
  segue; destino seguro/defendido nao dispara); versoes
  beta191 alinhadas e auditoria estrutural XI de
  getElementById literal (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta191_backend.py,
  test_beta191_eval.py, test_beta191_frontend.py.
- [ ] Beta 191: testar em aparelho real (visual inalterado,
  peao encurralado com destinos atacados na avaliacao) e
  PostgreSQL no Render.
- [x] Beta 192: limiares de missoes/selo (piso de partida
  real 10 meios-lances, zebra 200, patamares 1000/1500/2000,
  vitoria rapida 20 lances, captura rica 5, xeques 3)
  nomeados em blueprints/game.py, mesmos valores e AST
  normalizado identico desde a Beta 185 (300#100 parcial);
  espeto silencioso com defesa cruzada da peca de tras
  precificado na avaliacao/minerais (PRECISION_VERSION 57;
  dama b5 espeta peao c4 com cavalo d3 atras defendido so
  pelo peao: 480 -> 580, espelho -580); versoes beta192
  alinhadas e auditoria estrutural XII de URLs literais de
  fetch com rota no servidor (300#300 parcial, sem mudanca
  visual). MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta192_backend.py,
  test_beta192_eval.py, test_beta192_frontend.py.
- [ ] Beta 192: testar em aparelho real (visual inalterado,
  espeto com defesa cruzada na avaliacao) e PostgreSQL no
  Render.
- [x] Beta 193: limiares do aceite de empate do bot (teto de
  propostas 3, meios-lances validos minimos 10, pecas do empate
  sem vantagem ate 6, material -2/0/2 e sorteio 128/32)
  nomeados em blueprints/game.py, mesmos valores e AST
  normalizado identico desde a Beta 185 (300#100 parcial);
  ataque duplo silencioso com defesa cruzada e movida pendurada
  precificado na avaliacao/minerais (PRECISION_VERSION 58;
  cavalo d5 garfa torre b6 e peao b4 defendido so pela torre,
  pendurado no peao c6: material -180 -> -500, espelho +500;
  movida defendida segue na Beta 162); versoes beta193
  alinhadas e auditoria estrutural XIII de #id literal de
  querySelector (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta193_backend.py,
  test_beta193_eval.py, test_beta193_frontend.py.
- [ ] Beta 193: testar em aparelho real (visual inalterado,
  lance pendurado precificado na avaliacao) e PostgreSQL no
  Render.

- [x] Beta 196: faixa valida do TTL da lease de pensamento do
  bot (piso 1,0 s, teto 120,0 s) nomeada em blueprints/game.py,
  mesmos valores e AST normalizado identico desde a Beta 185
  (300#100 parcial); ataque duplo em dois peoes com defesa
  cruzada e movida pendurada precificado na avaliacao/minerais
  (PRECISION_VERSION 61; cavalo d5 ataca peoes b4/c3, pendurado
  pelo peao c6: material 350 -> 30, espelho -30); versoes
  beta196 alinhadas e auditoria estrutural XVI de referencias
  aria (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta196_backend.py,
  test_beta196_eval.py, test_beta196_frontend.py.
- [ ] Beta 196: testar em aparelho real (visual inalterado,
  ataque duplo em dois peoes na avaliacao) e PostgreSQL no
  Render.
- [x] Beta 198: tentativas da guarda otimista de missao
  (10), lotes da limpeza legada ao entrar na fila (10) e
  teto do cabecalho PGN (120) nomeados em blueprints/game.py,
  mesmos valores e AST normalizado identico desde a Beta 185
  (300#100 parcial); descoberto em peao com defesa mutua e
  ganho na peca maior precificado na avaliacao/minerais
  (PRECISION_VERSION 63; cavalo b2-d3 descobre o bispo a1
  contra o peao e5 e ataca a dama f4, defendidos um pelo
  outro: material 1100 -> 1200, espelho -1200; ganho abaixo
  de um peao segue na Beta 197); versoes beta198 alinhadas e
  auditoria estrutural XVIII de consultas getElementById
  literais (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta198_backend.py,
  test_beta198_eval.py, test_beta198_frontend.py.
- [ ] Beta 198: testar em aparelho real (visual inalterado,
  defesa mutua com ganho na avaliacao) e PostgreSQL no
  Render.
- [x] Beta 199: teto do cache de assinaturas do motor (8),
  prefixo do hash do avatar do adversario (16) e prefixo da
  data do PGN (10) nomeados em blueprints/game.py, mesmos
  valores e AST normalizado identico desde a Beta 185
  (300#100 parcial); SEE-lite so conta recaptura de rei para
  casa legal na avaliacao/minerais (PRECISION_VERSION 64;
  cavalo g2-f4 ataca o peao d5 defendido so pelo rei e5 e a
  torre h5: material 420 -> 520, espelho -520; rei em casa
  livre e torre defendendo seguem recapturando); versoes
  beta199 alinhadas e auditoria estrutural XIX de leituras
  dataset literais (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta199_backend.py,
  test_beta199_eval.py, test_beta199_frontend.py.
- [ ] Beta 199: testar em aparelho real (visual inalterado,
  recaptura de rei na avaliacao) e PostgreSQL no Render.
- [x] Beta 200: tempo de calculo do bot (10000 ms), guarda
  de empate reivindicavel (8 meios-lances nos dois caminhos)
  e cota de abortos (7/24 h, base 6 do restante apos consumir)
  nomeados em blueprints/game.py, mesmos valores e AST
  normalizado identico desde a Beta 185 (300#100 parcial);
  ameaca de mate apos capturar o defensor do mate sem tocar
  a zona de perigo precificada na avaliacao/minerais
  (PRECISION_VERSION 65; cavalo a5xb7 toma o bispo que
  defendia a8 e a torre ameaca mate na fileira do rei:
  material 1590 -> mate em 2, espelho -9980; segundo defensor
  nao dispara); versoes beta200 alinhadas e auditoria
  estrutural XX de eventos literais de addEventListener
  (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta200_backend.py,
  test_beta200_eval.py, test_beta200_frontend.py.
- [ ] Beta 200: testar em aparelho real (visual inalterado,
  ameaca de mate na avaliacao) e PostgreSQL no Render.
- [x] Beta 201: escala do orcamento de lag (piso 1,0 s, teto
  10,0 s) e janela de plausibilidade da medicao do cliente
  (2,0 s) nomeadas em blueprints/game.py, mesmos valores e
  AST normalizado identico desde a Beta 185 (300#100
  parcial); defensor capturado en passant precificado na
  avaliacao/minerais (PRECISION_VERSION 66; peao e5xd6 en
  passant toma o peao que defendia e4 e a torre ameaca mate
  na coluna do rei: material 1900 -> mate em 2, espelho
  -9980; segundo defensor e en passant sem mate nao disparam);
  versoes beta201 alinhadas e auditorias estruturais YY
  (handlers inline definidos) e ZZ (getElementById literais
  existentes) (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta201_backend.py,
  test_beta201_eval.py, test_beta201_frontend.py.
- [ ] Beta 201: testar em aparelho real (visual inalterado,
  captura en passant na avaliacao) e PostgreSQL no Render.
- [x] Beta 202: probabilidade do sorteio de cor (0,5) e
  divisor da renovacao da lease do bot (4,0) nomeados em
  blueprints/game.py, mesmos valores e AST normalizado
  identico desde a Beta 185 (300#100 parcial); qualquer
  captura do defensor do mate precificada na
  avaliacao/minerais (PRECISION_VERSION 67; dama b2xb7 toma
  o bispo que defendia a8 ja tocando a zona: 1830 -> mate em
  2, espelho -9980; segundo defensor e lance quieto nao
  disparam); versoes beta202 alinhadas e auditoria
  estrutural AAA (classes literais de querySelector
  existentes, 21 classes, 0 mortas) (300#300 parcial, sem
  mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta202_backend.py,
  test_beta202_eval.py, test_beta202_frontend.py.
- [ ] Beta 202: testar em aparelho real (visual inalterado,
  captura do defensor na avaliacao) e PostgreSQL no Render.
- [x] Beta 203: graça do pensamento do bot (1,0 s nos tres
  caminhos), minimo medido (1 ms) e par completo da fila
  ranqueada (2) nomeados em blueprints/game.py, mesmos valores
  e AST normalizado identico desde a Beta 185 (300#100
  parcial); mate de longe na fileira do rei precificado na
  avaliacao/minerais (PRECISION_VERSION 68; dama b2-a1 e a
  descoberta do bispo na coluna a: material 1200/1130 -> mate
  em 2, espelhos -9980; segundo defensor e quieto sem mate nao
  disparam); versoes beta203 alinhadas e auditoria estrutural
  BBB de aria-labelledby/aria-controls existentes (31
  referencias, 27 tokens, 0 mortos) (300#300 parcial, sem
  mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta203_backend.py,
  test_beta203_eval.py, test_beta203_frontend.py.
- [ ] Beta 203: testar em aparelho real (visual inalterado,
  mate de longe na avaliacao) e PostgreSQL no Render.

- [x] Beta 205: espera do bot pendente (1000 ms nos dois
  caminhos) e prefixo de FEN (32 caracteres nos dois
  fatiamentos; substr do SQL literal de proposito)
  nomeados em blueprints/game.py, mesmos valores e AST
  normalizado identico desde a Beta 185 (300#100 parcial);
  mate de longe na diagonal do rei precificado na
  avaliacao/minerais (PRECISION_VERSION 70; dama a8-c8 e a
  descoberta do cavalo d2: material parado -> mate em 2,
  espelhos -9980; segundo defensor e quietos sem mate nao
  disparam); versoes beta205 alinhadas e auditoria
  estrutural DDD de classes literais de classList
  existentes (395 referencias, 61 distintas, 0 mortas fora
  as 5 utilitarias do Tailwind em runtime) (300#300
  parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta205_backend.py,
  test_beta205_eval.py, test_beta205_frontend.py.
- [ ] Beta 205: testar em aparelho real (visual inalterado,
  mate de longe na diagonal na avaliacao) e PostgreSQL no
  Render.

- [x] Beta 206: divisor ms->s (1000.0 nos 6 usos de
  conversao do pensamento do bot, credito de lag e
  desconto do resgate) nomeado em blueprints/game.py,
  mesmo valor e AST normalizado identico desde a Beta 185
  (300#100 parcial); mate de cavalo ao capturar o defensor
  do anel do rei precificado na avaliacao/minerais
  (PRECISION_VERSION 71; torre b1xb5: 1350 -> mate em 2,
  espelho -9980; segundo defensor e quietos sem mate nao
  disparam); versoes beta206 alinhadas e auditoria
  estrutural EEE de variaveis CSS var() existentes (55
  referencias, 32 usadas == 32 definidas, 0 mortas, 0
  orfas) (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta206_backend.py,
  test_beta206_eval.py, test_beta206_frontend.py.
- [ ] Beta 206: testar em aparelho real (visual inalterado,
  mate de cavalo na avaliacao) e PostgreSQL no Render.

- [x] Beta 207: campos do FEN comparados (4 nos 4
  fatiamentos), cursor do chat (2147483647) e tamanho do
  icone da analise importada (4 nas 2 validacoes) nomeados
  em blueprints/game.py, mesmos valores e AST normalizado
  identico desde a Beta 185 (300#100 parcial); mate de longe
  de deslizante distante precificado tambem em candidato ja
  relevante pela zona na avaliacao/minerais
  (PRECISION_VERSION 72; cavalo e5d7/torre h1h8 e dama
  a4b4/bispo e2h5 precificados pelas respostas 720/-330,
  espelho -540; segundo defensor e quietos sem mate nao
  disparam); versoes beta207 alinhadas e auditoria
  estrutural FFF de classes literais de className existentes
  (63 atribuicoes, 104 tokens, 0 mortas fora 6 excecoes
  pinadas) (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta207_backend.py,
  test_beta207_eval.py, test_beta207_frontend.py.
- [ ] Beta 207: testar em aparelho real (visual inalterado,
  mate de longe na avaliacao) e PostgreSQL no Render.

- [x] Beta 208: teto do tempo medido pelo cliente no lance
  (3600000 ms) e teto do history_len do poll (100000)
  nomeados em blueprints/game.py, e o teto de percentual da
  analise importada reusado no _number da accuracy avulsa
  (era literal 100), mesmos valores e AST normalizado
  identico desde a Beta 185 (300#100 parcial); mate
  descoberto por peca entre deslizante propria e o rei
  precificado tambem quando a peca que sai nao ataca
  zona/linha nenhuma na avaliacao/minerais
  (PRECISION_VERSION 73; cavalo b8 sai da fileira da torre
  a8 e fecha mate em g8, 9980; espelho -9980 ponta a ponta;
  segundo bloqueador e quietos sem mate nao disparam);
  versoes beta208 alinhadas e auditoria estrutural GGG de
  ids referenciados pelo JS existentes (365 referencias,
  0 mortas fora os 5 criados em runtime) (300#300 parcial,
  sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta208_backend.py,
  test_beta208_eval.py, test_beta208_frontend.py.
- [ ] Beta 208: testar em aparelho real (visual inalterado,
  mate descoberto na avaliacao) e PostgreSQL no Render.

- [x] Beta 209: limiar de erro de servidor (500) e
  tamanhos de token do convidado (9), da lease do bot (8)
  e do savepoint das missoes (6) nomeados em
  blueprints/game.py, mesmos valores e AST normalizado
  identico desde a Beta 185 (300#100 parcial); promocao
  de peao precificada na ameaca de mate quieto nos dois
  lados do limite documentado — peao que pousa na setima
  com promocao nas linhas do rei entra na relevancia e
  peoes de quem moveu sempre geram o mate na copia
  (PRECISION_VERSION 74; a7-a8=D contra rei em g8 vale
  9980 pelas respostas, espelhos -9980; promocao
  bloqueada e setima sem linhas nao disparam; custo sem
  mudanca medida); versoes beta209 alinhadas e auditoria
  estrutural HHH de seletores #id do CSS existentes
  (117 seletores, 4 mortos travados por nome) (300#300
  parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta209_backend.py,
  test_beta209_eval.py, test_beta209_frontend.py.
- [ ] Beta 209: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 210: assinatura FNV-1a do historico (offset/primo/
  mascara de 32 bits) e cooldown do empate apos recusa (2
  meios-lances) nomeados em blueprints/game.py, mesmos
  valores e AST normalizado identico desde a Beta 185
  (300#100 parcial); peao ja na setima fileira relativa com
  promocao nas linhas do rei liga a copia do mate quieto
  mesmo com candidato irrelevante (PRECISION_VERSION 75;
  cavalo b1-c3 com peao em a7 vale 9980 pelas respostas,
  espelho -9980; promocao bloqueada, fora das linhas, so na
  sexta e interposicao em e8 nao disparam; custo medido
  +0,011 ms/chamada na amostra seed 210); versoes beta210
  alinhadas e auditoria estrutural III de destinos de
  label/aria existentes (37 destinos, 0 faltando) (300#300
  parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta210_backend.py,
  test_beta210_eval.py, test_beta210_frontend.py.
- [ ] Beta 210: testar em aparelho real (visual inalterado,
  promocao na avaliacao) e PostgreSQL no Render.

- [x] Beta 211: tamanho do sorteio do empate contra bot
  (GAME_BOT_DRAW_DIGEST_BYTES = 1) nomeado em
  blueprints/game.py, mesmo valor e AST normalizado
  identico desde a Beta 185 (300#100 parcial); peao de
  quem moveu na sexta fileira relativa com promocao nas
  linhas do rei liga a copia do mate quieto mesmo com
  candidato irrelevante (PRECISION_VERSION 76; cavalo
  g1-h3 com peao em b6 vale 9980 pelas respostas e ponta
  a ponta, espelho -9980; so na quinta, bloqueado, fora
  das linhas e sem mate nao disparam); versoes beta211
  alinhadas e auditoria estrutural IV de handlers inline
  existentes (268 atributos, 148 funcoes, 0 faltando)
  (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta211_backend.py,
  test_beta211_eval.py, test_beta211_frontend.py.
- [x] Beta 212: casas decimais do relogio exibido no payload
  (GAME_CLOCK_DISPLAY_DECIMALS = 1) nomeadas em
  blueprints/game.py, mesmo valor e AST normalizado
  identico desde a Beta 185 (300#100 parcial); peao de
  quem moveu na quinta fileira relativa com promocao nas
  linhas do rei liga a copia do mate quieto mesmo com
  candidato irrelevante (PRECISION_VERSION 77; cavalo
  g1-h3 com peao em a5 vale 9980 pelas respostas, espelho
  -9980 pelas respostas e ponta a ponta; so na quarta,
  bloqueado, fora das linhas e sem mate nao disparam);
  versoes beta212 alinhadas e auditoria estrutural V de
  assets locais existentes (14 do template + 45 do SW)
  (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta212_backend.py,
  test_beta212_eval.py, test_beta212_frontend.py.
- [ ] Beta 212: testar em aparelho real (visual inalterado,
  avanco de peao na avaliacao) e PostgreSQL no Render.

- [x] Beta 213: casas decimais dos relogios gravados por
  item do historico (GAME_HISTORY_CLOCK_DECIMALS = 3, os
  10 round(..., 3) restantes das rotas) nomeadas em
  blueprints/game.py, mesmo valor (300#100 parcial; AST
  normalizado retravado com prova de 1 no — o uso
  pre-existente na normalizacao vira o literal 3 no dump);
  peao de quem moveu na quarta fileira relativa com
  promocao nas linhas do rei liga a copia do mate quieto
  mesmo com candidato irrelevante (PRECISION_VERSION 78;
  cavalo g1-h3 com peao em a4 vale 9980 pelas respostas e
  ponta a ponta, espelho -9980; so na terceira, bloqueado,
  fora das linhas e sem mate nao disparam); versoes beta213
  alinhadas e auditoria estrutural VI de nome acessivel
  dos botoes estaticos (284 botoes; so ui-dialog-cancel/
  ui-dialog-ok nascem vazios, texto definido em runtime)
  (300#300 parcial, sem mudanca visual).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta213_backend.py,
  test_beta213_eval.py, test_beta213_frontend.py.
- [ ] Beta 213: testar em aparelho real (visual inalterado,
  avanco de peao na avaliacao) e PostgreSQL no Render.

- [x] Beta 214: divisor do ritmo inicial do orcamento de
  lag (GAME_LAG_SECONDS_PER_MINUTE = 60.0) nomeado em
  blueprints/game.py, mesmo valor (300#100 parcial; AST
  normalizado identico ao travado desde a Beta 213);
  peao de quem moveu na terceira fileira relativa com
  promocao nas linhas do rei liga a copia do mate quieto
  mesmo com candidato irrelevante (PRECISION_VERSION 79;
  cavalo g1-h3 com peao em a3 vale 9980 pelas respostas e
  ponta a ponta, espelho -9980; so na segunda, bloqueado,
  fora das linhas e sem mate nao disparam); botao Tempos
  no painel lateral da partida (padrao desligado, sem
  poluir) mostrando por lance o tempo gasto e o relogio
  restante ao jogar, dos relogios gravados no historico,
  nos 7 idiomas; versoes beta214 alinhadas e auditoria
  estrutural VII de alt em toda <img> real (32)
  (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta214_backend.py,
  test_beta214_eval.py, test_beta214_frontend.py.
- [ ] Beta 214: testar em aparelho real (painel de tempos
  e avaliacao) e PostgreSQL no Render.

- [x] Beta 215: piso de meios-lances das moedas contra bot
  (GAME_BOT_COINS_MIN_PLIES = 10) nomeado em
  blueprints/game.py, mesmo valor (300#100 parcial; AST
  normalizado identico ao travado desde a Beta 213);
  peao de quem moveu na segunda fileira relativa com
  promocao nas linhas do rei liga a copia do mate quieto
  mesmo com candidato irrelevante (PRECISION_VERSION 80;
  cavalo g1-h3 com peao em a2 vale 9980 pelas respostas e
  ponta a ponta, espelho -9980; so na primeira, bloqueado,
  fora das linhas e sem mate nao disparam); versoes
  beta215 alinhadas e auditoria estrutural VIII de href
  nao vazio em todo <a> (6) (300#300 parcial). CAPTCHA
  fora de escopo por decisao de Gabriel em 2026-12-12.
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta215_backend.py,
  test_beta215_eval.py, test_beta215_frontend.py.
- [ ] Beta 215: testar em aparelho real (visual inalterado,
  avanco de peao na avaliacao) e PostgreSQL no Render.

- [x] Beta 216: escala de expectativa de Elo (teto 400.0) e
  K FIDE (limiar 2400, K 10/20) nomeados em core/rating.py,
  mesmos valores (300#100 parcial, agora em core/*; fronteiras
  2399/2400 e clamp conferidos); cavalo de quem moveu ja
  pronto para o salto do mate no anel do rei (casa vazia do
  anel apoiada por outra peca de quem moveu e sem ataque do
  adversario) liga a copia do mate quieto mesmo com
  candidato irrelevante (PRECISION_VERSION 81; rei h1-g1 com
  cavalo e4 pronto para d6# precificado 9980 pelas respostas,
  espelho -9980 ponta a ponta; sem apoio, casa ocupada,
  casa defendida e cavalo longe nao disparam); versoes
  beta216 alinhadas e auditoria estrutural IX de rel=noopener
  em toda ancora target=_blank (5) (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta216_backend.py,
  test_beta216_eval.py, test_beta216_frontend.py.
- [ ] Beta 216: testar em aparelho real (visual inalterado,
  salto de cavalo na avaliacao) e PostgreSQL no Render.

- [x] Beta 217: rating inicial (400) nomeado em core/rating.py
  (INITIAL_RATING, mesmo valor; rating 0/negativo/texto e
  adversario 0 curam para 400 pelo nome, conferido lado a
  lado) (300#100 parcial, agora em core/*); deslizante de
  quem moveu ja pronta para o mate na zona de perigo (casa
  vazia da zona apoiada por outra peca de quem moveu e sem
  ataque do adversario) liga a copia do mate quieto mesmo
  com candidato irrelevante (PRECISION_VERSION 82; torre
  e1 pronta para Te8# precificada 9980 pelas respostas,
  espelho -9980 ponta a ponta; sem apoio, casa ocupada,
  casa defendida e deslizante longe nao disparam);
  versoes beta217 alinhadas e auditoria estrutural X de id
  em todo <input> do template (42) (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta217_backend.py,
  test_beta217_eval.py, test_beta217_frontend.py.
- [ ] Beta 217: testar em aparelho real (visual inalterado,
  mate da torre na avaliacao) e PostgreSQL no Render.

- [x] Beta 218: curas de rating 400 do resto de
  core/rating.py nomeadas (INITIAL_RATING da Beta 217 em
  liquidações, perfis e resumo, mesmo valor; os
  COALESCE(rating, 400) do SQL seguem literais de
  propósito) (300#100 parcial, agora em core/*);
  deslizante de quem moveu ja pronta para o mate nas
  linhas do rei (casa vazia da fileira/coluna/diagonal
  apoiada por outra peca de quem moveu e sem ataque do
  adversario) liga a copia do mate quieto mesmo com
  candidato irrelevante (PRECISION_VERSION 83; torre a1
  pronta para Ta8# precificada 9980 pelas respostas,
  espelho -9980 ponta a ponta; sem apoio, casa ocupada,
  casa defendida e cavalo pronto para as linhas nao
  disparam); versoes beta218 alinhadas e auditoria
  estrutural XI de id em todo <select> real (15) e
  <textarea> (4) do template (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta218_backend.py,
  test_beta218_eval.py, test_beta218_frontend.py.
- [ ] Beta 218: testar em aparelho real (visual inalterado,
  mate da torre nas linhas na avaliacao) e PostgreSQL no
  Render.

- [x] Beta 219: timeout padrao de 10 s do motor nomeado
  em core/engine.py (ENGINE_DEFAULT_TIMEOUT_SECONDS no
  aquecimento e na criacao avulsa, 8 usos, mesmo valor; a
  formula de Elo e o wait_timeout de 2 s seguem literais de
  proposito) (300#100 parcial, agora em core/*);
  cavalo de quem moveu ja pronto para a casa das linhas do
  rei (casa vazia da fileira/coluna/diagonal apoiada por
  outra peca de quem moveu e sem ataque do adversario)
  liga a copia do mate quieto mesmo com candidato
  irrelevante (PRECISION_VERSION 84; cavalo d5 pronto para
  Nb4# descoberto precificado 9980 pelas respostas,
  espelho -9980 ponta a ponta; sem apoio, casa ocupada,
  casa defendida e cavalo longe nao disparam); versoes
  beta219 alinhadas e auditoria estrutural XII de
  aria-hidden em todo <svg> inline do template (34)
  (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta219_backend.py,
  test_beta219_eval.py, test_beta219_frontend.py.
- [ ] Beta 219: testar em aparelho real (visual inalterado,
  mate descoberto do cavalo na avaliacao) e PostgreSQL no
  Render.

- [x] Beta 220: espera padrao de 2 s por vaga no pool do
  motor nomeada em core/engine.py
  (ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS no padrao, no
  saneamento e no ramo nao-rapido do bot, mesmo valor; o
  ramo rapido de 0,25 s segue literal de proposito)
  (300#100 parcial, agora em core/*);
  peao de quem moveu ja pronto para avancar para a casa
  das linhas do rei (casa de avanco vazia na
  fileira/coluna/diagonal) liga a copia do mate quieto
  mesmo com candidato irrelevante (PRECISION_VERSION 85;
  peao a4 pronto para a5# contra o rei b6 precificado
  9980 pelas respostas, espelho -9980 ponta a ponta;
  avanco bloqueado, peao longe das linhas e avanco sem
  mate nao disparam); versoes beta220 alinhadas e
  auditoria estrutural XIII de tabindex 0/-1 em todo
  tabindex estatico do template (15) (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta220_backend.py,
  test_beta220_eval.py, test_beta220_frontend.py.
- [ ] Beta 220: testar em aparelho real (visual inalterado,
  avanco do peao na avaliacao) e PostgreSQL no Render.

- [x] Beta 221: espera rapida de 0,25 s por vaga no pool
  do motor nomeada em core/engine.py
  (ENGINE_WAIT_TIMEOUT_FAST_SECONDS no ramo rapido do
  lance do bot, mesmo valor; a espera padrao de 2 s segue
  a constante da Beta 220) (300#100 parcial, agora em
  core/*);
  peao de quem moveu na fileira inicial ja pronto para o
  avanco duplo para a casa das linhas do rei (casa do meio
  e casa do destino vazias na fileira/coluna/diagonal)
  liga a copia do mate quieto mesmo com candidato
  irrelevante (PRECISION_VERSION 86; peao a2 pronto para
  a4# contra o rei b5 precificado 9980 pelas respostas,
  espelho -9980 ponta a ponta; avanco duplo bloqueado no
  meio, peao longe das linhas e avanco sem mate nao
  disparam; nas brancas o ponta a ponta segue no material
  pelo teto de 2 ameacas); versoes beta221 alinhadas e
  auditoria estrutural XIV dos 12 valores ARIA travados
  nos 106 roles estaticos do template (300#300 parcial).
  MELHORIAS_500 443/57; MELHORIAS_300 253/47.
  Evidencia: tests/test_beta221_backend.py,
  test_beta221_eval.py, test_beta221_frontend.py.
- [ ] Beta 221: testar em aparelho real (visual inalterado,
  avanco duplo do peao na avaliacao) e PostgreSQL no
  Render.
- [x] Beta 223 (foco novo): bateria fixa de benchmark da
  avaliacao (tests/test_beta223_eval.py) — mate em 1 x2, dama
  pendurada salva, recaptura obvia melhor lance, captura de
  torre, promocao, mate em 2 por xeque forcado (mate=2),
  afogamento e livro (inicial + Morphy C70) com esperado
  provavel pelas regras; limites documentados e travados
  (Greek gift so no SEE-lite na heuristica, garfo sob o
  teto no material), conferidos contra Stockfish 16
  profundo local;
  ferramenta offline tools/eval_benchmark.py (heuristica x
  Stockfish profundo local, sem binario avisa e nao inventa
  numero); imagem base do Dockerfile pinada por digest
  sha256 (500#93 fechado); actions dos workflows pinadas por
  SHA com versao em comentario (500#95/#414 fechados;
  #92/#94/#413 parciais honestos); PRECISION_VERSION 87 sem
  mudanca de padrao. MELHORIAS_500 446/54; MELHORIAS_300
  253/47. Evidencia: tests/test_beta223_backend.py,
  test_beta223_eval.py.
- [ ] Beta 223: testar em aparelho real (visual inalterado;
  pins de infra so valem no proximo build/deploy) e
  PostgreSQL no Render.

## Beta 224 (rodada agendada 16:22, foco novo)

- [x] Avaliacao/benchmark: bateria ampliada de 9 para 13
  posicoes provaveis pelas regras (promocao com mate em 1 nas
  duas cores, mate afogado Nf7#, Qg7#, en passant nas duas
  cores, livro Najdorf B90) em tests/test_beta224_eval.py e
  tools/eval_benchmark.py; 0 divergencias, nenhum padrao novo,
  PRECISION_VERSION 87 mantida; limites Greek gift/garfo
  seguem documentados da Beta 223.
- [x] Motor (500#354 fechado): metricas do pool (espera, busy,
  criados, descartados, devolvidos, falhas de encerramento) em
  core/engine.py com snapshot engine_pool_metrics() e log de
  busy com retrato; /health publico segue minimo (Beta 138).
  Evidencia: tests/test_beta224_engine.py.
- [x] Motor (500#357 fechado): motor travado no meio da busca e
  morto (terminate/kill), slot liberado, contador de criados
  de volta ao base, zero processos filhos vazados; fluxo
  saudavel devolve ao pool. Evidencia: tests/test_beta224_engine.py.
- [x] Dependencias (500#91/#411 parcial): requirements.lock.txt
  pinado (21 pacotes) + scripts/check_lockfile.py no CI;
  hashes sob Python 3.14 pendentes e registrados.
- [x] MELHORIAS_500 448/52 (354 e 357 fechados; 91/411
  parciais); MELHORIAS_300 253/47 (0 fechados).
- [ ] Beta 224: testar em aparelho real (visual inalterado) e
  PostgreSQL no Render; conferir no CI o passo novo do
  lockfile no primeiro push.

## Beta 225 (rodada agendada 16:32, foco novo)

- [x] Avaliacao/benchmark: bateria ampliada de 13 para 18
  posicoes provaveis pelas regras (mate en passant e espelho,
  roque descoberto O-O e espelho, afogado em 2 Qg8+ e espelho,
  promocao a cavalo mate e espelho, armadilha de afogamento
  cp 0 e espelho) em tests/test_beta225_eval.py e
  tools/eval_benchmark.py; mate verificado pelas regras com
  python-chess antes de cobrar da heuristica; 0 divergencias,
  nenhum padrao novo, PRECISION_VERSION 87 mantida; limites
  Greek gift/garfo seguem documentados da Beta 223.
- [x] Analise (500#380 fechado): analise de partida inteira
  cancelavel — evento por partida registrado na rota e
  conferido por analyze_game antes de cada posicao (1a passada
  e refinamento) via is_cancelled/AnalysisCancelled; novo
  POST /game/<id>/analysis/cancel (so jogador, idempotente,
  com rate limit); cancelada responde 499 analysis_cancelled
  sem gravar cache e libera trava+slot na hora; frontend usa
  AbortController + cancelamento com keepalive ao fechar a
  revisao, abrir outra partida, disparar nova analise ou
  fechar a pagina (pagehide, com guarda p/ bfcache/pageshow).
  Evidencia: tests/test_beta225_backend.py.
- [x] MELHORIAS_500 449/51 (380 fechado); MELHORIAS_300
  253/47 (0 fechados).
- [ ] Beta 225: testar em aparelho real (cancelar a analise ao
  sair da revisao nao pode travar nem perder o botao Avaliar)
  e PostgreSQL no Render.

## Beta 226 (rodada agendada 16:52, foco novo)

- [x] Avaliacao/benchmark: bateria fixa rerodada (tools/
  eval_benchmark.py --strict: 18/18, 0 divergencias provaveis
  pelas regras; sem binario Stockfish local nesta VM, a
  comparacao profunda segue pulada com aviso, como nas Betas
  223-225). Nenhum padrao novo entrou: PRECISION_VERSION 87
  mantida; limites Greek gift e garfo sob o teto seguem
  documentados/travados.
- [x] Livro de aberturas (500#406 fechado): reconstruido dos
  TSVs CC0 de lichess-org/chess-openings no commit fixado
  48a8c0e733facfdc9a3723fe882e51ec28014074 via
  tools/build_opening_book.py --source-commit; conteudo
  identico ao anterior (7982 linhas de posicao, 3865 nomeadas,
  0 diferencas) — o .gz novo so ganha commit_fonte no
  cabecalho; BOOK_SOURCE.source_commit e _EXPECTED_SHA256
  (4809f843...) atualizados juntos. Evidencia:
  tests/test_beta226_book.py.
- [x] Metricas (500#220 parcial): contadores por area em
  core/metrics.py (record_counter/counters_snapshot, lista
  fechada, sem PII, nunca levantam) nos pontos centrais —
  engine_fallback (analysis 2 + engine 3), settlement_lost
  (rating 4), engine_busy (pool 2), rate_limit (security 1),
  farm_guard (anti-farm do par 1/liquidacao). Segue aberto:
  busy do banco sem contador proprio (busy_timeout absorve,
  sem ponto unico). Evidencia: tests/test_beta226_metrics.py.
- [x] MELHORIAS_500 450/50 (406 fechado); MELHORIAS_300
  253/47 (0 fechados).
- [ ] Beta 226: push/deploy/teste em aparelho real do Gabriel
  (visual inalterado; livro de aberturas com proveniencia
  registrada) e PostgreSQL no Render.

## Beta 227 (rodada agendada 17:12, foco novo)

- [x] Avaliacao/benchmark: bateria ampliada de 18 para 23
  posicoes provaveis pelas regras (peao descobre torre mate
  exd3, promocao captura mate dxc8=Q, promocao captura torre
  mate dxe8=Q, peao empurra mate g7, peao toma dama pendurada
  cp 100) em tests/test_beta227_eval.py e
  tools/eval_benchmark.py; mate verificado pelas regras com
  python-chess antes de cobrar da heuristica, espelhos das
  pretas travados; 0 divergencias, nenhum padrao novo,
  PRECISION_VERSION 87 mantida; limites Greek gift/garfo
  seguem documentados/travados. Comparacao profunda com
  Stockfish pulada (sem binario nesta VM), como nas Betas
  223-226.
- [x] Metricas/banco (500#220 fechado): contador db_busy em
  core/metrics.py registrado no funil get_db (core/db.py) —
  erro com locked/busy/deadlock/lock-timeout subindo pelo
  funil (corpo ou commit, 1 por erro) conta; erro comum e
  fechamento proprio nao contam; erro sobe intacto.
  Evidencia: tests/test_beta227_backend.py (teste da Beta 226
  repinado com o tipo novo).
- [x] CI/seguranca (500#92 fechado): gitleaks no CI via
  binario oficial v8.30.1 pinado pelo sha256 conferido no
  release (551f6fc8...), detect com --redact; allowlist
  estreita em .gitleaks.toml (senha-forte-<beta> das fixtures,
  ci-only-secret, capybara_test). Varredura local da arvore
  com a config: 0 achados. As outras pernas (Dependabot,
  pip-audit+SBOM, CodeQL Python+JS) ja existiam. Nota: o
  detect do CI varre o historico do repositorio que Gabriel
  pusheia; achado antigo legitimo se trata com fingerprint
  em .gitleaksignore (nao verificavel daqui).
  Evidencia: tests/test_beta227_infra.py.
- [x] MELHORIAS_500 452/48 (92 e 220 fechados);
  MELHORIAS_300 253/47 (0 fechados).
- [ ] Beta 227: push/deploy/teste em aparelho real do Gabriel
  (visual inalterado) e PostgreSQL no Render.

## Beta 230 (rodada agendada 18:22, prioridade Kids/ABC)

- [x] Modo Kids (4-10 anos) na aba Estudos: seção própria com
  tema alegre, guia capivara em SVG animado (balão de fala, sem
  emoji), lições jogáveis de peão corajoso, cavalo pula-pula e
  torre da reta (pegar doces, capturar pecinha), mapa de fases
  com estrelas e desbloqueio sequencial (pode rever), modo
  livre com seletor de peça, som suave opcional com botão de
  desligar, "ouvir" a instrução (speechSynthesis quando
  disponível), alvos grandes e prefers-reduced-motion.
  Progresso salvo por conta no aparelho. Sem chat, sem links,
  sem compras e sem ranking. Bispo/dama/rei como fases
  "em breve" (próximas fatias). Evidência:
  tests/test_beta230_learning.py.
- [x] ABC do Xadrez (12-60+) na aba Estudos: curso interativo
  com 8 capítulos (tabuleiro/coordenadas, peão, torre, cavalo,
  bispo, dama, rei e mate simples dama+rei), cada um com
  demonstração animada no tabuleiro (seta e peça percorrendo o
  caminho) e exercício de fazer o lance com feedback imediato
  e dica progressiva; check por capítulo salvo por conta;
  pode pular/rever. Roque, en passant, promoção, valores e
  trocas, princípios de abertura, táticas, mate do pastor,
  finais, notação e relógio listados como "em breve" (próximas
  fatias). Correção de Gabriel (18:33): os dois em Estudos,
  não na aba Escudo — nenhum cartão nos Clubes.
  Evidência: mesmo teste (exercícios conferidos por
  python-chess, mate b7 mate de verdade).
- [x] Textos novos nos 7 idiomas (pt/en/es/fr/ru/de/hi) nos
  dois módulos, com retradução na troca de idioma; módulos
  lazy como Estudos (lobby não baixa nada até abrir); sem
  polling novo, sem rota nova, jogo normal intacto.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 230: push/deploy/teste em aparelho real do Gabriel
  (Modo Kids e ABC novos; conferir visual/toque) e PostgreSQL
  no Render. Faltam nas próximas fatias: fases Kids de
  bispo/dama/rei, xeque/mate simples no Kids e capítulos do
  ABC listados como em breve.

## Beta 231 (rodada agendada 18:54, prioridade Kids/ABC)

- [x] Modo Kids fatia 2 (4-10 anos) na aba Estudos: bispo,
  dama e rei deixam de ser "em breve" e viram fases jogáveis
  (Bispo Diagonal, Dama Poderosa, Rei Protegido) — pegar
  doces no caminho da peça e capturar a pecinha, mesmo mapa
  de fases com estrelas, desbloqueio sequencial, som opcional
  e "ouvir" da fatia 1. Caminhos e capturas provados legais
  com python-chess. Evidência:
  tests/test_beta231_learning.py (+ test_beta230_learning.py
  atualizado para as seis lições).
- [x] Textos das três lições novas nos 7 idiomas
  (pt/en/es/fr/ru/de/hi); sem polling novo, sem rota nova,
  jogo normal intacto; regra CSS do toast em modo foco
  preservada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 231: push/deploy/teste em aparelho real do Gabriel
  (fases novas do Kids; conferir visual/toque) e PostgreSQL
  no Render. Faltam: xeque/mate simples, memória e diploma no
  Kids; capítulos "em breve" do ABC; +4 idiomas (zh-CN, ar,
  uk, tr) pedidos por Gabriel em 2026-12-12 18:35.

## Beta 232 (rodada agendada 19:18, prioridade Kids/ABC)

- [x] Modo Kids fatia 3 (4-10 anos) na aba Estudos: xeque
  simples e xeque-mate simples viram fases jogáveis no fim do
  mapa (Xeque com a Dama: dama ataca o rei preto em e8 de
  longe, doces em d5/h5 marcam o caminho, rei nunca é
  capturado — guarda no clique com dica gentil; Xeque-Mate!:
  dama b6->b7# com rei branco em c7 fechando o canto). Mesmo
  mapa de fases com estrelas, desbloqueio sequencial, som
  opcional e "ouvir". Xeque (não mate) e mate provados com
  python-chess antes de entrar. Evidência:
  tests/test_beta232_learning.py (+ test_beta230/231
  atualizados para as oito lições).
- [x] Textos das duas lições e das mensagens de xeque/mate
  nos 7 idiomas (pt/en/es/fr/ru/de/hi); sem polling novo, sem
  rota nova, jogo normal intacto; regra CSS do toast em modo
  foco preservada. Benchmark da avaliação (--strict) 34/34
  sem divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 232: push/deploy/teste em aparelho real do Gabriel
  (fases de xeque/mate do Kids; conferir visual/toque) e
  PostgreSQL no Render. Faltam: memória das peças e diploma
  no Kids; capítulos "em breve" do ABC; +4 idiomas (zh-CN,
  ar, uk, tr) pedidos por Gabriel em 2026-12-12 18:35.

## Beta 233 (rodada agendada 19:30, prioridade Kids/ABC)

- [x] ABC do Xadrez fatia 2 na aba Estudos: roque (rei e1->g1,
  torre h1->f1), en passant (peão e5xd6, peão capturado sai
  de d5) e promoção (peão e7->e8 vira dama) viram capítulos
  jogáveis depois do mate simples, com demo animada, exercício
  com dica progressiva e check por capítulo. Os três lances
  provados legais com python-chess antes de entrar (roque
  exige direitos de roque no FEN de teste). Os três saíram da
  lista "em breve" do curso. Evidência:
  tests/test_beta233_learning.py (+ test_beta230/231/232
  repinados para a versão nova).
- [x] Correção no ABC: ao concluir um capítulo, a peça saía
  da origem no destino mas continuava desenhada na origem
  (duplicada no tabuleiro). Agora a origem é apagada ao
  concluir; provado estruturalmente no teste novo.
- [x] Textos dos três capítulos nos 7 idiomas
  (pt/en/es/fr/ru/de/hi); sem polling novo, sem rota nova,
  jogo normal intacto; regra CSS do toast em modo foco
  preservada. Benchmark da avaliação (--strict) 34/34 sem
  divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 233: push/deploy/teste em aparelho real do Gabriel
  (capítulos de roque/en passant/promoção do ABC; conferir
  visual/toque) e PostgreSQL no Render. Faltam: memória das
  peças e diploma no Kids; capítulos "em breve" do ABC; +4
  idiomas (zh-CN, ar, uk, tr) pedidos por Gabriel em
  2026-12-12 18:35.

## Beta 234 (rodada agendada 19:45, prioridade Kids/ABC)

- [x] Modo Kids fatia 4 na aba Estudos: jogo da memória das
  peças (12 cartas, 6 pares — cada peça exatamente duas
  vezes, ordem fixa provada no teste) e diploma em SVG
  desenhado ao completar o mapa (guarda dupla: botão e
  render só abrem com todas as fases feitas). Par errado
  volta sozinho com guarda de identidade do timer; sem
  cronômetro, pontos ou ranking. Evidência:
  tests/test_beta234_learning.py (+ 230/231/232/233
  repinados para a versão nova).
- [x] Textos da memória e do diploma nos 7 idiomas
  (pt/en/es/fr/ru/de/hi); sem polling novo, sem rota nova,
  jogo normal intacto; regra CSS do toast em modo foco
  preservada. Benchmark da avaliação (--strict) 34/34 sem
  divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 234: push/deploy/teste em aparelho real do Gabriel
  (memória e diploma do Kids; conferir visual/toque) e
  PostgreSQL no Render. Faltam: capítulos "em breve" do ABC
  (valor das peças, aberturas, táticas, mate do pastor,
  finais, notação, relógio); +4 idiomas (zh-CN, ar, uk, tr)
  pedidos por Gabriel em 2026-12-12 18:35.

## Beta 235 (rodada agendada 19:57, prioridade Kids/ABC)

- [x] ABC do Xadrez fatia 3 na aba Estudos: Valor das peças e
  trocas (peão 1, cavalo/bispo 3, torre 5, dama 9; exercício
  captura a dama preta solta) e Princípios de abertura (centro,
  desenvolver peças, roque; exercício desenvolve o cavalo para
  f3). Lances provados legais com python-chess no teste.
  Evidência: tests/test_beta235_learning.py (+ 230-234
  repinados para a versão nova).
- [x] Narração do Modo Kids melhorada (pedido de Gabriel
  2026-12-12 19:47): escolha automática da melhor voz do
  aparelho por idioma (preferindo naturais/neurais), ritmo por
  idioma, uma fala por frase com pausa na pontuação, cancelamento
  da fala anterior; fallback para a voz padrão do aparelho.
- [x] Textos dos dois capítulos nos 7 idiomas (pt/en/es/fr/ru/de/hi);
  sem polling novo, sem rota nova, jogo normal intacto; regra CSS
  do toast em modo foco preservada. Benchmark da avaliação
  (--strict) 34/34 sem divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [x] ABC do Xadrez fatia 4 na aba Estudos: Garfo (Nc7+ ataca
  o rei em e8 e a torre em a8), Cravada (Bb5 prende o cavalo
  de c6 ao rei em e8, sem lance legal) e Espeto (Re4+ expõe a
  dama em e8 atrás do rei em e6). Lances provados legais com
  python-chess no teste. Evidência:
  tests/test_beta236_learning.py (+ 230-235 repinados).
- [x] Demo dos capítulos do ABC sem duplicar: a peça sai da
  origem ao percorrer o caminho (bug reproduzido por probe
  Node: duas imagens da peça no último passo; corrigido e
  travado no teste da Beta 236).
- [x] Textos dos três capítulos nos 7 idiomas (pt/en/es/fr/ru/de/hi);
  sem polling novo, sem rota nova, jogo normal intacto; regra CSS
  do toast em modo foco preservada. Benchmark da avaliação
  (--strict) 34/34 sem divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 236: push/deploy/teste em aparelho real do Gabriel
  (capítulos de garfo/cravada/espeto do ABC e o demo sem
  duplicar; conferir visual/toque) e PostgreSQL no Render.
  Faltam: capítulos "em breve" do ABC (mate do pastor e defesa,
  finais simples, notação, relógio); +4 idiomas (zh-CN, ar RTL,
  uk, tr) pedidos por Gabriel em 2026-12-12 18:35.

- [x] ABC do Xadrez fatia 5 na aba Estudos: Mate do pastor
  (Qh5xf7# com o bispo de c4 defendendo f7 e a dama preta
  ocupando d8), Como defender o mate do pastor (Qd8-f6
  protege f7; Qxf7+ deixa de ser mate) e Finais simples
  (peão passado e6-e7 com o rei em e4 ajudando). Lances
  provados legais com python-chess no teste. Evidência:
  tests/test_beta237_learning.py (+ 230-236 repinados).
- [x] Textos dos três capítulos nos 7 idiomas (pt/en/es/fr/ru/de/hi);
  sem polling novo, sem rota nova, jogo normal intacto; regra CSS
  do toast em modo foco preservada. Benchmark da avaliação
  (--strict) 34/34 sem divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 237: push/deploy/teste em aparelho real do Gabriel
  (capítulos de mate do pastor, defesa e finais do ABC;
  conferir visual/toque) e PostgreSQL no Render.
  Faltam: capítulos "em breve" do ABC (notação, relógio);
  +4 idiomas (zh-CN, ar RTL, uk, tr) pedidos por Gabriel em
  2026-12-12 18:35.

- [x] ABC do Xadrez fatia 6 na aba Estudos: Notação dos lances
  (letra da peça + destino; Cf3/Nf3, x captura, + xeque, # mate;
  exercício g1-f3) e Relógio e etiqueta (e2-e4 e passa a vez;
  tempo acabado perde salvo mate impossível; etiqueta completa).
  Lances provados legais com python-chess (SAN Nf3/e4) no teste.
  Evidência: tests/test_beta238_learning.py (+ 230-237 repinados;
  checks de soonList das fatias 235-237 virados para a verdade nova).
- [x] Curso ABC completo: soonList vazia nos 7 idiomas e a caixa
  "em breve" só renderiza com lista não vazia; textos dos dois
  capítulos nos 7 idiomas (pt/en/es/fr/ru/de/hi); sem polling
  novo, sem rota nova, jogo normal intacto; regra CSS do toast
  em modo foco preservada. Benchmark da avaliação (--strict)
  34/34 sem divergência; nenhum padrão novo nesta rodada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta: fatia de feature nova, sem inflar lista).
- [ ] Beta 238: push/deploy/teste em aparelho real do Gabriel
  (capítulos de notação e relógio/etiqueta do ABC; conferir
  visual/toque e que o índice não mostra mais "em breve") e
  PostgreSQL no Render.
  Faltam: +4 idiomas (zh-CN, ar RTL, uk, tr) pedidos por Gabriel
  em 2026-12-12 18:35.

## Beta 240 (rodada agendada 20:57, benchmark + fatia 1 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 39 para 44 posições
  (5 casos novos provados com python-chess: KN insuficiente
  cp 0, promoção mate e torre mate das pretas, captura de peão
  preto cp -100, promoção com xeque cp -900); --strict 44/44,
  0 divergências, nenhum padrão novo (PRECISION_VERSION 87).
  Evidência: tests/test_beta240_eval.py (+ teste da Beta 239
  repinado para 44 casos).
- [x] Fatia 1 dos +4 idiomas (zh/uk/tr/ar): seletores e menus
  nos dois lugares, localeTag Intl, aliases pelo inglês,
  fallback inglês registrado nas frases sem tradução, RTL do
  árabe com tabuleiro em LTR, fallback en no Kids/ABC/Estudos
  e vozes do Kids. Sem tradução completa ainda (próximas
  fatias). Evidência: tests/test_beta240_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 1).
  Sem CSS tocado (toast em modo foco byte a byte).
- [ ] Beta 240: push/deploy/teste em aparelho real do Gabriel
  (seletores com ZH/UK/TR/AR, árabe em RTL com tabuleiro
  normal, Kids/ABC nos idiomas novos caindo para inglês) e
  PostgreSQL no Render. Faltam: tradução completa das frases
  existentes em zh/uk/tr/ar; código ADM (16+).


## Beta 241 (rodada agendada 21:12, benchmark + fatia 2 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 44 para 50 posições
  (6 casos novos provados com python-chess: O-O-O e O-O das
  pretas cp 0, peão×cavalo cp 100, dama×peão cp 900, promoção
  a cavalo KN insuficiente cp 0, torre preta×peão ao rei
  cp 0 com Kxe2 conferido); --strict 50/50, 0 divergências,
  nenhum padrão novo (PRECISION_VERSION 87). Evidência:
  tests/test_beta241_eval.py (+ testes das Betas 239/240
  repinados para 50 casos).
- [x] Fatia 2 dos +4 idiomas: Modo Kids completo em zh/uk/tr/ar
  (chrome, peças-personagem, 9 lições, memória e diploma);
  lang() do Kids sem fallback en nesses idiomas. ABC/Estudos/
  página seguem com fallback registrado. Evidência:
  tests/test_beta241_i18n.py (+ contagens 7→11 repinadas nos
  testes das Betas 230/231/232/234/240).
- [x] Borda RTL corrigida: .kids-board, .abc-board e
  .abc-coords com direction: ltr no capybara-learning.css
  (casas a–h nunca espelham em árabe). Regra CSS do toast em
  modo foco preservada.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 2).
- [ ] Beta 241: push/deploy/teste em aparelho real do Gabriel
  (Kids em ZH/UK/TR/AR com voz do aparelho, árabe RTL com
  tabuleiros Kids/ABC normais) e PostgreSQL no Render.
  Faltam: ABC e Estudos em zh/uk/tr/ar, frases da página
  principal nos +4; código ADM (16+).


## Beta 242 (rodada agendada 21:33, benchmark + fatia 3 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 50 para 56 posições
  (6 casos novos provados com python-chess: promoção a bispo
  KB insuficiente cp 0, peão preto×cavalo cp -100, peão
  preto×bispo cp -100, dama×cavalo pendurado cp 900, cavalo×
  peão KN insuficiente cp 0, cavalo preto×torre KN
  insuficiente cp 0); --strict 56/56, 0 divergências, nenhum
  padrão novo (PRECISION_VERSION 87). Sondagem com FEN errado
  pareceu divergência de 220 cp — corrigido o FEN, era erro
  de sondagem, não bug (registrado no teste). Evidência:
  tests/test_beta242_eval.py (+ testes das Betas 239/240/241
  repinados para 56 casos).
- [x] Fatia 3 dos +4 idiomas: ABC do Xadrez completo em
  zh/uk/tr/ar (chrome + 21 capítulos com título/texto/tarefa);
  lang() do ABC sem fallback en nesses idiomas. Estudos e
  página principal seguem com fallback registrado.
  Evidência: tests/test_beta242_i18n.py (+ teste da Beta 241
  repinado para sem fallback en no ABC).
- [x] Auditoria de rolagem automática sem achado corrigível:
  scrollIntoView/scrollTo/focus conferidos no template e nos
  módulos de ensino — todos acionados pelo usuário, só na
  primeira carga ou com preventScroll; nenhum CSS tocado
  (toast em modo foco byte a byte).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 3).
- [ ] Beta 242: push/deploy/teste em aparelho real do Gabriel
  (ABC em ZH/UK/TR/AR, árabe em RTL com tabuleiro normal) e
  PostgreSQL no Render. Faltam: Estudos e frases da página
  principal nos +4; código ADM (16+).


## Beta 243 (rodada agendada 21:45, benchmark + fatia 4 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 56 para 62 posições
  (6 casos novos provados com python-chess: bispo toma peão
  KB insuficiente cp 0, peão branco×bispo preto cp 100,
  promoção a torre KR cp 500, peão preto promove a cavalo
  KN insuficiente cp 0, cavalo×dama pendurada KN insuficiente
  cp 0, torre×cavalo pendurado cp 500); --strict 62/62,
  0 divergências, nenhum padrão novo (PRECISION_VERSION 87).
  Dois FENs errados de sondagem pareceram divergência e foram
  corrigidos na sondagem, sem virar correção falsa. Evidência:
  tests/test_beta243_eval.py (+ testes das Betas 239-242
  repinados para 62 casos).
- [x] Fatia 4 dos +4 idiomas: Estudos completo em zh/uk/tr/ar
  (TEXT dos problemas, GAMBIT_TEXT dos gambitos e
  PROMOTION_TEXT do seletor de promoção); acessores text(),
  gambitText() e promotionText() sem fallback en nesses
  idiomas. Nomes/notas de gambito seguem com fallback dos
  dados do servidor. Página principal segue com fallback
  registrado. Evidência: tests/test_beta243_i18n.py (+ testes
  das Betas 240 e 242 repinados).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 4).
  Sem CSS tocado (toast em modo foco byte a byte).
- [ ] Beta 243: push/deploy/teste em aparelho real do Gabriel
  (Estudos em ZH/UK/TR/AR, árabe em RTL com tabuleiro normal)
  e PostgreSQL no Render. Faltam: frases da página principal
  nos +4; código ADM (16+).


## Beta 244 (rodada agendada 21:57, benchmark + fatia 5 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 62 para 68 posições
  (6 casos novos provados com python-chess: torre preta
  toma cavalo ao rei com recaptura Kxd2 cp 0, promoção
  capturando a torre b8=R cp 500, peão preto promove g1=Q
  cp -900, torre branca toma peão pendurado d5 cp 500,
  torre preta toma peão longe do rei cp -500, dama preta
  toma torre pendurada cp -900); --strict 68/68,
  0 divergências, nenhum padrão novo (PRECISION_VERSION 87).
  Sondagem descartada e registrada: torre preta tomando
  peão com xeque na fileira/vertical deu -400 contra -500
  de material (termo posicional do fallback; sem Stockfish
  local para provar erro, não virou caso estrito). Evidência:
  tests/test_beta244_eval.py (+ testes das Betas 239-243
  repinados para 68 casos).
- [x] Fatia 5 dos +4 idiomas: página principal em zh/uk/tr/ar
  — tela de login completa (allLabels), rótulos de navegação
  do languageText e do tutorialLabels reais, e 33 frases
  centrais (lobby/botões básicos) em additionalPagePhrases.
  Passos do tutorial guiado seguem em inglês; restante da
  página segue no fallback en registrado.
- [x] BUG corrigido: trocar para zh/uk/tr/ar derrubava o
  setLanguage no meio (updateAuthCopy lia allLabels[lang]
  undefined e quebrava). allLabels completo nos 11 idiomas
  + guarda `|| allLabels.en`. Evidência:
  tests/test_beta244_i18n.py (+ testes das Betas 240-243
  repinados; teste Node do SW repinado).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 5).
  Sem CSS tocado (toast em modo foco byte a byte).
- [ ] Beta 244: push/deploy/teste em aparelho real do Gabriel
  (página principal e login em ZH/UK/TR/AR, árabe em RTL) e
  PostgreSQL no Render. Faltam: passos do tutorial guiado e
  restante das frases da página nos +4; código ADM (16+).


## Beta 245 (rodada agendada 22:12, benchmark + fatia 6 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 68 para 74 posições
  (6 casos novos provados com python-chess: peão promove
  mate g8=D#, promoção capturando a torre axb8=D cp 900 e
  axb1=D cp -900, rei branco e rei preto tomam peão
  pendurado cp 0, bispo preto toma peão branco KB
  insuficiente cp 0); --strict 74/74, 0 divergências,
  nenhum padrão novo (PRECISION_VERSION 87). Evidência:
  tests/test_beta245_eval.py (+ testes das Betas 239-244
  repinados para 74 casos).
- [x] Fatia 6 dos +4 idiomas: os 19 passos do tutorial
  guiado (título e texto do guia Camargo, com assinatura
  final) traduzidos de verdade em zh/uk/tr/ar no
  languageText; o alias `tutorial: languageText.en.tutorial`
  saiu dos 4 idiomas. Restante da página segue no fallback
  en registrado (fatia 7). Evidência:
  tests/test_beta245_i18n.py (+ harness do
  test_beta152_tutorial repinado para os fragmentos reais
  nos +4; teste da fatia 5 repinado sem o frag do alias).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da fatia 6).
  Sem CSS tocado (toast em modo foco byte a byte).
- [ ] Beta 245: push/deploy/teste em aparelho real do Gabriel
  (tutorial guiado em ZH/UK/TR/AR, árabe em RTL) e
  PostgreSQL no Render. Faltam: restante das frases da
  página nos +4; código ADM (16+).

## Beta 246 (rodada agendada 22:36, benchmark + fatia 7 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 74 para 80 posições
  (6 casos novos provados com python-chess: dama branca toma
  peão preto pendurado cp 900, promoção capturando bispo
  b8=B KB insuficiente cp 0, cavalo branco toma bispo preto
  KN insuficiente cp 0, torre branca toma dama preta cp 500,
  peão preto toma bispo branco cp -100, peão preto promove
  a1=D cp -900); --strict 80/80, 0 divergências, nenhum
  padrão novo (PRECISION_VERSION 87). Sondagem descartada:
  rei×cavalo (posição KN×K anterior já é terminal por
  material insuficiente no python-chess). Evidência:
  tests/test_beta246_eval.py (+ testes das Betas 239-245
  repinados para 80 casos).
- [x] Fatia 7 dos +4 idiomas: mais 40 frases da página
  principal traduzidas de verdade em zh/uk/tr/ar em
  additionalPagePhrases (líder/clube, calibração, partidas
  ao vivo/espectador, desafio direto; total 73 por idioma).
  Restante da página segue no fallback en registrado
  (fatia 8). Evidência: tests/test_beta246_i18n.py (+ teste
  da fatia 5 repinado para 73 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com notas parciais das
  fatias 6 e 7). Sem CSS tocado (toast em modo foco byte a
  byte).
- [ ] Beta 246: push/deploy/teste em aparelho real do Gabriel
  (página em ZH/UK/TR/AR: clube, calibração, ao vivo) e
  PostgreSQL no Render. Faltam: restante das frases da
  página nos +4; código ADM (16+).

## Beta 247 (rodada agendada 22:48, benchmark + fatia 8 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 80 para 86 casos
  em tools/eval_benchmark.py (6 casos novos provados pelas
  regras com python-chess: dama×cavalo cp 900, bispo preto×torre
  KB insuficiente cp 0, promoção axb8=N KN insuficiente cp 0,
  torre preta×dama cp -500, cavalo preto×peão KN insuficiente
  cp 0, dama preta×peão cp -900). 0 divergências, nenhum
  padrão novo (PRECISION_VERSION 87). Evidência:
  tests/test_beta247_eval.py (+ testes das Betas 239-246
  repinados para 86 casos).
- [x] Fatia 8 dos +4 idiomas: as 28 frases restantes de
  featurePhrases traduzidas de verdade em zh/uk/tr/ar em
  additionalPagePhrases (missões concluídas, copiar
  nick/FEN/PGN, preferências do aparelho, atalhos da
  revisão, versão, selo, desbloqueio, calibração, rating
  online; total 101 por idioma). Restante da página segue
  no fallback en registrado (próxima fatia). Evidência:
  tests/test_beta247_i18n.py (+ testes das fatias 5 e 7
  repinados para 101 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados nesta beta; item 497 com nota parcial da
  fatia 8). Sem CSS tocado (toast em modo foco byte a
  byte).
- [ ] Beta 247: push/deploy/teste em aparelho real do Gabriel
  (página em ZH/UK/TR/AR: preferências, atalhos da revisão)
  e PostgreSQL no Render. Faltam: restante das frases da
  página nos +4; código ADM (16+).

## Beta 248 (rodada agendada 23:03, benchmark + fatia 9 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 86 para 92 casos
  em tools/eval_benchmark.py (6 casos novos provados pelas
  regras com python-chess: torre×peão pela fileira cp 500,
  promoção b1=D com xeque cp -900, bispo×cavalo KB
  insuficiente cp 0, mate Re1# das pretas mate -1, dama
  preta×cavalo cp -900, rei×peão K insuficiente cp 0).
  0 divergências, nenhum padrão novo (PRECISION_VERSION
  87). Sondagens descartadas registradas no teste (b8=Q
  capturada Kxb8 e exd2 com Kxd2: cp 0 certo, erro de
  sondagem). Evidência: tests/test_beta248_eval.py (+ testes
  das Betas 239-247 repinados para 92 casos).
- [x] Fatia 9 dos +4 idiomas: mais 40 frases da página
  principal traduzidas de verdade em zh/uk/tr/ar em
  additionalPagePhrases (fila ranqueada, ritmos, link
  casual, troca de nome, lados, brasão/fundação de clube;
  total 141 por idioma). Restante da página segue no
  fallback en registrado (próxima fatia). Evidência:
  tests/test_beta248_i18n.py (+ testes das fatias 5, 7 e 8
  repinados para 141 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 9).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 249 (rodada agendada 23:18, benchmark + fatia 10 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 92 para 98 casos
  em tools/eval_benchmark.py (6 casos novos provados pelas
  regras com python-chess: torre×cavalo cp 500, promoção
  b8=Q capturando torre com xeque cp 900, dama preta×torre
  cp -900, bispo preto×peão KB insuficiente cp 0, mate do
  pastor Qh5xf7# mate 1, peão×cavalo cp 100).
  0 divergências, nenhum padrão novo (PRECISION_VERSION
  87). Sondagens corrigidas/descartadas registradas no
  teste (dama×torre -900 da dama restante; peão preto
  c3xd4 ilegal). Evidência: tests/test_beta249_eval.py
  (+ testes das Betas 239-248 repinados para 98 casos).
- [x] Fatia 10 dos +4 idiomas: mais 40 frases da página
  principal traduzidas de verdade em zh/uk/tr/ar em
  additionalPagePhrases (copiar PGN/resumo, conta Google,
  perfil/foto/bio, conexão/offline, empate e senha,
  notificações, recompensas e calibração; total 181 por
  idioma). Restante da página segue no fallback en
  registrado (próxima fatia). Evidência:
  tests/test_beta249_i18n.py (+ testes das fatias 5, 7, 8
  e 9 repinados para 181 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 10).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 250 (rodada agendada 23:30, benchmark + fatia 11 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 98 para 102 casos
  em tools/eval_benchmark.py (4 casos novos provados pelas
  regras com python-chess: torre×bispo cp 500, promoção
  a8=D sem captura com xeque cp 900, promoção preta a1=D
  sem captura com xeque cp -900, dama×bispo cp 900).
  0 divergências, nenhum padrão novo (PRECISION_VERSION
  87). Sondagens descartadas registradas no teste (cavalo
  e4xd5 e d5xd1 ilegais). Evidência:
  tests/test_beta250_eval.py (+ testes das Betas 239-249
  repinados para 102 casos).
- [x] Fatia 11 dos +4 idiomas: as 55 frases restantes de
  additionalPagePhrases traduzidas de verdade em
  zh/uk/tr/ar (moedas, nick, bots oficiais,
  música/acessibilidade, pré-lance, conta, loja/guia,
  conquistas e empate; total 236 por idioma), fechando a
  diferença vs blocos dos 7 idiomas originais. Frases fora
  de qualquer dicionário e fallback PT dos 7 idiomas
  seguem registrados (próxima fatia). Evidência:
  tests/test_beta250_i18n.py (+ testes das fatias 5-10
  repinados para 236 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 11).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 251 (rodada agendada 23:45, benchmark + fatia 12 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 102 para 107 casos
  em tools/eval_benchmark.py (5 casos novos provados pelas
  regras com python-chess: torre×peão cp 500, dama×cavalo
  cp 900, torre preta×peão cp -500, bispo preto×cavalo
  KB insuficiente cp 0, dama×torre cp 900). 0 divergências,
  nenhum padrão novo (PRECISION_VERSION 87). Sondagens
  descartadas registradas no teste (bispo c1xd5 ilegal;
  KB/KN insuficiente documentado; dama×cavalo com xeque
  fora da captura simples provada). Evidência:
  tests/test_beta251_eval.py (+ testes das Betas 239-250
  repinados para 107 casos).
- [x] Fatia 12 dos +4 idiomas: as 40 primeiras frases do
  pagePhrases traduzidas de verdade em zh/uk/tr/ar
  (promoção, espera de adversário, empate, voltar lance,
  desistir, revanche, copiar PGN, login Google, ritmos e
  trilhas sonoras; total 276 por idioma). Restam 74 frases
  do pagePhrases (próxima fatia) e o fallback PT dos 7
  idiomas segue registrado. Evidência:
  tests/test_beta251_i18n.py (+ testes das fatias 5-11
  repinados para 276 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 12).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 258 (rodada agendada 01:33, benchmark + fatia 19 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 149 para 157 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (peao
  branco toma cavalo cp 100, cavalo preto toma peao KN
  insuficiente cp 0, bispo branco toma torre KB insuficiente
  cp 0, torre preta toma peao cp -500, peao preto promove a
  dama cp -900, rei branco toma peao K insuficiente cp 0,
  cavalo branco toma bispo KN insuficiente cp 0, dama branca
  toma cavalo cp 900). 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas registradas
  no teste (captura nao limpa com Kxe2 legal, xeque que nao
  era mate, equivalente ja na bateria, lance ilegal na
  sondagem e afogamento confundido com mate). Evidencia:
  tests/test_beta258_eval.py (+ testes das Betas 239-257
  repinados para 157 casos).
- [x] Fatia 19 dos +4 idiomas: as 96 chaves do
  featurePhrases.en que faltavam nos +4 traduzidas de
  verdade em zh/uk/tr/ar (aberturas/defesas, abortar, erros
  de missoes/perfil, revanche, presentes, xeque e tempo
  baixo; total 637 por idioma em additionalPagePhrases).
  Nenhuma chave do featurePhrases.en falta nos +4
  (provado no teste). Fallback PT dos 7 idiomas e frases
  dinamicas seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta258_i18n.py (+ testes das
  fatias 5-18 repinados para 637 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 19).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 257 (rodada agendada 01:18, benchmark + fatia 18 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 142 para 149 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (torre
  branca toma bispo pendurado coluna d cp 500, dama branca
  toma bispo pendurado coluna h cp 900, cavalo branco toma
  torre pendurada KN insuficiente cp 0, mate de dama na
  fileira 8 mate 1, peao preto promove a torre KR vence
  cp -500, rei preto toma torre ao lado K insuficiente cp 0,
  bispo preto toma cavalo pendurado KB insuficiente cp 0),
  sondados com python-chess antes de cobrar da heuristica;
  --strict 149/149, 0 divergencias -> nenhum padrao novo,
  PRECISION_VERSION 87 mantida. Sondagens descartadas
  registradas no teste (lance ilegal na sonda, empurrao sem
  captura e captura com cp -1230 posicional fora da captura
  simples provada). Evidencia: tests/test_beta257_eval.py.
- [x] Fatia 18 dos +4 idiomas: as ultimas 25 frases literais
  fora de qualquer dicionario traduzidas em zh/uk/tr/ar
  (clube/desafio, senha, selos, selecao limpa, tabuleiro
  acessivel, toque rapido/longo, total Camarcoins, transferencia
  de lideranca e troca de conta), total 541 por idioma em
  additionalPagePhrases; recontagem pela extracao de literais:
  0 frases literais fora de qualquer dicionario nos +4. O
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (500#497 parcial, sem fingir completo).
  Evidencia: tests/test_beta257_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 inalteradas
  (0 fechados; rodada de benchmark + fatia de idioma).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 256 (rodada agendada 01:06, benchmark + fatia 17 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 136 para 142 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (roque
  pequeno branco O-O cp 0, roque grande preto O-O-O cp 0,
  promocao a cavalo KN insuficiente cp 0, dama preta toma
  torre pendurada fileira 1 cp -900, torre branca toma peao
  pendurado cp 500, mate de torre na ultima fileira mate 1),
  sondados com python-chess antes de cobrar da heuristica;
  --strict 142/142, 0 divergencias -> nenhum padrao novo,
  PRECISION_VERSION 87 mantida. Sondagem descartada registrada
  no teste (cavalo toma dama deu cp -580 posicional, fora da
  captura simples provada). Colisao de nome com o caso da
  Beta 244 detectada pela conferencia e renomeada. Evidencia:
  tests/test_beta256_eval.py.
- [x] Fatia 17 dos +4 idiomas: 40 frases literais fora de
  qualquer dicionario traduzidas em zh/uk/tr/ar (motivo de
  denuncia, clubes/ranking vazios, erros ao aceitar/apagar/
  denunciar/editar mensagem, revanche expirada, privacidade,
  botoes de saida), total 516 por idioma em
  additionalPagePhrases; restam 25 fora de dicionario e o
  fallback PT dos 7 idiomas (500#497 parcial, sem fingir
  completo). Evidencia: tests/test_beta256_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 inalteradas
  (0 fechados; rodada de benchmark + fatia de idioma).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 255 (rodada agendada 00:39, benchmark + fatia 16 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 128 para 136 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (mate
  Qg7# protegida pelo rei, promocao a bispo sem captura KB
  insuficiente cp 0, roque preto O-O, roque grande branco
  O-O-O, dama toma torre pendurada cp 900, peao preto toma
  dama pendurada cp -900, rei branco toma torre ao lado K
  insuficiente cp 0, bispo preto toma peao KB insuficiente
  cp 0), sondados com python-chess antes de cobrar da
  heuristica; --strict 136/136, 0 divergencias -> nenhum
  padrao novo, PRECISION_VERSION 87 mantida. Sondagens
  descartadas registradas no teste (promocao g8=Q nao e
  mate pelas regras; cavalo toma peao deu cp 220 posicional).
  Evidencia: tests/test_beta255_eval.py.
- [x] Fatia 16 dos +4 idiomas: 40 frases literais fora de
  qualquer dicionario traduzidas em zh/uk/tr/ar (desvincular
  Google, erros de conexao, clube privado, foto grande, link
  copiado), total 476 por idioma em
  additionalPagePhrases; recontagem da base = 105 faltantes,
  restam 65 fora de dicionario e o fallback PT dos 7 idiomas
  (500#497 parcial, sem fingir completo). Evidencia:
  tests/test_beta255_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 inalteradas
  (0 fechados; rodada de benchmark + fatia de idioma).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 254 (rodada agendada 00:24, benchmark + fatia 15 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 120 para 128 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (en
  passant das pretas, roque branco O-O, promocao a cavalo
  sem captura KN insuficiente cp 0, torre preta e peao preto
  tomam cavalo, afogamento Qb3 das pretas, mate de fileira
  a1 das pretas e rei branco toma dama ao lado K insuficiente
  cp 0), sondados com python-chess antes de cobrar da
  heuristica; --strict 128/128, 0 divergencias -> nenhum
  padrao novo, PRECISION_VERSION 87 mantida. Sondagem do
  bispo com peoes descartada (cp 230 sondado como 300).
  Evidencia: tests/test_beta254_eval.py.
- [x] Fatia 15 dos +4 idiomas: 40 frases literais fora de
  qualquer dicionario traduzidas em zh/uk/tr/ar (abortar
  partida, perfil/pedidos, aparelhos/sessoes, conquistas
  com data, clube, desconectar aparelho, chats
  silenciados), total 436 por idioma em
  additionalPagePhrases; recontagem da base = 145 faltantes
  (fatia 14 registrou 138), restam 105 fora de dicionario e
  o fallback PT dos 7 idiomas (500#497 parcial, sem fingir
  completo). Evidencia: tests/test_beta254_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 inalteradas
  (0 fechados; rodada de benchmark + fatia de idioma).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 253 (rodada agendada 00:12, benchmark + fatia 14 dos +4 idiomas)

- [x] Benchmark da avaliacao ampliado de 113 para 120 posicoes
  provaveis pelas regras em tools/eval_benchmark.py (dama/torre
  tomam peao pendurado, promocao com captura, peao preto
  promove, bispo/cavalo tomam peca pendurada com material
  insuficiente cp 0, torre preta toma peao), sondados com
  python-chess antes de cobrar da heuristica; --strict 120/120,
  0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87
  mantida. Evidencia: tests/test_beta253_eval.py.
- [x] Fatia 14 dos +4 idiomas: 48 frases literais fora de
  qualquer dicionario traduzidas em zh/uk/tr/ar (botoes
  comuns, erros de conexao, dica, reinicio de conta em 3
  confirmacoes, clube e bloqueio), total 396 por idioma em
  additionalPagePhrases; restam 138 fora de dicionario e o
  fallback PT dos 7 idiomas (500#497 parcial, sem fingir
  completo). Evidencia: tests/test_beta253_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 inalteradas
  (0 fechados; rodada de benchmark + fatia de idioma).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel e
  PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 252 (rodada agendada 23:57, benchmark + fatia 13 dos +4 idiomas)

- [x] Benchmark da avaliação ampliado de 107 para 113 casos
  em tools/eval_benchmark.py (6 casos novos provados pelas
  regras com python-chess: roque grande das pretas cp 0,
  promoção a bispo das pretas KB insuficiente cp 0, peão
  preto×dama ao rei com Kxd2 cp 0, torre preta×bispo
  cp -500, afogamento Qg6 cp 0, mate Qb7# protegido).
  0 divergências, nenhum padrão novo (PRECISION_VERSION
  87). Sondagens descartadas registradas no teste (lances
  ilegais e expectativas erradas de sondagem). Evidência:
  tests/test_beta252_eval.py (+ testes das Betas 239-251
  repinados para 113 casos).
- [x] Fatia 13 dos +4 idiomas: as 72 frases restantes do
  pagePhrases traduzidas de verdade em zh/uk/tr/ar
  (conta/suporte, áudio, loja de cosméticos, molduras/skins,
  amigos, perfil e botões comuns; total 348 por idioma).
  Nenhuma chave única do pagePhrases falta nos +4 (provado
  no teste). Frases fora de qualquer dicionário e o
  fallback PT dos 7 idiomas seguem registrados (item
  500#497 parcial). Evidência: tests/test_beta252_i18n.py
  (+ testes das fatias 5-12 repinados para 348 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 13).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 259 (rodada agendada 2026-12-13 01:45) — benchmark XXVI + fatia 20 dos +4

- [x] Benchmark da avaliacao ampliado de 157 para 165 casos em
  tools/eval_benchmark.py (8 casos novos provados pelas regras
  com python-chess antes de cobrar da heuristica: bispo branco
  toma peao KB insuficiente cp 0, dama preta toma bispo cp -900,
  torre branca toma cavalo fileira 1 cp 500, peao preto toma
  dama fileira 3 cp -100, cavalo preto toma torre KN insuficiente
  cp 0, promocao preta a cavalo KN insuficiente cp 0, rei branco
  toma dama K insuficiente cp 0, dama branca toma peao cp 900);
  --strict 165/165, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). 4 sondagens descartadas com motivo
  registrado no teste (lances ilegais/geometria errada).
  Evidencia: tests/test_beta259_eval.py (+ testes das Betas
  239 a 258 repinados para 165 casos).
- [x] Fatia 20 dos +4 idiomas: as 40 primeiras chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 677 por idioma).
  Recontagem pela extracao do teste: restam 210 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta259_i18n.py (+ testes das fatias
  anteriores repinados para 677 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 20).
- [ ] Validação visual/tátil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 260 (rodada agendada 2026-12-13 02:00) — benchmark XXVII + fatia 21 dos +4

- [x] Benchmark da avaliacao ampliado de 165 para 173 casos em
  tools/eval_benchmark.py (8 casos novos provados pelas regras
  com python-chess antes de cobrar da heuristica: peao preto
  toma torre cp -100, dama preta toma bispo fileira 5 cp -900,
  torre preta toma bispo cp -500, bispo preto toma torre KB
  insuficiente cp 0, promocao preta a dama cp -900, dama preta
  toma cavalo cp -900, torre preta toma cavalo fileira 8 cp -500,
  cavalo branco toma torre KN insuficiente cp 0);
  --strict 173/173, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). 4 sondagens descartadas com motivo
  registrado no teste (recaptura do rei, geometria sem material
  insuficiente, bispo -10 posicional e duplicado).
  Evidencia: tests/test_beta260_eval.py (+ testes das Betas
  239 a 259 repinados para 173 casos).
- [x] Fatia 21 dos +4 idiomas: as 40 proximas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 717 por idioma).
  Recontagem pela extracao do teste: restam 170 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta260_i18n.py (+ testes das fatias
  anteriores repinados para 717 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 21).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 261 (2026-12-13, rodada agendada 02:12, benchmark XXVIII + fatia 22 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 173 para 181 casos em
  tools/eval_benchmark.py: peao branco toma dama pendurada
  (cp 100), torre branca toma dama pendurada (cp 500), bispo
  branco toma cavalo pendurado KB insuficiente (cp 0), peao
  preto promove capturando torre (cp -900, xeque), cavalo
  preto toma torre pendurada KN insuficiente (cp 0), torre
  preta toma peao pendurado (cp -500), bispo preto toma peao
  pendurado KB insuficiente (cp 0) e promocao preta a bispo
  capturando torre KB insuficiente (cp 0), todos sondados
  um a um (legalidade, captura, xeque, afogamento e material
  insuficiente conferidos com python-chess) antes de cobrar
  da heuristica;
  --strict 181/181, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). 5 sondagens descartadas com motivo
  registrado no teste (lances que nao capturavam, ilegal com
  peca propria e duplicados).
  Evidencia: tests/test_beta261_eval.py (+ testes das Betas
  239 a 260 repinados para 181 casos).
- [x] Fatia 22 dos +4 idiomas: as 40 proximas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 757 por idioma).
  Recontagem pela extracao do teste: restam 130 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta261_i18n.py (+ testes das fatias
  anteriores repinados para 757 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 22).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 262 (2026-12-13, rodada agendada 02:24, benchmark XXIX + fatia 23 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 181 para 189 casos em
  tools/eval_benchmark.py: dama branca toma torre coluna h
  (cp 900, xeque), promocao branca a torre capturando cavalo
  KR vence (cp 500), peao branco toma bispo (cp 100), dama
  preta toma peao fileira 4 (cp -900), torre branca toma
  cavalo coluna a (cp 500), dama branca toma cavalo fileira 4
  (cp 900), cavalo preto toma peao KN insuficiente fileira 4
  (cp 0) e torre preta toma peao coluna e (cp -500), todos
  sondados um a um (legalidade, captura, xeque, afogamento e
  material insuficiente conferidos com python-chess) antes de
  cobrar da heuristica; --strict 189/189, 0 divergencias,
  nenhum padrao novo (PRECISION_VERSION 87). 14 sondagens
  descartadas com motivo registrado no teste (ilegais,
  recapturas de graca, posicionais e fora dos candidatos).
  Evidencia: tests/test_beta262_eval.py (+ testes das Betas
  239 a 261 repinados para 189 casos).
- [x] Fatia 23 dos +4 idiomas: as 40 proximas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 797 por idioma).
  Recontagem pela extracao do teste: restam 90 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta262_i18n.py (+ testes das fatias
  anteriores repinados para 797 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 23).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 263 (2026-12-13, rodada agendada 02:36, benchmark XXX + fatia 24 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 189 para 197 casos em
  tools/eval_benchmark.py: peao branco toma torre fileira 6
  (cp 100), dama preta toma bispo coluna b (cp -900), bispo
  branco toma peao KB insuficiente diagonal (cp 0), cavalo
  preto toma bispo KN insuficiente (cp 0), rei branco toma
  peao K insuficiente (cp 0), dama preta toma cavalo fileira 6
  (cp -900), promocao preta a dama capturando cavalo (cp -900,
  xeque) e dama branca toma peao fileira 8 (cp 900, xeque),
  todos sondados um a um (legalidade, captura, xeque,
  afogamento e material insuficiente conferidos com
  python-chess) antes de cobrar da heuristica; --strict
  197/197, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (ilegais na geometria e recapturas de
  graca do rei). Evidencia: tests/test_beta263_eval.py (+
  testes das Betas 239 a 262 repinados para 197 casos).
- [x] Fatia 24 dos +4 idiomas: as 40 proximas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 837 por idioma).
  Recontagem pela extracao do teste: restam 50 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta263_i18n.py (+ testes das fatias
  anteriores repinados para 837 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 24).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).
## Beta 264 (2026-12-13, rodada agendada 02:57, benchmark XXXI + fatia 25 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 197 para 205 casos em
  tools/eval_benchmark.py: peao preto toma torre fileira 3
  (cp -100), dama branca toma torre coluna a (cp 900), bispo
  preto toma dama KB insuficiente (cp 0), cavalo branco toma
  dama KN insuficiente (cp 0), promocao branca a dama
  capturando bispo (cp 900, xeque), rei preto toma peao
  fileira 4 K insuficiente (cp 0), peao branco toma cavalo
  coluna c (cp 100) e mate Qh7# coluna h (mate 1), todos
  sondados um a um (legalidade, captura, xeque, afogamento e
  material insuficiente conferidos com python-chess) antes
  de cobrar da heuristica; --strict 205/205, 0 divergencias,
  nenhum padrao novo (PRECISION_VERSION 87). Sondagens
  descartadas com motivo registrado no teste (sondagem sem
  captura, lance ilegal, valor posicional e caso fora da
  fatia). Evidencia: tests/test_beta264_eval.py (+ testes
  das Betas 239 a 263 repinados para 205 casos).
- [x] Fatia 25 dos +4 idiomas: as 40 proximas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 877 por idioma).
  Recontagem pela extracao do teste: restam 10 chaves beta*
  faltando nos +4; fallback PT dos 7 idiomas e frases
  dinamicas seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta264_i18n.py (+ testes das fatias
  anteriores repinados para 877 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 25).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 265 (2026-12-13, rodada agendada 03:12, benchmark XXXII + fatia 26 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 205 para 213 casos em
  tools/eval_benchmark.py: torre preta toma dama coluna h
  (cp -500), promocao preta a dama capturando cavalo (cp -900,
  xeque), dama preta toma bispo fileira 2 (cp -900), rei
  branco toma peao fileira 5 K insuficiente (cp 0), torre
  branca toma cavalo coluna g (cp 500), mate Torre a8 fileira
  8 (mate 1), peao branco toma torre fileira 5 (cp 100) e
  peao preto toma bispo coluna e (cp -100), todos sondados um
  a um (legalidade, captura, xeque, afogamento e material
  insuficiente conferidos com python-chess) antes de cobrar
  da heuristica; --strict 213/213, 0 divergencias, nenhum
  padrao novo (PRECISION_VERSION 87). Sondagens descartadas
  com motivo registrado no teste (sondagem sem captura,
  posicional fora do padrao exato e lance ilegal).
  Evidencia: tests/test_beta265_eval.py (+ testes das Betas
  239 a 264 repinados para 213 casos).
- [x] Fatia 26 dos +4 idiomas: as 10 ultimas chaves dos
  dicionarios beta*Phrases faltando em zh/uk/tr/ar traduzidas
  de verdade em additionalPagePhrases (total 887 por idioma).
  Recontagem pela extracao do teste: 0 chaves beta* faltando
  nos +4 (beta* fechadas); fallback PT dos 7 idiomas e frases
  dinamicas seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta265_i18n.py (+ testes das fatias
  anteriores repinados para 887 frases).
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 26).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).
## Beta 266 (2026-12-13, rodada agendada 03:24, benchmark XXXIII + fatia 27 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 213 para 221 casos em
  tools/eval_benchmark.py: torre branca toma dama coluna b
  (cp 500), peao preto toma cavalo coluna f (cp -100),
  promocao branca a torre fileira 8 KR (cp 500, xeque),
  dama branca toma cavalo coluna a (cp 900, xeque), torre
  preta toma peao coluna c (cp -500), peao branco promove
  capturando bispo (cp 900, xeque), bispo branco toma torre
  KB insuficiente diagonal (cp 0) e mate Dama d8 fileira 8
  (mate 1), todos sondados um a um (legalidade, captura,
  xeque, mate, afogamento e material insuficiente conferidos
  com python-chess) antes de cobrar da heuristica; --strict
  221/221, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (recaptura de graca, fileira errada sem
  captura, lances ilegais e mates que nao eram mate).
  Evidencia: tests/test_beta266_eval.py (+ testes das Betas
  239 a 265 repinados para 221 casos).
- [x] Fatia 27 dos +4 idiomas: pieceNames (8 chaves),
  botEventLines (7 eventos) e botPersonalities (12 bots x
  start/catch) traduzidos de verdade em zh/uk/tr/ar — antes
  caiam no fallback PT (nomes) ou EN (falas); clubTexts
  segue sem os +4 (proxima fatia); fallback PT dos 7 idiomas
  e frases dinamicas seguem registrados (item 500#497
  parcial). Evidencia: tests/test_beta266_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 27).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 267 (2026-12-13, rodada agendada 03:39, benchmark XXXIV + fatia 28 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 221 para 229 casos em
  tools/eval_benchmark.py: bispo preto toma peao diagonal a3
  KB insuficiente (cp 0), peao branco toma bispo fileira 6
  (cp 100), torre branca toma peao fileira 3 (cp 500),
  promocao branca a dama fileira 8 (cp 900, xeque), peao
  branco toma cavalo fileira 5 (cp 100), torre preta toma
  bispo coluna h (cp -500), dama preta toma torre fileira 1
  (cp -900, xeque) e peao preto promove capturando torre
  (cp -900, xeque), todos sondados um a um (legalidade,
  captura, xeque, mate, afogamento e material insuficiente
  conferidos com python-chess) antes de cobrar da heuristica;
  --strict 229/229, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (sem captura, peca propria, xeque nao
  resolvido, caminho bloqueado e recaptura de graca).
  Evidencia: tests/test_beta267_eval.py (+ testes das Betas
  239 a 266 repinados para 229 casos).
- [x] Fatia 28 dos +4 idiomas: clubTexts (80 chaves dos
  textos de clube) traduzido de verdade em zh/uk/tr/ar —
  antes caia no fallback PT da funcao ct(); fallback PT dos
  7 idiomas e frases dinamicas seguem registrados (item
  500#497 parcial). Evidencia: tests/test_beta267_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 28).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 269 (2026-12-13, rodada agendada 04:09, benchmark XXXVI + fatia 30 dos +4 idiomas)
- [x] Benchmark da avaliacao ampliado de 237 para 245 casos em
  tools/eval_benchmark.py: torre branca toma peao pendurado
  coluna d (cp 500), promocao preta a cavalo capturando torre
  KN insuficiente (cp 0), mate Torre a8 fileira 8 pretas
  (mate 1), peao branco toma dama pendurada fileira 4 (cp 100),
  cavalo branco toma peao pendurado fileira 7 KN insuficiente
  (cp 0), bispo branco toma cavalo pendurado diagonal b2 KB
  insuficiente (cp 0), torre preta toma bispo pendurado
  fileira 6 coluna h (cp -500) e dama preta toma peao
  pendurado coluna a (cp -900), todos sondados um a um
  (legalidade, captura, xeque, mate, afogamento e material
  insuficiente conferidos com python-chess) antes de cobrar
  da heuristica; --strict 245/245, 0 divergencias, nenhum
  padrao novo (PRECISION_VERSION 87). Sondagens descartadas
  com motivo registrado no teste (sem captura, ilegais, peao
  para tras, recaptura de graca, nao-mates e duplicadas).
  Evidencia: tests/test_beta269_eval.py (+ testes das Betas
  239 a 268 repinados para 245 casos).
- [x] Fatia 30 dos +4 idiomas: nomes dos selos de bot e verbo
  de vitoria (localizeSealDescription) traduzidos de verdade
  em zh/uk/tr/ar — antes verbo em ingles e nomes em portugues;
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta269_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 30).
- [x] Benchmark ampliado de 245 para 253 posicoes (Beta 270):
  torre preta toma cavalo pendurado coluna e (cp -500 com
  xeque), dama branca toma torre pendurada fileira 2 (cp 900),
  peao preto toma dama pendurada fileira 4 (cp -100), bispo
  branco toma peao pendurado diagonal h6 KB insuficiente
  (cp 0), cavalo preto toma peao pendurado fileira 2 KN
  insuficiente (cp 0), mate Dama d8 fileira 8 com peoes
  (mate 1), promocao branca a bispo capturando torre KB
  insuficiente (cp 0) e rei branco toma peao pendurado
  fileira 2 insuficiente (cp 0), todos sondados um a um
  (legalidade, captura, xeque, mate, afogamento e material
  insuficiente conferidos com python-chess) antes de cobrar
  da heuristica; --strict 253/253, 0 divergencias, nenhum
  padrao novo (PRECISION_VERSION 87). Sondagens descartadas
  com motivo registrado no teste (peao para tras ilegal,
  nao-mate, FEN duplicada e dama bloqueada pelo rei).
  Evidencia: tests/test_beta270_eval.py (+ testes das Betas
  239 a 269 repinados para 253 casos).
- [x] Fatia 31 dos +4 idiomas: dicionarios inline restantes
  (placeholders, messages da senha e do vinculo Google,
  nomes das pecas, copy da bandeira do perfil e botao sair
  da analise) traduzidos de verdade em zh/uk/tr/ar; bug
  corrigido: placeholders/senha sem fallback quebravam em
  zh/uk/tr/ar (undefined) — agora traducoes reais + guarda
  para o ingles; fallback PT dos 7 idiomas e frases
  dinamicas seguem registrados (item 500#497 parcial).
  Evidencia: tests/test_beta270_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 31).
- [x] Benchmark ampliado de 253 para 261 posicoes (Beta 271):
  dama branca toma cavalo pendurado fileira 6 (cp 900), torre
  preta toma peao pendurado coluna d (cp -500), dama preta
  toma torre pendurada fileira 7 (cp -900), torre branca toma
  cavalo pendurado fileira 3 (cp 500), cavalo preto toma peao
  pendurado fileira 5 coluna c KN insuficiente (cp 0), dama
  branca toma peao pendurado fileira 8 com xeque (cp 900),
  promocao branca a cavalo capturando torre KN insuficiente
  (cp 0) e rei preto toma peao pendurado fileira 2 insuficiente
  (cp 0), todos sondados um a um (legalidade, captura, xeque,
  mate, afogamento e material insuficiente conferidos com
  python-chess) antes de cobrar da heuristica; --strict
  261/261, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (posicional sem material simples, FEN
  duplicada, ilegais na geometria e reis adjacentes).
  Evidencia: tests/test_beta271_eval.py (+ testes das Betas
  239 a 270 repinados para 261 casos).
- [x] Fatia 32 dos +4 idiomas: rotulos mostrar/ocultar senha,
  titulos de missao (localizeMissionTitle, 15 chaves) e resumo
  de conquistas traduzidos de verdade em zh/uk/tr/ar; bugs
  corrigidos: botao de senha quebrava (undefined sem fallback),
  conquistas mostravam undefined e titulos de missao caiam no
  portugues — agora traducoes reais + guarda para o ingles;
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta271_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 32).
- [x] Benchmark ampliado de 261 para 266 posicoes (Beta 272):
  anastasia torre e8 mate (mate 1), dama mate b7 protegida
  pelo bispo (mate 1), promocao corrida rei preto longe
  a8=D (cp 900), promocao preta corrida a2a1=D com xeque
  (cp -900) e mate em 2 escada torre Rd7 como LIMITE
  documentado (heuristica cp 500 sem ver o mate em 2);
  sondado com python-chess antes de cobrar da heuristica;
  --strict 266/266, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (motivo ja coberto na bateria,
  posicional sem material simples, fora dos candidatos,
  nao-mate na geometria montada e reis adjacentes ilegais).
  Evidencia: tests/test_beta272_eval.py (+ testes das Betas
  239 a 271 repinados para 266 casos).
- [x] Fatia 33 dos +4 idiomas: guardas de fallback para o
  ingles nos acessos do tutorial guiado (languageText e
  tutorialLabels) em showTutorial, renderTutorialStep,
  nextTutorialStep e setLanguage; defesa no mesmo padrao
  das fatias 31-32 (os 11 idiomas ja tem os 19 passos
  traduzidos e o boot valida o idioma salvo, sem mudanca
  de comportamento); verbo de vitoria nos +4 confirmado;
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta272_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 33).
- [x] Benchmark ampliado de 266 para 271 posicoes (Beta 273):
  torre branca toma cavalo pendurado coluna a (cp 500),
  dama branca toma torre pendurada coluna h com xeque
  (cp 900), peao branco toma cavalo pendurado fileira 5
  (cp 100), dama mate a8 canto protegida pelo rei (mate 1)
  e promocao preta corrida coluna h=D (cp -900); sondado
  com python-chess antes de cobrar da heuristica;
  --strict 271/271, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (afogamento sem mate, material
  insuficiente ja coberto, torre capturavel, lance ilegal
  e construcoes sem mate). Evidencia:
  tests/test_beta273_eval.py (+ testes das Betas 239 a 272
  repinados para 271 casos).
- [x] Fatia 34 dos +4 idiomas: letras V/E/D de clube
  (clubWdlLetters) traduzidas em zh/uk/tr/ar (zh 胜/和/负,
  uk В/Н/П, tr G/B/M, ar ف/ت/خ) — antes os 4 idiomas caiam
  no portugues; fallback PT fica so para idioma futuro
  sem letra; fallback PT dos 7 idiomas e frases dinamicas
  seguem registrados (item 500#497 parcial). Evidencia:
  tests/test_beta273_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 34).
- [x] Benchmark ampliado de 271 para 276 posicoes (Beta 274):
  torre branca toma peao pendurado fileira 1 (cp 500),
  promocao preta corrida coluna g=D (cp -900), torre preta
  toma peao pendurado coluna a (cp -500), dama preta toma
  torre pendurada fileira 3 (cp -900) e torre branca toma
  bispo pendurado coluna d com xeque (cp 500); sondado com
  python-chess antes de cobrar da heuristica; --strict
  276/276, 0 divergencias, nenhum padrao novo
  (PRECISION_VERSION 87). Sondagens descartadas com motivo
  registrado no teste (lances sem captura, FEN duplicada,
  promocao ilegal e construcoes sem mate). Evidencia:
  tests/test_beta274_eval.py (+ testes das Betas 239 a 273
  repinados para 276 casos).
- [x] Fatia 35 dos +4 idiomas: guardas de fallback para o
  ingles nos acessos restantes do setLanguage
  (languageText e languageNames nos dois seletores) —
  defesa no mesmo padrao das fatias 31-33; os 11 idiomas
  ja tem texto e nome completos e o boot valida o idioma;
  fallback PT dos 7 idiomas e frases dinamicas seguem
  registrados (item 500#497 parcial). Evidencia:
  tests/test_beta274_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 35).
- [x] Benchmark ampliado de 276 para 282 posicoes (Beta 275):
  dama branca toma peao pendurado coluna b (cp 900, xeque),
  torre branca toma peao pendurado coluna h (cp 500),
  dama preta toma peao pendurado fileira 5 (cp -900),
  torre preta toma cavalo pendurado coluna a (cp -500),
  bispo branco toma torre pendurada diagonal longa (cp 0,
  KB insuficiente) e mate torre a8 protegida pelo rei
  (mate 1); sondado com python-chess antes de cobrar da
  heuristica; --strict 282/282, 0 divergencias, nenhum
  padrao novo (PRECISION_VERSION 87). Sondagens descartadas
  com motivo registrado no teste (sem captura, FEN duplicada,
  promocao ilegal, afogamento sem mate e posicao ilegal).
  Evidencia: tests/test_beta275_eval.py (+ testes das Betas
  239 a 274 repinados para 282 casos).
- [x] Fatia 36 dos +4 idiomas: fallback do botao Sair da
  analise (replay-exit-button) corrigido — o || estava dentro
  do comentario desde a fatia 31 e nunca executava; agora e
  codigo real com fallback em portugues para idioma futuro
  sem texto; os 11 idiomas ja tem o texto completo; fallback
  PT dos 7 idiomas e frases dinamicas seguem registrados
  (item 500#497 parcial). Evidencia:
  tests/test_beta275_i18n.py.
- [x] MELHORIAS_500 456/44 e MELHORIAS_300 254/46 (0 itens
  fechados; 497 parcial com nota da fatia 36).
- [ ] Validacao visual/tatil em aparelho real pelo Gabriel
  e PostgreSQL real (servidor local e testes HTTP apenas).

## Beta 282 (2026-12-13, rodada agendada 07:24, item 420 coverage gate)
- [x] Item 420 da MELHORIAS_500 fechado de verdade: pyproject com
  [tool.pytest.ini_options] (testpaths/python_files/pythonpath) e
  [tool.coverage.report] fail_under=85; CI instala
  coverage==7.18.0/pytest==9.2.0 pinados, roda as suites sob
  coverage --parallel-mode com DATABASE_PATH descartavel por suite
  (processo isolado, como antes), combina e impoe o gate no
  coverage report; timeout do job 30->60 min pelo overhead medido.
- [x] Suites de avaliacao (127 test_*_eval.py) plain no mesmo loop:
  bateria da heuristica 3,8s plain vs >120s sob o tracer nesta VM
  (medido); demais suites ~1,1-1,6x sob coverage (medido em 3).
- [x] Cobertura medida localmente: 87% (11209 statements) na
  passada completa de 343 suites sob coverage em 1310s; gate
  provado mordendo (limiar 90 reprova nos dados medidos, 85 passa).
- [x] pytest provado: tests/test_beta282_coverage_gate.py verde
  como script e pelo pytest; suites historicas seguem processos
  isolados por desenho (Beta 138).
- [x] MELHORIAS_500 457/43 (1 fechado: 420); MELHORIAS_300 254/46.
- [ ] CI real no GitHub e PostgreSQL real: pendentes do push/deploy
  do Gabriel (aqui so servidor local e suites SQLite).

## Beta 283 (2026-12-13, rodada agendada 08:00, item 421 CI PostgreSQL)
- [x] Item 421 da MELHORIAS_500 fechado: CI roda bateria PostgreSQL
  (test_persistence + test_beta54_audit + test_beta58_audit +
  smoke_api) contra o servico PG, com schema vazio por suite
  (DROP/CREATE SCHEMA public via psycopg2) e coverage
  --parallel-mode; antes so test_persistence rodava no PG real.
- [x] Suites da bateria conferidas sem SQL so-de-SQLite no codigo
  de teste: beta54/beta58 usam translate_sql puro como entrada;
  execucao real no PG exercita tradutor e pool pelo app.
- [x] Evidencia: tests/test_beta283_pg_ci.py (estrutural, verde
  como script e pelo pytest); YAML do deploy.yml parseado e
  script do passo validado com bash -n.
- [x] MELHORIAS_500 458/42 (1 fechado: 421); MELHORIAS_300 254/46.
- [ ] Primeira execucao real da bateria no GitHub CI e PostgreSQL
  real: pendentes do push/deploy do Gabriel (sem PostgreSQL
  nesta VM; aqui servidor local e suites SQLite).

## Beta 284 (2026-12-13, rodada agendada 08:30, item 219 matriz de testes)
- [x] Item 219 da MELHORIAS_500 fechado de verdade: matriz unica
  tests/test_beta284_lote_a.py (28 checagens) prova farm do par
  (fator 1,0/0,5/0,25 + contagem no banco), zero repetido
  (settle 2x = 2 registros, ratings iguais), oraculo (alternativa
  409, sem LIMIT 200), analise pura sem 500, selo
  (assistido revoga/limpo mantem), restore (200 depois 409,
  exatamente 1 ativa), relogio (claim_timeout paga 1x) e
  resign/empate (rei pelado = empate 1x; cancel nao consome).
- [x] Nenhum comportamento do jogo mudou: so teste novo + versao
  beta284 (config, SW shell-v284 + precache, assets ?v=beta284);
  CSS intocado (regra do toast em modo foco preservada).
- [x] MELHORIAS_500 459/41 (1 fechado: 219); MELHORIAS_300 254/46.
- [ ] Teste em aparelho real e CI/PostgreSQL reais: pendentes do
  push/deploy do Gabriel (sem PostgreSQL nesta VM).

## Beta 285 (2026-12-13, rodada agendada 08:51, item 416 assinatura de assets)
- [x] Item 416 da MELHORIAS_500 fechado de verdade: os 41 SVG
  originais (25 avatars, 15 banners, capybara-icon.svg) ganharam
  assinatura embutida em <metadata> (dc:creator/dc:rights
  "Capybara Chess") + comentario de origem; desenho inalterado,
  nada visivel muda (marca legivel em avatar pequeno poluiria a
  interface; SEGURANCA.md aceita assinatura discreta).
- [x] Pecas/skins (168 cburnett) seguem sem assinatura de autoria
  do projeto (licenca original deles, NOTICE.md); gate
  scripts/check_asset_signatures.py no CI reprova original sem
  assinatura, terceiro assinado e XML quebrado; --write assina
  asset original novo. Evidencia: tests/test_beta285_asset_signature.py.
- [x] Versao beta285 (config, SW shell-v285 + precache, assets
  ?v=beta285); nenhum comportamento do jogo mudou; CSS intocado
  (regra do toast em modo foco preservada byte a byte).
- [x] MELHORIAS_500 460/40 (1 fechado: 416); MELHORIAS_300 254/46.
- [ ] Teste em aparelho real e CI reais: pendentes do push/deploy
  do Gabriel.

## Beta 286 (2026-12-13, rodada agendada 09:06, item 497 parcial Intl/gate)
- [x] Gate i18n nos 10 idiomas nao-PT: tests/i18n_coverage_test.js
  exige traducao real nos +4 (zh/uk/tr/ar) para os 310 literais;
  fallback em ingles do pagePhrases nao conta como traduzido.
  Evidencia: node tests/i18n_coverage_test.js (310 x 10) +
  tests/test_beta286_i18n.py.
- [x] Datas do servidor via Intl: formatServerDateIntl no historico
  de partidas e no replay (antes slice(0,10) cru); com hora sem fuso
  = UTC (precedente formatAccountSessionDate), so data = meia-noite
  local, calendario invalido/numerico vira vazio. Provado em Node
  (13.12.2026 em de-DE sob America/Sao_Paulo; 2026-02-30 -> vazio).
- [x] Numeros via Intl: stats do perfil (partidas/vitorias/empates/
  derrotas), saldo lbl-coins e shop-coins por formatNumberIntl.
- [x] Trava das mensagens do servidor: 386 distintas; 276 sem
  traducao em en (336 nos +4) — teste reprova crescimento da base.
  Fechar o 497 exige traduzir as 276 em fatias futuras.
- [x] MELHORIAS_500 460/40 (0 fechados; 497 parcial com nota da
  Beta 286); MELHORIAS_300 254/46 (0 fechados).
- [ ] Teste em aparelho real e CI reais: pendentes do push/deploy
  do Gabriel.

## Beta 287 (2026-12-13, rodada agendada 09:33, item 470 fechado)
- [x] Performance do tradutor (500#470 FECHADO): TreeWalker expoe
  ELEMENT+TEXT e poda subarvores ocultas/nao-traduziveis na raiz
  (nem desce nelas); raiz nunca rejeitada (Beta 116); cache por pai
  segue no texto. setLanguage sem fallback document.body: cada
  tela/modal traduz na exibicao. playGiftReveal traduz o overlay
  do presente ao abrir (antes PT em qualquer idioma).
  Evidencia: tests/test_beta287_perf.py.
- [x] Versao beta287 (config, SW shell-v287 + precache, assets
  ?v=beta287); backend intocado fora o APP_VERSION; CSS intocado
  (regra do toast em modo foco preservada byte a byte).
- [x] MELHORIAS_500 461/39 (1 fechado: 470); MELHORIAS_300 254/46.
- [ ] Teste em aparelho real e CI reais: pendentes do push/deploy
  do Gabriel.

## Beta 288 (2026-12-13, rodada agendada 10:18, item 56 fechado)
- [x] Revisao EOL das libs de CDN (500#56 FECHADO): SRI sha384 +
  crossorigin nas 4 libs sem integridade (chessboard CSS/JS,
  chess.js, confetti) via scripts/aplicar_sri.py (falha se o CDN
  divergir do pin); jQuery sha256 reconferido. Hashes reconferidos
  contra o CDN ao vivo na rodada. Nota Beta 288 em SEGURANCA.md:
  confetti 1.9.4 e atual; chessboardjs 1.0.0 unica publicada
  (chessboard2 = redesenho); chess.js 0.10.2 pinado porque a 1.x
  quebra a API (redesenho do front).
  Evidencia: tests/test_beta288_cdn_review.py.
- [x] Sonda offline de calibracao UCI_Elo (500#350 PARCIAL):
  tools/calibrate_uci_elo.py com pares casados; sonda 1 contra
  ilimitado saturou 0/8 (documentado no script); referencia
  padrao corrigida para Elo fixo no meio da faixa. Item 350
  segue aberto ate calibracao completa com ancora absoluta.
- [x] Versao beta288 (config, SW shell-v288 + precache, assets
  ?v=beta288); backend intocado fora o APP_VERSION; CSS intocado
  (regra do toast em modo foco preservada byte a byte).
- [x] MELHORIAS_500 462/38 (1 fechado: 56); MELHORIAS_300 254/46.
- [ ] Teste em aparelho real e CI reais: pendentes do push/deploy
  do Gabriel.

## Beta 289 (2026-12-13, rodada agendada 10:33, item 497 parcial fatia 1)
- [x] Mensagens do servidor traduzidas, fatia 1 (500#497 PARCIAL):
  40 mensagens sem placeholder (analise em andamento, dica na
  propria partida, mensagem max 200, senha nova diferente, opcoes
  booleanas, partida encerrada/mudou, regra dos 50 lances, revanche
  Bermuda, regra da senha 7-128, acesso nao autorizado, autenticacao
  necessaria x4, acoes invalidas/proibidas, clube/convite/amigo,
  analise cancelada/indisponivel, check-in, cofre, conclusao de
  partida ativa, confirmacao de reinicio) traduzidas nos 10 idiomas
  nao-PT em featurePhrases (en/es/fr/ru/de/hi) e
  additionalPagePhrases (zh/uk/tr/ar). Faltas: 276->236 (en/es/fr/
  ru/de/hi) e 336->296 (+4). Restam 236 mensagens; item 497 segue
  aberto ate zerar (com placeholder/f-string = fatias proprias).
  Evidencia: tests/test_beta289_i18n.py; bases do test_beta286
  baixadas 276->236 / 336->296.
- [x] Versao beta289 (config, SW shell-v289 + precache, assets
  ?v=beta289); backend intocado fora o APP_VERSION; CSS intocado
  (regra do toast em modo foco preservada byte a byte).
- [x] MELHORIAS_500 462/38 (0 fechados; 497 parcial); MELHORIAS_300 254/46.
- [ ] Teste em aparelho real e CI reais: pendentes do push/deploy
  do Gabriel.

## Beta 289 final — Lote A (2026-12-13, pacote final unico)
- [x] Mensagens do servidor completas (500#497 FECHADO): restante
  traduzido nos 10 idiomas nao-PT (234 mensagens/modelos +
  61 so-+4 + 23 extras HTTP/motivos de encerramento);
  f-strings via serverMessagePatterns no cliente com valor
  preservado; extracao dos gates normalizada; faltas
  236/296 -> 0/0. Evidencia: tests/test_beta289_final_a.py,
  tests/test_beta286_i18n.py, tests/test_beta289_i18n.py.
- [x] Lockfile com hashes (500#91/#411 FECHADOS): sha256 de
  todos os arquivos de cada versao no PyPI
  (scripts/generate_lockfile_hashes.py), CI/Docker com
  --require-hashes, gate sem rede em
  scripts/check_lockfile.py. Provado pip install 3.12 +
  download cp314 com hashes (22/22).
- [ ] Calibracao UCI_Elo (500#350 ABERTO): sem binario
  Stockfish nesta VM (conferido 2026-12-13); rodar
  tools/calibrate_uci_elo.py onde ha Stockfish (CI/deploy)
  e registrar ancora absoluta. Nao fingir calibracao.
- [x] Sem bump (beta289); CSS intocado (toast foco
  preservado); backend intocado.
- [x] MELHORIAS_500 nesta copia 465/35 (lote A fechou
  497/91/411; reconciliar na fusao); MELHORIAS_300 254/46.
## Beta 289 FINAL — Lote B backend (2026-12-13)
- [x] 500#204 orcamento global do motor (consume_global_budget
  atomico, recusa nao consome; analise 20/posicao 3/dica 2, teto
  120 un/min agregado; cache e partida fora) + semaforo de analise
  reserva 1 slot p/ bot (ENGINE_SLOTS-1).
- [x] 500#110 relogio do bot desconta tempo real nos 3 caminhos
  (_bot_clock_elapsed, teto sanidade 10 s); graca de 1 s removida.
- [x] 500#141 link bearer mantido por decisao (produto = compartilhar
  link; 96 bits, 1 dia, cancelavel, Google) + bloqueio social no
  join por link (409 generico, sem revelar bloqueio).
- [x] 500#224 senha nova de clube 8+ (criar/trocar, error_code
  club_password_length + min/max; mensagem reusada ja traduzida);
  senha antiga curta segue no join com lockout existente.
- [x] 500#262 desafio direto sem faixa forcada por decisao (amigos,
  rated=0, aceite livre com opt-out/bloqueio/cooldown; ritmo
  canonico 10 s-2 h/inc 60).
- [x] 500#174 join ranqueado com escopo ranked-join:{usuario} no
  Postgres (sem advisory global); SQLite mantem BEGIN IMMEDIATE
  inerente. Claim guardado + trava do par preservados.
- [x] 500#202 selos: skip sem achievements + agregacao restrita a
  detentores/selos; cura de cargo so grava divergente. Demais curas
  ja condicionais sobre tabelas pequenas (rede de seguranca).
- [x] 500#203/#388 heartbeat ocioso: sem atividade e sem
  ativa/waiting/revanche pendente nao toca o banco (scale-to-zero);
  atividade acorda gravando carimbo fresco sincronamente; com
  partida, 15 s SQLite/60 s PG e congelamento intactos.
- [x] 500#321 candidatas de guerra/torneio: meios-lances no SQL
  (chave uci), sem historico JSON; ja pontuada fora da consulta.
- [x] 500#352 analise threads/hash pelo pool (2+ slots: 1/32 MB;
  1 slot: 2/64), agregado <=2 threads/64 MB.
- [x] Conferencia 5x: (1) diff linha a linha revisado; achado:
  orcamento consumido antes do semaforo — ordem invertida (503 nao
  gasta orcamento) e import morto BOT_MIN_THINK_SECONDS removido.
  (2) Borda/corrompido: custo podre fail-closed, history NULL vira
  0 meios-lances, inicio futuro nao credita relogio, senha legada
  curta entra. (3) Corrida/transacao: orcamento atomico sob trava;
  heartbeat wake reivindicado sob trava e tick reconfere atividade;
  join sem trava global mantem claim guardado/trava do par (sem
  deadlock novo: escopo proprio nao segura user-games). (4)
  Permissoes: bloqueio no join apos Google e antes de perfis
  Bermuda, 409 generico; orcamento so em calculo novo autorizado.
  (5) Regressao: test_beta289_final_b.py verde; amostra beta56/72/
  130/137/138/145/159/284 + time_controls/online/persistence
  verdes; beta178 (snapshot senha 4) e beta133 (configure 2/64)
  falham pelo comportamento novo intencional — atualizar snapshots
  na fusao; test_beta289_i18n faltas cairam 236->234/296->294
  (2 mensagens sem traducao removidas), atualizar base na fusao.
- [x] MELHORIAS_500 473/27 (11 fechados no Lote B); MELHORIAS_300
  254/46 inalterada. Sem frontend/CSS; versao segue beta289.
- [ ] Teste em aparelho real, PostgreSQL real e push/deploy:
  pendentes do Gabriel (fora do lote).
## Beta 289 FINAL — Lote C + fila Kids/ABC (2026-12-13)

- [x] Economia/anti-cheat: fila ranqueada so ritmo pronto (500#120),
  selo max 2 vitorias contadas/dia (500#127), desafio de clube
  ranqueado ate 3 do par/dia e so ritmo pronto (500#275), amistoso
  sem XP/trofeu (500#312), Estudos teto diario 400/150-fast (500#335),
  Bermuda piso de 400 abaixo do jogador (500#339). Decisoes delegadas
  por Gabriel registradas nos itens. Evidencia:
  tests/test_beta289_final_c.py.
- [x] Kids/ABC: alinhamento fino igual ao online, narracao no ABC
  (11 idiomas), precache offline do ensino, progresso na conta
  (/studies/learning-progress, whitelist), sem rolagem automatica
  (ranking Bermuda e proposta de empate). 500#500 parcial (manifest,
  44px, IDs de contrato provados).
- [x] MELHORIAS_300: 182 fechado; 137/300 parciais. Nesta copia:
  MELHORIAS_500 468/32, MELHORIAS_300 255/45 (antes da fusao dos lotes).
- [ ] Teste em aparelho real (Kids/ABC visual e narracao) e deploy:
  pendentes do Gabriel.


## Beta 289 FINAL — pacote único (2026-12-13)
- [x] Lote A: 497 (mensagens do servidor traduzidas nos 10 idiomas, faltas zero), 91/411 (lockfile com hashes, --require-hashes no CI/Docker); 350 bloqueado sem Stockfish na VM (sonda pronta).
- [x] Lote B: 110, 141, 174, 202, 203, 204, 224, 262, 321, 352, 388 fechados com teste (tests/test_beta289_final_b.py).
- [x] Lote C: 120, 127, 275, 312, 335, 339 fechados; 500 parcial em fatias provadas; fila Kids/ABC completa (alinhamento fino, narração ABC 11 idiomas, precache offline, progresso sincronizado na conta, rolagem automática removida).
- [x] MELHORIAS_300: 182 fechado; 137/300 parciais; 45 restantes de redesenho documentados.
- [x] Contagem final: MELHORIAS_500 482/18, MELHORIAS_300 255/45. Conferência 5x por lote + fusão; snapshots de testes atualizados com motivo (contagens i18n/ids/assets, hashes AST re-travados, fixtures do selo 2/dia, senha de clube 8+).
- [ ] Pendências de Gabriel: push/deploy, DATABASE_URL PostgreSQL no Render, código ADM 16+, teste em aparelho real.

## Beta 297 — rolagem do rank + busca de nick (2026-12-13)
- [x] Rank online e Bermuda rolam no celular com a pagina (sem caixa interna abaixo da dobra), linha #1 inteira, poll de 15s sem zerar a rolagem; clubes/missoes idem; desktop mantem lista interna.
- [x] Busca de nick acha por username/display, trecho, caixa diferente, underscore e sem acento, no rank (online/Bermuda, mesmo sem perfil Bermuda no modo) e em Amigos; Enter pesquisa; erro aparece; propria conta marcada "Voce".
- [ ] Teste em aparelho real da 297: pendente do Gabriel (rolagem e busca).
- [x] Conta que resgatou o codigo ADM recebe catalogo premium completo (inclusive itens futuros) + 100 pentacoins uma unica vez, retroativo e no resgate novo, sem virar admin e sem vazar p/ conta comum/promo publico.
- [ ] Performance do servidor em producao (lentidao geral relatada 2026-12-14): frente da proxima beta, por decisao do Gabriel.

## Beta 313 — latencia: teto do chat da partida dentro do INSERT (2026-12-14)
- [x] POST /game/<id>/chat sem COUNT separado: INSERT ... SELECT guardado pelo teto (subconsulta escalar, mesmo CAST), rowcount decide sucesso/teto. Envio ok 6 -> 5 SQL no trace (sonda 312 vs 313), payloads identicos (success; 400 de teto sem gravar). Trava de escopo, participante/status e demais erros intocados.
- [x] Conferencia 5x: (1) diff linha a linha 312->313 — so o bloco teto/INSERT de game_chat_send mudou em game.py (resto e bump de versao); (2) borda/corrompido em tests/test_beta313.py — 300a entra e 301a recusa sem gravar, BLOB envia, bot 400, waiting/abortada 400, encerrada gg 200, terceiro 403, inexistente 404, anonimo 401, invalida/vazia/longa 400; (3) corrida/transacao — INSERT guardado atomico na mesma begin_scoped_transaction de antes, recusa grava 0 linhas; (4) permissoes/seguranca/PG — participante conferido antes como sempre, valores so via placeholder, traducao do INSERT...SELECT executada no tradutor (5x ?->%s + RETURNING id do game_chat); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182 (7609d0a8...), 183 (c263d569...), 184 (a444b301...), 185 (8cdc12f8...) e grupo 186-215 (472c3f61...) — hash de cada normalizacao conferido igual ao pino anterior sobre a Beta 312 antes de gravar; pino 'v312'->'v313' do SW no test_beta80.
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 313).
- [ ] Proximos candidatos menores: fundir lista+detalhes do GET /friends (exige desenho com subconsulta aninhada p/ manter o LIMIT antes do JOIN; conferir traducao PG) e demais endpoints sondados nas rodadas seguintes.

## Beta 314 — latencia: lista+detalhes do GET /friends numa SELECT (2026-12-14)
- [x] GET /friends sem a segunda SELECT de detalhes: a subconsulta DISTINCT de nomes (Beta 128) virou base de JOIN com users trazendo id/nome/rating/avatar-ou-hash (Beta 306)/capa/moldura/presenca (Betas 124/149) na mesma leitura; ordem NOCASE, LIMIT 500, DISTINCT e CAST iguais; username UNIQUE+LOWER unico impede duplicacao no JOIN. Quente com amigos 4 -> 3 SQL no trace (sonda 313 vs 314, probe314), payloads identicos campo a campo (com/sem amigos, hash errado, anonimo).
- [x] Conferencia 5x: (1) diff linha a linha 313->314 filtrado do bump — so o bloco de list_friends mudou em social.py (+ pino AST do test_beta180 re-travado com prova e contador 4->3 do test_beta306); (2) borda/corrompido em tests/test_beta314.py (21 checks) — reciproca legada dedupada, conta apagada fora da lista, invisivel offline e online de verdade, pedido expirado fora da caixa, avatar frio integral com reparo e quente sem blob (fase 2 intacta sobre as linhas fundidas), sem amigos 3 SQL como antes, anonimo 401, guarda de fonte sem sql_placeholders na rota; (3) corrida/transacao — somente-leitura, agora num snapshot unico (lista+detalhe da mesma leitura); fase 2 do avatar segue na mesma conexao com reparo guardado como sempre; nenhuma escrita nova; (4) permissoes/seguranca/PG — sessao exigida como sempre, valores so via placeholder (3x ?), LIMIT e constante do modulo (500) como antes, traducao da forma fundida executada no tradutor (?->%s, COLLATE NOCASE->LOWER(friend), provado em teste); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (1349a492...), 179 (4a8ee6ce...) e 180 (58f4e5cb...) — hash de cada normalizacao calculado sobre a Beta 313 conferido igual ao pino anterior de cada teste antes de gravar; contador de SQL do /friends no test_beta306 atualizado 4->3; guarda de formato do test_beta128 atualizada p/ a subconsulta fundida.
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 314).
- [ ] Proximos candidatos menores: sondar demais polls quentes restantes (ex.: /clubs e rankings ja sondados em rodadas anteriores) e seguir com medicao antes/depois.

## Beta 315 — latencia: auto-abort do /state reaproveita a linha ja lida (2026-12-14)
- [x] GET /game/<id>/state sem a releitura do auto-abort: o poll de 800 ms lia a linha completa da partida no topo (_GAME_ROW_COLUMNS) e auto_abort_idle_game relia time_initial/white_time/black_time/game_type/rated/classic_mode numa segunda SELECT na mesma requisicao. Agora o /state passa a linha pronta (clock_row=row, parametro opcional com padrao None em auto_abort_idle_game); sem ela, a leitura segue identica (caminho do /move intocado). Quente 6 -> 5 SQL no trace (sonda 314 vs 315, probe315), payloads identicos campo a campo (quente, anonimo 404, inexistente 404).
- [x] Conferencia 5x: (1) diff linha a linha 314->315 filtrado do bump — so assinatura/corpo de auto_abort_idle_game + a chamada do /state mudaram em game.py (resto e bump de versao 314->315 + SW); (2) borda/corrompido em tests/test_beta315.py (19 checks) — aborto do primeiro lance parado pelo /state com a linha reaproveitada, treino contra bot nunca aborta, chamada direta sem clock_row (caminho do /move) aborta igual, lance fresco nao aborta, ritmo/rated em texto decidem igual, anonimo 404; (3) corrida/transacao — snapshot unico da requisicao (a mesma linha que o payload ja usa); o UPDATE do aborto segue guardado por last_move_time como sempre, e o reparo de last_move_time do /state roda antes e entra pelo parametro separado (clock_row nao contem last_move_time); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo (i18n intacto), autorizacao do /state intocada antes das leituras, nenhuma SQL nova (so a releitura removida), nada a traduzir no PostgreSQL; (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182 (e12ab798...), 183 (393bde5f...), 184 (e63f0f5c...), 185 (fdfb9af6...) e grupo 186-215 (77e8b3de...) — hash de cada normalizacao calculado sobre a Beta 314 conferido igual ao pino anterior antes de gravar (script de re-trave com a normalizacao de cada teste); pino 'v314'->'v315' do SW no test_beta80.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 315).
- [ ] Proximos candidatos menores: sondar os polls restantes (ex.: /ranking/online com COUNT separado do total, 3 SQL a cada 15 s) e seguir com medicao antes/depois.

## Beta 316 — latencia: total do /ranking/online fundido na SELECT (2026-12-14)
- [x] GET /ranking/online sem COUNT separado: o total_players virou subconsulta escalar (SELECT COUNT(*) FROM users WHERE rating IS NOT NULL) AS total_players na mesma SELECT do top 100 (padrao Beta 312 no /auth/me); sem linhas ranqueadas, total 0 por definicao (o COUNT tambem daria 0). Quente anonimo 2 -> 1 SQL no trace (sonda 315 vs 316, probe316.py); logado no topo 3 -> 2; fora do top 100, 5 -> 4. Payloads e bytes identicos campo a campo (anonimo, topo, fora do top 100, sem rating, modo rapid). Ordem, LIMIT 100, presenca/selo/avatar e rank proprio intocados.
- [x] Conferencia 5x: (1) diff linha a linha 315->316 filtrado do bump — so a subconsulta na SELECT e a leitura rows[0]['total_players'] em ranking_online mudaram em social.py (resto e bump de versao 315->316 + SW); (2) borda/corrompido em tests/test_beta316.py (9 checks) — banco sem ranqueados (ranking [] e total 0, sem 500), rating NULL fora do ranking e do total, ordem intacta, anonimo quente com 1 SQL, logado no topo rank 1, sem rating rank None, modo rapid ok; (3) corrida/transacao — somente-leitura num snapshot unico (linhas e total da mesma leitura, mais consistente que as duas leituras de antes); nenhuma escrita nova; (4) permissoes/seguranca/PG — endpoint publico e modo por whitelist como sempre, nenhum parametro novo (subconsulta sem placeholder; ?->%s do tradutor intocado), nada a traduzir de novo; (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (883fe9b7...), 179 (361d167a...) e 180 (f5de3473...) — hash de cada normalizacao calculado sobre a Beta 315 conferido igual ao pino anterior antes de gravar; pino 'v315'->'v316' do SW no test_beta80.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 316).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 317 — latencia: tetos de criacao de partida fundidos numa SELECT (2026-12-14)
- [x] POST /game/create com os tetos conferidos em 1 SELECT: as duas contagens de _creation_limit_error (ativas white/black + waiting creator/white/black) viraram SUM(CASE...) AS active_n/waiting_n na mesma leitura, com COALESCE p/ o caso sem linhas (0 como o COUNT antigo). A funcao roda 2x por criacao (pre-checagem + reconferencia na transacao), entao eram 4 COUNTs; agora 2 leituras. Criacao ok 8 -> 6 SQL no trace (sonda 316 vs 317, probe317.py); teto de pendentes 3 -> 2; teto de ativas 2 -> 2 (curto-circuito ja parava no 1o COUNT). Payloads de erro identicos; limites (3 ativas, 10 pendentes), mensagens e campos intocados.
- [x] Conferencia 5x: (1) diff linha a linha 316->317 filtrado do bump — so o corpo de _creation_limit_error em game.py mudou (resto e bump de versao 316->317 + SW + pinos); (2) borda/corrompido em tests/test_beta317.py (16 checks) — criacao ok com 6 SQL e a SELECT fundida 2x sem COUNT separado, teto de ativas 409 com a mensagem da 316 e so 1 SELECT (pre-checagem), teto de pendentes 409 com 2 SQL, borda 9 (2+7) cria, linha creator-only active fora da conta de ativas, waiting como white dentro da conta de pendentes, guarda de fonte sem COUNT restado; (3) corrida/transacao — as duas contagens agora vem do mesmo snapshot na mesma conexao (mais consistente que as duas leituras de antes), nos mesmos dois pontos de chamada (pre-checagem e reconferencia dentro da transacao escopada); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, valores so via placeholder (8x ?), traducao PostgreSQL conferida via translate_sql (SUM(CASE) e CAST intactos, sem residuo de ?); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182 (5e2f766f...), 183 (9b556e13...), 184/185 e grupo 186-215 (0475f418...) — hash de cada normalizacao calculado sobre a Beta 316 conferido igual ao pino anterior antes de gravar (repin_ast317.py/repin_ast317b.py); pino 'v316'->'v317' do SW no test_beta80.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 317).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois (ex.: contagens gêmeas do detalhe do clube).

## Beta 318 — latencia: contagens de mensagens do clube fundidas numa SELECT (2026-12-14)
- [x] GET /clubs/<id> com total + semana de club_messages em 1 SELECT: COUNT(*) AS total_n + COALESCE(SUM(CASE WHEN CAST(sent_at AS TEXT) >= ? AND < ? THEN 1 ELSE 0 END), 0) AS week_n em _club_extra_payload (social.py), mesmos predicado CAST, filtro club_id e janela _club_week_bounds. Membro quente 37 -> 36 SQL no trace (sonda 317 vs 318, probe318.py); visitante 23 -> 22; clube vazio 36 -> 35. Payloads identicos campo a campo (so o timestamp de criacao do clube difere entre as sondas); missao messages, relatorio semanal, chat50 e zeragem do visitante (Beta 138) intocados.
- [x] Conferencia 5x: (1) diff linha a linha 317->318 filtrado do bump — so o bloco das duas contagens em social.py mudou (resto e bump de versao 317->318 em 252 arquivos + SW + pinos); (2) borda/corrompido em tests/test_beta318.py (22 checks) — SELECT fundida 1x sem nenhum COUNT separado, 3 da semana + 2 velhas fora, clube vazio 0/0 pelo COALESCE, chat50 desbloqueado com 50 no total, visitante zerado, anonimo 401 com 0 SQL, contadores 36/22/35; (3) corrida/transacao — as duas contagens vem do mesmo snapshot na mesma conexao (mais consistente que as duas leituras de antes); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, valores so via placeholder (3x ?), traducao PostgreSQL conferida via translate_sql (COALESCE/SUM(CASE)/CAST intactos, sem residuo de ?); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (41766b49...), 179 (797e41f8...) e 180 (2dd2fdbc...) — hash de cada normalizacao calculado sobre a Beta 317 conferido igual ao pino anterior antes de gravar (repin_ast318.py/repin_ast318b.py); pino 'v317'->'v318' do SW no test_beta80; contador do clube quente no test_beta306 33 -> 32 com comentario Beta 318.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 318).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 319 — latencia: contagens de presentes pendentes fundidas numa SELECT (2026-12-14)
- [x] POST /gifts com pendentes do remetente + destinatario em 1 SELECT: COALESCE(SUM(CASE WHEN CAST(sender...) THEN 1 ELSE 0 END),0) AS sender_n + COALESCE(SUM(CASE WHEN CAST(recipient...) THEN 1 ELSE 0 END),0) AS recipient_n sobre (sender = ? OR recipient = ?) AND _gift_window em send_gift (social.py), mesmos predicado CAST, janela de 7 dias e tetos (20/50). Linha X->Y conta nos dois lados como nos COUNTs antigos; COALESCE da o 0 sem linhas. Envio ok 14 -> 13 SQL no trace (sonda 318 vs 319, probe319.py); teto remetente 10 -> 9; teto destinatario 10 -> 9. Payloads identicos campo a campo; duplicado 409, nao-amigo 403, debito guardado e saldo intocados.
- [x] Conferencia 5x: (1) diff linha a linha 318->319 filtrado do bump — so o bloco das duas contagens em social.py mudou (resto e bump de versao 318->319 em 253 arquivos + SW + pinos); (2) borda/corrompido em tests/test_beta319.py (23 checks) — envio ok com 13 SQL e SELECT fundida 1x sem COUNT separado, duplicado pendente 409 sem gravar, bordas 19 envia / 20 recusa e 49 envia / 50 recusa sem gravar, 25 vencidos (30 dias) fora da janela nao contam, nao-amigo 403, anonimo 401; (3) corrida/transacao — as duas contagens vem do mesmo snapshot na mesma conexao, dentro da mesma begin_scoped_transaction user:{sender} e _lock_social_pair de sempre; nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, valores so via placeholder (4x ?), traducao PostgreSQL conferida via translate_sql (SUM(CASE)/COALESCE/CAST intactos, sem residuo de ?); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (a8cdbb92...), 179 (8ea11207...) e 180 (72e0e0e0...) — hash de cada normalizacao calculado sobre a Beta 318 conferido igual ao pino anterior antes de gravar (repin319.py); pino 'v318'->'v319' do SW no test_beta80.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 319).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 320 — latencia: check-ins da semana fundidos na leitura do detalhe do clube (2026-12-14)
- [x] GET /clubs/<id> com total/semana de mensagens + check-ins da semana em 1 leitura: UNION ALL rotulado ('msg'/'chk') em _club_extra_payload (social.py) — ramo msg identico ao da Beta 318 (COUNT total_n + COALESCE(SUM(CASE) week_n, 0 AS checkins_n) + ramo chk COUNT(*) de club_events kind='checkin', mesmos predicado CAST, filtro club_id e janela _club_week_bounds (seg-dom UTC). Cada ramo agregado sem GROUP BY devolve 1 linha mesmo no clube vazio. Membro quente 36 -> 35 SQL no trace (sonda 319 vs 320, probe320.py); visitante 22 -> 21; clube vazio 35 -> 34. Payloads identicos campo a campo (missao checkins progress 2 com velho/outro-kind fora, relatorio semanal 3 msg/2 check-ins, chat50 e zeramento do visitante Beta 138 intocados).
- [x] Conferencia 5x: (1) diff linha a linha 319->320 filtrado do bump — so o bloco das contagens em social.py mudou (resto e bump de versao 319->320 em 254 arquivos + SW + pinos); (2) borda/corrompido em tests/test_beta320.py (25 checks) — UNION ALL 1x sem COUNT separado de check-ins, 2 check-ins da semana contam, 1 velho (30 d) e 1 donation da semana fora, clube vazio 0/0, chat50 desbloqueado com 50 no total, visitante zerado, anonimo 401 com 0 SQL, contadores 35/21/34; (3) corrida/transacao — as tres contagens vem do mesmo snapshot na mesma conexao (mais consistente que as duas leituras de antes); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, valores so via placeholder (6x ?), traducao PostgreSQL conferida via translate_sql (UNION ALL/CAST/COALESCE/SUM(CASE) intactos, sem residuo de ?); (5) regressao suite completa + Node (numeros na entrega).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (985add8d...), 179 (7b5b9760...) e 180 (d2bd18ca...) — hash de cada normalizacao calculado sobre a Beta 319 conferido igual ao pino anterior antes de gravar (repin320.py); pino 'v319'->'v320' do SW no test_beta80; contadores do detalhe do clube atualizados em test_beta306 (32->31) e test_beta318 (36/22/35 -> 35/21/34, placeholders 3->6).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 320).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.
## Beta 321 — Voltar ao Menu garantido no fim da partida (prioridade do Gabriel, 2026-12-14)
- [x] Botao Voltar ao Menu visivel e clicavel ao fim da partida em todos os modos/fins (bot, online, Bermuda; mate, desistir, empate, tempo, aborto), celular/tablet/PC, sem rolar e sem sobreposicao, primeiro botao da folha pos-partida. Reproduzido ANTES em Chromium (replica com HTML/CSS reais) e jsdom (JS real): (1) PC — sticky do botao preso a caixa da folha (~280px) soltava ao rolar o painel (~600px de notacao): topo relativo -321 no fim da rolagem; (2) timeout — #timeout-back-bar em fluxo ficava abaixo da dobra no celular com a barra em jogo escondida; (3) foco — com CapybaraBeta ausente, beta-focus ficava apos o fim e o painel seguia display:none (jsdom 320: beta-focus=true depois; 321: false).
- [x] Correcao minima (so visibilidade; regra suprema do Gabriel): CSS desktop — folha inteira sticky no topo do painel + wrapper com altura do conteudo (flex:none) p/ a faixa do sticky ser o painel inteiro (medido depois: topo relativo 17 ate o fim dos 765px); CSS <=1023px — #timeout-back-bar:not(.hidden) fixa na base (z das barras) so visivel; CSS geral — #post-game-controls:not(.hidden){display:flex} sem depender do .flex do Tailwind; JS — remove beta-focus direto apos exitFocus, scrollIntoView nearest guardado no botao e na barra do timeout. Nenhum texto novo (sem i18n novo), nenhum endpoint, Kids intocado, offline preservado (SW v321).
- [x] Conferencia 5x: (1) diff linha a linha 320->321 filtrado do bump — so 3 blocos CSS (capybara-beta.css) + 3 blocos JS (index.html) alem do bump de versao (252 arquivos, padrao das rodadas); (2) borda/corrompido — tests/test_beta321.py (21 checks) + jsdom com JS real nos 3 caminhos (foco ligado via CapybaraBeta real, foco presetado sem CapybaraBeta, timeout) sem excecao e com painel/botoes visiveis; Chromium replica 360x740/768x1024/1280x800 (pos-partida clicavel no centro, timeout fixo visivel, desktop grudado ate o fim); (3) corrida/transacao — nenhuma escrita; scrollIntoView nearest e no-op quando ja visivel (mobile fixo) e so rola o recipiente necessario (PC); remove beta-focus idempotente apos o exitFocus (se o script externo voltar, o toggle segue dono do estado); (4) permissoes/seguranca — sem endpoint/texto novo, sem afrouxar nada (botao segue backToLobby, folha segue pos-partida); (5) regressao suite completa na 321: 500 verdes / 21 falhas pre-existentes frontend (mesmas da 320) / 0 novas — as 27 diferencas iniciais eram pinos de versao/CSS/JS re-travados com motivo (12 auditorias SW rodaram antes do repin e passam isoladas; 14 frontend re-travados: mapa z-index 167, par identico 169, regras 617->620 em 174-178, mapa de vencedores 2106->2119/hash fe5844fb/1669 decls em 184-187 com o metodo conferido reproduzindo os pinos da 320, classList 442 em 205, var() 63 em 206, scrollIntoView 6 em 289) e 1 flaky de timing (test_beta147_backend, credito de 0,1 s, verde isolado). Node 8/8.
- [x] Pinos re-travados com motivo: test_beta294_identity (folha static -> sticky da Beta 321, intento preservado); pinos de versao ?v=beta321/shell-v321/beta.321 nos testes de auditoria/frontend (padrao de toda beta).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado no papel — correcao de bug com prova local).
- [ ] Prova em aparelho real: pendente do Gabriel (subir so a 321, que inclui a 320).

## Beta 322 — latencia: rating+identidade do ranking Bermuda fundidos numa SELECT (2026-12-14)
- [x] GET /classic/ranking com rating do perfil + identidade propria em 1 leitura: UNION ALL rotulado ('rating'/'me') em classic_ranking (user.py) — ramo rating com o mesmo predicado CAST(username/mode) e LIMIT 1, ramo me com o mesmo CAST em users e LIMIT 1; rating volta como TEXTO p/ o _safe_int aplicar a mesma regra ao valor cru. Bots e jogadores na mesma conexao (snapshot unico; antes a segunda metade abria outra conexao so p/ jogadores+identidade). Quente 10 -> 9 SQL e 5 -> 4 conexoes no trace (sonda 321 vs 322); frio 41 -> 40. Payloads identicos campo a campo (blitz, rapid/en, modo invalido, rating 'abc' -> 400, rating texto '725' -> 725, compare322 entre as copias 321/322).
- [x] Conferencia 5x: (1) diff linha a linha 321->322 filtrado do bump — so o bloco do classic_ranking em user.py mudou (UNION + remocao do 2o with/SELECT de identidade), resto e bump de versao 321->322 em 249 arquivos + SW + docs + tests/test_beta322.py novo; (2) borda/corrompido em tests/test_beta322.py (21 checks) — quente 9 SQL/4 conexoes com UNION 1x e nenhum SELECT separado, player com nome/capa/moldura atuais, 711 bots, jogador na lista, rating 'abc' -> 400, rating texto '725' -> 725, gemea BLOB do perfil 200 com rating de uma das linhas, ramos ausentes no UNION direto (0 linhas / so ramo me), anonimo 401, modo invalido -> blitz; (3) corrida/transacao — somente-leitura num snapshot unico na mesma conexao (mais consistente que as duas conexoes de antes); ensure/simulate seguem antes, intocados; nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, valores so via placeholder (3x ?), traducao PostgreSQL conferida via translate_sql (UNION ALL/CAST/LIMIT 1 intactos, sem residuo de ?; LIMIT 1 por ramo impede erro de linha multipla no PostgreSQL com gemea em users/perfis); (5) regressao suite completa na 322: 500 verdes / 21 falhas pre-existentes frontend (mesmas da 321; test_beta209_frontend conferido com as MESMAS falhas nas copias 321 e 322) / 0 novas — as 40 diferencas da 1a passada eram DBs de teste residuais em /tmp e DATABASE_PATH nao exportado no runner caseiro; re-rodadas isoladas com DATABASE_PATH fresco por teste, as 40 passam (105/107/114/117/119/123/124/129 com DB limpo; 120/146-150/159/225/226/305/56/58/59/68/69/71/72/86-93/97/99/persistence/store_readiness com DATABASE_PATH explicito; 289_final_b/c e 294_identity conferidos a parte). Node 8/8.
- [x] Pinos re-travados com prova: apenas pinos de versao do bump em massa (beta.322/?v=beta322/shell-v322/'beta322'/'v322' em 249 arquivos de codigo/testes; historico .md e referencias a tests/test_beta321.py intactos por desenho). Nenhum pino de AST do user.py existe nos grupos 178-215 (social/game/auth) — a suite completa confirma.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 322, que inclui a 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois (ex.: /clubs/list com a leitura de clubes do usuario fundivel via EXISTS; leitores de 1 linha restantes).

## Beta 323 — latencia: "sou membro?" do /clubs/list fundido via EXISTS (2026-12-14)
- [x] GET /clubs/list logado com a membership do usuario na SELECT principal: coluna is_mine via EXISTS(SELECT 1 FROM club_members cm WHERE CAST(cm.username AS TEXT) = CAST(? AS TEXT) AND cm.club_id = clubs.id) em clubs_list (social.py), mesmo predicado CAST de antes; anonimo (sem username) usa literal 0 AS is_mine, sem placeholder. O ? do EXISTS precede os placeholders do WHERE na ordem posicional (params = [username] + LIKEs + rating do recommended). Quente 4 -> 3 SQL (recommended 5 -> 4) no trace, mesma conexao/snapshot (sonda probe323, 322 vs 323). Payloads identicos campo a campo (membro com publico completo, lider com privado completo + is_leader, nao-membro com privado oculto no cartao de visita da Beta 134, busca q, ranking, recommended, anonimo 401).
- [x] Conferencia 5x: (1) diff linha a linha 322->323 filtrado do bump — so o bloco do clubs_list em social.py mudou (EXISTS + params + remocao da leitura separada de club_members + _hidden/is_member via is_mine); resto e bump de versao 322->323 (0.9.0-beta.323, forma escapada em regex, ?v=beta323, shell-v323, 'beta323', 'v323' no test_beta80) + docs + tests/test_beta323.py novo; (2) borda/corrompido em tests/test_beta323.py (19 checks) — quente 3 SQL com EXISTS 1x e nenhum SELECT separado, gemea BLOB de username em club_members mantem is_member via CAST, privado oculto p/ nao-membro e completo p/ lider, anonimo 401, busca/ranking/recommended; (3) corrida/transacao — somente-leitura num snapshot unico (mais consistente que as duas leituras de antes na mesma conexao); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, username so da sessao, valores so via placeholder (1x ? no EXISTS), traducao PostgreSQL conferida via translate_sql (EXISTS/CAST intactos, sem residuo de ?); (5) regressao suite completa na 323: 502 verdes / 21 falhas pre-existentes frontend (mesmas da 322 — test_beta209_frontend e test_beta165_frontend conferidos com FALHAs identicas nas copias 322 e 323) / 0 novas. As diferencas da 1a passada eram pinos de versao/AST do bump re-travados com prova (abaixo) + 2 flakies de DB residuo em /tmp (test_beta141_audit e test_time_controls verdes isolados com DATABASE_PATH fresco). Node 8/8; tests/test_beta321.py PASS na 323 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178 (0aa97ab9...), 179 (a49b79dd...) e 180 (62069c92...) — hash de cada normalizacao calculado sobre a Beta 322 conferido igual ao pino anterior antes de gravar (repin323.py, prova nas 3); rotulos dos checks ganharam "(re-travado Beta 323: /clubs/list EXISTS fundido)"; pino 'v322'->'v323' do SW no test_beta80_audit; pinos de asset ?v=beta323 nos testes 99/127 (forma ?v=betaNNN, sem o prefixo 0.9.0-).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 323, que inclui 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois (leitores de 1 linha restantes, ex.: rating do recommended do /clubs/list via subquery escalar).

## Beta 324 — latencia: rating do recomendado do /clubs/list fundido via subquery escalar (2026-12-14)
- [x] GET /clubs/list?sort=recommended com o rating do usuario na propria ORDER BY: subquery escalar `(SELECT CASE WHEN COALESCE(CAST(rating AS INTEGER), 400) > 1000000000000000 OR ... < -1000000000000000 THEN 400 ELSE COALESCE(...) END FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1)` em clubs_list (social.py), mesmo predicado CAST e mesmo COALESCE de antes; o teto de magnitude do _safe_int (abs > 10^15 volta ao fallback) refeito no SQL sobre o valor ja castado. Sem linha de usuario a subquery vem NULL e os dois primeiros termos da ordenacao (recruiting_open, ABS) viram constantes via CASE WHEN ... IS NULL, caindo na ordenacao padrao (member_count DESC, id ASC) como o ramo `my_rating is None` de antes. Os 3 ? da subquery vem apos EXISTS/WHERE na ordem posicional. Recommended 4 -> 3 SQL no trace em todas as variantes (sonda probe324, 323 vs 324), mesma conexao/snapshot. Payloads identicos campo a campo, ordem incluida (rating 900, 'zzz', NULL, gigante, '725', padrao, ranking, busca, anonimo 401).
- [x] Conferencia 5x: (1) diff linha a linha 323->324 filtrado do bump — so o bloco do clubs_list em social.py mudou (subquery escalar + CASEs da ORDER BY + params; remocao do SELECT separado de rating e do _safe_int local); resto e bump de versao 323->324 (0.9.0-beta.324, ?v=beta324, shell-v324, 'beta324', 'v324' no test_beta80) + docs + tests/test_beta324.py novo + contador do recommended no test_beta323 (4->3); (2) borda/corrompido em tests/test_beta324.py — recomendado com 5 clubes de min_rating/recruiting/member_count distintos: rating 900 ordena exato>perto>empate por membros>fechado por ultimo, 'zzz' CAST 0, NULL 400, gigante '999...9' volta a 400 pelo teto (sem a ordem invertida do valor cru), texto '725' CAST 725, gemea BLOB de username em club_members mantem is_member via CAST, privado oculto p/ nao-membro e completo p/ lider, anonimo 401; (3) corrida/transacao — somente-leitura num snapshot unico na mesma conexao (mais consistente que as duas leituras de antes); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, username so da sessao, valores so via placeholder (6x ? conferidos no translate_sql: EXISTS + 2 LIKEs + 3 subqueries, CASE/LIMIT 1/CAST intactos, sem residuo de ?); (5) regressao suite completa na 324: 524 arquivos — 503 verdes / 21 falhas pre-existentes frontend (mesmas da 323, conferidas identicas nas copias 323 e 324: test_beta209_frontend seletores 125, test_beta165_frontend !important/z-index, test_beta182_frontend 620 regras/1669 declaracoes) / 0 novas. A 1a passada paralela deu 480/44: 23 diferencas eram o padrao escapado `0\.9\.0-beta.323` (ultimo ponto sem escape) esquecido no bump inicial em 35 testes frontend — corrigido e re-rodados isolados com DATABASE_PATH fresco, os 23 passam (incl. flakies de timing test_beta147_backend e test_time_controls, verdes isolados como nas rodadas anteriores). Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 324 (botao Voltar ao Menu intocado), tests/test_beta323.py PASS com o contador atualizado.
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178/179/180 (repin324.py, hash da 323 conferido igual ao pino anterior antes de gravar o novo da 324); pino 'v323'->'v324' do SW no test_beta80_audit; contador de SQL do recommended no test_beta323 (4->3); contador de usos de CLUB_RATING_FALLBACK nos testes 178/180 (19->21: +4 na subquery escalar, -2 do SELECT/_safe_int removidos); padrao escapado `0\.9\.0-beta.323`->324 em 35 testes frontend (forma com o ultimo ponto sem escape, pega pela 1a passada da suite).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 324, que inclui 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 325 — latencia: meu rank do /ranking/online fundido numa SELECT (2026-12-14)
- [x] GET /ranking/online com o rank proprio na mesma leitura: para usuario logado fora do top 100, id/rating e a contagem de quem esta a frente vem numa SELECT so — `(SELECT COUNT(*) FROM users u2 WHERE CAST(u2.rating AS INTEGER) > CAST(users.rating AS INTEGER) OR (CAST(u2.rating AS INTEGER) = CAST(users.rating AS INTEGER) AND u2.id < users.id)) AS ahead` com LIMIT 1, mesmo CAST e mesmo desempate por id (Beta 95). Se o rating gravado for texto corrompido e o saneado (_safe_int, Beta 86) divergir do CAST, o COUNT legado roda com o valor saneado (fallback, payload identico). Medido local (sonda probe325, 324 vs 325): logado fora do top 100 4 -> 3 SQL em blitz/rapid/bullet (rating inteiro, texto '725', float e BLOB numerico); rating NULL 3 -> 3 (rank None, total 107); 'zzz' e '1_000' 4 -> 4 pelo fallback; gigante satura o CAST e cai no topo (2 SQL, rank 1, inalterado); anonimo quente 1 SQL, topo 2 SQL, vazio 3 SQL — todos inalterados. Payloads identicos campo a campo nos 18 cenarios (a menos do flag online de presenca, nao tocado pela mudanca). Snapshot unico na mesma conexao; nenhuma escrita nova. Botao Voltar ao Menu da 321 intocado (tests/test_beta321.py PASS na 325); Kids intocado (diff so ?v= do bump); sem texto/endpoint/i18n novo.
- [x] Conferencia 5x: (1) diff linha a linha 324->325 filtrado do bump — so o bloco do ranking_online em social.py mudou (SELECT fundida + gate saneado==CAST + fallback legado verbatim); resto e bump de versao 324->325 (0.9.0-beta.325, ?v=beta325, shell-v325, 'beta325', 'v325' no test_beta80, forma escapada beta\.325) em 252 arquivos + docs (changelog/LISTA R33/REQUISITOS) + tests/test_beta325.py novo; (2) borda/corrompido em tests/test_beta325.py (20 checks): fonte sem o SELECT separado, COUNT legado 1x, gate presente; PG via translate_sql (1 placeholder, CAST/LIMIT 1 intactos); comportamento com 105 ranqueados sinteticos: anonimo 1 SQL total 108, rank 1/rank 2 no topo, fora do top 100 rank 108 com 3 SQL, rapid igual, NULL rank None total 107, 'zzz'/'1_000' rank 108 pelo saneado no fallback com 4 SQL, '725' fundido com 3 SQL, gigante rank 1 pela saturacao do CAST; (3) corrida/transacao — leitura unica em snapshot (mais consistente que as duas leituras sequenciais de antes); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, username so da sessao, valores so via placeholder (1x ? conferido no translate_sql da forma fundida completa: subconsulta correlata/CAST/LIMIT 1 intactos, sem residuo de ?); (5) regressao suite completa na 325: 525 arquivos — 1a passada 489 verdes/36 falhas: 11 eram o topo do changelog ainda na 324 (audits 136-141, learning 235-238, asset 285 — escritos antes da re-rodada), 152 (timing 250x711 sob carga paralela) e 169 (fronteira de 89 s da presenca) flakies de carga, 147_backend e time_controls flakies conhecidos; re-rodados isolados com DATABASE_PATH fresco, os 15 passam. Final: 504 verdes / 21 falhas pre-existentes frontend (165/166/179-183/209-222, mesmas da 324) / 0 novas. Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 325 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178/179/180 (repin325.py, hash da 324 conferido igual ao pino anterior nas 3 antes de gravar o novo da 325: 1041f4d5.../1a7b35ca.../1b498dc9...); bump 324->325 nas formas literais em 252 arquivos de codigo/teste (docs .md fora do bump, historico preservado).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 325, que inclui 324, 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 326 — latencia: COUNT e status do jogo fundidos na SELECT da vaga da fila ranqueada (2026-12-14)
- [x] GET /matchmaking/ranked/status com waiting_same_tc (COUNT dos waiting do mesmo ritmo) e game_status (status do jogo pareado) como subqueries na SELECT da propria vaga em ranked_queue_status (game.py) — mesmos predicados CAST de antes; o CASE do COUNT espelha _as_text(NULL)='' do COUNT legado. O gate _cast_fiel so usa o valor fundido quando CAST(x AS TEXT) == _as_text(x) por construcao (texto, NULL ou BLOB utf-8 valido); BLOB invalido e numeros rodam o SELECT/COUNT legado verbatim (mesmo padrao de gate da Beta 325). Medido local (sonda probe326, 325 vs 326): waiting 9-10 -> 8-9 SQL por poll (~2 s), matched ativo/BLOB 7 -> 6, matched finalizado/inexistente 8 -> 7 (SELECT fundida + DELETE), idle 14 -> 14 (1a chamada com varredura, inalterado), anonimo 0 -> 0, tc BLOB invalido 8 -> 8 pelo COUNT legado. Payloads identicos campo a campo nos 12 cenarios (a menos de queued_seconds, relogio). Snapshot unico na mesma conexao; nenhuma escrita nova alem do DELETE existente do matched sem jogo ativo. Botao Voltar ao Menu da 321 intocado (tests/test_beta321.py PASS na 326); Kids intocado (diff so ?v= do bump); sem texto/endpoint/i18n novo.
- [x] Conferencia 5x: (1) diff linha a linha 325->326 filtrado do bump — so o bloco do ranked_queue_status em game.py mudou (2 subqueries + _cast_fiel + ramos com fallback legado); resto e bump de versao 325->326 (0.9.0-beta.326, ?v=beta326, shell-v326, 'beta326', 'v326' no test_beta80, forma escapada beta\.326) em 253 arquivos + docs (changelog/LISTA R34/REQUISITOS) + tests/test_beta326.py novo; (2) borda/corrompido em tests/test_beta326.py (24 checks): fonte com as 2 subqueries + gate + legados 1x cada; PG via translate_sql (1 placeholder, COUNT/CASE/rq2 intactos); comportamento — anonimo 401 0 SQL, idle quente 6 SQL, waiting sozinho/com outros (3)/tc BLOB valido (2) sem COUNT separado no trace, tc BLOB invalido waiting_players 1 pelo COUNT legado no trace, matched ativo e game_id BLOB valido matched sem SELECT separado de games (6 SQL == idle), matched finalizado/inexistente idle + vaga apagada (idle+DELETE), allow_other=1 mantido; (3) corrida/transacao — leitura unica em snapshot (mais consistente que as leituras sequenciais de antes); rematch segue recebendo a vaga ja lida (Beta 308) e o DELETE do matched sem jogo ativo segue so da propria vaga (Beta 129); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, username so da sessao, valores so via placeholder (1x ? conferido no translate_sql da forma fundida completa: subqueries correlatas/CAST/CASE intactos, sem residuo de ?); (5) regressao suite completa na 326: 526 arquivos — 1a passada paralela 472 verdes/54 falhas: 30 eram pinos AST do game.py nos testes backend 184-215 (re-travados com prova via repin326b.py, hash da 325 conferido igual ao pino anterior em cada um antes de gravar o da 326), 21 frontend pre-existentes (165/166/179-183/209-222, FALHAs conferidas identicas nas copias 325 e 326 no test_beta209_frontend) e 3 flakies de carga conhecidos (test_beta141_audit analise deterministica, test_beta147_backend e test_time_controls timing). Re-rodados isolados com DATABASE_PATH fresco, os 33 (30 repinados + 3 flakies) passam. Final: 505 verdes / 21 falhas pre-existentes frontend / 0 novas. Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 326 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182/183 (repin326.py: 2262db03.../afd8304d...) e nos testes backend 184-215 (repin326b.py, _hash_normalizado() de cada arquivo: hash da 325 conferido igual ao pino anterior nos 30 antes de gravar o novo da 326 — 87d94c96... no 184, df91e22d... no 185, 3bb9b3f6... nos demais).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 326, que inclui 325, 324, 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 327 — latencia: rating do cabecalho do /state reusado da leitura dos dois lados (2026-12-14)
- [x] GET /game/<id>/state (poll de 800 ms) com o describe_ratings inicial reusando as linhas ja lidas no poll: a SELECT de identidade dos dois lados (game.py) ja traz rating/calib2_games (sem SQL novo) e os perfis Bermuda dos dois vem num unico `IN (?, ?)` com CAST(mode); contra bot, a leitura do humano traz rating/calib2_games na mesma SELECT (era player_identities + SELECT separado do describe). Os parametros pre_* do describe_ratings (core/rating.py) tem a sentinela RATING_PRE_NOT_READ como padrao (= legado SQL de sempre) e None explicito = linha confirmadamente inexistente na leitura previa. Reuso so com exatamente 0/1 linha por conta (gemeo volta ao legado) e, contra bot, so quando o humano lido e o ator; as chamadas pos-liquidacao (retry de liquidacao incompleta e encerramento neste poll) seguem SEM os parametros, relendo o rating novo. Medido local (sonda probe327, 326 vs 327): PvP online quente 6 -> 4 SQL, PvP Bermuda 7 -> 5, bot online 4 -> 3, bot Bermuda 5 -> 4, adversario sem conta 5 -> 3; espectador 4 e anonimo 1 inalterados. Payloads identicos campo a campo nos 10 cenarios (a menos dos relogios, +-1 s). Botao Voltar ao Menu da 321 intocado (tests/test_beta321.py PASS na 327); Kids intocado (diff so ?v= do bump); sem texto/endpoint/i18n novo.
- [x] Conferencia 5x: (1) diff linha a linha 326->327 filtrado do bump — so os blocos do /state em game.py (SELECT de identidade estendida, IN de perfis, leitura do humano do bot, chamada inicial com pre_*) e o describe_ratings em rating.py (sentinela + 4 parametros opcionais com fallback legado) mudaram; resto e bump de versao 326->327 (0.9.0-beta.327, ?v=beta327, shell-v327, 'beta327', 'v327' no test_beta80, forma escapada beta\.327) em 254 arquivos + docs (changelog/LISTA R35/REQUISITOS) + tests/test_beta327.py novo + contadores de SQL do /state nos testes 307 (5->3 quente, 6->4 sem parametro) e 315 (5->4) atualizados com a medicao + pinos AST do game.py re-travados; (2) borda/corrompido em tests/test_beta327.py (26 checks): fonte com a SELECT estendida, reuso so na chamada inicial (3 chamadas no total, 2 pos-liquidacao sem pre), sentinela presente; PG via translate_sql (identidade 2 placeholders, perfis IN 3, humano 1, sem residuo de ?); comportamento — espectador display_ratings vazio com 4 SQL, PvP online branco (725/900) e preto (900/725, calibrating) sem SELECT de rating no trace com SQL <= espectador, PvP Bermuda (800/650) com 1 SELECT de perfis IN e SQL <= espectador+1, Bermuda sem perfil None/None calibrating, bot online (725/1200) e bot Bermuda (800/1500) sem SELECT separado, adversario fantasma opp None, rating corrompido texto ('abc'->400, '725'->725), describe sem pre rele fresco apos UPDATE (725->730), gemeo BLOB de perfil Bermuda cai no legado com payload igual ao describe legado e SELECT legado no trace (gemeo de username nem existe: o indice unico de lower(username) recusa o INSERT, provado na sonda); (3) corrida/transacao — reuso so na 1a chamada, antes de qualquer escrita do poll (avatar fase 2 e somente-leitura; reparo/timeout/terminal/resgate escrevem depois e as chamadas pos-liquidacao releem frescas na mesma conexao, como sempre); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, linhas reusadas sao as dos dois lados ja expostos no cabecalho do proprio poll, valores so via placeholder (conferidos no translate_sql das 3 SELECTs novas); (5) regressao suite completa na 327: 527 arquivos — 1a passada paralela 502 verdes/25 falhas: 21 frontend pre-existentes (165/166/179-183/209-222, mesmas da 326 — FALHAs do test_beta209_frontend conferidas identicas modulo versao nas copias 326 e 327), contadores de SQL do /state nos testes 307 e 315 (atualizados 5->3/6->4 e 5->4 com a medicao da sonda, re-rodados isolados passam) e 2 flakies de carga conhecidos (test_beta147_backend credito parcial e test_time_controls teto de 0,25 s, verdes isolados com DATABASE_PATH fresco). Final: 506 verdes / 21 falhas pre-existentes frontend / 0 novas. Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 327 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182/183 (repin327.py: b66570fe.../f6cf9a78..., hash da 326 conferido igual ao pino anterior antes de gravar) e nos testes backend 184-215 (repin327b.py, 30 arquivos: hash da 326 conferido igual ao pino anterior em cada um antes de gravar o novo da 327 — f818664e...); contadores de SQL do /state nos testes 307/315 atualizados com medicao (probe327) e re-rodados isolados verdes.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 327, que inclui 326, 325, 324, 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 328 — latencia: /friends com amigos e pedidos recebidos fundidos numa SELECT (2026-12-14)
- [x] GET /friends com amigos confirmados (com detalhes) e pedidos recebidos pendentes numa SELECT so com UNION ALL (padrao das Betas 310/311) em list_friends (social.py): cada ramo mantem o proprio ORDER BY/LIMIT dentro da subconsulta (amigos: DISTINCT + nome COLLATE NOCASE, LIMIT 500, JOIN users com detalhes/avatar conforme opt-in; pendentes: created_at DESC, sender DESC, LIMIT 50, JOIN users) e o ROW_NUMBER() OVER grava a posicao de cada ramo nas mesmas chaves de ordenacao; o ORDER BY externo (kind, seq) devolve as duas listas na ordem original. Colunas que so um ramo usa voltam NULL no outro e o payload ignora as do ramo alheio (sender do pendente vem na coluna 'friend'). Medido local (sonda probe328, 327 vs 328): 3 -> 2 SQL por chamada nos cenarios principal, vazio e so-pendentes; 4 -> 3 com o opt-in de avatar_hashes (Beta 306); conexoes inalteradas (2). Payloads identicos campo a campo nos 4 cenarios (inclui duplicado reciproco dedupado, remetente/amigo apagados fora, pendente velho fora da TTL de 30 dias e futuro fora da tolerancia de 1 dia). Snapshot unico na mesma conexao (antes eram 2 statements); nenhuma escrita nova. Botao Voltar ao Menu da 321 intocado (tests/test_beta321.py PASS na 328); Kids intocado (diff so ?v= do bump); sem texto/endpoint/i18n novo.
- [x] Conferencia 5x: (1) diff linha a linha 327->328 filtrado do bump — so o bloco do list_friends em social.py mudou (SELECT fundida + f_rows/inc_rows separados por kind + leitura do sender pela coluna friend); resto e bump de versao 327->328 (0.9.0-beta.328, ?v=beta328, shell-v328, 'beta328', 'v328' no test_beta80, forma escapada beta\\.328) em 255 arquivos + docs (changelog/LISTA R36/REQUISITOS) + tests/test_beta328.py novo + contadores de SQL do /friends nos testes 306 (3->2) e 314 (3->2 nos 3 checks) atualizados com a medicao + pinos AST do social.py re-travados; (2) borda/corrompido em tests/test_beta328.py (21 checks): fonte com os 2 ROW_NUMBER, sem a SELECT avulsa de pendentes, 1 UNION ALL de SQL; PG via translate_sql da forma fundida (2 placeholders, sem COLLATE cru, ROW_NUMBER preservado); comportamento — amigos em ordem NOCASE com reciproco deduplicado e apagado fora, pendentes DESC por created_at com apagado/velho/futuro fora, detalhes com nome/capa/moldura atuais, quente 2 SQL com 1 SELECT fundida no trace e sem a avulsa, opt-in com as mesmas listas, vazio com listas vazias e 2 SQL; (3) corrida/transacao — leitura unica em snapshot (mais consistente que os 2 statements sequenciais de antes: um pedido aceito entre as leituras nao aparece mais nas duas listas); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, mesmo rate limit e mesma sessao, username so via placeholder (4x ? na ordem dos ramos), ROW_NUMBER()+COLLATE NOCASE viram LOWER() no translate_sql sem DISTINCT no nivel da janela; (5) regressao suite completa na 328: 528 arquivos — 1a passada paralela 490 verdes/38 falhas: 21 frontend pre-existentes (165/166/179-183/209-222, mesmas da 327), 9 de changelog ainda no topo 327 (audits 136-141, learning 235-238, asset 285 — corrigidos com a entrada da 328 no BETA_CHANGELOG.md), 3 pinos AST do social.py nos testes 178/179/180 (re-travados com prova via repin328.py), 4 contadores de SQL do /friends nos testes 306/314 (atualizados 3->2 com a medicao da sonda) e 1 flake de carga conhecido (test_time_controls). Re-rodados isolados com DATABASE_PATH fresco, os 17 passam. Final: 507 verdes / 21 falhas pre-existentes frontend / 0 novas. Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 328 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do social.py nos testes 178/179/180 (repin328.py: hash da 327 conferido igual ao pino anterior nas 3 antes de gravar o novo da 328 — 2b721dd4.../1326cf12.../485bff14...); contadores de SQL do /friends nos testes 306/314 atualizados com medicao (probe328) e re-rodados isolados verdes.
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 328, que inclui 327, 326, 325, 324, 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes e seguir com medicao antes/depois.

## Beta 329 — latencia: nome do remetente do chat da partida na propria SELECT (2026-12-14)
- [x] GET /game/<id>/chat com o display_name do remetente como subconsulta escalar com LIMIT 1 na propria SELECT de mensagens em game_chat_list (game.py), padrao da Beta 322: era um player_identities separado por poll de 6 s em toda partida PvP (sessao + participante + mensagens + identidades = 4 SQL quentes). Sem linha em users a subconsulta devolve NULL e o payload cai p/ o username (mesmo fallback do player_identities); display_name vazio tambem cai p/ o username. Medido local (sonda probe329, 328 vs 329, 25 endpoints): 4 -> 3 SQL por chamada no chat; payload identico (unica diferenca entre as sondas: created_at do relogio). LIMIT 1 evita erro de linha multipla no PostgreSQL com gemea legada e nao duplica mensagem (diferente de JOIN).
- [x] Conferencia 5x: (1) diff linha a linha 328->329 filtrado do bump — so o bloco do game_chat_list em game.py mudou (coluna sender_name na SELECT + saida do player_identities + fallback no payload); resto e bump de versao 328->329 em 256 arquivos + docs (changelog/LISTA R37/REQUISITOS) + tests/test_beta329.py novo + pinos AST do game.py re-travados; (2) borda/corrompido em tests/test_beta329.py (20 checks): fonte com a subconsulta e sem o player_identities avulso, PG via translate_sql (3 placeholders, LIMIT 1 preservado), bloqueado fora da lista, nomes atuais, remetente apagado com fallback, has_more/next_after, pagina cheia 100+has_more e resto de 8, quente 3 SQL com 1 SELECT de mensagens e sem a SELECT avulsa de identidades, erros intactos (anonimo 401, bot 400, nao-participante 403, inexistente 404); (3) corrida/transacao — leitura somente-leitura num snapshot unico (antes mensagens e identidades eram 2 statements na mesma conexao; um nome trocado entre eles podia sair inconsistente por um poll); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, mesmo rate limit e mesma sessao, sender so correlacionado via CAST (sem placeholder novo); (5) regressao suite completa na 329: 529 arquivos — 1a passada paralela 464 verdes/65 falhas: 21 frontend pre-existentes identicas as da 328 (165/166/179-183/209-222), 9 de changelog ainda no topo 328 (corrigidos com a entrada da 329), 33 pinos AST do game.py nos testes 182-215 (re-travados com prova via repin329.py: hash da 328 conferido igual ao pino anterior nos 33 antes de gravar o novo da 329) e 1 flake de carga (test_beta147_backend, orcamento do relogio). Re-rodadas isoladas com DATABASE_PATH fresco, as 44 passam. Final: 508 verdes / 21 falhas pre-existentes frontend / 0 novas. Node 8/8 + node --check em static/*.js. tests/test_beta321.py PASS na 329 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182/183 (_hash_ast_normalizado) e 184-215 (_hash_normalizado) via repin329.py (hash da 328 == pino anterior nos 33 arquivos antes de gravar o hash da 329).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 329, que inclui 328, 327, 326, 325, 324, 323, 322 e 321).
- [ ] Proximos candidatos menores: sondar os polls restantes (ex.: /clubs/invites/me e /game/active ainda fazem SELECT de identidades separada, 3 SQL quentes) e seguir com medicao antes/depois.

## Beta 330 — latencia: identidade do oponente do /game/active na propria SELECT (2026-12-14)
- [x] GET /game/active com nome/capa/moldura atuais do oponente como subconsultas escalares com LIMIT 1 na propria SELECT de partidas em game_active (game.py), padrao das Betas 322/329: era um player_identities separado por chamada ao retomar (sessao + partidas + identidades = 3 SQL quentes). Oponente resolvido no SQL pelo CASE branco/preto (mesma regra do payload); sem linha em users a subconsulta devolve NULL e o payload cai p/ o username/sem capa/sem moldura (mesmo fallback do player_identities); display_name vazio tambem cai p/ o username. Medido local (sonda probe330, 329 vs 330): 3 -> 2 SQL por chamada no /game/active; payload identico campo a campo. LIMIT 1 evita erro de linha multipla no PostgreSQL com gemea legada e nao duplica partida (diferente de JOIN).
- [x] Conferencia 5x: (1) diff linha a linha 329->330 filtrado do bump — so o bloco do game_active em game.py mudou (3 colunas subconsulta na SELECT + saida do player_identities + fallbacks no payload + saida do import morto player_identities do game.py, cujo ultimo uso era esse — check_dead_imports.py volta a zerar, provado no test_beta133); resto e bump de versao 329->330 + docs (changelog/LISTA R38/REQUISITOS) + tests/test_beta330.py novo + pinos AST do game.py re-travados; (2) borda/corrompido em tests/test_beta330.py: fonte com as 3 subconsultas e sem o player_identities avulso, PG via translate_sql (5 placeholders, LIMIT 1 preservado), nomes/capa/moldura atuais com eu de branco e de preto, oponente bot e conta apagada com fallback, display_name vazio com fallback, ordem updated_at DESC e LIMIT 3, sua vez pelo FEN, quente 2 SQL com 1 SELECT de partidas e sem a SELECT avulsa de identidades, sem partida ativa lista vazia, anonimo 401; (3) corrida/transacao — leitura somente-leitura num snapshot unico (antes partidas e identidades eram 2 statements na mesma conexao; um nome trocado entre eles podia sair inconsistente por uma carga); nenhuma escrita nova; (4) permissoes/seguranca/PG — sem endpoint/texto novo, mesmo rate limit e mesma sessao, username so via placeholder (5x ?); (5) regressao suite completa na 330 (numeros no log da rodada). tests/test_beta321.py PASS na 330 (botao Voltar ao Menu intocado).
- [x] Pinos re-travados com prova: AST normalizado do game.py nos testes 182/183 (_hash_ast_normalizado) e 184-215 (_hash_normalizado) via repin330.py + repin330b.py apos a saida do import (hash da 329 == pino anterior nos 33 arquivos antes de gravar o hash da 330 em cada passada).
- [x] Contagem honesta: MELHORIAS_500 482/18 e MELHORIAS_300 255/45 inalteradas (nenhum item fechado nesta rodada — so latencia medida, sem fechar item no papel).
- [ ] Prova em producao/aparelho real: pendente do Gabriel (subir so a 330, que inclui 329, 328, 327, 326, 325, 324, 323, 322 e 321).
- [ ] Proximo candidato menor: /clubs/invites/me ainda faz SELECT de identidades separada (3 SQL quentes) — sondar e seguir com medicao antes/depois.
