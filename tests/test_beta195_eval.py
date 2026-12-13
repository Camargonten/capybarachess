"""Beta 195 (avaliacao/minerais): espeto silencioso com peao
atras defendido so pela peca da frente precificado na
heuristica sem Stockfish.

Era o limite documentado do espeto com defesa cruzada da
Beta 192: a deslizante ataca a peca da frente com um peao
adversario atras dela na mesma linha, defendido so pela peca
da frente — o ganho SEE-lite do peao descontava a recaptura
pela peca da frente e ficava abaixo de um peao, embora salvar
a da frente abandonasse o peao. Dama b1-b6 espetando o peao
c5 com o peao d4 atras, defendido so pelo peao da frente:
dispara e precifica pelas respostas (700 -> 800 na casa,
espelho -800). Frente defendida pelo peao d6 (ganho da frente
abaixo de um peao), segundo defensor do peao de tras (cavalo
f3 tambem defende d4), peao de tras sem defesa da frente
(frente e cavalo), lance irrelevante e captura da frente nao
disparam neste gatilho. PRECISION_VERSION 60. Livro sem
linhas novas; minerais sem numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta199_eval.py
"""
import os
import random
import re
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
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_skewer_cross_defense_pawn_threat,
    _quiet_skewer_cross_defense_threat, _quiet_skewer_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 61')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_skewer_cross_defense_pawn_threat(
        board, white, chess.Move.from_uci(uci))


def material_cp(board):
    total = 0
    for piece in board.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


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


# Dama b1->b6 espeta o peao c5 com o peao d4 atras, defendido
# so pelo peao da frente: o espeto comum nao dispara (ganho do
# peao de tras abaixo de um peao) e a defesa cruzada da Beta
# 192 exclui o peao atras — este gatilho fecha o subconjunto.
FEN = 'k7/8/8/2p5/3p4/8/8/1Q4K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b1b6')
check(not board.is_check(), 'dama pousa sem xeque')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('b1b6')),
      'espeto comum segue sem disparo (limite da Beta 151)')
check(not _quiet_skewer_cross_defense_threat(
    board, True, chess.Move.from_uci('b1b6')),
    'defesa cruzada da Beta 192 segue sem disparo (peao atras)')
check(helper(FEN, 'b1b6'), 'espeto com peao atras dispara')
check(material_cp(board) == 700,
      'material parado apos o lance (700)')
check(candidate_cp(FEN, 'b1b6') == 800,
      'peao de tras precificado pelas respostas (800, nao 700)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: dama b8->b3 espeta o peao c4 com o peao
# d5 atras, defendido so pelo peao da frente.
FENB = '1q4k1/8/8/3P4/2P5/8/8/K7 b - - 0 1'
check(helper(FENB, 'b8b3', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'b8b3') == -800, 'espelho precificado (-800)')

# Frente defendida pelo peao d6: ganho da frente abaixo de um
# peao, sem preco neste gatilho.
FENF = 'k7/8/3p4/2p5/3p4/8/8/1Q4K1 w - - 0 1'
check(not helper(FENF, 'b1b6'), 'frente defendida nao dispara')
# Segundo defensor do peao d4 (cavalo f3 tambem defende d4):
# fugir com o peao da frente nao abandona nada.
FENS = 'k7/8/8/2p5/3p4/5n2/8/1Q5K w - - 0 1'
check(not helper(FENS, 'b1b6'), 'segundo defensor nao dispara')
# Peao de tras sem defesa da frente (a frente e um cavalo, que
# nao defende d4): o ganho baixo nao veio da defesa cruzada.
FENN = 'k7/8/8/2n5/3p4/8/8/1Q4K1 w - - 0 1'
check(not helper(FENN, 'b1b6'), 'sem defesa cruzada nao dispara')
# Lance sem relacao com o espeto nao dispara.
check(not helper(FEN, 'b1b2'), 'lance irrelevante nao dispara')
# Capturar a frente nao e espeto: dama ja em b6 toma o peao c5.
check(not helper('k7/8/1Q6/2p5/3p4/8/8/6K1 w - - 0 1', 'b6c5'),
      'captura da frente nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(195)
crashes = 0
for _ in range(1200):
    board = chess.Board()
    for _step in range(random.randint(5, 60)):
        if board.is_game_over():
            break
        board.push(random.choice(list(board.legal_moves)))
    if board.is_game_over():
        continue
    fen0 = board.fen()
    for mv in list(board.legal_moves):
        fen1 = board.fen()
        board.push(mv)
        try:
            _quiet_skewer_cross_defense_pawn_threat(
                board, board.turn == chess.BLACK, mv)
        except Exception:
            crashes += 1
        board.pop()
        if board.fen() != fen1:
            crashes += 1
    if board.fen() != fen0:
        crashes += 1
check(crashes == 0, 'fuzz 1200 posicoes sem quebra nem alteracao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 195 (avaliacao) verde.')
