"""Beta 192 (avaliacao/minerais): espeto silencioso com defesa
cruzada da peca de tras precificado na heuristica sem Stockfish.

Era o limite do espeto da Beta 151: a deslizante ataca a peca
da frente com outra atras na mesma linha, mas a de tras so e
defendida pela da frente — o ganho SEE-lite da de tras
descontava a recaptura pela da frente e ficava abaixo de um
peao, embora salvar a da frente abandonasse a de tras. Dama
b1-b5 espetando o peao c4 com o cavalo d3 atras, defendido so
pelo peao: dispara e precifica pelas respostas (480 -> 580 na
casa, espelho -580). Frente defendida pela torre d4 (ganho da
frente abaixo de um peao), segundo defensor do cavalo (peao
e4), lance irrelevante, captura da frente e ganho da de tras
de pelo menos um peao (espeto comum da Beta 151) nao disparam
neste gatilho. PRECISION_VERSION 57. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.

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
    PRECISION_VERSION, _heuristic_evaluation,
    _quiet_skewer_cross_defense_threat, _quiet_skewer_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 57')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_skewer_cross_defense_threat(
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


# Dama b1->b5 espeta o peao c4 com o cavalo d3 atras, defendido
# so pelo peao: o espeto comum nao dispara (ganho do cavalo
# abaixo de um peao), a defesa cruzada dispara.
FEN = 'k7/8/8/8/2p5/3n4/8/1Q4K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b1b5')
check(not board.is_check(), 'dama pousa sem xeque')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('b1b5')),
      'espeto comum segue sem disparo (limite da Beta 151)')
check(helper(FEN, 'b1b5'), 'espeto com defesa cruzada dispara')
check(candidate_cp(FEN, 'b1b5') == 580,
      'peca de tras precificada pelas respostas (580, nao 480)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: dama b8->b4 espeta o peao c5 com o cavalo
# d6 atras, defendido so pelo peao.
FENB = '1q4k1/8/3N4/2P5/8/8/8/K7 b - - 0 1'
check(helper(FENB, 'b8b4', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'b8b4') == -580,
      'espelho precificado (-580)')

# Frente defendida pela torre d4: ganho da frente abaixo de um
# peao, sem preco neste gatilho (material -20).
FENF = 'k7/8/8/8/2p1r3/3n4/8/1Q4K1 w - - 0 1'
check(not helper(FENF, 'b1b5'), 'frente defendida nao dispara')
check(candidate_cp(FENF, 'b1b5') == -20,
      'frente defendida sem preco (-20)')
# Segundo defensor do cavalo (peao e4 tambem defende d3):
# fugir com o peao nao abandona nada (material 380).
FENS = 'k7/8/8/8/2p1p3/3n4/8/1Q4K1 w - - 0 1'
check(not helper(FENS, 'b1b5'), 'segundo defensor nao dispara')
check(candidate_cp(FENS, 'b1b5') == 380,
      'segundo defensor sem preco (380)')
# Lance sem relacao com o espeto nao dispara.
check(not helper(FEN, 'b1b2'), 'lance irrelevante nao dispara')
# Capturar a frente nao e espeto: dama ja em b5 toma o peao c4.
check(not helper('k7/8/8/1Q6/2p5/3n4/8/6K1 w - - 0 1', 'b5c4'),
      'captura da frente nao dispara')
# Ganho da de tras de pelo menos um peao e o espeto comum da
# Beta 151 (bispo a6-b5, peao c4, torre d3 atras): este gatilho
# nao dispara, quem precifica e o espeto anterior na cadeia.
FEN151 = 'k7/8/B7/8/2p5/3r4/8/6K1 w - - 0 1'
board = chess.Board(FEN151)
board.push_uci('a6b5')
check(_quiet_skewer_threat(board, True, chess.Move.from_uci('a6b5')),
      'beta151 segue disparando no gatilho proprio')
check(not helper(FEN151, 'a6b5'),
      'ganho da de tras alto fica no espeto comum')

# Peao como peca de tras nao dispara neste gatilho: bispo c1
# espeta a dama f4 com o peao g5 atras (defendido so pela dama),
# caso da Beta 151 que segue no espeto comum/SEE-lite.
check(not helper('4k3/pp6/7r/6p1/5q2/B7/4NPPP/6K1 w - - 0 1',
                 'a3c1'), 'peao atras nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(192)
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
            _quiet_skewer_cross_defense_threat(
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
print('Beta 192 (avaliacao) verde.')
