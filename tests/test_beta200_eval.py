"""Beta 200 (avaliacao/minerais): ameaca de mate apos capturar
o defensor do mate sem tocar a zona de perigo, na heuristica
sem Stockfish.

Era o limite documentado da Beta 154: capturar o defensor do
mate sem tocar a zona de perigo do rei seguia sem preco — a
relevancia do gatilho de ameaca de mate so enxergava quem
atacava a zona, pousava nela, roca ou descobria deslizante
sobre ela. Exemplo: cavalo a5xb7 toma o bispo que defendia a8
e a torre a1 ameaca mate em a8 na fileira do rei: o lance
valia o material parado (1590) embora toda resposta leve a
mate em 1 da torre. Agora a captura entra na relevancia
quando a peca capturada atacava a fileira, coluna ou diagonal
do rei antes do lance (copia com o lance desfeito); o mate em
1 seguinte e conferido na copia de sempre, entao segundo
defensor que sobra nao dispara. Vale o mate precificado pelas
respostas (9980, mate em 2; espelho -9980). Captura que nao
tira defensor, lance irrelevante e defensor capturado en
passant (a capturada nao esta na casa de pouso) seguem sem
disparo aqui. PRECISION_VERSION 65. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta200_eval.py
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
    if cond:
        return
    errors.append(label)


import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_mate_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 66')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_mate_threat(
        board, white, chess.Move.from_uci(uci))


def material_cp(board):
    total = 0
    for piece in board.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


def candidate(fen, uci):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp'], cand['mate']
    return None


# Cavalo a5xb7 toma o bispo que defendia a8 sem tocar a zona
# de perigo do rei g8: a torre a1 ameaca Ra8 mate (bispo c4 e
# cavalos f5/g5 cobrem f7/g7/h7/e7) — este gatilho fecha o
# limite documentado da Beta 154.
FEN = '6k1/1b3ppp/2P5/N4NN1/2B5/8/8/R6K w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a5b7')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(helper(FEN, 'a5b7'),
      'captura do defensor do mate dispara a ameaca')
check(material_cp(board) == 1590,
      'material parado apos a captura (1590)')
check(candidate(FEN, 'a5b7') == (9980, 2),
      'ameaca precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo a4xb2 toma o bispo que defendia
# a1 e a torre a8 ameaca mate na fileira do rei g1.
FENB = 'r6k/8/8/2b5/n4nn1/2p5/1B3PPP/6K1 b - - 0 1'
check(helper(FENB, 'a4b2', white=False), 'espelho das pretas dispara')
# Beta 203: a8d8 virou ameaca de mate pela fileira (Rd1# na
# copia; antes o helper era False) e, com a8e8 (ja ameaca),
# consome o teto proprio de 2 ameacas de mate por posicao
# (Beta 154) antes do cavalo na ordem legal — o espelho segue
# ameaca no helper, mas a lista mantem o material apos a
# captura (-1590), como no desenho do teto.
check(candidate(FENB, 'a4b2') == (-1590, None),
      'espelho no teto de ameacas: material apos a captura (-1590)')

# Segundo defensor de a8 (torre e8 tambem defende): tirar o
# bispo nao cria mate, entao nao dispara nem infla.
FEN2 = '4r1k1/1b3ppp/2P5/N4NN1/2B5/8/8/R6K w - - 0 1'
check(not helper(FEN2, 'a5b7'), 'segundo defensor do mate nao dispara')
check(candidate(FEN2, 'a5b7') == (1090, None),
      'sem mate, vale o material da captura (1090)')
# Lance sem relacao com o defensor nao dispara.
check(not helper(FEN, 'a5b3'), 'lance irrelevante nao dispara')
# Captura que nao tira defensor do mate nao dispara.
check(not helper(FEN, 'f5g7'), 'captura de peao comum nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(200)
crashes = 0
for _ in range(800):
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
            _quiet_mate_threat(
                board, board.turn == chess.BLACK, mv)
        except Exception:
            crashes += 1
        board.pop()
        if board.fen() != fen1:
            crashes += 1
    if board.fen() != fen0:
        crashes += 1
check(crashes == 0, 'fuzz 800 posicoes sem quebra nem alteracao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 200 (avaliacao) verde.')
