# Capybara Chess — Requisitos (resumo do que o Gabriel pediu)

## Geral
- Mobile primeiro: menus claros, pouca informação na tela, sem explicações
  do que cada coisa faz. Configurações (foco/coordenadas/vibração/
  animações) ficam em Configurações, não na partida.
- Sessão e dados persistentes (PostgreSQL no Render, login lembrado).
- Botão de voltar ao menu sempre visível na partida.
- Nome/versão Beta; documento do que foi feito a cada versão
  (BETA_CHANGELOG.md); testes de todos os fluxos, do login a excluir conta.

## Partida
- Toque fluido: selecionar, recapturar e premove tocando na peça
  (sem arrastar); cancelar premove tocando na peça de novo, sem botão.
- Online: cor sempre aleatória (sem opção de escolher).
- Empate só reivindicável quando a posição realmente repetiu 3x / 50 lances.
- Capivara guia imersiva em momentos marcantes (primeiro mate dado/levado,
  primeira vitória, missão concluída), traduzida.
- 100 imersões animadas traduzidas nos 7 idiomas, desligáveis.

## Bots
- Grade de quadros 4x4 com foto, nome e rating, do maior pro menor,
  sem sobreposição e sem sumir ao escolher cor/ritmo. Um botão só.
- Calibração: aviso some ao concluir; foto de perfil de qualquer tamanho.

## Avaliação de partida (só no final, em Revisar partida)
- Stockfish real, barrinha lateral de vantagem, precisão calibrada.
- Ícone animado sobre a peça jogada, sem texto embaixo.
- Minerais pela dificuldade de achar o lance (raridade na vida real):
  livro (teoria), diamante rosa, diamante, diamante preto, rubi,
  esmeralda, ouro, cobre, ferro, carvão, pedra. Sem números, sem
  critério de sacrifício. Ícones são os minerais desenhados, não bolinhas.
- Seta do melhor lance da posição (brancas e pretas), centrada nas peças.
- Tudo traduzido nos 7 idiomas.

## Conta/loja/social
- Botões Atualizar atualizam de verdade; capas inteiras (3:1) no celular;
  abas de Configurações cada uma com sua função; sem marca antiga.
- Código ADM resgatável uma vez (primeira conta vira admin).
- Segurança: CSRF, sessões revogáveis, rate limit, sem vazamento de dados.
