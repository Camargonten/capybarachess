"""Beta 149 (frente avaliacao/minerais/livro): garfo silencioso
precificado por respostas na heuristica sem motor.

Reproduzido antes: Nc7 (garfo silencioso em Qa8 e Re8, sem xeque)
valia o material parado (50), ficava em 3o nos candidatos e saia
mineral "bom", enquanto o lance quieto Bb2, que jogava fora o
ganho, saia em 1o como "melhor". A heuristica so precificava
resposta forcada quando havia xeque (Beta 147); ameaca sem xeque
seguia sem preco. Agora candidato que ataca duas pecas de menor
para cima com ganho SEE-lite de pelo menos um peao e precificado
pela pior resposta legal (variante barata: material incremental,
captura seguinte SEE-lite limitada pela melhor contra-captura ou
promocao do adversario), com teto de 4 garfos por posicao.
DATABASE_PATH=/tmp/b149eval.db python3 tests/test_beta149_eval.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import chess  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_fork_threat, classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 15 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# --- Garfo silencioso ganha a troca --------------------------------
# Nc7 ataca Qa8 e Re8 sem xeque. A melhor defesa (Qb8, defendendo a
# torre e atacando o cavalo) ainda perde a troca: Nxe8 Qxe8.
# Material parado 50, valor real 50 + (500 - 320) = 230.
FEN_FORK = 'q3r2k/8/4N3/8/8/8/5PPP/2B2RK1 w - - 0 1'
board = chess.Board(FEN_FORK)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e6c7'
      and ev['candidates'][0]['cp'] == 230 and ev['cp'] == 230,
      'garfo silencioso e o melhor candidato ganhando a troca')
ctx = context_of(board, 'e6c7')
check(ctx.rank == 1 and classify_move(ctx) in (
    'excelente', 'brilhante', 'super_brilhante'),
    'garfo silencioso nao sai mais como lance comum')
ctx = context_of(board, 'c1b2')
check(ctx.rank == 2 and ctx.loss > 10
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'lance quieto que joga fora o garfo mostra a perda')
# Espelho das pretas: Nc2 ataca Qa1 e Re1, mesmo ganho invertido.
board_black = chess.Board(FEN_FORK).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e3c2'
      and ev['candidates'][0]['cp'] == -230 and ev['cp'] == -230,
      'espelho pretas: garfo silencioso ganha a troca')

# --- Helper direto: gatilho so com dois alvos reais ----------------
board = chess.Board(FEN_FORK)
board.push_uci('e6c7')
check(_quiet_fork_threat(board, True),
      'helper: dois alvos com ganho disparam o garfo')
board = chess.Board(FEN_FORK)
board.push_uci('c1b2')
check(not _quiet_fork_threat(board, True),
      'helper: lance quieto sem duplo ataque nao dispara')
check(not _quiet_fork_threat(chess.Board(), True),
      'helper: posicao inicial nao tem garfo')

# --- Controle: atacante capturado nao ganha bonus ------------------
# Peao em d8 captura o cavalo do garfo: Nc7 dxc7 perde a peca e o
# candidato nao pode subir ao topo como se o garfo valesse.
ev = _heuristic_evaluation(
    chess.Board('q2pr2k/8/4N3/8/8/8/5PPP/2B2RK1 w - - 0 1'))
check(ev['candidates'][0]['uci'] != 'e6c7'
      and all(c['cp'] <= -50 for c in ev['candidates']),
      'garfo com atacante capturado nao e premiado')

# --- Controle: promocao iminente e contra-jogo ---------------------
# Peao preto em a2 promove na resposta ao garfo (a1=D): o ganho do
# garfo some diante da dama nova e o candidato fica abaixo do
# lance quieto, em vez de valer a troca no papel.
ev = _heuristic_evaluation(
    chess.Board('q3r2k/8/4N3/8/8/8/p4PPP/2B2RK1 w - - 0 1'))
fork_cp = [c['cp'] for c in ev['candidates'] if c['uci'] == 'e6c7']
check(ev['candidates'][0]['uci'] == 'c1b2'
      and fork_cp and fork_cp[0] == -270,
      'promocao de resposta anula o bonus do garfo')

# --- Borda: posicao corrompida nao quebra --------------------------
# Sem reis no tabuleiro a heuristica nao pode explodir (dado
# corrompido nao vira erro 500 na revisao).
board = chess.Board('q3r3/8/4N3/8/8/8/8/8 w - - 0 1')
ev = _heuristic_evaluation(board)
check(board.fen() == 'q3r3/8/4N3/8/8/8/8/8 w - - 0 1'
      and ev['candidates'],
      'posicao sem reis nao quebra a heuristica')

# --- Regressao: posicao inicial intacta ----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta149_eval: tudo verde')
