"""Beta 201 (avaliacao/minerais): defensor capturado en passant
(o ramo da Beta 200 so enxergava a peca da casa de pouso).

Era o limite documentado da Beta 200: capturar o defensor do
mate sem tocar a zona de perigo entrava na relevancia da
ameaca de mate, mas a capturada era lida na casa de pouso —
en passant a casa de pouso esta vazia e a capturada e o peao
adversario ao lado da origem. Exemplo: peao e5xd6 en passant
toma o peao d5 que defendia e4 e a torre a4 ameaca mate em e4
na coluna do rei; o lance valia o material parado (1900)
embora toda resposta leve a mate em 1 da torre. Agora a casa
da capturada e fileira do destino x coluna da origem para
peao diagonal com pouso vazio, e a relevancia usa os ataques
dessa casa antes do lance. A captura diagonal de peao roda o
ramo mesmo ja relevante pela zona (o peao que pousa atacando
a zona pode ter tirado o defensor do mate distante); captura
comum de outra peca que ja toca a zona segue sem a extensao.
Vale o mate precificado pelas respostas (9980, mate em 2;
espelho -9980). Segundo defensor de e4, captura en passant
sem mate e captura diagonal comum do defensor tambem
conferidas (a comum dispara; as outras nao infla).
PRECISION_VERSION 66. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta210_eval.py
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

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 66')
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


# Peao e5xd6 en passant toma o peao d5 que defendia e4 sem
# tocar a zona de perigo do rei e8: a torre a4 ameaca Re4 mate
# na coluna do rei (bispos c7/h6, cavalos b6/f7 e peoes d6/g6
# cobrem todas as fugas; o peao a6 so tem a6a5) — este gatilho
# fecha o limite documentado da Beta 200.
FEN = '4k3/2B2N2/pN4PB/3pP3/R7/8/8/4K3 w - d6 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e5d6')
check(not board.is_check(), 'captura en passant pousa sem xeque')
check(helper(FEN, 'e5d6'),
      'captura en passant do defensor dispara a ameaca')
check(material_cp(board) == 1900,
      'material parado apos a captura (1900)')
check(candidate(FEN, 'e5d6') == (9980, 2),
      'ameaca precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: peao e4xd3 en passant toma o peao d4 que
# defendia e5 e a torre a5 ameaca mate na coluna do rei e1.
FENB = '4k3/8/8/r7/3Pp3/Pn4pb/2b2n2/4K3 b - d3 0 1'
check(helper(FENB, 'e4d3', white=False), 'espelho das pretas dispara')
check(candidate(FENB, 'e4d3') == (-9980, -2),
      'espelho precificado em mate em 2 (-9980)')

# Captura diagonal comum de peao do defensor (sem en passant)
# tambem dispara pelo mesmo ramo: peao e5xd6 toma o peao d6
# que atacava e5, na coluna do rei.
FEN4 = '4k3/2B2N2/pN1p2PB/4P3/R7/8/8/4K3 w - - 0 1'
check(helper(FEN4, 'e5d6'), 'captura diagonal comum do defensor dispara')
check(candidate(FEN4, 'e5d6') == (9980, 2),
      'captura diagonal comum precificada em mate em 2 (9980)')

# Segundo defensor de e4 (peao f5 tambem defende): tirar o peao
# d5 nao cria mate, entao nao dispara nem infla.
FEN2 = '4k3/2B2N2/pN4PB/3pPp2/R7/8/8/4K3 w - d6 0 1'
check(not helper(FEN2, 'e5d6'), 'segundo defensor do mate nao dispara')
check(candidate(FEN2, 'e5d6') == (1800, None),
      'sem mate, vale o material da captura (1800)')

# Captura en passant sem mate nenhum (peao a5xb6; o peao e5
# segue bloqueando a coluna da torre): nao dispara nem infla.
FEN3 = '4k3/2B2N2/p1P3PB/Pp2P3/R7/8/8/4K3 w - b6 0 1'
check(not helper(FEN3, 'a5b6'), 'en passant sem mate nao dispara')
check(candidate(FEN3, 'a5b6') == (1880, None),
      'sem mate, vale o material da captura (1880)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(201)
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
print('Beta 201 (avaliacao) verde.')
