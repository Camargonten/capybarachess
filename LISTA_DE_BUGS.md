# LISTA_DE_BUGS.md — Varredura completa da Beta 86 (2026-12-10)

Varredura única pedida por Gabriel: 5 áreas lidas por inteiro, só bugs **confirmados**
(reproduzidos por teste/fluxo ou leitura cuidadosa com cenário concreto). Nenhum item
reabre correções das Betas 52–86. Status: `[ ]` pendente, `[x]` corrigido (com evidência).

## Área A — partidas/relógio/liquidação/fila/revanche (`blueprints/game.py`, `core/rating.py`, `core/db.py`)

- [x] **A1** — linha podre curada e missão avança (`tests/test_beta87_audit.py`). (média) Missão com `progress`/`completed` em texto nunca mais avança — guarda compara `COALESCE(progress,0)=<saneado>` e `'abc'=0` nunca casa; progresso perdido em silêncio para sempre. `blueprints/game.py:513`.
- [x] **A2** — guarda waiting-only no código (`tests/test_beta87_audit.py`). (média) Entrar na fila ranqueada pode abortar partida PvP recém-ativada pelo oponente — ramo `waiting` aborta `status IN ('active','waiting')` sem guarda por `last_move_time` (PostgreSQL). `blueprints/game.py:996-1000`.
- [x] **A3** — takeback 409 com vez do bot (`tests/test_beta87_audit.py`). (baixa) Takeback contra bot durante o pensamento do bot desfaz 2 lances e devolve a vez ao bot. `blueprints/game.py:3487-3492`.
- [x] **A4** — selo assistido revogado no teste (`tests/test_beta87_audit.py`). (baixa) `revoke_unearned_seals` conta vitórias assistidas; a concessão não conta — selo legado mantido para sempre com 3 vitórias assistidas e 0 limpas. `core/db.py:107-118`.
- [x] **A5** — conta alternativa 409 fora das 200 (`tests/test_beta87_audit.py`). (média) Anti-oráculo da análise de posição só olha as 200 partidas valendo mais recentes — conta alternativa recebe análise da partida em andamento fora da janela. `blueprints/game.py:3295`.
- [x] **A6** — compute_update saneia negativo (`tests/test_beta87_audit.py`). (baixa) Rating negativo corrompido persiste na calibração 2 (delta 0, continua negativo). `core/rating.py:121,142`.

## Área B — social/clubes/guerras (`blueprints/social.py`)

- [x] **B1** — join legado 200 no teste (`tests/test_beta87_audit.py`). (média) Código de convite legado (minúsculo, backfill pré-Beta 71) nunca é aceito — join faz `upper()` e compara com código minúsculo. `blueprints/social.py:2665,2670` × `core/db.py:911`.
- [x] **B2** — kick/role/mute sem 500 (`tests/test_beta87_audit.py`). (média) Cargo desconhecido/corrompido do alvo derruba kick/role/mute com HTTP 500 (`KeyError` em `CLUB_ROLE_RANK[target_role]`). `blueprints/social.py:2382,2437,2497`.
- [x] **B3** — is_member = member_row (`tests/test_beta87_audit.py`). (baixa) `club.is_member=false` para membro além dos 500 primeiros do detalhe (lista com `LIMIT 500`). `blueprints/social.py:1172,1226`.
- [x] **B4** — surrender null/cancelled no teste (`tests/test_beta87_audit.py`). (baixa) Resposta do render de guerra sem partidas pontuadas devolve `winner_club_id` de vencedor que o banco não registrou (status `cancelled`, winner NULL). `blueprints/social.py:3386`.
- [x] **B5** — topo do ranking é rating real (`tests/test_beta87_audit.py`). (baixa) Ordenação SQL crua põe rating/troféus em texto corrompido no topo dos rankings (payload saneado, `ORDER BY` não). `blueprints/social.py:95,177,994,1171,2255`.

## Área C — usuário/loja/missões/Estudos/auth (`blueprints/user.py`, `blueprints/auth.py`, `xadrez.py`)

- [x] **C1** — token pós-revogação morre; normal restaura (`tests/test_beta87_audit.py`). (média) Restauração por remember-token ressuscita sessão já revogada — `auth_version` lida depois da autenticação, no `establish`. `xadrez.py:142-150` + `core/auth_sessions.py:172-208`.
- [x] **C2** — predecessor 401 após logout (`tests/test_beta87_audit.py`). (média) Token predecessor da rotação sobrevive ao logout por até 60 s — logout só apaga o cookie apresentado. `blueprints/auth.py:216-217`.
- [x] **C3** — delete remember-only 403; fresco 200 (`tests/test_beta87_audit.py`). (média) Reset/delete de conta Google sem senha e sem autenticação fresca (só remember-token) apaga/reseta a conta. `blueprints/user.py:575,677`.
- [x] **C4** — PNG/WebP sem marcador GPS (`tests/test_beta87_audit.py`). (média) EXIF de avatar PNG/WebP não é removido (só JPEG passa pelo strip) — GPS vaza nos outros formatos. `blueprints/user.py:365-366`.
- [x] **C5** — equip sob trava + fluxo 200 (`tests/test_beta87_audit.py`). (baixa) Equip sem trava/guarda: corrida com reset grava item não possuído. `blueprints/user.py:510-552`.
- [x] **C6** — csrf do corpo == header (`tests/test_beta87_audit.py`). (baixa) `csrf_token` do corpo do login é o da sessão anterior (inutilizável, 403). `blueprints/auth.py:175-177`.
- [x] **C7** — reservado/alheio 400 (`tests/test_beta87_audit.py`). (baixa) Nome de exibição aceita reservados (`admin`, `sistema`...) e username de outro usuário. `blueprints/user.py:383-392`.
- [x] **C8** — bgm_choice 1 no /auth/me (`tests/test_beta87_audit.py`). (baixa) `bgm_choice` corrompido vaza cru no `/auth/me`. `blueprints/auth.py:83`.
- [x] **C9** — topo do clássico real (`tests/test_beta87_audit.py`). (baixa) Ranking clássico ordena pelo rating cru no SQL (texto corrompido no topo exibindo 400). `blueprints/user.py:1325,1333`.

## Área D — core/engine/análise/livro (`core/*.py`, `tools/`)

- [x] **D1** — slot liberado com shutdown falhando (`tests/test_beta87_audit.py`). (média) Pool do Stockfish vaza slot e contador quando o shutdown falha — exceção no `finally` antes do `release()`; 2 falhas matam o pool. `core/engine.py:209-216`.
- [x] **D2** — categorize sem TypeError (`tests/test_beta87_audit.py`). (média) `categorize_time_control` derruba liquidação com `time_initial`/`time_increment` texto/NULL (`TypeError` na transação → 500 em loop). `core/engine.py:321-330`.
- [x] **D3** — lance raso legal (`tests/test_beta87_audit.py`). (baixa) Ramo raso do bot (`<1320`) devolve lance ilegal do motor sem conferir contra `legal_moves`. `core/engine.py:360-365`.
- [x] **D4** — não-ASCII 403 (`tests/test_beta87_audit.py`). (baixa) CSRF: token não-ASCII no header vira HTTP 500 (`TypeError` em `compare_digest`) em vez de 403. `core/security.py:199`.
- [x] **D5** — mate gigante sem overflow (`tests/test_beta87_audit.py`). (baixa) `expected_white` estoura `OverflowError` com mate inteiro gigante. `core/analysis.py:194-196`.

## Área E — frontend (`templates/index.html/index.html`, `static/*`)

- [x] **E1** — guarda username !== viewedPlayerName (`tests/test_beta87_audit.py`). (média) Perfil do jogador pode exibir uma pessoa e agir em outra (resposta fora de ordem sem guarda). `templates/index.html/index.html:5879-5957`.
- [x] **E2** — guarda clubId !== activeClubId (`tests/test_beta87_audit.py`). (média) Detalhe do clube pode mostrar um clube e postar em outro (resposta fora de ordem sem guarda). `templates/index.html/index.html:10311-10420`.
- [x] **E3** — userSearchSeq (`tests/test_beta87_audit.py`). (baixa) Busca de usuários sem guarda de sequência: resultado velho sobrescreve o novo. `templates/index.html/index.html:5442-5452`.
- [x] **E4** — clubsListSeq (`tests/test_beta87_audit.py`). (baixa) Lista de clubes sem guarda de sequência (idem). `templates/index.html/index.html:10204-10235`.
- [x] **E5** — inputs limpos antes do fetch (`tests/test_beta87_audit.py`). (baixa) Enviar mensagem de chat pode duplicar (input só limpa após a resposta). `:6316-6330`, `:10423-10440`, `:10607-10612`.
- [x] **E6** — reancoragem do agendador (`tests/test_beta87_audit.py`). (baixa) Agendador de música dispara rajada de notas ao voltar da aba escondida. `:10037-10054`.
- [x] **E7** — localizeStaticPhrase nos 3 pontos (`tests/test_beta87_audit.py`). (baixa) Textos dinâmicos em português com chave i18n existente, sem localização ("Carregando clubes...", "Resgatar {n}", "Online/Offline" na busca). `:10206`, `:6650`, `:5450`.

## Resumo

- Total: **32 bugs** — alta: 0 · média: 13 (A1, A2, A5, B1, B2, C1, C2, C3, C4, D1, D2, E1, E2) · baixa: 19.
- Todas as 5 áreas tiveram bug novo confirmado.
- Correções aplicadas na Beta 87 — todos os 32 itens marcados [x] com evidência em `tests/test_beta87_audit.py`.

## Beta 297 — relatos do Gabriel no aparelho real (2026-12-13 23:57/23:59)

- [x] **R1** — rolagem do rank no celular (`tests/test_beta297.py`). Lista interna abaixo da dobra + overscroll contido + content-visibility nas linhas + poll de 15s zerando scrollTop: nao rolava e a linha #1 aparecia cortada. No celular a lista rola com a pagina (rank online/Bermuda, clubes, missoes); poll preserva scrollTop.
- [x] **R2** — busca de nick no rank (`tests/test_beta297.py`). Padrao LIKE apagava `_`/`%` do termo: nick com underscore nunca casava (SQLite e PostgreSQL). Escape unico `_like_escape` + ESCAPE; Bermuda sem exigir perfil no modo; segunda passada sem acento; Enter no campo; erro visivel.
- [x] **R3** — busca em Amigos escondia a propria conta (`tests/test_beta297.py`). Propria conta aparece marcada "Voce", sem Adicionar/Desafiar.
- [x] **R4** — itens premium + 100 pentacoins da conta ADM (`tests/test_beta297.py`). grant_admin_premium so rodava p/ is_admin='1'; quem resgatou o codigo ADM (unlock_all, sem privilegio admin) nao recebia catalogo premium novo nem 100P (nao existia a concessao). Retroativo pela linha em promo_redemptions (sem vazar p/ conta comum/promo publico), 100P uma vez via pentacoin_grants, resgate novo ja entrega na hora. Se a papinoelLouco nunca resgatou, vale no resgate futuro.
- [ ] **R5 (proxima beta, pedido do Gabriel)** — servidor muito lento em producao (pedido de amizade, atualizar rank, tudo demorando). Nao mexer na 297 alem do que busca/rolagem exigem; performance e a frente da beta seguinte.
- [ ] **R6 (proxima beta, pedido do Gabriel)** — link de desafio nao cai na partida ao acessar (muita latencia); fluidez declarada foco principal do jogo, junto com a lentidao geral do R5 (amizade/rank/requisicoes). Fora da 297.
- [x] **R7** — perfil do amigo nao abria ao tocar (print 00:24). O botao existia, mas o modal so abria depois do fetch /players: com servidor lento o toque parecia morto, e so o botao (nao a linha) era clicavel. Modal abre na hora com Carregando (vale amigos/ranks/clube/busca/partida), linha inteira do amigo clicavel, Conversar com stopPropagation.
- [ ] **R8 (proxima beta)** — pedido de desafio direto nunca chega para a pessoa + latencia urgente (junto do R5/R6, fluidez foco principal).
- [x] **R9** — tempo personalizado so mostrava "240 s + 3 s" (print 00:25). Campos rotulados Tempo inicial [min][s] + Acrescimo por lance [s] com previa ao vivo (4+3 — 4 minutos + 3 segundos por lance), nos dois lugares (direto e link), 11 idiomas, regra do servidor igual.
