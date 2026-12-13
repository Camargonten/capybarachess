"""Beta 172 (avaliacao/minerais): peao na outra perna da defesa
cruzada da promocao (limite documentado da Beta 171).

Antes: cavalo g4-f6 passava a defender e8, casa de promocao do
peao e7 controlada so pelo cavalo c7, e o peao b6 ja atacava o
controlador — mas a outra perna de peao ficava fora do gatilho e
o lance valia 200 (material parado), fora do topo. Agora dispara
e a precificacao por respostas vale 520 (pior resposta: bloquear
e8 ou ficar perde o cavalo). Peao defendendo a casa tambem entra
(captura quem bloqueia promovendo). Peao cravado fora da linha e
outra perna de rei seguem fora; espelho das pretas idem.
PRECISION_VERSION 37. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
DATABASE_PATH=/tmp/b172eval.db python3 tests/test_beta172_eval.py
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _heuristic_evaluation,
    _quiet_promotion_cross_defense_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 37')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_defense_threat(
        board, white, chess.Move.from_uci(uci))


def candidate_cp(fen, uci):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp']
    return None


# Peao ataca o controlador; peca movida defende a casa.
FEN = '8/2n1P3/1P6/8/6N1/8/8/k5K1 w - - 0 1'
check(helper(FEN, 'g4f6'), 'peao na outra perna ataca controlador')
check(candidate_cp(FEN, 'g4f6') == 520,
      'lance precificado pela pior resposta (520, nao 200)')
# Peao defende a casa; peca movida ataca o controlador.
FEN2 = '8/2n1PP2/8/1P6/1N6/8/8/k5K1 w - - 0 1'
check(helper(FEN2, 'b4a6'), 'peao na outra perna defende a casa')
# Espelho das pretas.
FEN3 = 'k5K1/8/8/6n1/8/1p6/2N1p3/8 b - - 0 1'
check(helper(FEN3, 'g5f3', white=False), 'espelho das pretas')
check(candidate_cp(FEN3, 'g5f3') == -520, 'espelho vale -520')
# Negativos: peao cravado fora da linha; outra perna de rei.
check(not helper('1r6/2n1P3/1P6/8/6N1/8/8/1K5k w - - 0 1', 'g4f6'),
      'peao cravado nao faz a outra perna')
check(not helper('8/2n1P3/1K6/8/6N1/8/8/7k w - - 0 1', 'g4f6'),
      'outra perna de rei segue fora')
# Dado podre nao quebra nem afirma ameaca.
board = chess.Board(FEN)
check(not _quiet_promotion_cross_defense_threat(
    board, True, chess.Move.from_uci('g4f6')),
    'sem candidato empilhado nao dispara')
check(not _quiet_promotion_cross_defense_threat(board, True, None),
      'move None nao dispara')
# Fuzz: heuristica nao altera o tabuleiro nem quebra.
random.seed(172)
for _ in range(40):
    board = chess.Board()
    for _ply in range(random.randrange(0, 60)):
        moves = list(board.legal_moves)
        if not moves:
            break
        board.push(random.choice(moves))
    fen_before = board.fen()
    _heuristic_evaluation(board)
    check(board.fen() == fen_before, 'fuzz: tabuleiro intacto')
    if errors:
        break

print('FALHAS:', errors if errors else 'nenhuma')
sys.exit(1 if errors else 0)
