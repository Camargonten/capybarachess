# Capybara Chess Beta 0.9.0-beta.39

## Traduções conferidas em tudo

- **115 textos que ficavam em português** agora traduzidos nos 7 idiomas: menu, conquistas, estudos, gambitos, clubes, conta, foco, análise e botões.
- **Conquistas na língua escolhida:** selos de bots, títulos de missões de Estudos/Gambitos, dificuldade, moedas, estado Bloqueada/Conquistada e resumo de conquistas.
- **Barra inferior e folha Mais** com rótulos na língua escolhida.
- Nomes próprios, Elo, ritmos e nomes das línguas continuam como são, por serem nomes.
- **Brasões dos clubes com imagem:** as 10 opções agora são desenhos SVG próprios, sem caixa vazia, também na lista e na página do clube.
- Código comentado e requisitos atualizados.

# Capybara Chess Beta 0.9.0-beta.38

## Sem emojis, ícones SVG e leitura mais fácil

- **Sem emojis no jogo:** emojis pictográficos saíram das telas e textos; fica o texto claro da função, que uma criança entende sem decifrar desenho.
- **Ícones SVG desenhados:** barra inferior e folha Mais usam ícones SVG simples e leves (Jogar, Bots, Estudos, Loja, Amigos, Mais, Ranks, Clubes, Missões, Conquistas, Guia, Acessibilidade, Suporte, Sair e Configurações), iguais em qualquer aparelho.
- **Estudos e gambitos:** temas e gambitos usam símbolos das peças de xadrez em vez de emoji.
- **Fluidez:** a busca na fila ranqueada também faz uma consulta por vez, sem empilhar em rede lenta.
- Código alterado comentado e requisitos atualizados com checks e pendências.

# Capybara Chess Beta 0.9.0-beta.37

## Fluidez online, documentação e limpeza de lógica

- **Polling online sem empilhar:** PvP e modo espectador só fazem uma consulta de estado por vez; em rede lenta, as consultas não se acumulam travando celular e servidor, e pausam com a aba escondida.
- **Servidor mais leve no online:** a consulta de estado da partida monta o tabuleiro no máximo uma vez e nem monta nos primeiros lances, quando empate reivindicável ainda é impossível.
- **Calibração excluída de verdade:** mensagens e dados da conta não falam mais de calibração obrigatória; rating começa em 400 e ajusta jogando.
- **REQUISITOS.md auditado:** requisitos marcados com [x] quando atendidos e auditados, com evidência, e [ ] no que ainda falta confirmar.
- Código alterado comentado explicando o que cada parte faz.

# Capybara Chess Beta 0.9.0-beta.36

## Correções urgentes

- **Análise estável:** a tela não pula nem pisca mais ao passar os lances; a lista de lances não é reconstruída a cada passo, a rolagem fica só dentro da lista e o fundo trava com a análise aberta.
- **Bermuda aleatório:** o pareamento sorteia o bot dentro da faixa de rating escolhida, inclusive com faixa aberta para baixo/cima, e não repete o bot anterior quando há alternativas.
- **Rating dos bots:** os bots Bermuda simulam partidas entre si também ao parear, e o bot enfrentado ganha/perde rating ao encerrar a partida.
- **Cabeçalho no celular:** sino de notificações e seletor de idioma não ficam mais cortados fora da tela.
- **Menu pós-jogo:** Revisar partida, Próxima partida, Revanche e Voltar ao Menu aparecem logo abaixo do resultado, antes da notação.

# Capybara Chess Beta 0.9.0-beta.35

## Estudos de gambitos

- Nova parte **Estudos de gambitos** dentro de Estudos, com 10 gambitos: Rei, Dama, Evans, Dinamarquês, Escocês, Budapeste, Benko, Letão, Englund e Smith-Morra.
- Ao abrir um gambito, a **capivara guia** ensina os primeiros lances no tabuleiro, com seta e explicação; depois o jogador repete a ordem e só avança quando acerta.
- Cada gambito tem as principais **variantes e subvariantes** (10 por gambito) e **50 exercícios** de encontrar o lance, com as ideias e golpes de cada linha (500 exercícios no total).
- **20 missões novas de gambitos** na aba Missões, sincronizadas por conta, incluindo completar cada gambito e os 500 exercícios.

# Capybara Chess Beta 0.9.0-beta.34

## Análise, rolagem, Estudos e capivara guia

- Botão vermelho **Sair da análise** fixo no rodapé da revisão e cabeçalho fixo com o X.
- Depois da partida, a página rola também a partir do tabuleiro e da notação.
- Estudos expandidos de 25 para **250 problemas por tema** (2.500 no total), preservando os problemas e o progresso anteriores.
- **20 missões novas de Estudos**, sincronizadas por conta, incluindo metas por tema, de mate e de 10/100 em cada tema.
- Capivara guia refeita como tour animado: ela navega sozinha pelo app, anda até a função destacada e mostra recursos atuais sem falar de calibração.

# Capybara Chess Beta 0.9.0-beta.11

## Minerais desenhados, seta visível, voltar ao menu, requisitos

- O ícone da avaliação agora é o **mineral desenhado** (gema facetada
  em SVG na cor do mineral; pedra/carvão como rocha), não bolinha.
- Seta do melhor lance e selo com estilos inline e z-index alto,
  centrados nas casas — não dependem de cache de CSS.
- Botão **← Voltar ao Menu** no topo dos controles da partida.
- Novo `REQUISITOS.md` com tudo que foi pedido, resumido.
- `core/analysis.py` documentado para o próximo programador.
- Autópsia: sem IDs duplicados; suítes de análise, hardening, fluxos
  e melhorias passando.

# Capybara Chess Beta 0.9.0-beta.10

## Avaliação por minerais + livro + seta + nomes dos bots + voltar ao menu

- Sem números nem sacrifício: o mineral vale pela **dificuldade de
  achar o lance** (quanto o melhor ganha do 2º melhor na barrinha) e
  pela queda de chance de vitória. Raridade na vida real:
  📖 Livro (teoria) · 💎 Diamante rosa (dificílimo) · 💎 Diamante ·
  ◆ Diamante preto (excelente) · 🔴 Rubi (melhor lance) ·
  🟢 Esmeralda (bom) · 🟡 Ouro (ok) · 🟠 Cobre (imprecisão) ·
  ⚙️ Ferro (erro) · ⚫ Carvão (gafe) · 🪨 Pedra (capivarada).
- **Seta verde** no tabuleiro da revisão mostrando o melhor lance da
  posição (pras brancas e pras pretas, conforme a vez).
- Stockfish de avaliação mais forte: 0,25 s por posição, Hash 64.
- Nomes dos bots voltaram a aparecer nos quadros (foto menor, nome
  quebra de linha).
- Botão **← Menu** nos controles da partida, sempre visível.

# Capybara Chess Beta 0.9.0-beta.9

## Ícone animado sobre a peça jogada

- Na revisão, a avaliação de cada lance aparece como **ícone animado
  sobre a peça que foi jogada** (selo colorido que surge com pop e
  flutua no canto da casa de destino), sem texto de classificação
  embaixo do tabuleiro.

# Capybara Chess Beta 0.9.0-beta.8

## Correções urgentes (prints do Gabriel)

- **Precisão calibrada**: a fórmula crua inflava ~10%; agora a
  precisão é dividida por 1,1 (análises antigas em cache são refeitas).
- **Grade de bots 4x4 sem sobreposição**: a causa era a altura máxima
  da grade comprimindo os quadros e o seletor de cor/ritmo escondendo
  a grade. Agora são 4 quadros por linha, sem altura forçada, e abrir
  cor/ritmo não some com os bots.
- **Menos poluição na partida**: removidos os botões Modo foco,
  Coordenadas, Vibração, Animações e Compartilhar do painel da
  partida (viraram interruptores em Configurações > Acessibilidade),
  removidas as dicas/explicações na tela e a nota explicativa da
  avaliação. Ficou só abertura + material capturado.
- **Sem botão Cancelar pré-lance**: tocar de novo na peça do pré-lance
  cancela.

# Capybara Chess Beta 0.9.0-beta.7

## Revisar partida: avaliação real com Stockfish (só no final)

- Botão **Revisar partida** no fim da partida (e no histórico do perfil):
  abre o replay e o botão **Avaliar partida** roda o Stockfish de
  verdade, posição a posição, com MultiPV=3 (top 3 lances). Nada é
  aleatório; o resultado fica salvo no banco (cache por partida).
- **Barrinha lateral** ao lado do tabuleiro mostrando a chance de
  vitória (branco embaixo, preto em cima), derivada da avaliação do
  Stockfish pela fórmula do Lichess — a barrinha sobe/desce exatamente
  conforme a vantagem muda a cada lance, com o valor (ex.: 1.5 ou M3).
- **Precisão** de cada jogador (%) pela queda de chance de vitória de
  cada lance (modelo Lichess), com contagem de cada categoria.
- Classificação de cada lance com ícone e cor próprios:
  **!! Super brilhante** (laranja, sacrifício que salva posição
  perdida), **! Brilhante** (sacrifício que funciona), **★ Wow**
  (lance único, qualquer outro perdia), **✓ Melhor lance** (1º do
  Stockfish), **2 Segundo melhor**, **3 Ok**, **?! Loucura** (perde
  vantagem) e **🦫 Capivara** (extremamente perdedor). Sacrifício é
  detectado por material entregue com a peça atacada.
- Tudo traduzido nos 7 idiomas (pt, en, es, fr, ru, de, hi).

## Capivara guia imersiva

- A capivara aparece animada (sobe, balança, pula na festa, abraça no
  apoio) com balão de fala traduzido nos 7 idiomas: primeiro mate
  dado (elogio), primeira vitória, primeiro mate levado (apoio e
  incentivo), missão concluída, vitória, empate e derrota. Tocar nela
  dispensa. Momentos de "primeira vez" são lembrados no aparelho.

# Capybara Chess Beta 0.9.0-beta.6

## 67 melhorias em todas as áreas

1. Cancelar proposta de empate PvP (servidor)
2. Botão 'Cancelar proposta' no lugar do empate proposto
3. Bot avalia material ao aceitar empate
4. Replay começa na posição inicial
5. Posição morta rei+bispo x rei+bispo mesma cor
6. Desafio por link expira em 24h
7. Lista de até 3 partidas ativas para retomar
8. Fila ranqueada informa segundos e quantos aguardam
9. Convite direto carrega o ritmo da partida
10. Cancelar desafio direto enviado
11. Cancelar desafio de clube
12. Desafio de clube expira em 24h
13. Ranking com total e posição reais (fora do top 100)
14. Busca de jogadores por início do nome
15. Busca com limite anti-spam
16. Perfil público com limite anti-spam
17. Amigos retornam presença, rating e foto
18. Desfazer amizade (servidor)
19. Chat de amigos incremental (só mensagens novas)
20. Histórico do perfil paginado
21. Trocar senha exigindo a atual
22. Sair de todos os aparelhos
23. Remover foto de perfil
24. Bloco Segurança da conta em Suporte & Conta
25. Compra repetida não cobra de novo (idempotente)
26. Catálogo da loja pelo servidor (/shop/catalog)
27. Missões sem login retornam 401
28. Progresso de missão limitado à meta
29. Resgatar tudo sem recompensa é sucesso com count 0
30. Promo retorna is_admin atualizado
31. Reset de conta remove admin
32. Reset sai dos clubes e ajusta contadores
33. Bloqueio de caracteres invisíveis/bidi em nome e bio
34. Rate limit por usuário com Retry-After
35. Índices de banco para ranking e busca de nome
36. Produção recusa debug, segredo curto e porta inválida
37. Erros JSON em mais rotas e request_id no erro 500
38. Campos sem zoom automático no iPhone (16px)
39. Login com autocomplete e tecla Enter certa
40. Código promo com maiúsculas automáticas
41. Modais usam dvh (não cortam com barra do celular)
42. Tabuleiro cabe com celular deitado
43. Safe-area no topo e laterais (notch)
44. Listas não arrastam a página junto
45. Alvos de toque maiores em notificações/checkbox
46. Título h1 para leitor de tela
47. Anunciador de lances aria-live
48. Relógios com rótulo acessível
49. Modais de promoção/desafio com semântica dialog
50. Esc fecha modais e menus
51. Tocar fora fecha os menus
52. Movimento reduzido respeitado no jogo todo
53. Contraste do texto apagado melhorado
54. Slider de força com rótulo acessível
55. Idioma inicial pelo navegador do jogador
56. Animações pausam com aba oculta
57. Listas longas renderizam sob demanda
58. Imagem da loja com carregamento preguiçoso
59. CSS customizado versionado (cache certo)
60. Preconnect do CDN de confete
61. Service worker não perde tudo se um arquivo falhar
62. Assets renovados beta6 (sem cache velho)
63. Versão 0.9.0-beta.6
64. Nova suíte de testes das melhorias
65. Troca de senha revoga sessões antigas
66. Sair de todos invalida cookies antigos
67. Busca ordenada por rating

# Capybara Chess Beta 0.9.0-beta.5

## Menu de bots em quadros (desenho do Gabriel)

- Um único menu de bots: grade de quadros 2 por linha, com foto, nome e
  rating, do maior rating para o menor. Removidos o botão seletor
  duplicado e o menu nativo feio sem fotos da tela Jogar; lá ficou um
  botão só, mostrando o bot escolhido e levando à grade.

## Calibração, foto e código ADM

- Ao terminar a partida, o estado da calibração é recarregado do
  servidor: acabou a calibração, o aviso some sem precisar relogar.
- Foto de perfil: qualquer foto do aparelho é reduzida/comprimida no
  próprio celular antes de enviar (antes foto de câmera passava de
  1 MB e era recusada).
- Código ADM volta a funcionar: libera todo o catálogo e o admin para
  a primeira conta que resgatar, uma única vez no total. Resgate na
  sua conta antes de divulgar o jogo.

---

## Beta 4 (histórico)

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

## Beta 31 (correções de segurança e tabuleiro)

- Código promocional de liberação total saiu do código-fonte: agora vem só da variável `ADM_PROMO_CODE`, sem conceder admin.
- Senha: mesma regra no cadastro e na troca (7 a 128 caracteres com um símbolo).
- Senhas antigas gravadas em texto puro são trocadas por hash na inicialização.
- `/analysis/position` valida o FEN antes de enviar ao Stockfish.
- CSP: `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`.
- Service worker não guarda o token CSRF da sessão no cache do aparelho.
- Calibração contra bots desligada (faixa, fluxo e código morto removidos).
- Peças centralizadas nas casas reais do tabuleiro, com ajuste por tipo e por skin (capy, meme e pixel têm arte própria).
- Script `scripts/aplicar_sri.py` adiciona integridade (SRI) às bibliotecas de CDN (rodar uma vez com internet).

## Beta 32 (experiência e limpeza visual)

- Partida: botão Foco visível (antes só existia nas configurações), e atalho F.
- Dica da Rafachess (tecla H ou botão Dica): destaca o melhor lance. Só em treino contra bot, sem rating e fora do Bermuda, para o motor não ajudar partida que vale rating.
- Tela de partida mais limpa: sem botão de voltar duplicado, sem caixas vazias, sem emojis nas mensagens; abertura em uma linha discreta.
- Lobby: ícones SVG consistentes na barra lateral e no cabeçalho; cabeçalho numa linha só no celular.

## Beta 33 (setas retas, ameaças e traduções)

- Setas do motor (replay) e setas desenhadas com o botão direito: agora são retas e alinhadas às casas reais do tabuleiro. A cabeça é um triângulo na direção da linha, em vez de um marcador com escala fixa.
- Nova função: Ameaças (tecla T). Mostra em vermelho as suas peças que o adversário pode capturar agora. Cálculo local, sem motor.
- Traduções: todas as frases novas (dica, foco, ameaças, mensagens de empate, pedido de desfazer e tempo esgotado) em português, inglês, espanhol, francês, russo, alemão e hindi.
