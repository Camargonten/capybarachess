# Capybara Chess Beta 0.9.0-beta.4

## Botões Atualizar de verdade

- Os 5 botões Atualizar (notificações, ranking, missões, amigos e
  partidas ao vivo) agora buscam sem cache (`no-store` no navegador e
  no servidor), esperam todas as sublistas e só mostram sucesso se o
  servidor responder bem, com o horário da atualização. Erro mostra erro.

## Capas completas no celular

- Capas são arte 3:1 e agora aparecem inteiras (`aspect-ratio: 3/1` +
  `object-fit: contain`) na grade da loja, na pré-visualização em
  largura total, no perfil e numa faixa própria no lobby quando
  equipada. Removidos o fundo duplicado/cortado do preview e do ranking.
- Desequipar limpa só o slot escolhido (moldura, capa ou skin), não os três.

## Configurações: cada aba no seu lugar

- Perfil, Áudio & BGM, Acessibilidade e Suporte & Conta trocam título e
  conteúdo de verdade, abrem sempre em Perfil pelo menu, viram grade 2×2
  no celular e não dependem mais do CDN para esconder seções.
  "Exibir selo" agora persiste na conta. Selos do Perfil carregam.

## Marca antiga e poluição

- Removida a barra permanente "Capybara v1.0 Demo" do topo de todas as
  telas. "Preview" virou "Prévia" traduzível.

## 100 imersões animadas novas (traduzidas)

- Pacote com 100 combinações: 10 contextos (lance, captura, xeque,
  roque, promoção, pré-lance, tempo baixo, vitória, empate, abertura)
  × 10 efeitos (brilho, onda, rastro, pulso, faíscas, balanço, zoom,
  anel, maré, flash), cada contexto com sua cor. O nome da imersão
  aparece na partida nos 7 idiomas (pt/en/es/fr/ru/de/hi), com botão
  Animações para desligar e respeito a `prefers-reduced-motion`.
- Modo foco ganhou botão flutuante "Sair do foco" sempre visível.
  Confete ausente (CDN fora do ar) não quebra mais o pós-jogo.

## Lógica corrigida na auditoria de fluxos

- Slider de força alterado vira "Bot Personalizado" sem selo nem
  identidade oficial (não dá mais para farmar selo/missão baixando a força).
- Voltar lance contra bot marca a partida como assistida: sem rating,
  moedas, missões nem selo. Pedido de voltar lance PvP expira se a
  partida continuou.
- Criador de desafio de clube é avisado nas notificações quando aceitam
  e entra na partida por ali. Chat entre amigos atualiza sozinho.
- Compra/equipar com trava anti duplo-toque e erro visível.

## Testes de fluxo (login até excluir conta)

- Nova suíte `tests/test_beta4_flows.py`: cadastro, login errado/certo,
  configurações, perfil, loja (comprar/duplicar/equipar/desequipar por
  slot), amigos/chat, bot personalizado, takeback assistido, desafio de
  clube, reset e exclusão de conta. Testes antigos atualizados para cor
  online sorteada e ritmo Bermuda válido.

---

## Beta 3 (histórico)

## Correção fatal de regras

- Tripla repetição e regra dos 50 lances não empatam mais antes da hora.
  O código usava `can_claim_*`, que também é verdadeiro quando um lance
  futuro produziria a condição; repetir o mesmo lance (ex.: Td2) não é
  repetir a posição. Agora só conta a posição atual repetida três vezes
  de verdade (mesmas peças, vez e direitos) ou 100 meios-lances, e o
  empate é **reivindicável** pelo botão "Reivindicar Empate" na vez do
  jogador. Automáticos continuam: mate, afogamento, material
  insuficiente, 75 lances e cinco repetições.
- Timeout/desistência: empate só quando mate é impossível por qualquer
  sequência legal (rei+cavalo com peão adversário bloqueando a fuga pode
  dar mate e agora vence).
- Proposta de empate PvP não vira aceite implícito e só o destinatário
  recusa. Pré-lance confere se a peça na origem é a mesma agendada.

## Online: cor sempre sorteada

- Rankeado, desafio por link, desafio direto, clube e revanche sorteiam
  as cores no servidor. A tela nem mostra escolha de cor no online;
  escolha só contra bot/Bermuda.

## Celular, visual e menos poluição

- Rolagem até o fim corrigida (CSS beta por último na cascata e respiro
  acima da barra inferior). Loja → Amigos funciona: uma tela por vez.
- Seletores sem o "v" literal: seta ▾ de verdade (idioma, bot, cor, ritmo).
- Visual novo mais limpo: cabeçalho só com perfil/moedas/sino/idioma
  (resto em "Mais"), Configurar Partida sem textos secundários, abas de
  Configurações roláveis, Loja em grade de 2 colunas, Amigos em 1 coluna,
  partida sem dica ocupando tela. Botões maiores e estado ativo claro.

## Lógica e vazamentos corrigidos na auditoria

- Timeout PvP detectado ao mover agora liquida rating e moedas.
- Bermuda contra bots 1–12 não cai mais no bot oficial: usa o catálogo
  Bermuda e valida ritmo × modo. Desafio de clube respeita o modo
  (classic = rating Bermuda).
- Configurações parciais não apagam as outras; "confirmar lances"
  persiste no banco. Selo exibido só se conquistado.
- Fim de partida não mistura lobby com pós-jogo nem reabre partida
  sozinho. Iniciar partida tem trava anti duplo-toque. Logout limpa
  pollings/música/estado. Voltar lance restaura os relógios do snapshot.
- Removidos botão de instalar sem função e código morto quebrado.

---

## Beta 2 (histórico)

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
