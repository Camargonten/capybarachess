# Capybara Chess Beta 0.9.0-beta.2

Versão beta gerada a partir do ZIP enviado em 7 de dezembro de 2026.
Não houve reescrita em React nem em C: o gargalo era estado de toque,
redesenhos repetidos e trabalho contínuo no DOM, então a correção foi no
JavaScript/CSS atual, preservando IDs e funções existentes.

## Celular e tabuleiro

- Navegação inferior fixa no celular: **Jogar, Bots, Loja, Amigos e Mais**
  (Ranks, Clubes, Missões, Conquistas, Guia, Acessibilidade e
  Configurações). O menu 3×3 antigo não aparece mais no celular.
- **Configurações** sempre com rótulo visível (antes virava só engrenagem).
- Controles da partida fixos na parte inferior da tela no celular.
- Toque unificado com Pointer Events: capturar e **recapturar em pré-lance
  tocando na peça** funciona sem arrastar.
- Pré-lance validado (destino inalcançável é recusado na hora), segundo
  pré-lance encadeado a partir da casa de destino e botão visível
  **Cancelar pré-lance**.
- Animação sem redesenhos redundantes: reposicionamento centralizado,
  animação só no lance novo, relógio com um único loop de 100 ms,
  milissegundos só abaixo de 20 s, resize com debounce e tabuleiro anterior
  destruído antes de recriar (revanches não acumulam listeners).
- Acessibilidade: tabuleiro rotulado e focável, `aria-live` em avisos e
  pré-lance, `aria-current` no menu, foco visível e `alt`/rótulos das peças
  preservados.

## 10 recursos de imersão novos

1. Vibração tátil contextual (lance, captura, xeque, mate, tempo baixo),
   desligável.
2. Material capturado dos dois lados com vantagem numérica.
3. Nome da abertura ao vivo (Ruy Lopez, Siciliana, Londres etc.).
4. Coordenadas do tabuleiro alternáveis.
5. Modo foco (esconde o painel lateral).
6. Ambiente dinâmico: fundo/brilho mudam em xeque e com tempo baixo.
7. Rastro do último lance e rei em xeque destacados.
8. Dicas contextuais da capivara (abertura, material, final, tempo).
9. Destaques pós-partida (lances, capturas, xeques, promoções, abertura).
10. Cartão de compartilhamento do resumo (Web Share ou copiar).

## Sessão e dados (o "logar com Google toda vez")

- Sessão permanente de **180 dias** (`SESSION_LIFETIME_DAYS`) +
  cookie *remember-me* revogável (no banco fica só o SHA-256 do token,
  com rotação a cada restauração e limite de 12 sessões por conta).
  A conta é restaurada após fechar o navegador, reiniciar o servidor e
  até trocar a `SECRET_KEY`, **desde que o banco seja persistente**.
- Logout, reset e exclusão revogam as sessões; cookie antigo de conta
  excluída/recriada não ressuscita (`auth_version`).
- Em produção com `REQUIRE_PERSISTENT_DB=true` (padrão no `render.yaml`),
  o app **não sobe** sem PostgreSQL, em vez de aceitar silenciosamente o
  SQLite efêmero em `/tmp` que apagava contas a cada reinício.
  **Ação necessária no Render:** preencher `DATABASE_URL` com um
  PostgreSQL persistente (Neon/Supabase), manter `SECRET_KEY` estável e
  configurar `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`.
- Após o deploy, quem tinha cookie antigo pode precisar logar **uma vez**
  para receber a nova sessão persistente.

## Segurança e lógica corrigidas

- CSRF em escritas autenticadas (`X-CSRF-Token`), JSON não-objeto vira
  `400`, `ProxyFix` sem confiar em `X-Forwarded-Host` e erros HTTP
  preservam o status.
- Jogador não entra no outro lado da própria partida PvP.
- Desafio de clube: reivindicação atômica, exige calibração + Google e
  bloqueia quem já está em partida.
- Convidado tem identidade em cookie assinado; não cria partida em nome
  de conta registrada nem age com o nome de outro convidado.
- Clube `private_approval` gera pedido pendente (líder aprova/recusa na
  tela do clube); clube com senha exige senha; detalhe de clube privado
  não vaza membros/mensagens/desafios.
- Liquidação de fim de partida idempotente (rating/missões/moedas não
  duplicam em polls simultâneos) e moedas consistentes nos fins de jogo.
- Compras/clube/desafios com débito condicional e rollback em erro.
- Compensação de lag limitada a 0,25 s por lance; empate contra bot com
  decisão determinística e limite de propostas; desafio direto expira;
  takeback ajusta o relógio; replay PvP só para jogadores/amigos;
  ranking público sem moedas.
- Nomes reservados bloqueados, username único ignorando caixa, reset
  pede senha (conta sem Google) e limpa os dados associados, avatar
  validado por tipo/tamanho e código promocional `adm` restrito a admin.
- Pool de processos Stockfish reutilizável, espera mínima do bot de
  4 s para 1,8 s e locks por partida/usuário no PostgreSQL.

## Deploy e testes

- CI real (PostgreSQL 16 + Stockfish + suítes SQLite + build Docker),
  `.dockerignore`, `.python-version`, service worker com shell/peças em
  cache e fallback offline, health check consultando o banco e migração
  SQLite → PostgreSQL ajustando todas as sequências.
- Nova suíte `tests/test_beta_hardening.py` (sessão, CSRF, self-join,
  convidado, clubes, ranking, nomes reservados).

## Limitações conhecidas

- Sem `DATABASE_URL` PostgreSQL no Render, o deploy falha de propósito
  (`REQUIRE_PERSISTENT_DB=true`); configure o banco antes de publicar.
- Partidas antigas de convidado (nome curto) podem ficar incontroláveis
  com a nova identidade por cookie; contas autenticadas não são afetadas.
- No SQLite local, o lance contra bot ainda pode segurar a trava de
  escrita durante o cálculo; no PostgreSQL o lock é por partida.

## Correção beta.2

- Corrige a leitura do estado da partida para abertura, material, dicas e destaques atualizarem de verdade.
- Vibração mais perceptível e independente da preferência de movimento reduzido; continua desligável no painel da partida.
- Cache/assets renovados para o celular não manter a interface antiga.
