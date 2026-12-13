"""Beta 194 (avaliacao/minerais): descoberto com defesa cruzada
precificado na heuristica sem Stockfish.

Era o limite documentado do descoberto da Beta 155: a
deslizante descoberta ataca o alvo maior e a peca movida ataca
um peao defendido so pelo alvo maior, entao o SEE-lite
descontava a defesa do peao e o ganho dele ficava abaixo de um
peao, embora salvar o alvo maior abandonasse o peao. A Beta 162
exige os dois alvos atacados pela propria movida; aqui o primeiro
alvo e da deslizante descoberta. Cavalo e3-c4 sai da frente da
torre e1 descobrindo ataque a dama e7 e ataca o peao d6, que so
a dama defende: nenhum gatilho anterior disparava e o lance
valia o material parado (-180), embora a pior resposta (a dama
tomar a torre e1) valha -680; precificado, o candidato desce ao
valor real (espelho das pretas +680). Segundo defensor do peao,
defensor que nao e o alvo descoberto, movida pendurada, lance
irrelevante e ausencia de descoberto nao disparam neste gatilho.
PRECISION_VERSION 59. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.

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
    _quiet_cross_defense_threat, _quiet_discovered_cross_defense_threat,
    _quiet_discovered_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 59')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_discovered_cross_defense_threat(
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


# Cavalo e3->c4 descobre a torre e1 contra a dama e7 e ataca o
# peao d6, defendido so pela dama: o descoberto da Beta 155 exige
# ganho na perna da movida e a defesa cruzada da Beta 162 exige
# os dois alvos da movida — este gatilho fecha o subconjunto.
FEN = '6k1/4q3/3p4/8/8/4N3/8/4R1K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e3c4')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(not _quiet_discovered_threat(board, True,
                                   chess.Move.from_uci('e3c4')),
      'descoberto da Beta 155 segue sem disparo (ganho < 1 peao)')
check(not _quiet_cross_defense_threat(board, True,
                                      chess.Move.from_uci('e3c4')),
      'defesa cruzada da Beta 162 segue sem disparo (1 alvo da movida)')
check(helper(FEN, 'e3c4'), 'descoberto com defesa cruzada dispara')
check(material_cp(board) == -180,
      'material parado apos o lance (-180)')
check(candidate_cp(FEN, 'e3c4') == -680,
      'descoberto precificado pelas respostas (-680)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo e6->c5 descobre a torre e8 contra a
# dama e2 e ataca o peao d3, defendido so pela dama.
FENB = '4r1k1/8/4n3/8/8/3P4/4Q3/6K1 b - - 0 1'
check(helper(FENB, 'e6c5', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'e6c5') == 680, 'espelho precificado (680)')

# Segundo defensor do peao d6 (peao c7 tambem defende): salvar a
# dama nao abandona o peao.
FENS = '6k1/2p1q3/3p4/8/8/4N3/8/4R1K1 w - - 0 1'
check(not helper(FENS, 'e3c4'), 'segundo defensor nao dispara')
# Peao defendido por torre d8, nao pela torre descoberta e7:
# sem defesa cruzada com o alvo, nao dispara.
FENT = '3r2k1/4r3/3p4/8/8/4N3/8/4R1K1 w - - 0 1'
check(not helper(FENT, 'e3c4'),
      'defensor que nao e o alvo descoberto nao dispara')
# Movida pendurada no peao b5: cai na resposta e a ameaca nao
# consome tempo (mesma exclusao da Beta 162).
FENH = '6k1/4q3/3p4/1p6/8/4N3/8/4R1K1 w - - 0 1'
check(not helper(FENH, 'e3c4'), 'movida pendurada nao dispara')
# Lance sem relacao com o descoberto nao dispara.
check(not helper(FEN, 'e3g4'), 'lance irrelevante nao dispara')
# Sem deslizante atras da origem nao ha descoberto.
FENN = '6k1/4q3/3p4/8/8/4N3/8/3R2K1 w - - 0 1'
check(not helper(FENN, 'e3c4'), 'sem descoberto nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(194)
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
            _quiet_discovered_cross_defense_threat(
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
print('Beta 194 (avaliacao) verde.')
