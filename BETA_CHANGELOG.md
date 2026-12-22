# Capybara Chess Beta 0.9.0-beta.359 — adesivo premium em toda superfície, nome colorido original, trilha ao entrar, aniversário com idade (par do painel Admin Beta 360)

- **Adesivo premium em toda superfície (Gabriel)**: a prévia da loja e a grade de presentes ainda mostravam a pílula roxa "Xeque-mate!" (fallback antigo); agora loja, prévia grande, presentes, chat, DM, clube, partida, guerra, mensagem fixada antiga e histórico mostram o mesmo medalhão dourado animado Usuário Premium. Mesmo item `stickers_penta`, mesmo preço: quem tinha não paga de novo.
- **Nome colorido com o design original (Gabriel)**: a Beta 358 tinha adicionado sublinhado e sombra sem ele pedir; removidos, cores originais de volta, mantendo o nome colorido aparecendo no ranking e nas demais telas quando equipado.
- **Trilha tocando ao entrar (Gabriel)**: entrou no jogo, a trilha escolhida já toca no volume salvo, sem abrir Configurações; quem desligou continua desligado; se o navegador barrar o início automático, toca no primeiro toque. Só para ao sair do jogo; voltou ao navegador, retoma na trilha e volume escolhidos. As 7 trilhas seguem grátis, playlist fora, reembolsados não pagam de novo.
- **Data de aniversário com idade (Gabriel)**: ao selecionar dia/mês/ano aparece na hora "Você tem X anos"; só idades de 6 a 99 anos são aceitas, com frase simples fora da faixa, valendo na tela e no servidor. Proteção de menor e Modo Kids intactos.
- **QA**: suítes antigas destravadas (cliente de teste preenche cadastro completo só nos campos ausentes) e varredura item a item dos pedidos recentes conferida. Catálogo **153 IDs / 171 entradas** idêntico ao painel.
- Cache `?v=beta359` e `CACHE_NAME` v359 juntos; painel `?v=360`. Compra com dinheiro real segue desligada; painel segue só local. Sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.358 — trilha sonora nova grátis (7 faixas) + nomes originais dos bots (par do painel Admin Beta 359)

- **Correção de escopo (Gabriel)**: na Beta 350 o pedido era retirar **só a playlist do aparelho**, mas a trilha sonora saiu junto. A playlist continua fora; a **trilha sonora volta** — e volta como recurso **gratuito do jogo para todos, inclusive durante a partida**.
- **Decisão de justiça registrada**: os itens `music_match_penta` e `playlist_penta` **não voltam à loja**; quem foi reembolsado na Beta 350 **fica com os pentacoins** (compensação pela remoção além do pedido) e **não paga de novo**; o reembolso antigo não repete (marcador da Beta 350 intacto). Catálogo segue **153 IDs / 171 entradas**, idêntico ao painel.
- **7 trilhas NOVAS** (não são as 4 antigas), composições geradas por código WebAudio neste projeto, sem arquivo/sample e sem melodia de terceiro (gênero como referência, não cópia de artista): **1. Capivara no Tabuleiro** (tema do jogo), **2. Funk da Lagoa** (funk), **3. Rock do Cavalo Louco** (rock), **4. Brisa do Pantanal** (relaxante), **5. Neon do Xeque-Mate** (eletrônica), **6. Samba do Peão** (samba brasileiro) e **7. Arena dos Reis** (épica de torneio) — melodias, ritmos e harmonias diferentes, loop fechado com variação a cada volta. Origem registrada no `NOTICE.md` e em `/creditos`.
- **Controles** em Configurações → Áudio & BGM: liga/desliga, seletor das 7, volume próprio (persistido no aparelho) e Testar Trilha, nos 11 idiomas. Padrão **desligado**, só toca após gesto do usuário, pausa com a aba oculta e retoma ao voltar, para no logout/tela de login, troca de faixa reinicia. Sons de lance/captura/xeque independentes (toggle próprio). Faixa escolhida volta a persistir no perfil (`bgm_choice` 1..7; valor antigo 1..4 segue válido).
- **Nomes originais dos bots de volta** (Gabriel: a conformidade da Beta 354 trocou sem ele pedir): Pedro, Dill, Erick, Rafachess, Mendes rei deles e os bônus (Guilhermão do Grau, Kri-Kri do Tabuleiro, Supi Supimpa, Leitão de Ataque, Fier Relâmpago, Molina Veloz, Lucas Mitológico, Alien de Gotham, Júlia Alvoredo, Dama Safira, Rainha do Brasil) — grade, partida, selos, falas, tutorial, torneio e avatares. Lendas seguem nos nomes-paródia de antes da 354. **Super GM Camargo** continua completo ("Super" traduzível). Força, selos e progresso intactos: migração de volta idempotente (`bot_original_names_v1`) renomeia o gravado sem perder conquista de quem jogou com nome fictício. Bots com nomes inspirados em personalidades do xadrez são **paródias fictícias, sem relação nem endosso de pessoas reais** — aviso em `/creditos` e nos termos (fora da tela do jogo, como o Gabriel pediu; versão dos termos sobe uma vez).
- **Telas limpas (Gabriel)**: fora os detalhes técnicos/jurídicos das telas do jogo — aviso de paródia, "títulos internos", "conquistas internas sem valor" e afins saíram da tela de Bots, dos selos e do perfil. O que a lei exige fica só em Termos, Privacidade e `/creditos`. Nenhuma função removida.
- **Nome colorido em todo lugar (Gabriel)**: causa provada — ranking online/Bermuda, busca, clube, torneio e cabeçalho da partida nem recebiam o `active_name_effect` equipado (só perfil/lobby mostravam). Agora o campo viaja saneado nos payloads e a classe é aplicada em todas essas superfícies, com sublinhado sutil e contraste claro/escuro (não depende só da cor).
- **Adesivo Usuário Premium**: o adesivo "Xeque-mate!" saiu; entrou medalhão dourado espelhado com capivara coroada, brilho passando em animação leve (respeita redução de movimento) e faixa PREMIUM. Mesmo pacote `stickers_penta`: quem tinha continua com tudo, sem pagar de novo; mensagens antigas com o adesivo velho mostram o novo.
- **Tela profissional, sem informação beta**: fora nota de ordenação e crédito de licença da loja, texto jurídico do cadastro, aviso técnico do Google e afins. Licença/crédito seguem em `/creditos`; lei em Termos/Privacidade.
- **Volta dos juízes (Juiz 2)**: selo/texto "Beta" fora da tela do login, do título (`APP_NAME` = Capybara Chess), da meta/h1 e do compartilhar/menu; nome colorido completado na lista de amigos, pedidos recebidos, membros do clube e chats do clube, da guerra e da partida (payload saneado + classe na tela); sobrenome espanhol de bot comum restaurado para **Molina**; chave morta da frase de paródia removida dos 10 i18n (união 2397) e comentário velho corrigido.
- Cache `?v=beta358` e `CACHE_NAME` v358 juntos; painel `?v=359`. Compra com dinheiro real segue desligada; painel segue só local. Sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.357 — um botão só contra bot + Engine, termos uma vez só, data clara, Super GM Camargo (par do painel Admin Beta 358)

- **Bots (relato do Gabriel)**: a tela de Bots Oficiais tem **um botão principal só**, com o nome do bot escolhido ("Jogar contra {nome} ({rating} Elo)") e resumo da seleção. O Stockfish saiu do caminho: ícone **Engine** (SVG) no topo abre uma folha separada ("Engine Stockfish — não é o bot escolhido"), onde se ajusta a força (salva no aparelho, sem ser sobrescrita ao trocar de bot) e se joga contra a engine usando cor/ritmo da tela. Torneio contra bots e demais caminhos do Stockfish intactos.
- **Guia sem parecer selecionado**: o card do guia tinha contorno dourado fixo, o mesmo visual da seleção — parecia dois bots selecionados. Agora guia é faixa verde no topo + "Seu guia"; seleção é borda dourada + selo de confere, só no bot realmente escolhido.
- **Nome completo**: o bot/guia é **Super GM Camargo** (grade, partida, selo SP, falas, tutorial, Kids e gambitos); "Super" é traduzido nos outros idiomas, GM e Camargo ficam. Número 10, selo e progresso intactos; registros antigos migram (`bot_fictional_names_v3`).
- **Termos uma vez só (causa provada)**: sair voltava para o modo **cadastro** (termos + data na tela) e a tela abria em cadastro — por isso os termos apareciam toda hora ao entrar/sair, mesmo com o aceite gravado. Agora a tela abre e volta no **login**; termos/data só ao criar outra conta. Quem ainda não confirmou a versão atual confirma uma vez logo após entrar (idade já declarada não é pedida de novo: só o reaceite); confirmado no servidor, nunca mais — só conta nova ou mudança real de versão. Aceite real da Beta 354 intacto.
- **Data de nascimento clara**: dia/mês/ano em campos próprios (cadastro, confirmação de idade e conta de criança), exemplo preenchido e erro em frase simples dizendo exatamente o que corrigir — sem o "ano inválido" do seletor nativo. Servidor aceita `birthdate_parts` e devolve o mesmo erro específico; guarda só a faixa de idade, como antes.
- Cache `?v=beta357` e `CACHE_NAME` v357 juntos; painel `?v=358`. Catálogo **153 IDs / 171 entradas** idêntico. Compra com dinheiro real segue desligada; painel segue só local. Sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.356 — boot PostgreSQL sem ERROR: sqlite_master traduzido (par do painel Admin Beta 357)

- **Causa**: o tradutor SQLite→PostgreSQL só cobria `SELECT 1 FROM sqlite_master WHERE type='table' AND name='x'`. A forma `SELECT name FROM sqlite_master WHERE type='table'` (migração de nomes fictícios no boot e `purge_child_social`) vazava crua: no Render era pulada com `[ERROR] Statement de boot pulado` e a migração gravava o marcador sem renomear; no age_gate viraria erro ao virar criança.
- **Correção**: toda forma de `sqlite_master` usada no código traduz para `information_schema.tables`/`pg_indexes`; a migração repete uma vez como `bot_fictional_names_v2` (idempotente, sem duplicar nem apagar dado) e só grava marcador se a lista de tabelas veio de verdade.
- Cache `?v=beta356` e `CACHE_NAME` v356 juntos; painel `?v=357`. Catálogo **153 IDs / 171 entradas** idêntico. Compra com dinheiro real segue desligada; painel segue só local. Sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.355 — fila do Gabriel: coordenadas, pós-partida no celular e painel (par do painel Admin Beta 356)

- **Coordenadas (item 1)**: números das fileiras do lado **direito** do tabuleiro em Estudos/ABC inteiro — treino Coordenadas (duas visões), ABC, tabuleiros de Estudos/gambitos e Meu xadrez. Letras seguem embaixo. Casa pedida continua sendo a casa aceita.
- **Pós-partida no celular (item 2)**: causa do tabuleiro cortado era o encolhimento no CSS sem redesenhar o Chessboard.js (grade em px fixo). Resize agora vale também com a partida encerrada, folha com teto em px, orçamento fechado de altura, guia fora da frente no celular e paisagem baixa com folha lateral. Tabuleiro inteiro, barra do jogador sem sobreposição.
- **Painel (item 3, por último)**: contadores clicáveis abrem a aba correspondente (Bugs Abertos abre os relatos), badge de contagem na aba Bugs e link direto por `#bugs`/`#denuncias`/`#torneios`. Catálogo **153 IDs / 171 entradas** idêntico ao jogo.
- Cache `?v=beta356` e `CACHE_NAME` v355 juntos; painel `?v=356`. Compra com dinheiro real segue desligada; painel segue só local. Sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.354 — rodada de conformidade: licenças/Play, Kids/LGPD, moderação e loja virtual (par do painel Admin Beta 355)

- **Licenças e créditos**: `LICENSE` GPL-3 integral, `NOTICE.md`, `licenses/` (GPL-3/CC0/BSD-3 do cburnett + manifesto de terceiros), `ASSETS.md` e página pública `/creditos`; peças e skins creditam Colin M.L. Burnett (BSD-3-Clause). Bots clássicos só com nomes de paródia — nomes reais fora do código, migração dos já gravados por hash. Stockfish pinado no Dockerfile. Tudo isso entra no ZIP e na imagem Docker.
- **Play Store (preparo, sem publicar)**: pasta `playstore/` com manifesto TWA, formulários (acesso, teste fechado, classificação, segurança de dados, público-alvo) e listagem pt-BR/en-US. Nenhum app publicado ainda; teste fechado e decisões de publicação seguem pendentes do Gabriel.
- **Kids protegido + LGPD**: cadastro novo pede data de nascimento e aceites reais de termos/privacidade; menor de 13 só em conta de criança criada pelo responsável, com consentimento e PIN, trava Kids e limites de social/loja; contas antigas ganham carência com modal de declaração/reaceite (social/loja fecham após a carência). Direitos do titular na tela: exportar dados, excluir conta, revogar consentimento, visibilidade do perfil, corrigir país e definir senha em conta Google. Retenção por inatividade com script próprio.
- **Moderação**: denunciar em DM, chat, clube e perfil, página pública `/denunciar`, bloqueio, fila de análise com prazo e recurso/apelação; painel Admin Beta 355 ganha a aba **Denúncias**. Catálogo **153 IDs / 171 entradas** idêntico ao jogo.
- **Loja virtual honesta**: confirmação antes de comprar com moedas do jogo e extrato das movimentações. **Compra com dinheiro real segue desligada** e nenhum preço em R$ aparece na tela nem no payload enquanto estiver desligada.
- **Volta 3 dos juízes**: falas dos bots 12/13 em hi/ar/ru/uk só com nome fictício transliterado, traço e avatar do Rei da Lagoa sem referência a pessoa real; selos sempre internos (ranking, partida, configurações, fila) e rating chamado de Elo/rating Capybara Chess nos 11 idiomas; exportação de dados cobre todas as tabelas com dado pessoal (segredos redigidos, exclusões justificadas uma a uma); retenção sem cron pago sem ordem do Gabriel (decisão em `docs/RETENCAO_DECISAO.md`, política sem garantia de data); guarda Kids sem varredura de tabela e `/creditos`/`/denunciar`/`/auth/me` sem leitura extra.
- **Volta 4 dos juízes (J1)**: tutorial apresenta o Rei da Lagoa como Guardião da lagoa (sem traço de pessoa real); docs históricos (`BETA_CHANGELOG.md` e `ARQUITETURA.txt`, idêntico no painel) limpos de nomes/traço de pessoa real mantendo o sentido; varredura do teste volta3 agora é case-insensitive e cobre raiz, `docs/`, painel e ZIPs (recém-empacotados e entregues).
- Cache `?v=beta354` e `CACHE_NAME` v354 juntos; painel `?v=355`. Painel segue só local. Deploy conjunto com o Admin Beta 355 quando o Gabriel mandar; sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.353 — Reportar Bug corrigido (par do painel Admin Beta 354)

- **Reportar Bug volta a enviar** (relato do Gabriel em 2026-12-22: título "teste de bug", Visual/Botões, Média, "os botoes sobreposto" mostrava em vermelho "currentMode is not defined" e não enviava): o envio lia uma variável que nunca existiu e quebrava antes de chamar o servidor. Agora o relato manda a tela atual de verdade (e avisa se há partida aberta), funciona de qualquer tela, com ou sem partida/modo ativo, no celular e no PC, logado como já era a regra.
- **Erro de envio sem texto técnico**: se a conexão cair ou o servidor falhar, a tela mostra frase simples — "Não foi possível enviar o relatório. Confira a conexão e tente de novo. O texto que você escreveu continua aqui." — traduzida nos 10 idiomas, e o título/descrição digitados não se perdem (só limpam depois do envio confirmado). Erros do servidor que já são frases simples (sessão expirada, limite de envios, validação) continuam aparecendo traduzidos.
- **Ponta a ponta conferido**: enviar pelo jogo grava; o relato aparece na aba Bugs do painel com título, categoria, prioridade, descrição, jogador e data; busca/filtro acham; mudar o status grava (permissões iguais: readonly não lê relatos). Painel Admin Beta 354: só renumeração, docs e teste da aba Bugs — nenhuma tela nova; catálogo **153 IDs / 171 entradas** idêntico ao jogo.
- **Varredura do mesmo tipo de erro** em suporte/feedback: trocar senha sem conexão ficava sem aviso e com a senha digitada no campo — agora avisa com frase simples (10 idiomas) e limpa os campos. Copiar e-mail de suporte, ajuda, código promocional e navegação de suporte conferidos sem esse erro.
- Cache `?v=beta353` e `CACHE_NAME` v353 juntos; painel `?v=354`. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 354 quando o Gabriel mandar; sem push nesta entrega.

# Beta 352

Beta 352 (jogo) + Admin Beta 353 (painel): chaveamento visual com
zoom/pinca/arrastar e detalhe do confronto (bots e online), ida e
volta com agregado e Armagedom, torneio online (Meu xadrez >
Desafios) com link de convite, rating opcional e sorteio por
rating/aleatorio/decisao, missoes/diplomas novos, XP do cla com
beneficio real (+2 vagas gratis por nivel, cofre nao vende XP),
menu de sair pos-partida fora do tabuleiro, layout fluido
celular/tablet/PC/DPI e coordenadas corrigidas (a1 escura).
Painel: aba Torneios online (listar/encerrar com permissao).

# Capybara Chess Beta 0.9.0-beta.351 — Meu xadrez, notação no seu idioma, loja por preço e rating em jogo (par do painel Admin Beta 352)

- **Meu xadrez (a antiga central, com nome de gente)**: o nome "Central de imersão" saiu da tela. A área agora se chama **Meu xadrez** — "O desafio de hoje, seus desafios e o seu progresso — no seu ritmo" — organizada por intenção em **Hoje** (problema do dia em destaque, meta da semana, sua constância, Resumo do Camargo), **Desafios** (torneio contra bots em destaque, série melhor de 3 ou 5, partida sem relógio, dois jogadores um aparelho, cartão da posição), **Treinar** (corrida de problemas, Onde eu errei?, finais essenciais, Comece ganhando, Suas aberturas, Que abertura é essa?, jogar esta posição, Rever partida de fora) e **Meu progresso** (evolução do rating, seus números com aberturas mais jogadas, rivalidades, partidas recentes). Nenhuma das 20 funções sumiu; jargão (PGN/FEN/repertório/correspondência) saiu do título e ficou no subtítulo. No celular, que antes não tinha porta para a área, **Meu xadrez entrou na folha Mais** (barra inferior igual, bolinha do Mais igual); no PC subiu para o bloco de jogar do menu. Visual nas cores do jogo (verde pantanal, creme, dourado ipê). Atalhos do pós-partida (Onde eu errei?/Cartão) iguais.
- **Notação algébrica no idioma da interface**: lance exibido/explicado usa as letras do idioma — português R D T B C (Tdd8, Dxf7#, e8=D), espanhol R D T A C, francês R D T F C, alemão K D T L S, russo/ucraniano Кр Ф Л/Т С К, turco Ş V K F A; árabe/hindi/chinês seguem em inglês (K Q R B N), sem inventar padrão. Vale histórico de lances, replay/análise, lições de gambitos/Estudos, quiz Onde eu errei?, dica do Camargo e PGN importado na tela. **PGN de arquivo (copiar/baixar/exportar) e dados internos continuam no padrão internacional em inglês.**
- **Loja organizada por preço**: em cada aba, do mais barato ao mais caro — primeiro camarcoins (preço duplo ordena pelo camarcoin exibido), depois pentacoins, exclusivos de missão no fim; desempate estável. Pacotes e presentes na mesma ordem. Nenhum preço mudou.
- **Rating em jogo, sem surpresa**: em partida ranqueada e Bermuda, logo abaixo do seu rating aparece a previsão do servidor — Vitória +N · Empate ±N · Derrota −N — calculada com a mesma regra da liquidação (calibração das 3 primeiras, K, antifarm do par em 24h, piso 100). No fim, a variação real entra destacada no pós-partida (verde se ganhou, vermelho se perdeu) junto do rating novo, e a interface atualiza na hora, sem recarregar. Casual e treino contra bot fora do Bermuda não mostram variação que não existe.
- **Volta 1 dos juízes (UX/design)**: previsão de rating não é mais reanunciada a cada poll (sem `aria-live` e só reescreve quando os valores/idioma mudam); atalhos do pós-partida (Onde eu errei?/Cartão) aguardam a aba pintar de verdade — sem timer fixo — e rolam até o conteúdo; abas do Meu xadrez cabem em 320px nos idiomas de palavra longa (alemão/russo/ucraniano/turco); no PC cabeçalho e abas alinham na mesma coluna de 760px do corpo; um botão dourado por seção (só o herói: Problema do dia, Corrida de problemas e Torneio), demais em creme, título da página acima do herói; notas da loja e do PGN no piso de 12px e a da loja avisa que exclusivos de missão vão no fim (frase traduzida nos 10 idiomas).
- **Painel Admin Beta 352**: só renumeração e docs; catálogo **153 IDs / 171 entradas** idêntico ao jogo. Cache da tela `?v=352`.
- Cache `?v=beta352` e `CACHE_NAME` v351 juntos. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 352 quando o Gabriel mandar; sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.350 — torneio contra bots, central de imersão, 48 itens e fim da playlist (par do painel Admin Beta 351)

- **Aviso — música/playlist removidas com reembolso**: os itens `music_match_penta` (6 pentacoins) e `playlist_penta` (10 pentacoins) saíram da loja e do jogo (sem BGM nem controles de música; os sons do jogo ficam). Quem tinha os itens recebe o valor integral de volta em pentacoins automaticamente na subida da Beta 350, uma única vez. Presente pendente desses itens é encerrado com estorno ao remetente ou convertido em pentacoins ao destinatário, sem perda.
- **Torneio contra bots**: monte seu campeonato privado (mata-mata 4/8/16 com disputa de 3º lugar, grupos + mata-mata 8/16, liga 6/8/10), escolha os bots ou sorteie o resto, um ritmo só e um torneio ativo por conta, salvo entre sessões (expira em 30 dias sem jogar). Bot contra bot é simulado no servidor e revelado a cada rodada; empate no mata-mata tem desempate e Armagedom. Prêmio em camarcoins conforme a força do campo, com teto de 25 por dia em torneios e sem taxa de entrada. Dentro do torneio não há dica, voltar lance nem revanche: o pós-partida volta para a central do torneio.
- **Central de imersão (menu novo)**: Hoje, Meu jogo, Treinar e Jogar num lugar só — problema do dia com sequência, meta da semana, sua constância, relatório do Camargo, rivalidades, evolução do rating, estatísticas, nome da abertura, corrida de problemas, onde eu errei, jogar esta posição, finais essenciais, vantagem de peça, repertório de gambitos, importar/exportar PGN, série melhor de 3/5, partida sem relógio contra o bot, dois jogadores no mesmo aparelho e cartão de posição para compartilhar. Treino é amistoso: não mexe em rating, moeda, missão nem selo.
- **48 itens novos, só camarcoins**: 15 conjuntos completos (moldura + capa + peças) com temas brasileiros e universais — Jardim das Abelhas, Biblioteca do Clube, Farol da Costa, Futebol de Várzea, Cerrado em Flor, Serra da Neblina, Sertão do Sol, Roda de Capoeira, Maria Fumaça, Lençóis de Areia, Frevo Colorido, Boi Bumbá, Areias do Egito, Noite Estrelada e Amazônia Viva — e 3 nomes coloridos equipáveis (Verde-Mata, Azul-Atlântico e Roxo Ipê) no novo slot de nome do perfil.
- **12 utilidades novas na loja (aba Utilidades)**: 7 em camarcoins — Vale Troca de Nome (80), Vale Presente sem Taxa (40), Bio Estendida (300), Status no Perfil 30 dias (150), Caderno do Enxadrista (250), Partidas Favoritas (200) e Cofre de Camarcoins (180) — e 5 em pentacoins — Título Personalizado (5P), Slot Extra da Vitrine II (6P), Vale Troca de Bandeira (2P), Destaque no Clube 30 dias (3P) e Fundo de Perfil (4P). Consumível/temporário empilha até o teto sem cobrar além dele; presente entre jogadores e do painel funcionam; nenhuma dá vantagem em partida (sem pay-to-win).
- **Clã único**: quem já está num clube não entra em outro nem funda outro, por nenhum caminho (direto, senha, código/link, convite ou pedido aprovado) — a tela avisa para sair do clube atual primeiro. Quem já estava em vários clubes mantém todos (ninguém é expulso), mas não entra em outro até sair de todos menos um; convite/pedido pendente de quem já está em clube expira na subida.
- **Catálogo final**: 153 IDs / 171 entradas no painel (104 camarcoin + 57 pentacoin + 10 missão), idêntico jogo = painel.
- **Painel Admin Beta 351**: catálogo acompanhando o jogo (música fora com reembolso, 48 itens novos e 12 utilidades enviáveis como presente). Cache da tela `?v=351`.
- Cache `?v=beta350` e `CACHE_NAME` v350 juntos; torneio e central de imersão entram no shell offline. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 351 quando o Gabriel mandar; sem push nesta entrega.

# Capybara Chess Beta 0.9.0-beta.349 — gambitos: trilha sequencial que ensina sempre (par do painel Admin Beta 350)

- **Sequência completa ensina sempre** (relato do Gabriel): lição principal → repetir → "Próxima lição: <variante 1>" ensina lance a lance → repetir → 5 exercícios → "Próxima lição: <variante 2>" … até a variante 10 → conclusão 50/50 com plano e próximo gambito. O caminho sequencial nunca cai em exercício de variante não ensinada; atalho pelo card pode, mas com aviso na tela ("Aprender agora" é o principal). Retomada onde parou (etapa salva por gambito, passo exato da lição/repetir/exercício), pular exercício vira pendente e volta antes de concluir, revisão só explícita e nomeada, migração sem punir (selo antigo = assistida; bloco com resolvido infere repetida). Prova: `tests/test_beta349_gambitos.js` (trilha completa nos 10 gambitos só pelo botão principal até 50/50).
- **Ensino cobre o que cobra**: `teach_until` passa a cobrir o lance do 1º exercício e a resposta (antes parava antes dele), mínimo de 4 lances próprios ensinados nas 100 variantes; nota por lance e por resposta do adversário, dica da posição por exercício (sem nomear a solução), plano do gambito sem SAN e sinal de reconhecimento por variante — nos 7 idiomas dos dados, gerados dos fatos do lance pelo `tools/generate_gambits.py` (regenerar reproduz o arquivo; dicas autorais onde o material engana: danish:14/26, latvian:45/19, kings:48, evans:14, scotch:21). Abertura da lição: plano + sinal + "toque em Próximo lance" (+ "ele começa com…" nas pretas); recap no fim da lição/repetir/bloco.
- **Coesão dos exercícios**: janelas com salto 2 em todos os blocos (antes salto 1/3/4 e buracos); IDs de exercício preservados — nas janelas corrigidas a posição do ID muda, o progresso por ID não se perde. Desvios por colisão de FEN com irmãs: Evans/Pierce janela no ply 16 e Escocês/Dubois-Réti no ply 12 (linha estendida). Transposições entre irmãs com mesmo esperado documentadas no gerador (latvian/englund/smith-morra/budapest). Continuação com 3+ lances ou mate em todos (16 linhas estendidas), xeque final com saída mostrada.
- **Siberiana é armadilha a evitar**: "Armadilha Siberiana (evite o mate)" ensina a prevenção (h3 antes de …Cg4) em vez de premiar Cxd4, que leva Dh2#; nenhum exercício dos 500 espera lance que permite mate em 1 contra. Armadilhas a favor seguem até o mate (Budapeste/Englund).
- **Erro que ensina**: escada de dica (plano/dica da posição → peça → casa com seta → "Solução: SAN" + nota), lance ilegal com mensagem própria (rei em xeque especificado) sem avançar a escada, alternativo recusado com contraste, acerto com "Certo: SAN — dica", alternativo aceito mostra a ponte para a linha, solução em etapas que volta à posição e pede jogar sem seta (revelado não conta como resolvido).
- **Celular/rótulos/foco**: ação principal nomeia o destino em todos os estados e fica grudada abaixo do tabuleiro (sem rolar para avançar), tabuleiro dimensionado pela altura útil no celular, lista agrupada De brancas/De pretas com progresso em palavras (sem ECO no card; ECO no subtítulo), nomes de variante com SAN em português (Ca5/Dd4/Cxe5), contador "Introdução"/pontos do bloco com aria, cards focáveis com "você está aqui" e foco preservado, status com cor por tipo, frases novas nos 11 idiomas da UI.
- **Painel Admin Beta 350**: só renumeração; catálogo **113 entradas/95 IDs** idêntico ao jogo. Cache da tela `?v=350`.
- Cache `?v=beta349` e `CACHE_NAME` v349 juntos. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 350 quando o Gabriel mandar; sem push nesta entrega.
- **Não entrou (decisão do Gabriel pendente)**: teto de sync de Estudos (300/sync, 400/dia) mantido como está — subir mexe em recompensa/anti-farm; revanche/dica no Bermuda, conta só-Google definir senha e cancelar presente/desafio pela tela seguem pendentes.

# Capybara Chess Beta 0.9.0-beta.348 — material nas barras, lição das variantes de gambito, latência e QA (par do painel Admin Beta 349)

- **Material capturado**: faixa de capturadas nas duas barras de jogador (miniaturas na skin da partida, vantagem `+N` só do líder, altura reservada sem empurrar o tabuleiro, rótulo acessível) e as mesmas faixas no replay/análise. Cálculo puro a partir do FEN (`materialSummary`, valores 1/3/3/5/9, promoção/subpromoção/en passant sem peão fantasma); linha antiga de material/glifos fora. Correção junto: troca de skin no meio da partida não vira peão branco (`refreshMatchPieceSkins` com código de peça). Frases novas nos 10 idiomas. Prova: `tests/test_beta348_material.py`.
- **Gambitos — aprender antes do exercício**: clicar numa das 100 variantes/armadilhas agora ensina a linha lance a lance (antes caía direto no exercício de posição nunca vista). Variantes publicam `lesson`/`teach_until` (ensina até a posição do 1º exercício; armadilhas até o mate), gerador funde o i18n publicado sem apagar tradução e regenerar reproduz o arquivo. Fluxo: assistir → repetir de memória → exercícios só do bloco da linha (x/5, sem vazar para outra variante), ideia só depois da 1ª tentativa/dica, continuação mostrada ao acertar, controles logo abaixo do tabuleiro, rótulos que dizem o que o botão faz. Ids/FEN/`moves` dos 500 exercícios intactos (sync/missões/progresso). Provas: `tests/test_beta348_gambitos.py` + `.js`.
- **Latência (sem mudar comportamento)**: 1 conexão por requisição entre hook de identidade e rota (contextos sequenciais inclusos), leitura pura sem commit, Estudos baixando puzzles/gambitos/studies em paralelo com execução na ordem, gzip no `/sw.js`. Prova: `tests/test_beta348_latencia_qa.py`.
- **QA provados corrigidos**: timeout liquidado no `/move` devolve payload completo (`success`/FEN/relógios/moedas da folha); timer do ETA da análise não vaza ao trocar de partida (sem voltar a cancelar o cálculo); mortos removidos (`cancelReplayAnalysis` + rota `analysis/cancel`, `preview_outcomes`, `user_opted_out_direct_challenges`, `virtualPieceAt`); senha igual ao nick + símbolo recusada (normalização simétrica, cadastro e troca); bug com status `' open '` aparece no filtro "Abertos" igual ao contador (TRIM dos dois lados).
- **Painel Admin Beta 349**: itens de preço duplo derivados do catálogo — Junina/Sakura também desabilitados para admin (antes escolhia e era recusado no envio); catálogo **113 entradas/95 IDs** (49 camarcoin + 54 pentacoin + 10 missão), idêntico ao jogo. Cache da tela `?v=349`.
- **Testes velhos re-travados**: catálogo 95/113 (`test_beta341_catalogo_contrato.py`), render painel 349 (`test_beta346_juiz.py`), harness beta332 (`activeGameMeta`), pins de versão dos ciclos front (`?v=beta348`) e do SW. Gate literal novo: `tests/test_beta348_gate.py` (substitui o da 347).
- Cache `?v=beta348` (incl. studies/gambits/css/js tocados) e `CACHE_NAME` v348 juntos. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 349 quando o Gabriel mandar; sem push nesta entrega.
- **Dívida conhecida (não entrou nesta rodada)**: latência — brotli, JS inline externo versionado, precache do SW enxuto/reuso entre betas, `/classic/ranking` enxuto no front atual, fundir SELECT de identidade nos polls quentes, reduzir SELECTs de `/missions` e `/clubs/<id>`, `capybara-learning.css` lazy; gambitos — notas autorais por lance das variantes (legenda automática por enquanto) e progresso de lição de variante só local (sem sync); material fora de partida/replay (Estudos/puzzles/Kids/ABC seguem sem faixa); pins não-só-versão dos ciclos front (contraste emerald/sky/orange no ciclo 3, contraste/`hover:bg-red-800` no ciclo 4, `bg-amber-400` no ciclo 5, harness do ciclo 7 sem `classList` no mock do botão Resgatar tudo) e dívida herdada da 345 em 164/165/168 (declarações anuladas pré-existentes); decisões do Gabriel pendentes — cancelar presente/desafio pela tela (rotas prontas sem botão), conta só-Google definir senha, revanche/dica no Bermuda.
- **Descartados com motivo (QA)**: órfãos ao excluir clube (falso positivo de banco compartilhado), revanche contra bot via rota (front nem chama), análise 503 sem Stockfish local (erro tratado), botão de pacotes desabilitado (compra real desligada de propósito), `pluralCategoryIntl` morta mantida de propósito, clube com acento diferente coexistindo (desenho), doação/`bgm_choice` string numérica (parser limitado de propósito), DM sem `sender` 403 (guarda global), estrela Kids >3 só via localStorage adulterado (servidor filtra), status NULL em `bug_reports` (coluna NOT NULL).

# Capybara Chess Beta 0.9.0-beta.347 — análise sem rolar, barra de ação grudada, análise mais rápida, Capivara Carinhosa 2300 (par do painel Admin Beta 348)

- **Análise (relato do Hugo)**: controles de passar lances logo abaixo do tabuleiro, antes de precisão/minerais/PGN — passar lance sem rolar e sem perder o tabuleiro de vista.
- **Método anti-rolagem**: barra de ação grudada no topo em Missões (Resgatar tudo + saltos Do dia/Missões/Concluídas) e nas abas de Conquistas; diárias prontas primeiro; diplomas resgatáveis primeiro; empate/voltar-lance fixos na base no celular; DM abre direto na conversa.
- **Latência da análise**: orçamento 1,05s/posição teto 42s → 0,70s/posição teto 30s; ETA honesto com contagem no botão; sair do navegador não cancela (cache espera na volta); livro de aberturas aquecido no boot.
- **Capivara Carinhosa 2300** de verdade (força do motor e ordem na grade), continua sem selo RF.
- **Reportar Bug chega no painel**: aba Bugs no Admin 348 lista jogador, texto, data e status (antes só existia contador).
- **Bugs provados corrigidos**: link de desafio confirma antes de desistir da partida ativa; Voltar Lance some onde o servidor recusa; nick canônico no cadastro; copiar código de recuperação com aviso; playlist para no logout; nota de custo do nome; fundar clube mostra a moeda; promo vazio avisa; desfazer amizade na tela.

# Capybara Chess Beta 0.9.0-beta.346 — selos MD/RF removidos, guia é o Camargo, boneco nunca some (par do painel Admin Beta 347)

- **Selos MD/RF removidos de vez** (pedido do Gabriel): Rei da Lagoa (13) e Capivara Carinhosa (12) seguem bots jogáveis, sem selo/premiação — grade mostra traço de personalidade no lugar ("Guardião da lagoa" / "Carinho e força"). Quem já tinha MD/RF: linha apagada na subida (achievements + vitrine, sem converter em outra premiação) e filtrada em perfil/ranking/diplomas; diploma "Todos os selos" agora é 11.
- **A Capivara Guia é o Camargo** (bot 10, 2850, selo SP): identidade única no código (`GUIDE_BOT_NUMBER`), tutorial apresenta o guia como o bot da grade, cabeçalho com mini-avatar + "Camargo · seu guia", etiqueta "Seu guia" no cartão, botão "Ver o Camargo nos Bots" no fim do tutorial e título SP "venceu o Camargo, seu guia". Dica de treino é "Dica do Camargo"; contra ele, sem dica (tela e servidor). Progresso de quem já venceu intacto.
- **Boneco não some mais**: no tutorial, alvo no topo ou área grande fazia `opacity: 0` e o Camargo sumia em metade dos passos; agora ele sempre fica visível (acima/abaixo do alvo ou encolhido em ponto seguro acima do painel), deslizando sem fade. Fala imersiva sai com fade+deslize.
- **Relógio do bot em 0 encerra a partida** (relato do Gabriel: "o tempo do bot chega a 0 e mesmo assim a partida continua"): bot sem graça de lag de rede (bandeira em ≤ 0 depois de pensar de verdade; graça de 0,5 s segue só para humano/PvP), pensamento real cobrado em /move, resgate, restore e criação (sem `max(0,...)`+incremento ressuscitando, mate pensando além do relógio = timeout), ausência do jogador segue não contando contra o bot (Beta 295), mostrador nunca 0:00 com partida ativa na vez do bot, engine com teto duro pelo restante e bot fraco com limite de tempo, premove sem entrega verificada não ressuscita relógio zerado, snapshot com `saved_at` descontado no restore. Prova: `tests/test_beta346_relogio.py`.
- **Menu da pós-partida achável** (Gabriel: "esse menu nunca é achado"): botão "← Menu" fixo no topo esquerdo, fora da folha, só no fim da partida (z85, acima de espada/empate/chat z60 e do guia z80, abaixo dos diálogos z95), 52px, fundo claro, sai sem confirmação — vale mate, tempo, desistência, empate, aborto, bot, PvP e espectador (que não tinha folha). Botão da folha mantido. Guia pós-jogo não cobre mais a folha no celular/tablet (fica acima dela) nem o tabuleiro/painel no PC (canto inferior direito); fim de partida fecha o chat antes de mostrar a folha. Prova: `tests/test_beta346_menu_pos.py`.
- **Excluir clube/clã** (Gabriel: "não existe uma opção de deletar o clã"): zona de perigo no fim de Gerenciar clube, só o líder vê e só ele exclui (vice/colíder/membro/estranho recusados no servidor). Confirmação em 2 passos sem senha — consequências com números reais (membros, cofre/XP/troféus) e digitar o nome exato, botão final só acende quando bate e foco inicial no Cancelar. Guerra pendente/ativa bloqueia (409, mensagem clara; cancelar/encerrar antes) para não dar troféu sem jogar nem apagar placar pontuado. Limpeza completa transacional (membros, chat, enquetes, eventos, torneios, convites, pedidos, desafios, guerras encerradas) sem tocar perfil de ninguém; auditoria `club_deleted` fora do clube. Prova: `tests/test_beta346_excluir_clube.py`.
- **Botões novos + modernização** (proposta do criativo): sistema único `.btn` (primário dourado ipê 52px, secundário creme, perigo translúcido, fantasma, chip na linguagem da nav; foco dourado, desabilitado 45%, carregando com spinner/aria-busy) nos botões principais, sem botão azul/violeta; textura sutil de casas nas superfícies. Termos: Classificação, partida online valendo pontos, presença do dia, galeria dos destaques, destaque da guerra, resgatar (um verbo só), Camarcoins, brasão do clube, lance antecipado, pontuação (rating); Bullet/Blitz/Bermuda com explicação ao lado. Prova: `tests/test_beta346_botoes.py`.
- **Juízes (volta) fechados**: bandeira gravada do bot ≤0 liquida independente da vez em /state, claim, settle e /move (antes do relógio do jogador e de mate posterior; criação estourada nasce timeout sem lance); mostrador abaixo de 1s mostra centésimos no main e o piso do bot dispara claim automático/botão (espectador com piso, offline com backoff); restore exige `saved_at` válido não-futuro; guarda `server_time` também no sync autoritativo e no espectador; mobile reserva faixa no topo p/ o Menu e guia pós-jogo compacto nessa faixa, sem cobrir avatar/nome/pontuação, tabuleiro nem folha; rótulo do Menu traduzido direto no DOM; frases de clube nos 10 idiomas e pins de contagem re-travados.
- **Correção final da 346 (volta do rigoroso, mesma versão)**: balão do guia pós-jogo cabendo na faixa mobile (96px, nome inline, balão mais largo — 74px/58vw cortava embaixo) e sem corte no desktop (direita 16px, balão encolhe); boneco é o `camargo-bust.svg` real (o círculo azul "C" era do harness de print); "Compartilhar resumo" inteiro na grade da folha; sem fala duplicada no fim (barra do bot × balão do guia — fica o balão); boneco do tutorial em tela extrema (`panelTop<40`) encolhe sem sobrepor o painel. Botões: clubes/perfil e varredura viável em `.btn*` (208/384 estáticos; buscar/entrar/enviar/salvar nome/bio/resgatar/trocar senha/chat em secundário 44px, fundar clube primário, 1 primário/tela), sem Tailwind âmbar/verde avulso nesses; piso global de 44px já existia no `capybara-custom.css`. Termos visíveis: Classificação de clubes/Online/Bermuda/interna/de Estudos, posição na Classificação Geral, pesquisar nick na classificação, pontuação mínima (sem "Rating Mín"), tutorial sem rating/Elo/ranking público — frases novas nos 10 idiomas; "Presença do dia" e "Galeria dos destaques" conferidos no `clubTexts` do template. Pins novos da 346 corrigidos/re-travados: `!important` volta a 21 (highlight do cartão do guia sem `!important`), classes mortas `bg-sky-600`/`bg-orange-600` fora, z-index 31→32 re-travado (Menu pós-partida) e `style.opacity` 6→5 re-travado (guia não some mais); 165/166 verdes. **Dívida herdada da 345 (não é da 346, documentada item a item)**: declarações anuladas pré-existentes — 164: `#in-game-controls button` min-height, `.rd-title-card` padding/gap e `#beta-bottom-nav button` font-size; 165: `.rd-title-card` padding e `#beta-bottom-nav button` font-size (além das pinadas `#guide-capy` transition e `#in-game-controls button` min-height); 168: `#guide-capy` transition, `#in-game-controls button` min-height e `#beta-bottom-nav button` font-size. São as únicas falhas restantes de 164/165/168.
- **Última correção da 346 (volta dos dois juízes, mesma versão)**: resign/draw com bandeira do bot de pretas não zeram mais o relógio do jogador no banco (coluna zerada é a cor de quem caiu); mostrador do bot vivo nunca 0 na vez do jogador (piso no payload independente da vez + ceil nos centésimos do `formatClock` abaixo de 1 s); restore aceita `saved_at` até 120 s no futuro (relógio do celular adiantado, idade clampada em 0; além disso recusa); balão do guia pós-jogo em tela estreita (≤380px, fonte 10,5px/teto de altura) sem cobrir a barra do oponente em 320px; classe inválida `btn-secondary/80` do Painel ADM corrigida (varredura sem outras); botão primário dos prints era defeito do harness de print (gradiente quadrado do mock), CSS real já arredonda — prints depois refeitos. Provas nos testes 346 (relógio/botões/menu pós).
- Frases novas nos 10 idiomas; cache `?v=beta346` e `CACHE_NAME` v346 juntos. Compra com dinheiro real segue desligada. Painel par: Admin Beta 347 (com a correção de login da 345 corrigida).

# Capybara Chess Beta 0.9.0-beta.345 — redesign de Missões, Títulos e Vitrine (par do painel Admin Beta 346)
- **Missões**: fim das 3 colunas estreitas — celular em 1 coluna (Do dia, Missões, Concluídas recolhida), PC com esquerda larga e Concluídas à direita. Card com ícone SVG por tipo, recompensa com moeda, pílula de dificuldade colorida, barra com gradiente/brilho/ponta luminosa, "Faltam X" a partir de 80%, borda dourada no coletável e check no resgatado. "Coletar tudo" só aparece quando há recompensa, como botão herói âmbar com o total.
- **Conquistas > Títulos**: medalha com o avatar existente de cada título e anel por escalão (bronze, prata, ouro, roxo épico, lendário em gradiente), bloqueado legível com cadeado e pips de vitórias limpas (x/3) no lugar do selo "Bloqueada", descrição em até 3 linhas sem reticências, véu dourado no conquistado e próximo título em destaque no topo. Abas com ícones SVG.
- **Conquistas > Vitrine**: prateleira de nichos sempre visível (vazio tracejado "Espaço livre", cheio com medalha, nome e raridade), contador "x de 3 fixados", estado vazio ilustrado e itens fixáveis em grade de cartas com botão Fixar âmbar / Fixado menta (desabilitado com dica quando a vitrine está cheia).
- **Correção encontrada no redesign**: selos e vitrine chegavam do servidor mas o cliente os apagava (`safeArray` só mantém objetos; selos/vitrine são textos) — títulos apareciam sempre bloqueados e a vitrine sempre vazia. Agora usam `safeStringArray`, igual amigos/bloqueados.
- Só visual (HTML/CSS/JS das três telas) + frases novas nos 10 idiomas; sem mudança de lógica, rotas ou API interna. Cache `?v=beta345` e `CACHE_NAME` v345 juntos. Compra com dinheiro real segue desligada; painel segue só local. Deploy conjunto com o Admin Beta 346 quando o Gabriel mandar.

# Capybara Chess Beta 0.9.0-beta.344 — mescla dos ciclos 1-16 sobre a Beta 343 (par do painel Admin Beta 345)
- **Front/arte dos ciclos entraram de verdade**: capas Caramelo, Junina, Sakura, Oceano, Estações, Rio, Pantanal, Café e Carnaval, 26 molduras, skins novas, 8 adesivos SVG, arte refeita, ajustes finos de tela, Estudos/Kids/ABC, i18n. A Beta 343 tinha só os IDs/preços no catálogo, sem a arte.
- **Back dos ciclos**: conta/login/logout/troca, recuperação de senha por código, Google, bloqueio/clubes, latência, correções só-no-Postgres, stickers validados, skin do adversário, preços em R$ com compra real desligada.
- **Preservado da linha 340-343**: API interna assinada do painel, nicks reservados (dono/equipe, também na recuperação), painel legado endurecido, catálogo 103 entradas/85 IDs.
- Preços Festa Junina e Sakura seguem os propostos, aguardando confirmação do Gabriel. Painel 345 só local, sem servidor.

# Capybara Chess Beta 0.9.0-beta.343 — quarta rodada: segurança do painel, catálogo final do ciclo 16 e desempenho (par do painel Admin Beta 344)
- **Catálogo final (ciclo 16 da outra frente)**: 103 entradas (49 camarcoin + 54 pentacoin) para 85 IDs únicos — capas Cachorro Caramelo (720), Oceano (540) e Quatro Estações (810) só-camarcoin; Festa Junina (450/540/630 = 5/6/7) e Sakura (810/900/990 = 9/10/11) de preço duplo, 18 duplos na razão 90:1. Preços Sakura/Junina aguardando confirmação do Gabriel; arte/front dos itens novos seguem reconciliação pendente (presente do painel entrega o ID). O "catálogo 95" da outra frente é o front dela: 85 IDs + 10 itens de missão.
- **Reserva de nick**: cadastro/display/Google não usam nick do dono nem de funcionário (esqueleto confusável, re-checado sob trava); funcionário novo não nasce com nick/display de jogador nem nome de equipe reservado (suporte/moderador/equipe/oficial/etc. entraram nos esqueletos reservados). Par antigo já existente segue abrindo o legado — decisão pendente. Sombra com nome do dono barra também o legado.
- **Segurança da API interna**: GET de presentes não escreve (status vencido derivado); admin não bane colega da equipe; segredo em motivo recusado e redigido na auditoria; falha de login de equipe auditada, cargo inválido não loga; ban com `auth_version` no teto não dá 500; `SECRET_KEY_FALLBACKS` e códigos promo de exemplo na mesma régua dos segredos.
- **Desempenho**: overview com cache curto de 12s (auth/nonce/rate-limit sempre antes; latência sempre fresca) e COUNT de jogadores sem JOIN inútil fora de online/inactive.
- **Cache**: `?v=beta343` e `CACHE_NAME` v343 sobem junto da versão.
- **Deploy conjunto obrigatório:** jogo Beta 343 (0.9.0-beta.343) e painel Admin Beta 344 sobem na mesma janela. Antes: conferir sem informar os valores que a senha do dono tem 12+ caracteres, passa na régua nova e o TOTP do dono não é trivial. Compra com dinheiro real segue desligada. Ver `ARQUITETURA.txt`.

# Capybara Chess Beta 0.9.0-beta.342 — terceira rodada: paginação, ban completo e integração (par do painel Admin Beta 343)
- **Paginação/desempenho**: jogadores/presentes/auditoria/caixa paginam no servidor (`page`/`per_page`/`has_next`), overview agrega no SQL, índices novos e saldos exatos em texto (`*_str`). Painel usa a paginação na tela.
- **Banimento**: fecha desafio `waiting` do criador e limpa a fila ranqueada; join/fila recusam criador/candidato banido; re-ban não encurta prazo vigente nem duplica linha ativa; auditoria guarda o antes completo; desbanir livre não polui a auditoria.
- **Segurança**: claim de item fora do catálogo recusado; `ban_reason` fora da lista para readonly; segredo em motivo/mensagem recusado; idempotência com payload diferente = 409; campo extra desconhecido = 400; segredo fraco repetido recusado e placeholder responde 401 genérico; legado `/admin` exige dono do ambiente ou membro ativo owner/admin da equipe (`is_admin` solto não entra); desativado derruba a sessão na hora; teto diário com teto por cargo; senha de equipe diferente do usuário/óbvia; login de equipe caixa-insensível.
- **Presentes**: claim expirado sempre 410; reenvio aceita pendente vencido não varrido; aviso quando o jogador já tem o item; caixa de notificações mostra até 100 presentes.
- **Cache**: `?v=beta342` e `CACHE_NAME` v342 sobem junto da versão.
- **Deploy conjunto obrigatório:** jogo Beta 342 (0.9.0-beta.342) e painel Admin Beta 343 sobem na mesma janela. Antes: conferir `ADMIN_OWNER_PASSWORD` com 12+ caracteres no painel. Compra com dinheiro real segue desligada. Ver `ARQUITETURA.txt`.

# Capybara Chess Beta 0.9.0-beta.341 — ciclos 1-3: painel, legado, PostgreSQL, catálogo brasileiro e contrato (par do painel Admin Beta 342)
- **Ciclo 1 — segurança**: API interna com concorrência/fuzz (corpo grande/aninhado e texto inválido recusados sem 500, login de equipe sem segurar trava de escrita, anti-replay de 2FA sob concorrência); painel legado `/admin` revisado (cargo/desativação da equipe mandam também nele, login recente exigido, visão geral corrigida, auditoria na escrita de bugs, limite de requisições); compatibilidade PostgreSQL/Neon do que admin/painel tocam (sequências, savepoints e rowcount); backend e interface do painel endurecidos (sem truncamento de nick/id, acessibilidade/mobile/estados).
- **Ciclo 2 — catálogo e infra**: catálogo de presentes com **88 entradas (40 camarcoin + 48 pentacoin) para 76 IDs únicos**; os 12 IDs da **coleção brasileira** (Rio, Pantanal, Café & Madeira, Carnaval) têm preço duplo nas duas moedas e só o dono envia como presente. Docs/config dos dois lados, sessão/remember separados no deploy, CI auditando o lock e propostas PostgreSQL aplicadas (tabelas admin nas sequências, ordem determinística e tetos do PostgreSQL).
- **Ciclo 3 — contrato**: sucesso da API interna é só o status esperado + `ok: true` — criar presente responde **201**, demais ações/consultas 200, e resposta fora do contrato vira erro no painel, nunca sucesso falso. Sessão de funcionário vinculada à **`cred_version`** do login dentro da assinatura: reset de senha/2FA derruba a sessão antiga na primeira chamada. UI dos itens duplos filtrada por cargo e revisão cruzada painel × jogo.
- **Deploy conjunto obrigatório:** jogo Beta 341 (0.9.0-beta.341) e painel Admin Beta 342 sobem na mesma janela; versão antiga de um lado não conversa com a nova do outro. Ver `ARQUITETURA.txt`.

# Beta 340 (0.9.0-beta.340) — API interna assinada (par do painel Beta 341)
- Chamadas do painel ao jogo agora são assinadas (HMAC-SHA256, validade de 60s, nonce anti-replay): o segredo não viaja mais na requisição e chamada sem operador/cargo válidos é recusada (nunca vira dono por padrão). Cargo de funcionário vale o banco; dono é só `ADMIN_OWNER_USER`.
- Limites diários de funcionário valem para camarcoins, pentacoins e itens; cancelar presente não devolve cota; reenvio conta contra o teto do dia sem contar o mesmo presente duas vezes; admin só cancela presente dentro do limite dele.
- 2FA de funcionário com anti-replay, validação estrita de tipos (ex.: `is_active: "false"` recusado), duração de ban só 24/72/168/720h ou permanente, senha de equipe mínima de 10, idempotência com trava em reenviar/cancelar/equipe, limite de requisições por operador, auditoria com IP do operador e ban temporário vencido não aparece mais como banido.
- **Deploy conjunto obrigatório:** jogo Beta 340 e painel Beta 341 sobem na mesma janela; versão antiga de um lado não conversa com a nova do outro. Ver `ARQUITETURA.txt`.

# Beta 339 (0.9.0-beta.339) — Tela limpa
- Removidos da tela do jogador: versão e "sessão salva", botão/aviso de Google não configurado, toast "Servidor online", "Tier x/16", "(7/24h)" no botão Abortar.
- Filtro de Elo do matchmaking offline agora recolhido.
- Cards dos bots não ficam mais cortados; Estudos traduzidos (en/es); campo de senha sem texto cortado.

# Beta 338 (0.9.0-beta.338) — Correções do painel
- Importações/variável que faltavam: notificações (500), login de funcionário (500) e Google com conta banida.
- 2FA obrigatório para a equipe, conferido no jogo; o segredo não volta mais no login.
- Desativar/rebaixar funcionário vale na hora; limite diário de Camarcoins aplicado.
- capybara-admin: bloqueio de tentativas de senha, 2FA do Dono obrigatório, cookie seguro em HTTPS.

# Beta 337 (0.9.0-beta.337) — Diplomas em pergaminho + resgatar/fixar

- Base: ZIP da Beta 336 enviado pelo Gabriel (API `capybara-admin`/`/admin-api` preservada integralmente; nada da Beta 333/HQ mesclado).
- **Diplomas em pergaminho** (print de 14/12): cards grandes com rolos no topo/base e gradiente por raridade — comum creme/dourado claro, raro azul claro, épico roxo/rosa, lendário dourado forte com coroa + selo de cera vermelha em SVG; ícone de documento distinto por raridade; título à esquerda, raridade em maiúsculas no canto superior direito, descrição, progresso/recompensa no canto inferior direito; bloqueado em pergaminho cinzento legível com progresso. Botões Resgatar/Fixar legíveis (corrige o amarelo-pálido do print), mínimo 44px. CSS em `static/capybara-beta.css` (`.diploma-scroll`), sem filtro/animação pesada. Sem aba Pentacoin separada.
- **Resgatar/fixar**: trava anti-clique-duplo no cliente que sempre reseta (inclusive vitrine cheia e erro de rede), motivo do servidor na tela (incompleto × já resgatado separados, teto real da vitrine 3/4), falha de rede com mensagem própria, load de conquistas com trava/cache/loading/erro com "Tentar de novo", render só da sub-aba ativa e sem `grayscale` no card de selo (lentidão da aba). Servidor já era transacional/idempotente na 336 e foi provado: claim concorrente credita 1x.
- **Login**: import `resolve_user_ban_status` que faltava na 336 em `blueprints/auth.py` e `xadrez.py` (login quebrava com `NameError`; a trava de banido era engolida pelo `except`).
- Regressão: `tests/test_beta337.py`.

# Beta 336 (0.9.0-beta.336)
- **API Interna de Administração (`/admin-api/...`) para o projeto separado `capybara-admin`**:
  - Autenticação dedicada via `X-Admin-Api-Key` (`ADMIN_API_SECRET`), controle de cargos (`owner`, `admin`, `support`, `readonly`), idempotência (`X-Idempotency-Key` na tabela `admin_idempotency`) e auditoria completa (`admin_audit_log`).
  - Banimento temporário ou permanente: revoga sessões (`auth_sessions` + `auth_version`), encerra partidas ativas dando vitória por abandono ao adversário (`termination_reason = 'ban'`), desbane automaticamente ao expirar (`resolve_user_ban_status`), e exibe aviso na tela com motivo, prazo e orientação de recurso por e-mail.
  - Sistema de presentes (`player_gifts`): envio de Camarcoins, Pentacoins ou itens de catálogo com validade padrão de 30 dias, resgate único transacional na caixa de notificações (`/player-gifts/<id>/claim`), cancelamento e reenvio de presentes expirados (`/admin-api/gifts/<id>/resend`).
  - Limites de menor privilégio por cargo: Suporte até 500 Camarcoins (sem Pentacoins/itens), Admin até 5.000 Camarcoins / 50 Pentacoins e banimentos temporários, Dono com acesso total e gestão da equipe (`/admin-api/team`).
  - `.github/CODEOWNERS` configurado para separação de áreas (front-end, back-end, banco de dados, administração).

# Capybara Chess Beta 0.9.0-beta.335 — Integracao com Portal Administrativo Separado (Banimento & Presentes)

- Adicionadas colunas `is_banned` e `ban_reason` em `users` e tabela `admin_audit_log` em `core/db.py`.
- `blueprints/auth.py` bloqueia login de contas suspensas (`is_banned == 1`).
- `blueprints/social.py` e `templates/index.html/index.html` agora aceitam presentes administrativos de Camarcoins (`__camarcoins__`), Pentacoins (`__pentacoins__`) e itens premium (`PENTACOIN_ITEMS`) na tabela `gift_requests`.

# Capybara Chess Beta 0.9.0-beta.334 — Painel Administrativo & Telemetria em Tempo Real (/admin)

- **Painel separado (`/admin`)**: novo blueprint `blueprints/admin.py`, template `templates/index.html/admin.html`, `static/admin.css` e `static/admin.js`, protegido exclusivamente por `is_user_admin` (401/403 para contas comuns).
- **Usuários ativos e inativos em tempo real**: KPIs de online agora (90s), 15m, 24h, 7d, 30d, tabela filtrável/ordenável com duração exata de inatividade (`Online agora`, `12m`, `3h 20m`, `6d 2h`, `Nunca acessou`), auto-refresh configurável (`5s/15s/30s/Pausado`) com pausa em aba oculta.
- **Partidas, Financeiro, Bugs & Saúde**: partidas ao vivo, fila ranqueada, série diária 14d e distribuição de rating em SVG; economia completa (Camarcoins, Pentacoins, emissões por partidas/missões/promos/grants, presentes, maiores carteiras e itens mais comprados); tabela `bug_reports` + formulário `POST /bug-reports` em Suporte & Conta + triagem administrativa + denúncias de chat + latência do banco, burst metrics (429/5xx/OAuth) e `security_events`.
- **Regressão**: `tests/test_beta334_admin.py`.

# Capybara Chess Beta 0.9.0-beta.333 — Empacotamento de versao limpa para deploy

- Incremento de versao (`0.9.0-beta.333`, `shell-v333`, `?v=beta333`) sobre a base da Beta 332 (relogio Bullet/premove/animacao, arrasto com mouse, diplomas SQL e vitrine) para novo deploy limpo.

# Capybara Chess Beta 0.9.0-beta.332 — Relogio Bullet/premove/animacao, arrasto com mouse, diplomas SQL e vitrine

- **Relogio Bullet / Premove / Animacao / < 1 min**: `setClocks()` e `advanceClocks()` agora seguram a contagem do relogio do jogador durante a animacao da peca do adversario (`275ms`), ancorando `turnStartedAt` e `clockAnchorAt` somente quando a animacao termina. `executePremove()` envia `is_premove: true` e `client_elapsed_ms: 0` sem descontar tempo no cliente; no servidor (`blueprints/game.py`), `apply_lag_compensation()` cobre animacao (`anim_delay_ms <= 350ms`) e premove instantaneo (ate `1.20s` de poll/rede/animacao), mantendo a janela anti-forja de `2.0s`. CSS/UI exibem centesimos/milesimos via `.show-ms` sempre que o relogio cai abaixo de 60s (antes oculto entre 59s e 20s), com tick fluido de `33ms` e poll PvP em Bullet (`<= 120s`) a `400ms`.
- **Arrastar peca com o mouse**: `bindClickToMove()` bloqueia `dragstart` nativo do navegador, inicia o arrasto em `6px` com `willChange: 'transform'`, e evita o snap-back visual para a casa de origem quando o lance solto e valido (`viaDrag: true`).
- **Diplomas & Vitrine (`core/diplomas.py`, `blueprints/user.py`, `core/db.py`)**: `diploma_metrics()` passou a agregar `study_solved` diretamente no SQL (`GROUP BY`), reduzindo de 3.000+ linhas transferidas para ~20 linhas agrupadas (medido em SQLite: 3.071 linhas em `4.46ms`); adicionado indice de expressao `study_solved_user_theme_cast_idx` e `ON CONFLICT (username, diploma_key) DO NOTHING` em `claim_diploma` para idempotencia.
- **Regressao**: adicionados `tests/beta332_clock_drag_ui_test.js` e `tests/test_beta332_audit.py`.

# Capybara Chess Beta 0.9.0-beta.331 — Voltar ao Menu fixo no pos-jogo, correcoes e latencia

- Separa os botoes secundarios de `#post-game-controls` em `#post-game-actions-scroll` para que `#btn-return-menu` nunca saia da tela no celular.
- Cache imediato (stale-while-revalidate) e renderizacao em lote no ranking Bermuda/Online; polling de notificacoes a cada 12s + sincronizacao imediata ao voltar ao app.
- Compressao gzip no Flask, indices `CAST(... AS TEXT)` no banco, `IDLE_CHECK_SECONDS = 120` no pool Postgres e cache de leitura em `/classic/ranking`.

# Capybara Chess Beta 0.9.0-beta.330 — latencia: identidade do oponente do /game/active na propria SELECT de partidas

Rodada agendada pos-Beta 329 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /game/active (retomar partida apos recarregar a pagina) lia as
partidas ativas e ainda uma SELECT separada de identidades dos
oponentes (player_identities da Beta 294, na mesma conexao desde a
Beta 311) — 3 SQL por chamada com a sessao, cada um um round-trip
Render<->Neon em producao.

1. **Subconsultas escalares na SELECT (padrao das Betas 322/329)**:
   nome, capa e moldura atuais do oponente vem na propria SELECT
   de partidas como `(SELECT display_name FROM users WHERE
   CAST(username AS TEXT) = CAST(CASE WHEN CAST(games.white_user
   AS TEXT) = ? THEN games.black_user ELSE games.white_user END
   AS TEXT) LIMIT 1)` (e analogas p/ active_banner/active_frame).
   O LIMIT 1 evita erro de linha multipla no PostgreSQL com gemea
   legada e nao duplica linha de partida (diferente de JOIN).
   Medido local (sonda probe330, 329 vs 330): 3 -> 2 SQL por
   chamada; payload identico campo a campo. O
   `player_identities` saiu tambem do import do game.py (o
   /game/active era o ultimo uso no arquivo; o lint de imports
   mortos da Beta 133 volta a zerar).
2. **Fallback identico**: sem linha em users (conta apagada/bot) a
   subconsulta devolve NULL e o payload usa o username/sem
   capa/sem moldura, igual ao fallback do player_identities de
   antes; display_name vazio tambem cai p/ o username.
3. **O que NAO mudou de proposito**: ordem das partidas
   (updated_at/created_at DESC, LIMIT 3), sua vez pelo FEN,
   clamps de tempo e o calculo de opponent intocados. O chat da
   partida fundido (Beta 329), o /friends (Beta 328), o /state
   (Beta 327) e o botao Voltar ao Menu (Beta 321) intocados. Kids
   intocado; sem texto, endpoint ou i18n novo.

# Capybara Chess Beta 0.9.0-beta.329 — latencia: nome do remetente do chat da partida na propria SELECT de mensagens

Rodada agendada pos-Beta 328 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /game/<id>/chat (poll de 6 s em toda partida PvP) lia a
partida (participante), a pagina de mensagens e ainda uma SELECT
separada de identidades dos remetentes — 4 SQL por chamada com a
sessao, cada um um round-trip Render<->Neon em producao.

1. **Subconsulta escalar na SELECT (padrao da Beta 322)**: o
   display_name atual do remetente vem na propria SELECT de
   mensagens como `(SELECT display_name FROM users WHERE
   CAST(username AS TEXT) = CAST(game_chat.sender AS TEXT)
   LIMIT 1) AS sender_name`. O LIMIT 1 evita erro de linha
   multipla no PostgreSQL com gemea legada e nao duplica linha
   de mensagem (diferente de JOIN). Medido local (sonda probe329,
   328 vs 329): 4 -> 3 SQL por chamada; payload identico (a
   unica diferenca entre as sondas foi o created_at do relogio).
2. **Fallback identico**: sem linha em users (conta apagada) a
   subconsulta devolve NULL e o payload usa o username, igual
   ao fallback do player_identities de antes; display_name
   vazio tambem cai p/ o username, como antes.
3. **O que NAO mudou de proposito**: checagem de participante
   (404/400/403), filtros de bloqueio/mute no SQL, busca de
   101 p/ has_more, pagina de 100 e next_after, saneamento de
   caracteres do texto e o POST do chat intocados. O /friends
   fundido (Beta 328), o /state (Beta 327) e o botao Voltar ao
   Menu (Beta 321) intocados. Kids intocado; sem texto,
   endpoint ou i18n novo.

# Capybara Chess Beta 0.9.0-beta.328 — latencia: /friends com amigos e pedidos recebidos fundidos numa SELECT so

Rodada agendada pos-Beta 327 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /friends lia a lista de amigos confirmados (com detalhes) e
os pedidos recebidos pendentes em 2 SELECTs sequenciais na mesma
conexao — 3 SQL por chamada com a sessao (4 com o opt-in de
avatar_hashes da Beta 306), cada um um round-trip Render<->Neon
em producao.

1. **Fusao com UNION ALL (padrao das Betas 310/311)**: os dois
   ramos vem numa SELECT so; cada ramo mantem o proprio ORDER BY
   e LIMIT dentro da subconsulta (amigos: DISTINCT + nome NOCASE,
   LIMIT 500; pendentes: created_at DESC, sender DESC, LIMIT 50)
   e o ROW_NUMBER() OVER grava a posicao de cada ramo nas mesmas
   chaves de ordenacao. O ORDER BY externo (kind, seq) devolve
   as duas listas na ordem original, e as colunas que so um ramo
   usa voltam NULL no outro (payload ignora as do ramo alheio).
   Medido local (sonda probe328, 327 vs 328): 3 -> 2 SQL por
   chamada nos cenarios principal, vazio e so-pendentes; 4 -> 3
   com o opt-in de avatar_hashes. Payloads identicos campo a
   campo nos 4 cenarios sondados (inclui duplicado reciproco,
   remetente/amigo apagados, pendente velho fora da TTL de 30
   dias e futuro fora da tolerancia).
2. **Snapshot unico**: amigos e pendentes agora vem da mesma
   leitura — antes eram 2 statements e um pedido aceito entre
   eles podia aparecer nas duas listas por um instante; nada
   muda no uso normal.
3. **O que NAO mudou de proposito**: avatar fase 1/2 (Beta 306),
   lista+detalhes numa SELECT (Beta 314), presenca online e
   invisivel (Betas 124/149), TTL dos pedidos (Beta 121), poll
   do /state (Beta 327), fila ranqueada (Beta 326) e o botao
   Voltar ao Menu (Beta 321) intocados. Kids intocado; sem
   texto, endpoint ou i18n novo.

# Capybara Chess Beta 0.9.0-beta.327 — latencia: rating do cabecalho do /state reusado da leitura dos dois lados

Rodada agendada pos-Beta 326 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /game/<id>/state (poll de 800 ms, o mais quente do jogo) lia
as contas dos dois lados para nome/capa e o describe_ratings
RE-lia o rating do ator (+ do adversario no PvP online, + o perfil
e o perfil do adversario no Bermuda) em SELECTs separados.

1. **Linhas reusadas na 1a chamada**: a SELECT de identidade dos
   dois lados ja traz rating/calib2_games (sem SQL novo) e os
   perfis Bermuda dos dois vem num IN unico; contra bot, a leitura
   do humano (antes player_identities) ja traz rating/calib2_games
   na mesma SELECT. A 1a chamada do describe_ratings reusa essas
   linhas via parametros opcionais pre_* (sentinela
   RATING_PRE_NOT_READ = legado de sempre; None explicito = linha
   confirmadamente inexistente). Medido local (sonda probe327,
   326 vs 327): PvP online quente 6 -> 4 SQL por poll, PvP Bermuda
   7 -> 5, bot online 4 -> 3, bot Bermuda 5 -> 4, adversario sem
   conta 5 -> 3; espectador (4) e anonimo (1) inalterados.
   Payloads identicos campo a campo nos 10 cenarios sondados.
2. **Gates de borda**: o reuso so vale com exatamente 0/1 linha por
   conta (gemeo BLOB de perfil volta aos SELECTs legados — provado
   em teste; gemeo de username nem existe, o indice unico de
   lower(username) recusa) e, contra bot, so quando o humano lido e
   o ator. As duas chamadas pos-liquidacao do /state (retry de
   liquidacao incompleta e encerramento neste poll) seguem SEM os
   parametros, relendo o rating novo como sempre.
3. **O que NAO mudou de proposito**: resgate do bot, relogio,
   liquidacoes, avatar fase 1/2 (Beta 307), auto-abort (Beta 315),
   fila ranqueada (Beta 326), ranking online (Beta 325), clubes
   (Betas 323/324), ranking Bermuda (Beta 322) e o botao Voltar ao
   Menu (Beta 321) intocados. Kids intocado; sem texto, endpoint
   ou i18n novo.

# Capybara Chess Beta 0.9.0-beta.326 — latencia: fila ranqueada com COUNT e status do jogo fundidos na SELECT da vaga

Rodada agendada pos-Beta 325 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /matchmaking/ranked/status (poll de ~2 s de quem espera na
fila ranqueada) fazia, depois da SELECT da propria vaga, +1 SQL no
ramo waiting (COUNT de quem espera no mesmo ritmo) e +1 SQL no
ramo matched (SELECT do status do jogo pareado).

1. **Subqueries na SELECT da vaga**: waiting_same_tc (COUNT dos
   waiting do mesmo ritmo, mesmo CAST de antes) e game_status
   (status do jogo pareado) vem na propria leitura da vaga, no
   mesmo snapshot. O gate _cast_fiel so usa o valor fundido quando
   CAST(x AS TEXT) == _as_text(x) por construcao (texto, NULL ou
   BLOB utf-8 valido); BLOB invalido e numeros rodam o SELECT/COUNT
   legado verbatim. Medido local (sonda probe326, 325 vs 326):
   waiting 9-10 -> 8-9 SQL e matched 7-8 -> 6-7 SQL por poll;
   idle e anonimo inalterados; tc BLOB invalido segue no COUNT
   legado (8 -> 8); payloads identicos campo a campo nos 12
   cenarios sondados, vaga apagada nos ramos finalizado/inexistente
   inclusive.
2. **O que NAO mudou de proposito**: pareamento/rematch, heartbeat
   throttled (Beta 136), presenca, fila e o DELETE da propria vaga
   no matched sem jogo ativo (Beta 129); ranking online (Beta 325),
   clubes (Betas 323/324), ranking Bermuda (Beta 322) e o botao
   Voltar ao Menu (Beta 321) intocados. Kids intocado; sem texto,
   endpoint ou i18n novo.

# Capybara Chess Beta 0.9.0-beta.325 — latencia: meu rank do /ranking/online fundido numa SELECT

Rodada agendada pos-Beta 324 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /ranking/online (poll de 15 s), para usuario logado fora do
top 100, fazia a SELECT do ranking + um SELECT do proprio
id/rating + um COUNT de quantos estao a frente.

1. **SELECT fundida do meu rank**: id, rating e a contagem de
   quantos estao a frente vem numa SELECT so — contagem como
   subconsulta escalar correlata na propria leitura (mesmo CAST
   de antes, mesmo desempate por id da Beta 95, LIMIT 1). Se o
   rating gravado for texto corrompido e o saneado (_safe_int,
   Beta 86) divergir do CAST, cai no COUNT legado com o valor
   saneado: payload identico em todos os casos. Medido local
   (sonda probe325, 324 vs 325): logado fora do top 100 4 -> 3 SQL
   (blitz/rapid/bullet, rating inteiro ou texto numerico); rating
   NULL 3 -> 3 (a SELECT fundida substitui a separada); 'zzz' e
   '1_000' 4 -> 4 (fallback legado); anonimo, topo e vazio
   inalterados; payloads identicos campo a campo nos 18 cenarios
   sondados (a menos do flag online, de presenca, nao tocado).
2. **O que NAO mudou de proposito**: ordem do ranking, total de
   jogadores (Beta 316), selo/presenca/avatar (Betas 305/306),
   clubes (Betas 323/324), ranking Bermuda (Beta 322) e o botao
   Voltar ao Menu da Beta 321 (tests/test_beta321.py PASS). Sem
   endpoint, texto ou i18n novo; Kids intocado.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco do ranking_online em social.py alem do bump;
   borda/corrompido provados em teste — NULL sem rank, 'zzz' e
   '1_000' pelo saneado no fallback, gigante satura no CAST e cai
   no topo, texto '725' fundido; corrida/transacao: leitura unica
   na mesma conexao, nenhuma escrita nova; permissoes/seguranca/
   PG: username so da sessao, valores so via placeholder (1x ?),
   traducao PostgreSQL conferida via translate_sql; regressao:
   suite completa (numeros na entrega), Node 8/8).

Testes: tests/test_beta325.py. Listas inalteradas:
MELHORIAS_500 482/18, MELHORIAS_300 255/45. Pendente: subir so a
325 (inclui 324, 323, 322 e 321) e testar em aparelho real.

# Capybara Chess Beta 0.9.0-beta.324 — latencia: rating do recomendado do /clubs/list fundido via subquery escalar

Rodada agendada pos-Beta 323 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /clubs/list?sort=recommended fazia, antes da SELECT de clubes,
um SELECT separado do rating do usuario em users so p/ ordenar por
ABS(min_rating - meu_rating).

1. **Subquery escalar fundida na ORDER BY**: o rating vem de
   (SELECT CASE WHEN ... END FROM users WHERE CAST(username AS
   TEXT) = CAST(? AS TEXT) LIMIT 1) na propria ordenacao, com o
   mesmo CAST/COALESCE de antes e o teto de magnitude do _safe_int
   refeito no SQL (>10^15 volta ao fallback 400). Sem linha de
   usuario (corrida apos o guard de sessao), a subquery vem NULL e
   os dois primeiros termos viram constantes, caindo na ordenacao
   padrao de antes. Os 3 ? da subquery vem depois dos ? do WHERE
   na ordem posicional. Medido local (sonda probe324, 323 vs 324):
   recommended 4 -> 3 SQL em todas as variantes de rating (900,
   texto podre, NULL, gigante, texto numerico), mesma conexao
   (snapshot unico); payloads identicos campo a campo, ordem
   incluida.
2. **O que NAO mudou de proposito**: ordenacao relativa, LIMIT,
   busca com escape de LIKE, cartao de visita de clube nao-publico
   (Beta 134), membership via EXISTS da Beta 323, identidades de
   lider em lote (Beta 294) e o botao Voltar ao Menu da Beta 321
   (tests/test_beta321.py PASS). Sem endpoint, texto ou i18n novo;
   Kids intocado.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco do clubs_list em social.py alem do bump;
   borda/corrompido provados em teste — rating 'zzz' CAST 0, NULL
   400, gigante volta a 400 pelo teto, texto '725' CAST 725, gemea
   BLOB de username em club_members mantem membership; corrida/
   transacao: leitura unica, nenhuma escrita nova; permissoes/
   seguranca/PG: username so da sessao, valores so via placeholder
   (6x ?), traducao PostgreSQL conferida via translate_sql;
   regressao: suite completa (numeros na entrega), Node 8/8).

Testes: tests/test_beta324.py. Listas inalteradas:
MELHORIAS_500 482/18, MELHORIAS_300 255/45. Pendente: subir so a
324 (inclui 323, 322 e 321) e testar em aparelho real.

# Capybara Chess Beta 0.9.0-beta.323 — latencia: "sou membro?" do /clubs/list fundido via EXISTS

Rodada agendada pos-Beta 322 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /clubs/list logado fazia, apos a SELECT de clubes, um SELECT
separado de club_members p/ montar o conjunto de clubes do usuario
(usado no cartao oculto de clube privado e no is_member).

1. **EXISTS fundido na SELECT principal**: a coluna is_mine
   (EXISTS correlacionado com o mesmo predicado CAST de username
   de antes; anonimo sem username usa literal 0, sem placeholder)
   substitui a leitura separada. O ? do EXISTS vem antes dos
   placeholders do WHERE na ordem posicional — params montados
   nessa ordem. Medido local (sonda 322 vs 323): quente 4 -> 3
   SQL, recommended 5 -> 4 SQL, mesma conexao (snapshot unico);
   payloads identicos campo a campo (membro, lider, nao-membro
   com privado oculto, busca q, ranking, recommended, anonimo 401).
2. **O que NAO mudou de proposito**: ordenacao e LIMIT da lista,
   busca com escape de LIKE, cartao de visita de clube nao-publico
   (Beta 134), identidades de lider em lote (Beta 294) e o botao
   Voltar ao Menu da Beta 321 (tests/test_beta321.py PASS).
   Sem endpoint, texto ou i18n novo; Kids intocado.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco do clubs_list em social.py alem do bump;
   borda/corrompido provados em teste — gemea BLOB de username em
   club_members mantem membership via CAST, privado oculto p/
   nao-membro e completo p/ lider; corrida/transacao: leitura
   unica, nenhuma escrita nova; permissoes/seguranca/PG: username
   so da sessao, predicado CAST identico, traducao PostgreSQL
   conferida via translate_sql; regressao: suite completa
   502 verdes / 21 pre-existentes (frontend, identicos aos da
   322) / 0 novas, Node 8/8).

Testes: tests/test_beta323.py (19 checks). Listas inalteradas:
MELHORIAS_500 482/18, MELHORIAS_300 255/45. Pendente: subir so a
323 (inclui 322 e 321) e testar em aparelho real.

# Capybara Chess Beta 0.9.0-beta.322 — latencia: rating+identidade do ranking Bermuda fundidos

Rodada agendada pos-Beta 321 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o ranking
Bermuda (GET /classic/ranking, poll de 15 s) lia o rating do perfil
em classic_profiles e a identidade propria em users em 2 SELECTs
separados, em 2 conexoes get_db() distintas.

1. **Rating + identidade em 1 UNION ALL rotulado**: ramo 'rating'
   (SELECT rating FROM classic_profiles com os mesmos CAST de
   username/mode, LIMIT 1) UNION ALL ramo 'me' (display_name/
   active_banner/active_frame de users com o mesmo CAST, LIMIT 1).
   O LIMIT por ramo devolve no maximo a linha que o fetchone antigo
   pegava; sem linha no ramo, valem os mesmos padroes (rating 400,
   nome vazio -> username). O rating volta como TEXTO p/ o _safe_int
   aplicar a mesma regra ao valor cru (texto podre/real -> padrao).
   Medido local (sonda 321 vs 322): quente 10 -> 9 SQL e 5 -> 4
   conexoes no trace; frio 41 -> 40 SQL; payloads identicos campo a
   campo (blitz, rapid/en, modo invalido, rating 'abc' -> 400,
   rating texto '725' -> 725).
2. **Uma conexao so**: bots e jogadores entram na mesma leitura
   (snapshot unico da requisicao, mais consistente que as duas
   conexoes de antes). Nenhuma escrita nova.
3. **O que NAO mudou de proposito**: ensure/simulate do Bermuda,
   dedup de bots gemeos (Beta 133), jogadores com MAX/agrupamento
   (Betas 124/131/294), rank/rating do payload e o endpoint
   /classic/matchmake (que le o rating do perfil do seu jeito, fora
   de poll). Botao Voltar ao Menu da Beta 321 intocado (sem CSS/JS
   de partida nesta rodada). Sem endpoint, texto ou i18n novo.
4. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco do classic_ranking em user.py alem do bump;
   borda/corrompido provados em teste — rating texto podre/texto
   numerico, gemea BLOB do perfil sem erro, ramos ausentes, anonimo
   401, modo invalido; corrida/transacao: snapshot unico, nenhuma
   escrita nova; permissoes/seguranca/PG: 3 placeholders via ?,
   traducao PostgreSQL conferida via translate_sql, LIMIT 1 por
   ramo evita linha multipla em subconsulta; regressao: suite
   completa + Node).

Testes: tests/test_beta322.py (21 checks). Listas inalteradas:
MELHORIAS_500 482/18, MELHORIAS_300 255/45. Pendente: prova em
producao/aparelho real (subir so a 322, que inclui a 321).

# Capybara Chess Beta 0.9.0-beta.321 — Voltar ao Menu garantido no fim da partida (todos os modos/fins)

Prioridade maxima do Gabriel (9a cobranca, 2026-12-14 09:52): o botao
Voltar ao Menu nao aparecia quando a partida terminava. A Beta 321
inclui a 320 (latencia do detalhe do clube, check-ins fundidos) e
corrige a visibilidade do botao em todos os caminhos de fim, sem
mudar regra, visual ou comportamento de quem ja funciona.

Causa raiz (reproduzida e medida antes da correcao, Chromium
360x740/768/1280 + jsdom com o JS real): o botao dependia de tres
condicoes frageis ao mesmo tempo. (1) No PC, o sticky do botao so
valia dentro da caixa da folha pos-partida (~280px), mas o painel
rola ~600px com a notacao longa: ao rolar, o botao sumia (medido:
topo relativo -321 no fim da rolagem). (2) No tempo esgotado, a
barra de saida (#timeout-back-bar) era em fluxo no painel -- no
celular fica abaixo da dobra enquanto a barra em jogo e escondida:
jogador sem botao de saida visivel. (3) Em modo foco, a saida
dependia so de CapybaraBeta.exitFocus() do script externo; se ele
falhasse ou viesse velho do cache, a classe beta-focus ficava e o
painel inteiro (com o botao) seguia display:none (provado em
jsdom na 320: beta-focus preso apos o fim; na 321, removido).

1. **PC (>=1024px): a folha pos-partida inteira gruda no topo do
   painel** (`position:sticky` na folha) e o wrapper interno passa
   a ter altura do conteudo (`flex:none`), para a faixa do sticky
   ser o painel inteiro. Medido depois: botao grudado (topo
   relativo 17) do inicio ao fim da rolagem (765px), antes -321.
2. **Celular/tablet (<=1023px): a barra do timeout vira fixa na
   base** (`#timeout-back-bar:not(.hidden)`, mesmo lugar/z das
   barras de partida) so enquanto visivel; no PC segue em fluxo e
   o JS rola o painel ate ela. Medido: barra fixa, botao visivel
   e clicavel a 360x740 e 768x1024.
3. **Folha visivel por regra propria**: `#post-game-controls:not(.hidden){display:flex}`
   — nao depende mais da classe .flex do Tailwind gerado (cache
   velho podia ter o .hidden sem o .flex).
4. **JS do fim de partida**: remove `beta-focus` direto (alem do
   exitFocus) e rola o Voltar ao Menu para a tela
   (`scrollIntoView` nearest, guardado em try/catch); o timeout
   rola o painel ate a barra no PC. Provado em jsdom com o JS
   real: foco ligado, CapybaraBeta ausente e timeout terminam com
   painel/botoes visiveis, sem excecao.
5. **Nada mais mudou**: mesmo botao (primeiro da folha, grande,
   backToLobby), mesmas regras de fim (mate/desistir/empate/
   tempo/aborto, bot/online/Bermuda), Kids intocado, offline
   preservado, nenhum texto novo (sem traducao nova). Pino da
   Beta 294 re-travado com o motivo (tests/test_beta294_identity.py).

Testes: tests/test_beta321.py (21 checks: versao, botao primeiro,
regras CSS/JS novas, /health, home e fim real por desistir via
API) + prova de tela Chromium/jsdom descrita acima. Suite
completa e Node 8/8: numeros na secao Beta 321 do REQUISITOS.md.
Listas inalteradas: MELHORIAS_500 482/18, MELHORIAS_300 255/45.
Pendente: teste do Gabriel em aparelho real (a prova local e
replica fiel do HTML/CSS/JS, nao o aparelho dele).

# Capybara Chess Beta 0.9.0-beta.320 — latencia: check-ins da semana fundidos na leitura do detalhe do clube

Rodada agendada pos-Beta 319 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o detalhe
do clube (GET /clubs/<id>) fazia a SELECT fundida da Beta 318
(total + semana de club_messages) e, logo depois, um COUNT separado
em club_events (check-ins da semana) — 2 leituras sequenciais na
mesma requisicao, na mesma janela _club_week_bounds.

1. **Check-ins fundidos via UNION ALL rotulado**:
   SELECT 'msg' AS k, COUNT(*) AS total_n, COALESCE(SUM(CASE...), 0)
   AS week_n, 0 AS checkins_n FROM club_messages WHERE club_id = ?
   UNION ALL SELECT 'chk', 0, 0, COUNT(*) FROM club_events
   WHERE club_id = ? AND CAST(kind AS TEXT) = 'checkin'
   AND CAST(created_at AS TEXT) >= ? AND < ?, na mesma conexao.
   Cada ramo e um agregado sem GROUP BY: devolve exatamente 1 linha
   mesmo no clube vazio (COUNT/SUM = 0, igual aos antigos).
   Medido local (sonda 319 vs 320, probe320.py): membro quente
   36 -> 35 SQL no trace; visitante 22 -> 21; clube vazio 35 -> 34;
   payloads identicos campo a campo.
2. **O que NAO mudou de proposito**: predicados CAST, janela semanal
   (seg-dom UTC), missao checkins/messages, relatorio semanal,
   conquista chat50 e todos os campos do payload (inclusive o
   zeramento do visitante da Beta 138). Sem endpoint, texto ou
   i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco das contagens em social.py; borda/corrompido
   provados em teste — velho/outro-kind fora, clube vazio 0/0,
   chat50 intacto, anonimo 401; corrida/transacao: snapshot unico
   na mesma conexao, nenhuma escrita nova; permissoes/seguranca/PG:
   sem endpoint/texto novo, 6 placeholders via ?, traducao
   PostgreSQL conferida; regressao: suite completa + Node).

# Capybara Chess Beta 0.9.0-beta.319 — latencia: contagens de presentes pendentes fundidas numa SELECT

Rodada agendada pos-Beta 318 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o envio de
presente (POST /gifts) fazia 2 COUNTs sequenciais em gift_requests
— pendentes do remetente (teto 20) e pendentes do destinatario
(teto 50) — na mesma janela _gift_window (7 dias), a cada envio.

1. **Duas contagens fundidas numa SELECT so**:
   COALESCE(SUM(CASE WHEN CAST(sender AS TEXT) = CAST(? AS TEXT)
   THEN 1 ELSE 0 END), 0) AS sender_n +
   COALESCE(SUM(CASE WHEN CAST(recipient AS TEXT) = CAST(? AS TEXT)
   THEN 1 ELSE 0 END), 0) AS recipient_n sobre
   (sender = ? OR recipient = ?) AND _gift_window, na mesma
   transacao escopada e trava do par de sempre. A linha X->Y conta
   nos dois lados como nos COUNTs antigos; sem nenhuma linha na
   janela, o COALESCE devolve 0 (o COUNT antigo tambem).
   Medido local (sonda 318 vs 319, probe319.py): envio ok
   14 -> 13 SQL no trace; teto do remetente 10 -> 9; teto do
   destinatario 10 -> 9; payloads identicos campo a campo.
2. **O que NAO mudou de proposito**: tetos (20 remetente / 50
   destinatario), janela de 7 dias, duplicado pendente 409,
   nao-amigo 403, saldo/taxa/debito guardado e todos os campos do
   payload. Sem endpoint, texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco das duas contagens em social.py;
   borda/corrompido provados em teste — bordas 19/20 e 49/50,
   vencidos fora da janela, duplicado 409, nao-amigo 403,
   anonimo 401, recusado nao grava; corrida/transacao: snapshot
   unico das duas contagens na mesma conexao/transacao de
   sempre, nenhuma escrita nova; permissoes/seguranca/PG:
   4 placeholders ? -> %s no tradutor, SUM(CASE)/CAST intactos;
   regressao: suite completa + Node, numeros na entrega).

# Capybara Chess Beta 0.9.0-beta.318 — latencia: contagens de mensagens do clube fundidas numa SELECT

Rodada agendada pos-Beta 317 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o detalhe
do clube (GET /clubs/<id>) fazia 2 COUNTs sequenciais em
club_messages dentro de _club_extra_payload — o total historico
(conquista chat50) e a contagem da semana corrente (missao
messages + relatorio semanal) — a cada abertura do clube.

1. **Duas contagens fundidas numa SELECT so**: COUNT(*) AS total_n
   + COALESCE(SUM(CASE WHEN CAST(sent_at AS TEXT) >= ? AND < ?
   THEN 1 ELSE 0 END), 0) AS week_n na mesma leitura, com o mesmo
   predicado CAST da semana e o mesmo filtro club_id = ?. Sem
   nenhuma mensagem, o COALESCE devolve 0 (o COUNT antigo tambem).
   Medido local (sonda 317 vs 318, probe318.py): membro quente
   37 -> 36 SQL no trace; visitante 23 -> 22; clube vazio 36 -> 35;
   payloads identicos campo a campo nos casos sondados (a unica
   diferenca entre as sondas e o timestamp de criacao do clube).
2. **O que NAO mudou de proposito**: janela da semana (seg-dom
   UTC via _club_week_bounds), missao, relatorio, conquista
   chat50, zeragem do visitante (Beta 138) e todos os campos do
   payload. Sem endpoint, texto ou i18n novo. A contagem de
   check-ins da semana (club_events) segue separada: e outra
   tabela, sem fusao possivel sem UNION artificial.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco das duas contagens em social.py;
   borda/corrompido provados em teste — clube vazio 0/0 pelo
   COALESCE, velhas fora da semana, chat50 com 50 no total,
   visitante zerado, anonimo 401 sem SQL; corrida/transacao:
   snapshot unico das duas contagens na mesma conexao, nenhuma
   escrita nova; permissoes/seguranca/PG: 3 placeholders ? -> %s
   no tradutor, SUM(CASE)/CAST intactos; regressao: suite
   completa + Node, numeros na entrega).

# Capybara Chess Beta 0.9.0-beta.317 — latencia: tetos de criacao de partida fundidos numa SELECT

Rodada agendada pos-Beta 316 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
POST /game/create conferia os tetos de criacao (maximo de 3 ativas
e soma ativas+waiting <= 10) com 2 COUNTs separados dentro de
_creation_limit_error — e essa funcao e chamada 2x por criacao
(pre-checagem fora da transacao + reconferencia dentro dela), ou
seja 4 leituras de contagem por partida criada.

1. **Duas contagens fundidas numa SELECT so**: as contagens de
   ativas e de waiting viraram SUM(CASE...) na mesma SELECT
   (active_n/waiting_n), com os mesmos predicados CAST, limites
   e mensagens de 409. Ativa conta so white/black; waiting conta
   creator/white/black — linha so com creator e status active
   nao entra em nenhuma das duas, como antes. Sem nenhuma linha
   do usuario, o COALESCE devolve 0 (o COUNT antigo devolvia 0
   numa linha so). Medido local (sonda 316 vs 317, probe317.py):
   criacao ok 8 -> 6 SQL no trace; teto de pendentes 3 -> 2;
   teto de ativas 2 -> 2 (o caminho ja parava no primeiro COUNT);
   payloads de erro identicos campo a campo nos dois tetos
   (nos sucessos a diferenca e so a cor sorteada e o lance
   inicial do bot, nao a mudanca).
2. **O que NAO mudou de proposito**: os limites (3 ativas,
   10 pendentes), as mensagens, a ordem das checagens, os dois
   pontos de chamada (pre-checagem e reconferencia dentro da
   transacao escopada do bot e do PvP) e todos os campos do
   payload. Sem endpoint, texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o corpo de _creation_limit_error em game.py;
   borda/corrompido provados em teste — teto de ativas, teto de
   pendentes, borda 9 cria, creator-only active fora da conta,
   waiting como white dentro da conta; corrida/transacao:
   snapshot unico das duas contagens na mesma conexao/transacao
   de antes, nenhuma escrita nova; permissoes/seguranca/PG:
   8 placeholders ? -> %s no tradutor, SUM(CASE) e CAST intactos;
   regressao: suite completa + Node, numeros na entrega).

# Capybara Chess Beta 0.9.0-beta.316 — latencia: total do ranking online fundido na SELECT

Rodada agendada pos-Beta 315 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /ranking/online (poll de 15 s) fazia a SELECT do top 100 e, logo
depois, um SELECT COUNT(*) separado so para o total_players do
payload (2 statements no caminho quente anonimo).

1. **Total fundido na SELECT do ranking**: o total virou
   subconsulta escalar na mesma SELECT das linhas —
   (SELECT COUNT(*) FROM users WHERE rating IS NOT NULL) AS
   total_players — padrao da Beta 312 no /auth/me. O total e o
   mesmo em todas as linhas e, sem nenhuma linha ranqueada, e 0
   por definicao (o COUNT tambem daria 0). Medido local
   (sonda 315 vs 316, probe316.py): anonimo quente 2 -> 1 SQL;
   logado no topo 3 -> 2; logado fora do top 100, 5 -> 4; bytes e
   payloads identicos campo a campo nos cinco casos sondados
   (anonimo, topo, fora do top 100, sem rating, modo rapid).
2. **O que NAO mudou de proposito**: ordem do ranking (rating
   DESC, id ASC), LIMIT 100, presenca/selo/avatar (fases Beta
   124/149/157/305/306), rank proprio (inclusive o calculo fora
   do top 100) e todos os campos do payload. Sem endpoint, texto
   ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so a subconsulta na SELECT + a leitura do total em
   ranking_online; borda/corrompido provados em teste — sem
   ranqueados total 0, rating NULL fora do total, ordem intacta,
   quente anonimo com 1 SQL; corrida/transacao: snapshot unico
   das linhas e do total, nenhuma escrita nova;
   permissoes/seguranca/PG: sem parametro novo, nenhuma SQL nova
   alem da subconsulta sem placeholder; regressao: suite
   completa + Node, numeros na entrega da rodada).

# Capybara Chess Beta 0.9.0-beta.315 — latencia: poll /state sem releitura no auto-abort

Rodada agendada pos-Beta 314 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /game/<id>/state, o poll mais quente do jogo (800 ms durante a
partida), lia a linha completa da partida no topo da requisicao e
relia as colunas de relogio/ritmo mais adiante, dentro de
auto_abort_idle_game, so para decidir o aborto do primeiro lance.

1. **Linha reaproveitada no auto-abort**: auto_abort_idle_game
   ganhou o parametro opcional clock_row=None. O /state passa a
   linha que ja leu (_GAME_ROW_COLUMNS, que contem time_initial,
   white_time, black_time, game_type, rated e classic_mode) e nao
   paga a segunda SELECT; sem o parametro, a leitura e exatamente
   a de antes (caminho do /move intocado). Medido local
   (sonda 314 vs 315): quente 6 -> 5 SQL no trace; payloads
   identicos campo a campo (quente, anonimo 404, inexistente 404).
2. **O que NAO mudou de proposito**: a regra do aborto (limites,
   guarda por last_move_time, texto do motivo), o reparo de
   relogio, a autorizacao do /state e todos os campos do payload.
   Sem endpoint, texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so assinatura/corpo do auto_abort_idle_game + a chamada
   do /state em game.py; borda/corrompido provados em teste —
   aborto pelo /state, treino sem aborto, caminho do /move
   relendo igual, ritmo em texto; corrida/transacao: snapshot
   unico da requisicao e UPDATE guardado como sempre;
   permissoes/seguranca/PG: nenhuma SQL nova; regressao: suite
   completa + Node, numeros na entrega da rodada).

# Capybara Chess Beta 0.9.0-beta.314 — latencia: lista e detalhes de amigos numa SELECT so

Rodada agendada pos-Beta 313 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /friends fazia 2 statements para os amigos — a lista de nomes
numa SELECT DISTINCT e, depois, os detalhes numa segunda SELECT
com IN (...) — mais 1 dos pedidos recebidos.

1. **Lista + detalhes numa leitura so**: a subconsulta DISTINCT de
   nomes virou a base de um JOIN com users que ja traz as colunas
   do detalhe (id, nome, rating, avatar ou avatar_hash conforme o
   opt-in da Beta 306, capa, moldura e a presenca online da Beta
   124/149) na mesma SELECT. Ordem NOCASE, LIMIT 500, DISTINCT e
   predicados CAST iguais; users.username e UNIQUE (LOWER unico),
   entao o JOIN nao duplica amigo. O ramo de avatar (frio/quente/
   fase 2 com reparo) e o loop que monta friend_details seguem
   identicos, agora sobre as linhas fundidas. Medido local
   (sonda 313 vs 314): quente com amigos 4 -> 3 SQL no trace;
   payloads identicos campo a campo (com amigos, sem amigos,
   hash errado, anonimo 401).
2. **O que NAO mudou de proposito**: quem aparece na lista (so
   amizade aceita e conta existente), a caixa de pedidos recebidos
   (30 dias, teto e ordem), os campos do payload e os erros. Sem
   endpoint, texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco de list_friends mudou em social.py; borda/
   corrompido provados em teste — reciproca legada dedupada,
   conta apagada fora, invisivel offline, expirado fora da caixa,
   avatar frio/quente sem blob; corrida/transacao: somente-leitura
   num snapshot unico, fase 2 do avatar na mesma conexao;
   permissoes/seguranca/PG: sessao como sempre, 3 placeholders,
   traducao da forma fundida provada no tradutor; regressao:
   suite completa + Node, numeros na entrega).

# Capybara Chess Beta 0.9.0-beta.313 — latencia: teto do chat da partida conferido dentro do INSERT

Rodada agendada pos-Beta 312 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
POST /game/<id>/chat fazia um COUNT(*) separado para conferir o
teto de 300 mensagens e so depois o INSERT — 2 statements no
caminho de sucesso de cada mensagem enviada no chat da partida.

1. **Teto guardado na propria instrucao de envio**: o INSERT agora
   e `INSERT ... SELECT ?, ?, ? WHERE (SELECT COUNT(*) ...) < teto`,
   com o mesmo predicado CAST de sempre: grava a mensagem se ainda
   cabe e nao grava nada se estourou; o rowcount distingue os dois
   casos sem segunda consulta. A trava de escopo da partida
   (begin_scoped_transaction), a conferencia de participante/status
   e os erros seguem identicos e antes do INSERT. Medido local
   (sonda 312 vs 313): envio ok 6 -> 5 SQL no trace (1 statement a
   menos por mensagem — um round-trip Render<->Neon a menos em
   producao); payloads identicos (success no envio; mesmo 400 de
   teto na recusa, sem gravar linha nova).
2. **O que NAO mudou de proposito**: teto de 300 mensagens e de
   200 caracteres, quem pode enviar (so os dois jogadores, criador
   em 'waiting' como participante), estados aceitos (ativa e
   encerrada de verdade; abortada e 'waiting' recusam como antes),
   o GET do chat e seus filtros. Sem endpoint, texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha: so o bloco do teto/INSERT mudou em game.py; borda/
   corrompido provados em teste — fronteira 299->300 entra e a
   301a recusa sem gravar, partida BLOB envia, bot/waiting/
   abortada/404/401/403 e mensagens invalidas iguais; corrida/
   transacao: INSERT guardado e atomico dentro da mesma trava de
   escopo de antes; seguranca/PG: valores so via placeholder e
   traducao conferida no tradutor (?->%s nas 5 ocorrencias +
   RETURNING id do game_chat, INSERT...SELECT valido); regressao
   com a suite completa + Node). Evidencia: tests/test_beta313.py;
   pinos AST do game.py re-travados nos testes das Betas
   182/183/184/185 e no grupo 186-215 (hash de cada normalizacao
   conferido igual ao pino anterior sobre a Beta 312 antes de
   gravar) e pino v312->v313 do SW no test_beta80.

---

# Capybara Chess Beta 0.9.0-beta.312 — latencia: total de conquistas do /auth/me fundido na SELECT dos selos

Rodada agendada pos-Beta 311 (regra suprema do Gabriel: nao alterar
o que ja funciona, exceto latencia medida; comportamento, payload
e visual identicos). Alvo medido por sonda nesta rodada: o
GET /auth/me fazia 2 statements sequenciais so para os selos —
um COUNT(*) separado e a SELECT dos 100 mais recentes — em toda
chamada (abertura do app, refresh de perfil, pos-partida).

1. **Total de conquistas como subconsulta escalar na mesma
   SELECT**: a consulta dos selos agora traz o total numa
   subconsulta escalar `(SELECT COUNT(*) ... WHERE username =
   ?)` ao lado do seal, com o mesmo predicado CAST de sempre. O
   total e o mesmo em todas as linhas; sem nenhuma linha, o
   total e 0 por definicao (mesmo valor que o COUNT daria).
   Ordem (earned_at DESC, rowid DESC), LIMIT 100, reversao em
   Python e saneamento de selo BLOB seguem identicos. Medido
   local (sonda 311 vs 312): /auth/me quente 8 -> 7 SQL no
   trace (1 statement a menos na conexao do payload, um
   round-trip Render<->Neon a menos por chamada em producao);
   payloads identicos campo a campo nas variantes quente, hash
   errado, sem selos e selo BLOB (sonda antes/depois, bytes
   iguais).
2. **O que NAO mudou de proposito**: campos
   achievements/achievements_total/achievements_truncated e
   seus valores, o corte dos 100 mais recentes com total e
   marca de truncamento explicitos (Beta 110), a fase 2 da foto
   pelo hash gravado (Beta 307) e o reparo guardado, o check de
   unlock ADM e os demais campos do payload. Sem endpoint,
   texto ou i18n novo.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha com dump AST provando que so build_auth_payload
   mudou; borda/corrompido provados em teste — 150 selos com
   truncamento, 0 selos, selo BLOB, hash errado, anonimo 401;
   corrida/transacao: leituras na mesma conexao, nenhuma
   escrita nova; seguranca: valores so via placeholder, traducao
   PostgreSQL conferida (?->%s nas 2 ocorrencias, rowid->ctid);
   regressao com a suite completa + Node + smoke). Evidencia:
   tests/test_beta312.py; contadores de SQL do test_beta307
   atualizados (8 -> 7) e pino AST do auth.py re-travado no
   test_beta181 (hash conferido contra a Beta 311 antes de
   gravar).

---

# Capybara Chess Beta 0.9.0-beta.311 — latencia: chat da partida, partida ativa e envio de DM em 1 contexto/1 consulta

Rodada agendada pos-Beta 310 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois). Alvos =
candidatos registrados na Beta 310, medidos na sonda: o chat da
partida e o /game/active abriam dois contextos de banco por chamada
e o POST /messages fazia 3 checagens separadas.

1. **Chat da partida resolve os remetentes na mesma conexao**: o
   GET /game/<id>/chat (poll de 6 s durante a partida PvP) lia a
   partida e as mensagens num get_db e abria um SEGUNDO get_db so
   p/ resolver nome/capa dos remetentes (player_identities da Beta
   294). Agora a pagina e fatiada e as identidades sao resolvidas
   dentro da mesma conexao/transacao da leitura (a leitura ja e
   somente-leitura). Medido local (sonda 310 vs 311): quente segue
   4 SQL no trace, mas as conexoes caem de 3 para 2 por poll
   (auth+endpoint; no Postgres e um round-trip Render<->Neon a
   menos a cada 6 s de cada jogador em partida); payload identico
   campo a campo (na sonda, so o created_at da semeadura difere).
2. **/game/active em 1 contexto**: o GET /game/active abria um
   segundo get_db so p/ as identidades dos oponentes — inclusive
   quando nao havia partida ativa nenhuma (conexao aberta a toa,
   player_identities sem SQL). Agora resolve na mesma conexao da
   leitura das partidas: conexoes 3 -> 2 por chamada, tambem no
   caso vazio; SQL quente segue 3 no trace e o payload (ordem por
   updated_at DESC, nome/capa atuais, sua vez pelo FEN) identico.
3. **Envio de DM funde as 3 checagens em 1 consulta**: o
   POST /messages conferia conta-existe, amizade e bloqueio em 3
   SELECTs separados dentro da transacao travada do par. Agora as
   tres viram um unico UNION ALL rotulado (exists/friend/block,
   LIMIT 1 por ramo, mesmos predicados CAST): as 3 falhas ja dao
   o mesmo 403 generico sem revelar bloqueio, entao o resultado e
   identico, e a trava do par (_lock_social_pair, Beta 298)
   continua antes, na mesma transacao do INSERT. Medido local:
   envio ok 8 -> 6 SQL no trace (endpoint 4 -> 2 statements de
   checagem+insert apos o BEGIN) e nao-amigo 6 -> 5; payloads
   identicos.
4. **O que NAO mudou de proposito**: formato/ordem dos payloads,
   paginacao do chat (100 + has_more/next_after), filtros de
   bloqueio/mute na leitura do chat, acessos do chat (so jogadores
   PvP + criador aguardando), o 403 generico unico do envio, a
   trava do par antes do INSERT e as regras de amizade/bloqueio.
5. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha com dump AST provando que so game_active, game_chat_list
   e messages mudaram; borda/corrompido provados em teste;
   corrida/transacao; seguranca sem endpoint/texto novo; regressao
   com a suite completa + Node + smoke). Evidencia:
   tests/test_beta311.py.

Pendente (registrado, sem prometer): prova de latencia em
producao/aparelho real apos deploy; proximos candidatos = sondar
os endpoints quentes restantes sem medicao (GET /friends/active_games
e o COUNT do POST /game/<id>/chat), sem otimizacao especulativa.

# Capybara Chess Beta 0.9.0-beta.310 — latencia: polls de desafios e do chat fundidos

Rodada agendada pos-Beta 309 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois). Alvos =
os dois polls mais frequentes fora da partida, medidos na sonda.

1. **Poll de desafios diretos em 1 SELECT so**: o GET
   /challenges/direct (a cada 8 s para toda conta logada) fazia 2
   SELECTs sequenciais por chamada (entrada e saida), cada um um
   round-trip Render<->Neon em producao. Agora as duas listas saem
   de um unico UNION ALL rotulado (kind 0/1), com o mesmo JOIN,
   janela e LIMIT por ramo de antes (entrada JOIN 10/TTL 30 min,
   saida LEFT JOIN 20/1 dia) e ORDER BY (kind, id DESC) preservando
   a ordem de cada lista; a varredura de expiracao de 1 min segue
   intocada. Medido local (sonda 309 vs 310, mesma contagem das
   Betas 297-309): quente 3 -> 2 SQL no trace (2 -> 1 statements no
   endpoint), payload identico campo a campo.
2. **Poll do chat de amigo sem reler o que ja leu**: o GET /messages
   (a cada 4 s com a conversa aberta) fazia 5 SQL no endpoint —
   canonico, amizade, bloqueio, mensagens e identidades. Agora as
   identidades dos dois lados sao lidas primeiro com o nome cru do
   parametro: no acerto exato (caminho normal do cliente) essa
   leitura ja resolve o nome canonico e o mapa de nomes/capas da
   Beta 294, sem repetir a consulta no fim; amizade+bloqueio viram
   1 UNION ALL com LIMIT 1 por ramo (mesmos predicados CAST; linha
   duplicada de amizade nao esconde bloqueio — provado em teste).
   Sem acerto exato (caixa/acento diferente), cai no
   _canonical_username de sempre. Medido local: quente 6 -> 4 SQL
   no trace (5 -> 3 no endpoint), payload identico campo a campo,
   inclusive o ramo ?after=.
3. **O que NAO mudou de proposito**: formato dos payloads, ordem,
   limites (10/20 desafios, 50 mensagens), janelas de expiracao,
   o 403 generico unico de nao-amigo/bloqueado, o fallback de nome
   para conta apagada na saida do desafio e o JOIN que exclui
   remetente apagado na entrada; POSTs de envio seguem como estavam.
4. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao,
   seguranca sem endpoint/texto novo, regressao com a suite
   completa + Node + smoke). Evidencia: tests/test_beta310.py.

Pendente (registrado, sem prometer): prova de latencia em
producao/aparelho real apos deploy; proximos candidatos menores
seguem na fila das rodadas (medir endpoint por endpoint).

# Capybara Chess Beta 0.9.0-beta.309 — latencia: ping de presenca sem DELETE repetido

Rodada agendada pos-Beta 308 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois). Alvo =
candidato registrado na Beta 308 (presence/ping quente).

1. **Ping de presenca nao roda mais o DELETE da gemea BLOB a cada
   chamada**: o POST /presence/ping (a cada ~45 s por conta logada)
   executava sempre o DELETE da linha gemea de user_presence com
   username em BLOB (limpeza da Beta 119), mesmo quando nao havia
   gemea nenhuma — escrita serializada no banco a toa em todo ping.
   Agora esse DELETE roda no maximo 1x/60 s por conta/processo: o
   primeiro ping da conta limpa a propria gemea na hora, como
   sempre (contrato da Beta 119 intacto, provado em teste), e ping
   repetido dentro da janela nao paga a escrita. Como rede de
   seguranca, a varredura global da gemea (mesmo predicado) entrou
   na limpeza periodica de 1 min de cleanup_ephemeral_sessions
   (core/db.py), cobrindo quem nao pinga de novo e qualquer gemea
   criada por outro caminho (os INSERTs de presenca do ranked
   nunca limparam a gemea — so o ping limpava). Medido local
   (sonda 308 vs 309, mesma contagem das Betas 297-308): ping
   quente 5 -> 4 SQL no trace (2 -> 1 statements no endpoint: so o
   INSERT upsert throttled da Beta 136); ping frio (o da limpeza
   do minuto) 12 -> 13 pela varredura; payloads identicos campo a
   campo. A janela de presenca e a semantica de nao regravar
   presenca fresca (<30 s) nao mudaram.
2. **O que NAO mudou de proposito**: gemea BLOB sozinha (sem linha
   canonica) continua normalizada no primeiro ping da conta;
   durante a janela do throttle a gemea pode coexistir por ate
   ~60 s sem mudar nada visivel — as leituras de presenca toleram
   a gemea desde a Beta 124 (EXISTS nas listas, ORDER BY
   last_seen DESC LIMIT 1 no clube, ranking sem duplicar; provado
   em tests/test_beta309.py, 21 checks); anonimo segue 401 sem
   gravar presenca; o INSERT upsert e a limpeza periodica seguem
   como estavam.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao
   com o throttle por conta e a marca da Beta 133 preservadas,
   seguranca sem endpoint/texto novo, regressao com a suite
   completa + Node + smoke).
4. **Pinos AST do social.py re-travados** (test_beta178/179/180)
   um a um pelo metodo das rodadas anteriores, pelo bloco novo
   do ping; nenhuma assercao de comportamento mudou.

Pendente (registrado, sem prometer): prova de latencia em
producao/aparelho real apos deploy; proximos candidatos menores
seguem na fila das rodadas (medir endpoint por endpoint).

# Capybara Chess Beta 0.9.0-beta.308 — latencia: poll da fila ranqueada sem reler a propria vaga

Rodada agendada pos-Beta 307 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois). Alvo =
candidato registrado nas Betas 303/307 (ranked/status quente).

1. **Poll da fila ranqueada nao rele mais a propria vaga nem o
   rating da conta**: o GET /matchmaking/ranked/status de quem
   esta esperando (a cada ~2 s) fazia 10 SQL no endpoint — a
   consulta da vaga, o rematch RELIA a mesma vaga, o refresh da
   Beta 134 lia users.rating separado, a canonizacao de ritmos
   varria a fila a cada poll e havia um segundo INSERT de
   presenca incondicional na mesma requisicao (o status ja tinha
   gravado a presenca throttled no topo). Agora a consulta da
   vaga traz rating/min/max da vaga e user_rating/user_exists da
   conta em subqueries (mesma leitura/transacao), o rematch
   reaproveita a linha e o rating pre-lido (presence_done dispensa
   o INSERT repetido) e a varredura de canonizacao roda no maximo
   1x/60 s por processo neste caminho — a propria vaga legada
   canoniza na hora (checagem local, sem SQL) e o join canoniza
   sem throttle a cada entrada, como sempre (vaga nova sempre
   nasce canonica; forma legada so por corrupcao/pre-Beta 127, e
   a janela de frescor de 90-120 s absorve a espera). Medido
   local (sonda 307 vs 308, mesma contagem das Betas 297-307):
   poll quente esperando 13 -> 9 SQL no trace (10 -> 6 no
   endpoint; o primeiro poll paga a canonizacao: 10 no trace);
   payloads identicos campo a campo (idle/waiting/matched/join/
   leave/ping, sonda antes/depois). O pareamento em si nao mudou:
   claim guardado, trava do par e corrida da Beta 68 intactos —
   provado em tests/test_beta308.py (20 checks): refresh de rating
   pelo pre-lido, vaga legada propria canonizada no poll,
   pareamento pelo poll com vaga pre-lida criando a partida, e
   join pareando na entrada como antes.
2. **O que NAO mudou de proposito**: sem a linha pre-lida, o
   rematch e o refresh fazem exatamente as leituras de antes
   (defesa p/ qualquer outro chamador); conta apagada com vaga
   aberta segue 401 da camada de auth no poll (sem 500); o COUNT
   de esperando, o heartbeat throttled e a limpeza periodica nao
   foram tocados.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao
   com o snapshot unico da leitura, seguranca sem endpoint/texto
   novo, regressao com a suite completa + Node + smoke).

Pendente (registrado, sem prometer): presence/ping quente
(5 SQL no trace a cada ~45 s do cliente; o DELETE da gemea BLOB
roda a cada ping) como proximo candidato menor; prova de
latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.307 — latencia: /auth/me e /state sem reler a foto

Rodada agendada pos-Beta 306 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **/auth/me e o adversario no /state nao leem mais o blob na
   chamada quente**: o padrao de hash gravado (Betas 305/306)
   valia so nas listas sociais. Os dois leitores restantes —
   build_auth_payload (GET /auth/me, chamado toda hora) e a
   consulta dos dois lados no GET /game/<id>/state (o poll da
   partida, a chamada mais quente do jogo) — liam a coluna
   avatar (base64 de ate ~1 MB; no /state, dos DOIS jogadores)
   em TODA chamada, mesmo quando o cliente mandava o hash certo
   e o payload omitia a foto (Betas 138/156): o custo morava na
   leitura do banco (round-trip Render<->Neon em producao) e no
   sha256 do blob em Python a cada poll. Agora os dois leem so
   o avatar_hash gravado (16 chars) na consulta principal e a
   foto so volta numa fase 2 pelo id, de quem mudou (ou sem
   hash gravado) — o mesmo desenho das Betas 305/306. O reparo
   unico do hash gravado ('0' = sem foto confirmado), guardado
   pelo valor lido na fase 1, acontece no /auth/me; no /state
   NAO ha escrita de proposito: o poll segue somente-leitura
   (um UPDATE de reparo ali seguraria lock de escrita durante
   todo o poll — pegado na conferencia 5x pelo test_beta54,
   lance concorrente travado; o hash do adversario e reparado
   pelo /auth/me dele e pelas listas). Nos dois, a omissao
   rapida exige hash
   gravado hex16 igual ao ?avatar_hash= do cliente (o parametro
   aqui e cru, sem a validacao do mapa das listas): lixo
   gravado nunca omite, cai para a fase 2 e se repara. Medido
   local (sonda 306 vs 307, fotos de 200 KB): /auth/me quente
   8 SQL e 688 B nas duas versoes, leituras de blob 1 -> 0;
   /state quente 6 SQL e 1.199 B nas duas, leituras de blob
   1 -> 0; payloads identicos campo a campo nas variantes
   fria/quente/sem parametro/hash errado; leitura quente de
   ~200 mil chars de blob (no /state, ~400 mil dos dois lados)
   para ~16 chars de hash. Sem parametro a fase 2 soma 1 SQL
   no /state (sem escrita) e 1 SQL no /auth/me (+1 do reparo so
   na primeira vez por usuario).
2. **O que NAO mudou de proposito**: cliente sem a copia local
   recebe a integral; contra bot, adversario sem foto e
   espectador seguem com os mesmos campos; login devolve a
   foto integral; anonimo 401 no /auth/me e 404 no /state sem
   foto nem hash (provado em tests/test_beta307.py, 42 checks).
3. **Simulacoes de teste alinhadas aos escritores reais**:
   test_beta156_backend, test_beta181_backend e
   test_beta92_audit gravavam a foto no banco sem o hash junto
   — escritor que nao existe mais desde a Beta 305 (todo
   UPDATE real grava avatar+avatar_hash juntos; guarda por
   fonte no teste novo). As simulacoes passaram a gravar os
   dois juntos (ou o legado com hash vazio, no caso BLOB do
   beta92), sem mudar nenhuma assercao de payload; pinos AST
   do auth.py (test_beta181) e do game.py (test_beta182 a
   test_beta215) re-travados um a um pelo metodo das rodadas
   anteriores, e a contagem de uso de
   AUTH_AVATAR_HASH_LENGTH/GAME_AVATAR_HASH_PREFIX_CHARS
   atualizada (+1 uso legitimo cada: a validacao do hash
   gravado na fase 1).
4. **Conferencia 5x registrada** em REQUISITOS.md (diff linha
   a linha, borda/corrompido provados em teste, corrida com
   reparo guardado, seguranca sem endpoint/texto novo,
   regressao com a suite completa + Node + smoke).

Pendente (registrado, sem prometer): ranked/status quente
(6 SQL a cada ~2 s de quem esta na fila, medido na Beta 303)
e presence/ping quente (5 SQL, medido na sonda desta rodada)
como proximos candidatos; prova de latencia em
producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.306 — latencia: foto fora da busca/perfil/amigos/clube

Rodada agendada pos-Beta 305 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois). A
copia beta306-src ja estava em construcao (codigo + teste) quando
esta rodada assumiu: conferiu tudo, pegou uma corrida no reparo
do hash e concluiu a entrega.

1. **Busca, perfil, amigos e clube nao leem mais o blob na
   chamada quente**: o padrao de hash gravado da Beta 305 valia
   so no GET /ranking/online. Os outros usos do _avatar_fields —
   busca de jogadores (GET /users/search, ate 10 + passada sem
   acento de ate 300 linhas), perfil (GET /players/<username>),
   amigos (GET /friends) e membros de clube (GET /clubs/<id>, ate
   500) — liam a coluna avatar (base64 de ate ~900 KB por linha)
   em TODA chamada com opt-in, mesmo na quente em que o payload
   omitia o blob (Beta 157): o custo morava na leitura do banco
   (round-trip Render<->Neon em producao) e no sha256 em Python.
   Agora os quatro leem so o avatar_hash gravado (Beta 305) na
   consulta principal e as fotos de quem mudou (ou sem hash
   gravado) vem numa segunda consulta so pelos ids que faltam,
   com reparo unico do hash gravado ('0' = sem foto confirmado)
   — helper unico _stored_avatar_fields/_fill_pending_avatars,
   que o ranking tambem passou a usar. Sem opt-in, o blob volta
   inline como antes. Medido local (sonda 305 vs 306, fotos de
   200 KB e 50 KB): payloads identicos em bytes (search
   250.490/444 B, perfil 200.430/407 B, amigos 200.285/262 B,
   clube 258.911/8.865 B; no clube so o timestamp da sonda
   difere); SQL quente inalterado (3/9/4/33); consultas com a
   coluna avatar na quente de 1-2 por endpoint para 0; leitura
   quente de ~250 mil chars de blob para ~16 chars de hash por
   linha. A 1a chamada apos o deploy paga a fase 2 + reparo uma
   unica vez por usuario (fria medida: search 8 SQL, perfil 10,
   amigos 5, clube 38).
2. **O que NAO mudou de proposito**: cliente sem a copia local
   recebe a integral (o hash gravado nunca omite foto que o
   cliente nao tem); hash gravado lixo/velho cai para o blob,
   responde certo e se repara sozinho; avatar em BLOB legado
   segue saneado pelo mesmo _avatar_fields; quem nao tem foto
   responde com os mesmos campos vazios; sem opt-in, sem campos
   de hash; anonimo 401 sem foto e clube privado para
   nao-membro 403 sem vazar foto nem hash (provado em
   tests/test_beta306.py, 42 checks).
3. **Corrida pegada na conferencia 5x**: o reparo do hash nao
   tinha guarda — uma troca de foto concorrente entre a leitura
   do blob e o UPDATE podia deixar o digest velho por cima do
   hash novo (gravado junto da foto nova, Beta 305) e o cliente
   quente nunca mais receberia a foto nova. O UPDATE agora e
   guardado pelo hash lido na fase 1
   (COALESCE(CAST(avatar_hash AS TEXT),'') = hash lido;
   translate_sql conferido ?->%s no PostgreSQL) e, sem casar,
   nada sobrescreve: a proxima chamada quente ve o hash novo
   diferente do do cliente e busca a integral de novo.
4. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao
   com a guarda acima, seguranca sem endpoint/texto novo,
   regressao com a suite completa + Node + smoke).

Pendente (registrado, sem prometer): leitores restantes de 1
linha (/auth/me e adversario no /state) seguem candidatos
menores — 1 foto por chamada, nao ate 500 como no clube; prova
de latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.305 — latencia: ranking nao rele a foto

Rodada agendada pos-Beta 304 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **Ranking online nao le mais o blob da foto na chamada quente**:
   GET /ranking/online lia a coluna avatar (base64 de ate ~900 KB
   por linha, ate 100 linhas) em toda chamada, mesmo quando o
   cliente ja tinha a foto e o payload omitia o blob (hash da
   Beta 157) — o custo morava na leitura do banco (em producao,
   round-trip Render<->Neon por chamada) e no sha256 em Python
   por linha. Agora a coluna users.avatar_hash guarda o mesmo
   digest (sha256[:16] da foto saneada, gravado em toda troca,
   remocao e reset pela API): com opt-in de hashes, a consulta
   principal le so o hash de 16 chars e as fotos de quem mudou
   (ou sem hash gravado) vem numa segunda consulta so pelos ids
   que faltam, com reparo unico do hash gravado ('0' = sem foto
   confirmado). Sem opt-in, o blob volta inline como antes.
   Medido local (sonda com fotos de 200 KB e 50 KB): chamada
   quente segue 3 SQL e payload identico em bytes (967), mas a
   leitura do banco cai de 250.044 chars de blob para ~64 chars
   de hash por chamada; payloads fria, quente e sem opt-in
   identicos campo a campo contra a Beta 304. A 1a chamada apos
   o deploy paga o reparo (fase 2 + 1 UPDATE por linha sem hash)
   uma unica vez por usuario.
2. **O que NAO mudou de proposito**: cliente sem a foto recebe a
   integral (o hash gravado nunca omite foto que o cliente nao
   tem); hash gravado lixo/velho cai para o blob e se repara
   sozinho; avatar em BLOB legado segue saneado pelo mesmo
   _avatar_fields; quem nao tem foto responde com os mesmos
   campos vazios de antes (provado em tests/test_beta305.py).
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao
   com reparo idempotente na mesma transacao, seguranca sem
   endpoint/texto novo, regressao com a suite completa + Node +
   smoke).

Pendente (registrado, sem prometer): mesmo padrao de hash
gravado nos outros usos do _avatar_fields (busca de jogadores,
perfil, membros de clube) segue para as proximas rodadas; prova
de latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.304 — latencia: caixa de avisos fundida

Rodada agendada pos-Beta 303 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **GET /notifications de 8 para 2 consultas**: as 7 listas da
   caixa de avisos — pedidos de amizade, revanches pendentes,
   updates de revanche, jogo aceito de clube, desafio aberto de
   clube, desafios diretos e presentes — eram 7 SELECTs por
   chamada (+1 do middleware de auth = 8 SQL na chamada quente;
   o cliente consulta a cada ~60 s e, em producao, cada SELECT e
   um round-trip Render<->Neon). Agora e 1 UNION ALL com rotulo
   por ramo ('kind'), os mesmos filtros CAST, tetos e ordens de
   antes: cada ramo e uma subquery SELECT * FROM (SELECT ...
   LIMIT n) porque LIMIT por ramo so vale assim no SQLite e no
   PostgreSQL, e o ROW_NUMBER() do ramo guarda a ordem original
   de cada lista. Medido local (mesma contagem das Betas
   297-303): quente 8 -> 2 SQL, payload identico em bytes
   (1.269 na sonda com as 7 listas semeadas); a 1a chamada com a
   varredura de expirados segue 14 -> 8 SQL.
2. **O que NAO mudou de proposito**: a varredura de expirados da
   rota (presentes/revanches, throttle de 60 s) segue intacta
   acima da leitura; expirado continua fora da caixa (amizade
   vencida, direto alem do TTL, presente varrido), status em
   BLOB continua casando pelo CAST, e usuario sem nada recebe
   as 7 listas vazias com as mesmas 2 consultas (provado em
   tests/test_beta304.py).
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao
   so-leitura sem trava nova, seguranca sem endpoint/texto novo
   com username so em placeholder, regressao com a suite
   completa + Node + smoke).

Pendente (registrado, sem prometer): avatar do ranking online
inline na primeira carga segue pendente desde a Beta 298 (o hash
da Beta 157 ja omite repetido nas cargas seguintes); prova de
latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.303 — latencia: contagens de diploma fundidas

Rodada agendada pos-Beta 302 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **diploma_metrics de 10 para 5 consultas**: depois da fusao da
   Beta 302 (study_solved e games), as 6 contagens restantes —
   amizades aceitas, clube, mensagens de clube, analises, selos
   distintos e diarias resgatadas — ainda eram 1 SELECT COUNT por
   tabela a cada chamada (GET /achievements, claim de diploma e
   salvar vitrine). Agora e 1 UNION ALL com rotulo por ramo e os
   mesmos filtros CAST de antes. Medido local (mesma contagem das
   Betas 297-302): diploma_metrics 10 -> 5 SQL; GET /achievements
   quente 16 -> 11 SQL, payload identico em bytes (3.695).
2. **O que NAO mudou de proposito**: a semantica e identica —
   pedido de amizade pendente fora, claimed em texto podre fora
   das diarias, analise de jogo alheio fora das analises (provado
   em tests/test_beta303.py). rating e classic_rating seguem em
   consultas separadas de proposito (Beta 302): UNION ALL nao le
   users em nenhum ramo, entao nao tem o risco de gemea legada em
   subconsulta escalar no PostgreSQL.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido provados em teste, corrida/transacao so
   leitura sem trava nova, seguranca sem endpoint/texto novo,
   regressao com a suite completa + Node + smoke).

Pendente (registrado, sem prometer): avatar do ranking online
inline na primeira carga segue pendente desde a Beta 298 (o hash
da Beta 157 ja omite repetido nas cargas seguintes); prova de
latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.302 — latencia: metricas de diploma fundidas

Rodada agendada pos-Beta 301 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **diploma_metrics de 15 para 10 consultas**: a funcao que monta
   os 30 diplomas (GET /achievements, claim de diploma e salvar
   vitrine) lia study_solved 4 vezes (COUNT DISTINCT do ABC,
   COUNT DISTINCT do Kids, estrelas do Kids e GROUP BY de temas)
   e games 3 vezes (jogos, vitorias e mates no xeque). Agora e
   1 leitura de study_solved (DISTINCT por puzzle via conjunto em
   Python, puzzle NULL fora como no COUNT antigo) e 1 agregado de
   games com SUM(CASE). Medido local (mesma contagem das Betas
   297-301): diploma_metrics 15 -> 10 SQL, com o payload completo
   31 -> 21 SQL na mesma medicao.
2. **O que NAO mudou de proposito**: a semantica e identica —
   gêmea TEXT+BLOB do mesmo puzzle conta 1x no DISTINCT mas soma
   estrela 2x (como antes), estrela Kids invalida/clampada igual,
   winner corrompido fora das contagens de jogos/vitorias/mates
   (provado em tests/test_beta302.py). rating e classic_rating
   seguem em consultas separadas de proposito: fundir via
   subconsulta escalar quebraria no PostgreSQL se houver gêmea
   legada em users (mais de 1 linha na subconsulta = erro).
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido com gemeas BLOB, NULL e winner podre
   provados em teste, corrida/transacao so leitura sem trava nova,
   seguranca sem endpoint/texto novo, regressao com a suite
   completa + Node + smoke).

Pendente (registrado, sem prometer): as 6 contagens restantes de
diploma_metrics (amizades, clube, analises, selos, ratings,
diarias) seguem 1 por tabela — fundir tudo em subconsultas
escalares exige o cuidado com gemeas descrito acima; avatar do
ranking online na primeira carga segue inline; prova de latencia
em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.301 — latencia: rating_peak em lote

Rodada agendada pos-Beta 300 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **Missoes de rating recorde lidas em 1 consulta**: depois da
   semeadura em lote da Beta 300, o GET /missions ainda fazia 16
   SELECTs, um por missao rating_peak, sob a trava do usuario —
   inclusive quando o recorde ja estava sincronizado e so outra
   missao faltava. Agora e 1 SELECT com IN sobre os 16 ids, mesma
   guarda via CAST, relido na mesma transacao. Medido local:
   1a carga de conta nova 42 -> 27 SQL; com rating 2100 antes da
   1a carga, 58 -> 43 SQL; carga quente segue 6 SQL sem escrita.
2. **O que NAO mudou de proposito**: o UPDATE guardado por linha
   (Beta 65/89) e o premio somente com rowcount == 1 seguem iguais
   — missao gemea duplicada (legado BLOB+texto) continua
   atualizando as duas linhas e sem premio duplicado, e NULL de
   progresso continua curando. Fundir o UPDATE em lote perderia
   esse rowcount por missao; fica registrado como candidato com
   desenho proprio.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff linha a
   linha, borda/corrompido com gemeas e NULL provados em teste,
   corrida/transacao sob a mesma trava, seguranca sem texto nem
   endpoint novo, regressao com a suite completa).

Pendente (registrado, sem prometer): UPDATEs em lote das
rating_peak (exige preservar o rowcount do premio); avatar do
ranking online na primeira carga segue inline; prova de latencia
em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.300 — latencia: semeadura de conta nova em lote

Rodada agendada pos-Beta 299 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **Ranking Bermuda de conta nova sem 2.237 INSERTs**: a primeira
   abertura do ranking semeava 711 bots x 3 modos um INSERT por
   linha (2.249 SQL medidos na 299; no PostgreSQL cada um e um
   round-trip Render<->Neon). Agora a semeadura grava em lotes de
   80 linhas (27 consultas) com a mesma guarda via CAST de sempre:
   gemea BLOB nao duplica e a copia do blitz segue preservando o
   rating evoluido. Medido local: 2.249 -> 41 SQL na 1a carga;
   ranking quente segue 10 SQL e nenhuma escrita.
2. **Missoes de conta nova em 1 consulta**: os ~101 INSERTs de
   semeadura viraram 1 consulta VALUES...WHERE NOT EXISTS (mesmo
   padrao da Beta 290), nos 3 caminhos (ensure do ranking, lista de
   missoes e sync de Estudos). Medido local: 142 -> 42 SQL na 1a
   carga de /missions; payload identico (18.714 bytes).
3. **Conferencia 5x registrada** em REQUISITOS.md. Achado de desenho
   provado por teste: copia e semente em chamadas separadas — num
   INSERT em lote unico o NOT EXISTS nao enxergaria as linhas do
   proprio lote e a semente resetaria o rating copiado do blitz.

Pendente (registrado, sem prometer): o laco rating_peak de
/missions (16 SELECT+UPDATE so na 1a carga) e candidato da proxima
rodada; avatar do ranking online na primeira carga segue inline;
prova de latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.299 — latencia: amizade e ranking Bermuda

Rodada agendada pos-Beta 298 (foco do Gabriel: eliminar gargalo e
latencia, endpoint por endpoint, com medicao antes/depois).

1. **Pedido de amizade mais rapido**: POST /friends/request fundiu
   existencia dos dois jogadores, bloqueio nos dois sentidos,
   amizade e tetos de pendentes em 1 consulta (antes 7 idas ao
   banco so ai). Medido local: 13 -> 8 SQL por requisicao. Nenhuma
   resposta mudou (404 indistinto de bloqueado, bloqueio mutuo,
   reverso pendente, cooldown de 24h, tetos 20/50).
2. **Ranking Bermuda sem travar ao atualizar**: com a simulacao de
   bots vencida (>=10 min), o ranking gravava 1 UPDATE por bot
   (711) mesmo dos que nao mudaram. Agora so os bots que mudaram,
   em UPDATE unico por lote, com a mesma guarda por bot de sempre
   (bot mexido no meio nao e sobrescrito). Medido local: rodada
   vencida de 1 dia 726 -> 20 SQL no total (711 -> 5 UPDATEs);
   ranking quente segue 10 SQL e nenhum UPDATE.
3. **Conferencia 5x registrada** em REQUISITOS.md (diff, borda/
   dados corrompidos, corrida/transacao, permissoes/seguranca,
   regressao com suite completa + Node). Um placeholder faltando
   na consulta fundida foi pego pelo teste novo antes da suite.

Pendente (registrado, sem prometer): avatar do ranking online na
primeira carga segue inline (o hash ja omite repetido); prova de
latencia em producao/aparelho real apos deploy.

# Capybara Chess Beta 0.9.0-beta.298 — fluidez e partida que funciona

Relatos do Gabriel/Guilherme (2026-12-14 00:18-00:33): bot para de
jogar, desistir nao para o relogio, relogios pulando, desafio que
nunca chega, link que nao entra, servidor lento, tabuleiro do ABC
estourando o celular.

1. **Bot que para**: resgate em 4s (era 7s), backoff curto (max 6s)
   e fallback de lance legal heuristico (mate/captura/xeque) apos
   falha repetida ou 20s parado — bot forte tambem, partida nunca
   trava para sempre.
2. **Relogio sem pulo**: /state desconta o tempo do bot pensando
   (antes ressuscitava a cada poll); cliente nunca sobe o relogio
   na mesma assinatura de lance. Desistir congela o relogio na
   hora e retenta ate o servidor confirmar.
3. **Desafio que chega**: amigo offline/invisivel recebe convite
   persistente de 30 min (era 404 de presenca 90s + TTL 2 min);
   sino mostra com Aceitar/Recusar; voltar ao app busca na hora;
   Google do destinatario conferido no envio; botao Desafiar na
   lista de Amigos; Desafiar so p/ amigo (busca/clube/perfil).
4. **Link que entra**: ?join= so sai da URL apos sucesso; retry
   automatico + faixa persistente "Entrar na partida"; retoma ao
   fim do tutorial; Google/partida ativa com caminho acionavel.
5. **Latencia**: POSTs sociais quentes saem da trava global p/
   travas de escopo (par/remetente/destinatario/convite); checagens
   do desafio 7 consultas -> 1; identidade de sessao 2 -> 1.
   Medido: enviar desafio 15 -> 7 SQL; toda requisicao autenticada
   -1 SQL. Avatar inline do ranking segue (hash ja omitia repetido;
   coluna de hash fica p/ proxima, registrado).
6. **Largura mobile**: casas Kids (min-height 52px) e ABC (44px)
   forcavam 416/358px e cortavam a coluna h em 360px; grade
   minmax(0,1fr) + min-height 0. Notacao rola no wrap (tela nao
   desce sozinha); barra pos-partida menor (38dvh) com espaco p/
   rolar o tabuleiro acima dela.

# Capybara Chess Beta 0.9.0-beta.297 — rolagem do rank no celular + busca de nick

Relatos do Gabriel no aparelho real (2026-12-13 23:57/23:59), ja na 296 em producao:

1. **Rolagem do rank**: no celular a lista (online e Bermuda) rola com a
   pagina, sem caixa interna abaixo da dobra; linhas sem
   content-visibility (ancoragem brigava com o toque e cortava a
   linha #1); poll de 15s preserva o scrollTop. Clubes e missoes
   idem no celular. Desktop mantem lista interna.
2. **Busca de nick**: padrao LIKE do rank escapado de verdade (nick
   com underscore nunca casava); Bermuda acha quem nao tem perfil
   no modo; busca sem acento no rank; Enter/tecla de busca do
   teclado pesquisa; erro de busca aparece; propria conta aparece
   em Amigos marcada "Voce". Provado em SQLite e PostgreSQL real
   (tests/test_beta297.py + reproducao PG local).
3. **Conta ADM**: quem resgatou o codigo ADM recebe catalogo
   premium completo (retroativo, itens futuros entram sozinhos)
   + 100 pentacoins uma unica vez; resgate novo ja entrega na
   hora. Sem privilegio admin, sem vazar p/ conta comum.
4. **Perfil clicavel**: modal abre na hora com Carregando (antes
   so depois do fetch, toque parecia morto com servidor lento);
   linha inteira do amigo clicavel, Conversar separado.
5. **Tempo personalizado legivel**: min + s rotulados e previa
   ao vivo nos dois lugares, 11 idiomas.
6. Performance/fluidez, link de desafio e pedido de desafio que
   nao chega ficam para a proxima beta, por decisao do Gabriel
   — registrados em LISTA_DE_BUGS R5/R6/R8.

# Capybara Chess Beta 0.9.0-beta.296 — boot resiliente (503), busca, musica premium, suite zerada

1. **503 em producao (prioridade zero)**: o ALTER TABLE pentacoins
   da Beta 294 rodava em try/except dentro da transacao de boot.
   Primeiro boot criou a coluna; todos os seguintes (295 e o
   rollback pra 294) falhavam no PostgreSQL, abortavam a
   transacao e o worker morria com InFailedSqlTransaction em
   loop. Correcao: coluna conferida antes do ALTER e CADA
   statement do init_db isolado em savepoint (_BootCursor):
   falhou, rollback so dele, loga o erro original e o boot
   segue. Saneamento/retroativo opcionais nunca derrubam worker.
2. **Busca de amigos**: por trecho (como ranks), username e
   display, sem caixa/espacos nas pontas, exato primeiro;
   quem bloqueou o buscador nao aparece (inclusive na passada
   sem acento). COLLATE NOCASE no ramo numerico quebrado no
   PostgreSQL corrigido.
3. **Musica premium**: music_match_penta 6P (trilha durante a
   partida) e playlist_penta 10P (arquivos de audio do aparelho,
   object URL local, sem upload; controles, Media Session,
   para ao sair, uma fonte por vez, nomes lembrados e arquivos
   reescolhidos ao reabrir — explicado na UI). Grant ADM
   automatico via catalogo premium. 11 idiomas.
4. **Suite zerada**: as 23 falhas pre-existentes corrigidas na
   causa (sintaxe de teste, pinos de contagem/versao, i18n de 9
   mensagens, relogio sem teto da 294, dica em treino contra
   bot oficial, rating podre 400, liquidacao em
   online_profiles, assinatura de assets, MINERAL_ORDER etc.).
   Nenhum teste apagado, nenhuma assercao afrouxada sem motivo.
5. **Volume da musica** (slider em Audio & BGM, salvo no
   aparelho): vale pra trilha e playlist, nao mexe nos
   efeitos sonoros. 11 idiomas.
6. Conferencia 5x registrada no relatorio da entrega. Kids
   intocado alem de cache. Offline preservado. Listas honestas
   MELHORIAS_500 482/18 e MELHORIAS_300 255/45.

# Capybara Chess Beta 0.9.0-beta.295 — revisao da 294 + adendos dos prints

Revisao mandada pelo Gabriel (um item por vez, reproduzir antes,
mudancas minimas) mais os adendos de 2026-12-13 20:52-21:43.
Sem mudar preco/regra de moeda nem rating; relogio e correcao de
bug (novo = anterior - pensado + incremento). Kids intocado alem
de cache e do embaralhamento da memoria autorizado. Offline
preservado. Listas honestas MELHORIAS_500 482/18 e
MELHORIAS_300 255/45 (nada fechado no papel).

1. **Banco dentro do pacote (URGENTE)**: ZIP da 294 levou o
   capybara.db local (868.352 bytes). scripts/package_beta.py e
   o caminho de empacotamento: exclui *.db, *.db-wal, *.db-shm
   e .env (so .env.example), reabre o ZIP e falha/apaga se algo
   proibido entrou. Banco local nao apagado. Senhas em hash
   Werkzeug (pbkdf2/scrypt); google_sub e identificador, nao
   credencial. ZIP da 294 so entregue ao Gabriel neste chat,
   nao publicado; .gitignore ja barrava *.db/.env no GitHub.
   Nao compartilhar o ZIP da 294 e apagar a copia baixada.
2. **Tailwind regenerado** com tailwindcss@3.4 (34.588 ->
   36.508 bytes apos todas as classes novas) e teste que falha
   se classe usada no template/static/*.js nao estiver no CSS.
3. **Gzip nos estaticos**: puzzles 310.393 -> 56.886, studies
   -> 27.341, tailwind.css 36.508 -> 7.223, i18n/en.js ->
   29.472. So .js/.css/.svg 200 com Accept-Encoding, cache por
   arquivo, Vary, nunca 206/Range/SSE/ja codificado.
4. **SW sem baixar os 11 idiomas**: precache i18n so en; ativo
   por mensagem cache-i18n (lista fechada), demais no runtime
   e preservados na poda.
5. **Loja premium sem aba separada**: capas na aba Capas,
   pecas em Pecas, molduras em Molduras (utilidades no fim de
   Molduras), preco em pentacoin + selo Premium, previas reais.
   Arte lendaria refeita: 10 capas-cena SVG animadas (bullet,
   blitz, Fish, capivara, dragao, rei/coroa, trovao, galaxia,
   fogo/gelo, Bermuda), 10 skins x 12 pecas com emblema proprio
   (pastas penta_* nem existiam: era o P gigante), molduras com
   forma propria. Nome brilhante/aura com previa ao vivo e
   efeito no nome/avatar/perfil. Grant ADM idempotente entrega
   o catalogo a conta admin no proximo /auth/me.
6. **Diplomas**: teto da vitrine contava apos dedupe (duplicado
   furava e sobrescrevia); agora conta a lista crua. Resgatar
   e Fixar lado a lado, erro visivel, aba Vitrine lista todos
   os fixaveis, teto 3 (4 com slot premium), chips no perfil.
7. **Forca do bot separada + Rei da Lagoa**: barrinha so cria
   "Bot: Stockfish <Elo>" generico (servidor aceita bot_number
   0 so contra bot, sem selo/Bermuda); bot nomeado na forca
   dele. Rei da Lagoa era o bot 13 mas o teto oficial era 12: jogavel
   na aba Bots, valendo rating Bermuda do ritmo.
8. **Relogio (foco total)**: causa do print fora do app: a 294
   descontava a ausencia inteira no resgate do bot e derrubava
   a bandeira dele (reproduzido 46 x 0). Agora ausencia na vez
   do bot nao cobra o bot (desconto = think_ms limitado), na
   vez do jogador o tempo real fora conta inteiro, claim/state
   coerentes, payload com relogio vivo por timestamp do
   servidor, centesimos (2 casas) abaixo de 1 min, tick 50 ms,
   ressincronizacao em visibilitychange/pageshow. Bateria:
   60+0, 60+1, 120+1, 180+2, 300+0, 600+5, 900+10, 1800+30 e
   45+3, dois lados, sub-segundo (0,3s em 1+1 = +0,7 liquido).
9. **Coordenadas** em Estudos: brancas e pretas, virar,
   letras/numeros ligaveis, rodada de 20, acerto/erro,
   sequencia/pontuacao/progresso/recorde por conta, 11 idiomas.
   Guia Camargo atualizado (pt/en) com funcoes atuais.
10. **Analise**: descricao do mineral fixa no topo da tabela
    (visivel sem rolar) e grade alinhada no celular.
11. **Voltar ao Menu** primeiro em todos os caminhos: folha
    mobile nao encolhe filhos (flex:none, order:-1, sticky),
    replay ganhou Voltar ao Menu antes de Sair da analise,
    timeout/espectador conferidos; teste enumera os caminhos.
12. **Login sem flash**: tela nasce escondida, splash ate a
    sessao resolver; login so sem sessao ou apos logout manual.
13. **ABC auditado inteiro** (21 capitulos, python-chess):
    espeto comecava com a torre dando xeque (posicao ilegal);
    agora torre em d1 e Re1+ e o espeto. Demais posicoes legais.
14. **Kids**: unica mudanca autorizada, memoria embaralha as
    cartas a cada partida/refazer (Fisher-Yates).
15. **Problema resolvido nao repete**: indice salvo apontava
    pro recem-resolvido (Ataque 2/250 voltava igual); abrir/
    continuar/proximo pula resolvidos ate o pendente (temas e
    gambitos), so repete com tudo feito.
16. **I18N dinamico**: options traduzem mesmo em painel oculto
    (Qualquer Elo para cima/Bot Oficial:/Mesmo Elo/Estudos/Mais
    nos 10 idiomas), barra inferior zh/uk/tr/ar (caia no PT),
    Amigos/partidas ao vivo remontam na troca de idioma sem
    residuo, frases faltantes traduzidas (gate i18n verde:
    320 frases x 10 idiomas).
17. **Musica**: para ao sair/minimizar (visibilitychange +
    pagehide), retoma so se a preferencia estiver ligada e sem
    partida; primeiro gesto em qualquer parte comeca a trilha
    (autoplay sem gesto segue proibido pelo navegador).
18. **Ranks no celular rolam** (print 22:37): a lista flex com
    max-height encolhia as linhas em vez de rolar (linha #1 com
    capa cortada/sobreposta). Linhas com flex:none, altura util
    100dvh menos barra inferior, respiro no fim; online e
    Bermuda, todas as classes.

Testes novos: tests/test_beta295_review.py (itens 1-4) e
tests/test_beta295_addenda.py (adendos + bateria de relogio).
Testes alterados explicados: sw_test (precache/mensagem),
test_beta294_pentacoin (sem aba separada), test_beta146_front
(centesimos), test_beta200/212-222/293 (contagens/eventos),
pinos beta294 -> beta295, snapshots/hashes re-travados com
motivo (ids/roles/CSS/i18n/AST do relogio-Rei da Lagoa-Stockfish).
Suite: baseline da 294 = 493 arquivos, 465 ok, 28 falhas
pre-existentes; Beta 295 = 495 arquivos, 471 ok na rodada
completa + test_beta141_audit (flake) aprovado isolado =
472 equivalentes, 23 falhas todas subconjunto das 28 da
baseline (nenhuma nova); Node 8/8. Conferencia 5x no relatorio.

# Capybara Chess Beta 0.9.0-beta.294 — nome/capa/moldura em tudo + relogio do bot

Relatos do Gabriel (2026-12-13 18:04/18:09/18:13/18:29/18:41/18:54/18:56/19:01/19:06/19:07/19:10/19:12/19:29/19:31/19:36/19:37/19:40/19:49/19:51/19:53). Kids intocado
(so bump de cache), offline preservado, listas honestas
MELHORIAS_500 482/18 e MELHORIAS_300 255/45 (nada fechado no papel).

1. **Relogio do bot devolvia o tempo pensado** (prioridade maxima):
   10+5, bot pensou 10 s, relogio descia a 9:50 e saltava pra
   10:05. Causa: o desconto ignorava o think_ms, tinha teto de
   10 s na parede e teto de 5 s no resgate do /state. Agora
   desconta o maior entre parede e pensamento, sem teto, nos tres
   caminhos (lance normal, primeiro lance, restore) e no resgate
   (espera inteira, bandeira sem incremento salvando). Conta
   provada em todos os ritmos prontos e personalizados:
   novo = anterior - pensado + incremento (10+5 -> 9:55).
2. **Renomear propaga pra tudo**: a causa do "nome velho" era
   telas/payloads exibindo o username cru em vez do display_name
   atual (clube, Bermuda, chat, amigos, partida). Novo
   core/identity.py resolve nome/capa/moldura atuais em lote;
   payloads de clube (membros/lider/chat/desafios/pedidos/extra/
   guerra), ranks, amigos, busca, DM, desafios, notificacoes,
   ao vivo, partida/espectador, replay/PGN, bloqueados/silenciados
   e convites leem a identidade atual. Saneamento idempotente no
   boot (display vazio/espacos, capa fora do formato, apelido de
   clube redundante). Alterar nome/capa/moldura/avatar reflete na
   hora nas telas abertas (refreshIdentityViews), sem relogar.
3. **Capa em todos os lugares**: linhas dos ranks online e
   Bermuda (Bermuda agora lista os jogadores reais), clube
   (membros/lider/desafios/pedidos/rankings internos/guerra/
   torneios/bans/convites), amigos, busca, DM, ao vivo, historico
   do perfil, replay e cabecalhos da partida. Capa e id curto do
   item (nunca base64); id invalido = sem capa.
4. **Moldura tambem na partida**: cabecalhos dos dois jogadores
   (online, bot/Bermuda e espectador) com nome atual, capa de
   fundo da barra e moldura no avatar, atualizando no poll.
5. **Perfil clicavel no clube e na partida**: membro do clube
   (foto/nome), chat/desafios/pedidos/rankings internos do clube
   e os dois cabecalhos da partida (oponente, voce e, no
   espectador, brancas e pretas) abrem o perfil como botao de
   verdade (teclado), modal por cima sem travar relogio/poll.
6. **Voltar ao Menu sempre visivel no pos-partida** (relato
   18:29, regrediu de novo): o botao ja era o primeiro, mas no PC
   o painel lateral rola por dentro e ficava rolado na notacao,
   com o Voltar acima da area visivel; no celular a barra fixa
   guardava a rolagem interna. Agora o fim da partida revela o
   botao, zera as rolagens e o pos-jogo/Voltar ficam grudados no
   topo (sticky) no PC e no celular, em todos os modos/fins
   (todos passam por handleGameOverState). Regressao travada em
   test_beta294_identity.py (ordem, tamanho, sticky, i18n).
7. **Tela de resultado da analise** (relato 18:41): no fim da
   avaliacao, cartao Capybara com precisao por fase (abertura/
   meio-jogo/final + total) dos dois jogadores, performance
   estimada pela precisao (ancoras documentadas, nao muda
   rating), contagem de lances por mineral dos dois lados com
   os icones SVG de forma distinta e descricao de cada mineral
   ao tocar (11 idiomas, ex.: carvao = erro gravissimo).
8. **Missoes em tres areas + missoes do dia** (relato 18:54,
   desenho do Gabriel): Missões (concluida resgatavel sobe pro
   topo) | Missões concluídas (resgatadas saem da principal) |
   Missões do dia (5/dia, poucas moedas, conjunto diferente por
   dia da semana seg-dom, reset diario no servidor
   America/Sao_Paulo, resgate 1x/dia com guarda; progresso so
   por evento real de partida/Estudos/gambitos). PC em 3
   colunas, celular empilhado. Textos nos 11 idiomas.
9. **Reajuste de precos da loja** (auditoria de economia,
   relato 18:56): impressao confirmada. Fontes: missoes unicas
   6.019 no total, missoes do dia ~38/dia, vitoria bot blitz 5,
   PvP blitz 30, conta nova 100. Loja antes: 28 itens, total
   5.700, mediana 190, teto 450 — jogador ativo (~50/dia)
   comprava o teto em ~9 dias e a loja inteira so com missoes.
   Reajuste por faixa (<100 x1,5; 100-199 x2; 200-299 x2,5;
   >=300 x3): total 14.410, mediana 430, teto 1.350
   (banner_grandmaster 450->1.350, frame_crown 400->1.200,
   skin_gold 300->900, banner_pawn 20->30). Saldo de ninguem
   zerado, item comprado nao muda, recompensa ja resgatada
   nao muda retroativamente.
10. **Conquistas em 3 abas** (relato 19:01): Titulos (selos de
    bots, conquistado/bloqueado e como conquista) | Diplomas
    (30 novos de formacao/marcos com raridade e recompensa:
    ABC/Kids/estudos/gambitos/analise/clube/amizades/selos/
    rating; progresso real do servidor, resgate uma vez,
    nomes/descricoes nos 11 idiomas) | Vitrine (fixa ate 3
    selos/diplomas conquistados, exibidos no perfil publico).
    Dados de missoes removidos da tela de Conquistas e contador
    recalculado (selos + diplomas, sem missoes).
11. **Pentacoin** (relatos 19:06/19:07/19:10/19:12/19:29/19:31/19:36/19:37/19:40/19:49/19:51/19:53): moeda rara com simbolo
    P espelhado em gradiente (SVG proprio). Catalogo premium so
    com pentacoin: 10 capas animadas (SVG animado), 10 conjuntos
    de pecas e 10 molduras com animacao constante leve (pausa na
    partida, respeita prefers-reduced-motion) + nome brilhante,
    aura de perfil, slot extra da Vitrine e adesivos de chat
    (sem pay-to-win). Pacotes com dinheiro real prontos mas
    DESLIGADOS (proposta R$4,90=5 ... R$79,90=150); gratis raro
    uma vez: diploma lendario +2, selo Stockfish +3, selo Super
    GM +2; sem conversao de moeda comum. Saldo junto das moedas,
    compra atomica. Conta ADM recebe o catalogo premium completo
    automaticamente (idempotente; resgate do codigo ADM pelo
    Gabriel segue pendente).
12. **Pedido de amizade sem aceite automatico** (relato 19:10):
    causa era o pedido reciproco aceitar sozinho no servidor.
    Agora fica pendente persistido ate aceitar/recusar nas
    notificacoes (guardado no servidor, aparece ao logar).
13. **Presentes com miniatura** (relato 19:12): seletor em grade
    de cartoes com previa real (capa banner, moldura no avatar,
    pecas mini), abas Capas|Molduras|Pecas|Premium, preco com
    moeda; presente premium cobra pentacoin (+1 taxa, estorno na
    mesma moeda). Modal de presente recebido e notificacao com
    a imagem do item.
14. **Pos-partida sem sobreposicao** (relato 19:29): banner de
    resultado antes do historico, no fluxo; pos-jogo nao gruda
    mais inteiro sobre a notacao (so o Voltar ao Menu gruda).
    Relogio do print conferido: historico marca o restante no
    lance; relogio final menor e o tempo pensado ate desistir.
15. **Rating Bermuda contra bot oficial + selo + pesquisa** (19:31/19:36/19:37/19:40/19:49/19:51/19:53):
    bot oficial fora da aba Bermuda nao liquidava rating (classic_mode
    vazio) -- agora vale Bermuda do ritmo (10+5=Rapidas, classe unica
    base+40x incremento). Selo mostra progresso X de 3 vitorias limpas;
    pos-partida explica rating que nao mexeu. Pesquisa de nick nos
    ranks online/Bermuda com posicao e perfil clicavel. Amigos com
    avatar/moldura/capa/nome/rating/online clicavel.
16. **Personalizado so nas duas ocasoes** (19:37): HTML da linha
    removido dos outros modos (entra no DOM so no Desafio por
    Link; convite direto tem o seu no modal). Servidor recusa fora.
17. **Performance/lag** (19:40/19:49/19:51/19:53): pool PostgreSQL ja existia;
    tamanho padrao 10->20, gunicorn 64->32 threads, indices novos
    nas rotas sociais quentes. Local: health 2,5ms, notificacoes
    4,4ms, amigos 4,5ms, rank online 9,3ms, missoes 8,4ms.
    Lag em producao e infra: cada query paga RTT Render<->Neon;
    usar connection string -pooler do Neon e regiao do Render
    perto de Sao Paulo; Render free dorme 15min (~1min p/ acordar).
18. **Calibracao em 3 partidas** (19:49/19:51/19:53), qualquer bot (mesmo bot
    so importa pro selo): K alto nas 3 primeiras por classe,
    expectativa Elo. 400 vs 500: V+128 E+28 D-72; vs 1800/3000:
    V+182 E+82 D-18. Retroativo uma vez no boot: partidas antigas
    contra bot oficial sem liquidacao Bermuda ingressam
    (idempotente, sem moeda). Novo bot Rei da Lagoa (1967,
    selo MD, Guardião da lagoa, falas 11 idiomas).
19. **6 ratings** (19:51/19:53): Bermuda bullet/blitz/rapid (ja era) +
    online bullet/blitz/rapid separados (online_profiles, semeado
    do rating atual sem perder historico; users.rating vira
    espelho legado). Rank online e pesquisa por classe.
20. **Logo nova** (19:53): capivara 3/4 com chapeu amarelo,
    focinho/dente/bochecha, pata segurando peao, casas de xadrez
    ao fundo (static/capybara-icon.svg); icones PWA 48-512 e
    maskable regenerados da mesma arte; favicon/splash/manifest
    usam a mesma logo.
21. Bug achado no caminho: jogos ao vivo/recentes do clube
   perdiam o white_user (comentario engolia a chave na mesma
   linha) e o detalhe quebrava com partida ativa de membro.

Testes novos: tests/test_beta294_identity.py e
tests/test_beta294_clock.py e
tests/test_beta294_analysis.py e
tests/test_beta294_missions.py.

# Capybara Chess Beta 0.9.0-beta.293 — fluidez e carregamento (lista de 6 itens do Gabriel)

Ordem do Gabriel: 1, 2, 3, 4, 5 e 6 por ultimo. Cada item foi
reproduzido antes de corrigir. Kids intocado (so bump de cache),
offline preservado, sem mudanca em relogio/rating/moedas.

1. **Consulta pesada na minha vez**: reproduzido por script —
   `tickTakeback` e `pollFirstMoveState` chamavam `/state` sem
   `history_len`/`history_sig`/`avatar_hash` (historico inteiro +
   avatar base64 a cada 2 s/4 s). Agora usam `pollFetchState(gid)`
   com checagem de `r.ok`; tamanho via `state.history_len` e,
   com `history_unchanged`, historico exibido e o local
   (`currentGameHistory`). `renderDrawUi` nao depende mais de
   `state.history` (`renderTakebackUi` ja nao dependia).
2. **Consulta sem tempo limite**: reproduzido — fetch cru sem
   AbortController; pendurado, `tbBusy` travava empate/voltar
   lance/desistencia. `pollFetchState` aborta em 5 s e o
   `finally` libera `tbBusy` (confirmado por teste).
3. **Fins de partida faltando**: reproduzido — faltavam
   `insufficient_material`, `dead_position`, `seventy_five_moves`,
   `fivefold_repetition`, `threefold_repetition`, `fifty_moves`,
   `aborted` e `finished` (lista do servidor `FINISHED_STATUSES`).
   Cliente usa a lista completa; `aborted` com o mesmo tratamento
   de `applyFirstMoveState`.
4. **FEN apos avanco duplo**: confirmado com chess.js 0.10.2 real
   x python-chess — chess.js grava `e3`, python-chess grava `-`
   quando nao ha captura legal; posicao igual parecia diferente e
   o tabuleiro redesenhava cortando a animacao. Novo
   `samePosition(fenA, fenB)` compara pecas/vez/roque e so conta
   en passant com captura legal (testado: sem captura = igual,
   captura legal = diferente, captura cravada = igual). Usado nas
   4 comparacoes de poll/sync, em `applyServerMoveData` e na
   recuperacao de lance; o FEN do servidor continua sendo
   carregado no `game`.
5. **Tailwind no navegador**: saiu o `cdn.tailwindcss.com`
   (compilava no aparelho e observava o DOM na partida). CSS
   estatico gerado com CLI Tailwind v3.4 sobre `templates/` +
   `static/*.js`, com safelist das 5 classes arbitrarias com
   virgula que o extrator nao captura (config em
   `tools/tailwind.config.js`): `static/capybara-tailwind.css`
   (34 KB), link no fim do head (mesma posicao do CSS injetado
   pelo CDN, cascata igual), no precache obrigatorio do SW e fora
   da CSP. `animate-fade-in` ja era classe morta com o CDN (sem
   config nao gerava regra); segue igual.
6. **Traducoes fora do HTML + gzip**: dicionarios
   (`pagePhrases`/`additionalPagePhrases`/`featurePhrases`, ~995 KB
   com merges) viraram `static/i18n/<idioma>.js` (11 arquivos,
   81-149 KB). Boot carrega ingles (reserva) + idioma ativo antes
   do script principal; troca de idioma baixa o arquivo sob
   demanda e reaplica; os 11 vao no precache opcional do SW
   (troca offline funciona). HTML: 2.209.490 -> 1.022.800 bytes.
   Completude provada por contagem extraida da 292 (en/es/fr
   268+1122; ru/de/hi 268+1122; zh/uk/tr/ar 1246+3) em
   `tests/test_beta293_i18n.py`. Nem o app nem o gunicorn
   comprimiam: gzip no Flask (`core/security.py`) so para texto
   > 1 KB com `Accept-Encoding`, nunca streaming/SSE nem resposta
   ja codificada; HTML sai ~251 KB gzip.

Testes alterados e por que: testes antigos leem os dicionarios do
texto do template. `tests/i18n_fonte.py` reconstroi esse texto a
partir de `static/i18n/` para eles provarem o mesmo conteudo;
contagens historicas foram atualizadas para os valores mesclados
reais (additional +4 1247->1246 sem duplicada, featurePhrases.en
->1122 mesclado, 127 chaves do feature sem additional nos +4,
'Loja de Camarcoins' sem traducao nos +4 cai para o ingles).
`sw_test.js`: shell 8->19 assets (Tailwind + 11 i18n).
`i18n_coverage_test.js` e provas Node (286/289/116/117) carregam
os arquivos i18n. Beta 113/290: comparacao de FEN virou
`samePosition`. Beta 206: CSS gerado fora da auditoria de var().
Betas 212-222: contagem de assets +1 (Tailwind).

Conferencia 5x: (1) diff linha a linha dos patches 1-6;
(2) bordas — history_unchanged vazio, en passant cravado, idioma
offline sem arquivo (mantem reserva), gzip sem Accept-Encoding;
(3) corrida — resposta de poll de partida antiga segue guardada
por gid, troca de idioma reaplica so se ainda for o desejado;
(4) seguranca — CSP sem CDN do Tailwind, gzip nao vaza em
streaming, loader so aceita idioma da whitelist; (5) regressao —
suite completa antes (483/483 + 8 Node), apos item 5 e apos
item 6. Listas honestas sem mudanca: MELHORIAS_500 482/18,
MELHORIAS_300 255/45.

# Capybara Chess Beta 0.9.0-beta.292 — relatos do Gabriel no celular + correcao grave de conta

Gabriel testou a 291 no celular (2026-12-13): Kids perfeito
(intocado, so bump de cache), ABC com bolinhas e conclusao cedo,
tempo personalizado no lugar errado, menu de ritmo cortado, bots
fora da forca anunciada — e erro gravissimo de conta (sem botao de
deslogar/trocar Google; outro e-mail voltava para a mesma conta).

1. **ABC bolinhas**: `finishChapter()` nao limpava `view.selected`
   e o render recalculava os alvos da origem mesmo com o capitulo
   concluido. Agora limpa a selecao ao concluir E nao desenha
   alvos/dica quando `done` (defesa em profundidade).
2. **ABC exercicio completo**: passos = movimentos da demonstracao.
   Torre d1-d5-h5, cavalo g1-f3-e5, dama d1xh5-h8 e rei e1-e2-f2 em
   2 passos (status "Passo X de Y: continue..." nos 11 idiomas,
   bolinhas da casa atual, erro nao avanca, so conclui no ultimo).
   Peao/bispo/relogio seguem 1 lance (casas do meio eram caminho da
   animacao; fatiar ensinaria errado). IDs/progresso inalterados.
3. **Tempo personalizado SO em desafio** (correcao do Gabriel: nao
   e "tambem", e somente convite direto ou link). Cliente: linha
   personalizada so no link, reset ao sair dele, modal novo no
   convite direto com ritmos prontos + personalizado, convidado ve
   "Ritmo: ..." antes de aceitar. Servidor recusa personalizado em
   bot/Bermuda/fila/clube (criar e aceitar legado)/restore
   (`is_preset_time_control`); direto e link aceitam e a partida
   nasce com o ritmo. Revanche PvP herda o ritmo do convite
   original (extensao do mesmo acordo, sempre amistosa).
4. **Menu de ritmo cortado**: dropdown abria sempre para baixo,
   atras da bottom nav e clipado por `overflow-x:hidden` dos
   ancestrais. Agora mede o espaco (reservando a nav), abre para
   cima quando nao cabe, teto dinamico com rolagem propria contida
   e ancestrais com `overflow-x:clip`. Vale p/ ritmo, cor e idioma.
5. **Forca dos bots (causas raiz)**:
   - Producao (Docker bookworm) tem Stockfish 15.1 com UCI_Elo
     maximo 2850; pedir 3000 levantava EngineError e o Fish/slider
     acima de 2850 nunca calculava lance. Agora o configure respeita
     min/max reais do binario (clamp 1320->1350 no SF 15.1; acima do
     maximo vira forca total) e 3000 e forca total sempre (teto
     real, sem cap escondido).
   - Escolher bot nao sincronizava `preMatchBot*`: iniciar por
     Partidas mandava o bot velho (tela Fish 3000, payload 500).
     Selecao agora sincroniza na hora; slider diferente do bot
     bonus vira personalizado (antes era ignorado em silencio).
   - Bot fraco jogava forte demais (benchmark ACPL 500=115,
     1000=50, 1250=48, com 1250 acertando mais que o 1400). Novo
     modelo: amostragem por perda em cp (softmax, temperatura
     caindo com o rating) + cauda de blunder ponderado. Benchmark
     mesma bateria (16 posicoes, SF 17.1, 80 lances/rating):
     500 ACPL 136, 1000 71, 1250 42, 1400 34, 1800 26, 2200 19,
     2500 20, 2850 16, 3000 forca total. Monotonico no geral
     (2200/2500 dentro do ruido); nao e Elo medido contra humanos.
6. **GRAVE — deslogar/trocar conta Google**: causa raiz de voltar
   para a mesma conta era `prompt=select_account` so no vinculo;
   deslogado, o Google reusava em silencio a conta do navegador.
   Agora o seletor de contas e forcado sempre (login e vinculo).
   Botoes grandes "Sair da conta" e "Trocar de conta do Google"
   em Configuracoes > Seguranca da conta (11 idiomas). Trocar =
   logout real no servidor (invalida sessao/remember, CSRF) +
   limpeza do estado do cliente + seletor Google. Apos logout
   manual nao ha auto-login. Teste com duas contas Google
   simuladas (mock, sem credencial real) prova isolamento.

7. **CI vermelho (run #41 da 291, etapa pip-audit + SBOM)**:
   Pillow 11.3.0 tinha 76 vulnerabilidades conhecidas. Atualizado
   para 13.0.0 (ultima estavel, wheels cp314 conferidas, uso de
   avatar/miniatura compativel), lock regenerado com hashes
   (scripts/generate_lockfile_hashes.py) e check_lockfile ok.
   pip-audit local: "No known vulnerabilities found", exit 0.
   Warning Node 20: actions repinadas por SHA em versoes node24
   (checkout v7.0.1, setup-python v7.1.0, upload-artifact v7.0.2,
   codeql v4.39.6; SHA e runtime conferidos na API/raw do GitHub
   em 2026-12-13; inputs usados seguem existindo).

Conferencia 5x (evidencia): (1) diff linha a linha pegou
opponent_country sobrescrito no bonus personalizado e 2 checks
estruturais errados no teste novo; (2) borda/corrompido: rating
lixo, UCI_Elo fora da faixa, ritmo legado de clube, erro no ABC;
(3) corrida/transacao: trava anti-duplo-envio no convite, logout
aguardado antes do seletor Google; (4) permissoes/seguranca:
servidor recusa personalizado fora de desafio, identidade so por
sub, dados isolados entre contas; (5) regressao: suite completa
Python + Node verde (ver REQUISITOS). Listas honestas sem mudanca:
MELHORIAS_500 482/18, MELHORIAS_300 255/45.
Finalizacao (CI/offline): diff so pins/workflows/docs; borda
Pillow 13 miniatura PNG/JPEG/WebP + truncado recusado; hashes do
lock conferidos por download --require-hashes; seguranca
pip-audit exit 0 e SHA das actions conferidos na API; regressao
suite completa 483/483 + 8 Node + pytest 4/4. Offline: shell
capybara-beta-shell-v292, Kids/ABC no precache, sw_test verde.

# Capybara Chess Beta 0.9.0-beta.291 — checklist do Claude, item por item

Gabriel cobrou fazer exatamente tudo que o Claude diagnosticou.
Auditoria contra a Beta 290, corrigindo o que faltava:

1. **Kids vazio (causa raiz do Claude, NAO estava na 290)**: em 7
   idiomas (pt/en/es/fr/ru/de/hi) bispo/dama/rei/xeque/mate/livre
   estavam FORA de `lessons` em capybara-kids.js; o mapa quebrava
   ao abrir. Aninhamento corrigido; teste Node carrega a estrutura
   e prova 11 idiomas x 9 fases dentro de lessons.
2. **Camargo**: guia corpo inteiro (boina + camiseta azulada) ja
   existia; avatar do bot refeito com enquadramento de busto.
3. **ABC**: capitulo 1 com posicao inicial (32 pecas, ja na 290) +
   largura min(100%,520px) sem cortar a coluna h + numeros 1-8.
4. **Ouvir**: toggle (290) + fila encadeada uma frase por vez e
   atraso pos-cancel (Android), ABC e Kids.
5. **Voltar**: topo do curso + Estudos no Kids/ABC (confirmado).
6. **Login**: retry /auth/me, so 401/403 encerra (confirmado).
7. **Guia capivara escondida**: textos do popup global nos idiomas,
   fala da Capivara Carinhosa e traducoes de gambito viraram Camargo.
8. **Cache**: service worker e ?v= em beta291.

# Capybara Chess Beta 0.9.0-beta.290 — bugs do teste real na 289

Relatos de Gabriel testando a 289 no PC e no celular (2026-12-13),
corrigidos com causa raiz reproduzida no codigo:

1. **Delay do mate (~30 s, relogio do bot descendo)**: o cliente nao
   reconhecia o mate local e a resposta do lance terminal pagava a
   liquidacao inteira (missoes: 102 INSERTs + ~10 SELECTs em
   round-trips Render<->Neon) dentro da transacao; o abort de 9 s
   reenviava o /move atras da trava. Agora: relogio congela no
   terminal local, recuperacao terminal so consulta estado, abort
   de 20 s no lance terminal e missoes em lote (1 INSERT com VALUES
   + 1 SELECT de prefetch).
2. **Pecas do perdedor caindo**: era 0,9 s escondida atras do overlay
   da espada (2,8 s). Agora 1,9 s escalonado por peca, comecando
   depois da espada; skip_animation pula; reduced-motion mantido.
3. **Forca dos bots (Fish 3000 jogando como aleatorio)**: modo rapido
   buscava 1 ms com relogio <= 20 s e qualquer falha do Stockfish
   caia em lance aleatorio silencioso. Agora piso de busca por faixa
   (250/120/30 ms), bot forte nunca joga aleatorio (503/resgate),
   timeout de protocolo com margem sobre a busca, sono limitado
   pelo relogio, UCI_Elo antes do LimitStrength e Skill Level
   resetado no pool. Forca anunciada = UCI_Elo real por faixa;
   calibracao fina segue item 350 aberto.
4. **Precisao das pretas (80% levando mate em 12)**: desconto duplo
   em posicao perdida, forcado nao jogado fora da media, peso
   invertido e harmonica fraca. Agora perda bruta com pisos de mate
   (mineral segue na efetiva), forcado so sai se jogado, peso minimo
   p/ perda grande, mate sofrido em 1 pesa 35% e 50/50
   aritmetica/harmonica. PRECISION_VERSION 88. Partida virou caso
   fixo no benchmark (heuristica: brancas 100, pretas 74,6; em
   producao o Stockfish baixa mais os lances triviais).
5. **Nick antigo no PGN**: replay usa display_name atual (LEFT JOIN
   com fallback p/ bot/conta excluida); payload ganha *_display sem
   quebrar a comparacao por username.
6. **Voltar ao Menu sumido no fim**: o botao existia desde a Beta 36,
   mas o modo foco escondia o painel, o tablet nao tinha barra fixa
   e o desktop cortava o fundo do painel. Fim de partida sai do
   foco, barra fixa ate 1023px, painel desktop rola por dentro e a
   seta ganhou traducao zh/uk/tr/ar.
7. **Pooler do Neon**: host -pooler nao recebe mais options de
   startup (statement_timeout derrubava o boot); direta mantem tetos.
8. **Lista de idiomas cortada no celular**: overflow hidden do
   cabecalho cortava a lista (so o 1o idioma aparecia). Cabecalho
   visivel, lista com teto de 70dvh + rolagem, alvo de 44px e
   fecha ao tocar fora.
9. **ABC sem pecas (capitulo 1)**: a posicao era vazia por desenho;
   agora mostra a posicao inicial completa, centralizada como no
   online (mesmo CSS/offsets).
10. **Botao Ouvir nao parava**: virou toggle de verdade no ABC e
    no Kids (segundo toque cancela a fala, botao mostra Parar +
    aria-pressed, stop traduzido nos 11 idiomas).
11. **Modo Kids vazio**: falha/lentidao do script era silenciosa e
    sobrava so o cartao. Agora mostra Carregando e, em erro,
    mensagem + Tentar de novo (idem ABC).
12. **Sem voltar aos cursos**: voltar existia so embaixo do
    tabuleiro. Agora tem botao visivel no topo do gambito e do
    puzzle, e voltar aos Estudos no indice do ABC e no mapa Kids.
13. **Login Google repetido ao recarregar**: cookies estavam certos
    (sessao 30d + remember 180d, __Host-/Secure); o /auth/me
    desistia na primeira falha (servidor acordando no Render free)
    e a tela pedia login com cookie valido. Agora tenta de novo
    com espera crescente; so 401/403 definitivo encerra.
14. **Guia errado + bot Camargo sem avatar**: a capivara ainda era
    a guia no gambito, na bolha e no Kids, e o avatar do bot
    Camargo era uma capivara de coroa. Agora tudo e o bonequinho
    azul de boina (static/camargo-guide.svg + avatar refeito).

Contagens inalteradas (nenhum item de lista fechado nesta beta):
MELHORIAS_500 482/18, MELHORIAS_300 255/45. Evidencia:
tests/test_beta290_bugs.py + benchmark --strict (328 casos + partida).

# Capybara Chess Beta 0.9.0-beta.289 — PACOTE FINAL ÚNICO

Pedido de Gabriel em 2026-12-13: todos os requisitos de uma vez só, um arquivo final (sem beta a beta). Construído a partir da Beta 288 em três lotes paralelos (A/B/C) fundidos, com conferência 5x em cada modificação e decisão racional delegada registrada item a item.

**Contagem honesta final: MELHORIAS_500 482 feitos / 18 abertos** (20 fechados neste pacote: 91, 110, 120, 127, 141, 174, 202, 203, 204, 224, 262, 275, 312, 321, 335, 339, 352, 388, 411, 497). **MELHORIAS_300 255 feitos / 45 abertos** (1 fechado: 182; parciais 137/300). Item 500 avançou em fatias provadas e segue aberto no restante documentado.

Restam abertos, sem fechar no papel: 9 (MFA/passkey/recuperação — produto grande), 16/21 (CAPTCHA fora de escopo por decisão de Gabriel), 24 (sessão 180d — decisão de produto), 40 (ALLOWED_HOSTS em produção — dono), 50 (COEP quebraria CDN), 57 (build Tailwind — redesenho), 94/413 (pin apt Stockfish — frágil por natureza), 206/207/215 (FK/CHECK/migrações de esquema — exige PostgreSQL real e plano de migração testado), 227/238 (enumeração pública — fechar muda a experiência), 350 (calibração UCI_Elo — sem binário Stockfish nesta VM; sonda pronta em tools/calibrate_uci_elo.py), 382 (backup/restore PostgreSQL no provedor — dono), 473 (extrair i18n do HTML por idioma — redesenho arriscado sem teste em aparelho), 500 (restante: schema/timer de Estudos, cache de gambitos, dvh/z-index fora do ensino, globais onclick/CSP, helpers duplicados). Na MELHORIAS_300 restam 45 de redesenho estrutural (arquivo único, init_db/create_app, duplicações, CSP/Tailwind, comentários históricos, performance estrutural), documentados item a item.

Detalhe de cada lote nas seções abaixo. Pendências de Gabriel: push/deploy deste pacote, DATABASE_URL PostgreSQL no Render, código ADM (16+ caracteres), teste em aparelho real.

- Volta dos juizes (mesma 357/358): nome completo Super GM Camargo
  tambem em imersao/estudos (varredura no teste), Camargo latino em
  ru/uk, tutorial/ajuda mandam para o botao Engine, folha Engine
  mostra cor/ritmo atuais; conformidade: sem atalho age_band sem
  data, crianca nao se promove com {} + age_band, aceite exige
  versao declarada igual a vigente (front sempre envia), reaceite
  da conta de crianca com PIN do responsavel e modal suprimido com
  trava Kids ligada (cobra apos desbloquear).

## Pacote final — Lote A: itens 497, 91 e 411 fechados; 350 bloqueado sem Stockfish na VM

MELHORIAS_500 nesta copia: 3 fechados no lote A (497, 91, 411) — 465 feitos / 35 abertos (contagem final do pacote a reconciliar na fusao dos lotes).
MELHORIAS_300: sem mudanca no lote A — 254 feitos / 46 abertos.

- Avisos do servidor no seu idioma, completo (item 497 fechado): todas as mensagens de erro/aviso do servidor agora aparecem traduzidas nos 10 idiomas nao-portugueses — o restante que caia no portugues (conta/clube/desafio/guerra/enquete invalidos, "entre na sua conta para...", permissoes de lideranca, sessoes, senhas) foi traduzido, incluindo mensagens com numero/nome no meio ("Voce ja tem 5 convites pendentes", "Rating minimo de 1200 necessario", "Voce entrou no clube X!"), que o cliente traduz pelo modelo com o valor preservado. Erros HTTP e motivos de encerramento da partida (xeque-mate, empates FIDE, tempo esgotado) tambem entraram. Faltas: 236/296 -> zero nos 10 idiomas.
- Instalacao verificada por hash (itens 91/411 fechados): o lockfile agora traz a assinatura sha256 de todos os arquivos de cada dependencia; CI e Docker instalam com --require-hashes e recusam arquivo trocado. Vale no Python 3.12 e no 3.14 do deploy.
- Item 350 segue aberto, sem fingir: a calibracao empirica da forca do Stockfish nao roda nesta VM porque nao ha binario Stockfish nela; a sonda existe (tools/calibrate_uci_elo.py) e deve rodar onde ha Stockfish (CI/deploy), registrando a ancora para fechar.
- Evidencia: tests/test_beta289_final_a.py (runtime real do tradutor em 12 casos x 10 idiomas, lock/hashes, bloqueio do 350) + gates tests/test_beta286_i18n.py e tests/test_beta289_i18n.py com faltas zero + pip install/download --require-hashes provados (3.12 e selecao cp314).
- Sem bump de versao (beta289), sem CSS tocado (regra do toast em modo foco preservada), backend intocado.
## Pacote final — Lote B (backend): 11 itens fechados

MELHORIAS_500: 11 fechados — 473 feitos / 27 abertos (itens 110, 141,
174, 202, 203, 204, 224, 262, 321, 352, 388).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Motor protegido no agregado (204): analise de partida/posicao e dica pagam um orcamento global somando todas as contas (alts nao saturam mais os slots); cache nao paga, partida nao entra, e a analise reserva sempre 1 slot p/ o lance do bot.
- Relogio do bot honesto (110): fila do motor + busca saem inteiras do relogio do bot (antes o desconto parava em ~5 s e o excedente era presente); teto de sanidade de 10 s p/ pane do servidor nao flagrar o bot.
- Link de desafio (141, decisao registrada): bearer mantido de proposito (compartilhar o link e o produto), com id de 96 bits, validade de 1 dia, cancelamento pelo criador e, agora, bloqueio social barrando o join por link.
- Senha de clube (224): senha nova exige 8+ caracteres (criar/trocar); clube antigo com senha curta segue entrando com ela, sem invalidar ninguem.
- Desafio direto (262, decisao registrada): sem faixa de rating forcada entre amigos (amistoso, nao vale rating; destinatario ve o ritmo e aceita/recusa); ritmo limitado pela forma canonica.
- Fila ranqueada (174): join sem trava global no Postgres (escopo do jogador; claim guardado + trava do par mantem a seguranca).
- Boot mais leve (202): selos nao varrem partidas quando nao ha selo e a agregacao so conta detentores; cura de cargo de clube so grava divergente.
- Heartbeat ocioso (203/388): sem atividade e sem partida/desafio/revanche, nao toca o banco (Postgres pode dormir/scale-to-zero); com partida ativa, segue gravando e o congelamento pos-queda nao muda.
- Guerra de clubes (321): candidatas contam meios-lances no SQL sem trazer/parsear o historico JSON; partida ja pontuada nem volta como candidata.
- Analise sem contencao (352): threads/hash adaptativos ao pool (agregado <= 2 threads e <= 64 MB de hash nos 512 MB).
- Evidencia: tests/test_beta289_final_b.py (banco descartavel) + amostra de regressao (beta56/72/130/133 parcial/137/138/145/159/284, time_controls, online_features, persistence). Conferencia 5x registrada em REQUISITOS.md. Sem frontend/CSS tocado (regra do toast preservada); mensagens novas reusam texto ja traduzido + error_code.

## Rodada continua — item 497 parcial: mensagens do servidor traduzidas, fatia 1 (Lote A)

MELHORIAS_500: 0 fechados — 462 feitos / 38 abertos (item 497 avancou).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Avisos do servidor no seu idioma (fatia 1): 40 mensagens de erro/aviso do servidor (partida encerrada, autenticacao necessaria, senha invalida, clube nao encontrado, analise cancelada etc.) agora aparecem traduzidas nos 10 idiomas nao-portugueses, em vez de cairem no portugues. Restam 236 mensagens para as proximas fatias; o item 497 segue aberto ate zerar.
- Evidencia: tests/test_beta289_i18n.py (40 x 10 traducoes reais, numeros preservados, faltas exatas travadas em 236/296) + base do tests/test_beta286_i18n.py baixada de 276/336 para 236/296.
- Versao beta289 (config, SW shell-v289 + precache, assets ?v=beta289). Sem CSS tocado (regra do toast em modo foco preservada); backend intocado fora o APP_VERSION.

## Pacote final — Lote C (economia/anti-cheat) + fila Kids/ABC + MELHORIAS_300 seguros

MELHORIAS_500: 6 fechados neste lote — 468 feitos / 32 abertos nesta copia (120, 127, 275, 312, 335, 339; 500 parcial).
MELHORIAS_300: 1 fechado — 255 feitos / 45 abertos nesta copia (182; 137 e 300 parciais).
Decisoes de produto tomadas pela delegacao de Gabriel (mais racional/melhor UX), registradas em cada item.

- Fila ranqueada so com ritmos prontos (120): ritmo personalizado obscuro era canal privado para contas combinadas se encontrarem valendo rating; custom segue contra bot, link e desafio direto.
- Selo sem farm de sessao (127): analise externa e indetectavel; no maximo 2 vitorias por dia contam para o selo, que passa a exigir vencer em 2+ dias.
- Desafio de clube sem torneira ranqueada (275): ranqueado so em ritmo pronto e ate 3 partidas do par/dia; depois a partida nasce amistosa, sem recusar o jogo.
- Amistoso de clube sem recompensa (312): guerra amistosa nao paga XP nem trofeu e nao consome a janela da guerra valendo.
- Estudos em massa barrado (335): teto diario de 400 IDs novos e 150 ':fast' por 24h; progresso legitimo nao se perde, sincroniza no dia seguinte.
- Bermuda sem escolher o mais fraco (339): bot sorteado nunca mais de 400 abaixo do jogador; rerrolar nao desce a escada.
- Kids/ABC: pecas com o alinhamento fino do tabuleiro online (casa inteira + offset por peca); botao Ouvir com narracao no ABC nos 11 idiomas (voz/ritmo do Kids); assets de ensino no precache offline; progresso (estrelas/checks) sincronizado na conta com whitelist no servidor; tela nao rola sozinha ao carregar o ranking Bermuda nem quando o adversario propoe empate.
- Evidencia: tests/test_beta289_final_c.py + areas tocadas (learning/clubes/estudos/fila/selo) + node --check/SW. Sem mensagem nova do servidor; regra do toast em modo foco preservada.

# Capybara Chess Beta 0.9.0-beta.288

## Rodada continua — item 56 fechado: bibliotecas de CDN com assinatura (Lote A)

MELHORIAS_500: 1 fechado — 462 feitos / 38 abertos (item 56).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Bibliotecas do tabuleiro com selo de autenticidade: o chessboard.js (tabuleiro), o chess.js (regras) e o confetti (comemoração) carregavam sem assinatura; agora os 4 arquivos têm SRI (sha384) + crossorigin — o navegador confere o conteúdo baixado e recusa qualquer arquivo trocado no meio do caminho. Os hashes foram reconferidos contra o CDN ao vivo nesta rodada.
- Revisão de versões antigas documentada: confetti 1.9.4 já é a versão atual; chessboardjs 1.0.0 é a única publicada (migrar ao sucessor chessboard2 é redesenho de tela, fora de rodada segura); chess.js 0.10.2 segue pinado porque a versão nova 1.x muda toda a forma de usar a biblioteca (migração = redesenho do front). Detalhes em SEGURANCA.md, Nota Beta 288.
- Sonda de calibração do Stockfish (item 350, parcial): novo tools/calibrate_uci_elo.py joga partidas casadas entre níveis de força limitados e um adversário comum para medir o espaçamento real. A primeira sonda (contra Stockfish ilimitado) saturou 0/8 em todos os níveis — placar sem informação; o desenho corrigido usa adversário fixo no meio da faixa. O item 350 segue aberto até a calibração completa.
- Evidência: tests/test_beta288_cdn_review.py.
- Versão beta288 (config, SW shell-v288 + precache, assets ?v=beta288). Sem CSS tocado (regra do toast em modo foco preservada byte a byte); backend intocado fora o APP_VERSION.

# Capybara Chess Beta 0.9.0-beta.287

## Rodada continua — item 470 fechado: tradutor sem varrer o documento inteiro (Lote A)

MELHORIAS_500: 1 fechado — 461 feitos / 39 abertos (item 470).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Troca de idioma mais rapida: o tradutor da pagina agora pula as telas ocultas inteiras de uma vez (antes ele visitava cada pedacinho de texto para descartar um a um) e, se nenhuma tela estiver visivel, nao varre mais o documento todo — cada tela se traduz sozinha quando aparece, como os modais ja faziam.
- Presente no seu idioma: a tela de abertura do presente era o unico modal que abria sem traduzir e ficava em portugues em qualquer idioma; agora traduz na abertura.
- Evidencia: tests/test_beta287_perf.py + node --check no JS estatico e no bloco inline.
- Versao beta287 (config, SW shell-v287 + precache, assets ?v=beta287). Sem CSS tocado (regra do toast em modo foco preservada byte a byte); backend intocado fora o APP_VERSION.

# Capybara Chess Beta 0.9.0-beta.286

## Rodada continua — item 497 parcial: datas e numeros no formato do idioma (Lote A)

MELHORIAS_500: 0 fechados — 460 feitos / 40 abertos (item 497 parcial com nota da Beta 286).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Datas das partidas no seu idioma: o historico do perfil e a tela de replay mostravam a data crua do servidor (2026-12-13). Agora passam pelo formatador Intl do idioma escolhido (13 de dez. de 2026 em portugues, Dec 13, 2026 em ingles, 13.12.2026 em alemao); data invalida some da linha em vez de mostrar numeros crus.
- Numeros no formato do idioma: partidas/vitorias/empates/derrotas do perfil e o saldo de Camarcoins (cabecalho e loja) agora usam separadores do idioma escolhido.
- Trava de traducao reforçada: o teste de cobertura i18n do CI agora cobre os 10 idiomas sem portugues (antes eram 6) e exige traducao de verdade em chines, ucraniano, turco e arabe — o fallback em ingles nao conta mais como traduzido.
- Trava anti-regressao das mensagens do servidor: auditoria contou 386 mensagens distintas; 276 ainda nao tem traducao e seguem em portugues (com aviso no console). O novo teste reprova se esse numero crescer; traduzir essas 276 em fatias e o que falta para fechar o item 497 de vez.
- Evidencia: tests/test_beta286_i18n.py + gate Node (310 frases x 10 idiomas).
- Versao beta286 (config, SW shell-v286 + precache, assets ?v=beta286). Sem CSS tocado (regra do toast em modo foco preservada byte a byte).

# Capybara Chess Beta 0.9.0-beta.285

## Rodada continua — item 416 fechado: assinatura nos assets SVG originais (Lote A)

MELHORIAS_500: 1 fechado — 460 feitos / 40 abertos (item 416).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Assinatura anti-copia nos assets originais do projeto (item 416): os 41 SVG criados pelo Capybara Chess (25 avatars, 15 banners e o icone do app) agora carregam, embutidos no proprio arquivo, um bloco <metadata> com criador/direitos "Capybara Chess" e um comentario de origem no topo. Quem copiar um avatar ou banner carrega junto a prova de origem do jogo.
- Nada visivel muda na tela — de proposito: avatar aparece pequeno no perfil e uma marca d'agua legivel ali seria ruido que polui a interface (a SEGURANCA.md aceita "marca d'agua/assinatura discreta nos assets originais"). Os desenhos continuam pixel a pixel iguais; so entraram o comentario e o bloco de metadados, que nao renderiza.
- Pecas e skins NAO foram assinados: derivam do conjunto padrao cburnett (Colin M. L. Burnett), mantem a licenca original deles e nao devem carregar autoria do Capybara. O novo gate scripts/check_asset_signatures.py reprova os dois lados (original sem assinatura; peca/skin assinada), valida o XML de cada original e roda no CI a cada push; asset original novo entra com `python scripts/check_asset_signatures.py --write`.
- Evidencia: tests/test_beta285_asset_signature.py (41 originais assinados e XML validos, 168 de terceiros limpos, --write idempotente, gate no CI, NOTICE.md atualizado com a regra).
- Versao beta285 (config, SW shell-v285 + precache, assets ?v=beta285). Sem CSS tocado (regra do toast em modo foco preservada byte a byte) e nenhum comportamento do jogo mudou.

# Capybara Chess Beta 0.9.0-beta.284

## Rodada continua — item 219 fechado: matriz farm/oraculo/relogio/analise/selo/restore (Lote A)

MELHORIAS_500: 1 fechado — 459 feitos / 41 abertos (item 219).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Matriz unica do item 219 (tests/test_beta284_lote_a.py, 28 checagens HTTP/SQL verdes): anti-farm do par com fator decrescente (0-2 liquidacoes/24h integral, 3-5 metade, 6+ um quarto, contagem podre vale 0) e contagem real no banco; zero repetido (liquidar a mesma partida duas vezes gera 2 registros, 1 por jogador, e ratings iguais); anti-oraculo (conta alternativa recebe 409 ao analisar posicao de partida ativa alheia, sem janela LIMIT 200); analise pura sem 500 (categorize_time_control e expected_white com texto/None e mate gigante); selo (so vitorias assistidas revoga, vitorias limpas mantem); restore (primeiro 200, segundo 409 com partida ativa, exatamente 1 restaurada ativa); relogio (claim_timeout da bandeira do bot paga moedas uma vez, repetir nao duplica); resign/empate (desistir contra rei pelado vira empate pago uma vez, repetir nao duplica; cancelar proposta de empate contra bot nao consome proposta nem encerra).
- Nenhum comportamento do jogo mudou nesta rodada: e fechamento de item de teste com a prova consolidada dos caminhos que ja estavam corrigidos nas auditorias das Betas 52-87/161.
- Versao beta284 (config, SW shell-v284 + precache, assets ?v=beta284). Sem CSS tocado (regra do toast em modo foco preservada byte a byte).

# Capybara Chess Beta 0.9.0-beta.283

## Rodada continua — item 421 fechado: bateria PostgreSQL ampliada no CI (Lote A)

MELHORIAS_500: 1 fechado — 458 feitos / 42 abertos (item 421).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Bateria PostgreSQL de verdade no CI (item 421): antes só o test_persistence rodava contra o PostgreSQL real — tradutor SQLite→PostgreSQL e pool de conexões só eram exercitados no SQLite, onde SQL quebrado pelo tradutor passa despercebido. Agora o passo "PostgreSQL test battery (500#421)" roda test_persistence + test_beta54_audit + test_beta58_audit + smoke_api contra o serviço PostgreSQL, cada suite começando do schema vazio (DROP/CREATE SCHEMA public via psycopg2, já dependência do projeto) e sob coverage --parallel-mode, alimentando o mesmo gate da Beta 282.
- Suites conferidas antes de entrar na bateria: o SQL direto dos testes beta54/beta58 é só entrada da função pura translate_sql (nada de PRAGMA/julianday executado pelo teste); a execução real contra o PG exercita tradutor e pool pelo código do app.
- Evidência: tests/test_beta283_pg_ci.py (estrutural: bateria nomeada, reset de schema, gate da 420 intacto), YAML parseado e script do passo validado com bash -n. Ressalva honesta: não há PostgreSQL nesta VM — a primeira execução real da bateria é no CI após o push do Gabriel, mesma ressalva da Beta 282.
- Versão beta283 (config, SW shell-v283 + precache, assets ?v=beta283). Sem CSS tocado (regra do toast em modo foco preservada).

# Capybara Chess Beta 0.9.0-beta.282

## Rodada continua — item 420 fechado: coverage gate + pytest no CI (Lote A)

MELHORIAS_500: 1 fechado — 457 feitos / 43 abertos (item 420).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Coverage gate de verdade no CI (item 420): cada suite roda como processo isolado com DATABASE_PATH descartável sob `coverage run --parallel-mode`; o CI combina tudo e impõe o `fail_under=85` do pyproject no `coverage report` — abaixo do limiar, o job falha. Medido localmente: passada completa de 343 suites sob coverage em 1310s, cobertura combinada de 87% (11209 statements, fonte xadrez/blueprints/core). O gate foi provado mordendo: limiar 90 reprova sobre os dados medidos, 85 passa.
- Exceção com medida: as 127 suites de avaliação (test_*_eval.py) rodam plain no mesmo loop — a bateria da heurística leva 3,8s plain mas mais de 120s sob o tracer nesta VM; as demais suites sobem só ~1,1–1,6x sob coverage (medido em 3 suites).
- pytest configurado no pyproject (testpaths/python_files/pythonpath) e provado no CI com o teste novo em função tests/test_beta282_coverage_gate.py; as suites históricas seguem como processos isolados (desenho da Beta 138: importar o app no pytest tocaria o banco padrão). Timeout do job do CI 30→60 min pelo overhead medido.
- Versão beta282 (config, SW shell-v282 + precache, assets ?v=beta282). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.281

## Rodada continua — benchmark ampliado (320->328) + fatia 42 dos +4 idiomas (guardas do personality inteiro e do indice de pagePhrases)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre branca toma peao pendurado fileira 5 coluna a cp 500, dama branca toma cavalo pendurado fileira 6 coluna c cp 900, peao branco toma torre pendurada fileira 6 coluna e cp 100, bispo preto toma peao pendurado diagonal longa KB insuficiente cp 0, mate em 1 Rd8# fileira 8, cavalo branco toma dama pendurada fileira 4 KN insuficiente cp 0, peao preto toma bispo pendurado fileira 3 coluna d cp -100 e torre preta toma dama pendurada coluna e cp -500); --strict 328/328, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (bispo h1a6 fora da diagonal ilegal, peao em h7 em vez de h6 na montagem do bispo — geometria corrigida e o caso entrou de verdade —, promocao gxh8=N com bonus posicional 820 em vez do material redondo, promocao gxh8=D que vira mate em 2 e promocao a8=D sem rei preto valido — nao eram bug provado).
- Fatia 42 dos +4 idiomas (zh/uk/tr/ar): (a) o botSpeak guardava o sub-mapa (personality.start?.), mas personality em si vinha de botPersonality() sem guarda — se a funcao devolvesse undefined, a fala derrubaria a partida com TypeError; agora personality?.start?. e personality?.catch?. (mesmo padrao da fatia 41). (b) o translateStaticPage substituia o texto por pagePhrases[trimmed][languageIndex] guardando so o mapa: uma entrada mais curta que o indice inseria a string 'undefined' no DOM; agora a troca so acontece com o valor presente. Hoje os 12 bots (start+catch) e os 5 eventos (hurt/thinking/win/lose/draw) seguem completos nos 11 idiomas, provado no teste novo — sem mudanca visual. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta281 (config, SW shell-v281 + precache, assets ?v=beta281). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.280

## Rodada continua — benchmark ampliado (312->320) + fatia 41 dos +4 idiomas (guarda do sub-mapa nas falas dos bots)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre branca toma cavalo pendurado fileira 2 coluna d cp 500, dama preta toma bispo pendurado coluna h cp -900, cavalo branco toma peao pendurado fileira 7 KN insuficiente cp 0 com xeque, peao preto toma cavalo pendurado fileira 3 cp -100, bispo branco toma peao pendurado diagonal curta KB insuficiente cp 0, promocao bxa1=D preta capturando torre cp -900 com xeque, mate em 1 Qxg7# com o bispo defendendo na diagonal longa e cavalo preto toma torre pendurada fileira 3 KN insuficiente cp 0); --strict 320/320, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (mate de Qxg7 montado com o bispo na fileira errada — python-chess confirma so xeque e o rei captura a dama; geometria corrigida para c3 e o caso entrou de verdade —, peao preto capturando para tras ilegal e Qxh7 com recaptura gratis do rei, cp 0 certo — nao eram bug provado).
- Fatia 41 dos +4 idiomas (zh/uk/tr/ar): o botSpeak acessava personality.start, personality.catch e botEventLines.thinking sem guardar o sub-mapa inteiro — um bot ou evento futuro sem start/catch/thinking derrubaria a fala com TypeError no meio da partida. Agora os tres acessos usam ?. com fallback vazio (mesmo padrao das fatias 37/38). Hoje os 12 bots (start+catch) e os 5 eventos (hurt/thinking/win/lose/draw) estao completos nos 11 idiomas, provado no teste novo — sem mudanca visual. Conferido e OK sem alteracao: os acessos languageIndex das duas funcoes de pagina seguem guardados a jusante (pagePhrases?.[index] com undefined cai para o ingles/fonte). O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta280 (config, SW shell-v280 + precache, assets ?v=beta280). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.279

## Rodada continua — benchmark ampliado (304->312) + fatia 40 dos +4 idiomas (guarda por chave na bandeira do perfil)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre branca toma peao pendurado fileira 7 coluna d cp 500, peao preto toma peao branco pendurado fileira 5 cp -100, bispo preto toma peao branco pendurado diagonal curta KB insuficiente cp 0, cavalo preto toma peao branco pendurado fileira 5 KN insuficiente cp 0, promocao a1=C preta corrida KN insuficiente cp 0, dama branca toma cavalo pendurado fileira 1 coluna c cp 900, peao branco toma bispo preto pendurado fileira 4 cp 100 e dama preta toma peao branco pendurado fileira 8 com xeque cp -900); --strict 312/312, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (Qxg1 com recaptura de graca do rei, peao preto capturando para tras ilegal, mates de torre montados que python-chess confirma nao serem mate, Rh1 com recaptura da torre e Nxd6 KN insuficiente — nao eram bug provado).
- Fatia 40 dos +4 idiomas (zh/uk/tr/ar): a bandeira do perfil usava so a guarda do mapa inteiro e consumia 5 chaves (label, linked, refresh, unlinked, note): um idioma futuro com mapa parcial mostraria 'undefined' nesses textos. Agora o mapa e mesclado por chave sobre o pt — mesmo padrao das fatias 37/38. Hoje os 11 idiomas estao completos (5 chaves x 11), sem mudanca visual. Conferido e OK sem alteracao: os 3 acessos [currentLanguage] sem || restantes sao guardados a jusante (ternario para 'en' e pagePhrases?.[index] com undefined caindo para ingles/fonte). O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta279 (config, SW shell-v279 + precache, assets ?v=beta279). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.278

## Rodada continua — benchmark ampliado (296->304) + fatia 39 dos +4 idiomas (descricao dos selos em frances de verdade)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (dama branca toma torre pendurada coluna a fileira 8 com xeque cp 900, promocao bxa8=D captura torre com xeque cp 900, dama preta toma peao pendurado fileira 2 cp -900, peao branco toma peao preto pendurado fileira 6 cp 100, torre preta toma torre pendurada coluna a com xeque cp -500, bispo branco toma peao preto diagonal longa KB insuficiente cp 0, promocao b8=C corrida KN insuficiente cp 0 e cavalo branco toma peao preto pendurado fileira 3 KN insuficiente cp 0); --strict 304/304, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (afogamentos Rh1xh8/Qh6h8 sem xeque, Qg7 sem captura que nao e mate, bispos sem captura na geometria montada, peoes capturando para tras ilegais, dama fora da reta e FENs ja presentes na bateria — nao eram bug provado).
- Fatia 39 dos +4 idiomas (zh/uk/tr/ar): a descricao localizada dos selos de bot (localizeSealDescription) retornava o texto cru em portugues para quem usa frances (retorno antecipado da fatia 30) e nao tinha mapa de nomes em fr — o titulo do selo aparecia em portugues. Agora o fr traduz de verdade (12 titulos; o verbo 'a battu' ja existia da fatia 37) e um idioma futuro sem mapa cai para os nomes em ingles, nunca para o titulo cru. Conferido e OK sem alteracao: os indices de pagePhrases sao undefined de proposito em zh/uk/tr/ar e os dois usos ja guardam !== undefined. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta278 (config, SW shell-v278 + precache, assets ?v=beta278). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.277

## Rodada continua — benchmark ampliado (288->296) + fatia 38 dos +4 idiomas (fallback dos selos em fr e das pecas/cores do tabuleiro)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (promocao mate g8=D defendida pelo bispo mate 1, mate da erudita Qxf2# (pretas) mate -1, bispo branco toma peao preto diagonal curta KB insuficiente cp 0, cavalo preto toma peao branco fileira 2 KN insuficiente cp 0, dama branca toma torre preta diagonal longa cp 900, peao preto toma peao branco fileira 4 cp -100, cavalo branco toma bispo preto restando peao cp 420 e dama branca toma peao preto restando cavalo preto cp 580); --strict 296/296, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (FENs duplicadas ja na bateria e bispo x torre restando peao avancado em a2: pelo material restante puro seria cp 230, a heuristica deu -570 porque o peao passado a um passo da promocao vale posicional legitimo — expectativa pura nao prova erro; pista registrada para sondagem separada com referencia profunda).
- Fatia 38 dos +4 idiomas (zh/uk/tr/ar): auditoria dos acessos [currentLanguage] restantes achou dois defeitos defensivos reais — (1) os 3 acessos a sealDescriptionsFr nao tinham fallback: selo novo sem traducao fr quebraria as conquistas no split (crash), mostraria 'undefined' no tooltip do lobby ou titulo vazio; agora os 3 caem para a descricao localizada. Hoje o mapa fr esta completo (12/12), entao nada muda visualmente. (2) cleanBoardTooltips guardava o mapa mas nao cada chave: idioma futuro com mapa parcial anunciaria 'undefined' no alt/aria do tabuleiro (gemeo do defeito da fatia 37); agora peca e cor faltando caem para o PT, e a cor do describeBoardSquare ganhou a mesma guarda. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta277 (config, SW shell-v277 + precache, assets ?v=beta277). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.276

## Rodada continua — benchmark ampliado (282->288) + fatia 37 dos +4 idiomas (verbo de vitoria pt/fr e fallback dos nomes de pecas)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +6 posicoes provadas pelas regras com python-chess (cavalo branco toma peao preto pendurado coluna g KN insuficiente cp 0, bispo preto toma cavalo branco pendurado diagonal longa KB insuficiente cp 0, peao preto toma bispo branco pendurado fileira 3 cp -100, dama branca toma cavalo preto pendurado fileira 5 cp 900, torre preta toma peao branco pendurado coluna h cp -500 e mate torre a1 fileira 1 (pretas) mate -1); --strict 288/288, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens corrigidas com motivo no teste (KN/KB insuficientes valem cp 0, nao o valor capturado; peao x bispo vale o material restante -100 — nao eram bug provado).
- Fatia 37 dos +4 idiomas (zh/uk/tr/ar): auditoria dos acessos [currentLanguage] restantes achou dois defeitos reais — (1) o verbo de vitoria (beat) nao tinha pt nem fr e os dois idiomas mostravam 'beat' em ingles na descricao localizada; agora pt='venceu' e fr='a battu' (11 idiomas completos). (2) describeBoardSquare (anuncio da casa por teclado/leitor de tela) caía em {} para idioma sem nomes e anunciaria 'undefined' na cor da peca; agora cai para os nomes em portugues, mesmo padrao do aria-label do tabuleiro. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta276 (config, SW shell-v276 + precache, assets ?v=beta276). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.275

## Rodada continua — benchmark ampliado (276->282) + fatia 36 dos +4 idiomas (fallback real do Sair da analise)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +6 posicoes provadas pelas regras com python-chess (dama branca toma peao pendurado coluna b cp 900 com xeque, torre branca toma peao pendurado coluna h cp 500, dama preta toma peao pendurado fileira 5 cp -900, torre preta toma cavalo pendurado coluna a cp -500, bispo branco toma torre pendurada diagonal longa cp 0 por material insuficiente e mate torre a8 protegida pelo rei mate 1); --strict 282/282, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (lances sem captura na geometria montada, FENs ja presentes na bateria, promocao ilegal com o rei preto em e8, mate de torre h8 que era afogamento e posicao ilegal com o rei branco ja em xeque no turno das pretas — nao eram bug provado).
- Fatia 36 dos +4 idiomas (zh/uk/tr/ar): auditoria dos acessos [currentLanguage] restantes achou um defeito real — o fallback do botao Sair da analise (replay-exit-button) estava depois de // na mesma linha desde a fatia 31, ou seja, dentro do comentario: o || nunca executava e um idioma futuro sem o texto mostraria undefined no botao. Corrigido para codigo de verdade (fallback em portugues antes do comentario). Hoje os 11 idiomas tem o texto completo, entao nada muda visualmente; o fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta275 (config, SW shell-v275 + precache, assets ?v=beta275). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.274

## Rodada continua — benchmark ampliado (271->276) + fatia 35 dos +4 idiomas (guardas do setLanguage)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +5 posicoes provadas pelas regras com python-chess (torre branca toma peao pendurado fileira 1 cp 500, promocao preta corrida coluna g=D cp -900, torre preta toma peao pendurado coluna a cp -500, dama preta toma torre pendurada fileira 3 cp -900 e torre branca toma bispo pendurado coluna d cp 500 com xeque); --strict 276/276, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (lances sem captura na geometria montada, FEN duplicada na bateria, promocao ilegal com rei bloqueando e construcoes que nao eram mate — nao eram bug provado).
- Fatia 35 dos +4 idiomas (zh/uk/tr/ar): os dois ultimos acessos sem guarda do setLanguage ganharam fallback para o ingles — languageText[currentLanguage] (alimenta os rotulos do menu) e languageNames[currentLanguage] nos dois seletores de idioma. Hoje os 11 idiomas tem texto e nome completos e o boot valida o idioma salvo, entao nao muda comportamento: e defesa no mesmo padrao das fatias 31-33 para um idioma futuro sem texto/nome nunca derrubar a troca de idioma nem mostrar seletor vazio. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta274 (config, SW shell-v274 + precache, assets ?v=beta274). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.273

## Rodada continua — benchmark ampliado (266->271) + fatia 34 dos +4 idiomas (letras V/E/D de clube)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +5 posicoes provadas pelas regras com python-chess (torre branca toma cavalo pendurado coluna a cp 500, dama branca toma torre pendurada coluna h cp 900 com xeque, peao branco toma cavalo pendurado fileira 5 cp 100, dama mate a8 canto protegida pelo rei mate 1 e promocao preta corrida coluna h=D cp -900); --strict 271/271, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (bispo no canto a8 afogado sem mate, rei toma dama = material insuficiente ja coberto na bateria, torre da fileira 8 capturavel pelo rei, bispo c1-c3 ilegal porque nao e diagonal, cavalo no canto h8 sem mate, dama g7 protegida por cavalo que nao cobre g7 e torre preta e1 com fuga do rei — nao eram bug provado).
- Fatia 34 dos +4 idiomas (zh/uk/tr/ar): as letras V/E/D de clube (clubWdlLetters, usadas no resumo do membro e no duelo de clubes) ganharam traducao real nos 4 idiomas — antes zh/uk/tr/ar caiam no portugues V/E/D. Agora: zh 胜/和/负, uk В/Н/П, tr G/B/M e ar ف/ت/خ; o fallback em portugues fica so para um idioma futuro entrar sem letra. O fallback PT dos 7 idiomas e as frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta273 (config, SW shell-v273 + precache, assets ?v=beta273). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.272

## Rodada continua — benchmark ampliado (261->266) + fatia 33 dos +4 idiomas (guardas do tutorial)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +5 posicoes provadas pelas regras com python-chess (anastasia torre e8 mate 1, dama mate b7 protegida pelo bispo mate 1, promocao corrida rei preto longe a8=D cp 900, promocao preta corrida a2a1=D cp -900 com xeque e mate em 2 escada torre Rd7 como LIMITE documentado, a heuristica da cp 500 sem ver o mate em 2); --strict 266/266, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (motivos ja cobertos na bateria, posicionais sem material simples, fora dos candidatos, construcoes que nao eram mate e reis adjacentes ilegais — nao eram bug provado).
- Fatia 33 dos +4 idiomas (zh/uk/tr/ar): guardas de fallback para o ingles nos acessos do tutorial guiado (languageText e tutorialLabels em showTutorial, renderTutorialStep, nextTutorialStep e setLanguage), mesmo padrao defensivo das fatias 31-32. Hoje os 11 idiomas tem os 19 passos traduzidos e o boot valida o idioma salvo, entao nao muda comportamento: e defesa para um idioma futuro sem texto do tutorial nunca derrubar o guia. Verbo de vitoria nos +4 confirmado presente. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta272 (config, SW shell-v272 + precache, assets ?v=beta272). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.271

## Rodada continua — benchmark ampliado (253→261) + fatia 32 dos +4 idiomas (senha/missoes/conquistas)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (dama branca toma cavalo pendurado fileira 6 cp 900, torre preta toma peao pendurado coluna d cp -500, dama preta toma torre pendurada fileira 7 cp -900, torre branca toma cavalo pendurado fileira 3 cp 500, cavalo preto toma peao pendurado fileira 5 coluna c cp 0 KN insuficiente, dama branca toma peao pendurado fileira 8 cp 900 com xeque, promocao branca a cavalo capturando torre cp 0 KN insuficiente e rei preto toma peao pendurado fileira 2 cp 0 insuficiente); --strict 261/261, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (heuristica posicional sem material simples, FENs ja presentes na bateria, lances ilegais na geometria montada e reis adjacentes — nao eram bug provado).
- Fatia 32 dos +4 idiomas (zh/uk/tr/ar): rotulos do botao mostrar/ocultar senha, titulos de missao (15 chaves) e resumo de conquistas traduzidos de verdade nos 4 idiomas. BUGS corrigidos: o botao de senha quebrava em zh/uk/tr/ar (undefined sem fallback), o resumo de conquistas mostrava undefined e os titulos de missao caiam no portugues; agora tem traducoes reais + guarda para o ingles. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta271 (config, SW shell-v271 + precache, assets ?v=beta271). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.270

## Rodada continua — benchmark ampliado (245→253) + fatia 31 dos +4 idiomas (dicionarios inline)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre preta toma cavalo pendurado coluna e cp -500 com xeque, dama branca toma torre pendurada fileira 2 cp 900, peao preto toma dama pendurada fileira 4 cp -100, bispo branco toma peao pendurado diagonal h6 cp 0 KB insuficiente, cavalo preto toma peao pendurado fileira 2 cp 0 KN insuficiente, mate Dama d8 fileira 8 com peoes mate 1, promocao branca a bispo capturando torre cp 0 KB insuficiente e rei branco toma peao pendurado fileira 2 cp 0 insuficiente); --strict 253/253, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (peao capturando para tras ilegal, mate Torre h8 que nao era mate, FEN duplicada na bateria e dama bloqueada pelo proprio rei — nao eram bug provado).
- Fatia 31 dos +4 idiomas (zh/uk/tr/ar): dicionarios inline restantes traduzidos de verdade nos 4 idiomas — placeholders (14 textos), messages da senha, messages do vinculo Google, nomes das pecas do tabuleiro acessivel, copy da bandeira do perfil e o botao de sair da analise. BUG corrigido: placeholders e a senha eram acessados sem fallback e quebravam em zh/uk/tr/ar (undefined); agora tem traducoes reais + guarda para o ingles. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta270 (config, SW shell-v270 + precache, assets ?v=beta270). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.269

## Rodada continua — benchmark ampliado (237→245) + fatia 30 dos +4 idiomas (nomes dos selos)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre branca toma peao pendurado coluna d cp 500, promocao preta a cavalo capturando torre cp 0 KN insuficiente, mate Torre a8 fileira 8 pretas mate 1, peao branco toma dama pendurada fileira 4 cp 100, cavalo branco toma peao pendurado fileira 7 cp 0 KN insuficiente, bispo branco toma cavalo pendurado diagonal b2 cp 0 KB insuficiente, torre preta toma bispo pendurado fileira 6 coluna h cp -500 e dama preta toma peao pendurado coluna a cp -900); --strict 245/245, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (lances sem captura ou ilegais na geometria montada, peao para tras, dama recapturada de graca pelo rei, mate que nao era mate e FENs ja presentes na bateria — nao eram bug provado).
- Fatia 30 dos +4 idiomas (zh/uk/tr/ar): nomes dos selos de bot e o verbo "venceu" (localizeSealDescription) traduzidos de verdade nos 4 idiomas — antes o verbo caia no ingles e os nomes no portugues. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta269 (config, SW shell-v269 + precache, assets ?v=beta269). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.268

## Rodada continua — benchmark ampliado (229→237) + fatia 29 dos +4 idiomas (revisao e boot)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (mate Dama a8 fileira 8 mate 1, torre branca toma dama pendurada fileira 1 cp 500, torre branca toma peao pendurado coluna g cp 500, peao branco toma peao pendurado fileira 6 cp 100, dama preta toma bispo pendurado coluna d cp -900, cavalo branco toma torre pendurada fileira 6 cp 0 KN insuficiente com xeque, peao preto toma bispo pendurado fileira 3 cp 0 KB insuficiente com xeque e cavalo preto toma bispo pendurado fileira 3 cp 0 KN insuficiente); --strict 237/237, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (PST sem material simples, recapturas de graca do rei, lances sem captura ou ilegais na geometria montada e FENs ja presentes na bateria — nao eram bug provado).
- Fatia 29 dos +4 idiomas (zh/uk/tr/ar): REVIEW_TEXTS (8 chaves + 11 categorias de mineral da revisao) e a mensagem de boot do motor do tabuleiro (_bootMsg) traduzidos de verdade nos 4 idiomas — antes caiam no fallback PT. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta268 (config, SW shell-v268 + precache, assets ?v=beta268). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.267

## Rodada continua — benchmark ampliado (221→229) + fatia 28 dos +4 idiomas (textos de clube)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (bispo preto toma peao diagonal a3 KB insuficiente cp 0, peao branco toma bispo fileira 6 cp 100, torre branca toma peao fileira 3 cp 500, promocao branca a dama fileira 8 cp 900 com xeque, peao branco toma cavalo fileira 5 cp 100, torre preta toma bispo coluna h cp -500, dama preta toma torre fileira 1 cp -900 com xeque e peao preto promove capturando torre cp -900 com xeque); --strict 229/229, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (lances sem captura na geometria montada, alvo em peca propria, rei em xeque que o lance nao resolvia, caminho bloqueado por peca propria e dama que seria recapturada de graca pelo rei — nao eram bug provado); mate Dama a8 e torre branca x dama fileira 1 aprovados mas fora da fatia de 8.
- Fatia 28 dos +4 idiomas (zh/uk/tr/ar): clubTexts (80 chaves dos textos de clube: guerra, ranking interno, permissoes, convites, cofre etc.) traduzido de verdade nos 4 idiomas — antes caia no fallback PT da funcao ct(). O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta267 (config, SW shell-v267 + precache, assets ?v=beta267). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.266

## Rodada continua — benchmark ampliado (213→221) + fatia 27 dos +4 idiomas (nomes das pecas e falas dos bots)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre branca toma dama coluna b cp 500, peao preto toma cavalo coluna f cp -100, promocao branca a torre fileira 8 KR cp 500 com xeque, dama branca toma cavalo coluna a cp 900 com xeque, torre preta toma peao coluna c cp -500, peao branco promove capturando bispo cp 900 com xeque, bispo branco toma torre KB insuficiente diagonal cp 0 e mate Dama d8 fileira 8 mate 1); --strict 221/221, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (dama preta x torre com recaptura de graca do rei, pecas alvo na fileira errada sem captura, lances ilegais na geometria montada e mates que nao eram mate — nao eram bug provado).
- Fatia 27 dos +4 idiomas (zh/uk/tr/ar): nomes das pecas (pieceNames, 8 chaves), falas de evento dos bots (botEventLines, 7 eventos) e personalidades dos bots (botPersonalities, 12 bots x fala inicial/catch) traduzidos de verdade nos 4 idiomas — antes caiam no fallback PT (nomes das pecas) ou EN (falas dos bots). clubTexts segue sem os +4 (proxima fatia); fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta266 (config, SW shell-v266 + precache, assets ?v=beta266). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.265

## Rodada continua — benchmark ampliado (205→213) + fatia 26 dos +4 idiomas (ultimas chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (torre preta toma dama coluna h cp -500, promocao preta a dama capturando cavalo cp -900 com xeque, dama preta toma bispo fileira 2 cp -900, rei branco toma peao fileira 5 K insuficiente cp 0, torre branca toma cavalo coluna g cp 500, mate Torre a8 fileira 8 mate 1, peao branco toma torre fileira 5 cp 100, peao preto toma bispo coluna e cp -100); --strict 213/213, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (bispo x peao sem captura na geometria inicial e posicional cp 430 com peao extra, cavalo x peao KN insuficiente/posicional -420, torre x peao ilegal com a coluna bloqueada — nao eram bug provado).
- Fatia 26 dos +4 idiomas (zh/uk/tr/ar): as 10 ultimas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (aguardar dois meios-lances apos recusa, bot do modo Bermuda, pedido de entrada expirado, Guerra invalida, chat so durante a partida, quem convidou fora da lideranca/nao encontrado, Resposta invalida, Texto invalido e clube silenciado) traduzidas de verdade em additionalPagePhrases (total 887 por idioma); recontagem pela extracao do teste: 0 chaves beta* faltando nos +4 — as beta* fecharam. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta265 (config, SW shell-v265 + precache, assets ?v=beta265). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.264

## Rodada continua — benchmark ampliado (197→205) + fatia 25 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (peao preto toma torre fileira 3 cp -100, dama branca toma torre coluna a cp 900, bispo preto toma dama KB insuficiente cp 0, cavalo branco toma dama KN insuficiente cp 0, promocao branca a dama capturando bispo cp 900 com xeque, rei preto toma peao fileira 4 K insuficiente cp 0, peao branco toma cavalo coluna c cp 100, mate Qh7# coluna h mate 1); --strict 205/205, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (torre x peao fileira 7 nao capturava na sondagem, peao preto capturando para tras ilegal, cavalo x peao com peoes dos dois lados posicional cp 420, dama x peao coluna c aprovou mas ficou fora da fatia — nao eram bug provado).
- Fatia 25 dos +4 idiomas (zh/uk/tr/ar): as 40 proximas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (Laminas Cruzadas, Coroa Real, Fortaleza de Pedra, Aguia Estrategista, Lobo das Sombras, Dragao Lendario, Relampago Tatico, Diamante Mestre, Leao Imperial, Menu principal, perfil/historico, Selo Oficial, notificacoes, configuracoes, sair da conta, Bots oficiais, Forca do bot, ritmos, guia Camargo, bandeira do jogador, vantagem, Inicio/Lance anterior/Proximo lance/Final, previas de foto/avatar/capa, Recursos da partida, Promocao e erros de revanche/amizade/configuracao/tempo/curtir/membro) traduzidas de verdade em additionalPagePhrases (total 877 por idioma); recontagem pela extracao do teste: restam 10 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta264 (config, SW shell-v264 + precache, assets ?v=beta264). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.263

## Rodada continua — benchmark ampliado (189→197) + fatia 24 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (peao branco toma torre fileira 6 cp 100, dama preta toma bispo coluna b cp -900, bispo branco toma peao KB insuficiente diagonal cp 0, cavalo preto toma bispo KN insuficiente cp 0, rei branco toma peao K insuficiente cp 0, dama preta toma cavalo fileira 6 cp -900, promocao preta a dama capturando cavalo cp -900 com xeque, dama branca toma peao fileira 8 cp 900 com xeque); --strict 197/197, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. Sondagens descartadas com motivo no teste (lances ilegais na geometria da sondagem e recapturas de graca do rei — nao eram bug provado).
- Fatia 24 dos +4 idiomas (zh/uk/tr/ar): as 40 proximas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (Capa Torre/Dama/Rei/Xeque/Mate/Cavalaria/GM, Capivara Rei, Mural de Memes, Galaxia, Trono de Lava, Capivara Divina, Madeira, Doce, Neon, Pixel 8-bit, Ouro & Aço, Capivaras Reais, Memes, Magma, Prisma, Comum/Rara/Epica/Lendaria/Mitica, silencio no clube, fechar perfil/replay/chat, relogios, opcoes da avaliacao, tabuleiros acessiveis, Rapida/Blitz/Bullet e Capivara Dourada) traduzidas de verdade em additionalPagePhrases (total 837 por idioma); recontagem pela extracao do teste: restam 50 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta263 (config, SW shell-v263 + precache, assets ?v=beta263). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.262

## Rodada continua — benchmark ampliado (181→189) + fatia 23 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (dama branca toma torre coluna h cp 900 com xeque, promocao branca a torre capturando cavalo KR vence cp 500, peao branco toma bispo cp 100, dama preta toma peao fileira 4 cp -900, torre branca toma cavalo coluna a cp 500, dama branca toma cavalo fileira 4 cp 900, cavalo preto toma peao KN insuficiente fileira 4 cp 0, torre preta toma peao coluna e cp -500); --strict 189/189, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 14 sondagens descartadas com motivo no teste (lances ilegais na sondagem, recapturas de graca do rei, valores posicionais fora da captura simples provada e lance fora dos candidatos — nao eram bug provado).
- Fatia 23 dos +4 idiomas (zh/uk/tr/ar): as 40 proximas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (Dificil, Como jogar online, Rating inicial, Modo Bermuda, Avaliacao da partida, Icones de minerais, Seta verde, premove/recaptura, Voltar ao menu, Bots, Forca da engine, Loja e capas, Amigos e desafios, Clubes, Foto de perfil, Conta e seguranca e Capas Peao/Cavalo/Bispo) traduzidas de verdade em additionalPagePhrases (total 797 por idioma); recontagem pela extracao do teste: restam 90 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta262 (config, SW shell-v262 + precache, assets ?v=beta262). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.261

## Rodada continua — benchmark ampliado (173→181) + fatia 22 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (peao branco toma dama cp 100, torre branca toma dama cp 500, bispo branco toma cavalo KB insuficiente cp 0, peao preto promove capturando torre cp -900 com xeque, cavalo preto toma torre KN insuficiente cp 0, torre preta toma peao cp -500, bispo preto toma peao KB insuficiente cp 0, promocao preta a bispo capturando torre KB insuficiente cp 0); --strict 181/181, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 5 sondagens descartadas com motivo no teste (lances que nao capturavam, ilegal com peca propria e duplicados ja na bateria — nao eram bug provado).
- Fatia 22 dos +4 idiomas (zh/uk/tr/ar): as 40 proximas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (missoes de vitoria/promocao/roque/xeque, vitoria contra bot 2000+, Ataque/Defesa, Cavalo/Bispo/Dama/Rei, gambitos Evans/Dinamarques/Escoces/Budapeste/Benko/Letão/Englund/Smith-Morra, vitoria/empate/derrota e Facil/Media) traduzidas de verdade em additionalPagePhrases (total 757 por idioma); recontagem pela extracao do teste: restam 130 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta261 (config, SW shell-v261 + precache, assets ?v=beta261). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.260

## Rodada continua — benchmark ampliado (165→173) + fatia 21 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (peao preto toma torre cp -100, dama preta toma bispo fileira 5 cp -900, torre preta toma bispo cp -500, bispo preto toma torre KB insuficiente cp 0, promocao preta a dama cp -900, dama preta toma cavalo cp -900, torre preta toma cavalo fileira 8 cp -500, cavalo branco toma torre KN insuficiente cp 0); --strict 173/173, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 4 sondagens descartadas com motivo no teste (recaptura de graca do rei, geometria sem material insuficiente, valor posicional pequeno do bispo e duplicado ja na bateria — nao eram bug provado).
- Fatia 21 dos +4 idiomas (zh/uk/tr/ar): as 40 proximas chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (silenciar chat de {name}, ninguem silenciado, sessao nao encontrada, presenca invisivel, aparelhos conectados, avisos de seguranca de senha/Google, partida no Capybara Chess Beta e missoes de vitoria) traduzidas de verdade em additionalPagePhrases (total 717 por idioma); recontagem pela extracao do teste: restam 170 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta260 (config, SW shell-v260 + precache, assets ?v=beta260). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.259

## Rodada continua — benchmark ampliado (157→165) + fatia 20 dos +4 idiomas (chaves beta*)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (bispo branco toma peao KB insuficiente cp 0, dama preta toma bispo cp -900, torre branca toma cavalo fileira 1 cp 500, peao preto toma dama fileira 3 cp -100, cavalo preto toma torre KN insuficiente cp 0, promocao preta a cavalo KN insuficiente cp 0, rei branco toma dama K insuficiente cp 0, dama branca toma peao cp 900); --strict 165/165, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 4 sondagens descartadas com motivo no teste (lances ilegais/geometria errada da sondagem, nao bug).
- Fatia 20 dos +4 idiomas (zh/uk/tr/ar): as 40 primeiras chaves dos dicionarios beta*Phrases que nao existiam em nenhum dicionario dos +4 (link novo, analise nao calculada, abortos por tempo, painel Tempos, fila ranqueada, bio, clubes/lideranca, denunciar mensagem, bloquear/desbloquear {name}, dados invalidos, desafios diretos, salvar/carregando preferencia, salvando, silenciar chat) traduzidas de verdade em additionalPagePhrases (total 677 por idioma); recontagem pela extracao do teste: restam 210 chaves beta* faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta259 (config, SW shell-v259 + precache, assets ?v=beta259). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.258

## Rodada continua — benchmark ampliado (149→157) + fatia 19 dos +4 idiomas (chaves do featurePhrases)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +8 posicoes provadas pelas regras com python-chess (peao branco toma cavalo cp 100, cavalo preto toma peao KN insuficiente cp 0, bispo branco toma torre KB insuficiente cp 0, torre preta toma peao cp -500, peao preto promove a dama cp -900, rei branco toma peao K insuficiente cp 0, cavalo branco toma bispo KN insuficiente cp 0, dama branca toma cavalo cp 900); --strict 157/157, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 5 sondagens descartadas com motivo no teste.
- Fatia 19 dos +4 idiomas (zh/uk/tr/ar): as 96 chaves do featurePhrases.en que nao existiam em nenhum dicionario dos +4 (caíam para o inglês nesses idiomas) traduzidas de verdade em additionalPagePhrases (total 637 por idioma); recontagem: 0 chaves do featurePhrases.en faltando nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta258 (config, SW shell-v258 + precache, assets ?v=beta258). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.257

## Rodada continua — benchmark ampliado (142→149) + fatia 18 dos +4 idiomas (ultimas frases fora de dicionario)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +7 posicoes provadas pelas regras com python-chess (torre toma bispo coluna d cp 500, dama toma bispo coluna h cp 900, cavalo toma torre KN insuficiente cp 0, mate de dama na fileira 8 mate 1, peao preto promove a torre cp -500, rei preto toma torre K insuficiente cp 0, bispo preto toma cavalo KB insuficiente cp 0); --strict 149/149, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores. 3 sondagens descartadas com motivo no teste.
- Fatia 18 dos +4 idiomas (zh/uk/tr/ar): +25 frases literais fora de qualquer dicionario em additionalPagePhrases (total 541 por idioma); recontagem pela extracao de literais: 0 frases literais fora de qualquer dicionario nos +4. O fallback PT dos 7 idiomas e frases dinamicas seguem registrados (item 497 parcial, sem fingir completo).
- Versao beta257 (config, SW shell-v257 + precache, assets ?v=beta257). Sem CSS tocado (regra do toast em modo foco preservada, provada nos testes).

# Capybara Chess Beta 0.9.0-beta.256

## Rodada continua — benchmark ampliado (136→142) + fatia 17 dos +4 idiomas (frases fora de qualquer dicionario)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.

- Benchmark da avaliacao: +6 posicoes provadas pelas regras com python-chess (roque pequeno branco, roque grande preto, promocao a cavalo KN insuficiente, dama preta toma torre, torre branca toma peao, mate de torre na ultima fileira); --strict 142/142, 0 divergencias -> nenhum padrao novo, PRECISION_VERSION 87 mantida. Comparacao profunda com Stockfish pulada (sem binario nesta VM), como nas rodadas anteriores.
- Fatia 17 dos +4 idiomas (zh/uk/tr/ar): +40 frases literais fora de qualquer dicionario em additionalPagePhrases (total 516 por idioma); restam 25 fora de qualquer dicionario e o fallback PT dos 7 idiomas (item 497 parcial, sem fingir completo).

# Capybara Chess Beta 0.9.0-beta.255

## Rodada continua — benchmark ampliado (128→136) + fatia 16 dos +4 idiomas (frases fora de qualquer dicionario)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta255_eval.py, tests/test_beta255_i18n.py.

- Benchmark da avaliacao (foco 1) ampliado de 128 para 136
  posicoes em tools/eval_benchmark.py, com 8 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heuristica: mate Qg7# protegida pelo rei (mate 1),
  promocao a bispo sem captura (KB insuficiente, cp 0),
  roque preto O-O (cp 0), roque grande branco O-O-O (cp 0),
  dama toma torre pendurada (material resultante cp 900),
  peao preto toma dama pendurada (cp -900), rei branco toma
  torre ao lado (K insuficiente, cp 0) e bispo preto toma
  peao (KB insuficiente, cp 0). Nenhum caso estrito divergiu:
  nenhum padrao novo entrou, PRECISION_VERSION segue 87.
  Sondagens descartadas e registradas no teste (expectativa
  errada de sondagem, nao bug): promocao g8=Q nao e mate
  pelas regras (o rei em h8 captura a dama em g8; o bispo
  em b1 nao cobre g8) e cavalo toma peao pendurado com reis
  sozinhos deu cp 220 (ajustes posicionais alem do material).
- Fatia 16 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): 40 frases literais usadas via
  localizeStaticPhrase/translateFeaturePhrase que nao
  existiam em nenhum dicionario, traduzidas de verdade em
  chines simplificado (zh), ucraniano (uk), turco (tr) e
  arabe (ar) — desvincular Google, erros de conexao, clube
  privado, foto grande e link copiado — total 476 frases
  por idioma nos +4 em additionalPagePhrases. Recontagem
  honesta: a extracao de literais do teste de cobertura
  achou 105 faltantes na base da Beta 254 — 40 traduzidas
  nesta fatia, restam 65 fora de qualquer dicionario nos +4
  e o fallback PT dos 7 idiomas, sem fingir completo.

# Capybara Chess Beta 0.9.0-beta.254

## Rodada continua — benchmark ampliado (120→128) + fatia 15 dos +4 idiomas (frases fora de qualquer dicionario)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta254_eval.py, tests/test_beta254_i18n.py.

- Benchmark da avaliacao (foco 1) ampliado de 120 para 128
  posicoes em tools/eval_benchmark.py, com 8 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heuristica: en passant das pretas exd3 e.p. (cp -100),
  roque branco O-O (cp 0), promocao a cavalo sem captura
  (KN insuficiente, cp 0), torre preta toma cavalo pendurado
  (cp -500), peao preto toma cavalo pendurado (cp -100),
  afogamento Qb3 das pretas (cp 0), mate de fileira a1 das
  pretas (mate -1) e rei branco toma dama preta ao lado
  (K insuficiente, cp 0). Nenhum caso estrito divergiu:
  nenhum padrao novo entrou, PRECISION_VERSION segue 87.
  Sondagem descartada e registrada no teste (expectativa
  errada de sondagem, nao bug): bispo branco toma peao com
  peoes dos dois lados — a heuristica deu cp 230, nao os
  300 sondados (ajustes posicionais alem do material).
- Fatia 15 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): 40 frases literais usadas via
  localizeStaticPhrase/translateFeaturePhrase que nao
  existiam em nenhum dicionario, traduzidas de verdade em
  chines simplificado (zh), ucraniano (uk), turco (tr) e
  arabe (ar) — abortar partida, perfil e pedidos,
  aparelhos/sessoes, conquistas com data, clube,
  desconectar aparelho e chats silenciados — total 436
  frases por idioma nos +4 em additionalPagePhrases.
  Recontagem honesta: a extracao de literais do teste de
  cobertura achou 145 faltantes na base da Beta 253 (a
  fatia 14 registrou 138) — 40 traduzidas nesta fatia,
  restam 105 fora de qualquer dicionario nos +4 e o
  fallback PT dos 7 idiomas, sem fingir completo.

# Capybara Chess Beta 0.9.0-beta.253

## Rodada continua — benchmark ampliado (113→120) + fatia 14 dos +4 idiomas (frases fora de qualquer dicionario)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta253_eval.py, tests/test_beta253_i18n.py.

- Benchmark da avaliacao (foco 1) ampliado de 113 para 120
  posicoes em tools/eval_benchmark.py, com 7 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heuristica: dama toma peao pendurado (cp 900), torre toma
  peao pendurado (cp 500), peao promove capturando a torre
  (cp 900), peao preto promove (cp -900), bispo toma cavalo
  pendurado (KB insuficiente, cp 0), cavalo toma peao
  pendurado (KN insuficiente, cp 0) e torre preta toma peao
  (cp -500). Nenhum caso estrito divergiu: nenhum padrao novo
  entrou, PRECISION_VERSION segue 87. Sondagens descartadas
  e registradas no teste (geometria errada da sondagem, nao
  bug): bispo/cavalo que nao capturam, dama preta com rei
  colado e rei tomando peao inexistente.
- Fatia 14 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): 48 frases literais usadas via
  localizeStaticPhrase/translateFeaturePhrase que nao
  existiam em nenhum dicionario, traduzidas de verdade em
  chines simplificado (zh), ucraniano (uk), turco (tr) e
  arabe (ar) — botoes comuns, erros de conexao, dica,
  reinicio de conta nas 3 confirmacoes, clube e bloqueio —
  total 396 frases por idioma nos +4 em
  additionalPagePhrases. Restam 138 frases fora de qualquer
  dicionario nos +4 e o fallback PT dos 7 idiomas, sem
  fingir completo.

# Capybara Chess Beta 0.9.0-beta.252

## Rodada continua — benchmark ampliado (107→113) + fatia 13 dos +4 idiomas (restantes do pagePhrases)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta252_eval.py, tests/test_beta252_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 107 para 113
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: roque grande O-O-O das pretas (cp 0), promoção
  a bispo das pretas (KB insuficiente, cp 0), peão preto
  toma dama ao lado do rei branco (Kxd2 recaptura de graça,
  cp 0), torre preta toma bispo branco pendurado (cp -500),
  afogamento Qg6 das brancas (cp 0) e mate Qb7# no canto
  protegido (mate 1). Nenhum caso estrito divergiu: nenhum
  padrão novo entrou, PRECISION_VERSION segue 87.
  Sondagens descartadas e registradas no teste: peão preto
  para cima, torre através do rei, dama fora da linha,
  Qb7 sem cobertura (não é mate) e cavalo que não captura.
- Fatia 13 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): as 72 frases restantes do dicionário pagePhrases
  traduzidas de verdade em chinês simplificado (zh),
  ucraniano (uk), turco (tr) e árabe (ar) — conta/suporte,
  áudio e trilhas, loja de cosméticos, molduras e skins,
  amigos, perfil e botões comuns — total 348 frases por
  idioma nos +4 em additionalPagePhrases. Nenhuma chave
  única do pagePhrases falta nos +4 (provado no teste);
  frases fora de qualquer dicionário e o fallback PT dos
  7 idiomas seguem registrados, sem fingir completo.


## Rodada continua — benchmark ampliado (102→107) + fatia 12 dos +4 idiomas (frases do pagePhrases)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta251_eval.py, tests/test_beta251_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 102 para 107
  posições em tools/eval_benchmark.py, com 5 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: torre branca toma peão preto pendurado
  (cp 500), dama branca toma cavalo preto pendurado
  (cp 900), torre preta toma peão branco pendurado
  (cp -500), bispo preto toma cavalo branco pendurado
  (KB insuficiente, cp 0) e dama branca toma torre preta
  pendurada (cp 900). Nenhum caso estrito divergiu: nenhum
  padrão novo entrou, PRECISION_VERSION segue 87.
  Sondagens descartadas e registradas no teste: bispo
  c1xd5 ilegal; bispo×cavalo e cavalo×peão caem no material
  insuficiente documentado (KB/KN = cp 0); dama preta×cavalo
  em d1 dá xeque — fora da captura simples provada.
- Fatia 12 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): as 40 primeiras frases do dicionário pagePhrases
  que ainda não tinham tradução em chinês simplificado
  (zh), ucraniano (uk), turco (tr) e árabe (ar) — fluxo da
  partida: promoção de peão, espera de adversário, empate,
  voltar lance, desistir, revanche, copiar PGN, login
  Google, ritmos e trilhas sonoras — total 276 frases por
  idioma nos +4 em additionalPagePhrases. Restam 74 frases
  do pagePhrases para a fatia 13; o fallback PT dos 7
  idiomas segue registrado, sem fingir completo.


## Rodada continua — benchmark ampliado (98→102) + fatia 11 dos +4 idiomas (últimas frases da página)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta250_eval.py, tests/test_beta250_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 98 para 102
  posições em tools/eval_benchmark.py, com 4 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: torre branca toma bispo preto pendurado
  (cp 500), peão branco promove a8=D sem captura com xeque
  (cp 900), peão preto promove a1=D sem captura com xeque
  (cp -900) e dama branca toma bispo preto pendurado
  (cp 900). Nenhum caso estrito divergiu: nenhum padrão
  novo entrou, PRECISION_VERSION segue 87. Sondagens
  descartadas e registradas no teste: cavalo e4xd5 e cavalo
  preto d5xd1 são ilegais (não são lances de cavalo);
  expectativa errada da sondagem, não bug.
- Fatia 11 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): as 55 frases restantes de additionalPagePhrases
  traduzidas de verdade em chinês simplificado (zh),
  ucraniano (uk), turco (tr) e árabe (ar) — moedas, nick
  grátis, bots oficiais, música/acessibilidade, pré-lance,
  conta, loja/guia, conquistas e empate — fechando a
  diferença contra os blocos dos 7 idiomas originais
  (total 236 frases por idioma nos +4). Frases da página
  fora de qualquer dicionário e o fallback PT dos 7 idiomas
  seguem registrados (próxima fatia).
- Sem CSS tocado (regra do toast em modo foco preservada
  byte a byte). Sem push/deploy automáticos.

# Capybara Chess Beta 0.9.0-beta.249

## Rodada continua — benchmark ampliado (92→98) + fatia 10 dos +4 idiomas (copiar/PGN, conta e perfil)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta249_eval.py, tests/test_beta249_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 92 para 98
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: torre branca toma cavalo preto pendurado
  (cp 500), promoção capturando a torre b8=Q com xeque
  (cp 900), dama preta toma torre branca pendurada
  (cp -900), bispo preto toma peão branco (KB insuficiente,
  cp 0), mate do pastor Qh5xf7# (mate 1) e peão branco toma
  cavalo preto (cp 100). Nenhum caso estrito divergiu:
  nenhum padrão novo entrou, PRECISION_VERSION segue 87.
  Sondagens corrigidas/descartadas e registradas no teste:
  dama preta×torre vale -900 (dama restante, não -500 da
  torre capturada) e peão preto c3xd4 é ilegal (peão preto
  anda para trás); expectativa errada da sondagem, não bug.
- Fatia 10 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): mais 40 frases da página principal traduzidas de
  verdade em chinês simplificado (zh), ucraniano (uk),
  turco (tr) e árabe (ar) em additionalPagePhrases —
  copiar PGN/resumo, conta Google, perfil/foto/bio,
  conexão/offline, empate e senha, notificações,
  recompensas e calibração (total 181 frases por idioma
  nos +4). O restante da página segue no fallback en
  registrado (próxima fatia).
- Sem CSS tocado (regra do toast em modo foco preservada
  byte a byte). Sem push/deploy automáticos.

# Capybara Chess Beta 0.9.0-beta.248

## Rodada continua — benchmark ampliado (86→92) + fatia 9 dos +4 idiomas (fila, ritmos e clube)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta248_eval.py, tests/test_beta248_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 86 para 92
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: torre branca toma peão preto pela fileira
  (cp 500), peão preto promove b1=D com xeque (cp -900),
  bispo branco toma cavalo preto pendurado (KB
  insuficiente, cp 0), mate de fileira Re1# das pretas
  (mate -1), dama preta toma cavalo branco pendurado
  (cp -900) e rei branco toma peão preto em e5xd5 (K
  insuficiente, cp 0). Nenhum caso estrito divergiu:
  nenhum padrão novo entrou, PRECISION_VERSION segue 87.
  Sondagens descartadas e registradas no teste: b8=Q (a
  dama é capturada de imediato, Kxb8 — cp 0 certo) e exd2
  (Kxd2 recaptura de graça — cp 0 certo); expectativa errada
  da sondagem, não bug da heurística.
- Fatia 9 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): mais 40 frases da página principal traduzidas de
  verdade em chinês simplificado (zh), ucraniano (uk),
  turco (tr) e árabe (ar) em additionalPagePhrases — fila
  ranqueada, ritmos de jogo, link casual, troca de nome,
  lados, brasão e fundação de clube (total 141 frases por
  idioma nos +4). O restante da página segue no fallback
  en registrado (próxima fatia).
- Sem CSS tocado (regra do toast em modo foco preservada
  byte a byte). Sem push/deploy automáticos.

# Capybara Chess Beta 0.9.0-beta.247

## Rodada continua — benchmark ampliado (80→86) + fatia 8 dos +4 idiomas (frases restantes da página)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta247_eval.py, tests/test_beta247_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 80 para 86
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: dama branca toma cavalo preto pendurado
  (cp 900), bispo preto toma torre branca pendurada (KB
  insuficiente, cp 0), promoção capturando o cavalo em
  b8=N (KN insuficiente, cp 0), torre preta toma dama
  branca pendurada (cp -500), cavalo preto toma peão branco
  pendurado (KN insuficiente, cp 0) e dama preta toma peão
  branco pendurado (cp -900). Nenhum caso estrito divergiu:
  nenhum padrão novo entrou, PRECISION_VERSION segue 87.
- Fatia 8 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): as 28 frases restantes de featurePhrases
  traduzidas de verdade em chinês simplificado (zh),
  ucraniano (uk), turco (tr) e árabe (ar) em
  additionalPagePhrases — missões concluídas, copiar
  nick/FEN/PGN, reiniciar conta, restaurar preferências
  deste aparelho, atalhos da revisão (F/H/T/Esc/setas),
  versão, selo, desbloqueio, calibração e rating online
  (total 101 frases por idioma nos +4). O restante da
  página segue no fallback en registrado (próxima fatia).
- Sem CSS tocado (regra do toast em modo foco preservada
  byte a byte). Sem push/deploy automáticos.

# Capybara Chess Beta 0.9.0-beta.246

## Rodada continua — benchmark ampliado (74→80) + fatia 7 dos +4 idiomas (frases da página: clube, calibração, ao vivo)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta246_eval.py, tests/test_beta246_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 74 para 80
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: dama branca toma peão preto pendurado
  (cp 900), promoção capturando o bispo em b8=B (KB
  insuficiente, cp 0), cavalo branco toma bispo preto
  pendurado (KN insuficiente, cp 0), torre branca toma dama
  preta pendurada (cp 500), peão preto toma bispo branco
  pendurado (cp -100) e peão preto promove a1=D (cp -900).
  Sondagem descartada e registrada: rei×cavalo — a posição
  KN×K anterior já é material insuficiente para o
  python-chess (avaliação terminal sem candidatos, semântica
  de terminal do app inteiro), não erro de valor. Nenhum caso
  estrito divergiu: nenhum padrão novo entrou,
  PRECISION_VERSION segue 87.
- Fatia 7 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): mais 40 frases da página principal traduzidas de
  verdade em chinês simplificado (zh), ucraniano (uk),
  turco (tr) e árabe (ar) em additionalPagePhrases — líder
  e clube, calibração de rating, partidas ao vivo e modo
  espectador, desafio direto só entre amigos (total 73
  frases por idioma nos +4). O restante da página segue no
  fallback en registrado (fatia 8).
- Versão 0.9.0-beta.246 (config, assets ?v=beta246 e cache
  do service worker v246).

# Capybara Chess Beta 0.9.0-beta.245

## Rodada continua — benchmark ampliado (68→74) + fatia 6 dos +4 idiomas (passos do tutorial)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta245_eval.py, tests/test_beta245_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 68 para 74
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: peão promove mate g8=D# (mate em 1 confirmado
  pelas regras), promoção capturando a torre nas duas cores
  (axb8=D cp 900; axb1=D cp -900), rei branco e rei preto
  tomam peão pendurado (cp 0, material insuficiente depois)
  e bispo preto toma peão branco (KB insuficiente, cp 0).
  Nenhum caso estrito divergiu do esperado pelas regras:
  nenhum padrão novo de avaliação entrou, PRECISION_VERSION
  segue 87 e os caches de análise existentes seguem válidos.
- Fatia 6 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): os 19 passos do tutorial guiado (título e texto do
  guia Camargo, com a assinatura final) ganharam tradução
  real em chinês simplificado (zh), ucraniano (uk), turco
  (tr) e árabe (ar) em languageText. O alias
  `tutorial: languageText.en.tutorial` saiu dos 4 idiomas;
  o restante da página segue no fallback en registrado
  (fatia 7).
- Versão 0.9.0-beta.245 (config, assets ?v=beta245 e cache
  do service worker v245).

# Capybara Chess Beta 0.9.0-beta.244

## Rodada continua — benchmark ampliado (62→68) + fatia 5 dos +4 idiomas (página principal)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidência: tests/test_beta244_eval.py, tests/test_beta244_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 62 para 68
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: torre preta toma cavalo encostado no rei
  (o rei recaptura de graça, cp 0), promoção capturando a
  torre em b8=R (cp 500), peão preto promove g1=Q (cp -900),
  torre branca toma peão pendurado em d5 (cp 500), torre
  preta toma peão longe do rei (cp -500) e dama preta toma
  torre pendurada (cp -900). Na sondagem, torre preta
  tomando peão dando xeque na fileira e na vertical deu
  -400 contra -500 de material puro (termo posicional da
  heurística de fallback; sem Stockfish local para provar
  erro, não virou caso estrito nem padrão novo — registrado
  no benchmark e no teste).
- Nenhum caso estrito divergiu do esperado pelas regras:
  nenhum padrão novo de avaliação entrou, PRECISION_VERSION
  segue 87 e os caches de análise existentes seguem válidos.
- Fatia 5 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): página principal em chinês simplificado (zh),
  ucraniano (uk), turco (tr) e árabe (ar) — tela de login
  completa, rótulos de navegação e do tutorial reais e 33
  frases centrais (lobby e botões básicos). Os 19 passos do
  tutorial guiado seguem em inglês (fatia seguinte); o
  restante da página segue no fallback para o inglês onde
  falta tradução (registrado como faltante, sem tela vazia).
- BUG corrigido: trocar o idioma para zh/uk/tr/ar quebrava
  a tela (a tela de login lia rótulos que não existiam
  nesses idiomas e derrubava a troca no meio). Agora os
  quatro idiomas têm os rótulos de login e a leitura tem
  guarda: idioma sem rótulo cai para o inglês, nunca quebra.
- Sem rota nova, sem polling novo, sem CSS tocado; regra CSS
  do toast em modo foco preservada.

# Capybara Chess Beta 0.9.0-beta.243

## Rodada continua — benchmark ampliado (56→62) + fatia 4 dos +4 idiomas (Estudos completo)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta243_eval.py, tests/test_beta243_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 56 para 62
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: bispo toma peão deixando KB insuficiente
  (cp 0), peão branco toma bispo preto (cp 100), promoção a
  torre com KR vencendo (cp 500), peão preto promove a
  cavalo deixando KN insuficiente (cp 0), cavalo toma dama
  pendurada deixando KN insuficiente (cp 0) e torre toma
  cavalo pendurado (cp 500). Na sondagem, dois FENs errados
  (peão na casa errada, sem captura; dama pendurada encostada
  no rei adversário, recapturável pelo rei) pareceram
  divergência; corrigidos os FENs, a heurística confere —
  não era bug, era erro de sondagem, registrado no teste.
- Nenhum caso divergiu do esperado pelas regras: nenhum padrão
  novo de avaliação entrou, PRECISION_VERSION segue 87 e os
  caches de análise existentes seguem válidos.
- Fatia 4 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): a aba Estudos inteira traduzida para chinês
  simplificado (zh), ucraniano (uk), turco (tr) e árabe (ar)
  — textos dos problemas, dos estudos de gambitos e do
  seletor de promoção. Os Estudos não caem mais para o
  inglês nesses idiomas. Nomes e notas dos gambitos vêm dos
  dados do servidor e seguem com o fallback deles. As frases
  da página principal seguem caindo para o inglês onde falta
  tradução (próxima fatia, sem fingir completo).
- Sem rota nova, sem polling novo, sem CSS tocado; regra CSS
  do toast em modo foco preservada.

# Capybara Chess Beta 0.9.0-beta.242

## Rodada continua — benchmark ampliado (50→56) + fatia 3 dos +4 idiomas (ABC completo)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta242_eval.py, tests/test_beta242_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 50 para 56
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: promoção a bispo deixando KB insuficiente
  (cp 0), peão preto toma cavalo e peão preto toma bispo
  (cp -100), dama toma cavalo pendurado (cp 900), cavalo
  toma peão e cavalo preto toma torre deixando KN
  insuficiente (cp 0). Na sondagem, um FEN errado (cavalo
  indo para casa vazia em vez de capturar) pareceu
  divergência de 220 cp; corrigido o FEN, a heurística zera
  certo — não era bug, era erro de sondagem, registrado no
  teste para não virar correção falsa depois.
- Nenhum caso divergiu do esperado pelas regras: nenhum padrão
  novo de avaliação entrou, PRECISION_VERSION segue 87 e os
  caches de análise existentes seguem válidos.
- Fatia 3 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): o ABC do Xadrez inteiro traduzido para chinês
  simplificado (zh), ucraniano (uk), turco (tr) e árabe (ar)
  — textos da tela e os 21 capítulos com título, explicação
  e tarefa. O ABC não cai mais para o inglês nesses idiomas.
  Estudos e as frases da página principal seguem caindo
  para o inglês onde falta tradução (próximas fatias, sem
  fingir completo).
- Auditoria de rolagem automática (pedido de Gabriel): os
  pontos que rolam a tela (tour guiado, toque no lobby,
  primeira carga do ranking) são todos acionados pelo
  usuário ou só na primeira vez — nenhum achado para corrigir
  nesta rodada, sem mexer no que já funciona.
- Sem rota nova, sem polling novo, sem CSS tocado; regra CSS
  do toast em modo foco preservada.

# Capybara Chess Beta 0.9.0-beta.241

## Rodada continua — benchmark ampliado (44→50) + fatia 2 dos +4 idiomas (Kids completo)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta241_eval.py, tests/test_beta241_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 44 para 50
  posições em tools/eval_benchmark.py, com 6 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: roque grande O-O-O das brancas e roque pequeno
  O-O das pretas (cp 0), peão toma cavalo (cp 100), dama toma
  peão (cp 900), promoção a cavalo deixando KN insuficiente
  (cp 0) e torre preta toma peão ao lado do rei — vale cp 0
  porque o rei recaptura de graça (Kxe2), conferido lance a
  lance no teste.
- Nenhum caso divergiu do esperado pelas regras: nenhum padrão
  novo de avaliação entrou, PRECISION_VERSION segue 87 e os
  caches de análise existentes seguem válidos. Os limites
  documentados da Beta 223 (Greek gift e garfo sob o teto)
  seguem travados como LIMITE no benchmark.
- Fatia 2 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): o Modo Kids inteiro traduzido para chinês
  simplificado (zh), ucraniano (uk), turco (tr) e árabe (ar)
  — textos da tela, nomes das peças-personagem, as 9 lições
  com historinha e tarefa, jogo da memória e diploma. O
  Kids não cai mais para o inglês nesses idiomas. ABC,
  Estudos e as frases da página principal seguem caindo
  para o inglês onde falta tradução (próximas fatias, sem
  fingir completo).
- Correção de borda do RTL achada na conferência: os
  tabuleiros do Kids e do ABC (e a régua de coordenadas do
  ABC) ganharam direction: ltr no CSS, então em árabe a
  página fica em RTL mas as casas a–h nunca espelham — mesmo
  cuidado que o tabuleiro principal já tinha desde a Beta 240.
- Sem rota nova, sem polling novo; regra CSS do toast em modo
  foco preservada (nenhum CSS do toast tocado).

# Capybara Chess Beta 0.9.0-beta.240

## Rodada continua — benchmark ampliado (39→44) + fatia 1 dos +4 idiomas

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos (item 497 com nota parcial).
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta240_eval.py, tests/test_beta240_i18n.py.

- Benchmark da avaliação (foco 1) ampliado de 39 para 44
  posições em tools/eval_benchmark.py, com 5 casos novos
  provados pelas regras com python-chess antes de cobrar da
  heurística: cavalo toma torre deixando material insuficiente
  para mate (KN vale cp 0), promoção mate a1=D das pretas e
  torre mate d1 das pretas (mate nas pretas), peão preto toma
  torre (cp -100) e promoção a1=D com xeque das pretas sem
  mate (cp -900).
- Nenhum caso divergiu do esperado pelas regras: nenhum padrão
  novo de avaliação entrou, PRECISION_VERSION segue 87 e os
  caches de análise existentes seguem válidos. Os limites
  documentados da Beta 223 (Greek gift e garfo sob o teto)
  seguem travados como LIMITE no benchmark.
- Fatia 1 dos +4 idiomas (pedido de Gabriel em 2026-12-12
  18:35): chinês simplificado (zh), ucraniano (uk), turco (tr)
  e árabe (ar) entram nos dois seletores de idioma e nos dois
  menus, com locale Intl zh-CN/uk-UA/tr-TR/ar-EG. Enquanto a
  tradução completa das frases não chega (próximas fatias),
  os quatro caem para o inglês — registrado como faltante, sem
  tela vazia — no jogo, no Kids, no ABC e nos Estudos. O árabe
  liga RTL na página, mas o tabuleiro fica travado em LTR
  (coordenadas nunca espelham). Sem fingir completo: falta
  traduzir as frases existentes nos 4 idiomas.
- Sem mudança visual no jogo normal em português/inglês/etc.,
  sem rota nova, sem polling novo; regra CSS do toast em modo
  foco preservada (nenhum CSS tocado).

# Capybara Chess Beta 0.9.0-beta.239

## Rodada continua — benchmark da avaliação ampliado (foco 1)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta239_eval.py.

- Bateria fixa da avaliação ampliada de 34 para 39 posições em
  tools/eval_benchmark.py, com 5 casos novos provados pelas
  regras com python-chess antes de cobrar da heurística:
  afogamento Qb6 das brancas e espelho das pretas (posição
  afogada vale cp 0, não os 900 de material da dama contra o
  rei pelado), en passant d5e6 (cp 100) e espelho d4e3 das
  pretas (cp -100), e roque pequeno O-O (cp 0).
- Nenhum caso divergiu do esperado pelas regras: nenhum padrão
  novo de avaliação entrou, PRECISION_VERSION segue 87 e os
  caches de análise existentes seguem válidos. Os limites
  documentados da Beta 223 (Greek gift e garfo sob o teto)
  seguem travados como LIMITE no benchmark.
- Sem texto novo de tela (nada a traduzir nos 7 idiomas), sem
  mudança visual e sem mudança de comportamento no jogo.
- Faltam nas próximas fatias: +4 idiomas (zh-CN, ar RTL, uk, tr)
  pedidos em 2026-12-12 18:35.

# Capybara Chess Beta 0.9.0-beta.238

## Rodada continua — ABC do Xadrez fatia 6 (notação e relógio/etiqueta — curso completo)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta238_learning.py.

- ABC do Xadrez (12 a 60+ anos), dentro da aba Estudos: dois
  capítulos novos jogáveis depois dos finais simples — Notação
  dos lances (a letra da peça + a casa de destino: Cf3/Nf3, Dxf7,
  "+", "#", O-O; exercício: cavalo de g1 para f3) e Relógio e
  etiqueta (jogou, apertou o relógio e passou a vez; tempo
  acabado perde, salvo mate impossível; cumprimentar, sem
  conversar/distrair, oferecer empate depois do lance e aceitar
  a derrota com aperto de mão; exercício: peão e2-e4). Textos
  nos 7 idiomas. Lances provados legais com python-chess (SAN
  Nf3 e e4 conferidos).
- Curso completo: a lista "em breve" do ABC some (soonList vazia
  nos 7 idiomas; a caixa só renderiza se houver lista). Os
  testes das fatias 235-237 foram ajustados para a nova verdade.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: +4 idiomas (zh-CN, ar RTL, uk, tr)
  pedidos em 2026-12-12 18:35.

# Capybara Chess Beta 0.9.0-beta.237

## Rodada continua — ABC do Xadrez fatia 5 (mate do pastor, defesa e finais)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta237_learning.py.

- ABC do Xadrez (12 a 60+ anos), dentro da aba Estudos: três
  capítulos novos jogáveis depois do espeto — Mate do pastor
  (a dama sai cedo e captura em f7, defendida pelo bispo de
  c4: é mate), Como defender o mate do pastor (a dama preta
  vai para f6 e protege f7; depois de Qxf7+ ela captura a
  dama) e Finais simples (o peão passado avança para e7 com o
  rei ajudando). Textos nos 7 idiomas. Lances provados legais
  antes de entrar.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: no ABC, notação e relógio/
  etiqueta; +4 idiomas (zh-CN, ar RTL, uk, tr).

# Capybara Chess Beta 0.9.0-beta.236

## Rodada continua — ABC do Xadrez fatia 4 (garfo, cravada e espeto)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta236_learning.py.

- ABC do Xadrez (12 a 60+ anos), dentro da aba Estudos: três
  capítulos novos jogáveis depois dos princípios de abertura —
  Garfo (o cavalo ataca o rei e a torre ao mesmo tempo),
  Cravada (o bispo prende o cavalo preto na linha do rei, sem
  lance legal para sair) e Espeto (xeque no rei com a dama
  atrás dele, exposta para a torre). Textos nos 7 idiomas.
  Lances provados legais antes de entrar.
- Correção junto (bug reproduzido por probe Node): no demo dos
  capítulos, a peça aparecia duas vezes no último passo
  (origem e destino); agora ela sai da origem ao percorrer o
  caminho, em todos os capítulos.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: no ABC, mate do pastor e defesa,
  finais simples, notação e relógio; +4 idiomas (zh-CN, ar RTL,
  uk, tr).

# Capybara Chess Beta 0.9.0-beta.235

## Rodada continua — ABC do Xadrez fatia 3 (valor/trocas e abertura) + narração do Kids

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta235_learning.py.

- ABC do Xadrez (12 a 60+ anos), dentro da aba Estudos: dois
  capítulos novos jogáveis depois da promoção — Valor das peças
  e trocas (peão 1, cavalo/bispo 3, torre 5, dama 9; capturar a
  dama solta) e Princípios de abertura (centro e4/d4/e5/d5,
  desenvolver cavalos e bispos, roque para proteger o rei;
  exercício: desenvolver o cavalo para f3). Textos nos 7
  idiomas. Lances provados legais antes de entrar.
- Narração do Modo Kids melhorada (pedido de Gabriel): a fala
  agora escolhe automaticamente a melhor voz do aparelho para
  o idioma (preferindo vozes naturais/neurais quando
  existirem), ajusta a velocidade por idioma, fala uma frase
  por vez com pausa na pontuação e cancela a fala anterior ao
  trocar de instrução. Sem voz compatível, usa a voz padrão do
  aparelho; o botão de ouvir segue opcional e o som desligável.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: no ABC, garfo/cravada/espeto,
  mate do pastor e defesa, finais simples, notação e relógio;
  +4 idiomas (zh-CN, ar RTL, uk, tr).

# Capybara Chess Beta 0.9.0-beta.234

## Rodada continua — Modo Kids fatia 4 (memória das peças e diploma)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta234_learning.py.

- Modo Kids (4 a 10 anos), dentro da aba Estudos: jogo da
  memória das peças — virar duas cartas e achar o par de cada
  peça (peão, cavalo, dama, rei, bispo e torre), com cartas
  grandes, par certo comemorado, par errado voltando sozinho
  sem punir e sem cronômetro, sem pontos e sem ranking.
  Diploma em SVG desenhado ao completar todas as fases do
  mapa: moldura, estrela e fita, com botão no mapa e no fim
  da última fase; só aparece com o mapa completo. Textos da
  memória e do diploma nos 7 idiomas. Progresso salvo por
  conta no aparelho, como antes. Sem chat, sem links, sem
  compras. Nada muda no jogo normal: sem polling novo e sem
  rota nova.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: no ABC, valor das peças e
  trocas, princípios de abertura, táticas, mate do pastor,
  finais, notação e relógio; +4 idiomas (zh-CN, ar RTL, uk,
  tr).

# Capybara Chess Beta 0.9.0-beta.233

## Rodada continua — ABC do Xadrez fatia 2 (roque, en passant e promoção)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta233_learning.py.

- ABC do Xadrez (12 a 60+ anos), dentro da aba Estudos: três
  capítulos novos jogáveis depois do mate simples — O Roque
  (o rei anda duas casas para o lado e a torre pula para o
  outro lado dele; demo e exercício mostram a torre mudando
  de casa), En Passant (o peão inimigo que avança duas casas
  pode ser capturado como se tivesse andado uma só; o peão
  capturado sai do tabuleiro) e Promoção do Peão (ao chegar
  à última fileira, o peão vira dama no tabuleiro). Cada
  capítulo mantém explicação curta, demonstração animada e
  exercício de fazer o lance com dica progressiva, check
  por capítulo salvo por conta. Roque, en passant e promoção
  saíram da lista "em breve" (seguem: valor das peças,
  aberturas, táticas, mate do pastor, finais, notação e
  relógio). Textos dos três capítulos nos 7 idiomas.
  Correção junto: ao concluir um capítulo do ABC, a peça não
  fica mais duplicada no tabuleiro (sai da origem e pousa no
  destino). Sem polling novo, sem rota nova; jogo normal
  intacto.
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias: no Kids, jogo de memória das
  peças e diploma; no ABC, os capítulos ainda "em breve";
  +4 idiomas (zh-CN, ar RTL, uk, tr).

# Capybara Chess Beta 0.9.0-beta.232

## Rodada continua — Modo Kids fatia 3 (xeque e mate simples)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta232_learning.py.

- Modo Kids (4 a 10 anos), dentro da aba Estudos: duas fases
  novas no fim do mapa — Xeque com a Dama (a dama ataca o rei
  preto de longe, sem nunca capturá-lo: o rei nunca é
  capturado no xadrez, e a tela ensina isso com uma dica
  gentil) e Xeque-Mate! (dama em b6 pousa em b7 com o rei
  branco em c7 fechando o canto; mate de verdade, provado
  pelas regras). Doces continuam marcando o caminho no xeque;
  no mate, uma ideia só: fechar o canto. Mesmo mapa em trilha
  com estrelas, desbloqueio em ordem, som opcional e botão de
  ouvir. Textos das duas lições e das mensagens de xeque/mate
  nos 7 idiomas. Sem chat, sem links, sem compras e sem
  ranking; nada muda no jogo normal (sem polling novo, sem
  rota nova).
- Avaliação conferida pelo benchmark (--strict): 34/34 sem
  divergência; nenhum padrão novo entrou nesta rodada.
- Faltam nas próximas fatias do Kids: jogo de memória das
  peças e diploma. No ABC: os capítulos listados como
  "em breve" (roque, en passant, promoção etc.).

# Capybara Chess Beta 0.9.0-beta.231

## Rodada continua — Modo Kids fatia 2 (bispo, dama e rei)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta231_learning.py.

- Modo Kids (4 a 10 anos), dentro da aba Estudos: as três
  fases que estavam "em breve" no mapa viraram jogáveis —
  Bispo Diagonal (anda na escadinha inclinada), Dama Poderosa
  (anda para a frente, para o lado e na diagonal) e Rei
  Protegido (uma casinha por vez, para qualquer lado). Cada
  fase coleta doces no caminho da peça e captura a pecinha
  aprendendo a capturar, com o mesmo mapa de fases em trilha
  com estrelas, desbloqueio em ordem, som opcional e botão de
  ouvir. Os seis caminhos novos foram provados legais com as
  regras do xadrez antes de entrar. Textos das três lições nos
  7 idiomas. Sem chat, sem links, sem compras e sem ranking;
  nada muda no jogo normal (sem polling novo, sem rota nova).
- Faltam nas próximas fatias do Kids: xeque e mate simples,
  jogo de memória das peças e diploma. No ABC: os capítulos
  listados como "em breve" (roque, en passant, promoção etc.).

# Capybara Chess Beta 0.9.0-beta.230

## Rodada continua — Modo Kids e ABC do Xadrez (fatia 1)

MELHORIAS_500: 0 fechados — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta230_learning.py.

- Modo Kids (4 a 10 anos), dentro da aba Estudos: tela própria
  com cores alegres e botões grandes, guia capivara em desenho
  SVG que conversa com a criança, e lições jogáveis — peão
  corajoso, cavalo que pula e torre na reta — para pegar doces
  espalhados pelo tabuleiro e capturar a pecinha, com mapa de
  fases em trilha com estrelas, desbloqueio em ordem (dá para
  rever as fases), modo livre para brincar com qualquer peça,
  som suave que desliga num botão e botão de ouvir a instrução.
  Progresso salvo por conta no aparelho. Sem chat, sem links,
  sem compras e sem ranking. Bispo, dama e rei aparecem no mapa
  como "em breve" (próximas fatias).
- ABC do Xadrez (12 a 60+), também na aba Estudos: curso com 8
  capítulos curtos (tabuleiro e coordenadas, as seis peças e
  xeque-mate simples com dama e rei). Cada capítulo mostra a
  peça andando no tabuleiro com seta e depois pede para a
  pessoa fazer o lance, com dica que aparece aos poucos quando
  erra. Capítulo concluído ganha check e fica salvo por conta;
  dá para pular e rever qualquer capítulo. Roque, en passant,
  promoção, valor das peças, aberturas, táticas, finais,
  notação e relógio ficam listados como "em breve".
- Correção aplicada durante a rodada (pedido de Gabriel às
  18:33): os dois ficam na aba Estudos, não na aba Escudo —
  nenhum cartão nos Clubes. Textos nos 7 idiomas. Nada muda no
  jogo normal: sem polling novo e sem rota nova.

# Capybara Chess Beta 0.9.0-beta.229

## Rodada continua — benchmark ampliado e migrate mais seguro

MELHORIAS_500: 1 fechado (402) — 456 feitos / 44 abertos.
MELHORIAS_300: 0 fechados — 254 feitos / 46 abertos.
Evidencia: tests/test_beta229_eval.py,
tests/test_beta229_migrate.py, tools/eval_benchmark.py.

- Avaliacao (foco novo): bateria fixa de benchmark ampliada
  de 30 para 34 posicoes provaveis pelas regras, sondadas uma
  a uma antes de entrar — bispo sai da frente e descobre a
  torre com mate, cavalo toma a dama pendurada (sobra KN x K,
  empate por material insuficiente: a heuristica zera de
  proposito, igual ao caso KB x K da Beta 228), torre toma a
  dama e dama toma a torre penduradas, todos com espelho das
  cores trocadas travado no teste. Nenhum caso divergiu do
  esperado, entao nenhum padrao novo entrou: PRECISION_VERSION
  segue 87 e os limites documentados (Greek gift, garfo sob o
  teto) seguem travados. Sem binario Stockfish nesta maquina,
  a comparacao profunda segue pulada com aviso.
- Seguranca do migrate (500#402 fechado): a ferramenta de
  migracao SQLite -> PostgreSQL nao exige mais DATABASE_URL
  no modo --dry-run (que nunca conecta no destino) e, sem a
  confirmacao digitada, um terminal fechado (EOF) cancela
  limpo em vez de quebrar com erro — nada e escrito sem
  confirmar o alvo. Sem texto novo de tela, sem mudanca visual.

## Rodada continua — benchmark ampliado, avatar decodificado com miniatura e banco mais leve

MELHORIAS_500: 3 fechados (211, 222, 232) — 455 feitos / 45 abertos.
MELHORIAS_300: 1 fechado (121) — 254 feitos / 46 abertos.
Evidencia: tests/test_beta228_eval.py,
tests/test_beta228_avatar.py, tests/test_beta228_backend.py,
tools/eval_benchmark.py.

- Avaliacao (foco novo): bateria fixa de benchmark ampliada
  de 23 para 30 posicoes provaveis pelas regras, sondadas uma
  a uma com o mate verificado por python-chess antes de cobrar
  da heuristica — mate da tola das pretas (Qh4#), dama mate em
  g7 defendida pelo bispo, torre mate na fileira, torre/peao/
  dama tomando bispo pendurado e bispo tomando torre pendurada
  (KB x K e empate por material insuficiente: a heuristica zera
  de proposito e o caso trava esse comportamento). Todos com
  espelho das cores trocadas travado no teste. Nenhum caso
  divergiu do esperado, entao nenhum padrao novo entrou:
  PRECISION_VERSION segue 87 e os limites documentados
  (Greek gift, garfo sob o teto) seguem travados. Sem binario
  Stockfish nesta maquina, a comparacao profunda segue pulada
  com aviso, como nas rodadas anteriores.
- Avatar (500#232 e 300#121 fechados): a foto de perfil agora
  e decodificada de verdade (Pillow pinado) antes de gravar —
  imagem truncada ou com lixo que so passava na estrutura e
  recusada — e o que fica salvo e uma miniatura de 512px
  reencodada (sem EXIF, ~100x menor nas listas e no login).
  Quem envia foto normal do celular nao muda nada na tela.
- Banco (500#211 fechado): SQLite em modo WAL agora usa
  synchronous NORMAL (o padrao seguro usado pelo PostgreSQL):
  o banco nunca corrompe sem energia e as escritas do jogo
  (lance, heartbeat) ficam mais leves.
- Decisao registrada (500#222 fechado): os retornos de erro que
  gravam de proposito (expiracao, auditoria, estorno) seguem
  como estao — foram auditados um a um na Beta 151 e erro de
  verdade continua desfazendo tudo. Nada muda no jogo.
- Sem mudanca visual na partida e sem texto novo de tela.

# Capybara Chess Beta 0.9.0-beta.227

## Rodada continua — benchmark ampliado, contador do banco e gitleaks no CI

MELHORIAS_500: 2 fechados (92, 220) — 452 feitos / 48 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta227_eval.py,
tests/test_beta227_backend.py, tests/test_beta227_infra.py,
tools/eval_benchmark.py.

- Avaliacao (foco novo): bateria fixa de benchmark ampliada
  de 18 para 23 posicoes provaveis pelas regras, sondadas uma
  a uma com o mate verificado por python-chess antes de cobrar
  da heuristica — peao que captura e descobre a torre atras
  dele (mate em 1), promocao por captura com mate (dxc8=Q e
  dxe8=Q), peao que empurra para a setima dando mate (g7#) e
  peao que toma dama pendurada sem defensor (vale o peao que
  resta), todos com espelho das pretas travado no teste.
  Nenhum caso divergiu do esperado, entao nenhum padrao novo
  entrou: PRECISION_VERSION segue 87 e os limites documentados
  (Greek gift, garfo sob o teto) seguem travados. Sem binario
  Stockfish nesta maquina, a comparacao profunda segue pulada
  com aviso, como nas rodadas anteriores.
- Banco/metricas (500#220 fechado): quando a espera do banco
  estoura (banco ocupado ou deadlock), o contador db_busy
  registra no processo — antes o busy_timeout absorvia a
  espera e nao havia total para enxergar o problema. O erro
  continua subindo igual; erro comum nao conta.
- CI/seguranca (500#92 fechado): o CI agora roda gitleaks
  (binario oficial pinado por versao e sha256) varrendo o
  repositorio por segredo vazado, com allowlist estreita so
  para as senhas sinteticas de teste. As outras tres pernas
  (Dependabot, pip-audit, CodeQL) ja existiam.
- Sem mudanca visual na partida e sem texto novo de tela.

# Capybara Chess Beta 0.9.0-beta.226

## Rodada continua — livro de aberturas com origem reproduzivel e metricas por area

MELHORIAS_500: 1 fechado (406) — 450 feitos / 50 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta226_book.py,
tests/test_beta226_metrics.py, tools/eval_benchmark.py.

- Livro de aberturas (500#406 fechado): o banco de teoria foi
  reconstruido dos arquivos-fonte originais (TSVs CC0 do
  lichess-org/chess-openings) num commit fixado e registrado
  (48a8c0e7...). A reconstrucao provou conteudo identico ao
  livro anterior (mesmas 7982 posicoes e 3865 linhas nomeadas,
  zero diferencas): o arquivo novo so ganha a linha com o
  commit no cabecalho. Agora da para reproduzir o livro do
  zero a partir da origem registrada.
- Metricas (500#220 parcial): contadores internos por area —
  quando a avaliacao cai para a reserva sem motor, quando uma
  liquidacao de rating se perde, quando o motor esta ocupado,
  quando o rate-limit recusa e quando o anti-farm encolhe um
  ganho. Antes isso so aparecia solto no log; agora tem total
  no processo para enxergar rajada ou gotejamento. Sem dado
  pessoal e sem mudar nenhum comportamento do jogo.
- Avaliacao (foco novo): bateria fixa de benchmark rerodada
  com 18/18 posicoes certas e zero divergencias; nenhum
  padrao novo entrou e os limites documentados (Greek gift e
  garfo sob o teto) seguem travados para correcao futura com
  prova.
- Sem mudanca visual na partida e sem texto novo de tela.

# Capybara Chess Beta 0.9.0-beta.225

## Rodada continua — bateria ampliada II e analise cancelavel

MELHORIAS_500: 1 fechado (380) — 449 feitos / 51 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta225_eval.py, tests/test_beta225_backend.py,
tools/eval_benchmark.py.

- Avaliacao (foco novo): bateria de benchmark ampliada de 13
  para 18 posicoes provaveis pelas regras, sondadas uma a uma
  com o mate verificado por python-chess antes de cobrar da
  heuristica — mate en passant (descoberto de torre), mate de
  roque descoberto (O-O), mate afogado em 2 com sacrificio
  Qg8+, mate de promocao a cavalo e armadilha de afogamento
  (vale empate, cp 0), todos com espelho das pretas travado
  no teste. Nenhum caso divergiu do esperado, entao nenhum
  padrao novo entrou: PRECISION_VERSION segue 87 e os limites
  documentados (Greek gift, garfo sob o teto) seguem travados.
- Analise (500#380 fechado): a analise da partida inteira
  agora e cancelavel. Sair da revisao (fechar, abrir outra
  partida ou fechar a pagina) aborta o pedido e avisa o
  servidor, que para o calculo na proxima posicao e libera a
  vaga na hora — antes o calculo seguia ate ~42 s com ninguem
  olhando. Cancelada nao grava cache parcial; o botao Avaliar
  volta ao normal sem alerta. So um dos jogadores cancela.
- Sem mudanca visual na partida e sem texto novo de tela.

# Capybara Chess Beta 0.9.0-beta.224

## Rodada continua — benchmark ampliado, metricas do motor e lockfile pinado

MELHORIAS_500: 2 fechados (354, 357) — 448 feitos / 52 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta224_eval.py, tests/test_beta224_engine.py,
tests/test_beta224_backend.py, tools/eval_benchmark.py.

- Avaliacao (foco novo): bateria de benchmark ampliada de 9 para
  13 posicoes com casos novos provaveis pelas regras sondados um
  a um — promocao com mate em 1 (brancas e espelho das pretas),
  mate afogado Nf7#, mate Qg7#, captura en passant (brancas e
  pretas) e livro Najdorf (B90). Nenhum caso divergiu do
  esperado, entao nenhum padrao novo entrou: PRECISION_VERSION
  segue 87 e os limites documentados (Greek gift, garfo sob o
  teto) seguem travados como estao.
- Motor (500#354 fechado): o pool do Stockfish agora conta
  espera, busy, motores criados/descartados/devolvidos e falhas
  de encerramento; o busy tambem aparece no log do servidor com
  o retrato do pool. O /health publico segue minimo de proposito.
- Motor (500#357 fechado): teste prova que motor travado no meio
  da busca e morto de verdade, o slot e liberado e nenhum
  processo fica vazado; motor saudavel volta ao pool normalmente.
- Dependencias (500#91/#411 parcial): requirements.lock.txt com
  a arvore completa pinada (diretas + transitivas) e conferencia
  automatica no CI contra o requirements.txt; os hashes sob o
  Python 3.14 do deploy seguem pendentes, registrados nas listas.
- Sem mudanca visual, sem rota nova e sem texto novo de tela.

# Capybara Chess Beta 0.9.0-beta.223

## Rodada continua — benchmark fixo da avaliacao, imagem base por digest e actions pinadas por SHA

MELHORIAS_500: 3 fechados (93, 95, 414) — 446 feitos / 54 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta223_eval.py,
tests/test_beta223_backend.py, tools/eval_benchmark.py.

- Avaliacao (foco novo de 2026-12-12): bateria fixa de
  benchmark criada (tests/test_beta223_eval.py) com posicoes
  conhecidas e resultado esperado pelas regras — mate em 1
  (Qxf7# e mate de fileira), dama pendurada salva pelo
  material, recaptura obvia como melhor lance, captura de
  torre, promocao, afogamento e livro (inicial + Morphy C70).
  A ferramenta offline tools/eval_benchmark.py compara a
  heuristica sem motor com o Stockfish profundo local quando
  ha binario (sem binario, avisa e nao inventa numero).
  Limites documentados com evidencia (sem correcao nesta
  rodada): sacrificio Greek gift so no SEE-lite na
  heuristica de fallback (Stockfish profundo avalia a
  posicao como vencida) e garfo de cavalo sob o teto de
  ameacas valendo o material parado (Stockfish acha mate
  em 5 no lance do garfo).
  PRECISION_VERSION segue 87 (nenhum padrao novo).
- Infra (500#93 fechado): imagem base do Dockerfile pinada
  pelo digest sha256 do manifest list de
  python:3.14-slim-bookworm (conferido no Docker Hub).
- Infra (500#95 e #414 fechados): toda action dos workflows
  pinada pelo SHA do commit da tag, com a versao em comentario
  (checkout v4, setup-python v5, upload-artifact v4, CodeQL
  v3); permissions restrito ja existia e o Dependabot semanal
  propoe SHA/digest novos. Parciais honestos: #92 (gitleaks
  segue fora, decisao do dono), #94/#413 (apt stockfish sem
  versao de proposito, com o motivo no Dockerfile).
- Sem mudanca visual, sem rota nova, sem polling novo.

# Capybara Chess Beta 0.9.0-beta.222

## Rodada continua — peao pronto para capturar as linhas ligando a copia, timeouts do bot nomeados e auditoria de aria-hidden XV

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta222_backend.py,
tests/test_beta222_eval.py, tests/test_beta222_frontend.py.

- Avaliacao/minerais: peao de quem moveu ja pronto para
  capturar para a casa das linhas do rei (fileira, coluna
  ou diagonal, casa ocupada por adversario que nao o rei)
  liga a copia de conferencia do mate quieto mesmo com
  candidato irrelevante (PRECISION_VERSION 87); captura
  sem mate, casa vazia/propria/fora das linhas nao
  disparam. Nas brancas o ponta a ponta segue sem o mate
  pelo teto preexistente de 2 ameacas.
- Backend (MELHORIAS_300 #100, parcial): timeouts da busca
  do bot nomeados em core/engine.py
  (ENGINE_BOT_TIMEOUT_FAST_SECONDS = 0,5 s no ramo rapido e
  ENGINE_BOT_TIMEOUT_SLOW_SECONDS = 4,5 s no normal),
  mesmos valores.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural XV — todo aria-hidden estatico do template
  (64) vale "true". Sem mudanca visual.

## Rodada anterior — peao pronto para avanco duplo ligando a copia, espera rapida do motor nomeada e auditoria de roles XIV

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta221_backend.py,
tests/test_beta221_eval.py, tests/test_beta221_frontend.py.

- Avaliacao/minerais: peao de quem moveu na fileira
  inicial ja pronto para o avanco duplo para a casa das
  linhas do rei (casa do meio e casa do destino vazias na
  fileira, coluna ou diagonal) liga a copia de conferencia
  do mate quieto mesmo com candidato irrelevante
  (PRECISION_VERSION 86); avanco duplo bloqueado no meio
  ou no destino, peao longe das linhas ou avanco sem mate
  nao disparam. Nas brancas o ponta a ponta segue no
  material pelo teto preexistente de 2 ameacas.
- Backend (MELHORIAS_300 #100, parcial): espera rapida de
  0,25 s por vaga no pool do motor nomeada em
  core/engine.py (ENGINE_WAIT_TIMEOUT_FAST_SECONDS no ramo
  rapido do lance do bot), mesmo valor.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural XIV — todo role estatico do template (106)
  pertence ao conjunto travado de 12 valores ARIA. Sem
  mudanca visual.

## Rodada anterior — peao pronto para avancar as linhas ligando a copia, espera do motor nomeada e auditoria de tabindex XIII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta220_backend.py,
tests/test_beta220_eval.py, tests/test_beta220_frontend.py.

- Avaliacao/minerais: peao de quem moveu ja pronto para
  avancar para a casa das linhas do rei (casa de avanco
  vazia na fileira, coluna ou diagonal) liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante (PRECISION_VERSION 85); avanco bloqueado,
  peao longe das linhas ou avanco sem mate nao disparam.
- Backend (MELHORIAS_300 #100, parcial): espera padrao
  de 2 s por vaga no pool do motor nomeada em
  core/engine.py (ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS no
  padrao, no saneamento e no ramo nao-rapido do bot),
  mesmo valor; o ramo rapido de 0,25 s segue literal de
  proposito.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural XIII — todo tabindex estatico do template
  (15) vale 0 ou -1, nenhum positivo. Sem mudanca visual.

## Rodada anterior — cavalo pronto para as linhas ligando a copia, timeout do motor nomeado e auditoria de svgs XII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta219_backend.py,
tests/test_beta219_eval.py, tests/test_beta219_frontend.py.

- Avaliacao/minerais: cavalo de quem moveu ja pronto
  para a casa das linhas do rei (casa vazia da fileira,
  coluna ou diagonal apoiada por outra peca de quem moveu
  e sem ataque do adversario) liga a copia de conferencia
  do mate quieto mesmo com candidato irrelevante
  (PRECISION_VERSION 84); sem apoio, casa ocupada, casa
  defendida ou cavalo longe nao disparam.
- Backend (MELHORIAS_300 #100, parcial): timeout padrao
  de 10 s do motor nomeado em core/engine.py
  (ENGINE_DEFAULT_TIMEOUT_SECONDS no aquecimento e na
  criacao avulsa, 8 usos), mesmo valor; a formula de Elo
  e o wait_timeout de 2 s seguem literais de proposito.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural XII — todo <svg> inline do template (34)
  tem aria-hidden="true". Sem mudanca visual.

## Rodada anterior — deslizante pronta para o mate nas linhas ligando a copia, curas de rating nomeadas e auditoria de selects XI

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta218_backend.py,
tests/test_beta218_eval.py, tests/test_beta218_frontend.py.

- Avaliacao/minerais: deslizante de quem moveu ja pronta
  para o mate nas linhas do rei (casa vazia da fileira,
  coluna ou diagonal apoiada por outra peca de quem moveu
  e sem ataque do adversario) liga a copia de conferencia
  do mate quieto mesmo com candidato irrelevante
  (PRECISION_VERSION 83); sem apoio, casa ocupada, casa
  defendida pelo adversario ou cavalo pronto para as
  linhas nao disparam.
- Backend (MELHORIAS_300 #100, parcial): curas de rating
  400 do resto de core/rating.py passam pelo nome
  (INITIAL_RATING), mesmo valor; os COALESCE do SQL
  seguem literais de proposito.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural XI — todo <select> real (15) e toda
  <textarea> (4) do template tem atributo id. Sem mudanca
  visual.

## Rodada anterior — deslizante pronta para o mate na zona ligando a copia, rating inicial nomeado e auditoria de inputs X

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta217_backend.py,
tests/test_beta217_eval.py, tests/test_beta217_frontend.py.

- Avaliacao/minerais: deslizante de quem moveu ja pronta
  para o mate na zona de perigo (casa vazia da zona
  apoiada por outra peca de quem moveu e sem ataque do
  adversario) liga a copia de conferencia do mate quieto
  mesmo com candidato irrelevante
  (PRECISION_VERSION 82); sem apoio, casa ocupada, casa
  defendida pelo adversario ou deslizante longe nao
  disparam.
- Backend (MELHORIAS_300 #100, parcial): rating inicial
  (400) nomeado em core/rating.py (INITIAL_RATING),
  mesmo valor.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural X — todo <input> do template (42) tem
  atributo id. Sem mudanca visual.

## Rodada anterior — cavalo pronto para o salto do mate no anel ligando a copia, K FIDE nomeado e auditoria de links IX

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta216_backend.py,
tests/test_beta216_eval.py, tests/test_beta216_frontend.py.

- Avaliacao/minerais: cavalo de quem moveu ja pronto para
  o salto do mate no anel do rei (casa vazia do anel de
  cavalo do rei apoiada por outra peca de quem moveu e sem
  ataque do adversario) liga a copia de conferencia do
  mate quieto mesmo com candidato irrelevante
  (PRECISION_VERSION 81); sem apoio, casa ocupada, casa
  defendida pelo adversario ou cavalo longe nao disparam.
- Backend (MELHORIAS_300 #100, parcial): escala de
  expectativa de Elo (teto 400.0) e K FIDE (limiar 2400,
  K 10/20) nomeados em core/rating.py, mesmos valores.
- Frontend (MELHORIAS_300 #300, parcial): auditoria
  estrutural IX — toda ancora target=_blank do template
  (5) tem rel contendo noopener. Sem mudanca visual.

## Rodada anterior — peao na segunda ligando a copia do mate, piso de moedas do bot nomeado e auditoria de links VIII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta215_backend.py,
tests/test_beta215_eval.py, tests/test_beta215_frontend.py.

- Avaliacao/minerais: peao de quem moveu na segunda fileira
  relativa com a casa de promocao (seis casas adiante) na
  fileira, coluna ou diagonal do rei liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante — antes o cavalo quieto g1-h3 com peao em a2
  valia o material parado embora a2-a3 fosse mate em 1
  (xeque do peao na terceira, sem promover). Agora o
  avanco e conferido lance a lance (9980 pelas respostas e
  ponta a ponta; espelho -9980). Peao so na primeira,
  avanco bloqueado, promocao fora das linhas e avanco sem
  mate nao disparam. PRECISION_VERSION 80. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio. O
  teto preexistente de 2 ameacas de mate precificadas por
  posicao segue valendo. Limite restante honesto:
  candidato quieto que bloqueia longe a interposicao do
  defensor segue sem preco quando nao toca
  zona/linhas/diagonal/anel, nao captura o defensor e nao
  ha peao de quem moveu na segunda/terceira/quarta/quinta/
  sexta/setima com promocao nas linhas.
- Backend (300#100 parcial): piso de meios-lances das
  moedas contra bot (GAME_BOT_COINS_MIN_PLIES = 10, o
  < 10 de award_bot_coins) nomeado em blueprints/game.py;
  mesmo valor. AST normalizado identico ao travado desde
  a Beta 213 (mesmo hash).
- Frontend (300#300 parcial): auditoria estrutural VIII —
  todo <a> do template (6) tem href nao vazio. Sem mudanca
  visual; auditorias anteriores e painel de tempos mantidos.
- CAPTCHA fora de escopo por decisao de Gabriel em
  2026-12-12 (nao implementar); decisoes de 2026-12-11
  23:06 ja implementadas na Beta 159.

# Capybara Chess Beta 0.9.0-beta.214

## Rodada continua — peao na terceira ligando a copia do mate, divisor de minutos nomeado, painel de tempos por lance e auditoria de imagens VII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta214_backend.py,
tests/test_beta214_eval.py, tests/test_beta214_frontend.py.

- Avaliacao/minerais: peao de quem moveu na terceira fileira
  relativa com a casa de promocao (cinco casas adiante) na
  fileira, coluna ou diagonal do rei liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante — antes o cavalo quieto g1-h3 com peao em a3
  valia o material parado (1390) embora a3-a4 fosse mate
  em 1 (xeque do peao na quarta, sem promover). Agora o
  avanco e conferido lance a lance (9980 pelas respostas e
  ponta a ponta; espelho -9980). Peao so na segunda,
  avanco bloqueado, promocao fora das linhas e avanco sem
  mate nao disparam. PRECISION_VERSION 79. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio. O
  teto preexistente de 2 ameacas de mate precificadas por
  posicao segue valendo.
- Backend (300#100 parcial): divisor do ritmo inicial
  (GAME_LAG_SECONDS_PER_MINUTE = 60.0, o / 60.0 do
  orcamento de lag) nomeado em blueprints/game.py; mesmo
  valor. AST normalizado identico ao travado desde a
  Beta 213 (mesmo hash).
- Frontend (300#300 parcial + pedido do Gabriel): botao
  Tempos no painel lateral da partida (padrao desligado,
  sem poluir a tela) que mostra por lance o tempo gasto
  para jogar e o relogio restante ao jogar, calculado dos
  relogios gravados no historico, traduzido nos 7 idiomas;
  auditoria estrutural nova VII — toda <img> real do
  markup/strings JS (32) tem atributo alt; regra do toast
  em modo foco byte a byte (1x); 490 ids sem duplicar.

# Capybara Chess Beta 0.9.0-beta.213

## Rodada continua — peao na quarta ligando a copia do mate, casas do historico nomeadas e auditoria de botoes VI

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta213_backend.py,
tests/test_beta213_eval.py, tests/test_beta213_frontend.py.

- Avaliacao/minerais: peao de quem moveu na quarta fileira
  relativa com a casa de promocao (quatro casas adiante) na
  fileira, coluna ou diagonal do rei liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante — antes o cavalo quieto g1-h3 com peao em a4
  valia o material parado (1390) embora a4-a5 fosse mate
  em 1 (xeque do peao na quinta, sem promover). Agora o
  avanco e conferido lance a lance (9980 pelas respostas e
  ponta a ponta; espelho -9980). Peao so na terceira,
  avanco bloqueado, promocao fora das linhas e avanco sem
  mate nao disparam. PRECISION_VERSION 78. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio. O
  teto preexistente de 2 ameacas de mate precificadas por
  posicao segue valendo.
- Backend (300#100 parcial): casas decimais dos relogios
  gravados por item do historico (GAME_HISTORY_CLOCK_DECIMALS
  = 3, os 10 round(..., 3) restantes das rotas de
  criacao/movimento/resgate) nomeadas em
  blueprints/game.py; mesmo valor. AST normalizado
  retravado na Beta 213 com prova de um unico no
  diferente (o uso pre-existente na normalizacao do
  historico vira o literal 3 no dump; os 10 usos novos ja
  eram literal 3). LIMIT, * 86400, codigos HTTP e
  conversoes de unidade seguem literais de proposito.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova VI — todo botao estatico do
  template (284) tem nome acessivel (texto visivel,
  aria-label ou title), fora ui-dialog-cancel e
  ui-dialog-ok, cujo texto o dialogo de UI define em
  runtime (textContent de okText/cancelText); regra do
  toast em modo foco preservada byte a byte (1x);
  auditorias GGG/HHH/III/IV/V mantidas; 489 ids sem
  duplicar.

# Capybara Chess Beta 0.9.0-beta.212

## Rodada continua — peao na quinta ligando a copia do mate, casas do relogio nomeadas e auditoria de assets V

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta212_backend.py,
tests/test_beta212_eval.py, tests/test_beta212_frontend.py.

- Avaliacao/minerais: peao de quem moveu na quinta fileira
  relativa com a casa de promocao (tres casas adiante) na
  fileira, coluna ou diagonal do rei liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante — antes o cavalo quieto g1-h3 com peao em a5
  valia o material parado (1810) embora a5-a6 fosse mate
  em 1 (xeque do peao na sexta, sem promover). Agora o
  avanco e conferido lance a lance (9980 pelas respostas;
  espelho -9980 pelas respostas e ponta a ponta). Peao so
  na quarta, avanco bloqueado, promocao fora das linhas e
  avanco sem mate nao disparam. PRECISION_VERSION 77.
  Livro sem linhas novas; minerais sem numeros/sem
  sacrificio. O teto preexistente de 2 ameacas de mate
  precificadas por posicao segue valendo (nesta posicao os
  mates de bispo consomem o teto ponta a ponta).
- Backend (300#100 parcial): casas decimais do relogio
  exibido no payload (GAME_CLOCK_DISPLAY_DECIMALS = 1, os
  round(..., 1) dos payloads) nomeadas em
  blueprints/game.py; mesmo valor; as casas do historico
  (3) seguem literais de proposito (o nome
  GAME_HISTORY_CLOCK_DECIMALS ja existia no dump travado
  da Beta 185). LIMIT, * 86400, codigos HTTP e conversoes
  de unidade seguem literais de proposito. AST
  normalizado identico ao travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova V — todo asset local
  referenciado pelo template (14 caminhos) e pelo service
  worker (literais do shell + pecas e skins geradas, 45
  caminhos) existe em static/; regra do toast em modo foco
  preservada byte a byte (1x); auditorias GGG/HHH/III/IV
  mantidas; 489 ids sem duplicar.

# Capybara Chess Beta 0.9.0-beta.211

## Rodada continua — peao na sexta ligando a copia do mate, digest do empate nomeado e auditoria de handlers IV

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta211_backend.py,
tests/test_beta211_eval.py, tests/test_beta211_frontend.py.

- Avaliacao/minerais: peao de quem moveu na sexta fileira
  relativa com a casa de promocao (duas casas adiante) na
  fileira, coluna ou diagonal do rei liga a copia de
  conferencia do mate quieto mesmo com candidato
  irrelevante — antes o cavalo quieto g1-h3 com peao em b6
  valia o material parado embora b6-b7 fosse mate em 1
  (xeque do peao na setima, sem promover). Agora o avanco e
  conferido lance a lance (9980 pelas respostas, ponta a
  ponta 9980; espelho -9980). Peao so na quinta, avanco
  bloqueado, promocao fora das linhas e avanco sem mate
  nao disparam. PRECISION_VERSION 76. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio. O teto
  preexistente de 2 ameacas de mate precificadas por
  posicao segue valendo.
- Backend (300#100 parcial): tamanho do sorteio do empate
  contra bot (GAME_BOT_DRAW_DIGEST_BYTES = 1, o
  token_bytes(1) de segredo do servidor) nomeado em
  blueprints/game.py; mesmo valor; LIMIT, * 86400,
  codigos HTTP e conversoes de unidade seguem literais
  de proposito. AST normalizado identico ao travado
  desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova IV — todo handler inline
  onclick do template (268 atributos, 148 funcoes
  distintas) chama funcao definida no JS, 0 faltando;
  regra CSS do toast em modo foco preservada byte a
  byte (1x); 489 ids estaticos sem duplicar.

# Capybara Chess Beta 0.9.0-beta.210

## Rodada continua — peao ja na setima ligando a copia do mate, FNV/cooldown nomeados e auditoria de label/aria III

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta210_backend.py,
tests/test_beta210_eval.py, tests/test_beta210_frontend.py.

- Avaliacao/minerais: peao de quem moveu ja na setima
  fileira relativa com a casa de promocao na fileira,
  coluna ou diagonal do rei liga a copia de conferencia
  do mate quieto mesmo com candidato irrelevante — antes
  a copia so rodava por outro ramo de relevancia e o
  cavalo quieto b1-c3 com peao em a7 valia o material
  parado (620) embora a7-a8=D# fosse mate em 1. Agora a
  promocao e conferida lance a lance (mate em 2, 9980;
  espelhos -9980). Promocao bloqueada por torre, promocao
  fora das linhas, peao so na sexta e interposicao em e8
  nao disparam. Custo medido na amostra seed 210 (995
  chamadas ao gatilho): 276,8 ms antes contra ~288 ms
  depois (+0,011 ms/chamada). PRECISION_VERSION 75.
  Livro sem linhas novas; minerais sem numeros/sem
  sacrificio. O teto preexistente de 2 ameacas de mate
  precificadas por posicao segue valendo.
- Backend (300#100 parcial): assinatura FNV-1a do
  historico (offset 0x811C9DC5, primo 0x01000193 e
  mascara 0xFFFFFFFF de 32 bits) e cooldown do empate
  apos recusa (2 meios-lances) nomeados em
  blueprints/game.py; mesmos valores; LIMIT, * 86400,
  codigos HTTP e conversoes de unidade seguem literais
  de proposito. AST normalizado identico ao travado
  desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova III — todo destino de
  `for=` de label (12), `aria-labelledby` (15 attrs,
  13 tokens) e `aria-controls` (15 attrs, 13 tokens)
  resolve para id estatico do template (37 destinos,
  0 faltando; `aria-describedby` segue com 0 atributos,
  travado); regra CSS do toast em modo foco byte a
  byte (1x); 489 IDs sem duplicar.

## Rodada continua — promocao de peao na ameaca de mate precificada, limiar 5xx/tokens nomeados e auditoria de seletores CSS HHH

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta209_backend.py,
tests/test_beta209_eval.py, tests/test_beta209_frontend.py.

- Avaliacao/minerais: os dois limites de peao da ameaca
  de mate em 1 fecham — peao que pousa na setima fileira
  com a casa de promocao nas linhas do rei entra na
  relevancia (a6-a7 contra rei em g8, promocao em a8 na
  fileira do rei), e na copia de conferencia os peoes de
  quem moveu sempre geram lances, entao promocao de peao
  que nao e o movido e nao ataca a zona (a7-a8=D) e
  precificada pelas respostas (mate em 2, 9980; espelhos
  -9980). Promocao bloqueada, setima sem promocao nas
  linhas e quietos sem mate nao disparam. Custo medido
  sem mudanca (86,5 vs 86,4 ms/posicao na amostra seed
  209). PRECISION_VERSION 74. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Backend (300#100 parcial): limiar de erro de servidor
  (500) e tamanhos de token do nome de convidado (9), da
  lease do bot (8) e do savepoint das missoes (6)
  nomeados em blueprints/game.py; mesmos valores; LIMIT,
  * 86400, codigos HTTP e conversoes de unidade seguem
  literais de proposito. AST normalizado identico ao
  travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova HHH — todo seletor #id do CSS
  do projeto (117 distintos) resolve para id existente
  no template, criado em runtime ou montado pelo JS,
  fora 4 seletores mortos travados por nome (beta-tip,
  beta-highlights, bot-picker, install-app-btn).

# Capybara Chess Beta 0.9.0-beta.208

## Rodada continua — mate descoberto por peca entre deslizante e rei precificado, tetos de leitura nomeados e auditoria de ids GGG

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta208_backend.py,
tests/test_beta208_eval.py, tests/test_beta208_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 descoberto
  precificada tambem quando a peca que sai da linha nao
  ataca zona/linha nenhuma do rei na posicao atual (limite
  documentado desde a Beta 207): cavalo em b8 bloqueando a
  torre a8 sai e a torre fecha a fileira no rei em g8 — a
  copia de conferencia agora gera as pecas de quem moveu
  entre uma deslizante propria e o rei, e a precificacao
  por respostas decide o valor (mate em 2, 9980; espelho
  -9980 ponta a ponta). Segundo bloqueador na fileira e
  lance quieto nao disparam. PRECISION_VERSION 73. Livro
  sem linhas novas; minerais sem numeros/sem sacrificio.
- Backend (300#100 parcial): teto do tempo medido pelo
  cliente (3600000 ms) e teto do history_len do poll
  (100000) nomeados em blueprints/game.py, e o teto de
  percentual da analise importada reusado no _number da
  accuracy avulsa (era literal 100); mesmos valores;
  LIMIT e * 86400 do SQL seguem literais de proposito.
  AST normalizado identico ao travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova GGG — todo id literal
  referenciado pelo JS (365 distintos) existe nos 489 ids
  estaticos do template ou e um dos 5 criados em runtime
  via .id=, 0 mortos.

# Capybara Chess Beta 0.9.0-beta.207

## Rodada continua — mate de longe de deslizante distante em candidato relevante precificado, constantes do FEN/chat/icone nomeadas e auditoria de className FFF

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta207_backend.py,
tests/test_beta207_eval.py, tests/test_beta207_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 de longe por
  deslizante distante precificada tambem quando o candidato
  ja era relevante pela zona do rei (limite documentado desde
  a Beta 206): cavalo cobre a fuga em f8 e a torre h1 fecha
  em h8; dama cobre e7/f8 e o bispo e2 fecha em h5 — antes a
  copia de conferencia nao gerava a deslizante distante e o
  lance seguia sem a precificacao por respostas da ameaca;
  agora entra e vale pelas respostas (720/-330, ameaca
  paravel nao infla para mate; espelho -540). Segundo
  defensor de h8 e lance quieto nao disparam.
  PRECISION_VERSION 72. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Backend (300#100 parcial): campos do FEN comparados (4,
  4 usos), cursor do chat (2147483647) e tamanho do icone da
  analise importada (4, 2 usos) nomeados em
  blueprints/game.py, mesmos valores; LIMIT e * 86400 do SQL
  seguem literais de proposito. AST normalizado identico ao
  travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova FFF — toda classe literal de
  className (63 atribuicoes, 104 tokens distintos) resolve
  para regra CSS ou uso no markup, fora as 6 excecoes pinadas
  (5 utilitarias do Tailwind em runtime + 1 prefixo
  concatenado).

# Capybara Chess Beta 0.9.0-beta.206

## Rodada continua — mate de cavalo ao capturar o defensor do anel precificado, divisor ms->s nomeado e auditoria de variaveis CSS EEE

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta206_backend.py,
tests/test_beta206_eval.py, tests/test_beta206_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 pelo salto do
  cavalo precificada ao capturar o defensor do anel do rei
  (limite documentado desde a Beta 205): torre b1xb5 toma
  o cavalo que era o unico defensor de d6 contra o rei em
  e8 (casa do mate no anel de cavalo, fora das linhas do
  rei) — valia 1350 e passa a valer mate em 2 (9980;
  espelho -9980). Segundo defensor e lances quietos sem
  mate nao disparam; nenhum outro detector silencioso
  dispara nesta posicao, antes nem depois.
  PRECISION_VERSION 71. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Backend (300#100 parcial): divisor ms->s (1000.0, 6 usos
  de conversao do pensamento do bot, credito de lag e
  desconto do resgate) nomeado em blueprints/game.py,
  mesmo valor; os * 86400 do SQL seguem literais de
  proposito. AST normalizado identico ao travado desde a
  Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova EEE — toda variavel CSS usada
  por var() (55 referencias, 32 distintas) tem definicao
  nas folhas do projeto e toda definicao e usada (32/32,
  0 mortas, 0 orfas).

# Capybara Chess Beta 0.9.0-beta.205

## Rodada continua — mate de longe na diagonal do rei precificado, espera do bot nomeada e auditoria de classes DDD

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta205_backend.py,
tests/test_beta205_eval.py, tests/test_beta205_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 de longe na
  diagonal do rei precificada na heuristica sem Stockfish
  (limite documentado desde a Beta 204, espelho da
  fileira/coluna): dama a8-c8 ataca c5 sem tocar a zona nem
  as linhas do rei g1 e o cavalo que sai de d2 descobre o
  bispo c1 ameacando a casa e3 coberta pela dama — valiam o
  material parado e passam a valer mate em 2 (9980;
  espelhos -9980). Segundo defensor e lances quietos sem
  mate nao disparam. Custo total inalterado (93,0 ->
  94,0 ms/posicao na mesma amostra, ruido).
  PRECISION_VERSION 70. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Backend (300#100 parcial): espera indicada quando o lance
  do bot nao persistiu (1000 ms, 2 caminhos) e prefixo de
  FEN da busca por posicao (32 caracteres, 2 fatiamentos)
  nomeados em blueprints/game.py, mesmos valores; o
  substr(..., 1, 32) do SQL segue literal de proposito.
  AST normalizado identico ao travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova DDD — toda classe literal
  operada por classList resolve para regra CSS ou uso no
  markup, com contagens travadas (395 referencias, 61
  distintas, 0 mortas fora as 5 utilitarias do Tailwind
  geradas em runtime).

# Capybara Chess Beta 0.9.0-beta.204

## Rodada continua — mate de longe na coluna do rei precificado e auditoria de labels CCC

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta204_eval.py,
tests/test_beta204_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 de longe na coluna
  do rei precificada na heuristica sem Stockfish (limite
  documentado desde a Beta 203, espelho exato da fileira):
  dama a8-h8 ataca g8 sem tocar a zona do rei g1 e o bispo
  que sai da fileira 8 descobre a torre a8 ameacando Rg8# —
  valiam o material parado e passam a valer mate em 2
  (9980; espelhos -9980). Segundo defensor e lance quieto
  sem mate nao disparam. Custo total inalterado (~99 ->
  ~102 ms/posicao, ruido). PRECISION_VERSION 69. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Backend: sem mudanca nesta rodada (foco avaliacao,
  frontend e bump de versao; nenhum item novo fechado).
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova CCC — toda referencia literal
  de label for= resolve para id do markup, com contagens
  travadas (12 referencias, 12 distintas, 0 mortas).

# Capybara Chess Beta 0.9.0-beta.203

## Rodada continua — mate de longe na fileira do rei precificado, graça do bot nomeada e auditoria ARIA BBB

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta203_backend.py,
tests/test_beta203_eval.py, tests/test_beta203_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 de longe na fileira
  do rei precificada na heuristica sem Stockfish (limite
  documentado desde a Beta 154): dama b2-a1 ataca a8 sem tocar
  a zona do rei e o bispo que sai da coluna a descobre a torre
  a1 ameaçando Ra8# — valiam o material parado (1200 e 1130) e
  passam a valer mate em 2 (9980; espelhos -9980). Segundo
  defensor e lance quieto sem mate nao disparam. O recorte e
  so a fileira pelo custo medido (2,3%/0,6% dos quietos; custo
  total inalterado). PRECISION_VERSION 68. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Backend (300#100 parcial): graça do pensamento do bot
  (1,0 s, tres caminhos), minimo medido (1 ms) e par completo
  da fila ranqueada (2) em game.py em constantes nomeadas,
  mesmos valores e AST normalizado identico ao travado desde
  a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova BBB — toda referencia literal de
  aria-labelledby/aria-controls resolve para id do markup ou
  criado pelo JS, com contagens travadas (31 referencias,
  27 tokens, 0 mortos).

# Capybara Chess Beta 0.9.0-beta.202

## Rodada continua — qualquer captura do defensor do mate precificada, sorteio/divisor nomeados e auditoria de classes AAA

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta202_backend.py,
tests/test_beta202_eval.py, tests/test_beta202_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 apos capturar o
  defensor do mate precificada para qualquer captura (era o
  limite documentado da Beta 201: captura comum de outra peca
  que ja tocava a zona seguia sem a extensao as linhas do
  rei). Dama b2xb7 toma o bispo que defendia a8 e ja ataca e7:
  valia 1830 sem mate e passa a valer mate em 2 (9980;
  espelho -9980). Segundo defensor de a8 e lance quieto nao
  disparam. PRECISION_VERSION 67. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Backend (300#100 parcial): probabilidade do sorteio de cor
  (0,5, 4 caminhos) e divisor da renovacao da lease do bot
  (4,0) em game.py em constantes nomeadas, mesmos valores e
  AST normalizado identico ao travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova AAA — toda classe literal de
  querySelector/querySelectorAll existe no markup ou em
  string JS (21 classes, 0 mortas).

# Capybara Chess Beta 0.9.0-beta.201

## Rodada continua — defensor capturado en passant precificado, lag nomeado e auditorias YY/ZZ

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta201_backend.py,
tests/test_beta201_eval.py, tests/test_beta201_frontend.py.

- Avaliacao/minerais: ameaca de mate em 1 apos capturar o
  defensor do mate en passant precificada na heuristica sem
  Stockfish — era o limite documentado da Beta 200: a
  capturada era lida na casa de pouso (vazia no en passant).
  Peao e5xd6 en passant toma o peao d5 que defendia e4 e a
  torre a4 ameaca mate na coluna do rei; o lance valia o
  material parado (1900) e passa a valer mate em 2 (9980;
  espelho -9980). Captura diagonal comum de peao do defensor
  tambem dispara; segundo defensor e en passant sem mate nao
  disparam. PRECISION_VERSION 66. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Backend (300#100 parcial): escala do orcamento de lag
  (piso 1,0 s, teto 10,0 s) e janela de plausibilidade da
  medicao do cliente (2,0 s) em game.py em constantes
  nomeadas, mesmos valores e AST normalizado identico ao
  travado desde a Beta 185.
- Frontend (300#300 parcial): sem mudanca visual;
  auditorias estruturais novas YY/ZZ — todo handler inline
  on* chama funcao definida (168 handlers) e todo id literal
  de getElementById existe no markup ou e criado pelo JS
  (354 ids, 4 dinamicos conferidos).

# Capybara Chess Beta 0.9.0-beta.200

## Rodada continua — ameaca de mate apos capturar o defensor precificada, think/guarda/abortos nomeados e auditoria de eventos XX

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta200_backend.py,
tests/test_beta200_eval.py, tests/test_beta200_frontend.py.

- Backend (300#100 parcial): tempo de calculo do bot
  (10000 ms), guarda de empate reivindicavel (8
  meios-lances, nos dois caminhos) e cota de abortos
  (7/24 h, base 6 do restante apos consumir) em game.py
  em constantes nomeadas, mesmos valores e AST
  normalizado identico ao travado desde a Beta 185.
- Avaliacao/minerais: ameaca de mate em 1 apos capturar
  o defensor do mate sem tocar a zona de perigo
  precificada na heuristica sem Stockfish — era o
  limite documentado da Beta 154: cavalo a5xb7 toma o
  bispo que defendia a8 e a torre a1 ameaca mate na
  fileira do rei; o lance valia o material parado
  (1590) e passa a valer mate em 2 (9980; espelho
  -9980). Segundo defensor nao dispara.
  PRECISION_VERSION 65. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual;
  auditoria estrutural nova XX — todo nome literal de
  evento em addEventListener e evento DOM/service
  worker conhecido (79 chamadas, 26 eventos, 0
  desconhecidos).

# Capybara Chess Beta 0.9.0-beta.199

## Rodada continua — recaptura de rei legal precificada na SEE-lite, cache/hash/data nomeados e auditoria dataset XIX

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta199_backend.py,
tests/test_beta199_eval.py, tests/test_beta199_frontend.py.

- Backend (300#100 parcial): teto do cache de assinaturas
  do motor (8), prefixo do hash do avatar do adversario (16)
  e prefixo da data do PGN (10) em game.py em constantes
  nomeadas, mesmos valores e AST normalizado identico ao
  travado desde a Beta 185. O prefixo FEN de 32 do SQL segue
  literal de proposito (casa o indice de expressao).
- Avaliacao/minerais: SEE-lite so conta recaptura de rei
  para casa legal na heuristica sem Stockfish — era o limite
  documentado da Beta 148: peao defendido so pelo rei valia
  o desconto da recaptura mesmo com a casa defendida pelo
  adversario (captura ilegal do rei); cavalo g2-f4 atacando
  o peao d5 e a torre h5 valia o material parado (420) e
  passa a valer a pior resposta (520; espelho -520).
  PRECISION_VERSION 64. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XIX — toda leitura literal dataset.*
  resolve para data-* do markup/string JS ou escrita
  dataset no JS (23 leituras auditadas, 0 mortas).

# Capybara Chess Beta 0.9.0-beta.198

## Rodada continua — defesa mutua com ganho na peca maior precificada, tentativas/lotes/PGN nomeados e auditoria de getElementById XVIII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta198_backend.py,
tests/test_beta198_eval.py, tests/test_beta198_frontend.py.

- Backend (300#100 parcial): tentativas da guarda otimista
  de missao (10), lotes da limpeza legada ao entrar na fila
  (10) e teto do cabecalho PGN (120) em game.py em constantes
  nomeadas, mesmos valores e AST normalizado identico ao
  travado desde a Beta 185. O LIMIT 20 do SQL da limpeza
  segue literal de proposito.
- Avaliacao/minerais: descoberto em peao com defesa mutua e
  ganho de pelo menos um peao na peca maior precificado na
  heuristica sem Stockfish — era o limite documentado da
  Beta 197: peao descoberto defendido so pela peca maior que
  a movida ataca, e essa peca maior defendida so pelo peao,
  com ganho na peca maior de pelo menos um peao, valia o
  material parado (1100) e passa a valer a pior resposta
  (1200; espelho -1200). PRECISION_VERSION 63. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XVIII — toda consulta literal
  getElementById('x') resolve para id estatico ou criado
  pelo JS (354 consultas auditadas, 0 mortas).

# Capybara Chess Beta 0.9.0-beta.197

## Rodada continua — descoberto em peao com defesa mutua precificado, tetos de varredura/payload nomeados e auditoria de labels XVII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta197_backend.py,
tests/test_beta197_eval.py, tests/test_beta197_frontend.py.

- Backend (300#100 parcial): teto da varredura de partidas
  ativas da guarda de analise (300) e padrao de ritmo dos
  payloads de lista/detalhe (180 s + 2 s) em game.py em
  constantes nomeadas, e o limiar de relogio baixo do resgate
  do bot reusado no segundo caminho (era literal 15); mesmos
  valores e AST normalizado identico ao travado desde a
  Beta 185. O SQL da varredura segue com LIMIT 301 literal
  de proposito.
- Avaliacao/minerais: descoberto em peao com defesa mutua
  precificado na heuristica sem Stockfish — era o limite
  documentado das Betas 155 e 164: peao descoberto defendido
  so pela peca maior que a movida ataca, e essa peca maior
  defendida so pelo peao, valia o material parado (1230) e
  passa a valer a pior resposta (1330; espelho -1330).
  PRECISION_VERSION 62. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XVII — toda referencia for= de label no
  template resolve para id estatico ou criado pelo JS
  (12 referencias auditadas, 0 mortas; clique no rotulo sem
  destino nao foca o campo).

# Capybara Chess Beta 0.9.0-beta.196

## Rodada continua — ataque duplo em dois peoes precificado, faixa do TTL da lease nomeada e auditoria de referencias aria XVI

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta196_backend.py,
tests/test_beta196_eval.py, tests/test_beta196_frontend.py.

- Backend (300#100 parcial): faixa valida do TTL da lease de
  pensamento do bot em game.py em constantes nomeadas — piso
  1,0 s e teto 120,0 s do clamp de _claim_bot_thinking,
  mesmos valores e AST normalizado identico ao travado desde
  a Beta 185.
- Avaliacao/minerais: ataque duplo em dois peoes com defesa
  cruzada e movida pendurada precificado na heuristica sem
  Stockfish — era o limite documentado da Beta 193: cavalo
  pendurado atacando dois peoes (um sem defesa, outro
  defendido so por ele) valia o material parado (350) e
  passa a valer a pior resposta (30; espelho -30).
  PRECISION_VERSION 61. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XVI — toda referencia de aria-labelledby,
  aria-describedby, aria-controls e aria-owns no template
  resolve para id estatico ou criado pelo JS (26 referencias
  auditadas, 0 mortas; rotulo de leitor de tela sem destino
  nao passa).

# Capybara Chess Beta 0.9.0-beta.195

## Rodada continua — espeto com peao atras precificado, entropia do id e tetos de importacao nomeados e auditoria de handlers XV

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta195_backend.py,
tests/test_beta195_eval.py, tests/test_beta195_frontend.py.

- Backend (300#100 parcial): entropia do id de partida e
  tetos da validacao de analise importada em game.py em
  constantes nomeadas — bytes do token_urlsafe do id (12, 5
  geracoes), teto de percentual accuracy/win (100, 4 usos),
  teto de cp (+/-100000) e de mate (+/-1000), mesmos valores
  e AST normalizado identico ao travado desde a Beta 185. O
  teto de history_len do poll (100000) e outro dominio e
  segue literal de proposito.
- Avaliacao/minerais: espeto com peao atras defendido so pela
  peca da frente precificado na heuristica sem Stockfish —
  era o limite documentado da Beta 192: dama espeta o peao da
  frente com outro peao atras, defendido so pelo da frente;
  valia o material parado (700) e passa a valer a pior
  resposta (800; espelho -800). PRECISION_VERSION 60. Livro
  sem linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XV — todo nome de funcao chamado por
  handler inline (onclick, onchange etc.) no template esta
  definido no JS inline ou nos JS estaticos (168 handlers
  auditados, 0 mortos; botao morto sem erro visivel nao passa).

# Capybara Chess Beta 0.9.0-beta.194

## Rodada continua — descoberto com defesa cruzada precificado, tetos de leitura nomeados e auditoria de SVG XIV

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta194_backend.py,
tests/test_beta194_eval.py, tests/test_beta194_frontend.py.

- Backend (300#100 parcial): tetos de leitura em game.py em
  constantes nomeadas — meios-lances maximos da avaliacao de
  partida (1000) e mensagens por pagina do chat (100), mesmos
  valores e AST normalizado identico ao travado desde a
  Beta 185. O SQL do chat segue buscando pagina + 1 com literal
  de proposito (f-string mudaria o AST travado sem ganho).
- Avaliacao/minerais: descoberto com defesa cruzada precificado
  na heuristica sem Stockfish — era o limite documentado da
  Beta 155: cavalo sai da frente da torre descobrindo ataque a
  dama e ataca o peao que so a dama defende; valia o material
  parado (-180) e passa a valer a pior resposta (-680; espelho
  +680). PRECISION_VERSION 59. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XIV — toda referencia interna de SVG (<use>
  href="#...", url(#...) de marker-end/fill) resolve para id
  do markup ou criado em string JS (2 referencias auditadas,
  0 mortas; as duas setas de Estudos/gambitos nascem no mesmo
  innerHTML do JS).

# Capybara Chess Beta 0.9.0-beta.193

## Rodada continua — aceite de empate do bot nomeado, ataque duplo pendurado precificado e auditoria de querySelector XIII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta193_backend.py,
tests/test_beta193_eval.py, tests/test_beta193_frontend.py.

- Backend (300#100 parcial): limiares do aceite de empate
  do bot em game.py em constantes nomeadas — teto de
  propostas (3), meios-lances validos minimos (10), empate
  sem vantagem com ate 6 pecas, material -2/0/2 e sorteio
  128/32, mesmos valores e AST normalizado identico ao
  travado desde a Beta 185.
- Avaliacao/minerais: ataque duplo silencioso com defesa
  cruzada e peca movida pendurada precificado na heuristica
  sem Stockfish (cavalo d5 garfa torre b6 e peao b4
  defendido so pela torre, pendurado no peao c6; material
  -200 -> -500, espelho +500; movida defendida segue na
  Beta 162). PRECISION_VERSION 58. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XIII — todo #id literal de querySelector
  resolve para id do markup ou criado pelo JS (17 tokens,
  0 mortos).

# Capybara Chess Beta 0.9.0-beta.192

## Rodada continua — limiares de missoes/selo nomeados, espeto com defesa cruzada precificado e auditoria de rotas XII

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta192_backend.py,
tests/test_beta192_eval.py, tests/test_beta192_frontend.py.

- Backend (300#100 parcial): limiares de missoes/selo em
  game.py em constantes nomeadas — piso de partida real
  (10 meios-lances, missoes e selo), margem de zebra (200),
  patamares 1000/1500/2000, vitoria rapida (20 lances),
  captura rica (5) e xeques (3), mesmos valores e AST
  normalizado identico ao travado desde a Beta 185.
- Avaliacao/minerais: espeto silencioso com defesa cruzada
  da peca de tras precificado na heuristica sem Stockfish
  (dama b1-b5 espeta peao c4 com cavalo d3 atras defendido
  so pelo peao; 480 -> 580, espelho -580; frente defendida,
  segundo defensor e captura da frente nao disparam).
  PRECISION_VERSION 57. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XII — toda URL literal de fetch tem rota
  no servidor ou arquivo /static/ existente (92 URLs, 0 mortas).

# Capybara Chess Beta 0.9.0-beta.191

## Rodada continua — tetos do restore nomeados, peao com destinos atacados precificado e auditoria de getElementById XI

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta191_backend.py,
tests/test_beta191_eval.py, tests/test_beta191_frontend.py.

- Backend (300#100 parcial): tetos do restore e timeout da
  trava de analise em game.py em constantes nomeadas —
  GAME_RESTORE_MAX_HISTORY_ITEMS (600),
  GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES (2) e
  GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS (50.0), mesmos valores
  e AST normalizado identico ao travado desde a Beta 185.
- Avaliacao/minerais: peao encurralado com lances legais,
  mas todos os destinos atacados, precificado no gatilho da
  peca encurralada (cavalo a6->c5: unico lance do peao a4
  pousa em casa atacada; 320 -> 420, espelho -420; peao com
  destino seguro ou defendido nao dispara; caso sem lance
  legal da Beta 187 segue). PRECISION_VERSION 56. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#300 parcial): sem mudanca visual; auditoria
  estrutural nova XI — todo getElementById('...') literal
  resolve para id do markup ou criado pelo JS.

# Capybara Chess Beta 0.9.0-beta.190

## Rodada continua — faixas do bot nomeadas, movida como novo atacante precificada e auditoria de atributos X

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta190_backend.py,
tests/test_beta190_eval.py, tests/test_beta190_frontend.py.

- Backend (300#100 parcial): faixas do numero do bot e
  limiares do ritmo longo do primeiro lance em game.py em
  constantes nomeadas — bot oficial ate 12, bonus desde 701,
  ritmo 900/1800 s com limites de 60/120 s, mesmos valores.
- Avaliacao/minerais: remocao do defensor unico com rei
  impedido e a propria peca movida como novo atacante
  precificada na heuristica sem Stockfish (pousa atacando o
  alvo sem o atacar da origem; alvo que foge nao infla).
  PRECISION_VERSION 55. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend: sem mudanca visual; auditoria estrutural nova
  de seletor [data-...] (atributo real no markup ou criado
  pelo JS).

# Capybara Chess Beta 0.9.0-beta.189

## Rodada continua — premios nomeados, defensor removido com atacante que so ataca depois precificado e auditoria de assets IX

MELHORIAS_500: 0 fechados — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) —
253 feitos / 47 abertos.
Evidencia: tests/test_beta189_backend.py,
tests/test_beta189_eval.py, tests/test_beta189_frontend.py.

- Backend (300#100 parcial): premios de partida em
  blueprints/game.py em constantes nomeadas — tabelas de
  moedas contra bot e PvP por ritmo
  (GAME_BOT_COINS_BY_MODE / GAME_PVP_COINS_BY_MODE) e teto
  do premio (GAME_COIN_AWARD_MAX_AMOUNT = 100000), mesmos
  valores e AST normalizado identico ao travado desde a
  Beta 185; o piso de 10 meios-lances do bot fica
  documentado como igual ao PVP_COINS_MIN_PLIES. Restam
  cotas/leases de game.py e os literais de core/*. Sem
  texto novo.
- Avaliacao/minerais: remocao do defensor unico com o rei
  adversario como unico recapturador impedido pela defesa
  e atacante que so ataca depois do lance (descoberto pela
  saida da movida ou liberado da cravada ao cair o
  cravador) precificada no gatilho proprio (limite da
  Beta 186; cavalo que captura a dama cravadora e unica
  defensora do cavalo encurralado: 1720 -> 2020 na casa,
  espelho -2020; ameaca paravel nao infla). Sem defesa o
  rei recaptura legal e nada dispara. PRECISION_VERSION
  54. Livro sem linhas novas; minerais sem
  numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): versoes alinhadas
  em beta189 (config, service worker e template) e
  auditoria estrutural nova de interacao que falha em
  silencio IX (asset /static/ referenciado no markup, nos
  JS ou no SW que nao existe em static/). Regra do toast
  em modo foco intacta. Sem mudanca visual nem texto novo.

# Capybara Chess Beta 0.9.0-beta.188

## Rodada continua — tradutor PostgreSQL sem vazamentos nas rotas de partida e captura do defensor do encurralado precificada

MELHORIAS_500: 1 fechado (213) — 443 feitos / 57 abertos.
MELHORIAS_300: 0 fechados — 253 feitos / 47 abertos.
Evidencia: tests/test_beta188_backend.py,
tests/test_beta188_eval.py, tests/test_beta188_frontend.py.

- Backend (500#213 FECHADO): contrato de traducao PostgreSQL
  das rotas de partida — todo template SQL de
  blueprints/game.py traduz sem residuo SQLite fora de
  literais. A varredura achou e o tradutor corrigiu
  vazamentos latentes da mesma classe das Betas 54/58:
  julianday/datetime com CAST(...)/COALESCE(...),
  julianday('now', modificador) de presenca, fila e
  expiracao, e rowid -> ctid no desempate de conquistas do
  /auth/me. No SQLite nada muda (tradutor so roda no PG).
- Avaliacao/minerais: captura do defensor unico do alvo
  encurralado precificada (limite restante documentado da
  Beta 153 fechado no caso seguro: sem recapturador efetivo,
  alvo indefeso e sem fuga legal; 900 -> 1130 na casa,
  espelho -1130). PRECISION_VERSION 53. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Frontend: versoes alinhadas em beta188 (config, service
  worker e template) e auditoria de IDs estaticos travada em
  teste (489, nenhum duplicado). Regra do toast em modo foco
  intacta. Sem mudanca visual nem texto novo.

# Capybara Chess Beta 0.9.0-beta.187

## Rodada continua — tetos de criacao nomeados, peao encurralado sem lance legal precificado, CSS do padding fundido e auditoria de referencia ARIA VIII

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta187_backend.py,
tests/test_beta187_eval.py, tests/test_beta187_frontend.py.

- Backend (300#100 parcial): tetos de criacao de partida em
  blueprints/game.py em constantes nomeadas (3 partidas ativas;
  ativas + waiting do criador ate 10), mesmos valores e AST
  normalizado identico ao original; restam demais literais de
  game.py e de core/*. Sem texto novo.
- Avaliacao/minerais: peao encurralado sem nenhum lance legal
  (bloqueado e sem captura) precificado no gatilho de peca
  encurralada (limite documentado da Beta 153 fechado no caso
  seguro; 550 -> 650 na casa, espelho -650; peao com fuga legal
  segue sem preco). PRECISION_VERSION 52. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): regra gemea do padding
  1rem das areas e do #friends-screen no mobile fundida (571
  regras, mapa vencedor 1914 identico), auditoria estrutural
  nova de interacao que falha em silencio VIII (referencia
  ARIA sem destino no markup nem no JS). Toast em modo foco
  intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.186

## Rodada continua — rating de bot nomeado, remocao do defensor com o rei impedido pela defesa, CSS de Estudos/gambitos fatorado e auditoria de consulta por classe VII

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta186_backend.py,
tests/test_beta186_eval.py, tests/test_beta186_frontend.py.

- Backend (300#100 parcial): padrao de rating de bot (500) e
  reserva do perfil classico (1200) em blueprints/game.py em
  constantes nomeadas, faixa valida do bot (200..3000) reusando
  BOT_RATING_MIN/MAX de core.rating, mesmos valores e AST
  normalizado identico ao original; restam demais literais de
  game.py e de core/*. Sem texto novo.
- Avaliacao/minerais: remocao do defensor unico com o rei
  adversario como unico recapturador e a peca movida defendida
  precificada (limite documentado da Beta 160 fechado; 0 ->
  530 na casa, espelho -530; ameaca paravel nao infla),
  sem duplicar a Beta 160. PRECISION_VERSION 51. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): regras gemeas do
  scale no :active, do amarelo 700, do z-index das setas e do
  reduced-motion fundidas (572 regras, 5 declaracoes a menos,
  mapa vencedor 1914 identico), auditoria estrutural nova de
  interacao que falha em silencio VII (classe consultada pelo
  JS sem elemento no markup nem criacao no JS). Toast em modo
  foco intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.185

## Rodada continua — faixa da fila ranqueada nomeada, remocao do controlador da promocao so por captura, CSS do modo foco/cabecalho fatorado e auditoria de interacao silenciosa VI

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta185_backend.py,
tests/test_beta185_eval.py, tests/test_beta185_frontend.py.

- Backend (300#100 parcial): faixa da fila ranqueada e clamp
  de rating plausivel em blueprints/game.py em 10 constantes
  nomeadas (padrao da faixa, limites dos offsets, limiar de
  faixa aberta, teto do max_rating e clamp 100..10000 com a
  reserva 400 reusando NEW_ACCOUNT_RATING), mesmos valores e
  AST normalizado identico ao original; restam demais
  literais de game.py e de core/*. Sem texto novo.
- Avaliacao/minerais: remocao do controlador unico da
  diagonal de promocao com a casa da frente ocupada
  precificada (limite das Betas 168/180 a 184 fechado;
  280 -> 1400 no topo, espelho -1400), sem duplicar as Betas
  152/168/180 a 184. PRECISION_VERSION 50. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): regras gemeas do
  modo foco e do cabecalho mobile fundidas (576 regras, 2
  declaracoes a menos, mapa vencedor 1914 identico),
  auditoria estrutural nova de interacao que falha em
  silencio VI (focavel em aria-hidden, href morto, botao em
  form sem type, input type invalido). Toast em modo foco
  intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.184

## Rodada continua — tempos do resgate do bot nomeados, captura do segundo controlador da promocao, CSS do tablet fatorado e auditoria de atributo silencioso V

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta184_backend.py,
tests/test_beta184_eval.py, tests/test_beta184_frontend.py.

- Backend (300#100 parcial): tempos do resgate do bot no
  /state em blueprints/game.py em 4 constantes nomeadas
  (espera com relogio baixo, limiar, espera normal e teto do
  desconto), mesmos valores e AST normalizado identico ao
  original; restam demais literais de game.py e de core/*.
  Sem texto novo.
- Avaliacao/minerais: defesa descoberta da casa de promocao
  capturando o segundo controlador precificada (limite da
  Beta 183 fechado; 1650 -> 2450 no topo, espelho -2450),
  sem duplicar as Betas 152/168/180 a 183. PRECISION_VERSION
  49. Livro sem linhas novas; minerais sem numeros/sem
  sacrificio.
- Frontend (300#292/#297/#300 parciais): corpos identicos
  dos dois filhos do #game-screen no tablet fundidos em uma
  regra (578 regras, 2 declaracoes a menos, mapa vencedor
  1914 identico), auditoria estrutural nova de atributo que
  falha em silencio V (alt de imagem, role valido, noopener,
  vocabulario aria-*, tabindex nao positivo). Toast em modo
  foco intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.183

## Rodada continua — constantes de saneamento de partida, defesa descoberta da casa de promocao, CSS fatorado e auditoria de alvo inexistente IV

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta183_backend.py,
tests/test_beta183_eval.py, tests/test_beta183_frontend.py.

- Backend (300#100 parcial): saneamento de ritmo e do
  historico gravado em blueprints/game.py em 11 constantes
  nomeadas (piso do relogio, faixa de ritmo, tetos e cortes
  do historico), mesmos valores e AST normalizado identico
  ao original; restam demais literais de game.py e de
  core/*. Sem texto novo.
- Avaliacao/minerais: defesa descoberta da casa de
  promocao com o rei adversario como unico controlador
  precificada (limite das Betas 180 a 182 fechado; material
  parado -> 1730, 1550 e 1720, espelho -1730), sem duplicar
  as Betas 152/180/181/182. PRECISION_VERSION 48. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): largura/altura dos
  tabuleiros de Estudos/gambitos e das setas fatoradas
  (579 regras, 2 declaracoes a menos, mapa vencedor 1914
  identico), auditoria estrutural nova de alvo inexistente
  IV (id duplicado, ancora sem destino, label for sem campo,
  seletor #id sem elemento). Toast em modo foco intacto.
  Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.182

## Rodada continua — constantes dos rate limits de partida, peao movido defendendo a casa de promocao, CSS fatorado e auditoria de referencia silenciosa III

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta182_backend.py,
tests/test_beta182_eval.py, tests/test_beta182_frontend.py.

- Backend (300#100 parcial): rate limits das 23 rotas de
  partida em blueprints/game.py em 24 constantes nomeadas
  (janela comum de 60s + teto de cada rota), mesmos
  valores e AST normalizado identico ao original; restam
  demais literais de game.py e de core/*. Sem texto novo.
- Avaliacao/minerais: peao movido defendendo a casa de
  promocao com o rei adversario como unico controlador
  precificado quando a promocao do proprio peao esta
  parada (limite da Beta 181 fechado; 210 -> 680 e
  210 -> 910, espelhos), sem duplicar as Betas 152/180/181.
  PRECISION_VERSION 47. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 4 subconjuntos
  CSS comuns fatorados (578 regras, 10 declaracoes a
  menos, mapa vencedor 1914 identico), auditoria
  estrutural nova de referencia/valor que falha em
  silencio III (handler inline, addEventListener, arquivo
  local referenciado, hex/unidade, shorthand apos
  longhand, style inline). Toast em modo foco intacto.
  Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.181

## Rodada continua — constantes de auth, rei movido defendendo a casa de promocao, CSS fatorado e auditoria HTML silencioso II

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta181_backend.py,
tests/test_beta181_eval.py, tests/test_beta181_frontend.py.

- Backend (300#100 parcial): dominio inteiro de
  blueprints/auth.py em 20 constantes nomeadas (janela e
  rate limits das 10 rotas, Retry-After, tolerancia de
  marca futura, teto de selos no payload, saneamento,
  hash do avatar, BGM; rating de reserva reusando
  NEW_ACCOUNT_RATING), mesmos valores e AST normalizado
  identico ao original; restam demais blueprints/core.
  Sem texto novo. Achado pre-existente documentado:
  logout_all anonimo recebe 401 antes do rate limit.
- Avaliacao/minerais: rei movido defendendo a casa de
  promocao com o rei adversario como unico controlador
  precificado (limite da Beta 180 fechado; 430 -> 1230,
  espelhos), sem duplicar a ameaca de promocao nem a
  defesa da Beta 180. PRECISION_VERSION 46. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 3 subconjuntos
  CSS comuns fatorados (575 regras, 14 declaracoes a
  menos, mapa vencedor 1914 identico), auditoria
  estrutural nova de HTML que falha em silencio II
  (atributo duplicado, void/self-closing, entidades,
  vocabulario enumerado, submit silencioso, viewport).
  Toast em modo foco intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.180

## Rodada continua — constantes do payload extra do clube, defesa da casa de promocao contra rei controlador, CSS fatorado e auditoria ARIA

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta180_backend.py,
tests/test_beta180_eval.py, tests/test_beta180_frontend.py.

- Backend (300#100 parcial): payload extra do clube em
  social.py virou 29 constantes nomeadas (+1 reusada,
  CLUB_RATING_FALLBACK nos 2 ultimos literais), mesmos
  valores e SQL identico provado por AST normalizado;
  restam demais blueprints e rate limits fora do clube.
  Sem texto novo.
- Avaliacao/minerais: defesa nova da casa de promocao com
  o rei adversario como unico controlador precificada
  (limite das Betas 165-179 fechado), sem duplicar a
  ameaca de promocao nem a defesa cruzada.
  PRECISION_VERSION 45. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 3 subconjuntos CSS
  comuns fatorados (572 regras, 12 declaracoes a menos,
  mapa vencedor 1914 identico), auditoria estrutural nova
  de ARIA/HTML silencioso e 2 svg decorativos com
  aria-hidden. Toast em modo foco intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.179

## Rodada continua — constantes de chat/desafio/enquetes/eventos/torneios/export do clube, peao chegando a setima desobstruindo na promocao, CSS fatorado

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta179_backend.py,
tests/test_beta179_eval.py, tests/test_beta179_frontend.py.

- Backend (300#100 parcial): chat do clube, follow, desafio
  interno, enquetes, eventos, torneios e export CSV em
  social.py viraram 30 constantes nomeadas (rate limits,
  tetos de texto, validade do desafio, faixas de enquete/
  torneio, tetos do export), mesmos valores e SQL identico
  provado por AST normalizado; restam payload extra do
  clube e demais blueprints. Sem texto novo.
- Avaliacao/minerais: peao chegando a setima desobstruindo
  na defesa cruzada da promocao com rei na outra perna
  precificado (limite da Beta 178 fechado), sem duplicar a
  ameaca de promocao. PRECISION_VERSION 44. Livro sem
  linhas novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 3 subconjuntos CSS
  comuns fatorados (569 regras, 9 declaracoes a menos, mapa
  vencedor 1914 identico) e auditoria estrutural nova
  (propriedade orfa sem companheira). Toast em modo foco
  intacto. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.178

## Rodada continua — constantes de clubes, peao desobstruindo na promocao com rei na outra perna, CSS fatorado

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta178_backend.py,
tests/test_beta178_eval.py, tests/test_beta178_frontend.py.

- Backend (300#100 parcial): dominio clubes nao-economicos
  em social.py virou 51 constantes nomeadas numa fonte so
  (rate limits, lista/ranking, nome/descricao/senha, custo
  de criar 600, pedidos/convites, detalhe, textos das
  configuracoes, cargos/mute, codigo de convite), mesmos
  valores e SQL identico provado por AST normalizado;
  restam chat/desafio interno/enquetes/eventos/torneios/
  export do clube e demais blueprints. Sem texto novo.
- Avaliacao/minerais: peao movido desobstruindo na defesa
  cruzada da promocao com rei na outra perna precificado
  (limite das Betas 176/177 fechado): avanco simples/duplo
  ou captura comum sai da frente da deslizante propria.
  PRECISION_VERSION 43. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): subconjuntos CSS
  comuns fatorados e regra morta de checkbox fora (566
  regras, 6 declaracoes a menos, mapa vencedor sem
  alteracao salvo as 2 entradas mortas justificadas) e
  auditoria estrutural nova (scrollbar escondida pareada,
  foco visivel, @supports, transition). Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.177

## Rodada continua — constantes de guerras de clube, desobstrucao en passant com rei na outra perna da promocao, CSS fatorado

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta177_backend.py,
tests/test_beta177_eval.py, tests/test_beta177_frontend.py.

- Backend (300#100 parcial): dominio guerras de clube em
  social.py virou 27 constantes nomeadas numa fonte so
  (rate limits, duracao/prazos, recompensa XP 50/30/20,
  pontuacao 1.0/0.5, tetos de payload/chat), mesmos
  valores e SQL identico provado por AST normalizado;
  restam clubes nao-economicos e demais blueprints.
  Sem texto novo.
- Avaliacao/minerais: desobstrucao en passant na defesa
  cruzada da promocao com rei na outra perna precificada
  (limite das Betas 174/176 fechado): o peao captura en
  passant e sai da frente da deslizante propria enquanto
  o rei ja fazia a outra perna. PRECISION_VERSION 42.
  Livro sem linhas novas; minerais sem numeros/sem
  sacrificio.
- Frontend (300#292/#297/#300 parciais): 3 subconjuntos
  CSS comuns fatorados (563->566 regras, 16 declaracoes
  a menos, mapa vencedor 1916 entradas identico) e
  auditoria estrutural nova (var sem fallback definida,
  animation/@keyframes, cubic-bezier, ID de seletor CSS
  existente; 4 orfaos conhecidos pinados). Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.176

## Rodada continua — constantes de bloqueio/silencio/privacidade, desobstrucao com rei na outra perna da promocao, CSS fatorado

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta176_backend.py,
tests/test_beta176_eval.py, tests/test_beta176_frontend.py.

- Backend (300#100 parcial): dominio bloqueio/silencio/
  preferencias de privacidade em social.py virou 7
  constantes nomeadas numa fonte so (tetos 500/500, rate
  limits 20 escrita/60 leitura-lista), mesmos valores e
  comportamento identico provado por AST normalizado;
  restam clubes nao-economicos, guerras e demais
  blueprints. Sem texto novo.
- Avaliacao/minerais: desobstrucao na defesa cruzada da
  promocao com rei na outra perna precificada (limite das
  Betas 173/175 fechado): a peca movida sai da frente da
  deslizante propria enquanto o rei ja fazia a outra perna.
  PRECISION_VERSION 41. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): subconjuntos CSS
  comuns fatorados (560->563 regras, 26 declaracoes a
  menos, mapa vencedor 1916 entradas identico) e auditoria
  estrutural nova (@media, unidades, funcoes, env,
  combinador, style estatico e el.style do JS). Sem texto
  novo.

# Capybara Chess Beta 0.9.0-beta.175

## Rodada continua — constantes de presentes/amigos/mensagens, perna de rei na defesa cruzada da promocao, CSS gemeo fundido

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta175_backend.py,
tests/test_beta175_eval.py, tests/test_beta175_frontend.py.

- Backend (300#100 parcial): dominio presentes/amigos/
  mensagens em social.py virou 34 constantes nomeadas numa
  fonte so (rate limits, validade/cooldown, tetos de caixa e
  pendentes, tamanhos de texto), mesmos valores e
  comportamento identico provado por AST normalizado;
  restam clubes nao-economicos, guerras, bloqueio/silencio
  e demais blueprints. Sem texto novo.
- Avaliacao/minerais: outra perna de rei na defesa cruzada
  da promocao precificada (limite das Betas 171-174
  fechado): o rei ja defendia a casa de promocao ou ja
  atacava o controlador unico enquanto a peca movida faz a
  outra perna. PRECISION_VERSION 40. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): regras CSS gemeas
  fundidas/removidas (561->560 regras, mapa vencedor sem
  alteracoes) e auditoria estrutural nova (pseudo
  desconhecido, valor enumerado, atributo malformado, IDs
  do JS resolvendo, folha legal auditada). Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.174

## Rodada continua — constantes da economia do clube, en passant na defesa cruzada da promocao, CSS gemeo fundido

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta174_backend.py,
tests/test_beta174_eval.py, tests/test_beta174_frontend.py.

- Backend (300#100 parcial): dominio economia do clube +
  moeda inicial travada em social.py virou 26 constantes
  nomeadas numa fonte so (doacao, tesouraria, teto de
  membros, XP de rotina, meta semanal, nivel/divisao),
  mesmos valores e comportamento identico provado por AST
  normalizado; restam presentes/amigos/mensagens, demais
  areas do clube/guerras e outros blueprints. Sem texto novo.
- Avaliacao/minerais: desobstrucao en passant na defesa
  cruzada da promocao precificada (limite da Beta 173
  fechado): o peao capturado en passant bloqueava a linha
  da deslizante que ataca o controlador unico ou defende a
  casa de promocao. PRECISION_VERSION 39. Livro sem linhas
  novas; minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 4 fusoes de regras
  CSS gemeas (569->561 regras, mapa vencedor identico) e
  auditoria estrutural nova contra declaracao CSS invalida
  descartada em silencio pelo navegador. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.173

## Rodada continua — constantes de estudos/missoes, desobstrucao na defesa cruzada da promocao, CSS gemeo fundido e Safari

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta173_backend.py,
tests/test_beta173_eval.py, tests/test_beta173_frontend.py.

- Backend (300#100 parcial): dominio estudos/missoes em
  user.py virou 16 constantes nomeadas numa fonte so (tetos
  de sincronizacao, rate limits, faixa de mission_id,
  tentativas da escrita guardada), mesmos valores e
  comportamento identico provado por AST normalizado;
  restam custos do social e demais blueprints. Sem texto novo.
- Avaliacao/minerais: desobstrucao na defesa cruzada da
  promocao precificada (limite da Beta 171 fechado): peca
  que sai da frente da deslizante propria cria a perna que
  ataca o controlador unico ou defende a casa de promocao.
  PRECISION_VERSION 38. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 3 fusoes de regras
  CSS gemeas (573->569 regras, mapa vencedor identico) e
  prefixos -webkit- que faltavam para desfoque/selecao no
  Safari/iPhone, com auditoria estrutural nova. Sem texto novo.

# Capybara Chess Beta 0.9.0-beta.172

## Rodada continua — constantes de loja/promo, peao na defesa cruzada da promocao

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parcial 100) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta172_backend.py,
tests/test_beta172_eval.py.

- Backend (300#100 parcial): dominio loja/promo em user.py
  virou 7 constantes nomeadas numa fonte so (tetos de compra
  e resgate, lockout de chute do codigo promocional,
  tentativas da escrita guardada), mesmos valores e
  comportamento identico; restam estudos/missoes, custos do
  social e demais blueprints. Sem texto novo.
- Avaliacao/minerais: a outra perna da defesa cruzada da
  promocao pode ser peao (limite da Beta 171 fechado): peao
  que ataca o controlador unico da casa ou defende a casa
  entra no dilema precificado por respostas; peao cravado
  fora da linha e outra perna de rei seguem fora.
  PRECISION_VERSION 37. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.

# Capybara Chess Beta 0.9.0-beta.171

## Rodada continua — constantes de perfil/avatar, defesa cruzada da promocao, CSS de Estudos/gambitos fundido

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta171_backend.py,
tests/test_beta171_frontend.py, tests/test_beta171_eval.py.

- Backend (300#100 parcial): dominio perfil/avatar em
  user.py virou 17 constantes nomeadas numa fonte so
  (tetos do avatar, nome/bio, custo da troca de nome,
  musica de fundo, rate limits do perfil), mesmos valores
  e comportamento identico provado; restam loja/promo,
  estudos/missoes, custos do social e demais blueprints.
  Sem texto novo.
- Avaliacao/minerais: defesa cruzada da promocao
  precificada na heuristica sem Stockfish (as duas pernas
  do dilema divididas: uma peca ataca o controlador unico
  da casa de promocao e outra defende a casa, com a perna
  da peca movida nova neste lance). Segundo controlador,
  perna preexistente, peca pendurada e ameaca paravel nao
  inflam. PRECISION_VERSION 36. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 5 pares de regras
  gemeas de Estudos/gambitos fundidos e 1 declaracao morta
  fora (579 -> 573 regras), cascata identica provada em
  1911 entradas; auditoria nova trava declaracao morta por
  !important anterior, transition: all, outline: none,
  z-index fora de variavel e content fora de pseudo.
  Visual inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.170

## Rodada continua — constantes do Classico, desobstrucao da promocao, CSS gemeo fundido

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta170_backend.py,
tests/test_beta170_frontend.py, tests/test_beta170_eval.py.

- Backend (300#100 parcial): dominio Classico/Bermuda em
  user.py virou 29 constantes nomeadas numa fonte so
  (bots/escada, simulacao, ranking/pareamento/revanche),
  mesmos valores e SQL identico provado; restam perfil,
  loja/promo, estudos/missoes e demais blueprints.
  Sem texto novo.
- Avaliacao/minerais: desobstrucao da casa de promocao
  precificada na heuristica sem Stockfish (peca propria
  parada na casa de promocao sai dela e libera o peao da
  setima). Controlador presente/casa ja livre/paravel nao
  infla. PRECISION_VERSION 35. Livro sem linhas novas;
  minerais sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 9 regras CSS
  gemeas nao-adjacentes de corpo identico fundidas
  (588 -> 579 regras), cascata identica provada em 1911
  entradas; auditoria nova trava seletor duplicado na
  lista, regra vazia, declaracao duplicada e longhand
  anulado por shorthand. Visual inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.169

## Rodada continua — constantes de presenca/desafio, interferencia na promocao, CSS fundido

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 100, 292, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta169_backend.py,
tests/test_beta169_frontend.py, tests/test_beta169_eval.py.

- Backend (300#100 parcial): presenca e expiracoes/tetos do
  desafio direto viraram 12 constantes nomeadas numa fonte
  so em social.py, mesmos valores e SQL identico provado;
  custos/tetos das demais areas seguem abertos. Sem texto novo.
- Avaliacao/minerais: interferencia na casa de promocao
  precificada na heuristica sem Stockfish (peca defendida
  entre a deslizante unica e a casa libera a promocao).
  Segundo controlador/sem defesa/paravel nao infla.
  PRECISION_VERSION 34. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#300 parciais): 3 pares de regras CSS
  adjacentes de corpo identico fundidos, cascata identica
  provada em 1911 entradas; auditoria nova trava regra
  adjacente duplicada, keyframes e classe/ID mortos.
  Visual inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.168

## Rodada continua — checagens mortas fora, remocao do controlador, CSS morto

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 1 fechado (51; parciais 292, 297, 300) — 253 feitos / 47 abertos.
Evidencia: tests/test_beta168_backend.py,
tests/test_beta168_frontend.py, tests/test_beta168_eval.py.

- Backend (300#51 fechado): as ultimas 13 checagens de
  coluna garantida pelo schema sairam de game.py/user.py;
  valores corrompidos seguem saneados do mesmo jeito e
  base antiga e migrada antes das rotas. Sem texto novo.
- Avaliacao/minerais: remocao do controlador unico da
  casa de promocao precificada na heuristica sem Stockfish
  (capturar quem controla a casa libera a promocao mesmo
  com recaptura). Paravel/segundo controlador nao infla.
  PRECISION_VERSION 33. Livro sem linhas novas; minerais
  sem numeros/sem sacrificio.
- Frontend (300#292/#297/#300 parciais): 10 variaveis CSS
  mortas fora e regras duplicadas fundidas, cascata
  identica provada; auditoria nova trava variavel morta.
  Visual inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.167

## Rodada continua — rotas documentadas, z-index nomeados, controlador da promocao

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 2 fechados (98, 293) — 252 feitos / 48 abertos.
Evidencia: tests/test_beta167_backend.py,
tests/test_beta167_frontend.py, tests/test_beta167_eval.py.

- Backend (300#98 fechado): todas as 138 rotas agora tem
  docstring de contrato e permissao (102 novas, 36
  padronizadas), conferida no gate real de cada uma; so
  documentacao, comportamento identico provado por AST.
- Avaliacao/minerais: ataque ao controlador unico da casa
  de promocao precificado na heuristica sem Stockfish (a
  peca movida ataca quem controla a casa e defende a casa;
  ficar/bloquear/fugir custam o controlador ou a promocao).
  Paravel/segundo controlador nao infla. PRECISION_VERSION
  32. Livro sem linhas novas; minerais sem numeros/sem
  sacrificio.
- Frontend (300#293 fechado): os 36 z-index espalhados nos
  CSS viraram 27 variaveis --z-* nomeadas por camada, com
  os mesmos valores; empilhamento identico provado, visual
  inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.166

## Rodada continua — helper unico de partida, desobstrucao en passant, !important fora

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 2 fechados (41, 95; parcial 293) — 250 feitos / 50 abertos.
Evidencia: tests/test_beta166_backend.py,
tests/test_beta166_frontend.py, tests/test_beta166_eval.py.

- Backend (300#41/#95 fechados): os 8 INSERTs copiados que
  criavam partida (bot, PvP, fila, revanche, restauracao,
  desafio direto, desafio de clube) viraram um helper unico
  insert_game, com os mesmos valores e na mesma transacao de
  quem chama. Comportamento identico provado coluna a coluna.
- Avaliacao/minerais: desobstrucao en passant precificada na
  heuristica sem Stockfish (o peao capturado en passant era
  quem bloqueava a linha da deslizante; capturar libera o
  ataque e o segundo alvo completa a ameaca). Paravel/segundo
  defensor nao infla. PRECISION_VERSION 31. Livro sem linhas
  novas (sem inventar ECO); minerais sem numeros/sem sacrificio.
- Frontend (300#293 parcial): 47 !important desnecessarios
  fora do beta.css (67->20), so onde a especificidade ja
  vencia; os 20 restantes sao provadamente necessarios e
  estao travados em lista. Cascata identica, visual
  inalterado; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.165

## Rodada continua — fila ranqueada unica, sobrecarga da promocao, CSS agrupado

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 1 fechado (40; parciais 292, 293, 297, 300) — 248 feitos / 52 abertos.
Evidencia: tests/test_beta165_backend.py,
tests/test_beta165_frontend.py, tests/test_beta165_eval.py.

- Backend (300#40 fechado): a vaga de espera e a procura de
  adversario da fila ranqueada viviam copiadas e divergindo;
  agora moram em helpers unicos, com as diferencas reais
  (outro ritmo consentido so no poll, ordem so-por-espera so
  na faixa aberta) como parametros explicitos. Comportamento
  preservado provado, inclusive nas corridas da fila.
- Avaliacao/minerais: sobrecarga do defensor da casa de
  promocao precificada na heuristica sem Stockfish (capturar
  a isca defendida so por quem controla sozinho a casa de
  promocao: recapturar libera a promocao, nao recapturar
  mantem a captura). Segundo controlador/atacante nao infla.
  PRECISION_VERSION 30. Livro sem linhas novas (sem inventar
  ECO); minerais sem numeros/sem sacrificio.
- Frontend (300#292/#293/#297/#300 parciais): declaracoes CSS
  anuladas escondidas em seletores agrupados fora (14->1),
  regras identicas do custom.css fundidas e um !important a
  menos, com cascata identica provada. Visual inalterado por
  construcao; sem texto novo.

# Capybara Chess Beta 0.9.0-beta.164

## Rodada continua — outro ritmo so com consentimento, desobstrucao com defesa cruzada, CSS anulado fora

MELHORIAS_500: 0 fechados — 442 feitos / 58 abertos.
MELHORIAS_300: 1 fechado (11; parciais 292, 294, 297) — 247 feitos / 53 abertos.
Evidencia: tests/test_beta164_backend.py,
tests/test_beta164_frontend.py, tests/test_beta164_eval.py.

- Fila ranqueada (300#11 fechado, decisao de UX registrada): o
  pareamento com outro ritmo apos 10s deixou de ser silencioso.
  Agora so acontece se os dois ligarem "Aceitar outro ritmo apos
  10s de espera" (desligado por padrao, frase nos 7 idiomas) e os
  dois esperarem 10s; vale o ritmo de quem espera ha mais tempo.
  Sem consentimento, so ritmo exato, sem prazo.
- Avaliacao/minerais: desobstrucao com defesa cruzada precificada
  na heuristica sem Stockfish (a peca que sai da frente libera a
  deslizante contra um alvo e o segundo alvo so e defendido pelo
  primeiro: salvar um abandona o outro). Ameaca paravel nao
  infla. PRECISION_VERSION 29. Livro sem linhas novas (sem
  inventar ECO); minerais sem numeros/sem sacrificio.
- Frontend (300#292/#294/#297 parciais): 40 declaracoes CSS que
  nunca venciam fora do beta.css e 36 regras translate de skin
  agrupadas em 8, com mapa/cascata identicos provados. Visual
  inalterado por construcao.

# Capybara Chess Beta 0.9.0-beta.163

## Rodada continua — desobstrucao dupla, aceite de termos, CSS morto

MELHORIAS_500: 1 fechado (67) — 442 feitos / 58 abertos.
MELHORIAS_300: 0 fechados (parciais 292, 297) — 246 feitos / 54 abertos.
Evidencia: tests/test_beta163_backend.py,
tests/test_beta163_frontend.py, tests/test_beta163_eval.py.

- Avaliacao/minerais: desobstrucao dupla precificada na
  heuristica sem Stockfish (a peca que sai da frente libera uma
  deslizante contra um alvo e outra peca ataca um segundo alvo;
  salvar um nao salva o outro). Ameaca paravel nao infla.
  PRECISION_VERSION 28. Livro sem linhas novas (sem inventar
  ECO); minerais sem numeros/sem sacrificio.
- Backend (500#67 fechado): versao, instante e via do aceite
  dos termos registrados no cadastro por senha, na conta Google
  nova, no vinculo e no login (Google ou senha) de conta antiga
  sem registro; registro vigente nunca e reescrito e a exclusao
  de conta apaga o registro. Sem tela nova nem bloqueio.
- Frontend (300#292/#297 parciais): mascote CSS antigo morto e
  5 regras duplicadas fora, com cascata identica provada. Sem
  texto novo; visual inalterado por construcao.

# Capybara Chess Beta 0.9.0-beta.162

## Rodada continua — defesa cruzada, timeout unico, alvos 44px

MELHORIAS_500: 0 fechados — 441 feitos / 59 abertos.
MELHORIAS_300: 2 fechados (39, 295) — 246 feitos / 54 abertos.
Evidencia: tests/test_beta162_backend.py,
tests/test_beta162_frontend.py, tests/test_beta162_eval.py.

- Avaliacao/minerais: defesa cruzada precificada na heuristica
  sem Stockfish (a peca movida ataca um alvo e outro que so o
  primeiro defende: salvar um abandona o outro). Ameaca paravel
  nao infla. PRECISION_VERSION 27. Livro sem linhas novas (sem
  inventar ECO); minerais sem numeros/sem sacrificio.
- Backend (300#39 fechado): liquidacao de bandeira caida virou
  helper unico usado pelas 3 rotas (6 copias -> 1), com o mesmo
  comportamento de antes provado em teste, inclusive moedas,
  selo e respostas de corrida.
- Frontend (300#295 fechado): piso de 44px tambem na largura de
  botoes e na altura de areas clicaveis/caixas de texto; botoes
  de rotulo curto nao escapam mais do alvo de toque. Sem texto
  novo; confirmacao visual em aparelho real segue pendente.

# Capybara Chess Beta 0.9.0-beta.161

## Rodada continua — antifarm de par, colider, a11y fechada, ataque ao defensor

MELHORIAS_500: 3 fechados (140, 277, 499) — 441 feitos / 59 abertos.
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos.
Evidencia: tests/test_beta162_backend.py,
tests/test_beta162_frontend.py, tests/test_beta162_eval.py.

- Antifarm de par no rating online (500#140, decisao de UX
  registrada): contra o mesmo oponente nas ultimas 24h, as 3
  primeiras partidas valem integral, da 4a a 6a metade e da 7a
  em diante um quarto — para os dois lados. Revanche legitima
  nao e punida de cara; farmar conta alternativa rende cada vez
  menos. No dia seguinte volta ao integral.
- Colider de clube (500#277, decisao de UX registrada): notas
  internas, lista de observacao, rating minimo, teto de membros
  e recrutamento aberto so lider ou vice mudam; colider mantem
  o dia a dia (textos publicos, brasao, cor, meta) e continua
  lendo as notas. Frase nova nos 7 idiomas.
- Acessibilidade (500#499 fechado): ultimos textos de 11px da
  partida e 10 regras de CSS abaixo de 12px subiram para 12px,
  42 botoes ganharam alvo de toque de 44px e o dialogo generico
  ganhou nome acessivel. Auditoria: nenhum texto absoluto abaixo
  de 12px, labels/autocomplete/toasts/anuncio do relogio e
  reduced-motion presentes, contraste AA.
- Avaliacao/minerais: ataque ao defensor unico precificado na
  heuristica sem Stockfish (atacar a unica peca que defende um
  alvo ja atacado: ficar perde o defensor, sair perde o alvo).
  Ameaca paravel nao infla. PRECISION_VERSION 26. Livro sem
  linhas novas (sem inventar ECO); minerais sem numeros/sem
  sacrificio.

## Beta 160

# Capybara Chess Beta 0.9.0-beta.160

## Rodada continua — convite de clube com validade, remocao do defensor, texto legivel

MELHORIAS_500: 1 fechado (225) — 438 feitos / 62 abertos (parcial 499).
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos.
Evidencia: tests/test_beta160_backend.py,
tests/test_beta160_frontend.py, tests/test_beta160_eval.py.

- Codigo de convite de clube com validade de 30 dias e teto de
  50 usos (500#225, decisao de UX registrada): codigo legado
  ganha carencia (nada expira de surpresa), expirado/esgotado
  responde igual a codigo inexistente (sem oraculo), uso so e
  consumido na entrada que deu certo e validade/usos restantes
  so aparecem para a lideranca.
- Avaliacao/minerais: remocao do defensor unico precificada na
  heuristica sem Stockfish (capturar a unica peca que defendia
  um alvo atacado: recapturar perde o alvo, salvar o alvo perde
  a peca capturada). Ameaca paravel nao infla.
  PRECISION_VERSION 25. Livro sem linhas novas (sem inventar
  ECO); minerais sem numeros/sem sacrificio.
- Texto legivel (500#499 parcial): 36 dos 38 textos restantes de
  11px fora da partida viraram 12px (clube inteiro e resultado
  de rating), com alvos de toque de 44px nos botoes; restam 2
  intencionais dentro da tela de partida.

## Beta 159

# Capybara Chess Beta 0.9.0-beta.159

## Rodada continua — decisoes de Gabriel: desafio so entre amigos, espectador livre, interferencia

MELHORIAS_500: 3 fechados (142, 145, 244) — 437 feitos / 63 abertos.
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos.
Evidencia: tests/test_beta159_backend.py,
tests/test_beta159_frontend.py, tests/test_beta159_eval.py.

- Desafio direto so entre amigos (500#244, decisao de Gabriel em
  2026-12-11): amizade confirmada obrigatoria no envio e no
  aceite (convite legado ou amizade desfeita nao vira partida;
  recusar segue livre). Nao-amigo online recebe erro claro e
  amigavel nos 7 idiomas, sem convite criado. Bloqueio, opt-out
  e presenca invisivel seguem com o 404 indistinto de offline,
  conferidos antes da amizade para nao virar oraculo.
- Espectador livre (500#142/#145, decisao de Gabriel): qualquer
  pessoa logada descobre na lista ao vivo, entra, assiste e reve
  qualquer partida (PvP ou bot), sem amizade e sem Google
  vinculado (Google e para jogar). Analise de terceiro segue so
  leitura de cache. Guardas que ficam: anonimo nao assiste,
  'waiting' nao e vitrine, encerrada pelo join segue 404 para
  terceiro, invisivel fora da descoberta e bloqueio esconde a
  partida da descoberta nos dois sentidos.
- Avaliacao/minerais: interferencia precificada pelas respostas
  do adversario na heuristica sem Stockfish (peca se interpoe
  entre a deslizante e o alvo defendido sem fuga nem outra
  defesa: capturar a interposta perde a deslizante, nao capturar
  perde o alvo). Ameaca paravel nao infla. PRECISION_VERSION 24.
  Livro sem linhas novas (sem inventar ECO); minerais sem
  numeros/sem sacrificio.

## Beta 158

# Capybara Chess Beta 0.9.0-beta.158

## Rodada continua — avaliacao/avatar leve no cliente/FEN unico/texto legivel

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parcial 499).
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos
(parciais 41, 95, 149).
Evidencia: tests/test_beta158_eval.py, tests/test_beta158_backend.py,
tests/test_beta158_frontend.py.

- Avaliacao/minerais: defensor sobrecarregado (desvio) agora e
  precificado pelas respostas do adversario na heuristica sem
  Stockfish: isca atacada so por quem tambem defende outra peca
  atacada; recapturar abandona a outra, salvar a outra perde a
  isca. Ameaca paravel/defendido nao infla. PRECISION_VERSION 23.
  Livro sem linhas novas (sem inventar ECO); minerais sem
  numeros/sem sacrificio.
- Avatar leve (300#149 parcial): o cliente agora envia o mapa de
  hashes conhecidos (?avatar_hashes=) e guarda copia em memoria
  (teto 200, limpa no logout) nas 5 listas — ranking, busca,
  perfil, amigos e membros de clube — reinjetando a foto omitida
  e limpando copia de foto trocada/removida. Resta a foto na
  linha users.
- FEN inicial unico (300#41/#95 parcial): as 7 copias do literal
  viraram a constante INITIAL_FEN (6 INSERTs + DEFAULT do
  schema); partidas de bot/restauracao seguem com board.fen().
  Resta o helper unico dos INSERTs (colunas divergem).
- Texto legivel (500#499 parcial): 17 textos fora da partida de
  11px para 12px; restam 38 text-[11px]. Validacao visual final
  e do teste no aparelho.

## Beta 157

# Capybara Chess Beta 0.9.0-beta.157

## Rodada continua — avaliacao/avatar nas listas/texto legivel

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parcial 499).
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos
(parcial 149).
Evidencia: tests/test_beta157_eval.py, tests/test_beta157_backend.py,
tests/test_beta157_frontend.py.

- Avaliacao/minerais: cravada relativa explorada por atacante
  barato (deslizante crava uma peca na de tras e peca barata
  ataca a da frente: ficar perde a da frente, sair expoe a de
  tras) agora e precificada pelas respostas do adversario na
  heuristica sem Stockfish; ameaca paravel nao infla.
  PRECISION_VERSION 22. Livro sem linhas novas (sem inventar
  ECO); minerais sem numeros/sem sacrificio.
- Avatar leve (300#149 parcial): ranking, busca, perfil, amigos
  e membros de clube omitem a foto quando o cliente devolve o
  hash conhecido (?avatar_hashes=); sem o parametro, payload
  identico ao anterior. Falta o cliente enviar o mapa/guardar
  copias e a foto segue na linha users.
- Texto legivel (500#499 parcial): 18 textos fora da partida de
  11px para 12px (rodapes, Elo do matchmaking, replay, notas de
  perfil/config/conta), com tetos para nao estourar; restam 55
  text-[11px], maioria em botoes densos de clube. Validacao
  visual final e do teste no aparelho.

## Beta 156

# Capybara Chess Beta 0.9.0-beta.156

## Rodada continua — avaliacao/avatar leve/texto legivel

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parcial 499).
MELHORIAS_300: 0 fechados — 244 feitos / 56 abertos
(parcial 149).
Evidencia: tests/test_beta156_eval.py, tests/test_beta156_backend.py,
tests/test_beta156_frontend.py.

- Avaliacao/minerais: ataque duplo silencioso com perna de peao
  (a peca movida ataca dama/peca e peao ao mesmo tempo) agora e
  precificado pelas respostas do adversario na heuristica sem
  Stockfish; ameaca paravel/defendida nao infla. A contra-captura
  da precificacao nao conta mais a peca que vai capturar nem a
  capturada. PRECISION_VERSION 21. Livro sem linhas novas (sem
  inventar ECO); minerais sem numeros/sem sacrificio.
- Avatar leve (300#149 parcial): /auth/me repetido nao baixa mais
  a foto inteira quando ela nao mudou (hash; cliente adota).
  Foto na linha users e nas listas sociais segue aberta.
- Texto legivel (500#499 parcial): ultimos 6 textos de 10px para
  12px (contador do sino, replay, selos e badge do modo), com
  tetos para nao estourar; 10px zerado. Validacao visual final e
  do teste no aparelho.

## Beta 155

# Capybara Chess Beta 0.9.0-beta.155

## Rodada continua — avaliacao/calibracao morta/texto legivel

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parcial 499).
MELHORIAS_300: 1 fechado (44) — 244 feitos / 56 abertos.
Evidencia: tests/test_beta155_eval.py, tests/test_beta155_backend.py,
tests/test_beta155_frontend.py.

- Avaliacao/minerais: ataque descoberto silencioso com perna de
  peao (lance quieto que abre linha da peca de tras e ataca outro
  alvo) agora e precificado pelas respostas do adversario na
  heuristica sem Stockfish; ameaca paravel/defendida nao infla.
  PRECISION_VERSION 20. Livro sem linhas novas (sem inventar ECO);
  minerais sem numeros/sem sacrificio.
- Codigo morto fora (300#44 fechado): a calibracao 1 atras de flag
  desligada (flag, funcoes e 14 chamadas que sempre devolviam
  (0, None)) foi removida; comportamento identico, rating inicial
  400 calibra jogando. Colunas legadas ficam no schema.
- Texto legivel (500#499 parcial): mais 11 textos fora da partida
  de 10px para 12px (busca, missoes, loja, DM, clube/guerra);
  restam 6 em selos/contador/replay. Validacao visual final e do
  teste no aparelho.

## Beta 154

# Capybara Chess Beta 0.9.0-beta.154

## Rodada continua — avaliacao/consultas explicitas/texto legivel

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parciais 92, 222, 244, 470, 499, 500).
MELHORIAS_300: 1 fechado (101) — 243 feitos / 57 abertos (parciais
51, 252, 292, 295, 297).
Evidencia: tests/test_beta154_eval.py, tests/test_beta154_backend.py,
tests/test_beta154_frontend.py.

- Avaliacao/minerais: ameaca silenciosa de mate em 1 (lance quieto
  que ameaca mate na proxima) agora e precificada pelas respostas
  do adversario na heuristica sem Stockfish; ameaca imparavel vira
  lance de topo/mate 2, ameaca paravel nao infla.
  PRECISION_VERSION 19. Livro sem linhas novas (sem inventar ECO);
  minerais sem numeros/sem sacrificio.
- Consultas explicitas (300#101 fechado; 51 parcial): os 19 SELECT *
  restantes de clubes/guerras/enquetes/eventos/torneios/convites e
  o rr.* da revanche viraram listas de colunas explicitas; nao sobra
  SELECT * no backend e coluna nova nao vaza para a tela.
- Texto legivel (500#499 parcial) e CSS (300#292/#297 parcial):
  12 metadados fora da partida de 10px para 12px (perfil, ranking,
  clubes, chat do clube, membros) e 5 regras CSS duplicadas fora,
  com layout provado identico em 7 larguras. Validacao visual final
  e do teste no aparelho.

## Beta 153

## Rodada continua — avaliacao/consultas explicitas/alvos 44px

MELHORIAS_500: 0 fechados — 434 feitos / 66 abertos
(parciais 92, 222, 244, 470, 499, 500).
MELHORIAS_300: 0 fechados — 242 feitos / 58 abertos (parciais
51, 101, 252, 292, 295, 297).
Evidencia: tests/test_beta153_eval.py, tests/test_beta153_backend.py,
tests/test_beta153_frontend.py.

- Avaliacao/minerais: peca encurralada sem fuga (atacada, sem casa
  segura para fugir) agora e precificada pelas respostas do
  adversario na heuristica sem Stockfish; encurralar vira lance bom
  no mineral e jogar fora mostra a perda. PRECISION_VERSION 18.
  Livro sem linhas novas (sem inventar ECO); minerais sem numeros/
  sem sacrificio.
- Consultas explicitas (300#51/#101 parcial): as 20 leituras de
  partida e as 2 de presentes listam as colunas que usam, em vez de
  SELECT *; coluna nova no banco nao vaza mais para a tela nem muda
  o payload sem querer. Restam 19 SELECT * em clubes/guerras.
- Alvos de toque (300#295/500#499 parcial): curtir/fixar/excluir no
  chat do clube e os titulos que abrem/fecham (Mais do clube,
  Gerenciar clube, Atalhos) agora tem alvo minimo de 44px.
  Validacao visual final e do teste no aparelho.

## Beta 152

## Rodada continua — guia Camargo no tutorial/avaliacao/alerta e bots

MELHORIAS_500: 1 item fechado (77) — 434 feitos / 66 abertos
(parciais 92, 222, 244, 470, 499, 500).
MELHORIAS_300: 1 fechado (128) — 242 feitos / 58 abertos (parciais
252, 292, 295, 297).
Evidencia: tests/test_beta152_tutorial.py, tests/test_beta152_eval.py,
tests/test_beta152_backend.py.

- Tutorial (pedido de Gabriel): quem explica agora e o Camargo, nao a
  Capivara Carinhosa nem a capivara. Personagem desenhado em SVG no codigo a
  partir da foto dele (boina escura, camiseta cinza-azulada), sem
  embutir a foto e sem emoji: anda ate cada passo, pula, vira para o
  lado e aponta para a funcao enquanto explica, respeitando
  prefers-reduced-motion. Textos dos 19 passos nos 7 idiomas falando
  como o Camargo, em primeira pessoa. A Capivara Carinhosa segue no jogo como
  bot. Validacao visual final e do teste no aparelho.
- Avaliacao/minerais: peao que chega a setima ameacando virar dama e
  precificado pelas respostas do adversario (capturar, controlar a
  casa, bloquear, contra-promover) na heuristica sem Stockfish; jogar
  a promocao fora mostra a perda no mineral. PRECISION_VERSION 17.
  Livro sem linhas novas (sem inventar ECO); minerais sem numeros/sem
  sacrificio.
- Alerta de rajada (500#77 fechado): erro interno, bloqueio e falha de
  login Google em enxurrada geram um alerta claro no log do servidor,
  sem dado pessoal e sem repetir a cada erro.
- Bots mais rapidos (300#128 fechado): a simulacao de rating dos bots
  acha adversarios por busca binaria (~10x mais rapida), segurando a
  trava do ranking por menos tempo, com as mesmas regras.

## Beta 151

## Rodada continua — avaliacao/admin e promos/relogio e a11y

MELHORIAS_500: 2 itens fechados (81, 134) — 433 feitos /
67 abertos (parciais 92, 222, 244, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta151_eval.py, tests/test_beta151_backend.py,
tests/test_beta151_frontend.py.

- Avaliacao/minerais: espeto silencioso (e raio-X inverso) enxergado
  na heuristica sem Stockfish — atacar a peca da frente com outra
  atras na mesma linha conta o ganho, e jogar a chance fora mostra a
  perda. PRECISION_VERSION 16. Livro sem linhas novas (sem inventar
  ECO); minerais sem numeros/sem sacrificio.
- Admin (500#81 fechado): a lista ADMIN_USERS nao concede mais admin
  sozinha; quem ja era admin mantem (migracao unica no boot), revogar
  funciona e excluir/recadastrar nao devolve admin. Confirmar a env
  setada no Render no primeiro boot desta beta.
- Promos escassas (500#134 fechado): codigos fora do texto puro —
  fonte e banco guardam so o hash, resgate e limites intactos, e da
  para rotacionar por variavel de ambiente sem mexer no codigo.
  Recomendado rotacionar os codigos antigos por codigos fortes.
- Relogio mais leve (300#252 parcial): o tick de 100ms so roda nos
  ultimos ~20s; acima disso acorda na virada do segundo e com a aba
  escondida a cada 1s — menos bateria/CPU, expiracao igual.
- Acessibilidade/CSS (500#499, 300#292/297 parciais): alvos de toque
  44px em campos e links que escapavam, textos pequenos fora da
  partida maiores, CSS morto/duplicado removido com prova.

## Beta 150

## Rodada continua — avaliacao/presenca e aparelhos na tela/seguranca

MELHORIAS_500: 4 itens fechados (28, 29, 76, 263) — 431 feitos /
69 abertos (parciais 92, 244, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta150_eval.py, tests/test_beta150_backend.py,
tests/test_beta150_frontend.py.

- Avaliacao/minerais: cravada silenciosa enxergada na heuristica sem
  Stockfish — cravar uma peca no rei para ganha-la no lance seguinte
  conta como ganho, e jogar a chance fora mostra a perda.
  PRECISION_VERSION 15. Livro sem linhas novas (sem inventar ECO);
  minerais sem numeros/sem sacrificio.
- Presenca invisivel (500#263 fechado): interruptor em Configuracoes
  > Perfil, 7 idiomas; ligado, aparece offline para todo mundo.
- Aparelhos conectados (500#29 fechado): secao em Configuracoes >
  Suporte & Conta lista os aparelhos e desconecta um por um, com
  confirmacao, 7 idiomas.
- Reuso de login antigo (500#28 fechado): reusar um token antigo do
  aparelho muito tempo depois derruba aquele aparelho inteiro e gera
  alerta; reuso recente so alerta, sem deslogar o dono.
- Trilha de seguranca (500#76 fechado): eventos importantes (login,
  troca de senha, sair de todos etc.) guardados em registro
  permanente sem dados pessoais, retencao de 180 dias.

## Beta 149

## Rodada continua — avaliacao/opt-out e mute na tela/presenca/sessoes

MELHORIAS_500: 1 item fechado (147) — 427 feitos / 73 abertos
(parciais 29, 92, 244, 263, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta149_eval.py, tests/test_beta149_backend.py,
tests/test_beta149_frontend.py.

- Avaliacao/minerais: garfo silencioso (sem xeque) enxergado na
  heuristica sem Stockfish — atacar dama e torre de uma vez nao sai
  mais como lance comum, e jogar fora o ganho mostra a perda.
  PRECISION_VERSION 14. Livro sem linhas novas (sem inventar ECO);
  minerais sem numeros/sem sacrificio.
- Nao receber desafios (500#244): interruptor em Configuracoes >
  Perfil com estado visivel, 7 idiomas; amizade obrigatoria segue
  decisao de Gabriel.
- Silenciar chat da partida (500#147 fechado): botao no cabecalho do
  chat + lista "Chats silenciados" em Amigos, 7 idiomas, 44px.
- Presenca invisivel (500#263 parcial, backend): aparecer offline em
  ranking/busca/amigos/perfil/clube, desafio direto com o mesmo 404
  de offline; falta o botao na tela.
- Sessoes por aparelho (500#29 parcial, backend): lista de aparelhos
  com rotulo e IP mascarado (nunca exato), revogar um aparelho sem
  derrubar os outros; falta a tela.

## Beta 148

## Rodada continua — avaliacao/bloqueio na tela/opt-out/mute

MELHORIAS_500: 1 item fechado (265) — 426 feitos / 74 abertos
(parciais 92, 147, 244, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta148_eval.py, tests/test_beta148_backend.py,
tests/test_beta148_frontend.py.

- Avaliacao/minerais: defensor cravado nao conta mais como recaptura
  na heuristica sem Stockfish (capturar peca defendida so por peca
  cravada nao sai mais como excelente; recaptura na linha da cravada
  segue valendo). PRECISION_VERSION 13. Livro sem linhas novas (sem
  inventar ECO); minerais sem numeros/sem sacrificio.
- Bloqueio na tela (500#265): botoes bloquear/desbloquear no perfil,
  na conversa e no pedido de amizade, lista de bloqueados em Amigos,
  confirmacao clara, 7 idiomas, alvos 44px.
- Opt-out de desafio direto (500#244 parcial, backend): preferencia
  persistida; quem desliga recebe o mesmo 404 de quem esta offline,
  convites pendentes expiram; falta o botao na tela.
- Mute no chat da partida (500#147 parcial, backend): silenciar sem
  desfazer amizade nem barrar DM/desafio, teto de 500, purga de
  conta; faltam os botoes na tela.

## Beta 147 — avaliacao/lag/bloqueio/DM

MELHORIAS_500: 2 itens fechados (105, 258) — 425 feitos / 75 abertos
(parciais 92, 147, 244, 265, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta147_eval.py, tests/test_beta147_backend.py,
tests/test_beta147_frontend.py.

- Avaliacao/minerais: xeque que ganha peca (garfo rei/torre etc.)
  precificado pela pior resposta legal + captura seguinte menos a
  melhor resposta do adversario; mate em 2 comecando com xeque
  detectado como mate; perder mate forcado sai capivara.
  PRECISION_VERSION 12. Livro sem linhas novas (sem inventar ECO);
  minerais sem numeros/sem sacrificio.
- Relogio: compensacao de lag com orcamento acumulado por partida
  (1s por minuto inicial, teto 10s, persistido por cor) — forjar
  elapsed nao rende mais 0,25s por lance sem teto (500#105).
- Bloqueio social (backend): bloquear/desbloquear/listar, desfaz
  amizade e cancela pedidos/desafios; bloqueado nao manda DM,
  pedido nem desafio e some do chat da partida, sem revelar o
  bloqueio (500#147/244/265 parciais; botoes na tela seguem).
- Mensagem direta: botoes editar (propria) e denunciar (recebida)
  com selo "editada", alvos 44px, 7 idiomas; editar mensagem
  antiga agora aparece para o outro lado (500#258 fechado).

# Capybara Chess Beta 0.9.0-beta.146

## Rodada continua — avaliacao/clube/mensagem/frontend

MELHORIAS_500: 2 itens fechados (301, 328) — 423 feitos / 77 abertos
(parciais 92, 258, 470, 499, 500).
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 252,
292, 295, 297).
Evidencia: tests/test_beta146_eval.py, tests/test_beta146_backend.py,
tests/test_beta146_front.py.

- Avaliacao/minerais: a heuristica sem Stockfish agora enxerga mate
  em 1 sem captura (lance que permite Rd1# nao sai mais como o
  melhor) e promocao sem captura (ignorar peao prestes a virar dama
  nao empata mais com controlar a casa; promocao-mate reconhecida).
  PRECISION_VERSION 11 invalida cache antigo. Livro sem linhas
  novas (sem inventar ECO); minerais sem numeros e sem criterio de
  sacrificio, como definido.
- Clube: torneio so pontua PvP encerrada dentro da janela, com
  minimo de meios-lances (10; resign 20), sem jogo contra si mesmo
  e uma partida em um torneio so (500#301). Anti-farm de XP do
  clube sobrevive a reset/exclusao de conta via livro-razao com
  chave opaca (500#328).
- Mensagem direta: backend de editar (so autor, marca "editada") e
  denunciar (so destinatario, copia que o autor nao apaga) + fila
  de denuncias do admin (500#258 parcial; botoes na tela seguem).
- Frontend/infra: barra de controles da partida no celular com
  alvo de 44px, CSS morto provado fora, traducao da pagina sem
  reescrever texto igual, relogio sem repintar mostrador igual
  (NaN vira 00:00), service worker gravando cache em segundo plano
  sem atrasar a resposta, CodeQL varrendo tambem JavaScript.

# Capybara Chess Beta 0.9.0-beta.145

## Rodada continua — avaliacao/resgate/boot/frontend

MELHORIAS_500: 2 itens fechados (171, 214) — 421 feitos / 79 abertos.
MELHORIAS_300: 0 fechados — 241 feitos / 59 abertos (parciais 292,
295, 300).
Evidencia: tests/test_beta145.py + tests/i18n_coverage_test.js.

- Avaliacao/minerais: empate reclamavel (50 lances/tripla) entra na
  heuristica e nos contextos — entregar a reivindicacao ganhando nao
  sai mais como "melhor" e quem pode reivindicar perdendo tem piso
  de empate; SEE-lite de capturas na heuristica (capturar peca
  defendida com peca maior nao sai mais "excelente"); chave de reuso
  de avaliacao separa relogio alto (>= 70).
  PRECISION_VERSION 10 invalida cache antigo. Livro sem linhas novas
  (sem inventar ECO).
- Jogo: resgate do bot com backoff quando o motor falha (3/6/12s,
  teto 30s; 2s com relogio baixo) em vez de chamar o motor a cada
  poll (500#171).
- Boot: cura de clubes so para lider fora dos membros e revogacao
  de selos com uma consulta agregada, sem N+1 (500#214).
- Frontend: content-visibility nas listas reais de ranking (seletores
  mortos fora), Foco/Dica e chip de gambito com alvo de 44px, e
  teste de cobertura i18n no CI (frase sem traducao nos 6 idiomas
  agora reprova).

# Capybara Chess Beta 0.9.0-beta.144

## Rodada continua — avaliacao/sessao/analise/relogio

MELHORIAS_500: 2 itens fechados (34, 441) — 419 feitos / 81 abertos.
MELHORIAS_300: 2 itens fechados (36, 201) — 241 feitos / 59 abertos.
Evidencia: tests/test_beta144.py.

- Avaliacao/minerais: empate automatico (75 lances/quinntupla)
  reconhecido na heuristica sem Stockfish — lance que empata posicao
  ganha nao sai mais como "melhor" (vira capivara) e o lance que
  mantem a vitoria volta ao topo dos candidatos; mate em 1 segue
  tendo precedencia. PRECISION_VERSION 9 invalida cache antigo.
  Livro sem linhas novas (sem inventar ECO).
- Conta: sessao Flask (30 dias) separada do remember revogavel
  (180 dias), prazos independentes por ambiente (500#34).
- Analise: payload so com nomes claros (expected_best/
  expected_played/cp_best/cp_next_best); cliente le os novos com
  fallback para cache antigo e tooltip mostra a chance nos 7
  idiomas (300#201).
- Limpeza: consultas calibrated descartadas e ramos de cor
  inalcancaveis do PvP removidos (300#36).
- Relogio: regra da promocao/confirmacao documentada (tempo conta;
  premove fora da vez nao) e tempo do lance congelado na primeira
  tentativa, reusado nos retries (500#441).

# Capybara Chess Beta 0.9.0-beta.143

## Rodada continua — avaliacao/jogo-social/frontend-auth

MELHORIAS_500: 7 itens fechados (25, 128, 270, 315, 316, 320, 469)
— 417 feitos / 83 abertos. Parciais: 67, 499.
MELHORIAS_300: nenhum fechado — 239 feitos / 61 abertos.
Parcial: 295.
Evidencia: tests/test_beta143_eval.py, test_beta143_game.py,
test_beta143_front.py.

- Avaliacao/minerais: mate em 1 reconhecido tambem na heuristica
  sem Stockfish (perder mate em 1 nao sai mais como ouro; ceder
  mate em 1 recebe o piso), teto de busca alinhado ao refinamento
  configuravel de ate 10 s, PRECISION_VERSION 8 invalida cache
  antigo. Livro sem linhas novas (sem inventar ECO).
- Rating/guerra de clubes: piso de vitoria da calibracao 2
  proporcional a forca do adversario; teto de partidas da guerra
  por jogador (nao bloqueia o adversario); rendicao so pontua com
  20 meios-lances; perdedor de guerra sem ponto nao ganha XP.
- Conta/clube/frontend: tela do clube pagina membros/mensagens
  com "mostrar mais"; cadastro por senha registra versao e
  instante do aceite dos termos; cookies __Host- em producao com
  migracao do nome antigo; labels/alvos/fonte do auth e do clube
  mais acessiveis (7 idiomas).

# Capybara Chess Beta 0.9.0-beta.142

## Rodada continua — auditoria paralela avaliacao/social/frontend

MELHORIAS_500: 8 itens fechados (23, 55, 65, 282, 306, 366, 377, 379)
— 410 feitos / 90 abertos. Parciais: 24, 56, 270, 469, 470, 497, 499.
MELHORIAS_300: 8 fechados (94, 102, 194, 195, 237, 285, 287, 290)
— 239 feitos / 61 abertos. Parciais: 196, 201, 252.
Evidencia: tests/test_beta142_game.py, test_beta142_social.py,
test_beta142_frontend.py, beta142_frontend_test.js.

- Avaliacao: refinamento prioriza saida do livro e posicao so
  estimada pela heuristica; orcamento/MultiPV por ambiente com
  cache versionado; features mais rapidas com cache por posicao;
  limiares dos minerais centralizados (sem numeros/sacrificio).
- Conta/clube: logout mata copia antiga do cookie (outros aparelhos
  seguem), desvincular Google com senha+login recente e botao na
  tela, feed do clube sem detalhe sensivel e com retencao de 180
  dias, paginacao do detalhe do clube no backend.
- Frontend: promocao escolhida nos Estudos (subpromocao possivel),
  Voltar navega entre telas e confirma na partida, timers de
  Estudos so quando contam, puzzles agrupados, jQuery 3.7.1 com
  SRI, confetti 1.9.4 respeitando movimento reduzido, confirmacao
  de transferir lideranca nomeando quem recebe (7 idiomas).

# Capybara Chess Beta 0.9.0-beta.141

## Rodada continua — auditoria paralela jogo/social/frontend

MELHORIAS_500: 9 itens fechados (48, 119, 304, 322, 326, 355, 374,
375, 376) — 402 feitos / 98 abertos.
Parciais: 92, 127, 258, 263, 339, 382, 470, 499, 500.
MELHORIAS_300: 2 fechados (35, 192) — 231 feitos / 69 abertos.
Evidencia: tests/test_beta141_audit.py + sw_test.js ampliado.

- Anti-oraculo: dica do treino bloqueia posicao vizinha (sucessora/
  antecessora) de partida valiosa, com rechecagem pos-calculo.
- Fila e Bermuda recusam faixa de rating sem o offset 0; diminishing
  de bot fraco usa o rating do modo Bermuda; selo exige 10 meios-
  lances ou mate real; refinamento da analise sem repetir EPD.
- Clube: estatisticas so PvP e Estudos so temas validos; delete de
  lider transfere a lideranca como o reset; sem last_seen_at exato;
  apagar a propria mensagem (botao nos 7 idiomas); contador de troca
  de nome corrompido cobra (fail-closed).
- Frontend/infra: icones de categoria/tema/gambito e promocao em SVG
  (promocao na cor certa), labels/contraste/piso de fonte, menos
  varreduras de traducao, CSP report-to com /csp-report saneado,
  aquecimento de 1 motor no boot de producao, backup SQLite sem
  sobrescrever e com URI escapada, scanner de segredos em streaming,
  SW sem revalidar asset da versao atual.

# Capybara Chess Beta 0.9.0-beta.140

## Rodada continua — auditoria paralela jogo/social/frontend

MELHORIAS_500: 11 itens fechados (123, 125, 132, 155, 266, 286, 295,
296, 298, 417, 455) — 393 feitos / 107 abertos.
Parciais: 76, 92, 145, 225, 282, 499, 500.
MELHORIAS_300: 2 fechados (245, 256) — 229 feitos / 71 abertos.
Parciais: 237, 292, 295, 300.
Evidencia: tests/test_beta140_audit.py + promotion_premove_test.js +
frontend_dom_test.js + sw_test.js ampliado.

- Economia anti-farm: moedas PvP com diminishing por par/dia (3
  integrais, 3 metade, depois 0 gravado p/ retry nao pagar), empate
  na mesma contagem; bot 400+ abaixo do rating idem por faixa/dia;
  helpers leem cores/winner da linha, nao dos argumentos.
- Join sem oraculo p/ terceiro (404 igual ao inexistente em
  encerrada/bot-ativa), sessao fantasma nao cria partida.
- Clube: teto 20 participacoes e 5 fundados, meta semanal nao
  rebaixa p/ valor ja alcancado, XP de doacao teto 500/dia e 3
  upgrades de XP/dia, auditoria de apelido/saida/transferencia/
  settings sem segredos, transferencia exige login fresco, balde
  IP-wide contra enumeracao de codigo de convite.
- Auth: mais eventos de auditoria sem PII no log.
- Frontend: premove e exploracao escolhem a peca de promocao no
  modal (nunca sempre dama), cancelar visivel, cancelar premove
  visivel, foco no titulo ao trocar de tela, alvos 44px, share sem
  prompt nativo, SW com teto de cache e install exigente, manifest
  paisagem/shortcut, robots+rate anti-raspagem, scanner de segredos
  no CI, immutable so p/ asset da versao atual.

# Capybara Chess Beta 0.9.0-beta.139

## Rodada agendada — auditoria paralela backend/frontend/infra

MELHORIAS_500: 11 itens fechados (35, 103, 303, 307, 308, 314, 317,
332, 381, 446, 451) — 382 feitos / 118 abertos.
Parciais: 92, 382, 406, 497.
MELHORIAS_300: 3 fechados (190, 191, 221) — 227 feitos / 73 abertos.
Parcial: 300.
Evidencia: tests/test_beta139_audit.py + tests/sw_test.js.

- Clube/guerra: missoes semanais so da semana corrente (check-ins
  pelo feed com timestamp, mensagens por sent_at); sync de todas as
  guerras pendentes/ativas (sem LIMIT 12); partida ativa com winner
  gravado nao pontua; counted_at e o fim da partida (temporada
  certa em sync tardio); vencedor/MVP/head-to-head invalidos ou
  fora do elenco fora do payload.
- Anti-oraculo: analise de posicao sucessora/antecessora de partida
  ativa que vale algo bloqueia (posicao inicial segue publica).
- Missoes: claimed/progress/completed corrompidos ('1_0') saneados
  sob trava antes das guardas — CAST SQL e _safe_int nao divergem
  mais; resgata uma vez, sem duplicar. safe_float recusa underscore.
- Sessao: familia de token remember (um login/aparelho e suas
  rotacoes); logout revoga predecessores so da propria familia.
- Analise: legado is_sacrifice/classify/MoveContext.phase e campo
  sacrifice removidos (sacrificio nao e criterio de mineral).
- Livro: teto de linhas fisicas conta linha gigante; rebuild exige
  --source-commit (origem reproduzivel, parcial).
- Frontend: premove impossivel filtrado (roque sem torre, capturar
  rei); toque vale a casa onde soltou; chess.js com fallback de CDN
  e stub que mantem login vivo; Intl data/plural/numero.
- Infra: keystore/chaves fora do git/Docker, CI com syntax de todos
  os JS + teste do service worker, SBOM obrigatorio, CodeQL,
  HEALTHCHECK, contrato de env completo, SEGURANCA atualizado,
  backup SQLite testavel com integrity_check e sidecar sha256.

# Capybara Chess Beta 0.9.0-beta.138

## Rodada agendada — auditoria paralela auth/jogo/social/frontend

MELHORIAS_500: 27 itens fechados (75, 100, 102, 115, 150, 187, 191,
205, 216, 217, 229, 349, 358, 383, 445, 450, 452, 453, 456, 458,
471, 476, 477, 489, 491, 492, 494) — 371 feitos / 129 abertos.
Parciais: 92, 103, 147, 262, 388, 414, 420, 497, 499.
MELHORIAS_300: 10 fechados (57, 144, 145, 146, 169, 173, 179, 229,
276, 277) — 224 feitos / 76 abertos. Parcial: 295.
Evidencia: tests/test_beta138_audit.py + test_beta138_auth_infra.py.

- Auth/infra: /auth/me mascara google_email, matriz de seguranca em
  teste, quick_check periodico do SQLite, imports internos fora,
  endpoints mortos removidos, listas de purga unicas (convite de
  clube agora sai tambem na exclusao), idioma 7/7, /health minimo,
  core preguicoso, MISSION_DEFINITIONS nomeado. CI com pip-audit +
  SBOM (parcial), heartbeat PG 60s (parcial), pyproject (parcial).
- Jogo/social: fonte unica OFFICIAL_BOTS/selos, claim FIDE com lance
  pretendido (UI envia o da confirmacao), restore sem oraculo
  (exata/sucessora), espectador so le cache de analise, aborto do
  1o lance por contexto (treino nao aborta; 60/120s ritmos longos),
  cache de historico normalizado, clube publico so cartao p/
  nao-membro, blunder ponderado pela perda, think interpolado,
  avatar por hash no poll. Frases novas nos 7 idiomas.
- Frontend: premoves encadeados na selecao, toque longo avisa,
  confirmacao nao cancela no toque origem/destino, reset unico de
  interacao, applyServerMoveData valida antes de mutar, assinatura
  de historico completa, refreshImmersion com cache, Menu confirma
  e para polls, modal desafio com tempo/novo link, trava de
  criacao sem espera fixa de 4s, revanche com countdown, calibracao
  morta removida, pecas so pos-login, animacoes reais no toggle.

# Capybara Chess Beta 0.9.0-beta.137

## Rodada agendada — auditoria paralela auth/jogo/social/frontend

MELHORIAS_500: 17 itens fechados (20, 66, 71, 168, 170, 237, 342,
362, 363, 364, 387, 400, 401, 404, 438, 440, 498) — 344 feitos /
156 abertos. Parcial: 383.
MELHORIAS_300: 5 fechados (88, 93, 152, 153, 260) — 214 feitos /
86 abertos. Evidencia: tests/test_beta137_audit.py.

- Auth/migrate: throttle com backoff de reincidencia (ate 2h),
  intencao Google no state, vinculo Google exige login por senha/
  Google (cadastro novo reentra), migrate aborta tabela/coluna
  pulada, verifica PKs pos-copia e so apaga schema_migrations no
  fim. AVISO: fluxo Google iniciado antes do deploy e recusado
  (recomecar pelo botao); vincular logo apos cadastrar exige
  sair/entrar com a senha.
- Jogo/analise: cache com versao de motor/livro (cache antigo
  recalcula 1x; redeploy invalida 1x), teto global de 4 analises
  (503 + Retry-After, frase nos 7 idiomas), deadline duro da 1a
  passada com fallback heuristico, lease do bot renovada.
- Social/frontend: catalogo da loja com metadados, prompts de
  clube validados no cliente, tabs com setas/roving tabindex,
  turnStartedAt estavel entre polls, relogio do espectador
  interpola, sessoes orfas expurgadas, member_count do boot so
  grava divergente, helpers unicos de clube/nome reservado.

# Capybara Chess Beta 0.9.0-beta.136

## Rodada agendada — auditoria paralela auth/jogo/social/frontend

MELHORIAS_500: 37 itens fechados (32, 39, 41, 42, 58, 60, 86, 160,
164, 190, 193, 195, 196, 197, 226, 243, 261, 267, 272, 318, 323,
336, 337, 338, 356, 361, 367, 368, 370, 372, 392, 419, 423, 461,
467, 468, 487) — 327 feitos / 173 abertos. Parciais: 28, 40, 76,
141, 203, 211, 402, 404, 417.
MELHORIAS_300: 9 fechados (43, 47, 133, 140, 157, 174, 230, 263,
299) — 209 feitos / 91 abertos. Parciais: 49, 57, 121.
Evidencia: tests/test_beta136_audit.py.

- Auth/seguranca: ProxyFix so atras de proxy confiavel (Render ou
  TRUST_PROXY; X-Forwarded forjado nao fura mais rate-limit/HSTS),
  ALLOWED_HOSTS opcional, rotacao de SECRET_KEY com fallbacks,
  CSRF fora dos JSON, sem preconnect, worker-src sem blob, logout
  nao revoga remember de outra conta, google_sub corrompido nao
  bloqueia vinculo, dummy na troca/reset/delete, lockout de promo,
  trilha de auditoria sem PII, robots.txt, DEPLOY atualizado.
- Jogo/core: bot_move_strict aceita substituto antigo, is_legal no
  replay, indices anti-oraculo/fila, poll da fila escreve menos,
  WAL uma vez, heartbeat singleton, waiting vencido aborta na
  limpeza, kind 'bot', reset do motor (UCI_Elo/Clear Hash),
  checksum do livro, segundos por posicao na analise.
- Social/frontend: Estudos com GET (progresso em outro aparelho),
  nome confundiavel por espaco duplo fechado, bio sem links,
  presence ping condicional, cancelar guerra com confirmacao,
  poll do chat so na partida, toast com tipo certo em todos os
  idiomas, aviso ao sair da fila, avatar PNG com CRC/zlib.
  Textos novos nos 7 idiomas.

# Capybara Chess Beta 0.9.0-beta.135

## Rodada agendada — auditoria paralela auth/jogo/social/frontend

MELHORIAS_300: item 56 fechado (200 feitos / 100 abertos).
MELHORIAS_500: 47 itens fechados (10, 13, 14, 18, 22, 30, 37, 38,
43, 54, 64, 68, 69, 74, 79, 96, 97, 99, 104, 129, 133, 154, 165,
166, 175, 198, 199, 200, 201, 208, 212, 218, 260, 283, 287, 333,
341, 386, 442, 443, 447, 459, 464, 485, 486, 493, 495) — 290
feitos / 210 abertos. Parcial: 500#197 (substr anti-oraculo segue
scan). Evidencia: tests/test_beta135_audit.py.

- Auth/seguranca: semaforo scrypt (4, 429 saturado), balde IP nas
  rotas sensiveis, corrida auth_version sem cookie condenado,
  login bloqueado com dummy hash, logs sem excecao crua, aviso de
  troca de senha/e-mail Google no proximo login (7 idiomas),
  gunicorn com limites e max-requests alto, SRI com pin/atomico.
- Jogo/core: dica apos bandeira liquida/recusa + cache; historico
  ilegal nao paga moeda/missao/selo (replay legal); convidado que
  loga mantem a partida de bot; indices CAST; ordem canonica de
  UPDATE dos jogadores; freeze protege waiting/revanche; GET
  /missions sem bots fantasma; simulação sem queimar claim.
- Social/frontend: desafio de clube no sino; kick ban validado +
  snapshot; delete de mensagem auditavel; desafio direto nao
  interrompe partida; premove corrigido; fim de jogo idempotente;
  proxima partida no mesmo ritmo; chat de clube sem redesenho.

# Capybara Chess Beta 0.9.0-beta.134

## Rodada agendada (15 min) — auditoria paralela jogo/social/frontend

MELHORIAS_300: itens 46, 222 fechados (199 feitos / 101 abertos).
MELHORIAS_500: itens 27, 82, 98, 138, 143, 162, 167, 172, 173, 192,
223, 228, 249, 250, 264, 422, 431, 472 fechados (243 feitos / 257
abertos). Parciais honestos: 500#32 (Google segue), #92, #95, #224
(minimo 4 segue), #498, #499; 300#36.
Bugs provados em tests/test_beta134_audit.py (unidades+HTTP+banco).

- Jogo: /state autoriza antes de avatar/ratings; fila ranqueada
  refresca rating/faixa no poll/re-join sem perder tempo de espera;
  mission_awards com indice unico parcial + dedupe legado;
  resolve_game_actor sem parametros; consulta calibrated morta fora.
- Social/conta: lockout senha/codigo de clube por IP+alvo; clube
  privado sem metadados na lista; cancelar presente com estorno
  unico e gift_id na resposta; ranking sem calibrated; troca de
  conta avisa (senha) com toast nos 7 idiomas; ADM_PROMO_CODE curto
  recusado (aviso: codigo curto configurado para de valer);
  reset/delete com Clear-Site-Data como o logout.
- Frontend/infra: Estudos lazy (~805 KB fora do login; offline so
  apos primeira abertura online); logout apaga dados locais so da
  conta que sai; aria-label em inputs; abas com roles; Procfile
  alinhado ao Dockerfile; CI sobe container e confere /health,
  permissions restritas e Dependabot semanal.

# Capybara Chess Beta 0.9.0-beta.133

## Rodada continua — auditoria paralela social/jogo/frontend

MELHORIAS_300: item 154 fechado (197 feitos / 103 abertos).
MELHORIAS_500: itens 109, 210, 247, 248, 276, 319, 327, 331, 351,
369, 426, 427, 432, 448, 449, 460, 474, 475 fechados
(225 feitos / 275 abertos).
Bugs provados em tests/test_beta133_audit.py (unidades+HTTP+banco).

- Social/conta: amizade/mensagem/desafio de conta fantasma recusados;
  notificacao expirada fora da caixa e convite/pedido de ja-membro
  consumido; sucessao/transferencia de lideranca so p/ conta real;
  alvo de clube com caixa diferente resolve (cargo/mute/kick/etc.);
  chat de guerra so elenco em guerra ativa; google_sub corrompido
  nao conta como vinculo; item de missao conferido no inventario
  relido (claim nao queima sem item); guerra e ranking Bermuda com
  gemea BLOB sem duplicar/perder ponto.
- Jogo/analise/dados: resgate do bot desconta a espera real (teto
  5 s); restore com teto fisico de relogio por lado; configure da
  analise com fallback; livro grava EPD canonico; limpeza so marca
  timestamp apos sucesso (retry imediato); analyze_game nao consome
  gerador gigante; missoes nao creditam nao-participante; tradutor
  PostgreSQL traduz MIN/MAX com CAST.
- Frontend: avatar com allowlist (data:image//static, sem rastreio
  externo); drag captura o ponteiro e pointercancel restaura
  transicao/selecao; poll PvP/espectador com backoff em erro;
  imagens de ranking/loja lazy; online/offline revalida /health com
  debounce e toast so na mudanca. Imports mortos removidos com lint
  proprio no CI (sem dependencia nova).

# Capybara Chess Beta 0.9.0-beta.132

## Rodada agendada (15 min) — auditoria paralela jogo/analise/frontend

MELHORIAS_300: itens 240, 241, 244, 253 fechados (196 feitos / 104 abertos).
MELHORIAS_500: itens 108, 117, 139, 179, 182, 186, 194, 241, 365, 378,
403, 428, 429, 433, 444, 465 fechados (207 feitos / 293 abertos).
Bugs provados em tests/test_beta132_audit.py (unidades+HTTP+banco).

- Jogo: primeiro lance limitado ao ritmo personalizado (10 s nao exibe
  19 s); repeticao tripla preservada quando o FEN diverge so nos
  contadores; criador de desafio com cor aleatoria nao e espectador do
  proprio waiting (waiting_creator); falha do motor na criacao nao vira
  lance aleatorio em partida que vale selo/Bermuda/rating (503, sem
  criar); takeback PvP usa o campo turn do historico; razao de empate
  calculada uma vez na resposta do lance.
- Analise/dados: analyze_game aceita UCI em caixa alta e dict {'uci'}
  normalizando caixa (cache/hash/motor iguais); mate 0 e terminal com
  sinal certo; record_result preserva o primeiro registro da
  liquidacao; busca numerica poe o id exato antes de display_name igual;
  migrate abre caminho SQLite com ?/#/%/espaco.
- Frontend: sair da fila ao fechar usa fetch keepalive com CSRF
  (sendBeacon levava 403 e prendia na fila); takeback limpa e repinta
  premoves; loadFriends sem rejeicao solta; skin/cor/badge com
  allowlist e saneamento; callbacks de arrasto mortos removidos;
  intervalos com handle; inventario sempre lista normalizada; previa
  da loja traduz so o card e so rola se saiu inteiro da tela.

# Capybara Chess Beta 0.9.0-beta.131

## Rodada agendada (15 min) — auditoria paralela jogo/social/frontend

MELHORIAS_300: sem fechamento (192 feitos / 108 abertos).
MELHORIAS_500: itens 107, 116, 121, 122, 131, 178, 185, 188, 234, 240,
269, 279, 284, 293, 294, 299, 310, 313, 325, 340, 430, 462, 463
fechados (191 feitos / 309 abertos).
Bugs provados em tests/test_beta131_audit.py (unidades+HTTP+banco).

- Jogo: chat pos-jogo (gg) volta a funcionar (status encerrado real,
  nao o literal 'finished' da Beta 130); resign sem nenhum meio-lance valido nao liquida rating (online,
  Bermuda PvP/bot, calibracao, desistência automatica); bot com a mesma
  graca de bandeira do jogador; empate do bot e takeback contam so
  lances validos; cooldown de 2 meios-lances apos recusa de empate PvP;
  analise aceita ate 1000 meios-lances; ritmo personalizado exige
  incremento <= tempo inicial (10+60 recusado).
- Social/conta: evento futuro nao some atras de passados; reset mantem
  ban de clube e estorna presente pendente enviado sem farm; perfil/
  amizade/pedido de entrada resolvem caixa trocada; pedido de entrada
  expira em 30 dias; convite de quem nao e mais oficial nao entra;
  enquetes abertas todas no payload; ranking classico sem fantasma;
  busca exige 2+ caracteres; mensagem com bidi/zero-width recusada
  (emoji e acentos passam); settings do clube estrito; friendly da
  guerra precisa ser bool; elenco da guerra so com conta; silenciado
  nao vota em enquete.
- Frontend: chat da partida sem duplicar mensagem nem crescer sem teto
  no DOM; historico/perfil/missoes/replay toleram payload corrompido;
  logout para timers e limpa chat/avatar; senha com autocomplete certo
  no cadastro/login. Frases novas nos 7 idiomas.
- Itens ja corrigidos provados e fechados: vez do FEN (116), minimo PvP
  com historico lixo (131), desbanir gemeo (284), convite futuro (294).

# Capybara Chess Beta 0.9.0-beta.130

## Rodada agendada (15 min) — bot/chat/classico + prova de itens ja corrigidos

MELHORIAS_300: sem fechamento (192 feitos / 108 abertos).
MELHORIAS_500: itens 26, 51, 73, 130, 146, 180, 181, 348, 359, 399, 415
fechados (168 feitos / 332 abertos).
Bugs provados em tests/test_beta130_audit.py (unidades+HTTP+banco).

- Bot: entre 20 s e 24 s o pensamento e limitado ao que sobra acima
  dos 20 s (com 21 s pensa 1 s, nao 4 s) e o think_time_ms devolvido
  bate com o sono real, para bullet curto nao perder o relogio no sono
  artificial; sem relogio valem os 4 s de sempre (500#348/#359).
- Chat da partida: enviar so em partida ativa ou encerrada de verdade
  (o "gg" pos-jogo continua); abortada vira historico somente-leitura
  e desafio waiting nao aceita mensagem sem oponente (500#146). Erro de bot classico sem classic_mode agora
  diz que o bot e do Bermuda e pede o catalogo do ritmo (500#181).
  Frases novas nos 7 idiomas.
- Decisoes documentadas no codigo: sessao Flask assinada e nao cifrada
  (so identificadores opacos) (500#26); HSTS sem preload de proposito
  (500#51); cadastro revela nick em uso, login generico (500#73).
- Itens ja corrigidos/documentados ganharam prova e fecharam: premio
  sem conta nao consome award (500#130), nome classico em BLOB nao vira
  identidade (500#180), nomes/bandeiras classicos unicos e existentes
  (500#399), anti-pirataria em SEGURANCA.md (500#415).

# Capybara Chess Beta 0.9.0-beta.129

## Rodada agendada (15 min) — auditoria paralela auth/jogo/social

MELHORIAS_300: sem fechamento (192 feitos / 108 abertos).
MELHORIAS_500: itens 4, 5, 6, 7, 15, 31, 36, 46, 47, 61, 62, 63, 70, 72, 85, 87, 88, 89, 90, 106, 112, 113, 114, 126, 135, 136, 137, 152, 153, 161, 163, 169, 176, 183, 189, 252, 256, 268, 271, 273, 274, 281, 285, 288, 290, 291, 300, 384, 385, 390, 391, 393, 394, 405, 407, 408, 409, 410, 412, 418, 478, 479, 484, 496 fechados
(157 feitos / 343 abertos).
Bugs provados em tests/test_beta129_audit.py (unidades+HTTP+banco).

- Senha: parser com tetos (hash malformado e 401, nao 500 nem DoS),
  pbkdf2/scrypt fraco migra no login, falha barata paga dummy;
  cadastro duplicado nao paga scrypt; spraying por IP com
  Retry-After; logout de aba velha funciona e limpa cache/storage
  do aparelho (Clear-Site-Data so no encerramento explicito).
- Origem http recusada em HTTPS, CSP com caminhos exatos dos CDN e
  img-src fechado, PKCE S256 no Google, e-mail/userinfo validados,
  log OAuth sem detalhe, select_account no vinculo, SECRET_KEY
  fraca recusada em producao, aviso de Google parcial, HOST local
  por padrao, render.yaml com ADMIN_USERS/ADM_PROMO_CODE.
- Jogo: graca de 0,5s consumida uma vez (debito preservado),
  takeback nao apaga tempo pensado, bot nao aceita empate ganhando
  e sorteio com segredo, missoes exigem partida real e eventos do
  lance reconstruido, selo so catalogo/bot certo/sem convidado,
  elegibilidade Google dos dois lados (join/revanche), fila nao
  rouba vaga do oponente e aborta waiting proprio, lease com token
  obrigatorio, random compativel com Bermuda/classico, move
  reenviado em partida encerrada nao e sucesso, cache de analise
  confere soma das contagens.
- Social: saldo relido apos debito, partidas de amigos com
  username+display, senha do clube depois de ban/fechado/cheio,
  nao-membro sem desafios/enquetes/eventos/torneios, mensagem
  longa recusada (com maxlength), silenciado sem desafio de clube,
  role no-op sem evento, mute inexistente 404, nao curte a propria,
  convite entra com recrutamento fechado, max_members corrompido
  normalizado, evento corrompido nao esconde o real.
- Banco/ferramentas: SQLite 0600 e journal_mode conferido, cursor
  PG fechado, rowcount do executemany, release do pool 1x, timeouts
  PG, geradores atomicos sem assert, livro rejeita DEL, puzzles
  corrompido regenera, settings.json fora da raiz.
- Frontend: logout aguarda os POSTs, sair-de-todos so recarrega
  com sucesso, salvar nome/bio com busy separado e captura de
  sessao, idioma normalizado no boot. Frases novas nos 7 idiomas.

# Capybara Chess Beta 0.9.0-beta.128

## Rodada agendada (15 min) — core defensivo + social/jogo

MELHORIAS_300: itens 91, 148 e 258 fechados
(192 feitos / 108 abertos).
MELHORIAS_500: itens 144, 148, 151, 156, 157, 158, 159, 242,
251, 255, 259, 324, 334, 345, 353, 371, 373, 389, 397, 398,
437, 457, 466, 482, 483 e 490 fechados (93 feitos / 407 abertos).
Bugs provados em tests/test_beta128_audit.py (unidades+HTTP+banco+Node).

- Helpers defensivos nao levantam nem com padrao corrompido;
  json_dict devolve copia; book_info(None) e fora do livro;
  precisao geral com teto de entradas; wait do Stockfish
  saneado; timeout com lado invalido nao inventa vencedor;
  fetchmany(0) do Postgres vazio sem consumir.
- Chat da partida avisa has_more e o cliente pagina o backlog
  na hora; revanche recusada tem cooldown de 10 min; aborto,
  empate e takeback com guardas pelo valor observado.
- Presente sem 500/sucesso falso; amigos sem duplicar nem
  conta apagada; destinatario com caixa trocada resolve o
  nick real (amizade, presente, desafio, mensagem, remover);
  settings rejeita campo desconhecido; nota de missao nao
  vaza partida de terceiros.
- Frontend: incremento numerico (sem relogio 1802), lastSanOf
  nao-texto, avatar com teto local e bitmap sempre fechado,
  perfil com guardas, copia so comemora se copiou, mineralSvg
  sem parametro ignorado, utcnow depreciado fora.
- Frases novas nos 7 idiomas.

# Capybara Chess Beta 0.9.0-beta.127

## Rodada agendada (15 min) — auditoria paralela + fila

MELHORIAS_300: sem fechamento (189 feitos / 111 abertos);
230 e 279 avancaram (parciais).
MELHORIAS_500: itens 12, 44, 53, 59, 78, 177, 209, 257, 346
e 454 fechados (67 feitos / 433 abertos); 105 avancou (parcial).
Bugs provados em tests/test_beta127_audit.py (HTTP+banco+Node).

- Fila ranqueada: ritmo com zeros a esquerda ('060,00') agora
  canoniza para '60,0' na entrada e vagas antigas sao
  normalizadas — mesmo ritmo sempre pareia.
- Relogio: client_elapsed_ms forjado (0/1 ms em lance de 10 s)
  nao concede mais 0,25 s gratis; compensacao honesta igual.
- Empate reivindicado nao vale em posicao terminal: mate ou
  afogamento com relogio de 50 lances nao vira empate.
- Chat de amigos mostra as ultimas 50 mensagens (antes ficava
  preso nas 50 mais antigas e o novo nunca aparecia).
- Limpeza de 7 dias preserva o chat de partida ativa/esperando.
- Erros HTTP em portugues, sem descricao interna, com Allow
  preservado e request_id nos 5xx; SW zera o CSRF do shell em
  qualquer ordem de atributos da meta.
- Limpeza: funcoes mortas removidas (getHistoryFromGame,
  peekPreviousMove, sfxNotify, generateShareLink, reducedMotion,
  reduced, tick, contextOf).

# Capybara Chess Beta 0.9.0-beta.126

## Rodada agendada (15 min) — fila da Beta 125

MELHORIAS_300: itens 267 e 289 fechados
(189 feitos / 111 abertos); 230 avancou (parcial).
MELHORIAS_500: sem fechamento (57 feitos / 443 abertos).
Bugs provados em tests/test_beta126_audit.py (HTTP+banco)
e tests/test_puzzles.py.

- Bots: falas de personalidade (inicio e bordao) dos 12 bots
  agora nos 7 idiomas — ru/de/hi nao caem mais no ingles;
  campo emoji morto removido.
- Replay: PGN sem injecao de cabecalho nem 500 quando nome ou
  motivo de encerramento gravados tem quebra de linha/controle
  (valores sanitizados, resultado real preservado).
- Estudos: 4 puzzles mate3 (05, 08, 14, 18) terminavam em
  mate em 2 contra defesa cooperativa; linhas trocadas pela
  defesa mais resistente (5 lances, mesma posicao) e guarda
  de comprimento no teste/gerador.
- Estudos: sair da tela ou esconder a aba congela os timers
  da licao de gambito e da resposta do puzzle; voltar retoma
  de onde parou, sem avancar lance sem ninguem ver.
- Limpeza: funcoes mortas toggleBotList/syncBotSelection
  removidas (sem nenhuma referencia).

# Capybara Chess Beta 0.9.0-beta.125

## Rodada agendada (15 min) — auditoria profunda paralela

MELHORIAS_300: itens 246, 264, 272 e 278 fechados
(187 feitos / 113 abertos); 290 avancou (parcial).
MELHORIAS_500: sem fechamento (57 feitos / 443 abertos).
Bugs provados em tests/test_beta125_audit.py (HTTP+banco)
e tests/gambit_judge_test.js.

- Relogio: auto-abort de 20s nao preempta mais a bandeira
  em ritmo personalizado menor que 20s (10+0 idle liquidava
  aborto sem rating se o poll chegasse depois dos 20s; agora
  liquida timeout). Controle 60+0 segue abortando.
- Avaliacao: adiar mate forcado conta o lance jogado
  (mate_after da posicao seguinte +1; mate em 2 -> 3 tinha
  precisao ~100, agora piso de perda). Mate sofrido igual.
- Livro de aberturas corrompido tem cache negativo de 120s
  (antes relia o arquivo a cada posicao da analise).
- Estudos: sync em lotes sequenciais de 100 (acumulado
  offline passava do teto de 300 novos e nunca sincronizava);
  juiz de gambitos com timeout de 15s, cp invalido recusa e
  mate 0 entregue nao inverte o vencedor.
- Clubes (gemea TEXT+BLOB): meta semanal nao paga sem jogar;
  guerra MVP/contribuicao/temporada, stats do membro, torneio
  e listas de partidas sem dobrar; RSVP sem dobrar e POST
  conserta status podre; check-in com membro gemeo paga XP;
  detalhe do clube sem 500 por id BLOB.
- Frontend: uiDialog prende Tab no cartao; gesto do tabuleiro
  por pointerId (segundo dedo nao sobrescreve); guia respeita
  o interruptor de vibracao e "primeira vitoria" e por conta;
  tooltip dos selos e fallback do resumo nos 7 idiomas.
- Descartados da auditoria: clamp Elo de 400 e regra FIDE
  documentada; desconto limitado do resgate do bot e regra
  da casa documentada (Beta 72).

# Capybara Chess Beta 0.9.0-beta.124

## Rodada agendada (15 min) — fila da Beta 123

MELHORIAS_300: itens 126, 143 e 180 fechados
(183 feitos / 117 abertos). MELHORIAS_500: sem fechamento
(57 feitos / 443 abertos). Bugs provados em
tests/test_beta124_audit.py (HTTP+banco).

- Revanche Bermuda: decisao deterministica por
  HMAC(SECRET_KEY, jogador+partida) — sem dict de sessao com
  teto de 20 que expulsava a partida e rerrolava ate aceitar;
  status/classic_mode desconhecidos recusam (antes 'xyz'
  passava como partida encerrada).
- Notificacoes: rematch pendente/respondido com data futura
  nao esconde mais o legitimo no LIMIT 50 (janela bilateral
  e expiracao de futuro/ilegivel, como presentes).
- ensure_classic_profile repara bot faltante mesmo com
  contagem de linhas >=700 inflada por numeros fora da
  faixa (caminho unico copia+semente, sem duplicar gemea
  BLOB; rating evoluido do blitz preservado na copia).
- Presenca gemea TEXT+BLOB nao duplica mais ranking, busca,
  amigos nem membro de clube (EXISTS/escalar no lugar do
  LEFT JOIN); perfil classico gemeo nao duplica jogador no
  ranking Bermuda; selo com earned_at futuro nao vence o
  real e partida de amigo com updated_at futuro nao esconde
  a legitima do espectador/clube.
- Auditoria paralela (reproduzido): guerra de clubes nao
  pontua a mesma partida 2x com game_id em BLOB (placar
  deduplicado por partida); membro gemeo TEXT+BLOB nao
  duplica lista/total/check-ins nem CSV; historico do
  perfil e desafios do clube com data futura nao escondem
  o legitimo; like com reacao previa em BLOB descurte no
  primeiro clique (follows/RSVP sem gemea).
- core/bot_identity: asserts de tamanho das listas
  paralelas de paises (falha no import, nao no jogo).

# Capybara Chess Beta 0.9.0-beta.123

## Rodada agendada (15 min) — helpers de liquidacao + auditoria paralela

MELHORIAS_300: item 227 fechado (180 feitos / 120 abertos);
43 avancou (parcial). MELHORIAS_500: sem fechamento
(57 feitos / 443 abertos). Bugs provados em
tests/test_beta123_audit.py (HTTP+banco+Node).

- Economia/rating: award_game_coins nao paga quem nao jogou a
  partida (espectadora ganhava 50 de partida alheia); os quatro
  settle_* de rating exigem partida existente com os mesmos
  jogadores da linha gravada (settle fantasma mudava rating
  400->500 e Bermuda rendia delta sem partida).
- Clube/social (auditoria paralela, reproduzido): travas
  createClubBusy/joinClubBusy nao vazam mais ao criar sem nome
  ou cancelar a senha (bloqueavam clube ate recarregar);
  ends_at de guerra em BLOB decodifica (guerra ativa nao e
  cancelada ao abrir o clube); desafio de clube com data
  futura/BLOB expira (janela bilateral, nao e mais eterno);
  missao com mission_id BLOB aparece concluida no payload.
- Frontend: menus idioma/cor/ritmo com role=listbox/option,
  aria-selected sincronizado, setas/Home/End navegam, seta no
  gatilho abre focando a selecionada, Esc devolve o foco
  (300#227 fechado).
- core/rating: CALIB2_K morto removido e docstring alinhada
  ao codigo vigente (300#43 parcial).

# Capybara Chess Beta 0.9.0-beta.122

## Rodada agendada (15 min) — fila da Beta 121

MELHORIAS_300: item 274 fechado (179 feitos / 121 abertos);
227 avancou (parcial). MELHORIAS_500: sem fechamento
(57 feitos / 443 abertos). Bugs provados em
tests/test_beta122_audit.py (HTTP+banco+Node).

- Auth/economia: conta Google nova grava a marca
  welcome_coins (moedas iniciais travadas 24h p/
  presente/doacao, igual ao cadastro com senha — alt Google
  nao fura mais a trava anti-farm da Beta 121).
- Jogo: award_game_coins e claim_result_settlement de
  partida inexistente nao pagam moeda fantasma nem consomem
  claim (missoes do bot idem via claim central); amount
  str/float/bool/gigante falha fechado sem crash.
- Frontend: aria-expanded sincronizado nos menus de
  idioma/cor/ritmo (antes sempre "false"), aria-controls
  nos gatilhos e nas notificacoes, Esc fecha menu picker
  aberto, botao Mais com aria-expanded/controls em todos
  os fechamentos (300#274 fechado; #227 parcial — roles/
  setas seguem).

# Capybara Chess Beta 0.9.0-beta.121

## Rodada agendada (15 min) — fila da Beta 120 + auditoria profunda

MELHORIAS_300: itens 226, 247, 288 e 296 fechados
(178 feitos / 122 abertos); 42 e 274 avancaram (parciais).
MELHORIAS_500: item 253 fechado (57 feitos / 443 abertos);
498 avancou (parcial). Bugs das 3 auditorias provados em
tests/test_beta121_audit.py (HTTP+banco+Node).

- Jogo: gemeas TEXT+BLOB liquidam 1x sem reaplicar; vez do
  FEN vence turn divergente (sem jogar peca do adversario);
  retry de liquidacao incompleta no /state (#42); relogio e
  last_move_time corrompidos reparados sem ressuscitar
  relogio cheio; ritmo clampado; fila/join/revanche
  revalidam contraparte; game_type desconhecido 409; abort
  conta plies validos/FEN; missoes de jogo exigem lances
  validos; /state anonimo nao escreve.
- Social/auth: rate-limit por IP em cadastro/login/promo e
  moedas iniciais travadas 24h p/ presente/doacao (farm de
  alts); auth_version corrompida revoga sessoes; amizade
  expira em 30 dias com teto por destinatario (500#253);
  presente sem duplicar pendente; desafio/clube com
  cooldown pos-recusa e futuro expirado; homoglifos latinos
  recusados e bio com a regra do nome; guerra BLOB via
  CAST; missao claimed=-1 resgata.
- Frontend: teclado no tabuleiro principal
  (setas/Enter/Esc com anuncio, 7 idiomas); subarvores
  ocultas reveladas traduzidas; payload de clube e listas
  com guardas; storage bloqueado sem travar revanche;
  aria/title nos 7 idiomas; corrida logout/polls
  descartada; modais com foco preso; poll de ranking sem
  destruir foco; detalhe do clube retraduz sem fetch.

# Capybara Chess Beta 0.9.0-beta.120

## Rodada agendada (15 min) — fila da Beta 119 + auditoria profunda

MELHORIAS_300: item 48 fechado (174 feitos / 126 abertos);
42, 83 e 138 avancaram (parciais). MELHORIAS_500: item 311
fechado (56 feitos / 444 abertos); 253 avancou (parcial).
Bugs das 3 auditorias provados em tests/test_beta120_audit.py
(HTTP+banco+Node).

- Jogo: calib2_games negativo nao perde mais a liquidacao;
  liquidacao parcial libera o claim e o retry completa sem
  duplicar; FEN em BLOB monta tabuleiro; missao com
  completed/progress negativos cura; aborted_at BLOB nao
  conta na cota; bot_number BLOB acha o bot; fila com rating
  clampado e google_sub em branco recusado; lease vazia
  fail-closed (lease em processo e desenho: workers=1).
- Social/auth: GET de clube/missoes/ranking nao toma trava
  de escrita quando nada esta vencido; homoglifos
  (cirilico/fullwidth/invisiveis) recusados em display,
  username, clube, tag e apelido sem banir alfabeto; poda
  de sessoes remember com graca de 60 s; farm doar+reset
  fechado (reposicao de moedas 1x/24h); logout so com
  remember revoga em vez de restaurar; guerra com cooldown
  apos recusa/expiracao; pedido de amizade com teto de 20
  pendentes e cooldown apos recusa.
- Frontend: tabuleiros de Estudos jogaveis por teclado
  (setas/Enter/Esc com anuncio), tutorial fr/ru com
  gambitos e missoes de gambito nos 6 idiomas, janela de
  450 ms do puzzle travada, puzzle do dia sem pular o
  continuar, resize/rotacao nos Estudos, estado corrompido
  saneado e tutorial sem travar com storage bloqueado.

# Capybara Chess Beta 0.9.0-beta.119

## Rodada agendada (15 min) — fila da Beta 118 + auditoria profunda

MELHORIAS_300: item 286 fechado (173 feitos / 127 abertos);
285 e 226 avancaram (parciais). MELHORIAS_500 inalterada
(55 feitos / 445 abertos); 332 avancou (parcial). Bugs das
3 auditorias provados em tests/test_beta119_audit.py
(HTTP+banco+Node).

- Gambitos: idea de variants/exercises e nomes das variantes
  nos 7 idiomas (100 ideias unicas x 5 novos, propagadas aos
  500 exercicios; gambit_data_test sem avisos e agora exige).
- Estudos: totais derivados dos dados (300#286), tocar outra
  peca propria troca a selecao no gambito (sem erro/motor),
  checkpoint de 5 s sem gravar o estado inteiro, relogio sem
  escrita repetida no DOM, trocar idioma nao reinicia
  puzzle/exercicio em andamento.
- Jogo: username em BLOB liquida rating PvP e aparece no
  cabecalho; semente Bermuda e exibicao humana clampadas;
  cache de analise com game_id em BLOB normalizado (sem
  recalcular Stockfish para sempre); takeback com teto
  fisico de relogio; claim_timeout repara last_move_time
  futuro; replay com id em BLOB nao e 500.
- Social/user: JPEG APPn entre scans removido (GPS nao vaza
  no avatar); missao/voto/presenca/bot classico em BLOB sem
  duplicar (claim paga uma vez); desafio direto e chat com
  created_at em BLOB expiram; Accept-Language le q em
  qualquer posicao dos parametros.
- i18n residual: aria Reproduzir/Pausar, titulo do selo e
  folha Mais acompanham o idioma.

# Capybara Chess Beta 0.9.0-beta.118

## Rodada agendada (15 min) — fila da Beta 117

MELHORIAS_500: 302, 305 e 309 fechados (55 feitos / 445 abertos);
MELHORIAS_300 inalterada (172/128). Bugs provados em
tests/test_beta118_audit.py (HTTP+banco+Node).

- Gambitos: notes da lição nos 7 idiomas (es/fr/ru/de/hi novos);
  idea de variants/exercises segue pt/en (fila).
- Settings: toggles em fila serial (postProfileSettings) — POSTs na
  ordem dos cliques, sem corrida de sequência gravando valor velho.
- Textos dinâmicos nos 7 idiomas: classicModeName (ranking Bermuda,
  selo da partida, resumo de rating), formatEloRange e brasões de
  clube (title/aria-label).
- Relógios: teto de 86400 s em toda leitura (_capped_clock) e
  last_move_time muito no futuro reparado para agora com guarda pelo
  valor cru (timeout/auto-abort não congelam mais; skew de 5 s ok).
- Clube: contribuição de visitante não vaza war_points (500#305),
  export CSV com LIMIT 5000 (500#302), payload com clamp de
  xp/troféus/temporada/cofre/max_members (500#309).
- Rematch clássico: exige login e partida Bermuda encerrada do
  jogador; decisão presa à partida na sessão, sem rerrolar.

# Capybara Chess Beta 0.9.0-beta.117

## Rodada agendada (15 min) — auditoria profunda (jogo/social/frontend)

Itens 160, 238, 239, 257 e 259 da MELHORIAS_300 fechados
(172 feitos / 128 abertos); 42, 48, 83 e 226 avançaram mas seguem
abertos. MELHORIAS_500: 17, 246, 254 e 289 fechados (52/448);
288 e 332 parciais. Bugs das 3 auditorias provados em
tests/test_beta117_audit.py (HTTP+banco+Node).

- Jogo: claim de liquidação liberado sem registro (winner inválido/
  conta inexistente não queima, retry liquida; #42 parcial); posição
  terminal liquida pelo tabuleiro em claim_timeout/move (afogamento
  não vira vitória por tempo); abort só de jogador e sem escapar da
  bandeira; fila ranqueada/perfis Bermuda/missões/games.id em BLOB
  (heartbeat lixo não é fresco); resgate do bot com turn corrompido;
  lease do bot com token (#48 parcial, premissa workers=1);
  anti-farm só conta UCI válido, selo exige lance válido, award com
  CAST/rowcount sem queimar claim; game_type BLOB no claim_draw;
  takeback PvP marca assisted; expirações fail-closed.
- Social/user/auth: cura de clubes no boot com CAST (membro/líder/
  vice BLOB preservados); amizade/clube/desafio/notificação/presença
  em BLOB; WebP com whitelist de chunks de verdade e JPEG com dois
  SOF recusado; follow/settings com tipos estritos; país só ISO real
  com q finito; display_name duplicado recusado; enquete corrompida
  sem voto invisível; perfil com whitelist de status; auth_time
  futuro recusado; throttle casefold (500#17); desafios novos
  primeiro (500#246); remover amigo cancela pendente (500#254);
  silenciado não curte; girar convite cancela pendentes (500#289);
  is_admin fonte única (300#160).
- Frontend/tradução: fila da Beta 116 fechada — mapa reverso impede
  envenenar o cache de tradução após F5, showTranslated traduz
  modal/painel ao revelar, Estudos/Gambitos re-renderizam ao trocar
  idioma preservando progresso; aria-label/title/alt traduzidos
  (#226 parcial); travas findClassicMatch/claim de missões/avatar/
  clube, escapes e safeId, guards de payload de clube, picker/stats
  do perfil/Ilimitado localizados nos 6 idiomas além do PT.

# Capybara Chess Beta 0.9.0-beta.116

## Rodada agendada (15 min) — auditoria profunda (jogo/social/frontend)

Itens 10, 45, 73, 78 e 86 da MELHORIAS_300 fechados (167 feitos /
133 abertos); 42, 48 e 83 avançaram mas seguem abertos (ver notas
na lista); MELHORIAS_500 inalterada (48/452); SEGURANCA.md ganhou
nota do remember-token fail-closed. Bugs das 3 auditorias provados
em tests/test_beta116_audit.py (119 verificações, HTTP+banco+Node).

- Jogo: rollback parcial do rematch preserva presença/heartbeat
  (#10); liquidação com game_id explícito e fail-closed fora de
  rota (#45); idempotência BLOB em moedas/rating/claims; histórico
  sem turn por paridade (abort/player_has_moved); incremento
  negativo clampado e relógios com piso 0; selo com whitelist
  fail-closed (status desconhecido não conta, também na revogação
  do boot); bot_name clássico BLOB decodificado; cleanup da fila
  com CAST; esgotamento de missões/rating do bot avisa no log e
  claim de missões só consome com escrita confirmada (#42 parcial);
  lease do bot expurga expiradas com teto (#48 parcial);
  claim_draw limpa takeback, action dict no draw_offer dá 400 e
  /game/active usa o FEN com turn corrompido.
- Social/user/auth: remember-token com expires_at parseado
  fail-closed e revogações com CAST; presente com item_id BLOB
  aceita e item desconhecido é recusado com estorno; só
  IntegrityError vira 409 (#78); GET do clube sincroniza antes de
  ler e o payload traz trophies frescos (#83 parcial, pagamento
  preservado); XP de entrada/diário, check-in e meta semanal sem
  repetição com BLOB; mute BLOB respeitado; enquete com
  created_at futuro encerra e RSVP exige starts_at futuro válido;
  teto diário/cooldown de guerra ignoram finished_at futuro;
  reset/delete alcançam referências BLOB (líder/membros/jogos/
  promo/clube); Estudos e promo sem contagem/resgate duplo BLOB;
  notificações/desafio/perfil/histórico com CAST; vínculo Google
  com CAST sem consulta duplicada (#86); avatar JPEG corta no
  primeiro EOI real (FF00/RST respeitados).
- Frontend/tradução: fila da Beta 115 fechada — missões 101/101,
  ajuda 40/40, loja 38/38 nomes + 5/5 raridades e earned_note 5/5
  nos 6 idiomas além do PT (140 frases novas); loadMissions
  localiza título/dificuldade/earned_note/item; cache
  __capybaraText sem envenenamento (setLocalizedText + delete no
  refreshNavLabels); walker de tradução escopado à tela visível
  com data-no-translate nas listas do usuário; setLanguage
  remonta a ajuda e re-renderiza só a área visível, sem polling.
- Fila: nós dinâmicos persistentes fora dos migrados ainda podem
  envenenar o cache se o walker passar visível; modal oculto
  aberto sem translateStaticPage pode mostrar idioma anterior;
  UI dinâmica de Estudos/Gambitos fora do escopo; #42/#48/#83
  parciais acima. Sem teste em navegador/aparelho real.

# Capybara Chess Beta 0.9.0-beta.115

## Rodada agendada (15 min) — G2 + auditoria profunda (jogo/social/frontend)

G2 fechado: o poll do /state agora manda assinatura do histórico
(FNV-1a cliente+servidor); tamanho igual com conteúdo divergente
volta integral, cliente antigo sem assinatura idem. Itens 11, 19 e
45 da MELHORIAS_500 fechados (48 feitos / 452 abertos; 11 já estava
corrigido na Beta 110, só faltava marcar); MELHORIAS_300 inalterada
(162/138); SEGURANCA.md sem item novo. Bugs das 3 auditorias
reproduzidos antes e provados em tests/test_beta115_audit.py.

- Jogo: identidade em BLOB (white/black/creator/winner/bot_seal,
  sender/recipient de amigo, opponent/requester de revanche) com
  CAST nas comparações; status desconhecido fail-closed em
  replay/análise/revanche; entrar na fila ranqueada liquida bandeira
  caída/posição terminal antes da desistência automática; settle de
  relógio liquida posição terminal pelo tabuleiro (afogamento não
  vira timeout); takeback sem tempos no histórico mantém os
  relógios atuais; auto-abort de primeiro lance por paridade.
- Social/economia: guerra/ban/presente/convite com status/username
  em BLOB casando (CAST); estorno de presente clampado ao preço real
  + taxa; expiração de presente/convite fail-closed com created_at
  ilegível/futuro; teto diário de troféu/XP de guerra por clube
  (rotação de alts não farma); reset preserva Estudos/missões de
  estudo (anti-farm de 3.435 moedas/ciclo); GET /missions e sync de
  Estudos sob a trava do reset/delete; missão de Estudos com
  progress/completed NULL conclui; claim com coins em texto credita
  certo; username em BLOB encontra a conta.
- Frontend/segurança: Retry-After real; CSRF limpo no logout/401;
  escapeHtml de null/undefined vazio; numéricos de clube/guerra/
  utilidades/precisão com safeNum; clubes com catch e guardas de
  array/campo; timer de Estudos pausa fora do lobby e só retoma com
  o puzzle na tela; card da loja por teclado; linha de material
  retraduz ao trocar idioma. Frase nova nos 7 idiomas.
- Fila: ajuda/missões sem tradução completa e walker de tradução
  escopado (frontend 4/5/8 parciais) para rodada futura.

# Capybara Chess Beta 0.9.0-beta.114

## Rodada agendada (15 min) — auditoria profunda (social/frontend/jogo)

Todos os bugs abaixo foram reproduzidos antes da correção por 3
auditorias somente-leitura sobre a Beta 113 (sondas
`/tmp/audit_g113_43b7.py`, `/tmp/sonda61d3869a*.py`, frontend em
Node) e provados em `tests/test_beta114_audit.py` (HTTP + banco +
Node). Itens 235, 329, 436 e 439 da lista `MELHORIAS_500.md`
fechados (45 feitos / 455 abertos); MELHORIAS_300 inalterada
(162/138); SEGURANCA.md sem item novo. O item 325 segue aberto
(a parte "desbane" não foi tratada; só o estorno de presentes).

- Social/contas: presente pendente estorna preço+taxa ao remetente
  no reset/delete do destinatário (reivindicação com rowcount, sem
  farm no reset do remetente e sem estorno duplo); login aceita
  nick acentuado em caixa alta/NFD (NFC+casefold); display_name e
  nome de clube em NFD não furam anti-impersonação; inventário
  BLOB não quebra compra/promo/missão/equipar/aceitar presente
  (CAST nas guardas); privacy de clube desconhecida recusa entrada
  (fail-closed); RSVP/featured_member de tipo errado dão 400 sem
  apagar nada.
- Frontend: índices dos Estudos saneados; membros do clube com
  inlineArg (apóstrofo); completeLogin saneia cosméticos/
  conquistas/inventário; localStorage bloqueado não trava
  boot/login/idioma; campos numéricos crus fora do innerHTML
  (safeNum); relógio do jogador/espectador sem NaN:NaN.
- Jogo/rating: guardas SQL de status/game_type em CAST (lance com
  status BLOB aplica de verdade, não 200 vazio); rating clampado
  para a faixa válida na entrada; last_move_time BLOB não congela
  timeout/auto-abort; draw_offer_count negativo não fura o teto
  de 3; anti-oráculo de análise enxerga status/game_type/fen em
  BLOB; ranked/chat/replay/claim_timeout com BLOB sem 500.
- Fila: G2 (history_unchanged só compara tamanho) segue para a
  próxima rodada — exige protocolo cliente/servidor.

# Capybara Chess Beta 0.9.0-beta.113

## Rodada agendada (15 min) — auditoria profunda (frontend)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe113.js` sobre a Beta 112) e provados em
`tests/test_beta113_audit.py`. Itens 224, 225, 233, 236, 249, 250,
254, 255, 261, 265, 266, 270, 271, 273 e 284 da lista
`MELHORIAS_300.md` fechados (162 feitos / 138 abertos);
MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem item novo.

- Online sem travar: poll PvP/espectador ganha timeout de 5 s
  (conexão pendurada não congela mais a atualização da partida) e o
  FEN recebido é validado antes de entrar no tabuleiro.
- Segurança: onclick inline escapa aspas simples (`inlineArg`, nick
  com `'` não quebra/injeta) e o token CSRF só é aceito de resposta
  da mesma origem.
- Interface: Missões não expulsam mais para Bots após 30 s; toast de
  conexão não é escondido pelo timer do anterior; status online
  ignora resposta velha; barra inferior relê o idioma ao trocar;
  botão Google não restaura frase antiga ("Continuar com Google"
  agora traduzido nos 7 idiomas); tradutor não mexe em
  script/style nem em texto do usuário (chat/bio/nick).
- Dados corrompidos: coins/rating saneados, skin inválida não
  derruba o lobby, Estudos sobrevivem a estado salvo de tipo errado
  e não regravam sem mudança; material capturado desconta promoção
  (peão promovido não é "capturado") e cor indefinida não vira
  brancas; retry de imagem respeita query e reseta ao carregar;
  revisão: resize preso ao próprio tabuleiro e lista redesenha ao
  trocar idioma/reavaliar.

# Capybara Chess Beta 0.9.0-beta.112

## Rodada agendada (15 min) — auditoria profunda (banco/sessões)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe112.py` sobre a Beta 111) e provados em
`tests/test_beta112_audit.py`. Itens 210, 213, 214, 215, 217, 218,
219 e 220 da lista `MELHORIAS_300.md` fechados (147 feitos / 153
abertos); MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem item
novo nesta leva.

- Sessões: login não apaga mais os expirados de todo mundo nem poda
  linha a linha (expirados do próprio usuário + um DELETE de poda,
  teto de 12 mantido); predecessor de rotação é marcado
  (`rotated_at`) e o logout apaga só ele — token normal vencendo em
  até 60 s não cai mais; se a emissão do remember-token falhar, a
  sessão anterior fica intacta (antes ia logada sem token).
- Banco: curas legadas de calibração viraram migração única
  (`schema_migrations`); índice único pulado por duplicado legado
  (google_sub, nick, código de convite) avisa no log do boot.
- PostgreSQL: tradutor não reescreve dentro de literal nem
  comentário; tabela serial nova invalida o cache de tradução
  (INSERT ganha `RETURNING id`); pool nunca devolve conexão sem
  checar (antes a 4ª voltava sem checagem).
- Nomes honestos: `has_uci_format` (só formato) e `has_valid_fen`
  (formato+validade), com os nomes antigos como apelidos.

# Capybara Chess Beta 0.9.0-beta.111

## Rodada agendada (15 min) — auditoria profunda (motor/análise/segurança)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe111.py` sobre a Beta 110) e provados em
`tests/test_beta111_audit.py`. Itens 177, 178, 183, 184, 185, 186,
187, 189, 197, 198, 199, 200, 203, 204, 205, 206, 209 e 212 da lista
`MELHORIAS_300.md` fechados (139 feitos / 161 abertos);
MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem item novo nesta
leva.

- Pool do Stockfish: motor reutilizado que falha ao reconfigurar é
  descartado e substituído (antes era entregue morto ou com força
  limitada presa); timeout pedido vale no reuso; falha ao limitar
  memória não vira motor saudável; lance aleatório de emergência
  sempre com log; perfil do bot sem campos mortos de força.
- Análise: refinamento não reserva tempo para posição terminal,
  partida de 1 lance não gasta orçamento de 8 s, posição repetida
  recebe a avaliação refinada em todas as ocorrências e falhas de
  retry/refinamento vão ao log.
- Livro de aberturas: linha gigante do banco é pulada sem descartar
  o banco inteiro e a posição inicial conta como teoria.
- Segurança: rate limiter em relógio monotônico com deque e evicção
  que poupa chave recente; username recusa só-pontuação, pontuação
  nas pontas/empilhada e homóglifo de outro alfabeto misturado;
  poda de sessões mantém 12 de verdade; ADM_PROMO_CODE colidindo
  com código público grita no log; brasão sem campo icon morto.

# Capybara Chess Beta 0.9.0-beta.110

## Rodada agendada (15 min) — auditoria profunda (auth/sessão)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe110.py` sobre a Beta 109) e provados em
`tests/test_beta110_audit.py`. Itens 151, 155, 156, 158, 161, 164, 165,
167 e 168 da lista `MELHORIAS_300.md` fechados (121 feitos / 179
abertos); MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem item novo
nesta leva.

- Login/cadastro não restauram mais a sessão pelo remember-token: senha
  errada devolvia 401 já autenticado e rotacionava o token.
- Handlers de erro com uma lista só de prefixos de API (405 em
  /missions, /account etc. vinha HTML); request_id do 500 agora vai ao
  log, com o path sanitizado.
- `/auth/me`: inventory como lista de textos (era string JSON p/ o
  cliente parsear) e selos com os 100 mais recentes + total/truncamento
  explícitos (o corte silencioso escondia o selo mais novo).
- Senha legada em texto puro consegue trocar (403 mesmo com a senha
  certa) e grava hash; username/google_sub gravados em BLOB não barram
  mais login, vínculo Google nem detecção de país.
- auth_me sem conta revoga o token e apaga o cookie persistente;
  encerrar sessão (logout/troca/sair-de-todos) num helper só; SELECT do
  login enxuto com rowcount conferido; entrada morta `user.match_result`
  fora do OWNER_FIELDS, com teste de cobertura das duas listas.

## Beta 0.9.0-beta.109

## Rodada agendada (15 min) — auditoria profunda (usuário/auth)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe109.py`, 10 casos sobre a Beta 108) e provados em
`tests/test_beta109_audit.py`. Itens 120, 124, 125, 130, 132, 134, 135,
139 e 142 da lista `MELHORIAS_300.md` fechados (112 feitos / 188
abertos); item 121 parcial (estrutura completa do avatar; decodificação
total pendente); MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem
item novo nesta leva.

- Avatar: strip do WebP limpa as flags ICC/EXIF/XMP do VP8X, remove o
  chunk ICCP e chunk truncado invalida a imagem (antes descartava em
  silêncio); PNG sem IDAT e JPEG sem scan são recusados (estrutura
  completa com CRC, não só cabeçalho).
- Purge de referências de clube remove só a menção inteira do username
  (apagar "ana" mutilava "anabela" em notas, watchlist e feed).
- `ensure_classic_profile` não cria perfil/missões/bots para username
  inexistente (eram 2.133 linhas fantasma).
- Bio recusa caracteres zero-width, igual ao nome de exibição.
- Saldo de moedas da resposta relido do banco em compra, promo, troca
  de nome e resgate de missão (antes calculado da leitura inicial);
  promo `unlock_all` agora conta no `promo_count`.
- Falha ao ler temas de Estudos/gambitos registra no log e tenta de
  novo na próxima chamada (antes cacheava {} para sempre).
- Nota de missão conquistada pelo `event_key` da definição (sem faixa
  mágica de ids) e `awarded_at` em BLOB decodificado.
- Matchmake Bermuda exclui o bot anterior mesmo com `bot_number` em
  BLOB/texto no banco.

# Capybara Chess Beta 0.9.0-beta.108

## Rodada agendada (15 min) — auditoria profunda (clubes)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe108.py`, 14 casos sobre a Beta 107) e provados em
`tests/test_beta108_audit.py`. Itens 103, 104, 106, 107, 108, 110,
111, 112 e 114 da lista `MELHORIAS_300.md` fechados (103 feitos /
197 abertos); MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem
item novo (nenhum item dela cobre esta leva). O item 104 já estava
corrigido desde a Beta 100 e foi fechado com a evidência do teste.

Feed e comparações em BLOB (itens 103, 106, 107):
- `_club_event` gravava `str(detail)`: nome de clube em BLOB virava
  `b'Clube X'` no feed para sempre. Agora decodifica actor/kind/detail.
- Settings comparava privacidade/destaque crus: colíder reenviando a
  privacidade atual (BLOB no banco) levava 403 de "só líder/vice", e
  destaque obsoleto em BLOB quebrava o salvar com 400.
- Autor com `sender` em BLOB não apagava a própria mensagem (403).

Tetos e expiração das utilidades (itens 108, 110, 111, 112):
- Convites: teto de 50 pendentes por clube, expiração dos velhos do
  clube todo ao convidar e lista do jogador com 50 (era 20 e escondia
  convites antigos ainda válidos).
- Enquetes: opções repetidas (caixa/espaço) recusadas, teto de 5
  abertas por clube e expiração em 30 dias — voto recusado, status
  fecha no banco e o payload mostra `closed`.
- Eventos: teto de 20 futuros por clube, data no máximo ~1 ano à
  frente (ano 9999 era aceito) e lista de confirmados do payload
  cortada em 100 nomes com `going_count` (o cliente usa a contagem).
- Torneios: vencido vira `finished` de verdade (detalhe e criação,
  UPDATE guardado) e teto de 3 ativos por clube.

Guerra bloqueada por data corrompida (item 114):
- Pendente com `created_at` ilegível nunca expirava e os dois clubes
  ficavam bloqueados para sempre (toda declaração nova: 409). Data
  ilegível ou futura além da tolerância expira; ativa com `ends_at`
  ilegível encerra com o placar contado (regra de recompensa igual).

Conferência 5x:
- (1) diff linha a linha contra o ZIP da Beta 107 — só social.py,
  template (going_count), versão e testes; regra CSS do Gabriel
  preservada. (2) borda/corrompidos — BLOB/texto/data futura nos
  pontos acima reproduzidos antes/depois no teste novo. (3)
  corrida/transação — tetos contados dentro do BEGIN IMMEDIATE das
  rotas; transições de status com UPDATE guardado e rowcount. (4)
  permissões/segurança — nenhuma rota nova; colíder segue sem mudar
  privacidade e membro sem apagar mensagem alheia (controles no
  teste). (5) regressão — suíte completa + Node + IDs + servidor
  local (ver log da rodada).

# Capybara Chess Beta 0.9.0-beta.107

## Rodada agendada (15 min) — auditoria profunda (frontend/payload)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe105_front.py`, 6 casos, frente frontend deixada em fila
pela Beta 105) e provados em `tests/test_beta107_audit.py`. Itens 58,
59, 63, 64, 65 e 81 da lista `MELHORIAS_300.md` fechados (94 feitos /
206 abertos); MELHORIAS_500 inalterada (41/459); SEGURANCA.md sem
item novo (nenhum item dela cobre esta leva).

Poll de 800 ms sem histórico repetido (item 58):
- O `/state` devolvia o histórico inteiro a cada poll — 91% do
  payload numa partida de 80 lances (3.900 bytes). Agora aceita
  `?history_len=N`: se o cliente já tem esse tamanho, devolve
  histórico vazio + `history_unchanged` (867 bytes no mesmo caso) e
  o cliente mantém o histórico local. Lance novo, volta-lance ou
  restauração mudam o tamanho e o integral volta. Os polls PvP (800
  ms) e espectador (900 ms) mandam o tamanho e mesclam a resposta;
  `player_has_moved` e as demais contas seguem do histórico
  completo no servidor. A parte "refaz ratings/amizade/tabuleiro"
  do item segue como está — sem cache seguro identificado nesta
  rodada.

Lock de análise com prazo (item 59):
- `_acquire_analysis_lock` esperava para sempre: N pedidos da mesma
  partida enfileiravam e o gunicorn matava a requisição aos 60 s sem
  resposta. Agora espera no máximo 50 s (o orçamento total da
  análise é 42 s, então quem esperou quase sempre reaproveita o
  cache ao entrar); sem vaga, o endpoint responde 503 "já está em
  andamento, tente de novo", e a referência contada é desfeita no
  timeout para o registro não ficar preso.

Busca sem acento (itens 63 e 64):
- `search_users` reimplementava o escape de LIKE inline; agora usa
  o helper único `_like_escape` (curinga literal não vira curinga).
- O LIKE do SQLite não dobra acentos: buscar 'joao' não achava
  'JOÃO Costa'. Segunda passada sem acento — dobra NFKD + filtro
  em Python sobre até 300 candidatos pela primeira letra (com
  variantes acentuadas) — completa até 10 sem repetir e sem trazer
  a tabela inteira. 'joao', 'joão', 'JOAO', 'angela' e 'Ângela'
  acham os nomes certos nos dois sentidos.

Vencedor ausente não é derrota (item 65):
- Partida encerrada com `winner` NULL virava 'aborted' no histórico
  e derrota nas estatísticas. Agora é 'unknown' — novo campo
  `stats.unknown` (derrotas = jogadas − vitórias − empates −
  desconhecidas) e rótulo 'Sem resultado' nos 7 idiomas; a derrota
  real (adversário venceu por desistência) segue derrota.

Payload do clube cortado (item 81):
- O extra do clube carregava TODOS os membros (até 5.000 com
  upgrade pago), anulando o LIMIT 500 do detalhe. `members_stats`
  agora é cortado em 500, com `members_total` real e
  `members_truncated`; os agregados (recordes, rankings, totais)
  continuam calculados sobre todos os membros — provado com um
  clube de 505 membros cujo último (fora do corte) lidera os
  check-ins.

Conferência 5x: (1) diff linha a linha vs ZIP Beta 106 — só os pontos
acima, versão e testes; a passada conferiu que nenhum outro arquivo
mudou. (2) borda/corrompidos — history_len ausente/divergente/
negativo/inválido devolve integral; display_name em BLOB não derruba
a dobra de acentos; winner NULL/vazio/inválido vira unknown; clube
de 505 membros com agregados intactos. (3) corrida/transação — o
timeout do lock limpa a referência e o registro some ao liberar o
último titular; a segunda passada da busca e o corte de membros são
só leitura; nenhuma escrita nova sem guarda. (4) permissões/
segurança — nenhuma rota nova; a busca segue sem devolver o próprio
usuário; o corte de membros só reduz dado enviado. (5) regressão —
suíte completa verde (84 arquivos py + 3 Node), `node --check`
externos+inline, 465 IDs sem duplicar, servidor local /health
beta.107 e home 200, ZIP conferido em cópia limpa (teste beta107
extraído verde).

## Rodada agendada (15 min) — auditoria profunda (social/clubes)

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
`/tmp/probe105_social.py`, 8 casos, frente social deixada em fila
pela Beta 105) e provados em `tests/test_beta106_audit.py`. Itens 69,
70, 76, 80, 82, 84, 85, 87 e 105 da lista `MELHORIAS_300.md`
fechados (88 feitos / 212 abertos); MELHORIAS_500 inalterada
(41/459); SEGURANCA.md sem item novo (nenhum item dela cobre esta
leva). A frente frontend (itens 58, 59, 63, 64, 65, 81, reproduzidos
na Beta 105) fica na fila da próxima rodada.

Expiração global (item 69):
- A varredura de expirados do `/notifications` filtrava pelo usuário
  atual — presente/rematch vencido de outro jogador só expirava
  quando ele mesmo abria as notificações, e o estorno ficava travado.
  Agora a varredura é global (o throttle de 60 s por processo segue)
  e o estorno continua guardado por rowcount (Beta 59): a segunda
  consulta não estorna de novo.

Duplicata de presente (item 70):
- Aceitar o presente de um remetente deixava o mesmo item pendente de
  outro remetente e as moedas dele travadas até 7 dias (ou até ele
  responder e levar 409). Novo helper `_refund_duplicate_gifts`: ao
  aceitar — e também no ramo "já possui o item" (409) — as demais
  duplicatas pendentes do mesmo item são devolvidas na hora, com a
  reivindicação confirmada por rowcount antes de cada estorno.

Brasão com BLOB (item 76):
- `badge_id` em BLOB (`b'2'`) não casava a chave int do `CLAN_BADGES`:
  lista e detalhe devolviam `badge_id` 2 com nome/ícone do brasão 1.
  A busca agora usa o id saneado (`_safe_int`), nos dois lugares.

Senha de clube (item 80):
- Voltar a `private_password` sem senha nova reativava o hash antigo
  em silêncio — quem conhecia a senha anterior voltava a entrar.
  Trocar a privacidade PARA senha agora exige senha nova (4–128);
  reenviar a privacidade atual, como o cliente faz, segue sem senha
  (nada muda) e continua exigindo líder/vice como antes.

Totais do clube (item 82):
- Visitante via check-ins zerados no `weekly_report` e na missão de
  check-ins, sendo total do clube. O total agora soma o valor real do
  banco; os valores por membro seguem zerados para visitante (Beta 72:
  dado interno) — só o total mudou de fonte.

Saída/expulsão (item 84):
- Sair ou ser expulso não cancelava desafios, convites e pedidos
  abertos — o desafio do ex-membro seguia aceitável (só era cancelado
  preguiçosamente no aceite, com 409) e o convite dele seguia válido.
  Novo helper `_club_cancel_member_open_items`, chamado no leave e no
  kick, dentro da transação: desafios abertos viram `cancelled`,
  convites (enviados e recebidos) e pedidos pendentes também.

Modo do desafio (item 85):
- Desafio de clube aceitava modo incompatível com o ritmo (`bullet
  1800,0` criava partida ranqueada de 30 minutos rotulada bullet).
  Novo `_club_challenge_mode_ok`: criação e aceite exigem modo igual
  à categoria do ritmo (`categorize_time_control`, com acréscimo);
  `classic` segue a regra Bermuda dos `CLASSIC_MODES` (o aceite já
  recusava ritmo fora dela). Os três pares que o cliente envia
  (bullet 60,0; blitz 180,2; rapid 600,0) passam na regra.

Saída sem ser membro e líder BLOB (itens 87 e 105):
- Não-membro recebia "Você saiu do clube." com 200 — agora 404, sem
  tocar o `member_count`. Líder com `leader` em BLOB caía no ramo
  comum (saía sem sucessão, sem transferir o cargo); a comparação
  agora é decodificada (`_as_text`) e o sucessor assume (vice,
  colíder, mais antigo). `is_leader` também decodificado na lista e
  no detalhe (item 105).

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 105 —
só os pontos acima, versão e testes; a passada confirmou que nenhum
outro arquivo mudou e que os pinos de versão dos testes antigos foram
todos para beta106 (incluindo `shell-v106` e `0.9.0-beta.106`); (2)
borda/corrompidos — sonda de 8 casos antes (expirados de terceiro,
duplicata travada, BLOB de brasão/líder, hash antigo, totais zerados,
itens órfãos, modo divergente, saída de não-membro) e depois (tudo
certo) no teste novo; (3) corrida/transação — varredura global sob o
mesmo BEGIN IMMEDIATE com throttle; estornos e cancelamentos guardados
por rowcount/status dentro das transações existentes; checagem de modo
é só leitura antes da escrita; (4) permissões/segurança — nenhuma rota
nova; leave 404 para não-membro; senha nova só para líder/vice (o
403 de cargo vem antes do 400); convite cancelado não reabre entrada;
(5) regressão — suíte completa 84 arquivos py + smoke + 3 Node verdes,
`node --check` externos+inline, 465 IDs sem duplicar, servidor local
/health beta.106 e home 200, ZIP conferido em cópia limpa (teste
beta106 + smoke extraídos).

# Capybara Chess Beta 0.9.0-beta.105

## Rodada agendada (15 min) — auditoria profunda (rating/liquidação)

Todos os bugs abaixo foram reproduzidos antes da correção (sondas
`/tmp/probe105_rating.py`, `/tmp/probe105_social.py` e
`/tmp/probe105_front.py`, 3 frentes em paralelo) e provados em
`tests/test_beta105_audit.py`. Itens 18, 19, 20, 24, 25, 26, 29, 30,
31 e 32 da lista `MELHORIAS_300.md` fechados (79 feitos / 221
abertos); MELHORIAS_500 inalterada (41/459). As frentes social
(8 itens reproduzidos: 69, 70, 76, 80, 82, 84, 85, 87) e frontend
(6 reproduzidos: 58, 59, 63, 64, 65, 81) ficam na fila das próximas
rodadas — esta leva é só rating/liquidação, para não misturar frentes.

Anti-oráculo (item 18):
- A análise de posição recusava partida ranqueada só ANTES do cálculo;
  criada DURANTE a análise (até ~1 s de motor), a partida recebia o
  resultado (200). Agora a mesma recusa é rechecada com conexão nova
  depois do motor responder — se bloquear, 409 sem entregar nada.
  A checagem virou o helper `_analysis_blocked` (pré e pós-cálculo),
  sem mudar o comportamento do controle (sem partida ativa, 200).

Liquidação sem sumiço (itens 19 e 26):
- O loop otimista das liquidações esgotava as 10 tentativas em
  silêncio (linha apagada entre snapshot e UPDATE) e o fim da partida
  voltava com `rating_change=0` como sucesso. Agora o esgotamento sem
  registro e com a conta/perfil ainda viva vira aviso no log
  (`capybara_rating`) — conta apagada no meio não é erro.
- Os claims de liquidação eram consumidos ANTES de validar
  rated/classic_mode: amistosa sem modo queimava o claim e, se o jogo
  virasse ranqueado depois, a liquidação se perdia para sempre. Agora
  o claim só é consumido quando há de fato algo a liquidar (PvP,
  calibração 1 e Bermuda); o mesmo vale para as missões de bot, cujo
  claim era queimado por partida bot-vs-bot corrompida.

503 com empate real (item 20):
- O 503 de motor ocupado hardcodava `draw_claimable=False` — com tripla
  repetição já no tabuleiro gravado, o cliente recebia "não
  reivindicável" no exato momento em que o empate existia. Agora
  calcula o empate real do tabuleiro (mesma conta do retorno normal).

Rating de bot com faixa (item 24):
- O rating de bot do banco (classic_bots/games.bot_rating) nunca
  passava por faixa: 10^9 corrompido entrava na partida, na exibição,
  nas missões `wins_2000` e na liquidação Bermuda do bot. Novo
  `clamp_bot_rating` (200–3000, mesma faixa do cliente) no create, na
  liquidação do bot (que cura o valor podre no banco), nas missões e
  na exibição; a 1ª calibração também usa o valor com clamp.

Missões de convidado (item 25):
- Convidado que desistia de partida contra bot ganhava as 101 linhas
  de missão (só `Bot:` era excluído). Agora o jogador é validado
  antes do claim (conta real, não bot nem convidado) e
  `update_missions_progress` também recusa convidado/bot em defesa.

Validação das liquidações (item 29):
- Partida contra si mesmo colapsava o dict de ratings (1 registro,
  delta +100) e winner fora da whitelist virava derrota dos dois.
  Cada `settle_*` agora rejeita `white==black` e winner fora de
  `white/black/draw` na entrada, sem gravar nada.

Perfis Bermuda (itens 30 e 31):
- `ensure_bermuda_profiles` criava 3 perfis para conta inexistente;
  sem conta, não cria nada. `calibrated` em texto ('yes') semeava o
  perfil com 400 mesmo com a conta em 2000 — texto de confirmação
  também vale como calibrado.
- `describe_ratings` inventava 400 fictício sem perfil (com
  `calibrating=False`). Sem perfil: `my_rating` None (o cliente cai
  para o rating da conta, como já fazia) e `calibrating=True`.

Resumo de rating (item 32):
- `get_rating_summary` não tinha ORDER BY (com online+bermuda, a linha
  variava), devolvia o delta gravado mesmo divergente e kind/mode/phase
  em BLOB derrubavam o `json.dumps`. Agora `ORDER BY created_at DESC,
  kind`, delta recalculado (new-old) e campos decodificados.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 104 —
só os pontos acima, versão e testes; a passada pegou o check
estrutural do SW que esperava `shell-v104` em 39 arquivos (atualizado
para v105) e nada mais; (2) borda/corrompidos — BLOB/texto/NULL/10^9/
convidado/bot-vs-bot reproduzidos antes/depois no teste novo
(duas falhas iniciais eram do próprio teste: FEN com fullmove errado
e `test_request_context` no app embrulhado — corrigidas, sem tocar no
app); (3) corrida/transação — claims seguem na mesma transação dos
settle, só depois da validação; recheck anti-oráculo é só leitura;
nenhuma escrita nova sem guarda; (4) permissões/segurança — nenhuma
rota nova; recheck fecha o oráculo, convidado sem missões, clamp
fecha o rating do banco; (5) regressão — suíte completa 83 arquivos
py + smoke + 3 Node verdes após os ajustes, `node --check` ok, 465
IDs sem duplicar, servidor local /health beta.105 e home 200, ZIP
conferido em cópia limpa (teste beta105 + smoke extraídos).

# Capybara Chess Beta 0.9.0-beta.104

## Rodada agendada (15 min) — auditoria profunda

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
HTTP/banco com 25 partidas legadas, relógio bool/zero, motor
substituído) e provados em `tests/test_beta104_audit.py`. Itens 12,
14, 16, 17, 22, 23, 27 e 28 da lista `MELHORIAS_300.md` fechados
(69 feitos / 231 abertos); MELHORIAS_500 inalterada (41/459);
SEGURANCA.md ganhou os itens 12-13.

Fila ranqueada (item 12):
- Entrar no online encerrava no máximo 20 partidas anteriores
  (`LIMIT 20` sem ORDER BY): com 25 legadas, 5 seguiam vivas e o
  jogador enfileirava com jogo ativo. Agora processa em lotes das
  mais antigas primeiro até não restar nenhuma (teto de 10 lotes =
  200 partidas por entrada, contra varredura sem fim).

Join/dica (itens 14 e 17):
- Join em partida contra bot ativa devolvia `spectator` a convidado
  e terceiros, mas o `/state` exige amizade e recusava a tela logo
  em seguida. Join de bot ativa agora é só para os dois jogadores e
  o criador (403 aos demais); amigo continua assistindo pelo
  `/state`, que já autoriza.
- A dica do treino aceitava o `rating` do corpo (o cliente mandava
  3000 e o motor jogava nessa força numa partida contra bot de 500)
  e entregava o lance mesmo se a posição tivesse mudado durante o
  cálculo. Agora a força vem do `bot_rating` gravado (saneado, na
  faixa 200-3000) e a marcação de partida assistida exige o mesmo
  FEN do início — mudou, a dica é recusada (400).

Revanche/restore/abort (itens 16, 22 e 23):
- A revanche descartava o `classic_mode`: revanche de partida
  Bermuda nascia amistosa, sem liquidação no modo. Agora preserva
  o modo da partida original (o `rated` segue 0 — revanche online
  continua casual, sem farm de rating).
- O restore aceitava relógio `bool` (True virava 1.0) e zero em
  partida cronometrada, e um piso de 5 s ressuscitava quem já tinha
  bandeira caída. Bool, não-finito ou <= 0 com relógio é 400; o
  valor válido é preservado como veio, sem piso.
- O convidado criava partida contra bot mas não abortava a própria
  (o guarda global de sessão e a rota exigiam conta): abortar a
  própria partida de bot agora vale com a identidade do cookie
  assinado. E cancelar um desafio `waiting` não consome mais a
  cota diária de 7 abortos (só partida ativa consome, como antes).

Rating (itens 27 e 28):
- `calib_base_rating` gigante corrompido (ex.: 10^15) travava a
  calibração 2: o piso ficava acima do rating e o jogador nunca
  perdia pontos. Base fora da faixa plausível (0, 10000] volta ao
  rating atual.
- `games_played` soma com `COALESCE(games_played, 0) + 1` nos dois
  UPDATEs Bermuda (NULL legado somaria NULL para sempre) e o teto
  da migração clássica alinha com `CALIB2_GAMES` (10, era 5). No
  schema atual a coluna é NOT NULL — o COALESCE cobre banco legado.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 103
— só os pontos acima, versão e testes; a passada pegou dois
comentários `#` dentro de strings SQL (OperationalError
reproduzido nos dois e corrigidos para comentários Python) e a
ordem dos parâmetros do INSERT da revanche (classic_mode por último,
conferida placeholder a placeholder). (2) borda/corrompidos — sonda
de 8 casos reproduzida antes (5 legadas vivas, spectator a convidado,
classic_mode vazio, relógio bool/zero virando 5.0, abort 401 do
convidado e waiting consumindo cota, delta 0 com base gigante, motor
3000 do cliente e lance entregue com FEN mudado) e depois (tudo
certo). (3) corrida/transação — lotes da fila reaproveitam as
guardas existentes por partida; nenhuma escrita nova sem guarda;
a guarda do abort segue sob a trava user-games (teste da Beta 69
verde). (4) permissões/segurança — join de bot fechado a terceiros,
dica sem força do cliente, convidado só aborta a própria partida
(participante conferido como antes); nenhuma rota nova (abort
entrou na lista pública com a autorização dentro da rota).
(5) regressão — suíte completa 83 arquivos py (82 test_* com o novo
+ smoke) banco novo por arquivo: 1ª corrida com falhas só de
literais de versão dos testes antigos (shell-v103) e do cenário
waiting-BLOB da Beta 102, ajustados e reexecutados; 2ª corrida
PASS=83 FAIL vazio; 3 Node verdes; `node --check` externos+inline;
IDs 465 sem duplicar; servidor local /health beta.104 e home 200.

# Capybara Chess Beta 0.9.0-beta.103

## Rodada agendada (15 min) — auditoria profunda

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
com FEN terminal, relógio estourado e turno corrompido) e provados
em `tests/test_beta103_audit.py`. Itens 2, 4, 6, 7, 8 e 21 da lista
`MELHORIAS_300.md` fechados (61 feitos / 239 abertos);
MELHORIAS_500 inalterada (41 feitos / 459 abertos).

Partidas — poll `/state` (800 ms):
- FEN terminal com `status='active'` (mate gravado por escrita
  interrompida ou caminho antigo) nunca liquidava no poll: sem
  relógio, a partida ficava ativa para sempre numa posição
  acabada. Agora o poll liquida a partir do FEN/histórico, com
  UPDATE guardado por status + last_move_time (uma única vez),
  moedas/selo/rating/missões/Bermuda como nos demais fins.
- `display_ratings` era calculado antes do resgate/timeout/
  terminal do mesmo poll: a resposta que encerrava mostrava o
  rating velho (400) com o banco já atualizado. Recalculado
  dentro do poll quando ele liquida.
- Timeout/resgate deixavam `draw_offered_by` e
  `takeback_requested_by` pendurados no payload e no banco.
  Todos os UPDATEs de fim pelo poll (timeout, resgate, terminal),
  o do resign e o de `_settle_expired_clock` agora gravam NULL
  nos dois, e o payload limpa os dois se a partida encerrou.
- `turn` corrompido ('x'/BLOB) pulava as duas guardas de timeout
  do poll e ia cru ao payload. O poll usa `_effective_turn`
  (inválido cai para a vez do FEN), como as rotas de escrita
  desde a Beta 100. Winner/reason das releituras `fresh` do poll
  decodificados (BLOB derrubava o jsonify).

Resign (item 2):
- Desistir não olhava o relógio: com o adversário já estourado no
  seu turno, a desistência entregava a vitória a ele. Agora
  `_settle_expired_clock` liquida a bandeira antes (mesmo caminho
  guardado de draw_offer/claim_draw/takeback).

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta
102 — só os pontos acima, versão e testes; a passada pegou um
comentário no meio da linha do UPDATE de timeout do /state
(comentando o resto da chamada — SyntaxError reproduzido e
corrigido) e o recálculo de ratings fora do bloco `get_db()`
(conexão fechada reproduzida e corrigida para dentro do bloco).
(2) borda/corrompidos — sonda de 5 casos reproduzida antes
(terminal ativa, rating velho, pendentes vivos, turn='x' sem
timeout, resign entregando vitória ao estourado) e depois
(tudo liquidado certo). (3) corrida/transação — liquidação
terminal guardada por CAST(status)='active' + last_move_time com
rowcount antes de liquidar; segundo poll estável. (4)
permissões/segurança — nenhuma rota nova; turno efetivo é leitura
pura do FEN gravado. (5) regressão — suíte completa (ver log da
rodada); JS `node --check` externos+inline; IDs 465 sem duplicar.

# Capybara Chess Beta 0.9.0-beta.102

## Rodada agendada (15 min) — auditoria profunda

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
com campos em BLOB/texto corrompido) e provados em
`tests/test_beta102_audit.py`. Item 13 da lista `MELHORIAS_300.md`
fechado (55 feitos / 245 abertos); MELHORIAS_500 inalterada
(41 feitos / 459 abertos).

Partidas — `status` em BLOB nas rotas de escrita:
- `status` gravado em BLOB (b'active') era comparado cru com
  'active'/'waiting' em Python: resign, claim_draw, draw_offer,
  takeback e claim_timeout recusavam partida válida como
  "não está ativa", e o join por link dizia que a partida
  "já terminou". Decodificação com `_as_text` na leitura de todas
  essas rotas (mais fila ranqueada, revanche, replay/análise,
  chat e o payload do /move).
- No resign, a resposta do caminho "já encerrado" devolvia o
  `fresh` cru: com BLOB, o jsonify derrubava com HTTP 500.
  Decodificado; e a guarda do UPDATE passou a
  `CAST(status AS TEXT) = 'active'` (mesmo CAST na guarda do
  join por link), para a partida em BLOB liquidar de verdade,
  uma única vez.
- claim_timeout comparava `white_user`/`black_user` crus:
  participante em BLOB era recusado (403 indevido). Decodificado,
  como já estava no join, /move e /state.

Join por link (MELHORIAS_300 #13):
- Os perfis Bermuda eram criados antes de validar status e
  participante — join recusado (ativa, terminada, 409) criava
  perfis à toa. A criação subiu para depois das validações
  (o criador já é garantido na criação da partida).

Clubes/torneio:
- Status da guerra de clubes e `winner` do torneio crus: empate
  em BLOB virava vitória das pretas no placar de pontos, e a
  resposta da guerra devolvia o vencedor errado com status em
  BLOB. Decodificado nos três pontos.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta
101 — só os pontos acima, versão e testes; a passada pegou um
comentário `#` dentro da string SQL do resign (quebraria o
SQLite; reproduzido e corrigido para comentário Python) e o
check estrutural antigo da Beta 57 atualizado para o CAST.
(2) borda/corrompidos — sonda de 8 casos reproduzida antes
(8 recusas/500) e depois (resign liquida resigned/black,
claim_draw/takeback chegam na regra, claim_timeout 200,
join 200, move 200; draw_offer sem 500). (3) corrida/transação
— nenhuma escrita nova; CAST preserva rowcount das guardas;
decodificação é leitura pura dentro das transações existentes.
(4) permissões/segurança — nenhuma rota nova; participante
decodificado continua exigindo o dono da partida.
(5) regressão — suíte completa 81 arquivos py (80 test_* com o
novo + smoke) banco novo por arquivo: 1ª corrida 80 pass + 1
falha estrutural da Beta 57 (guarda antiga, atualizada para o
CAST) e reexecutada verde; 3 Node verdes; `node --check`
externos+inline; IDs 465 sem duplicar; servidor local
/health beta.102 e home 200.

## Rodada agendada (15 min) — auditoria profunda

Todos os bugs abaixo foram reproduzidos antes da correção (sonda
com campos em BLOB/texto corrompido) e provados em
`tests/test_beta101_audit.py`. Itens 5 e 15 da lista
`MELHORIAS_300.md` fechados (54 feitos / 246 abertos).

Rating:
- `calibrated` em BLOB (b'0') ou texto era truthy em Python: a 1ª
  calibração era pulada para sempre e a semente Bermuda nascia com
  o rating cheio. `_safe_int` nos três pontos de `core/rating.py`.

Perfil, missões e PGN:
- Histórico/estatísticas do perfil com `white_user`/`winner` em
  BLOB: partida sumia (WHERE cru) ou invertia lado e resultado.
  CAST no SQL + comparações decodificadas.
- Nota de missão mostrava `b'alice'` e invertia vitória/derrota.
- PGN: vencedor em BLOB virava `*` e o TimeControl saía
  `b'180'+2`.

Guerra de clubes:
- Partida com textos em BLOB não pontuava no sync (JOIN/IN crus);
  empate em BLOB virava vitória das pretas no placar de pontos.
  CAST nos JOINs e decodificação na leitura/gravação.

Partidas (itens 5 e 15 da MELHORIAS_300):
- `_settle_expired_clock` liquidava com nomes crus: rating/moedas
  do timeout sumiam em silêncio com BLOB; `fresh` em BLOB derrubava
  o jsonify. Participante decodificado também em claim_draw,
  draw_offer, takeback e resign.
- Resposta de revanche com par NULL/BLOB levantava TypeError no
  `sorted` (HTTP 500).

Frontend:
- Toast "PGN copiado!" fixo em português; agora localizado (chave
  já existia) e a forma curta ganhou tradução em espanhol.

Conferência 5x: (1) diff linha a linha — só os pontos acima, versão
e testes; pegou a query de estatísticas do perfil ainda crua e um
teste com partida amistosa (sem liquidação de rating), corrigidos.
(2) borda/corrompidos — cada caso reproduzido antes/depois.
(3) corrida/transação — nenhuma escrita nova; CAST preserva as
guardas existentes; decodificação é leitura pura. (4)
permissões/segurança — nenhuma rota nova; participante decodificado
não abre acesso (continua exigindo dono da partida). (5) regressão
— suíte completa + teste novo (detalhes no log da rodada).

# Capybara Chess Beta 0.9.0-beta.100

## Retomada da revisão contínua (a cada 15 min) — auditoria profunda

Gabriel retomou a revisão em 2026-12-11 sobre a Beta 99 corrigida
por ele (ZIP `Capybara_Chess_Beta_99_corrigido_0_ui9h.zip`, cuja
regra CSS do toast foi preservada) e removeu o teto de betas: esta
é a Beta 100. Três auditorias em paralelo (partidas/rating,
social/auth/PostgreSQL, frontend) + suíte completa antes das
mudanças (77 arquivos Python + 3 Node verdes). Todos os bugs
abaixo foram reproduzidos antes da correção.

Partidas (turno/clássico crus nas rotas de escrita):
- `/move` com `turn` corrompido: texto inválido ('x') pulava as duas
  guardas de turno e o lado errado jogava (200); BLOB dava 500 no
  json.dumps do histórico a cada lance. Novo `_effective_turn`:
  turno válido fica, inválido cai para a vez do FEN, FEN podre é 409.
- `/claim_timeout` liquidava a bandeira do lado errado (vitória com
  o relógio cheio e a vez no tabuleiro) ou perdia a bandeira real.
- `/claim_draw` deixava o lado errado reivindicar (BLOB virava
  "vez das pretas").
- `classic_mode` em BLOB perdia a liquidação Bermuda em silêncio
  (delta 0); rotas e `core/rating.py` agora decodificam.

Social/auth/PostgreSQL:
- Tradutor PG: `ORDER BY ... COLLATE NOCASE` vazava cru — o
  `/friends` inteiro viraria 500 assim que a DATABASE_URL for
  configurada. Resíduo de COLLATE vira LOWER().
- Tradutor PG: `julianday(col)` com texto corrompido explodia no
  cast `::timestamp` (500 permanente; a cura IS NULL nunca rodava).
  Cast seguro com CASE/regex, espelhando o NULL do SQLite.
- `theme` em BLOB derrubava o sync de Estudos (startswith em bytes).
- Standings de torneio com username em BLOB: 500 no detalhe do
  clube para todos os visitantes.
- Cargo em BLOB: líder não via pedidos de entrada e `my_role` cru
  estourava 500 ao abrir o clube. Cargo saneado via `_club_role`.
- Apagar mensagem de clube ignorava a hierarquia: colíder apagava
  mensagem do líder. Agora exige cargo estritamente maior (como
  mute/kick), salvo o próprio autor.
- Cadastro: a varredura casefold + INSERT rodava sem serialização;
  gêmeas acentuadas simultâneas (José99/JOSÉ99) coexistiam. Agora
  sob BEGIN IMMEDIATE (advisory lock no PostgreSQL).

Frontend:
- Bloco em espanhol duplicado dentro de `featurePhrases.en`
  sobrescrevia 55 traduções em inglês (inglês via espanhol na tela)
  e as mesmas 55 faltavam em hindi. Bloco removido do inglês
  (originais preservados) e traduzido para hindi. Os 6 idiomas
  voltam a ter exatamente as mesmas chaves, sem duplicar.
- Frases de copiar PGN (4) e nota da fila ranqueada sem tradução em
  nenhum idioma: adicionadas nos 7 idiomas.
- `navigator.clipboard` sem guarda lançava TypeError síncrono
  (contexto não-seguro/Safari antigo) sem fallback: copiar PGN,
  link de desafio e e-mail de suporte agora caem no fallback.
- Resumo compartilhável (beta.js) com textos fixos em português:
  prompt/toast no idioma escolhido.
- Travas de duplo envio que faltavam: criar clube (600 moedas),
  aceitar/recusar presente, revanche, pedido de amizade, enviar
  pedido, entrar no clube, responder pedido de entrada, aceitar
  desafio de clube e responder convite.
- Busca de usuários com botões "Adicionar"/"Desafiar" e estado
  vazio fixos em português: traduzidos.

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 99 —
só os pontos acima, versão e testes; a passada pegou um comentário
comendo o restante da linha em 2 pontos JS e um `<!--` fora do
template, corrigidos e reconferidos com node --check. (2)
Borda/corrompidos — turn/classic/theme/username/cargo em
BLOB/texto reproduzidos por HTTP antes/depois no teste novo.
(3) Corrida/transação — _effective_turn é leitura pura a partir do
FEN gravado (sem escrita nova); cadastro serializado mantém o
409 de gêmea; travas do frontend liberam no finally. (4)
Permissões/segurança — hierarquia ao apagar mensagem fecha
escalada de cargo; nenhuma rota nova; parâmetros ligados.
(5) Regressão — suíte completa abaixo.

Testes: novo `tests/test_beta100_audit.py` (reproduz cada bug
antes/depois). Sem push/deploy automático: aguardando
push/deploy/teste de Gabriel (DATABASE_URL PostgreSQL no Render,
código ADM e aparelho real seguem pendentes dele).

# Capybara Chess Beta 0.9.0-beta.99

## Revisão geral final (meta das 99 betas)

Rodada final pedida por Gabriel (revisão geral + tudo que ele pediu
ao longo do projeto). Backend e frontend reauditados; bugs
confirmados corrigidos e itens de maior valor das listas
MELHORIAS_300/MELHORIAS_500/SEGURANCA fechados com evidência.

Backend/segurança:
- Senha comum/vazada recusada no cadastro e na troca (blocklist
  pt/en, inclusive com dígitos finais: "Flamengo1!", "senha1234"
  caem). Login não roda a política: conta antiga não é trancada
  (MELHORIAS_500 #2).
- Hash de senha pinado em scrypt em todos os pontos
  (`PASSWORD_HASH_METHOD` único: cadastro, migração, troca, senha
  de clube, conta Google, migração legada no boot) (500 #3).
- Headers reforçados: CSP com manifest-src/frame-src e
  upgrade-insecure-requests em HTTPS (500 #48 parcial, falta
  report-to); Permissions-Policy ampliada (500 #49);
  Cross-Origin-Resource-Policy same-origin e
  X-Permitted-Cross-Domain-Policies none (500 #50 parcial; COEP
  não entrou porque quebraria os CDNs sem CORP).
- Cache de estático versionado de verdade: /static/ com ?v= recebe
  public, max-age=604800, immutable (antes o setdefault nunca
  vencia o header do Flask e o immutable não era aplicado); sem
  ?v=, max-age=3600; fora de /static/, no-store sem sobrescrever
  cache que a rota definiu (500 #52).
- Avatar JPEG: segmento malformado/lixo fora de segmento e EXIF
  depois do EOI não vazam mais GPS/metadados — a saída trunca
  fechando no EOI (PNG/WebP já truncavam).
- Campos de busca restantes migrados de str(data.get(...)) para o
  text_field único (social/game/user); zero str(data.get( nos
  blueprints.

Frontend/tradução:
- Banner de fim de partida no idioma escolhido (motivo, Vitória!/
  Empate!/Derrota. e missões concluídas), inclusive espectador e
  subtítulo da revisão. 21 frases que faltavam nos dicionários
  traduzidas nos 6 idiomas restantes; "Copie abaixo:" genérico
  para FEN/nick (antes dizia "Copie o PGN abaixo:").
- Pós-jogo no celular limitado a 46dvh com rolagem interna (antes
  cobria ~358px sem teto).
- Rascunho de chat não é apagado ao restaurar texto de envio que
  falhou (só restaura se o campo estiver vazio).
- Convite de clube com safeId nos botões; joinRankedQueue com
  trava contra duplo clique (500 #488); setupActiveGame confere a
  sequência no rAF (300 #242); decodeURIComponent protegido com
  safeDecode nos pontos de nome/gameId (500 #435).

Listas: MELHORIAS_300 52 feitos/248 abertos; MELHORIAS_500 41
feitos/459 abertos. Os 707 abertos são roteiro de manutenção
futura, não obrigação da meta; nenhum número inflado.

Auditorias de backend (entregues após a primeira leva, incorporadas
antes do ZIP final): visitante sem sessão não é participante de
desafio waiting com lado NULL; convidado reivindica empate
(claim_draw público); livro de aberturas ausente/corrompido cai no
fallback sem TypeError; google_sub vazio não é vínculo; análise
bloqueada não marca mais assisted; dica do treino não é oráculo de
posição de partida valiosa ativa; surrogate sem 500 em chat da
partida, presente, enquete e evento; presença futura não é online
(perfil e clube); cargo de clube corrompido fail-closed (vice não
expulsa líder com role BLOB) e membro com cargo podre não reentra
com 500; missão com claimed NULL resgatável; simulação clássica
com last_simulation NULL cura; contas gêmeas com caixa acentuada
recusadas (casefold+NFC) e display_name idem + zero-width barrado;
is_admin=1.9 não é admin; claim_timeout PvP devolve earned_coins
(300#9, 500#184); ranking respeita show_seal (500#239); desafio
direto expirado não bloqueia novo (500#245); histórico com
desempate estável (300#66); convidar banido recusado e RSVP em
evento passado recusado (300#108/#111 parciais).

**Conferência 5x:** (1) diff linha a linha — pegou comentário //
no meio da linha comentando o resto do JS nos chats (virou /* */)
e trava da fila presa em retorno antecipado (só liga quando o
POST vai sair); (2) borda/corrompidos — blocklist sem variante
com dígito final corrigida, EXIF após lixo/EOI provado removido;
(3) corrida/transação — trava da fila liberada no finally,
restauração de rascunho sem sobrescrever; (4) permissões/
segurança — política de senha só no cadastro/troca, headers sem
quebrar CDN, nenhum dado novo exposto; (5) regressão — suíte
completa 78 arquivos Python (77 test_* + smoke) + 3 Node verdes,
node --check (externos + inline), 465 IDs sem duplicar, servidor
local /health beta.99 e home 200, ZIP verificado em cópia limpa.

Limites honestos: sem validação visual/tátil em aparelho real nem
PostgreSQL real nesta rodada; itens abertos das listas (707) e
lacunas conhecidas (variantes de gambitos sem tradução completa,
CDN sem SRI, progresso de Estudos autodeclarado mitigado) seguem
registrados. Push/deploy e DATABASE_URL dependem de Gabriel.

# Capybara Chess Beta 0.9.0-beta.98

## Textos do cliente exigem string de verdade (sem repr gravada)

Rodada agendada de 10 minutos (foco em bugs profundos primeiro):
varredura de backend (auth, usuário, social/clubes, liquidações,
rate-limit/CSRF), frontend (polls e intervalos) e suíte completa.
Bug reproduzido por HTTP: vários endpoints faziam
`str(data.get(...))` em campos de texto — JSON lista/dict virava a
repr do Python gravada no banco e exibida na tela:

- cadastro/login: senha não-texto podia virar a senha da conta nova
  ("['senha123!']"); username idem. Agora não-texto é '' e cai na
  validação normal (400 no cadastro, 401 no login).
- nome de exibição e bio: lista/dict viravam o texto exibido (e a
  troca de nome seguinte cobrava 100 moedas). Agora 400.
- clubes: nome/descrição/senha ao criar, campos de texto das
  configurações, apelido/título de membro e nome de torneio.
- mensagens: DM entre amigos, chat do clube e chat da guerra com
  conteúdo lista/dict gravavam "['spam']" na conversa. Agora 400.

Tudo com o `text_field` único de `core/sanitize.py` (já existia desde
a Beta 95; estes chamadores ainda usavam `str()`). Campos opcionais
com o cliente atual (bio, apelido) recusam o não-texto em vez de
apagar o valor em silêncio; senha de clube não-texto no join segue
403 "senha incorreta" como antes.

**Conferência 5x:** (1) diff linha a linha dos trechos alterados;
(2) borda/corrompidos — campo ausente, nulo, lista, dict, número e
surrogate seguem os caminhos antigos sem 500; (3) corrida/transação —
pegou escrita parcial nova: título não-texto recusado DEPOIS de
gravar o apelido commitava o apelido; a checagem do tipo do título
subiu para antes de qualquer escrita (teste cobre o caso);
(4) permissões/segurança — respostas 400 genéricas, nada novo exposto;
(5) regressão — suíte completa (banco descartável por arquivo) +
3 Node + `node --check`, servidor local /health beta.98.

# Capybara Chess Beta 0.9.0-beta.97

## Funcoes novas escondidas + listas 300/500 (pedido das 2667 melhorias)

Pedido de Gabriel: 2667 melhorias, funcoes novas sem poluir/travar,
bugs e falhas de logica, conferencia 5x, comentarios e traducao.
Entrega honesta desta leva (nao 2667 de uma vez): 5 funcoes novas +
correcoes abaixo; listas ficam 49/300 e 30/500 feitos (251+470 abertos
como roteiro das Betas 98-99).

Funcoes novas (textos nos 7 idiomas, codigo comentado):
1. Baixar PGN (.pgn) no pos-jogo. 2. Copiar FEN final no pos-jogo.
3. Copiar meu nick em Configuracoes > Perfil. 4. Atalhos de teclado
(F/H/T/Esc/setas) em Acessibilidade. 5. Restaurar preferencias deste
aparelho (so visual/audio local; nao toca Estudos/idioma/conta).

Correcoes: vitoria curta contra bot nao paga moedas (500#124 de fato);
vagas de clube nao aumentam gratis nas settings (500#278); check-in
sair/voltar nao farma XP (500#297); promo admin sem oraculo e tipo
desconhecido nao consome (500#226 parcial, 300#134 parcial); senha so
simbolos/igual ao nick/atual recusada (500#1, 300#157 parcial);
auth_time futuro e profile/sub Google validados (500#33/62 parcial);
 /auth/config sem tipo de banco (300#159); is_admin=2 nao diz admin
(500#80); presenca futura nao e online (300#62); amigos com ORDER BY
(300#74); teto de 5 desafios diretos pendentes (300#68); senha de
clube ate 128 (500#280); google_error preserva ?join= (300#235);
promo so limpa apos sucesso (300#241 parcial); puzzle do dia nao
apaga o continuar e trocar de peca nos Estudos nao conta erro
(300#280/281); placeholder senha 7+ (500#8); link de desafio com
encodeURIComponent (500#434); cabecalho PGN saneado (500#149); troca
de senha limpa campos e remover foto atualiza a tela (500#480/481);
brilho do tabuleiro sem excecao com storage bloqueado; JSON nao-objeto
no auth sem 500.

**Conferencia 5x:** (1) diff linha a linha — pegou senha igual ao nick
com simbolo e ORDER BY id inexistente em friend_requests, corrigidos;
(2) borda/corrompidos no teste novo (36 checks); (3) corrida/transacao
— tetos contados dentro das transacoes existentes, sem escrita nova
fora de guarda; (4) permissoes/seguranca — itens acima; (5) regressao
suite completa 75 testes + smoke + 3 Node verdes.

# Capybara Chess Beta 0.9.0-beta.96

## Auditoria de seguranca + 500 melhorias listadas

Pedido de Gabriel: mais bugs backend/frontend, +500 melhorias sem fazer
mal feito e auditoria de seguranca completa (hack/pirataria). Entregues
`SEGURANCA.md` (checklist com status/evidencia/risco, incl. o que
anti-pirataria web nao impede) e `MELHORIAS_500.md` (500 itens novos
alem dos 300; 19 implementados nesta leva, 481 [ ] p/ Betas 97-99).
Corrigidos: JSON nao-objeto em 52 rotas social/user; oraculo de analise (marca assisted)
farm moedas/empate instantaneo contra bot (minimo 10
meios-lances, excecao material insuficiente); takeback PvP rated/
Bermuda bloqueado; IDs crus em onclick (safeId/safeNum); avatar com
whitelist JPEG/PNG e auth antes de processar; COOKIE_SECURE/bool de
ambiente fail-closed; DSN remoto forca TLS; promo unlock nao reduz
saldo; follow bool explicito; CSV formula apos espaco; sanitize/engine
bool/underscore/bytes/memoryview/surrogate; NOTICE.md de terceiros.

**Conferencia 5x:** (1) diff linha a linha — pegou parentese do empate
do bot e claim de predecessor remember que nao se confirmou (so
encurta), corrigidos/reconferidos; (2) borda/corrompidos no teste novo;
(3) corrida/transacao — nenhuma escrita nova alem de guardas; (4)
permissoes/seguranca — itens acima; (5) regressao suite completa.

# Capybara Chess Beta 0.9.0-beta.95

## Varredura geral: 300 melhorias listadas, comentários e gambiarras

Pedido de Gabriel: olhar backend+frontend, tirar gambiarras, nível
sênior/manutenção, comentar cada parte, corrigir bugs, 300 melhorias
listadas, sem comprometer o código. Inventário em 5 frentes sobre a
Beta 94 consolidado em `MELHORIAS_300.md`: 300 itens numerados por área
(partidas/rating, social/clubes, user/auth, core/engine, frontend),
42 implementados nesta leva e 258 restantes `[ ]` com motivo (risco/
tamanho) para as próximas betas até a 99.

**Implementado (resumo):** helpers de saneamento únicos em
`core/sanitize.py` (antes copiados em 6 módulos com semânticas
divergentes); cabeçalho de módulo em português em todos os `.py`
principais + mapa de seções do script do cliente + SW; takeback
cancel/decline contra bot não desfaz; corpo JSON não-objeto sem 500;
accept/follow/going só booleanos; privacy inválida 400; senha de clube
settings com strip; mensagens em ordem sem pular lote; ranking com
desempate; retorno de presente e aritmética social com CAST; senha
BLOB/surrogate em reset/delete/troca; strip PNG pós-IEND e JPEG XMP;
equip/item de missão com BLOB; clamp de bot clássico e simulação vazia;
config booleana (1/yes/on) e APP_ENV desconhecido fail-closed;
parse_time_control canônico; identidade de bot tipada; mate K+BB mesma
cor; livro de aberturas não cacheia falha; país zh-Hans/UK; throttle
None; frontend: storage bloqueado, snapshot sem savedAt, ritmo
personalizado, sync de Estudos reenvia após erro HTTP, showSolution
guardado, SW só cacheia a raiz, globais/imports mortos removidos.

**Conferência 5x:** (1) diff linha a linha vs ZIP Beta 94 — a passada
pegou `_MAX_SESSIONS_PER_USER` comido pela remoção dos helpers e um
comentário dentro de chamada SQL quebrando a vírgula, corrigidos e
reconferidos; (2) borda/corrompidos — itens acima reproduzidos no
teste novo; (3) corrida/transação — nenhuma escrita nova, guardas
preservadas (CAST/rowcount); (4) permissões/segurança — accept/follow
estritos, privacy inválida não expõe clube, APP_ENV fail-closed;
(5) regressão — suíte completa verde (ver log), teste novo
`tests/test_beta95_audit.py`.

# Capybara Chess Beta 0.9.0-beta.94

## BLOB nos textos sociais + privacy do clube comparada decodificada

**Social (blueprints/social.py, blueprints/game.py, blueprints/user.py):** a
Beta 93 decodificou os textos da partida, do perfil e da lista de clubes,
mas os payloads sociais ainda tinham campos crus: avatar/display_name/
active_frame/active_banner/selo em BLOB derrubavam /ranking/online e
/friends com HTTP 500 (a tela de amigos/ranking morria em loop); textos do
clube em BLOB (anúncio, slogan, tag, boas-vindas, regras, notas de oficial,
watchlist, accent, fundador, membro em destaque, código de convite),
nickname/title/avatar de membro em BLOB, mensagens do clube com
content/sent_at em BLOB, partidas ao vivo/recentes via dict(r) cru
(updated_at/white_user em BLOB), polls, eventos, torneios, feed de
auditoria, fixada via dict(row) cru, bans e convites de clube via dict(r)
cru derrubavam /clubs/<id>; nome/tag/líder em BLOB derrubavam
/clubs/ranking; notificações (amigo/revanche/presente), mensagens
diretas, lista de desafios diretos, chat da partida e o nome do jogador
no ranking clássico tinham a mesma classe. Tudo passa por _as_text na
fronteira do payload (decodifica BLOB, mantém os fallbacks ''/nome).

**Privacy do clube (blueprints/social.py):** a comparação crua com BLOB
invertia a lógica nos dois sentidos — BLOB 'public' fazia o detalhe
tratar clube público como privado (prévia negada) e o seguir recusar;
pior, BLOB 'private_password' pulava a senha no join (qualquer um entrava
sem senha) e BLOB 'private_approval' entrava direto sem pedido. As 5
comparações (detalhe, join x2, lista has_password, seguir) agora
decodificam antes de comparar. O export CSV de membros escrevia "b'...'"
na célula com BLOB — sai decodificado. A resposta de sucesso do join
(nome do clube/boas-vindas crus) também derrubava com 500 — decodificada.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 93 — só os
pontos acima, versão e testes; a passada achou a resposta do join crua
(corrigida). (2) borda/corrompidos — sonda + teste novo reproduzem cada
campo em BLOB por HTTP antes (500) e depois (200 decodificado); NULL
segue ''/fallback como antes. (3) corrida/transação — nenhuma escrita
mudou: só leituras de payload e comparações dentro das transações que já
existiam (join segue sob BEGIN IMMEDIATE). (4) permissões/segurança — a
correção da privacy fecha o fail-open (senha/pedido voltam a valer com
BLOB); nenhuma rota nova e nenhum campo novo exposto (só decodifica o
que já era selecionado para quem já podia ver). (5) regressão — suíte
completa com banco novo por arquivo + smoke + Node; JS ok (externos +
inline); IDs 461 sem duplicar; servidor local /health beta.94 e home 200.

Novo teste: `tests/test_beta94_audit.py`. Checks estruturais antigos
atualizados para a versão nova (APP_VERSION, ?v=, cache do SW v94).

ZIP `Capybara_Chess_Beta_94.zip`, raiz interna `capybara-chess-beta/`,
sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.93

## BLOB nos textos da partida + cofre com CAST + retry do lance na partida certa

**Partidas (blueprints/game.py, core/rating.py):** campos de texto da partida
em BLOB (classic_mode, bot_seal, fen, turn, winner, termination_reason,
draw_offered_by, opponent/avatar do adversário) derrubavam o /state com HTTP
500 a cada poll de 800 ms — tela de jogo morta. Novo `_as_text` decodifica na
leitura (game_state, payload do /move, /game/active, replay e o `mode` do
describe_ratings). `white_user`/`black_user` em BLOB faziam `startswith` cru
estourar 500 no empate contra bot e, pior, DEPOIS do UPDATE de fim no resign
(rollback deixava a partida ativa para sempre — desistir impossível).
`created_at` em BLOB quebrava o replay. Anti-oráculo super-bloqueava treino
amigável com `rated` em BLOB b'0' (CAST nos dois filtros). Fila ranqueada:
min/max em BLOB nunca casavam na igualdade do re-join e zeravam o tempo de
espera a cada clique. Rating negativo corrompido do adversário distorcia a
liquidação (+20 em vez de +100 numa vitória) — mesma cura <=0 -> 400 da
Beta 87, agora nos dois snapshots (online e Bermuda PvP).

**Clubes/auth (blueprints/social.py, blueprints/auth.py, core/security.py):**
doação ao cofre com coins em texto 'abc' passava na guarda (TEXT > INTEGER
no SQLite) e cunhava moedas do nada (cofre +100, saldo -100); upgrade do
cofre com treasury em texto saía de graça (cofre -500). CAST nas guardas e
nos débitos. Selo em BLOB (/auth/me), bio em BLOB (/players/<u>), nome de
clube em BLOB (/clubs/list) e campos do histórico do perfil derrubavam os
payloads com 500 — `_as_text` neles (e no detect_country). Senha com
surrogate solitário (JSON \ud800) estourava UnicodeEncodeError (500) no
register, login e troca: policy rejeita senha não-encodável e o login
pré-checa com 401. Desequipar item com inventory NULL era impossível para
sempre (guarda `inventory = ?` nunca casa com NULL) — COALESCE nos dois
lados, equipar e desequipar.

**Frontend (templates/index.html/index.html):** o retry do /move relia o
`currentGameId` global a cada tentativa — lance com rede lenta podia cair
na partida NOVA aberta nos 600/1200 ms entre retries (ou a resposta velha
redesenhava o tabuleiro novo). Agora captura o gameId e aborta retry e
resposta se a partida mudou (mesmo padrão da Beta 92 nos outros POSTs).
Criar partida contra bot e criar link PvP aplicavam a resposta sem guarda
de sequência: com rede lenta (>4 s), a resposta atrasada atropelava a
partida já montada — `gameEntrySeq` nas duas. Chats de amigo, clube e guerra
perdiam o texto digitado quando o envio falhava (sem catch) — restaura o
input como o chat de partida já fazia. `clubAction` ganhou trava de duplo
clique. `_rankTimer` não desligava ao sair do ranking/deslogar (consultava
durante a partida e após logout). `active_frame` corrompido com espaço
lançava exceção ao virar classe CSS e quebrava o perfil no meio — validado
por regex nos três pontos.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 92 — só os
pontos acima, versão e testes; a passada pegou avatar/país do adversário
crus no /state e o `kind` do replay usando classic_mode cru (corrigidos).
(2) borda/corrompidos — BLOB/texto/NULL/surrogate reproduzidos por HTTP
antes/depois no teste novo (state, draw_offer, resign liquidando, replay,
anti-oráculo, fila, cofre, upgrade, /auth/me, /players, /clubs/list,
register/login, desequipar com NULL). (3) corrida/transação — CAST
preserva o rowcount das guardas; a igualdade da fila só lê; o retry do
/move aborta por gameId sem escrita nova; trava do clubAction libera no
finally. (4) permissões/segurança — nenhuma rota nova; senha não-encodável
rejeitada na policy (senhas válidas existentes são ASCII e não mudam);
login com surrogate responde 401 como qualquer senha errada. (5) regressão
— suíte completa 71 arquivos test_* com banco novo por arquivo + smoke +
3 Node passaram (a 1ª corrida pegou 1 check estrutural antigo da Beta 87
sobre a guarda de inventário, atualizado para o COALESCE); JS ok
(externos + inline); IDs 461 sem duplicar; servidor local /health beta.93
e home 200.

Novo teste: `tests/test_beta93_audit.py`. Checks estruturais antigos
atualizados para a versão nova (APP_VERSION, ?v=, cache do SW v93).

ZIP `Capybara_Chess_Beta_93.zip`, raiz interna `capybara-chess-beta/`,
sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.92

## CAST que faltava + BLOB não derruba mais + guardas de partida no frontend

**Fila ranqueada e matchmake clássico (blueprints/game.py, blueprints/user.py):**
a Beta 91 pôs CAST só no poll da fila — o `ranked_queue_join` comparava
`rating BETWEEN` cru e vaga com valor em texto/BLOB nunca era pareada pelo
join. CAST em rating/min/max e no `ABS(...)` dos dois caminhos. No matchmake
clássico, a consulta principal de candidatos tinha o mesmo BETWEEN cru (a
Beta 90 castou só o fallback): bot com rating em texto nunca era sorteável.
CAST na consulta e no span MIN/MAX.

**Revogação de selo no boot (core/db.py):** `revoke_unearned_seals` contava
vitórias com `COALESCE(restored, 0) = 0` cru — BLOB '0' contava 0 e o boot
apagava selo legítimo concedido pela contagem com CAST da Beta 91. CAST
simétrico nas duas flags.

**Moedas (blueprints/user.py):** o promo de liberação total guardava com
`COALESCE(coins, 0) = ?` — com coins em texto/BLOB a guarda nunca casava e o
resgate respondia 400 para sempre. CAST na guarda. As guardas de débito da
troca de nome e da compra (`COALESCE(coins, 0) >= ?`) tinham a mesma classe
em corrida (texto > inteiro casava e negativava): CAST nos dois lados.

**Senha e textos em BLOB (blueprints/auth.py, core/db.py):** senha gravada
em BLOB derrubava login, troca de senha e o boot do app (TypeError em
`check_password_hash`/`startswith`); campos de texto do `/auth/me`
(display_name, bio, inventory, avatar...) em BLOB derrubavam o jsonify com
500. Novo `_as_text` decodifica BLOB para texto nos dois lugares (e no boot,
na migração de senhas legadas).

**Clubes (blueprints/social.py):** `muted_until` em BLOB derrubava o chat do
clube e o da guerra com 500; texto inválido ('abc') silenciava para sempre.
Novo `_club_is_muted`: só timestamp ISO plausível conta como silêncio.
Senha do clube em BLOB respondia 500 no join em vez de 403 — decodifica.
`classic_mode` é o nome do modo ('blitz'...): BLOB/texto '0' corrupto não
classifica mais partida amigável como Bermuda no histórico. Presença
(`last_seen_at`) em BLOB aparecia online para sempre nas consultas SQL
(BLOB ordena acima de TEXT): CAST(... AS TEXT) nas comparações (busca,
ranking, amigos, desafio direto e filas).

**Frontend (templates/index.html/index.html):** os POSTs de partida
(timeout, empate, voltar lance, desistência, aborto) aplicavam a resposta
sem conferir se ainda era a mesma partida — resposta lenta atropelava a
partida seguinte. Cada um agora captura o `gameId` do envio e ignora a
resposta se a partida mudou. Entradas em partida (desafio direto, clube,
espectador, fila ranqueada, link, aceite de clube) ganharam o sequenciador
`gameEntrySeq`: só a entrada mais recente monta o tabuleiro. Desafio/revanche
aceito durante outra partida não é mais marcado como lançado (a entrada
marca só quando realmente começa; ao terminar a partida atual, o poll abre).
O poll de espera do link não força mais a tela de jogo com o modal fechado.
Envio de amizade usa a sequência da busca; resgate de código e salvar
nome/bio ganharam trava de duplo envio (nome pago não cobra duas vezes).
Conquistas não piscam mais tudo bloqueado antes da resposta e não marcam
"visto" sem o usuário ver.

# Capybara Chess Beta 0.9.0-beta.91

## Flags restored/assisted saneados + fila ranqueada, badge_id e presença

**Partida normal não perde mais recompensas (blueprints/game.py):**
`_current_game_is_restored` decidia com `row['restored'] or
row['assisted']` crus — BLOB/texto '0' é truthy em Python, então uma
partida comum com o flag corrompido perdia moedas, missões e selo em
silêncio. Agora os dois passam por `_safe_int`. A contagem de
vitórias do selo de bot tinha a mesma classe no SQL
(`COALESCE(restored, 0) = 0` nunca casava com BLOB '0') e agora usa
CAST nos dois flags; vitória restaurada de verdade (1) segue fora.

**`is_admin` coerente (blueprints/auth.py):** a porta comparava
`row['is_admin'] == 1` cru — com o valor em texto/BLOB '1', o
`/auth/me` dizia admin (via `_safe_number`) e as ações negavam.
`is_user_admin` agora usa a mesma conversão do payload (lixo segue
negando, fail-closed).

**Fila ranqueada (blueprints/game.py):** o poll de pareamento usava
`q.rating BETWEEN ? AND ?` e `ABS(q.rating - ?)` crus — rating em
texto na fila nunca casava o BETWEEN e travava o pareamento para
sempre. CAST em rating/min/max e parâmetros da própria vaga saneados
com `_safe_int`, como no matchmake clássico (Beta 90).

**Clubes (blueprints/social.py):** a ordenação dos recomendados usava
`recruiting_open` cru no ORDER BY — texto 'abc' ordena acima do
inteiro 1 no SQLite e o clube fechado abria a lista (o payload já
saneava desde a Beta 90); CAST resolve. `badge_id` em texto/BLOB
vazava cru nos payloads de lista, detalhe, guerra e ranking — agora
`_safe_int(..., 1)`. E `last_seen_at` em BLOB derrubava o detalhe do
clube com HTTP 500 (`bytes >= str`); presença não-texto vira offline
e `last_seen_at` sai `null` (bytes também não serializava no JSON).

# Capybara Chess Beta 0.9.0-beta.90

## Curas BLOB nas liquidações + flags crus restantes + replay/dica com guarda

**Cura de rating só cobria texto (core/rating.py):** as curas das Betas
80/85 disparavam só com `isinstance(..., str)` — rating em BLOB (que
sobrevive à afinidade INTEGER) ou NULL nunca casava a guarda
`COALESCE(...) = ?` e a liquidação se perdia em silêncio (o claim da
partida já estava consumido). As 5 curas (online, calibração, Bermuda
bot, rating do bot, Bermuda PvP) agora disparam para qualquer não-int,
o padrão que a Beta 87 (A1) já usava nas missões.

**Flags crus restantes (social.py/user.py):** `friendly` em texto
retinha o troféu da guerra ranqueada; `recruiting_open` em texto abria
clube fechado no join (fail-open de permissão); `/profile/settings`
vazava `bgm_choice` cru e flags com `bool()` cru (gêmeo do `/auth/me`
da Beta 89); `calibrated`/`online` crus no ranking; contagem "à
frente" comparava a coluna crua (texto ordena acima de número);
`bot_number` cru nos payloads do clássico e `ORDER BY ABS(rating - ?)`
sem CAST no matchmake. Tudo saneado com `_safe_int`/`CAST`.

**Frontend (padrão Beta 87):** replay — botão Avaliar ficava
`disabled` para sempre após analisar uma partida (agora reseta ao
abrir outra), a análise (~40 s) sem guarda anotava a partida errada
(captura o id e descarta se outra abriu) e `openGameReplay` ganhou
sequência anti-fora-de-ordem; `loadFriends`/`loadClubInvites` com
guarda de sequência; dica descartada se o usuário jogou outra coisa
enquanto o servidor calculava (compara FEN e partida do pedido).

# Capybara Chess Beta 0.9.0-beta.89

## Resíduos das famílias das Betas 80-88 + respostas fora de ordem no frontend

**Freeze de relógios no boot (core/db.py):** `last_move_time` em texto
corrompido ('abc') somava como 0 no SQLite e virava ~downtime (1970) —
no poll seguinte, timeout espúrio liquidava a partida com vencedor
errado. A Beta 84 blindou o heartbeat, não as linhas. Agora o UPDATE
só congela instante plausível (`CAST(last_move_time AS REAL) BETWEEN
100000000 AND 4102444800`); texto numérico de epoch passa normal.

**`rated` cru decidia rating oficial (blueprints/game.py, social.py):**
texto truthy numa partida amigável liquidava rating online. Todos os
usos (liquidação, join, desistência automática, takeback, dica,
replay, histórico e as atribuições de `rated` nos handlers) passam
por `_safe_int(..., 0)` — falha fechada para "não ranqueada".

**Guerra de clube com duração corrompida (social.py):** aceitar guerra
com `duration_hours` em texto/infinito respondia HTTP 500 e a guerra
nunca começava. Aceite saneia para 1-168h (padrão 24, como no
declare); o payload da guerra também saneia (Infinity é JSON inválido).

**Missão rating_peak com NULL (blueprints/user.py):** a guarda crua
(`progress = NULL`) nunca casava e a missão ficava inconclusível para
sempre. Guarda com COALESCE+CAST espelha o sync de Estudos da Beta 86:
a linha cura e o prêmio sai uma vez.

**Payloads saneados:** resumo de rating pós-jogo (`delta`/`new_rating`
crus), tempos de `/game/active`, replay, histórico do jogador e
partidas de amigos, `item_price`/`fee` do presente nas notificações,
`my_vote` da enquete (inválido volta a None) e flags booleanas do
`/auth/me` (`is_admin` em texto '0' dizia true).

**Frontend — respostas fora de ordem (padrão Beta 87):** chat de amigo
limpa o balão ao trocar de conversa, ignora resposta do amigo anterior
e busca a nova conversa ao terminar a busca velha; polls PvP/
espectador e `syncWithServerState` ignoram resposta de outra partida;
cancelar a fila ranqueada ignora o "matched" que já vinha a caminho
(flag + guarda no `openRankedGame`); ranking clássico não mistura
modos — trocou com busca em andamento, busca o modo novo ao terminar.

**Frontend — textos em português restantes:** botão Coletar tudo e
feedbacks de resgate de missão via `translateFeaturePhrase`, bio
vazia do perfil, "Selo" do cartão de bot, linha de versão da tela de
login (spans traduzíveis), selos em Configurações pela mesma
localização da área de conquistas e notas legadas de calibração do
resumo de rating. 11 frases novas nos 6 idiomas de `featurePhrases`.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 88 —
só os pontos acima, versão e testes; a passada pegou tempos crus no
payload do replay (corrigido e reconferido). (2) borda/corrompidos —
texto, NULL e BLOB truthy reproduzidos por HTTP antes/depois no teste
novo (amigável com rated texto sem liquidar rating, guerra aceita com
duração texto, missão NULL curada e resgatável, freeze intacto em
'abc' e aplicado na partida boa). (3) corrida/transação — guarda
COALESCE do rating_peak só casa uma vez (segunda leitura simultânea
não duplica o prêmio); flag de cancelamento e guardas de sequência
são locais ao cliente, sem escrita nova no servidor. (4)
permissões/segurança — nenhuma rota nova; `rated` saneado falha
fechado (texto vira não-ranqueada); nenhuma liberação nova.
(5) regressão — suíte completa (67 arquivos Python com banco novo por
arquivo + smoke + 3 Node), `node --check` nos JS externos e em todos
os blocos inline, IDs sem duplicar, servidor local /health beta.89
e home 200.

Novo teste: `tests/test_beta89_audit.py`. Checks estruturais antigos
atualizados para a versão nova (APP_VERSION, ?v=, cache do SW v89).

ZIP `Capybara_Chess_Beta_89.zip`, raiz interna `capybara-chess-beta/`,
sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.88

## Resíduos da varredura: clubes saneados por inteiro e erro do servidor no seu idioma

**Clubes (família B5 da Beta 87, pontos que escaparam):**
`member_count` e `min_rating` em texto corrompido vazavam como string
nos payloads do ranking de clubes, da lista e do detalhe do clube, e
a ordenação SQL crua punha o clube podre no topo — a Beta 87 castou
só trophies/xp. Agora os três pontos usam CAST na consulta e
`_safe_int` no payload, como trophies/xp. O rating usado no
"recomendados" também é saneado. No export CSV de membros, o rating
em texto ordenava errado e saía cru na célula: ordena por CAST e a
célula sai pelo padrão 400, como nos payloads.

**Frontend — erro do servidor no idioma escolhido:** cerca de 32
pontos exibiam `data.error`/`error.message` crus (alertas, status,
feedback, toast de clube), sempre em português, mesmo com o
dicionário já tendo as traduções. Todos passam por
`localizeStaticPhrase` (fallback seguro: texto sem tradução passa
intacto). As 6 frases de fallback que faltavam ("Não foi possível
salvar o nome.", "Não foi possível atualizar a foto.", "Erro ao
coletar recompensas.", "Erro ao resgatar missão.", "Erro ao carregar
missões.", "Vocês agora são amigos.") entraram nos 6 idiomas de
`featurePhrases`. Os pontos que já localizavam por dentro
(`showIllegalWarning`, `uiToast`) ficaram como estavam.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 87 —
só os pontos acima, versão e testes; a passada pegou comentários `#`
dentro de string SQL (quebraria o SQLite) e uma vírgula faltando no
bloco hindi, corrigidos e reconferidos com `node --check`; (2)
borda/corrompidos — member_count/min_rating/rating em texto
reproduzidos por HTTP antes/depois no teste novo, inclusive o CSV
saindo 400; (3) corrida/transação — nenhuma escrita nova, só
leituras com CAST e saneamento na exibição; (4) permissões/segurança
— nenhuma rota nova, `escapeHtml` mantido por fora da localização
nos dois pontos de innerHTML; (5) regressão — suíte completa
(66 arquivos Python com banco novo por arquivo + smoke + 3 Node)
verde após atualizar 2 checks estruturais das Betas 49/51 para o
padrão novo de embrulho; JS ok (externos + inline); 461 IDs sem
duplicar; servidor local /health beta.88 e home 200.


## Varredura completa de uma vez: lista única de 32 bugs, todos corrigidos

Pedido do Gabriel: em vez de achar bugs aos poucos por rodada, varrer
tudo de uma vez, montar UMA lista e corrigir a lista inteira
(`LISTA_DE_BUGS.md` na raiz do projeto). Cinco frentes leram o código
todo (partidas/relógio, social/clubes, usuário/auth, core/engine e
frontend); só entrou bug confirmado. Total: **32 bugs** — 13 de
gravidade média e 19 baixa, nenhum alta.

**Partidas/fila/rating (A1–A6):** missão com progress/completed em
texto volta a avançar (linha podre curada antes da guarda); entrar na
fila ranqueada não aborta mais partida PvP recém-ativada pelo
oponente; takeback contra bot com a vez do bot é recusado (409) em
vez de desfazer 2 lances; revogação de selo ignora vitórias
assistidas como a concessão; anti-oráculo da análise sem janela de
200 (busca dirigida por substr no banco); rating negativo corrompido
não persiste na calibração 2.

**Social/clubes (B1–B5):** código de convite legado minúsculo volta a
entrar (lookup em UPPER + migração no boot); cargo corrompido do alvo
não derruba kick/role/mute com 500; `is_member` vem da consulta do
membro (não da lista truncada em 500); render de guerra sem partidas
responde o vencedor real do banco (null/cancelled); rankings ordenam
por CAST (texto corrompido não lidera mais exibindo 400/0).

**Usuário/auth (C1–C9):** restauração por remember-token usa a
`auth_version` lida na query da autenticação — revogação no meio do
caminho mata o token novo; logout derruba também o predecessor em
graça de rotação (60 s); reset/delete de conta Google exigem login
fresco (<10 min), não só remember-token; EXIF removido também de
PNG (eXIf/tEXt/iTXt/zTXt) e WebP (EXIF/XMP, RIFF recalculado); equip
sob trava por usuário com guarda de inventário; `csrf_token` do corpo
do login é o da sessão nova; nome de exibição respeita reservados e
não pode ser username de outra conta; `bgm_choice` corrompido saneado
no `/auth/me`; ranking clássico ordena pelo rating saneado.

**Core/engine (D1–D5):** pool do Stockfish libera slot e contador
mesmo quando o shutdown falha (nunca vaza); `categorize_time_control`
tolera texto/NULL sem derrubar a liquidação; ramo raso do bot filtra
lance ilegal do motor; CSRF com token não-ASCII vira 403, não 500;
`expected_white` limita mate gigante sem OverflowError.

**Frontend (E1–E7):** perfil e detalhe de clube ignoram resposta fora
de ordem (não exibem uma pessoa/clube agindo em outro); busca de
usuários e lista de clubes com guarda de sequência; chats de amigo,
clube e guerra limpam o input antes do envio (sem duplicar); música
de fundo reancora ao voltar da aba escondida (sem rajada de notas);
"Carregando clubes...", "Resgatar {n} moedas" e "Online/Offline" da
busca passam pela localização existente.

Conferência 5x obrigatória: (1) diff linha a linha de todos os
trechos — a passada pegou comentários `#` dentro de string SQL
(quebraria o SQLite) e um `else` órfão no equip, corrigidos e
reconferidos; (2) borda/corrompidos — texto/NULL/negativo/gigante/
não-ASCII provados item a item no teste novo; (3) corrida/transação —
guardas de fila, takeback, equip, remember-token (C1/C2) e pool de
motor conferidas contra os fluxos vizinhos; (4) permissões/segurança
— reset/delete exigindo frescor, display name reservado, EXIF
PNG/WebP, anti-oráculo sem janela; (5) regressão — suíte completa
(arquivos Python com banco novo por arquivo) + 3 Node + smoke,
`node --check` nos JS externos e no inline, IDs sem duplicar,
servidor local /health beta.87 e home 200.

Novo teste: `tests/test_beta87_audit.py` (cobre os 32 itens da
`LISTA_DE_BUGS.md`). Checks estruturais antigos atualizados para a
versão nova (APP_VERSION, ?v=, cache do SW v87).

# Capybara Chess Beta 0.9.0-beta.86

## Resíduos da Beta 85 corrigidos: rating podre não vaza, missão não trava

1. **Rating em texto saneado em todos os payloads de leitura**
   (`blueprints/social.py`, `blueprints/user.py`): ranking online,
   perfil do jogador, busca de usuários, detalhes de amigos, membros
   do clube, ranking clássico e o bot do matchmake devolvem número
   (400 para linha podre) em vez da string gravada. A contagem de
   jogadores à frente no ranking online também compara com o valor
   saneado.
2. **Resgate de missão destravado** (`/missions/claim` e
   `/missions/claim_all`): com `completed`/`claimed` em texto, a
   missão ficava num 409 eterno. Agora vale a conclusão efetiva —
   `completed` saneado OU progresso cheio — com guarda `CAST(...)` no
   UPDATE espelhando a mesma regra: resgata uma vez, sem duplicar.
3. **Sync de Estudos com prêmio guardado** (`/studies/progress`): a
   escrita de progresso/completed agora é guardada pelos valores
   lidos (CAST) e o `mission_awards` só sai com `rowcount == 1` —
   syncs simultâneos não duplicam o prêmio.
4. **Upgrade de vagas do cofre guardado**
   (`/clubs/<id>/treasury/upgrade`): o teto de `max_members` é gravado
   guardado pelo valor lido (CAST casa até linha com texto podre, que
   o upgrade cura), antes do débito; se o débito falha, rollback
   desfaz o teto. Dois upgrades concorrentes não se perdem mais.
5. **Código morto removido**: `apply_fide_rating_update` saiu de
   `core/engine.py` e dos imports de `xadrez.py`, `blueprints/game.py`
   e `blueprints/user.py` (zero chamadores; a liquidação real vive em
   `core/rating.py`).
6. **Pontos de guerra finitos**: `war_points` do membro usa
   `_finite_float` (sem Infinity no payload do clube).

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 85 —
só os pontos acima, versão e testes; a passada achou um caso de borda
no upgrade do cofre (teto em texto nunca casaria com a guarda) —
corrigido comparando com o inteiro como o CAST enxerga a linha e
recomeçando as conferências no trecho; (2) borda/corrompidos — texto,
progresso cheio com completed podre, teto 'abc' e claimed podre
provados no teste novo; (3) corrida/transação — guardas com CAST +
rowcount no sync, no resgate e no upgrade, rollback quando o débito
não casa; (4) permissões/segurança — nenhuma rota nova, parâmetros
ligados, remoção de código morto sem efeito colateral; (5) regressão
— suíte completa (64 arquivos Python com banco novo por arquivo) +
3 Node + smoke, `node --check` nos JS externos e no inline, IDs sem
duplicar, servidor local /health beta.86 e home 200.

Novo teste: `tests/test_beta86_audit.py`. Checks estruturais antigos
atualizados para a versão nova (APP_VERSION, ?v=, cache do SW v86).

ZIP `Capybara_Chess_Beta_86.zip`, raiz interna `capybara-chess-beta/`,
sem push/deploy automático.

---

# Capybara Chess Beta 0.9.0-beta.85

## Texto corrompido em coluna inteira não vira mais erro 500

Varredura profunda achou quatro pontos onde um valor em texto/infinito
guardado no banco derrubava telas inteiras com HTTP 500 (mesma família
das Betas 80–84, agora na leitura/comparação):

1. **1ª calibração (core/rating.py)**: `calibration_games` em texto
   ('abc') derrubava a liquidação com TypeError no `>=` — 500 em loop a
   cada fim de partida de bot oficial. Agora a comparação usa o valor
   saneado e a linha podre é curada (UPDATE guardado pelo valor lido,
   mesmo padrão da Beta 80), então a partida liquida normalmente.
2. **Matchmake clássico (blueprints/user.py)**: um bot com rating em
   texto fazia `MAX(rating)` devolver texto e a comparação fora da
   janela estourar TypeError. Os limites do span agora são saneados.
3. **Missões (blueprints/user.py)**: `mission_awards.mission_id` em
   texto derrubava a tela de missões com TypeError nas comparações.
   O id passa pelo saneador antes de comparar/agrupar.
4. **Placar de guerra e pontos da temporada (blueprints/social.py)**:
   um SUM corrompido virava Infinity — o troféu/XP ia para o clube
   errado e o JSON saía inválido. Agora `_finite_float` garante
   placar/pontos finitos (não-finito volta a 0).

Defesa em profundidade na mesma família:

5. **`_safe_int` nas 5 cópias** (rating, user, social, game,
   auth_sessions) deixava inteiro gigante passar e ele estourava
   OverflowError no `float()` das liquidações. Magnitude acima de
   10^15 volta ao padrão em todas as cópias (e no `_safe_number` do
   auth). `expected_score` e `elo_expected` ganharam a mesma proteção
   para chamadores que não saneiam.

Frontend:

6. **Toast de conexão traduzido**: "Servidor online"/"Modo offline"
   agora passam por `localizeStaticPhrase` (antes voltavam em
   português nos outros idiomas).
7. **Botão do tutorial com texto**: o botão verde estava vazio (sem
   texto e sem nome acessível); agora diz "Continuar o guia".
8. **Poll de amigos sem rejeição órfã**: os dois intervalos agora
   tratam o erro no próprio callback (sem unhandled rejection a cada
   15 s com o servidor fora).
9. **Onclick de partida seguro**: entrar em partida de clube e rever
   partida usam `encodeURIComponent` (com `%27`) em vez de
   `escapeHtml` dentro de string JS.
10. **11 frases nos 6 idiomas**: modo offline (×2), PGN copiado,
    proposta de empate recusada, trocar senha, remover foto, nenhuma
    notificação nova, exclusivo de missão, continuar o guia, excluir
    mensagem e fechar enquete. Botões × de excluir mensagem/fechar
    enquete e o seletor de brasão ganharam `aria-label`.

Conferência 5x obrigatória: (1) diff linha a linha vs ZIP Beta 84 —
só os pontos acima, versão e testes; (2) borda/corrompidos — texto,
inteiro de 400 dígitos, inf e limite exato de 10^15 provados no teste
novo, inclusive liquidação real da calibração 1 com cura da linha e
matchmake/missões por HTTP; (3) corrida/transação — cura guardada
pelo valor lido, saneadores puros, nenhuma trava alterada; (4)
permissões/segurança — nenhuma rota nova, onclick mais seguro;
(5) regressão — suíte completa (63 arquivos Python com banco novo por
arquivo) + 3 Node + smoke, `node --check` nos JS externos e no inline,
461 IDs sem duplicar, servidor local /health beta.85 e home 200.

Novo teste: `tests/test_beta85_audit.py`. Checks estruturais antigos
atualizados ao comportamento novo: `test_beta44_audit.py` (formato do
intervalo de amigos) e `test_beta80_audit.py` (SW v85).

ZIP `Capybara_Chess_Beta_85.zip`, raiz interna `capybara-chess-beta/`,
sem push/deploy automático.

---

# Capybara Chess Beta 0.9.0-beta.84

## Número gigante/infinito corrompido não trava mais o fim da partida nem o boot

Varredura profunda (mesma família das Betas 80–83, em cantos que escaparam):

1. **Liquidação da 1ª calibração (core/rating.py)**: um `score` inteiro
   gigante (400 dígitos) guardado em `calib1_results` estourava
   OverflowError no cálculo — HTTP 500 em loop a cada liquidação
   ranqueada do usuário, partida impossível de terminar. Agora o score
   passa por `_safe_calib_score` (válido só 0, 0,5 ou 1; o resto vira
   derrota sem travar o fim).
2. **Perfil do bot e identidade clássica (core/engine.py,
   core/bot_identity.py)**: `float('inf')` estourava OverflowError não
   tratado. Agora cai no piso/neutro, como o irmão `_pick_bot_move` já fazia.
3. **Helpers da análise (core/analysis.py)**: `_clamp`,
   `_finite_positive`, `_finite_clamp`, `_safe_count`, mate em
   `expected_white`, `overall_accuracy` e a alocação do refinamento
   faziam `float()`/`int()` sem capturar OverflowError. Todos saneados.
4. **Freeze de relógios no boot (core/db.py)**: heartbeat `'1e999'` vira
   infinito sem exceção — o downtime infinito corromperia o
   `last_move_time` de todas as partidas ativas; inteiro gigante
   gravado derrubaria o boot. Agora heartbeat não-finito ou downtime
   maior que 30 dias não congela nada (downtime normal segue igual).

Frontend:

5. **Selo escapado**: o selo do jogador entrava cru no `innerHTML` do
   ranking online e do cartão de bot; o modo do desafio de clube
   idem. Agora todos passam por `escapeHtml`, como os demais dados.
6. **Botão fechar com rótulo**: o "✕" do modal de desafio direto era o
   único botão só-ícone sem `aria-label`.
7. **4 frases que voltavam em português** nos outros idiomas
   ("Confirmando o tempo do oponente…", "Confirmando o fim do
   tempo…", "Foto removida.", "Resumo copiado para compartilhar.")
   entraram nos dicionários dos 6 idiomas.
8. **Fluidez**: a revisão automática e o cronômetro do primeiro lance
   não redesenham o DOM com a aba escondida (as buscas já eram guardadas).

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 83 — só os
pontos acima, versão e testes; (2) borda/corrompidos — inteiro gigante,
inf, bool e texto provados no teste novo, inclusive a liquidação real
da calibração 1 e o freeze com heartbeat podre; (3) corrida/transação
— parsers puros e o freeze segue sob BEGIN IMMEDIATE com a marcação
de aplicado inalterada para downtime válido; (4) permissões/segurança
— nenhuma rota nova, escapes de defesa em profundidade no frontend;
(5) regressão — suíte completa (62 arquivos Python, banco novo por
arquivo) + `node --check` nos JS externos e no bloco inline, 461 IDs
sem duplicar, servidor local /health beta.84 e home 200.

Novo teste: `tests/test_beta84_audit.py`.

---

# Capybara Chess Beta 0.9.0-beta.83

## Inteiro gigante em string não vira mais erro 500

Varredura profunda achou três pontos onde um número gigante/corrompido
derrubava o servidor com HTTP 500 em vez de responder "inválido":

1. **`parse_bounded_integer` (core/security.py)**: usado em ~30
   endpoints (missões, clubes, loja, desafios...), fazia `int(value)`
   de string com mais de 4300 dígitos sem capturar o ValueError do
   limite do Python. Agora volta `None` (inválido), como o contrato.
2. **`parse_request_integer` (blueprints/game.py)**: mesmo defeito no
   `/game/create` (bot_number), revanche e restore — 500 em vez de 400.
   Mesmo tratamento.
3. **Aceite de desafio direto**: lia o ritmo gravado com `int()` cru;
   um `time_control` corrompido com inteiro de 400 dígitos passava no
   `int()` e estourava OverflowError no `float()` do INSERT (500, e o
   convite nunca era reivindicado). Agora valida com
   `parse_time_control` (faixa 10–7200 s / 0–60 s, como o caminho de
   clube) e cai no ritmo padrão 180,2 fora da faixa.

Fluidez (frontend):

4. **Relógio de partida (100 ms)**: com a aba escondida, só avança a
   matemática do relógio — sem escrita no DOM nem confirmação de
   timeout a cada 100 ms em segundo plano.
5. **Busca de missões compartilhada**: badges (60 s), conquistas e
   missões usavam três buscas ao `/missions` com travas separadas (ou
   nenhuma) e disparavam 2–3 GETs simultâneos; agora uma promessa em
   voo só, compartilhada pelas três telas.

Tradutor PostgreSQL re-auditado contra os 891 SQLs do app: nenhum
vazamento novo (registrado no REQUISITOS como conferido).

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 82 — só os
pontos acima, versão e testes; (2) borda/corrompidos — string gigante
positiva/negativa, ritmo corrompido gigante e ritmo válido provados
no teste novo; (3) corrida/transação — parsers são funções puras e a
validação do ritmo roda dentro da mesma transação do aceite, sem
mudar travas nem liquidações; a promessa compartilhada limpa em
`finally` e cada tela trata o próprio erro; (4) permissões/segurança
— nenhuma rota nova, validações ficam mais estritas (400 em vez de
500); (5) regressão — suíte completa (banco descartável novo por
arquivo), `node --check` nos JS externos e no inline, IDs sem
duplicar, servidor local `/health` beta.83 e home 200.

Testes: novo `tests/test_beta83_audit.py` (reproduz os três bugs por
HTTP/função antes/depois) + suíte completa. ZIP
`Capybara_Chess_Beta_83.zip`, raiz interna `capybara-chess-beta/`, sem
push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.82

## Saldo NULL não perde mais prêmio nem trava troca de nome/promo

Varredura profunda sobre os pontos que ainda somavam moedas sem
`COALESCE` (a classe das Betas 78–81). Com `coins` NULL/corrompido em
banco legado, o prêmio era perdido para sempre ou o fluxo travava:

1. **Prêmio de partida (`award_game_coins`)**: `coins = coins + ?`
   virava NULL, mas a linha de idempotência em `game_coin_awards` já
   estava consumida — as moedas sumiam sem chance de retry. Agora
   `COALESCE(coins, 0) + ?`.
2. **Promo de moedas (`/redeem_promo`)**: o mesmo em `coins` e em
   `promo_count` — prêmio e contador sumiam com a redemption já
   gravada. Agora os dois com `COALESCE`.
3. **Promo `unlock_all`**: a guarda comparava `coins = ?` com o saldo
   lido saneado (NULL lido como 0); `NULL = 0` nunca casa, as 3
   tentativas falhavam e o código respondia 400 para sempre. Guarda
   agora com `COALESCE(coins, 0) = ?`.
4. **Troca de nome**: a guarda `coins >= ?` com saldo NULL virava NULL
   (falso) — até a primeira troca, que é grátis (custo 0), era recusada
   com "São necessárias 100 moedas". Guarda e débito com `COALESCE`;
   a troca paga continua recusada sem saldo.
5. **`auth_version`**: troca de senha, logout-all e reset somavam
   `auth_version + 1` puro; num banco legado com a coluna NULL o valor
   nunca subiria (a validação lê NULL como 1) e sessões antigas
   seguiriam casando. Agora `COALESCE(auth_version, 1) + 1` nos três
   lugares (defesa em profundidade; no schema atual a coluna é
   NOT NULL).
6. **Relógio gigante estourava 500**: `_normalize_history` fazia
   `float()` de inteiro gigante do JSON gravado sem capturar
   OverflowError (mesma classe corrigida na Beta 81 no `_safe_float`),
   e o `/game/restore` recebia `white_time` gigante do corpo estourando
   fora do `except` — HTTP 500 em vez de 400. Os dois agora capturam
   OverflowError (o item podre perde só o relógio; o restore responde
   "Relógios inválidos").

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 81 — só os
pontos acima, versão e testes; (2) borda/corrompidos — saldo NULL/texto,
contador NULL, relógio inteiro gigante/NaN/texto provados no teste
novo; (3) corrida/transação — somas seguem atômicas no SQL (sem
leitura prévia nova), unlock_all mantém guarda+retry, idempotência de
prêmio/redemption intacta; (4) permissões/segurança — nenhuma rota
nova, restore fica mais estrito (400 em vez de 500); (5) regressão —
suíte completa (banco descartável novo por arquivo), `node --check`
nos JS externos e no inline, IDs sem duplicar, servidor local
`/health` beta.82 e home 200.

Testes: novo `tests/test_beta82_audit.py` (reproduz os seis pontos
antes/depois por HTTP e direto na função) + suíte completa. ZIP
`Capybara_Chess_Beta_82.zip`, raiz interna `capybara-chess-beta/`, sem
push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.81

## Regressão da Beta 80: aceite de revanche voltava a dar erro 500

A cópia de trabalho estava na Beta 80 (código pronto, ainda sem ZIP
empacotado). A varredura inicial desta rodada rodou a suíte completa
antes de qualquer edição e achou 2 arquivos vermelhos — regressões
reais da Beta 80, corrigidas aqui. A seção da Beta 80 abaixo continua
valendo: este ZIP inclui tudo o que ela tinha, mais estas correções.

1. **Aceitar revanche dava HTTP 500 sempre.** O comentário inserido na
   Beta 80 dentro da tupla de parâmetros do INSERT da revanche ficou
   na mesma linha do último valor e engoliu o `time.time()` (o texto
   depois do `#` vira comentário): 10 placeholders, 9 valores,
   `sqlite3.ProgrammingError`. Reproduzido pela suíte da Beta 60
   (5 falhas: aceite normal, pedidos cruzados e resposta duplicada).
   Correção: `time.time()` restaurado como parâmetro e o comentário
   movido para linhas próprias. Borda achada na conferência 5x:
   relógio negativo corrompido na partida original viraria revanche
   com tempo negativo — os valores agora são limitados a >= 0.
2. **`_safe_float` escapava OverflowError.** `float()` de inteiro
   gigante levanta OverflowError (não TypeError/ValueError); a Beta 80
   corrigiu as cópias de `_safe_int`, mas esta ficou sem a exceção.
   Adicionada, como nas demais.
3. **`/auth/me` devolvia contadores crus.** `calibration_games` e
   `display_name_changes` em texto corrompido iam ao cliente como
   texto (o `or 0` só troca NULL/vazio); agora passam pelo mesmo
   `_safe_number` de coins/rating.
4. **Aceite de presente com mais margem.** As escritas guardadas do
   inventário tentavam 3 vezes antes do último recurso sem guarda;
   sob disputa com o promo no PostgreSQL, 3 colisões eram plausíveis.
   Agora são 10 tentativas guardadas.
5. **Teste da Beta 65 atualizado** para a guarda COALESCE de
   progresso de missão (correção intencional da Beta 80; o check
   estrutural antigo procurava o padrão anterior). O comportamento
   segue provado pelos checks funcionais do mesmo teste.

Conferência 5x obrigatória: (1) diff linha a linha dos 4 arquivos
alterados (contagem de placeholders × parâmetros do INSERT conferida
à mão); (2) borda/corrompidos — relógio texto/negativo na revanche,
`_safe_float` com inteiro gigante/inf/NaN, contadores texto no
`/auth/me`, todos provados no teste novo; varredura por outros
comentários engolindo código nos blueprints/core (só este caso);
(3) corrida/transação — INSERT segue dentro da transação com trava
do par e rollback se o UPDATE final não casar; presente só ganha
mais tentativas guardadas dentro da mesma trava; (4)
permissões/segurança — nenhuma rota nova, `/auth/me` segue exigindo
login; (5) regressão — suíte completa (banco descartável novo por
arquivo), `node --check` nos JS externos e no inline, IDs sem
duplicar, servidor local `/health` beta.81 e home 200.

Testes: novo `tests/test_beta81_audit.py` (reproduz o 500 da revanche
antes/depois, relógio corrompido/negativo, `_safe_float`, `/auth/me`)
+ suíte completa. ZIP `Capybara_Chess_Beta_81.zip`, raiz interna
`capybara-chess-beta/`, sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.80

## Auditoria profunda: dados corrompidos, timeout de espectador e tradução dos clubes

Rodada agendada de revisão contínua (foco em bugs profundos, com
reprodução antes da correção; três varreduras paralelas + suíte completa).
Bugs corrigidos:

1. **Rating em texto perdia a liquidação para sempre.** Com
   `rating`/`calib2_games` em texto, a guarda `COALESCE(...) = ?`
   numérica nunca casava: as 10 tentativas falhavam e, com o claim da
   partida já consumido, o rating daquela partida sumia. Agora o valor
   podre é curado para o saneado (UPDATE casando pelo texto cru) e o
   loop liquida na releitura. Vale para online, Bermuda e Bermuda PvP.
2. **Bot Bermuda com rating cru travava a partida.** `_settle_bermuda_bot_rating`
   usava o rating sem sanear DEPOIS de gravar o do jogador: a exceção
   desfazia tudo e o fim respondia 500 em loop. Saneado + cura.
3. **Timeout de espectador não persistia.** O poll de quem só assistia
   detectava a bandeira só em variáveis locais; se os dois jogadores
   saíssem sem resignar, a partida ficava `active` para sempre e os
   dois bloqueados por "partida ativa". Agora o espectador persiste e
   liquida uma única vez pela mesma guarda; moedas/selo do bot vão
   para o jogador da partida, não para quem fez o poll.
4. **Relógio cru derrubava resign/empate/revanche.** `time_initial`/
   `time_increment` NULL/texto iam crus para a categorização de ritmo
   (e `float()` cru no aceite de revanche): 500 com rollback. Saneados
   nos três fins, no contador de empate do bot e no aceite.
5. **`describe_ratings` matava o poll `/state`** com `calib2_games` em
   texto (TypeError a cada 800 ms, tela morta). Exibição saneada.
6. **Missão com progress/completed NULL nunca avançava** (a guarda
   comparava com o valor cru; NULL nunca casa). Guarda com COALESCE
   pelo valor saneado, como nas liquidações de rating.
7. **Takeback PvP respondia "Pedido enviado" sem conferir o UPDATE.**
   request/cancel/decline agora conferem rowcount (409 sem casar).
8. **Clubes e presentes com texto em xp/trophies/coins/rating/preço**
   derrubavam lista, ranking, detalhe, envio de presente e o poll de
   notificações (estorno travado). Leituras saneadas com `_safe_int`;
   índice de voto de enquete usa a variável saneada.
9. **Mensagem fixada de clube público vazava para não-membro** (a
   Beta 79 fechou o histórico, não ela). Agora só membro recebe.
10. **DoS barato de login:** o reset do throttle (só após sucesso)
    nunca limpava o contador global por usuário — 19 falhas
    distribuídas + 1 erro da vítima travavam o login por 15 min.
11. **Sessão:** a poda podia apagar o token recém-emitido (resolução
    de 1 s em `created_at`) e uma restauração podia emitir token novo
    válido durante uma troca de senha. Token novo nunca é podado pela
    própria emissão; a emissão revalida `auth_version`.
12. **Tradutor PostgreSQL:** `julianday(col)` interpretava o texto na
    timezone da sessão — com `TimeZone != UTC`, a fila ranqueada
    inflava pelo offset. Agora `AT TIME ZONE 'utc'`; lacunas latentes
    fechadas (`datetime(col, ...)`, `julianday('literal')`, MIN/MAX
    com negativo, LIKE literal, `? = col COLLATE`). Regressão sobre
    os 609 SQLs do app: só os 3 com julianday mudaram.
13. **`_safe_int` não capturava `OverflowError`** (infinito escapava)
    nas cópias de game/user/social/auth_sessions/auth.

Fluidez e visual (pendência da Beta 79 fechada):

14. **Tela de clubes traduzida nos 7 idiomas:** rótulos estáticos,
    placeholders (busca, código, fundação) e strings de JS da lista,
    pedidos, desafios, membros e gerenciamento — com cores e
    privacidade exibindo o rótulo traduzido (o valor cru segue o
    código) e letras V/E/D por idioma.
15. **98 frases novas nos 6 idiomas** de `featurePhrases` no total,
    incluindo dicas da capivara, nomes de abertura e destaques do
    `capybara-beta.js`, status do perfil, diálogo de desistência e
    tempo personalizado. Placeholders de conta/chat (senha atual,
    nova senha, mensagem do jogo) entraram no walker.

Conferência 5x obrigatória: (1) diff linha a linha dos 10 arquivos-fonte
alterados; (2) borda/corrompidos — rating texto/NULL, relógio texto,
progress NULL, xp texto, coins texto provados nos testes; um resíduo
achado nesta passada (`_safe_int` sem OverflowError em auth_sessions/
auth) corrigido; (3) corrida/transação — cura casando pelo valor cru,
timeout de espectador com a mesma guarda, revalidação de auth_version;
(4) permissões/segurança — fixada só para membro, throttle sem DoS,
nenhuma rota nova; (5) regressão — suíte completa (banco descartável
novo por arquivo), `node --check` nos JS externos e no inline (dois
erros de comentário no meio de template literal achados e corrigidos),
IDs sem duplicar, servidor local `/health` beta.80 e home 200.

Testes: novo `tests/test_beta80_audit.py` (reproduz os bugs 1–12 antes/
depois) + suíte completa. ZIP `Capybara_Chess_Beta_80.zip`, raiz
interna `capybara-chess-beta/`, sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.79

## Auditoria profunda: inventário × promo, meta semanal, fila ranqueada e frontend

Rodada agendada de revisão contínua (foco em bugs profundos, com
reprodução antes da correção; três varreduras paralelas + suíte completa).
Bugs corrigidos:

1. **Presente aceito e compra apagavam os itens do código promo.** O
   aceite de presente e a compra gravavam o inventário absoluto da
   leitura inicial; no PostgreSQL a trava `user:{username}` não
   serializa contra a trava global do promo `unlock_all`, e os itens
   desbloqueados pelo código sumiam (a linha em `promo_redemptions` já
   estava consumida — sem como resgatar de novo). Agora as duas escritas
   são guardadas pelo inventário lido, com releitura e união (mesmo
   padrão das Betas 66/78). Reproduzido na sequência exata de SQL.
2. **Meta semanal de clube resgatável 2x na virada do ano.** A chave
   anti-duplo-claim era `'%Y-%W'`, que troca no dia 1º de janeiro no
   meio da semana seg–dom (2026-W52 → 2027-W00): claim em 31/12 e outro
   em 01/01 pagavam +30 XP duas vezes. Chave agora é a data da
   segunda-feira da semana, nos dois lugares (claim e payload).
3. **Apelido de clube sem hierarquia.** Colíder/vice trocavam o apelido
   do líder; a guarda de cargo que já existia para o título agora vale
   também para o apelido (exceto o próprio).
4. **Chat de clube público legível por não-membro.** Qualquer conta
   logada lia as últimas 40 mensagens de clube público sem entrar nele.
   Agora o histórico só vai para membro (preview público continua:
   nome, descrição, membros e desafios), como o chat da guerra (Beta 72).
5. **Fila ranqueada quebrava com 500 se o rating estivesse corrompido.**
   `rating` NULL/texto estourava a aritmética da faixa e os INSERTs da
   fila. O join saneia o rating (400) em todos os usos e o boot cura
   `rating IS NULL` → 400, como já fazia com `coins`.
6. **Callback do Google sem rate_limit** — único endpoint de auth
   sensível sem teto; agora 30/min como o início do fluxo.
7. **Tradutor PostgreSQL (latentes):** `julianday('now')` com/sem
   multiplicador, `(julianday('now') - julianday(col.qualificada)) * N`
   e `MIN/MAX(escalar, ?/coluna)` dos dois lados agora traduzem;
   agregados de um argumento ficam intactos (provado em teste).
8. **Empate PvP (offer/cancel/decline) sem conferir rowcount** — se o
   poll encerrasse a partida no meio, a resposta dizia sucesso. Agora
   confere como o aceite (409 sem liquidar).
9. **Login com senha armazenada NULL** (base legada) quebrava com 500
   em vez de 401; saneado como em change/reset.

Fluidez e visual:

10. **Bandeira do perfil em SVG** (`flagHtml`), não mais emoji montado
    por codepoint (perfil, toast de detecção e perfil de jogador).
11. **Sem ▶ decorativo**: fora do badge do tutorial e dos valores
    traduzidos nos 7 idiomas.
12. **Ping de presença pausa com a aba escondida** (antes: POST a cada
    45 s mesmo oculto) e **`refreshMenuBadges` com trava em voo**
    (intervalo de 60 s + chamadas manuais não empilham mais).
13. **19 frases de diálogos/missões traduzidas nos 7 idiomas** (bandeira,
    atualizar, senha alterada, sair de todos os aparelhos/clube, ritmo
    do desafio, apelido, reiniciar conta, clube privado, missões) via
    `featurePhrases` + `localizeStaticPhrase` nos pontos de uso.
14. `encodeURIComponent` no fetch de estado após aceitar desafio de
    clube (único `/game/${id}` sem encode que restava).

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 78 (só os 9
arquivos-fonte esperados + testes); (2) borda/corrompidos — inventário
NULL/texto/JSON podre e rating inf/NaN/texto provados nas funções de
saneamento usadas, chave de semana testada na virada 2026→2027;
(3) corrida/transação — sequência presente×promo reproduzida no teste
(perda de itens antes, preservação depois); (4) permissões/segurança —
hierarquia de apelido, chat só para membro, rate_limit no callback,
oráculo inalterado; (5) regressão — suíte completa (banco descartável
novo por arquivo), `node --check` nos JS externos e no inline, IDs sem
duplicar, servidor local `/health` beta.79 e home 200.

Testes: novo `tests/test_beta79_audit.py` (reproduz os bugs 1–9 antes/
depois) + suíte completa. ZIP `Capybara_Chess_Beta_79.zip`, raiz
interna `capybara-chess-beta/`, sem push/deploy automático.

# Capybara Chess Beta 0.9.0-beta.78

## Auditoria profunda: guerras de clube, dados corrompidos e corridas restantes

Rodada agendada de revisão contínua (foco em bugs profundos, com
reprodução antes da correção). Bugs corrigidos:

1. **Clube entrava em duas guerras ativas.** O declare só bloqueava
   pendente de quem declarou (`club_a`); a vítima aceitava duas guerras
   ao mesmo tempo (reproduzido por HTTP sequencial). Agora pendente ou
   ativa ocupa os dois clubes no declare, e o aceite reconfere a
   ocupação dos dois lados antes de ativar (cobre pendentes antigas).
2. **Rating NULL/texto travava o fim da partida.** `rating` NULL,
   `calib2_games` texto, `calib1_results` podre ou `progress` de missão
   texto derrubavam a liquidação com 500 e a partida ficava `active`
   para sempre. Liquidações saneiam os valores (inclusive NaN/infinito,
   provado por fuzz) e guardam com `COALESCE(rating, 400)`.
3. **Perfil Bermuda apagado no meio da liquidação** (exclusão de conta
   concorrente no PostgreSQL) derrubava com TypeError; o snapshot agora
   confere None e sai cedo, como as demais liquidações.
4. **Item de missão apagava item de código promocional.** O grant de
   inventário gravava absoluto sem guarda; no PostgreSQL a trava por
   usuário não serializa contra o promo global. Agora UPDATE guardado
   pelo inventário lido, com releitura e união em caso de corrida.
5. **Bot nunca resgatado em linha legada.** A guarda do resgate comparava
   o JSON bruto do histórico com `json.dumps` do normalizado; formato de
   beta antiga (chaves/espaços) nunca casava. Guarda agora por turno +
   `last_move_time`, como nos demais fins.
6. **Resign/claim_draw/empate ao bot liquidavam sobre posição velha.**
   Esses UPDATEs guardavam só `status='active'`; o resgate do bot (que
   não toma a trava do jogo) podia commitar no meio no PostgreSQL.
   Todos guardados também por `last_move_time`, com recusa sem liquidar.
7. **Oráculo por conta alternativa.** `/analysis/position` só bloqueava
   quem tinha partida ativa na própria sessão; outra conta analisava a
   posição copiada da ranqueada em andamento. Agora tabuleiro+vez iguais
   a qualquer partida ativa que vale algo também recusam (409); a
   posição inicial, pública, continua livre.
8. **Tradutor PostgreSQL:** `julianday(coluna.qualificada)`, `julianday`
   sem multiplicador e `MIN/MAX(escalar, ?)` vazavam para o PostgreSQL e
   quebrariam com 500 assim que a `DATABASE_URL` for configurada.

Fluidez e visual:

9. **Replay sem glifos de emoji:** transporte (início/anterior/play/
   próximo/final) em SVG desenhado; `⏮⏭` têm apresentação emoji.
10. **Botões de Estudos/pós-jogo sem ▶ decorativo** nos 7 idiomas.
11. **Notificações com trava em voo** e erro que não apaga a lista boa.
12. **Claim de timeout com trava em voo** (antes só throttle de 2 s).

Conferência 5x obrigatória: (1) diff linha a linha vs Beta 77;
(2) borda/corrompidos — fuzz de `compute_update` com ~1.800 combinações
de lixo (NULL/texto/NaN/infinito) achou e corrigiu `int()` cru no ramo
FIDE e `OverflowError` de infinito; (3) corrida/transação — sequências
de guerra, grant e resgate reproduzidas no teste novo; (4) permissões/
segurança — oráculo fechado também para conta alternativa, com a
posição inicial livre de propósito; (5) regressão — suíte completa
(banco descartável novo por arquivo), JS e servidor local.

Testes: novo `tests/test_beta78_audit.py` (reproduz os bugs 1–8 antes/
depois) + suíte completa. ZIP `Capybara_Chess_Beta_78.zip`, raiz
`capybara-chess-beta/`, sem push/deploy automático.

---

# Capybara Chess Beta 0.9.0-beta.77

## Verificação 5x da Beta 76: bugs corrigidos e 13 melhorias

Pedido de Gabriel: verificar 5 vezes as alterações da Beta 76, corrigir
bugs nessas alterações e outros no caminho, e fazer mais 10 melhorias.

Bugs reproduzidos antes da correção:

1. Retry do mesmo lance após 503 retornava 403 "não é sua vez" quando o
   bot ainda não tinha respondido.
2. UCI inválido do motor virava 500; UCI ilegal era gravado como lance
   do bot (push pseudo-legal sem conferir legalidade).
3. Resgate do /state com falha real do motor (RuntimeError) ou UCI
   inválido virava 500 no poll.
4. Pedido de empate/takeback criado durante o pensamento era apagado
   pelo UPDATE final.
5. Resposta de estado verdadeiro omitia bot_move, empate reivindicável,
   draw_offered_by e takeback_requested_by.
6. A comparação de reaplicação aceitava FEN/histórico divergentes se
   tamanho, último UCI, vez, status e last_move_time coincidissem.
7. Histórico com NaN/Infinity ou SAN gigante podia sair em JSON
   inválido/payload sem teto.

Melhorias numeradas:

1. **Resultado do motor validado** em /move, resgate, criação, restore
   e dica: formato, UCI e legalidade conferidos antes de gravar;
   think_ms saneado.
2. **Retry pendente idempotente:** reenviar o lance já gravado devolve
   o estado com bot_pending, sem duplicar nem 403.
3. **503 com estado gravado:** move_persisted, FEN, histórico, relógios
   e retry_after_ms; o cliente aplica direto, sem /state extra.
4. **Conexão devolvida durante o pensamento:** o /move fecha/devolve a
   conexão após commitar o lance do jogador e abre outra curta para
   reaplicar; commit/rollback de conexão já devolvida ao pool do
   PostgreSQL vira no-op seguro.
5. **Lease de pensamento por partida:** /move e resgate não chamam o
   motor ao mesmo tempo para a mesma partida (expira sozinha em 20 s).
6. **Reaplicação com comparação completa:** FEN, histórico inteiro,
   participantes, tipo, rated/Bermuda e identidade do bot exatos.
7. **Empate/takeback preservados** quando criados durante o pensamento
   e devolvidos na resposta; estado verdadeiro completo.
8. **Resgate mais robusto e rápido com relógio baixo:** falha do motor
   adia sem 500; espera 2 s (em vez de 7 s) com 15 s ou menos no
   relógio do bot.
9. **Motor mais robusto:** espera por slot de 0,25 s no modo rápido,
   ENGINE_SLOTS inválido não derruba o boot, rating/relógio corrompidos
   saneados e assinatura do motor em cache.
10. **Dica sem espera artificial:** min_think_seconds=0 na dica de
    treino, sem mudar a força de busca.
11. **Sem relógio, bot pensa normal:** remaining_time=None em partida
    sem tempo (antes 0 caía no modo instantâneo).
12. **Primeiro lance e restore descontam o pensamento** do relógio do
    bot, com o mesmo teto de desconto do /move.
13. **Histórico saneado:** só campos usados, tamanhos limitados,
    relógios finitos e teto de itens na resposta.

Conferência 5x registrada: (1) diff/código linha a linha da Beta 76 e
vizinhos (criação, restore, resgate, dica, cliente 503); (2) borda e
dados corrompidos (UCI inválido/ilegal/tipo errado, FEN divergente,
NaN/Infinity, partida sem relógio); (3) corrida/transação (retry,
lease, empate/takeback durante o pensamento, resgate duplicado,
conexão reaberta com commit próprio); (4) permissões/validação
(participante exigido antes do atalho idempotente, nenhum dado do
cliente na reaplicação); (5) regressão (testes vizinhos beta41/53/63/
72/76 e relógios, mais suíte completa). Achado da passada 5: graça de
bandeira do bot mudaria a regra existente e foi revertida.

Testes: novo tests/test_beta77_audit.py + suíte completa com banco
descartável novo por arquivo, 3 testes Node, smoke, node --check, IDs
duplicados e servidor local /health beta.77 (números no log da rodada).

# Capybara Chess Beta 0.9.0-beta.76

## Bot pensa fora da transação de escrita (fluidez do /move)

Rodada de revisão contínua (30 min, foco em bugs profundos). O /move
abria a transação de escrita e chamava o motor dentro dela: no SQLite
segurava o BEGIN IMMEDIATE por até ~4 s a cada lance de bot (outras
escritas travavam — reproduzido com "database is locked" em conexão
concorrente durante o pensamento) e, com PostgreSQL, segurava a trava
do jogo e uma conexão do pool pelo mesmo tempo.

1. **Pensamento fora da transação:** o lance do jogador é gravado e
   commitado (UPDATE guardado por status + last_move_time, o mesmo do
   caminho de motor ocupado da Beta 72), o motor pensa sem nenhuma
   trava aberta e o lance do bot é reaplicado numa segunda transação
   curta que confere histórico, vez, status e last_move_time.
2. **Mudança no meio não duplica:** se a partida mudou durante o
   pensamento (resgate do /state, desistência, timeout ou takeback),
   o /move devolve o estado verdadeiro sem aplicar o lance pensado e
   sem liquidar de novo; o UPDATE final segue guardado e só liquida
   com rowcount == 1, como nas Betas 53–57.
3. **Motor ocupado/falha:** EngineBusyError e RuntimeError respondem
   503 com o lance do jogador já gravado (antes o RuntimeError perdia
   o lance); o resgate do /state joga o lance do bot depois.
4. **Relógio do bot preservado:** o desconto pelo tempo real de
   pensamento (limitado, Beta 72) e a bandeira por tempo durante o
   pensamento continuam valendo, agora medidos sobre a segunda
   transação; relógios vêm da linha relida.

Conferência 5x obrigatória registrada: (1) diff linha a linha do
/move — commit antes do pensamento, reaplicação só com partida
idêntica, caminhos de bandeira/PvP/mate intocados; (2) borda e dados
corrompidos — partida apagada no meio (404), FEN podre na releitura
(estado verdadeiro), bot_flagged inicial sem divisão de fases;
(3) corrida/transação — resgate, desistência, timeout e takeback
durante o pensamento caem no mismatch sem lance duplicado nem
liquidação 2x, motor ocupado persiste o lance do jogador;
(4) permissões/segurança — nenhuma rota nova, ator resolvido na
primeira fase como antes, reaplicação lê só o banco (nada do cliente);
(5) regressão — suíte completa com banco novo por arquivo.

Testes: novo tests/test_beta76_audit.py (escrita concorrente durante
o pensamento sem travar, fluxo normal com bot, 503 com lance
persistido, fim externo durante o pensamento, mate do bot liquidado
uma vez) + suíte completa (55 arquivos Python: 54 test_* + smoke) e
3 testes Node; JS `node --check` (externos + inline); IDs duplicados
nenhum (461); servidor local /health beta.76 e home 200.

# Capybara Chess Beta 0.9.0-beta.75

## Segunda revisão 5x da avaliação: bugs corrigidos e 12 melhorias

Pedido de Gabriel: verificar 5 vezes a correção da Beta 74, encontrar
qualquer bug/falha de lógica, corrigir, melhorar pelo menos 10
quesitos e revisar. Achados reproduzidos e corrigidos:

1. **Tetos de raridade furados no quase-melhor:** lance equivalente ao
   melhor, mas forçado/único/recaptura óbvia, virava diamante preto
   acima do teto que o próprio melhor lance respeita. Tetos agora
   valem nos dois caminhos.
2. **Mate adiado/apressado mal calibrado:** mate em 1 virando mate em 3
   parecia lance perfeito e apressar o próprio mate forçado (em 10
   para em 1) ganhava precisão ~100 pela saturação da escala. Pisos
   moderados e proporcionais nos dois sentidos.
3. **Saneamento numérico completo:** contexto com NaN/infinito,
   precisão da partida com entrada podre, `depth` NaN do motor (que
   derrubava a extração), tempo/MultiPV inválidos e pool NaN agora são
   saneados; linha duplicada do motor fica com a melhor avaliação.
4. **MultiPV incompleto fingia escassez:** motor devolvendo menos
   linhas que o pedido inflava a dificuldade como lance único.
5. **Cache profundo + hash do histórico:** categoria inventada, NaN,
   contagem negativa ou mesmo tamanho com lances diferentes não
   reaproveitam análise; o cache confere o SHA-256 do histórico.
6. **Exploração fora de ordem:** resposta antiga da exploração podia
   sobrescrever a posição explorada mais recente no cliente.

Melhorias numeradas (12):

1. Recaptura óbvia por valor das peças (dama recapturando torre não é
   tratada como peão recapturando cavalo).
2. Primeira passada com prazo real: motor lento encolhe a busca em vez
   de estourar o timeout da rota.
3. Posição repetida na partida reaproveita a avaliação, sem busca nova.
4. Falha numa posição tenta de novo curto (MultiPV=1) em vez de perder
   a revisão inteira.
5. Refinamento com teto adaptativo em partida curta (até 4 s nas
   críticas) sem deixar pool sem uso; com muitas críticas segue 2,2 s.
6. Mate em 1 óbvio pesa menos na precisão da partida.
7. `cp_played` separado do cp da posição seguinte e `history_hash`
   na resposta da análise.
8. Mate já entregue é mate 0 com chance 0/100 exata (não "mate em 1"
   de novo).
9. Banco de aberturas com teto por linha na leitura (gzip de uma linha
   gigante não estoura memória), nome com DEL rejeitado e duplicado
   não sobrescreve nome validado.
10. Exploração de posição de teoria com busca mais curta, poupando os
    slots do motor; rate limit da exploração de 60 para 30/min.
11. Contadores de minerais ordenados por raridade e barrinha saneando
    número podre vindo de cache/resposta.
12. Histórico gigante recusado antes de montar tabuleiros e desconto
    de teoria também na posição final teórica, mantendo tempo cheio na
    posição de saída do livro.

Cache invalidado (`PRECISION_VERSION = 7`). Evidência:
`tests/test_beta75_analysis_review.py` e suíte completa.

---

# Capybara Chess Beta 0.9.0-beta.74

## Revisão 5x da avaliação da Beta 73: bugs corrigidos e melhoria

Cinco passadas independentes sobre motor, minerais, Livro, cache e tela
de revisão. Achados reproduzidos e corrigidos:

1. **Mate entregue com precisão errada:** o piso de "mate perdido"
   atingia o próprio mate (`mate_after=0` terminal), deixando um mate
   em 1 com precisão de ~58%. Agora perda zero e precisão 100.
2. **Escala de mate abaixo de vantagem comum:** mate em 5+ valia menos
   que +1500cp na escala esperada e podia perder para lance sem mate.
   Mate forçado agora fica sempre acima de qualquer centipeão.
3. **Ordenação de candidatos:** acima do teto da curva (+1500cp),
   candidatos empatavam e o desempate por UCI podia eleger o lance
   errado como melhor. Ordena por esperado, cp de quem move e ordem
   do motor. MultiPV truncado também não finge escassez de alternativas.
4. **Volatilidade contaminada:** a janela incluía a própria queda do
   lance, aumentando o peso do erro na precisão. Agora só transições
   vizinhas contam.
5. **Livro como transição teórica:** voltar a uma posição do banco
   depois de sair da teoria não vira Livro; teoria profunda contínua
   e transposição seguem Livro.
6. **Refinamento mais preciso (melhoria):** concentra o orçamento nas
   posições mais críticas (máx. 32), sem depender da ordem da partida,
   sem deixar pool sem uso e com concessão mínima acima da 1ª passada.
7. **Cache e cliente:** payload de cache com formato errado recalcula;
   explorar posição não sobrescreve mais a análise original, navegar
   limpa a exploração e contadores de minerais ganharam nome traduzido.
8. Banco de aberturas valida cada posição como tabuleiro legal, rejeita
   nome com controle e limita arquivo corrompido/grande demais.
   Histórico/orçamento/tempo inválidos são recusados ou saneados.

Cache de análise invalidado (`PRECISION_VERSION = 6`). Evidência:
`tests/test_beta74_analysis_review.py` e suíte completa.

---

# Capybara Chess Beta 0.9.0-beta.73

## Precisão da avaliação, minerais racionais e Livro de verdade

Algoritmo de revisão redesenhado (documentação completa em
`AVALIACAO.md`), com conferência 5x do código alterado:

1. **Motor em duas passadas dentro de orçamento fechado (42 s):**
   varredura MultiPV=5 com tempo proporcional à complexidade e
   refinamento MultiPV=8 só nas posições críticas (mate, lance fora
   das linhas, alternativas empatadas, perto de limiar de mineral).
   Teoria/lance único/terminal recebem pouco ou nenhum tempo.
2. **Perda medida na mesma busca** (candidatos MultiPV da mesma
   posição), sem ruído de comparar buscas independentes; mate tratado
   por distância numa escala única de pontos esperados 0–100.
3. **Minerais por qualidade × dificuldade × contexto:** perda efetiva
   contextualizada (escorregar em posição decidida pesa menos; perder
   ou ceder mate tem piso), dificuldade por gap/escassez/complexidade/
   criticidade, tetos para lance único/forçado (rubi), recaptura óbvia
   e defesa ainda sofrendo mate (diamante preto). Sem números, sem
   critério de sacrifício, como definido.
4. **Precisão sem ajuste arbitrário:** fórmula do Lichess sobre a perda
   efetiva; partida combina média ponderada por volatilidade com média
   harmônica; teoria/forçado fora da média. Cache invalidado
   (`PRECISION_VERSION = 5`).
5. **Livro real por posição:** banco de teoria separado do código
   (`core/data/opening_book.tsv.gz`, 99 KB) gerado dos TSVs CC0 do
   `lichess-org/chess-openings` — 3.865 linhas nomeadas, 7.982
   posições, profundidade até 36 meios-lances. Transposição conta;
   revisão mostra ECO + nome da abertura nos 7 idiomas (rótulo).
6. Textos da revisão completados nos 7 idiomas (categorias de mineral
   faltavam fora do português).

---

# Capybara Chess Beta 0.9.0-beta.72

## Auditoria completa do backend: bugs e falhas de lógica corrigidos

Base: ZIP `Capybara_Chess_Beta_71_corrigido` enviado por Gabriel (difere da
nossa Beta 71 só no template: z-index de modais/toast, preservado).
Backend inteiro lido arquivo por arquivo (game/social/user/auth/xadrez/core).
Bugs corrigidos, numerados:

1. `/analysis/position` era oráculo do Stockfish durante partida ativa:
   recusado com partida PvP/rated/clássica ativa.
2. Farm de moedas PvP por empate/desistência imediata: moedas PvP só
   pagam com pelo menos 10 meios-lances.
3. Dica do treino não marcava `assisted`: marca, e selo de bot não conta
   partida assistida.
4. Takeback contra bot em Bermuda/rated anulava a liquidação: bloqueado.
5. Empate/voltar-lance/reivindicar empate ignoravam relógio estourado:
   timeout liquida antes, com guarda.
6. Reenvio idempotente do `/move` vazava partida para não-participante.
7. Motor ocupado virava lance aleatório do bot: agora 503 e o resgate
   do `/state` move depois; dica idem.
8. Criar partida com bot de brancas segurava a trava de escrita por ~4 s:
   lance calculado fora da transação.
9. Resgate do bot ignorava a bandeira do bot: liquida timeout.
10. Troféu/XP de guerra farmáveis por rendição instantânea: recompensa só
    com 2+ partidas pontuadas de 10+ meios-lances, cooldown de 1 h do par.
11. XP de clube farmável (enquete/evento/torneio/entrar-sair): tetos por
    dia e uma vez por usuário/clube.
12. Meta semanal contava derrota contra bot em janela móvel: só PvP da
    semana-calendário.
13. Pedido de entrada recusado nunca podia ser refeito; guerra pendente
    expirada bloqueava/era aceitável; clube `private_password` sem senha
    travava; settings com vagas >500/destaque obsoleto quebravam salvar.
14. Clube apagado deixava guerra órfã aceitável; expulso pontuava na
    guerra; silenciado falava no chat da guerra; colíder gastava cofre,
    mudava privacidade, rendia guerra e desbania (agora líder/vice).
15. Detalhe de clube público vazava presença/doações/feed/chat de guerra
    a não-membro; CSV da exportação aceitava fórmula (injection).
16. Boot apagava a fase inicial de rating de conta nova/resetada
    (migração única agora); reset de líder era desfeito no boot;
    reset/delete deixavam dados das tabelas novas de clube e não
    serializavam com compra/resgate no PostgreSQL.
17. Vincular Google exigia só a sessão: agora autenticação recente
    (<10 min). Nomes de `ADMIN_USERS` reservados no cadastro/Google.
18. Pool PostgreSQL esgotado virava 500: espera até 5 s por vaga.
19. Promo `unlock_all` podia deixar saldo negativo; selo de Natal era
    prometido e nunca entregue (descrição corrigida); Estudos com
    `fast_ids` fora dos resolvidos e teto de IDs novos por requisição.
20. Tipos errados e dados corrompidos derrubavam endpoints com 500
    (language/mode/options/ids gigantes/rating NULL/histórico podre/
    JSON corrompido): validação e coerção defensiva em todo o backend.
21. Consultas sem limite e payload do clube varrendo todas as partidas
    dos membros: LIMITs e agregação em SQL; meta sem payload inteiro
    sob trava; stampede de análise com trava por partida.
22. Revanche expirada travava re-pedido; criador de desafio aguardando
    não via a própria partida; calibração exibida invertida; avatar sem
    validar dimensões/EXIF; limitadores em memória sem teto; código de
    convite curto e clubes antigos sem código (backfill, 10 hex).

Pendências honestas: progresso de Estudos continua autodeclarado pelo
cliente (mitigado com teto; validação de lance no servidor é desenho
novo), deadlock teórico fila x poll no PostgreSQL não reproduzido sem
PostgreSQL real, e compensação de lag do relógio segue com teto
intencional. Evidência: `tests/test_beta72_backend_audit.py` (game 34,
social 52 e user 37 verificações) e suíte completa verde.

# Capybara Chess Beta 0.9.0-beta.71

## Upgrade de clubes: cargos, guerras e utilidades

- **Cargos de verdade:** líder, vice-líder, colíder e membro, com
  permissões conferidas no servidor. Líder promove/rebaixa qualquer cargo,
  vice mexe em colíder/membro, colíder ajuda a gerenciar (editar clube,
  aprovar pedidos, declarar/aceitar guerra) sem mexer em cargos. Expulsar,
  banir, silenciar e transferir a liderança (antigo líder vira vice) pela
  tela do clube. Clubes antigos: o dono atual segue líder, sem perder nada.
- **Guerras de clubes:** a liderança desafia outro clube (1 a 168 horas,
  guerra ou amistoso), a liderança rival aceita/recusa, o elenco congela no
  aceite e partidas encerradas entre membros dos dois clubes pontuam
  (vitória 1, empate 0,5, teto de 10 partidas por jogador). Placar ao vivo,
  MVP, chat da guerra, render-se, histórico e recompensa ao vencedor
  (troféu + XP; amistoso não dá troféu). O placar é gravado uma linha por
  partida, então sincronizar duas vezes nunca conta a mesma partida de novo.
- **Utilidades novas no clube** (além de cargos e guerra):
  1. Mural de anúncios do clube.
  2. Mensagem fixada no chat.
  3. Ranking interno por rating.
  4. Ranking de clubes.
  5. Missões semanais do clube.
  6. Nível e XP do clube.
  7. Troféus de guerra.
  8. Conquistas do clube.
  9. Entrar por código de convite.
  10. Trocar o código de convite.
  11. Editar descrição.
  12. Editar brasão.
  13. Editar privacidade.
  14. Editar rating mínimo.
  15. Estatísticas dos membros (V/E/D).
  16. Top contribuidores.
  17. Gráfico de atividade de 7 dias.
  18. Torneio interno com tabela.
  19. Amistoso entre clubes.
  20. MVP da guerra.
  21. Histórico de guerras.
  22. Feed de atividade do clube.
  23. Banir membro.
  24. Desbanir e lista de banidos.
  25. Limite de membros configurável.
  26. Abrir/fechar recrutamento.
  27. Mensagem de boas-vindas.
  28. Regras do clube.
  29. Lema do clube.
  30. Sigla do clube com busca.
  31. Clubes recomendados.
  32. Membros online.
  33. Último acesso dos membros.
  34. Desafiar membro direto da lista.
  35. Partidas ao vivo dos membros.
  36. Partidas recentes dos membros.
  37. Rating médio e melhor membro.
  38. Meta semanal configurável.
  39. Resgate da meta semanal.
  40. Enquetes com votação.
  41. Eventos agendados.
  42. Confirmar presença em evento.
  43. Seguir clube.
  44. Convidar jogador para o clube.
  45. Aceitar/recusar convite de clube.
  46. Cofre do clube com doações.
  47. Upgrades com o cofre (vagas/XP).
  48. Check-in diário.
  49. Apelido no clube.
  50. Título do membro.
  51. Silenciar membro no chat.
  52. Apagar mensagem (moderação).
  53. Curtir mensagem do clube.
  54. Notas privadas da liderança.
  55. Lista de observação.
  56. Exportar membros em CSV.
  57. Hall da fama.
  58. Recordes do clube.
  59. Ranking de Estudos dos membros.
  60. Chat da guerra.
  61. Render-se na guerra.
  62. Revanche de guerra.
  63. Estatísticas por membro na guerra.
  64. Confronto direto entre clubes.
  65. Divisão do clube por troféus.
  66. Pontos da temporada.
  67. Fundador e idade do clube.
  68. Membro destaque.
  69. Relatório semanal.
  70. Sequência de dias ativos.
  71. Cor de destaque do clube.
- Textos novos da tela de clubes traduzidos nos 7 idiomas; painéis novos
  recolhidos (Mais do clube / Gerenciar clube) para não poluir o celular.
- Evidência: `tests/test_beta71_clubs.py` (cargos/permissões, guerra
  completa com placar sem duplicar, troféu único e utilidades por HTTP).

# Capybara Chess Beta 0.9.0-beta.70

## Revisão contínua: bugs profundos (desafios diretos/de clube e GETs sem teto)

- **A lista de desafios diretos não faz mais uma varredura no banco a cada
  consulta:** o cliente busca a cada 8 segundos, e cada busca rodava um
  UPDATE global para expirar convites velhos — escrita serializada por
  poll de cada pessoa online, sem nenhum limite de repetição (130 chamadas
  seguidas respondiam todas 200). Agora a varredura roda no máximo uma vez
  por minuto e a lista filtra os convites vencidos (mais de 2 minutos)
  direto na consulta, então nada vencido aparece; o teto é de 120
  consultas por minuto, bem acima do poll real.
- **Um membro do clube não pode mais abrir vários desafios ao mesmo
  tempo:** criar desafio de clube não conferia nada — dois envios criavam
  dois desafios abertos da mesma pessoa, enchendo a lista do clube e
  escondendo os dos outros. Agora o segundo envio recebe o aviso de que
  já existe um desafio aberto (com o id dele), e cancelar libera criar de
  novo. Os desafios vencidos do clube também são encerrados na criação.
- **Desafio vencido de clube não aparece mais como aberto:** a lista do
  clube mostrava desafios de dias atrás como abertos, mas aceitar um
  deles respondia que já tinha sido aceito/cancelado. A lista agora só
  mostra desafios dentro da janela de 1 dia que o aceite já usava.
- **As últimas telas sem limite de repetição ganharam teto:** amigos,
  partidas de amigos, lista e detalhe de clubes, ranking clássico,
  missões, catálogo da loja e /auth/me e /auth/config eram os GETs sem
  rate limit que restavam. Os tetos (60–120/min) ficam bem acima do uso
  real (o poll mais rápido é de 15 segundos = 4/min), então nada muda
  para quem joga — só a martelada é cortada.
- Reproduzido antes/depois em `tests/test_beta70_audit.py` (dois desafios
  de clube abertos do mesmo criador, desafio vencido aparecendo na lista,
  convite direto vencido entre varreduras e 429 nos GETs após o teto).

# Capybara Chess Beta 0.9.0-beta.69

## Revisão contínua: bugs profundos (troca de senha e cota de abortos)

- **Trocar a senha tem limite de tentativas:** o endpoint de troca de senha
  era o único POST autenticado sensível sem rate limit. Com uma sessão
  válida (por exemplo, um cookie vazado), a senha atual podia ser testada
  sem teto — 8 tentativas erradas respondiam 8 vezes "senha incorreta",
  nenhuma bloqueada. Agora são no máximo 5 tentativas por minuto por
  conta, como no restante do app; a troca correta segue funcionando.
- **Cota diária de abortos não fura mais com dois jogos ao mesmo tempo:**
  o limite de 7 abortos em 24 horas era conferido sob a trava de cada
  partida. Com o banco PostgreSQL configurado, abortar dois jogos juntos
  lia a mesma contagem nas duas transações e os dois passavam (8 abortos
  no dia). A conferência agora roda sob a trava comum da conta
  (`user-games:{username}`, a mesma da criação de partidas): o segundo
  aborto espera o primeiro gravar e recebe o aviso de limite.
- Reproduzido antes/depois em `tests/test_beta69_audit.py` (sequência
  antiga em SQL puro com duas conexões, tentativas de senha com 429 após
  o limite, troca correta funcionando e cota de abortos por HTTP).

# Capybara Chess Beta 0.9.0-beta.68

## Revisão contínua: bugs profundos (duas partidas ativas por caminhos diferentes)

- **Entrar numa partida online por dois caminhos ao mesmo tempo não coloca
  mais o jogador em duas partidas ativas:** entrar no jogo pode acontecer
  pelo link, pela fila ranqueada (ao entrar e pelo pareamento do poll),
  pela revanche, pelo desafio direto e pelo desafio de clube. Cada caminho
  conferia "ninguém tem partida ativa" sob a sua própria trava — e o poll
  da fila, sob nenhuma. Com o banco PostgreSQL configurado, dois caminhos
  diferentes conferindo ao mesmo tempo liam "sem partida ativa" os dois e
  criavam partida para o mesmo jogador (sequência reproduzida em SQL).
  Agora todos os caminhos tomam a mesma trava comum do par de jogadores
  (`lock_user_games_pair` em `core/db.py`) antes da conferência: quem
  chega depois espera a partida do outro caminho gravar e é recusado com
  o mesmo aviso de sempre. O poll da fila também reconfere os dois dentro
  da trava e a reivindicação das vagas ganhou a guarda de partida ativa
  na mesma declaração.
- Reproduzido antes/depois em `tests/test_beta68_audit.py` (sequência
  antiga em SQL puro com duas conexões, reivindicação nova casando 0
  linhas, e os fluxos normais de poll/link/direto criando exatamente uma
  partida ativa).

# Capybara Chess Beta 0.9.0-beta.67

## Revisão contínua: bugs profundos (sessão sem deslogar por requisições simultâneas)

- **Reabrir o jogo não desloga mais por causa da troca do token de sessão:**
  ao restaurar a conta pelo "lembrar de mim", o servidor trocava o token
  antigo por um novo e apagava o antigo na hora. Se duas requisições
  chegavam juntas com o cookie antigo (a página abrindo e a atualização do
  jogo, ou duas abas), a segunda era recusada e a resposta dela apagava o
  cookie bom no navegador — o jogador caía para fora da conta sem ter
  clicado em sair. Agora a troca encurta a validade do token antigo para
  uma graça de 60 segundos: as requisições concorrentes restauram
  normalmente (e recebem o token novo), e o antigo morre sozinho em seguida.
  Sair da conta e sessão inválida continuam revogando na hora.
- Reproduzido antes/depois por HTTP em `tests/test_beta67_audit.py`
  (restauração concorrente com o token antigo: antes 401, depois 200;
  token expirado volta a dar 401; logout revoga na hora).

# Capybara Chess Beta 0.9.0-beta.66

## Revisão contínua: bugs profundos (código promocional sem apagar compra concorrente)

- **Resgatar o código de liberação total não apaga mais uma compra feita
  na mesma hora:** o ramo `unlock_all` do `/redeem_promo` gravava o
  inventário e o saldo absolutos a partir da leitura inicial. Com o banco
  PostgreSQL configurado, este endpoint usa a trava global e a compra usa
  a trava por escopo da conta — as duas não se serializam: uma compra
  entre a leitura e a escrita era apagada (item pago sumia do inventário
  e o débito voltava, como se a compra fosse de graça). Agora a escrita
  só vale sobre os valores lidos (`coins` + `inventory`); sem casar, o
  endpoint relê a linha atual, refaz a união do inventário e preserva a
  variação de saldo concorrente sobre o valor do código.
- Reproduzido antes/depois na sequência exata de SQL e com compra
  concorrente injetada entre leitura e escrita em
  `tests/test_beta66_audit.py`.

# Capybara Chess Beta 0.9.0-beta.65

## Revisão contínua: bugs profundos (rating e missões sem corrida entre partidas)

- **Duas partidas terminando juntas não perdem mais variação de rating:**
  a liquidação de rating (online, Bermuda e do bot) gravava o valor
  absoluto calculado da leitura inicial, sem guarda. Com o banco
  PostgreSQL configurado, duas partidas do mesmo jogador encerrando na
  mesma hora (duas abas/celular) liam o mesmo rating e a segunda escrita
  apagava a primeira — a vitória sumia e o contador de calibração não
  avançava. Agora cada escrita só vale sobre a linha lida
  (`rating` + `calib2_games`); se outra liquidação passou no meio, a
  função relê a linha atual e recalcula sobre ela. A simulação dos bots
  também grava guardada pelo rating inicial de cada bot.
- **Progresso de missão soma as duas partidas:** o progresso era
  lido-e-gravado absoluto sob a trava de cada partida — duas partidas
  terminando juntas perdiam um incremento (e podiam registrar a mesma
  conquista duas vezes). Agora a escrita é guardada pelo progresso lido
  e só registra a conquista uma vez; a lista de missões (recorde de
  rating) ganhou a mesma guarda.
- **Pedido de voltar-lance não renasce em partida encerrada:** pedir,
  cancelar e recusar o voltar-lance gravavam sem conferir que a partida
  continuava ativa. Agora exigem `status = 'active'`, como os demais
  fins de partida desde a Beta 57.
- Reproduzido antes/depois na sequência exata de SQL (com liquidação
  externa injetada entre leitura e escrita) em
  `tests/test_beta65_audit.py`.

# Capybara Chess Beta 0.9.0-beta.64

## Revisão contínua: bugs profundos (saldo e inventário sem corrida no PostgreSQL)

- **Presente não sai mais de graça quando o saldo acaba no meio:** enviar
  presente debitava o remetente sem conferir se o débito tinha valido.
  Com o banco PostgreSQL configurado, um gasto concorrente (comprar na
  loja na mesma hora) podia zerar o saldo entre a leitura e o débito — o
  presente era criado mesmo sem pagamento. Agora o débito precisa valer
  (`rowcount == 1`); senão, nada é criado e o saldo não mexe.
- **Troca de nome não deixa mais saldo negativo:** a troca de nome
  debitava as 100 moedas sem guarda de saldo. Na mesma corrida, o nome
  trocava e o saldo ia abaixo de zero. Agora o débito exige saldo
  (`coins >= ?`) e é conferido antes de valer.
- **Código promocional de moedas soma em cima do saldo atual:** o prêmio
  era gravado como valor absoluto lido antes; um gasto feito na mesma
  hora era apagado (a compra saía de graça). Agora o crédito é atômico
  (`coins + ?`), somando ao saldo que estiver valendo.
- **Aceitar presente reivindica antes de entregar o item:** antes, o
  item entrava no inventário antes da confirmação de que o presente
  ainda estava pendente — um presente já respondido por outro caminho
  podia entregar o item de novo. Agora a entrega só acontece com o
  aceite reivindicado, como já acontecia na recusa e no estorno.
- **Inventário protegido contra sobrescrita:** aceitar presente e
  resgatar missão usam agora a mesma trava por conta que a compra da
  loja. Antes (com o PostgreSQL), a trava geral desses fluxos não
  bloqueava a compra, e um podia apagar o item recém-comprado/
  recém-ganho do outro. No SQLite o comportamento é o mesmo de antes.
- Reproduzido antes/depois na sequência de SQL e por HTTP em
  `tests/test_beta64_audit.py`.

# Capybara Chess Beta 0.9.0-beta.63

## Revisão contínua: bugs profundos (dica segura e fim de partida guardado)

- **A dica (botão H / dica no treino) só vale na sua própria partida de
  treino:** antes, o `/bot_move` aceitava qualquer posição enviada pelo
  navegador, então qualquer conta logada podia pedir ao motor o melhor
  lance de qualquer posição — inclusive copiada de uma partida ranqueada
  em andamento, olhando a tela do adversário. Agora o navegador manda só
  o número da partida; o servidor confere se é a sua partida contra o
  bot, sem valer rating, ativa e na sua vez, e calcula a dica a partir
  da posição guardada no servidor. Reproduzido antes/depois em
  `tests/test_beta63_audit.py` (posição arbitrária recusada; dica no
  treino continua funcionando).
- **Entrar na fila ranqueada não liquida mais a partida anterior com a
  posição velha:** a desistência automática ao entrar na fila só guardava
  o status da partida. Se o adversário jogasse um lance no meio (corrida
  possível com o banco PostgreSQL), a regra do empate contra rei pelado
  era avaliada na posição de antes do lance e o rating saía errado.
  Agora o encerramento exige também o mesmo `last_move_time` lido, como
  nos demais fins desde a Beta 57.
- **Restaurar partida não cria mais partida travada no mate:** se o lance
  do bot que estava pendente na hora da restauração dava xeque-mate
  (ex.: o clássico f3/e5/g4/Qh4), a partida restaurada nascia ativa numa
  posição terminal, sem lance legal. O restore agora recusa com "A
  partida já terminou", como já fazia quando a posição salva já estava
  encerrada. Mesma classe do bug corrigido na Beta 53.

# Capybara Chess Beta 0.9.0-beta.62

## Revisão contínua: bugs profundos (partida ativa duplicada por link e fila)

- **Entrar pelo link do desafio já em outra partida não cria mais uma
  segunda partida ativa:** o `/game/<id>/join` era o único caminho online
  que ativava a partida sem conferir partida ativa (desafio direto, clube
  e revanche já recusavam). Reproduzido em `tests/test_beta62_audit.py`:
  quem já estava numa partida entrava pelo link de outra e ficava com
  duas ativas ao mesmo tempo. Agora o join recusa com "Um dos jogadores
  já está em uma partida ativa" — vale para o entrante e para o criador —
  e a partida do link continua esperando para quando a atual acabar.
- **A busca de partida ranqueada não pareia mais quem já está jogando:**
  a fila excluía o adversário em partida ativa, mas não conferia o próprio
  jogador. Quem enfileirava e entrava numa partida por outro caminho
  continuava na fila; o próximo poll criava uma segunda partida ativa.
  Agora o poll só pareia quando o próprio jogador não está em partida
  PvP ativa (a vaga continua na fila para quando a partida acabar).
- **Reiniciar a conta agora também limpa os abandonos do dia:** a tabela
  `game_aborts` faltava na limpeza do reset (a exclusão já limpava) e a
  contagem diária de abandonos sobrevivia a um reinício completo.

# Capybara Chess Beta 0.9.0-beta.61

## Revisão contínua: bugs profundos (reset e trava de criação)

- **Reiniciar ou excluir a conta agora apaga também os Estudos resolvidos:**
  a tabela `study_solved` faltava nas listas de limpeza do reset e da
  exclusão. Depois de reiniciar a conta, o próximo sync de Estudos
  recalculava as missões a partir das linhas sobreviventes: missões já
  resgatadas completavam de novo e pagavam as moedas outra vez, a cada
  reset. E quem excluía a conta deixava o progresso para trás — uma conta
  nova com o mesmo nome herdava os problemas resolvidos e as missões
  completas. Reproduzido por HTTP em `tests/test_beta61_audit.py` e
  corrigido nas duas listas (no reset também entram as mensagens de clube,
  os desafios de clube abertos e os recados de partida, que tinham o mesmo
  problema).
- **Criar partida agora trava por jogador, não por partida nova:** a
  conferência "no máximo 3 partidas ativas" do `/game/create` rodava sob
  uma trava com o id da partida que estava sendo criada — trava que
  ninguém mais toma. No banco PostgreSQL, dois cliques rápidos podiam
  passar dos 3 jogos ativos ao mesmo tempo (no SQLite a trava de escrita
  escondia o problema). A trava passou a ser a mesma do restaurar partida:
  por usuário.

# Capybara Chess Beta 0.9.0-beta.60

## Revisão contínua: bugs profundos (revanche e restauração duplicadas)

- **Aceitar revanche já em outra partida não cria mais uma segunda
  partida ativa:** o aceite de revanche era o único caminho que criava
  partida entre jogadores sem conferir partida ativa (o aceite de desafio
  direto já conferia). Reproduzido em `tests/test_beta60_audit.py`: aceitar
  uma revanche com outra partida ativa em andamento respondia sucesso e
  colocava o jogador em duas partidas ao mesmo tempo. Agora o aceite
  recusa com "Um dos jogadores já está em uma partida ativa" e o pedido
  continua pendente para aceitar quando a partida acabar.
- **Pedidos de revanche cruzados não criam mais duas partidas do mesmo
  par:** a trava do aceite era por pedido; com os dois pedidos pendentes
  (cada um pediu revanche), aceitar os dois criava duas partidas ativas
  para o mesmo par. A trava agora é pelo par de jogadores, a conferência
  de partida ativa roda dentro dela e a gravação final só vale sobre o
  pedido ainda pendente (com rollback da partida criada se outro caminho
  já respondeu).
- **Restaurar partida com duplo toque não duplica mais:** o
  `/game/restore` conferia "já tem partida ativa" e inseria a nova sem
  trava — dois envios simultâneos (duplo toque, retry em rede ruim)
  passavam os dois e criavam duas partidas restauradas. Agora o lance do
  bot é calculado fora da transação e a conferência é refeita sob trava
  por usuário, junto da inserção: o segundo envio recebe "Você já tem uma
  partida em andamento".
- **Precache do app instalado volta a funcionar:** a lista de arquivos do
  service worker ficou presa na versão `beta54` desde a Beta 54, então os
  arquivos pré-carregados nunca eram os que o jogo novo pedia — a cópia
  offline do jogo nunca era montada de verdade na instalação. As versões
  do precache agora acompanham as do jogo, com teste comparando os dois
  para não voltar a acontecer.

# Capybara Chess Beta 0.9.0-beta.59

## Revisão contínua: bugs profundos (respostas simultâneas fora da trava)

- **Aceitar e recusar um pedido de amizade ao mesmo tempo não apaga mais a
  amizade:** o `/friends/respond` era a única resposta sem trava — lia o
  pedido pendente e depois aceitava ou recusava sem guarda. Duplo toque ou
  duas abas ao mesmo tempo: os dois liam "pendente", um aceitava e o outro
  apagava a linha recém-aceita, os dois com resposta de sucesso. Reproduzido
  na sequência exata de SQL (`tests/test_beta59_audit.py`). Agora a resposta
  roda em transação (serializa também no PostgreSQL) e aceitar/recusar só
  valem sobre o pedido ainda pendente, com a segunda resposta recebendo
  "Pedido já respondido".
- **Mesma guarda nos caminhos irmãos:** o aceite de desafio direto agora só
  grava sobre convite ainda pendente (com rollback da partida criada se
  outro caminho já respondeu, como o aceite de clube já fazia), e o estorno
  de moedas do presente — na varredura de expirados e nos ramos de recusar,
  expirar ou já possuir o item — só sai quando a atualização reivindicou o
  presente de verdade, nunca duas vezes.
- Conferido e OK nesta rodada: o cadastro contra nome duplicado só com
  caixa diferente já está protegido pelo índice único em `LOWER(username)`
  (o segundo cadastro simultâneo é rejeitado com "já está em uso").

# Capybara Chess Beta 0.9.0-beta.58

## Revisão contínua: bugs profundos (tradutor PostgreSQL incompleto)

- **A busca de jogadores não vai mais quebrar com HTTP 500 quando o
  PostgreSQL for configurado:** a busca usa
  `LIKE ? ESCAPE '\' COLLATE NOCASE`, e o tradutor de SQL para o
  PostgreSQL só conhecia a forma de igualdade (`coluna = ? COLLATE
  NOCASE`) — a forma com LIKE passava intacta e o banco responderia que
  a collation "nocase" não existe. Reproduzido direto no tradutor
  (`tests/test_beta58_audit.py`, mesma classe do bug de `julianday` da
  Beta 54). Agora o LIKE com COLLATE vira `LOWER()` dos dois lados,
  mantendo o ESCAPE — mesmo comportamento de hoje no SQLite.
- **MAX escalar traduzido por simetria:** `MAX(a, b)` com dois
  argumentos é função escalar no SQLite e não existe no PostgreSQL
  (lá MAX é agregado). O MIN escalar já era traduzido para LEAST; o
  MAX agora vira GREATEST. Agregados de um argumento ficam intactos.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste
  novo (`tests/test_beta58_audit.py`: tradução do LIKE/COLLATE e do MAX
  escalar, agregados intactos e busca funcionando no SQLite).

# Capybara Chess Beta 0.9.0-beta.57

## Revisão contínua: bugs profundos (corrida entre o poll e o fim da partida)

- **Uma partida só encerra (e só paga) uma vez, mesmo com dois pedidos ao
  mesmo tempo:** os fins de partida (desistir, reivindicar empate ou
  tempo, aceitar empate, jogar o lance, voltar lance) tomam uma trava por
  partida, mas a consulta de estado que o adversário faz a cada 800 ms não
  toma essa trava — ela mesma pode liquidar o tempo estourado. No
  PostgreSQL, um poll podia liquidar o timeout entre a leitura e a
  gravação de uma desistência simultânea: a desistência sobrescrevia o
  fim já liquidado e pagava moedas para os dois vencedores (o do tempo e
  o da desistência), com rating de um e resultado mostrado de outro.
  Reproduzido na sequência exata de SQL (`tests/test_beta57_audit.py`).
  Agora todo UPDATE que encerra ou altera a partida exige que ela
  continue ativa e intocada desde a leitura (guarda de status +
  `last_move_time`, conferidos com `rowcount`): se outro caminho já
  encerrou, nada liquida de novo e a resposta mostra o estado verdadeiro.
  A desistência automática ao entrar na fila e o aborto manual (que
  consumia a cota diária) seguem a mesma regra.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste
  novo (`tests/test_beta57_audit.py`: reprodução da sequência antiga,
  guardas estruturais e fluxos normais liquidando uma única vez).

# Capybara Chess Beta 0.9.0-beta.56

## Revisão contínua: bugs profundos (pareamento da fila ranqueada)

- **O mesmo jogador não entra mais em duas partidas ranqueadas ao
  mesmo tempo:** ao entrar na fila, o servidor lia o adversário
  esperando e criava a partida sem reivindicar a vaga dele antes. A
  consulta de estado (poll) pareia jogadores que já estão na fila por
  outro caminho, sem a mesma trava; no PostgreSQL, os dois podiam
  parear o mesmo adversário no mesmo instante — ele acabava em duas
  partidas ativas, uma delas órfã esperando um lance que nunca viria.
  Agora a vaga do adversário é reivindicada atomicamente antes de a
  partida existir; se outro caminho já pareou com ele, quem entrou
  volta para a fila esperando, sem partida duplicada.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste
  novo (`tests/test_beta56_audit.py`: fluxo normal de pareamento,
  concorrência entre joins e poll, e a guarda atômica no código).

# Capybara Chess Beta 0.9.0-beta.55

## Revisão contínua: bugs profundos (desistência e relógio no lance)

- **Desistir contra bot com rei pelado agora empata de verdade:** o
  `/resign` era o único fim de partida que ainda montava o tabuleiro pelo
  histórico de forma estrita. Se o histórico gravado divergisse da posição
  (dado antigo, gravação interrompida), a verificação de "o adversário tem
  como dar mate?" era pulada e a desistência liquidava como derrota para o
  bot — rating, missões e moedas errados. Agora usa a posição atual, como
  nos demais fins desde a Beta 52.
- **Empate por desistência ou por tempo estourado no lance paga as moedas
  do empate:** a Beta 53 corrigiu a vitória por tempo contra o bot no
  `/state` e no `/claim_timeout`, mas dois caminhos ficaram sem pagar:
  desistir contra bot com rei pelado (empate) e estourar o próprio relógio
  ao jogar o lance contra bot com rei pelado (empate por material
  insuficiente). Os dois agora pagam as moedas do empate, e as respostas
  trazem `earned_coins`.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta55_audit.py`, com os dois caminhos reproduzidos antes
  da correção).

# Capybara Chess Beta 0.9.0-beta.54

## Revisão contínua: bugs profundos (corrida do relógio e PostgreSQL)

- **Lance jogado no limite do relógio não é mais atropelado pelo
  adversário:** quando um jogador jogava bem no fim do tempo (dentro da
  graça de meio segundo), a consulta de estado do adversário podia, ao
  mesmo tempo, decretar a vitória por tempo usando a leitura antiga —
  o lance entrava no banco, mas a partida terminava como derrota no
  relógio e o rating liquidava errado. O mesmo valia para o aborto
  automático do primeiro lance: um poll antigo podia abortar a partida
  logo depois de o primeiro lance ser gravado. Agora esses encerramentos
  só valem se a partida não mudou desde a leitura; se mudou, nada
  liquida e a tela mostra o estado verdadeiro.
- **Fila ranqueada pronta para o PostgreSQL:** a tradução do banco para
  PostgreSQL convertia o cálculo de tempo da fila só num formato; a
  fila usa outro e quebraria com erro interno assim que a
  `DATABASE_URL` for configurada. Corrigido para os dois formatos
  (minutos e segundos).
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta54_audit.py`, com as corridas reproduzidas com threads
  antes da correção).

# Capybara Chess Beta 0.9.0-beta.53

## Revisão contínua: bugs profundos (resgate do bot e vitória por tempo)

- **Partida encerrada pelo lance de resgate do bot agora termina de
  verdade:** quando o bot ficava parado (servidor reiniciando, motor
  ocupado) e jogava na consulta de estado, um lance de resgate que dava
  mate/afogamento gravava a posição mas mantinha a partida "ativa" para
  sempre: nada era liquidado (moedas, missões, rating) e o jogo travava
  numa posição terminal. Agora esse lance encerra a partida com a
  liquidação normal, uma única vez.
- **Vitória porque o relógio do bot acabou paga as moedas:** ao flagrar o
  bot na consulta de estado ou ao reivindicar o tempo, as missões e o
  rating liquidavam, mas as moedas da vitória (e a contagem do selo do
  bot) não eram pagas, diferente do fim normal pelo lance. Corrigido nos
  dois caminhos, dos dois lados do tabuleiro.
- **Cancelar empate contra o bot não propõe mais empate:** a proposta de
  empate ao bot ignorava a ação enviada; um "cancelar" avaliava uma
  proposta nova e podia até aceitar, encerrando a partida como empate
  quando o jogador só queria cancelar. Agora só "propor" avalia a
  resposta do bot.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta53_audit.py`, com os três bugs reproduzidos antes da
  correção).

# Capybara Chess Beta 0.9.0-beta.52

## Revisão contínua: bugs profundos (rating ranqueado e partida travada)

- **Rating online ranqueado voltando a se mover:** a calibração obrigatória
  foi excluída do jogo, mas um portão antigo ficou na liquidação da partida
  ranqueada. Como a calibração desligada nunca marcava a conta como
  calibrada, toda conta nova terminava partidas ranqueadas com o rating
  congelado em 400 (o vencedor ganhava moedas, mas nenhum dos dois mudava
  de rating). Agora toda partida ranqueada liquida dos dois lados desde a
  primeira: quem vence sobe, quem perde desce, com os ajustes grandes do
  começo. Contas antigas são marcadas automaticamente na subida do servidor
  (a base da 2ª calibração é o rating que cada uma já tem), contas novas por
  senha ou por Google já nascem prontas, e o cadastro pelo Google também
  passa a começar em 400 como o cadastro por senha.
- **Partida com registro danificado não trava mais:** se o histórico de
  lances gravado divergir da posição (dado antigo, gravação interrompida),
  jogar, reivindicar empate/tempo e propor empate ao bot respondiam erro
  interno e a partida travava. Agora esses caminhos usam a posição atual e
  seguem jogando; voltar lance com registro inconsistente avisa em vez de
  erro interno, sem gravar nada errado.
- **Abandonar entrando na fila não premia quem está sem material de mate:**
  sair de uma partida online direto para a fila ranqueada encerrava a
  partida como desistência com vitória do adversário, mesmo contra um rei
  pelado sem como dar mate. Agora segue a mesma regra da desistência
  normal: empate.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta52_audit.py`, com os três bugs reproduzidos antes da
  correção).

# Capybara Chess Beta 0.9.0-beta.51

## Revisão contínua: rankings sem empilhar nem rolar a tela

- **Ranking clássico calmo:** uma consulta por vez (o timer de 15 segundos
  e o botão Atualizar não empilham pedidos em rede lenta), a tela só rola
  até a sua linha na primeira vez que cada modo carrega — antes rolava a
  cada 15 segundos e tirava a leitura do lugar — e uma falha de conexão
  não apaga o ranking já exibido.
- **Ranking online com uma consulta por vez:** mesmo cuidado, para o timer
  e o botão Atualizar não empilharem pedidos em rede lenta.
- **Fila ranqueada em segundo plano:** a busca de 2 segundos pausa com a
  aba escondida, como os outros polls; ao voltar, continua de onde parou
  (e entra de novo na fila se a vaga tiver expirado).
- **Botão de copiar link no seu idioma:** depois de copiar, o texto do
  botão voltava sempre em português; agora volta no idioma escolhido.
- **Mais textos no seu idioma:** bio atualizada, preparar/salvar a foto de
  perfil, as três confirmações de reiniciar a conta (com os textos dos
  botões), "Complete a missão" na loja, os avisos de coletar/resgatar
  recompensa e o botão Copiar do e-mail de suporte — antes saíam em
  português mesmo com outro idioma escolhido.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta51_audit.py`).

# Capybara Chess Beta 0.9.0-beta.50

## Revisão contínua: listas sem piscar e mais textos traduzidos

- **Partidas de amigos ao vivo sem redesenhar à toa:** a lista só é
  reconstruída quando algo muda de verdade; antes os botões Assistir eram
  destruídos a cada 15 segundos mesmo sem mudança nenhuma. Consulta com a
  aba escondida não roda, e erro de atualização não apaga a lista exibida.
- **Ranking online sem piscar:** o "carregando" só aparece na primeira vez;
  a atualização automática de 15 segundos mantém a lista na tela, e uma
  falha de conexão não apaga o ranking já mostrado.
- **Menos consultas em segundo plano:** a busca de desafios diretos (8 s) e
  o chat de amigo (4 s) pausam com a aba escondida, como os outros polls.
- **Textos traduzidos nos 7 idiomas:** título da conversa com amigo, aviso
  de desafio direto recebido, status e botão do vínculo com o Google, e os
  avisos de carregando/erro do ranking online — antes saíam em português.
- **Botão Rever sem símbolo:** saiu o glifo de reprodução do botão no
  histórico; ficou só a palavra, como nas demais telas.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta50_audit.py`).

# Capybara Chess Beta 0.9.0-beta.49

## Revisão contínua: alertas de conta, loja e clubes traduzidos

- **Alertas nos 7 idiomas:** os avisos que o próprio aplicativo monta
  (criar conta, entrar, conta reiniciada, vínculo do Google, comprar e
  equipar item, código promocional, criar partida e link de desafio,
  copiar link, abrir partida, avaliar, clubes e os erros de conexão)
  agora aparecem no idioma escolhido. Antes saíam em português mesmo
  com outro idioma selecionado. As mensagens que vêm do servidor
  continuam em português por enquanto (pendência registrada).
- **Botões sem glifo:** saiu o símbolo de menu dos botões de Estudos
  (ficou só a palavra) e o botão de opções da revisão virou desenho
  SVG com três linhas, com o mesmo rótulo acessível de antes.
- **Relógio de Estudos:** com a aba escondida, o temporizador não
  reancora mais a cada 5 segundos à toa.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta49_audit.py`).

# Capybara Chess Beta 0.9.0-beta.48

## Revisão contínua: primeiro lance sem consulta duplicada e alertas traduzidos

- **Primeiro lance mais leve no online:** o poll principal da partida
  (800 ms) agora também atualiza a contagem/aborto do primeiro lance, e o
  poll próprio dele (4 s) não busca o mesmo endereço enquanto o principal
  estiver ativo. Uma consulta a menos a cada 4 s no começo da partida.
- **Alertas da partida nos 7 idiomas:** lance ilegal, pré-lance inválido,
  lance rejeitado pelo servidor, pedido recusado/enviado, empate ainda não
  reivindicável, bot recusando empate e os erros de conexão de
  voltar-lance/empate/desistência agora aparecem no idioma escolhido. O
  aviso de lance ilegal traduz por dentro, então vale para todo chamador.
- **Estudos sem símbolos decorativos nos botões:** saíram a setinha, o
  menu em glifo e a seta de voltar dos textos; os botões ficam só com a
  palavra (os símbolos das peças continuam).
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta48_audit.py`).

# Capybara Chess Beta 0.9.0-beta.47

## Revisão contínua: alertas traduzidos, PvP mais leve e presença firme

- **Alertas traduzidos nos 7 idiomas:** os avisos de voltar-lance e empate
  (aceitou/recusou, lance desfeito, "Aguardando…" e o aviso de proposta de
  empate) apareciam só em português mesmo com outro idioma escolhido.
- **Partida online mais leve:** enquanto o poll principal busca o estado a
  cada 800 ms (vez do adversário), o poll de voltar-lance/empate não busca
  o mesmo endereço de novo — ele atualiza as barras com a resposta que já
  veio. Uma consulta a menos a cada 2 s durante a partida.
- **Amigo online sem piscar:** a janela de presença era igual ao intervalo
  do ping (45 s), então qualquer atraso mostrava offline. Agora a janela é
  de 90 s.
- **Menos gasto à toa:** removido um timer de 600 ms da imersão que acordava
  o celular sem ter mais efeito visual nenhum; a busca do primeiro lance
  também não consulta com a aba escondida.
- **Servidor mais leve:** a consulta de notificações não abre mais uma
  escrita no banco a cada minuto — a varredura de itens expirados roda no
  máximo 1× por minuto no servidor.
- Código comentado, requisitos atualizados (`REQUISITOS.md`) e teste novo
  (`tests/test_beta47_audit.py`).

# Capybara Chess Beta 0.9.0-beta.46

## Base nova enviada por Gabriel

- **Puzzle do dia** no menu de Estudos: mesmo puzzle para todos no dia,
  com marca de resolvido.
- **Ideias dos gambitos traduzidas** para espanhol, francês, russo,
  alemão e hindi (registrado no gerador).
- **Testes Node no CI** e auditoria automática dos dados dos gambitos.
- Versão interna alinhada para 0.9.0-beta.46 (o ZIP veio com 45).
- Pendências registradas em `MELHORIAS_B46.md`.

# Capybara Chess Beta 0.9.0-beta.45

## Junção com a auditoria de gambitos enviada por Gabriel

- **Lance alternativo aceito nos exercícios de gambito:** se outro lance
  fica a no máximo 40 centipeões do melhor (motor do servidor), vale.
  Mate equivalente também vale; motor indisponível nunca aceita no escuro.
- **Um lance decisivo por exercício:** a resposta do adversário é
  mostrada, não cobrada.
- **Revelar a resposta não conta** como resolvido (gambitos e puzzles),
  então não infla progresso nem missões.
- Resposta atrasada do motor é descartada ao trocar de exercício e o
  tabuleiro trava após resolver.
- Auditoria completa em `AUDITORIA_BETA37.md`; teste do juiz em
  `tests/gambit_judge_test.js` (9 casos). Tudo sobre a Beta 44, sem
  perder nenhuma atualização dela.

# Capybara Chess Beta 0.9.0-beta.44

## Revisão contínua: fluidez e zero emojis como ícone

- **Sem emojis na tela:** saíram os símbolos de raio, brilho, estrela,
  ampulheta e cronômetro que ainda apareciam como ícone. Ritmos agora só
  mostram o número (1+0, 10+0...), o brilho do presente e a estrela das
  missões são desenhos SVG, e pausar/reproduzir a revisão também.
- **Telas principais traduzidas nos 7 idiomas:** Iniciar Partida Contra
  Bot, Gerar Link de Desafio Direto, Partida Concluída, Jogar Revanche,
  Cancelar proposta de empate, Foto de perfil atualizada e Copiado —
  antes apareciam em português mesmo com outro idioma escolhido.
- **Fluidez:** o timer do ranking desliga ao sair de Ranks (antes
  consultava para sempre); chat e notificações só redesenham quando o
  conteúdo muda (quem está lendo não perde a rolagem); a espera do link
  de desafio não empilha consultas em rede lenta.
- **Pós-jogo no celular:** os controles ficam fixos na base da tela, no
  mesmo lugar da barra de partida — Voltar ao Menu visível sem rolar.
- **Servidor:** o resgate do bot ganhou trava para dois celulares não
  jogarem o lance do bot ao mesmo tempo; análise de partida longa agora
  cabe em ~40 segundos em vez de estourar o tempo do servidor; a fila
  ranqueada faz menos escritas por consulta; índices novos para limpeza
  e buscas; boot sem ler todas as senhas.
- Código comentado e requisitos atualizados (`REQUISITOS.md`).

# Capybara Chess Beta 0.9.0-beta.43

## Tempo personalizado

- **Personalizado no ritmo de jogo:** você decide os segundos iniciais
  (10 s a 2 horas) e o acréscimo por lance (0 a 60 s), e aperta Usar.
- Vale para bot, Bermuda, online, link e desafios; o servidor valida
  os limites.
- Código comentado e requisitos atualizados.

# Capybara Chess Beta 0.9.0-beta.42

## Sugestões do Erick

- **Recompensa a cada 100 de rating recorde:** missões de 500 até 2000,
  de 100 em 100, pagando moedas. Cair depois não perde a conquista.
- **Missões contra o tempo:** resolver 1, 5, 10, 25 e 50 problemas de
  Estudos em até 15 segundos cada.
- **Peças do perdedor caem** ao terminar a partida, como batendo na mesa
  (respeita reduzir movimento).
- Código comentado e requisitos atualizados.

# Capybara Chess Beta 0.9.0-beta.41

## Bot não fica mais parado

- **Resgate do bot:** se a vez é do bot e ele está parado há mais de
  7 segundos (requisição perdida, motor ocupado ou servidor que
  reiniciou no meio), ele joga na próxima consulta de estado, que o
  celular já faz a cada 800 ms. O relógio dele não cai mais até zerar
  sem mover, e o desconto da parada é limitado.
- Código comentado e requisitos atualizados.

# Capybara Chess Beta 0.9.0-beta.40

## Menu pós-partida e análise mais precisa

- **Voltar ao Menu primeiro e grande** ao terminar a partida, antes de
  Revisar/Próxima/Revanche, para aparecer sem rolar a tela.
- **Stockfish mais forte na análise:** 0,6 s por posição (era 0,25 s),
  MultiPV=5 (era 3), Hash 128 e 2 threads.
- **Precisão pela fórmula pública do Lichess**, média ponderada pela
  volatilidade da posição e sem lances de teoria na média.
- Cache de análise antigo invalidado (precision_version 4): partidas já
  analisadas são reanalisadas com o cálculo novo.
- Código comentado e requisitos atualizados.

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
- Dica da Capivara Carinhosa (tecla H ou botão Dica): destaca o melhor lance. Só em treino contra bot, sem rating e fora do Bermuda, para o motor não ajudar partida que vale rating.
- Tela de partida mais limpa: sem botão de voltar duplicado, sem caixas vazias, sem emojis nas mensagens; abertura em uma linha discreta.
- Lobby: ícones SVG consistentes na barra lateral e no cabeçalho; cabeçalho numa linha só no celular.

## Beta 33 (setas retas, ameaças e traduções)

- Setas do motor (replay) e setas desenhadas com o botão direito: agora são retas e alinhadas às casas reais do tabuleiro. A cabeça é um triângulo na direção da linha, em vez de um marcador com escala fixa.
- Nova função: Ameaças (tecla T). Mostra em vermelho as suas peças que o adversário pode capturar agora. Cálculo local, sem motor.
- Traduções: todas as frases novas (dica, foco, ameaças, mensagens de empate, pedido de desfazer e tempo esgotado) em português, inglês, espanhol, francês, russo, alemão e hindi.

## Beta 46 (Puzzle do dia, traduções dos gambitos e testes no CI)

- Puzzle do dia: cartão no menu de Estudos, mesmo puzzle para todos no mesmo dia.
- Ideias dos 10 gambitos traduzidas para es, fr, ru, de e hi (gerador e dados).
- Testes Node no CI: gambit_judge_test, gambit_data_test, daily_puzzle_test.
- Documentos: COMPARACAO_B37_B45.md e MELHORIAS_B46.md.

