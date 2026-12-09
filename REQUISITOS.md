# Capybara Chess — Requisitos auditados

Legenda: `[x]` atendido e auditado (com evidência), `[ ]` ainda falta
confirmar ou fazer. Atualizado na Beta 39 (2026-12-09).

## Geral e fluidez

- [x] Mobile primeiro, menus claros, pouca informação na tela e sem
  explicações do que cada coisa faz na partida. Evidência: prints do
  Gabriel e ajustes das Betas 23–36.
- [x] Foco/coordenadas/vibração/animações em Configurações, não na partida.
  Evidência: Beta 8, interruptores em Acessibilidade.
- [x] Botão de voltar ao menu visível na partida e no pós-jogo.
  Evidência: Beta 36, controles pós-jogo antes da notação.
- [x] Nome/versão Beta e documento do que foi feito a cada versão
  (`BETA_CHANGELOG.md`).
- [x] Testes automatizados dos fluxos principais, do login a excluir conta.
  Evidência: suíte em `tests/` (13 arquivos na Beta 36).
- [x] Polling online sem empilhar requisições em rede lenta.
  Evidência: Beta 37, trava de consulta em andamento no PvP e espectador.
- [x] Consulta de estado da partida sem reconstruir o tabuleiro duas vezes.
  Evidência: Beta 37, `game_state` reutiliza o tabuleiro montado.
- [x] Sem emojis no jogo: ícones da navegação em SVG desenhado e textos
  claros nas telas. Evidência: Beta 38 e `tests/test_beta38_no_emoji.py`.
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
  Falta: algumas frases raras de alerta ainda podem cair para português.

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
