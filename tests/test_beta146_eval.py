"""Beta 146 (frente avaliacao/minerais/livro): respostas forcadas sem
captura na heuristica sem motor.

Reproduzido antes: Qxb7 que permitia Rd1# (mate sem captura) era o
melhor candidato da heuristica e o lance seguro Qa1 parecia perda;
ignorar peao prestes a promover sem captura (Qa6, peao b2) empatava
em +200 com controlar a casa de promocao (Qg6). A SEE-lite da Beta
145 so precificava capturas do adversario.
DATABASE_PATH=/tmp/b146eval.db python3 tests/test_beta147_eval.py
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
    _position_features, classify_move)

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


# --- Mate em 1 sem captura do adversario ---------------------------
# Qxb7 ganha peao mas leva Rd1#; Qa1 bloqueia a fileira e mantem a
# vantagem. Antes Qxb7 era o candidato numero 1 (+700).
FEN_MATE = '3r2k1/1p6/Q7/8/8/8/5PPP/6K1 w - - 0 1'
board = chess.Board(FEN_MATE)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'a6a1'
      and ev['candidates'][0]['cp'] == 600,
      'lance seguro que bloqueia o mate e o melhor candidato')
check(all(c['uci'] != 'a6b7' for c in ev['candidates']),
      'Qxb7 que permite Rd1# sai dos candidatos')
ctx = context_of(board, 'a6b7')
check(ctx.mate_after == -1 and classify_move(ctx) == 'capivara',
      'permitir mate sem captura e capivara')
ctx = context_of(board, 'a6a1')
check(ctx.rank == 1 and classify_move(ctx) == 'melhor',
      'bloquear o mate mantendo a vantagem e o melhor')
# Espelho das pretas: Qxb2 permite Rd8#.
board_black = chess.Board('6k1/5ppp/8/8/8/q7/1P6/3R2K1 b - - 0 1')
ev = _heuristic_evaluation(board_black)
check(all(c['uci'] != 'a3b2' for c in ev['candidates'])
      and ev['candidates'][0]['cp'] == -600,
      'espelho pretas: Qxb2 que permite Rd8# sai dos candidatos')
ctx = context_of(board_black, 'a3b2')
check(ctx.mate_after == -1 and classify_move(ctx) == 'capivara',
      'espelho pretas: permitir mate sem captura e capivara')

# --- Promocao sem captura do adversario ----------------------------
# Peao preto em b2 promove em b1. Qa6 ignora (antes +200, empatado
# com o melhor); Qg6 controla b1 pela diagonal e a promocao e
# recapturada na conta, entao mantem +200.
FEN_PROMO = '5rk1/6p1/7Q/8/8/8/1p6/6K1 w - - 0 1'
board = chess.Board(FEN_PROMO)
ev = _heuristic_evaluation(board)
by_uci = {c['uci']: c for c in ev['candidates']}
check(by_uci.get('h6g6', {}).get('cp') == 200,
      'controlar a casa de promocao mantem a vantagem')
check(by_uci.get('h6a6', {}).get('cp') == -600,
      'ignorar a promocao sem captura custa a dama nova')
ctx = context_of(board, 'h6a6')
check(classify_move(ctx) == 'capivara',
      'ignorar peao prestes a promover e capivara')
ctx = context_of(board, 'h6g6')
check(ctx.expected_played == ctx.expected_best
      and classify_move(ctx) != 'capivara',
      'controlar a promocao nao e punido')
# Espelho das pretas (peao branco em b7 promove em b8).
board_black = chess.Board(FEN_PROMO).mirror()
ev = _heuristic_evaluation(board_black)
by_uci = {c['uci']: c for c in ev['candidates']}
check(by_uci.get('h3g3', {}).get('cp') == -200
      and by_uci.get('h3a3', {}).get('cp') == 600,
      'espelho pretas: promocao sem captura precificada')

# --- Promocao que e mate sem captura -------------------------------
# Qxb7 permite e1=Q#; Qxe2 captura o peao e mantem a vantagem.
board = chess.Board('1p4k1/8/Q7/8/8/8/4p1PP/7K w - - 0 1')
ev = _heuristic_evaluation(board)
# Beta 147: xeques como Qa2+/Qc4+ tambem ganham o peao de e2 pelo
# tempo do xeque e empatam com Qxe2 no topo; Qxb7 segue fora.
check(ev['candidates'][0]['cp'] == 1000
      and any(c['uci'] == 'a6e2' and c['cp'] == 1000
              for c in ev['candidates'])
      and all(c['uci'] != 'a6b7' for c in ev['candidates']),
      'promocao-mate sem captura sai dos candidatos')
ctx = context_of(board, 'a6b7')
check(ctx.mate_after == -1 and classify_move(ctx) == 'capivara',
      'permitir promocao-mate e capivara')

# --- Xeque sem mate nao pune; captura segue precificada ------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')
ev = _heuristic_evaluation(
    chess.Board('6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1'))
check(ev['candidates'][0]['cp'] == 700
      and all(c['uci'] != 'd1d5' for c in ev['candidates']),
      'SEE-lite de captura da Beta 145 segue valendo (Qxd5 defendido)')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta147_eval: tudo verde')
