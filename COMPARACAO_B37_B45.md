# Comparação: Beta 37 (entregue por mim) x Beta 45 (enviada por você)

## Veredito

**A Beta 45 é melhor.** Ela contém tudo que entreguei na Beta 37 e acrescenta mais trabalho por cima.
Não encontrei nada da Beta 37 que esteja ausente ou pior na Beta 45. Verifiquei:

| Item da Beta 37 | Na Beta 45 |
|---|---|
| Juiz de lances alternativos dos gambitos (`judgeGambitAlternative`) | presente |
| Token contra resposta atrasada (`exerciseToken`) | presente |
| Revelar não conta como resolvido (gambitos e puzzles) | presente |
| Mate equivalente aceito | presente |
| Traduções de dica, alternativo e revisado (7 idiomas) | presente |
| `AUDITORIA_BETA37.md` e `tests/gambit_judge_test.js` | presentes |
| Rota `/analysis/position` usada pelo juiz | presente (tolerância de análise subiu de 0,35 s para 0,6 s) |

## O que a Beta 45 acrescenta (e a Beta 37 não tinha)

- Oito novos testes de fluxo (`test_beta37` a `test_beta44`), cobrindo fluidez, i18n, menu, resgate de bots, tempo personalizado e uma auditoria.
- Política "sem emoji" aplicada em toda a interface, inclusive os ícones dos estudos (SVG no lugar de emoji).
- Missões de velocidade nos puzzles (`fast_ids`: resolver em até 15 s).
- Documentação de produto: `REQUISITOS.md`, `PROGRESSO.md`, `MELHORIAS.md`, `ARCHITECTURE.md`, `DOCUMENTATION.md`, `PLAYSTORE.md`.
- Pastas `deployment/` e `playstore/`.
- Melhorias visuais e de desempenho: painéis que não redesenham à toa, timer do ranking que para fora da aba, pós-jogo fixo na base do celular.
- Remoção do fluxo de calibração contra bots (você já tinha decidido isso).

## O que eu não consigo garantir

- Não rodei a suíte do servidor (faltam python-chess, authlib e Stockfish aqui). A Beta 45 mexeu em `game.py` (controles de tempo, fila ranqueada e mensagens) e isso precisa de um teste de verdade antes do deploy.
- A Beta 45 manteve a lacuna de tradução do conteúdo dos gambitos (ideias e 100 variantes). A Beta 46 fecha só as ideias; as variantes continuam pendentes.

## Conclusão prática

Use a Beta 45 como base. A Beta 46 (este zip) é a Beta 45 com o Puzzle do dia, as ideias dos gambitos traduzidas e os testes Node no CI.
