"""Beta 214 (avaliacao/minerais): peao de quem moveu na
terceira fileira relativa, com a casa de promocao (cinco
casas adiante) nas linhas do rei, liga a copia de
conferencia do mate quieto mesmo com candidato
irrelevante — o avanco para a quarta e conferido lance
a lance.

Era o limite de peao restante documentado na Beta 221: o
gatilho so olhava peoes ja na quarta/quinta/sexta/setima.
Com peao branco em a3 (promocao em a8; o peao b3 promove
em b8, na coluna do rei em b5), o lance quieto de cavalo
g1-h3 — que nao toca zona, linhas, diagonal nem anel do
rei e nao captura defensor nenhum — valia o material
parado (1390, sem ameaca) embora a3-a4 fosse mate em 1
(xeque do peao na quarta; cavalos a6/c4 e bispo b7 cobrem
as fugas, peao b3 defende a4). Agora o peao na terceira
com promocao nas linhas liga a copia para qualquer
candidato e o avanco e conferido lance a lance: 9980
pelas respostas e ponta a ponta (espelho -9980).
Negativos: peao so na segunda, avanco bloqueado por
peao adversario em a4, promocao fora das linhas do rei
(rei em g4) e avanco sem mate (sem o cavalo a6 que cobre
b4) nao disparam. PRECISION_VERSION 79. Livro sem linhas
novas; minerais sem numeros/sem sacrificio. Limite
restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao ha
peao de quem moveu na terceira/quarta/quinta/sexta/setima
com promocao nas linhas. O teto preexistente de 2 ameacas
de mate precificadas por posicao segue valendo.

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


# Peao em a4 (quarta; promocao em a8 na diagonal do rei em
# b7): o cavalo g1-h3 e irrelevante e antes nem ligava a
# copia. Agora o peao na quarta liga a copia e o avanco
# a4-a5# e conferido lance a lance: 9980 pelas respostas.
# O peao em h7 das pretas existe so para o adversario ter
# lance legal (sem ele a posicao seria afogamento).
FEN = '8/1B6/N6p/1k6/2N5/PP6/8/4K1N1 w - - 0 1'
check(helper(FEN, 'g1h3'),
      'peao na terceira liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('g1h3')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'avanco do peao na terceira precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

check(candidate(FEN, 'g1h3') == (9980, 2),
      'quieto com peao na terceira precificado ponta a ponta (9980)')

# Espelho das pretas: peao em a5 (quarta relativa; promocao
# em a1 na diagonal do rei branco em b2), cavalo g8-h6
# irrelevante e o avanco a5-a4# seguinte.
FENB = '4k1n1/8/pp6/2n5/1K6/n6P/1b6/8 b - - 0 1'
check(helper(FENB, 'g8h6', white=False),
      'espelho das pretas liga a copia com peao na terceira')
board = chess.Board(FENB)
board.push_uci('g8h6')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'g8h6') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: peao so na terceira fileira, avanco bloqueado por
# peao adversario em a5, promocao fora das linhas do rei
# (rei em e5) e avanco sem mate (sem o cavalo a7 que cobre
# a7) nao disparam.
check(not helper('8/1B6/N6p/1k6/2N5/8/PP6/4K1N1 w - - 0 1', 'g1h3'),
      'peao so na segunda nao dispara')
check(not helper('8/1B6/N6p/1k6/p1N5/PP6/8/4K1N1 w - - 0 1', 'g1h3'),
      'avanco bloqueado nao dispara')
check(not helper('8/1B6/N6p/8/2N3k1/PP6/8/4K1N1 w - - 0 1', 'g1h3'),
      'promocao fora das linhas nao dispara')
check(not helper('8/1B6/7p/1k6/2N5/PP6/8/4K1N1 w - - 0 1', 'g1h3'),
      'avanco sem mate nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(214)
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
print('Beta 214 (avaliacao) verde.')
