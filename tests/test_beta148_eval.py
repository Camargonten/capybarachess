"""Beta 148 (frente avaliacao/minerais/livro): defensor cravado nao
conta como recaptura na SEE-lite da heuristica sem motor.

Reproduzido antes: Rxd4 (torre captura peao "defendida" pelo cavalo
de e2, cravado no rei pela torre de e8) valia -580, ocupava o topo
dos candidatos e saia mineral excelente, igual ao controle sem
cravada. Na verdade Qxd4 ganha a torre limpa (o cavalo nao pode
recapturar), valor real -1080. A SEE-lite contava qualquer atacante
como defensor; agora _recapture_possible exige defensor livre ou
recaptura ao longo da linha da cravada, nos quatro pontos de defesa
(captura de resposta, promocao de resposta, captura apos xeque e
resposta a essa captura).
DATABASE_PATH=/tmp/b148eval.db python3 tests/test_beta148_eval.py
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
    _position_features, _recapture_possible, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 15 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# --- Defensor cravado nao recaptura --------------------------------
# Ne2 cravado por Re8 no rei e1: Rxd4 Qxd4 ganha a torre limpa.
FEN_PIN = '1k2r3/3q4/8/8/R2p4/8/4N3/4K3 w - - 0 1'
board = chess.Board(FEN_PIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['cp'] == -680
      and all(c['uci'] != 'a4d4' for c in ev['candidates']),
      'captura defendida so por peca cravada sai dos candidatos')
ctx = context_of(board, 'a4d4')
check(ctx.rank is None and classify_move(ctx) not in (
    'excelente', 'brilhante', 'super_brilhante'),
    'pendurar a torre atras de defensor cravado nao e excelente')
ctx = context_of(board, 'a4a1')
check(ctx.rank == 1 and classify_move(ctx) == 'melhor',
      'recuar a torre e o melhor lance na posicao da cravada')
# Espelho das pretas: Rxd5 defendida so pelo cavalo cravado de e7.
board_black = chess.Board(FEN_PIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['cp'] == 680
      and all(c['uci'] != 'a5d5' for c in ev['candidates']),
      'espelho pretas: captura atras de defensor cravado sai do topo')

# --- Controle: sem cravada, a recaptura vale (nao punir) ----------
# Torre preta em h8 nao crava o cavalo: Rxd4 Qxd4 Nxd4 ganha a dama
# pela torre e o peao, entao a captura segue no topo.
ev = _heuristic_evaluation(
    chess.Board('1k5r/3q4/8/8/R2p4/8/4N3/4K3 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'a4d4'
      and ev['candidates'][0]['cp'] == -580,
      'defensor livre recaptura: captura segue no topo')

# --- Controle: recaptura ao longo da cravada vale (nao punir) -----
# Torre de e2 cravada por Re8, mas Nxe4 Qxe4 Rxe4 recaptura na
# propria linha da cravada, mantendo o rei coberto: lance legal e
# a captura nao pode ser punida como se nao houvesse defensor.
ev = _heuristic_evaluation(
    chess.Board('1k2r3/8/8/8/q3p3/6N1/4R3/4K3 w - - 0 1'))
check(any(c['uci'] == 'g3e4' and c['cp'] == -580
          for c in ev['candidates']),
      'defensor cravado recapturando na linha segue defendendo')

# --- Helper direto: os quatro casos de defesa ----------------------
board = chess.Board(FEN_PIN)
board.push_uci('a4d4')
check(not _recapture_possible(board, chess.WHITE, chess.D4),
      'helper: cavalo cravado fora da linha nao recaptura')
board = chess.Board('1k2r3/8/8/8/q3p3/6N1/4R3/4K3 w - - 0 1')
board.push_uci('g3e4')
board.push_uci('a4e4')
check(_recapture_possible(board, chess.WHITE, chess.E4),
      'helper: torre cravada recaptura ao longo da linha')
board = chess.Board('1k5r/3q4/8/8/R2p4/8/4N3/4K3 w - - 0 1')
board.push_uci('a4d4')
check(_recapture_possible(board, chess.WHITE, chess.D4),
      'helper: defensor livre recaptura')
check(not _recapture_possible(chess.Board(), chess.WHITE, chess.E4),
      'helper: casa sem defensor nao tem recaptura')

# --- Regressao: posicao inicial intacta ----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta148_eval: tudo verde')
