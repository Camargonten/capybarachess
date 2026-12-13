# Auditoria Beta 37: lógica dos estudos de gambitos (e puzzles)

## Bugs corrigidos

1. **Lances alternativos nos exercícios de gambito.** Antes só o lance da linha valia. Agora, se o aluno joga outro lance,
   o motor do servidor (`/analysis/position`) avalia a posição antes e depois do lance. Aceita se a avaliação fica a no
   máximo 40 centipeões do melhor lance. Duas vitórias forçadas (mate a favor de quem joga) valem igual. Se o motor
   estiver indisponível, o lance é recusado (nunca aceito no escuro). Código: `judgeGambitAlternative`, `whiteScore`.
2. **Um lance decisivo por exercício.** Antes o aluno precisava achar também a continuação da linha, que não tem
   alternativa. Agora o exercício pede o lance da posição. A resposta do adversário é mostrada, não cobrada.
   Código: `tryGambitMove`, `acceptExerciseMove`.
3. **Revelar a resposta inflava o progresso (gambitos e puzzles).** Se o aluno clicava em "Mostrar", via o lance,
   jogava e o exercício contava como resolvido e entrava nas missões. Agora um exercício revelado é marcado como
   revisado e não conta. Código: `acceptExerciseMove`, `completePuzzle`.
4. **Resposta atrasada do motor.** Se o aluno trocasse de exercício enquanto o motor respondia, a resposta antiga
   poderia marcar o exercício novo. Agora cada exercício tem um número (`exerciseToken`) e respostas de exercícios
   antigos são descartadas.
5. **Tabuleiro destravado após resolver.** Depois de um exercício resolvido, o tabuleiro fica travado até o próximo.
6. **Mate equivalente recusado.** Corrigido: duas vitórias forçadas são aceitas mesmo com mate em mais lances.

## Requisitos conferidos

| Requisito | Situação | Como foi conferido |
|---|---|---|
| 10 gambitos, 10 variantes cada, 50 exercícios cada, 500 no total | Atendido | Script Node sobre `capybara-gambits.js` |
| Lição com 4 ou 5 lances do jogador e uma nota por lance | Atendido | Script Node (notas pt e en) |
| Exercício com o lado certo para jogar e peça certa no lance inicial | Atendido | Script Node sobre os FENs |
| Variante de cada exercício bate com o bloco `first_exercise` | Atendido | Script Node |
| Posições únicas dentro de cada gambito | Atendido | Gerador e script Node |
| Posição repetida entre gambitos | Informativo | Danish (exercício 26) e Scotch (exercício 21) são a mesma posição por transposição |
| Sequências legais | Não conferido aqui | O gerador e `tests/test_gambits.py` usam python-chess, que não está instalado neste ambiente |
| Progresso sincronizado sem duplicar e missões de gambito | Não conferido aqui | `tests/test_gambits.py` precisa do servidor |
| Regra de aceitação do lance alternativo | Atendido | `tests/gambit_judge_test.js`, 9 casos passam |
| Textos novos (dica de lance, alternativo, revisado) nos 7 idiomas | Atendido | Chaves `reviewed`, `alternative` e `checking` em GAMBIT_TEXT |
| **Nomes dos gambitos nos 7 idiomas** | Atendido | Campo `names` do dado |
| **Ideias dos gambitos nos 7 idiomas** | **Pendente** | Só existem pt e en. Os outros idiomas caem no inglês |
| **Nomes e ideias das 100 variantes nos 7 idiomas** | **Pendente** | Só existem pt e en (~1.000 textos) |

## Limitações desta rodada

- Não foi possível rodar o fluxo completo do exercício no navegador: chess.js, python-chess e Stockfish não estão
  disponíveis aqui. Testei a regra de avaliação isoladamente, com um motor simulado.
- A tolerância de 40 centipeões depende da profundidade do motor (0,35 s, 3 linhas). Lances muito próximos podem
  ser aceitos ou recusados com alguma variação.
- Os dados dos gambitos não foram regenerados: o gerador exige python-chess.

## Próximos passos

1. Traduzir as ideias dos gambitos e as 100 variantes para es, fr, ru, de e hi.
2. Auditar `game.py` (tempo, empate, abandono, rating), que não entrou nesta rodada.
3. Rodar `tests/test_gambits.py` e a suíte completa em um ambiente com python-chess e Stockfish.
