# Melhorias: o que considerei e o que fiz

## Feitas nesta versão (Beta 46)

1. **Puzzle do dia.** Um cartão no menu de Estudos com o mesmo puzzle para todos no mesmo dia (pelo calendário local). Sem servidor: calcula pela data e reaproveita o fluxo normal de puzzle. Marca ✓ quando o puzzle do dia já foi resolvido. Testado: determinístico, cobre a lista inteira antes de repetir.
2. **Ideias dos gambitos traduzidas** para es, fr, ru, de e hi. Fica registrado no gerador (`IDEA_I18N`) para o próximo build não desfazer.
3. **Testes Node no CI.** `gambit_judge_test`, `gambit_data_test` e `daily_puzzle_test` rodam em cada deploy.
4. **Auditoria automática dos dados dos gambitos** (`gambit_data_test`): 500 exercícios, lado certo para jogar, peça certa no lance inicial, notas por lance.

## Pendentes que eu acho que devem existir

5. **Traduzir as 100 variantes** (nomes e ideias) para 5 idiomas: ~1.000 textos. Hoje o aluno vê português ou inglês nesses pontos. É a maior lacuna que sobrou.
6. **Rodar a suíte Python no CI** com python-chess e Stockfish (imagem Docker de teste). Hoje só o `node --check` e um teste Python rodam.
7. **Revisão espaçada de erros**: guardar as posições em que o jogador errou e repeti-las depois, como exercícios.
8. **Treino de finais** (rei e peão, torre contra peão): o jogo tem tática e abertura, mas nenhum treino de final.
9. **Cartão de resultado compartilhável** (imagem da partida com o placar e a abertura).
10. **Modo daltônico**: setas e ameaças usam verde/vermelho; uma paleta alternativa com azul e laranja resolve.
11. **Lembrete de pausa** após sessões longas (bem-estar, sem punir o jogador).
12. **Sequência do puzzle do dia**: contar dias seguidos resolvidos. Precisa guardar dados por conta, então fica para depois de decidir a política de privacidade.

## Descartadas (e por quê)

- **Análise de partida com barra de avaliação para todos**: já foi removida por decisão sua (PROGRESSO.md); recriar traria custo de memória no Render grátis.
- **Calibração contra bots**: você decidiu que não deve existir.
