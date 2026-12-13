"""Beta 212 (avaliacao/minerais): peao de quem moveu na
quinta fileira relativa, com a casa de promocao (tres casas
adiante) nas linhas do rei, liga a copia de conferencia do
mate quieto mesmo com candidato irrelevante — o avanco para
a sexta e conferido lance a lance.

Era o ultimo limite de peao documentado na Beta 211: o
gatilho so olhava peoes ja na sexta/setima. Com peao branco
em a5 (promocao em a8, diagonal do rei em b7), o lance
quieto de cavalo g1-h3 — que nao toca zona, linhas, diagonal
nem anel do rei e nao captura defensor nenhum — valia o
material parado (1810, sem ameaca) embora a5-a6 fosse mate
em 1 (peao na sexta dando xeque; cavalos b6/c8 e bispo c7
cobrem as fugas, peao b5 defende a6). Agora o peao na
quinta com promocao nas linhas liga a copia para qualquer
candidato e o avanco e conferido lance a lance: 9980 pelas
respostas (espelho -9980). Negativos: peao so na quarta,
avanco bloqueado por peao em a6, promocao fora das linhas
do rei e avanco sem mate (sem o cavalo c8 que cobre a7) nao
disparam. PRECISION_VERSION 79. Livro sem linhas novas;
minerais sem numeros/sem sacrificio. Limite restante:
candidato quieto que bloqueia longe a interposicao do
defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na quinta/sexta/setima com promocao nas
linhas. O teto preexistente de 2 ameacas de mate
precificadas por posicao segue valendo (nesta posicao os
mates de bispo consomem o teto ponta a ponta; o preco do
candidato irrelevante e provado pelo gatilho e pelo fork).

DATABASE_PATH=<descartavel> python3 tests/test_beta214_eval.py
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
    _quiet_fork_value, _quiet_mate_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 79')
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


def material_cp(position):
    total = 0
    for piece in position.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


# Peao em a5 (quinta; promocao em a8 na diagonal do rei em
# b7): o cavalo g1-h3 e irrelevante e antes nem ligava a
# copia. Agora o peao na quinta liga a copia e o avanco
# a5-a6# e conferido lance a lance: 9980 pelas respostas.
# O peao em h7 das pretas existe so para o adversario ter
# lance legal (sem ele a posicao seria afogamento).
FEN = '2N5/1kB4p/1N6/PP1N4/8/8/8/4K1N1 w - - 0 1'
check(helper(FEN, 'g1h3'),
      'peao na quinta liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('g1h3')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'avanco do peao na quinta precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: peao em a4 (quinta relativa; promocao
# em a1 na diagonal do rei branco em b2), cavalo g8-h6
# irrelevante e o avanco a4-a3# seguinte.
FENB = '4k1n1/8/8/8/pp1n4/1n6/1Kb4P/2n5 b - - 0 1'
check(helper(FENB, 'g8h6', white=False),
      'espelho das pretas liga a copia com peao na quinta')
board = chess.Board(FENB)
board.push_uci('g8h6')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'g8h6') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: peao so na quarta fileira, avanco bloqueado por
# peao adversario em a6, promocao fora das linhas do rei
# (rei em e4) e avanco sem mate (sem o cavalo c8 que cobre
# a7) nao disparam.
check(not helper('2N5/1kB4p/1N6/1P6/P7/8/8/4K1N1 w - - 0 1', 'g1h3'),
      'peao so na quarta nao dispara')
check(not helper('2N5/1kB4p/pN6/PP1N4/8/8/8/4K1N1 w - - 0 1', 'g1h3'),
      'avanco bloqueado nao dispara')
check(not helper('2N5/7p/1N6/PP1N4/4k3/8/8/4K1N1 w - - 0 1', 'g1h3'),
      'promocao fora das linhas nao dispara')
check(not helper('8/1kB4p/1N6/PP1N4/8/8/8/4K1N1 w - - 0 1', 'g1h3'),
      'avanco sem mate nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(212)
quebrou = False
alterou = False
for _ in range(600):
    board = chess.Board()
    for _ in range(rng.randrange(0, 60)):
        moves = list(board.legal_moves)
        if not moves:
            break
        board.push(rng.choice(moves))
    for move in list(board.legal_moves):
        fen0 = board.fen()
        board.push(move)
        try:
            _quiet_mate_threat(board, board.turn == chess.BLACK, move)
        except Exception:
            quebrou = True
        board.pop()
        if board.fen() != fen0:
            alterou = True
check(not quebrou, 'fuzz 600 posicoes sem quebra no gatilho')
check(not alterou, 'fuzz sem alteracao do tabuleiro')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 212 (avaliacao) verde.')
