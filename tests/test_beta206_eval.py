"""Beta 206 (avaliacao/minerais): mate de cavalo ao capturar
o defensor do anel do rei precificado na heuristica sem
Stockfish.

Era o limite documentado da Beta 205 (mate de longe em casa
fora das linhas do rei, salto de cavalo, sem tocar a
zona/linhas/diagonal e sem capturar o defensor segue sem
preco): a relevancia do ramo da captura so estendia a zona
de perigo as linhas do rei, entao capturar o defensor do
mate de cavalo — cuja casa pousa no anel de cavalo do rei,
fora das linhas dele — valia o material parado. Agora o
ramo da captura estende a zona tambem ao anel de cavalo do
rei: torre toma o cavalo de b5 que defendia d6 contra o rei
em e8 (a capturada nao atacava linha nenhuma do rei) e o
lance seguinte, cavalo para d6, e mate — a copia de
conferencia gera o salto e precifica pelas respostas.
Segundo defensor da casa do mate nao dispara. Nesta posicao
nenhum outro detector silencioso dispara (garfo, cravada,
espeto, promocao, encurralado, descoberto, ataque duplo,
cravada relativa, sobrecarga, interferencia e remocao de
defensor todos falsos antes e depois): sem o gatilho o
lance valia 1350 e com ele vale mate em 2 (9980) ponta a
ponta. PRECISION_VERSION 71. Livro sem linhas novas;
minerais sem numeros/sem sacrificio. Limite restante: mate
de longe sem tocar a zona, as linhas, a diagonal ou o anel
do rei e sem capturar o defensor segue sem preco.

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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 71')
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
    # Mesma soma da heuristica (fechamento local de
    # _heuristic_evaluation), para precificar a ameaca direto.
    total = 0
    for piece in position.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


# Torre b1xb5 toma o cavalo que era o unico defensor de d6
# (anel de cavalo do rei e8, fora das linhas dele; a
# capturada atacava d6/d4/c7/a7/a3/c3, nenhuma linha do rei):
# antes o lance valia 1350 e agora a ameaca de mate e
# precificada pelas respostas (Ce4-d6# em seguida, com as
# fugas d8/e7 cobertas pelo bispo g5, d7 pelo peao c6 e
# f8/f7 pela torre f1).
FEN = '4k3/8/pPP5/1n1P2B1/4N3/8/8/1R3R1K w - - 0 1'
check(helper(FEN, 'b1b5'), 'captura do defensor do anel dispara a ameaca')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b1b5')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'ameaca do cavalo precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Beta 211: ponta a ponta o teto de 2 ameacas e consumido
# antes pelos peoes brancos na sexta (b6/c6) que o gatilho
# novo precifica; o valor direto acima segue 9980.
check(candidate(FEN, 'b1b5') == (1350, None),
      'captura fora do teto apos gatilho da sexta (Beta 211)')

# Espelho das pretas: torre b8xb4 toma o cavalo que defendia
# e3 contra o rei em e1; o salto Cd5-e3 e mate em seguida.
FENB = '1r3r1k/8/8/4n3/1N1p2b1/Ppp5/8/4K3 b - - 0 1'
check(helper(FENB, 'b8b4', white=False), 'espelho das pretas dispara')
board = chess.Board(FENB)
board.push_uci('b8b4')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado em mate em 2 (-9980)')
check(candidate(FENB, 'b8b4') == (-9980, -2),
      'espelho ponta a ponta (-9980, mate em 2)')

# Segundo defensor de d6 (bispo e5): Cd6 seria capturado,
# entao nao ha mate nem inflacao.
FEN2 = '4k3/8/pPP5/1n1Pb1B1/4N3/8/8/1R3R1K w - - 0 1'
check(not helper(FEN2, 'b1b5'), 'segundo defensor do anel nao dispara')
check(candidate(FEN2, 'b1b5') == (1020, None),
      'sem mate, vale o comum da captura (1020)')

# Lance quieto que nao cria ameaca: a copia nem roda
# (relevancia falsa) e o valor segue o comum, como antes.
check(not helper(FEN, 'b1b2'), 'quieto sem mate nao dispara')
check(candidate(FEN, 'b1b2') == (1530, None),
      'quieto segue no valor comum (1530)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(206)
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
print('Beta 206 (avaliacao) verde.')
