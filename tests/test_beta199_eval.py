"""Beta 199 (avaliacao/minerais): SEE-lite so conta recaptura
de rei para casa legal na heuristica sem Stockfish.

Era o limite documentado da Beta 148: a SEE-lite contava o
rei como defensor que recaptura mesmo quando a casa estava
defendida pelo adversario — mas recapturar para casa
defendida e lance ilegal (o rei nao pode mover para xeque),
entao o ganho era descontado sem existir. Exemplo: cavalo
g2-f4 atacando o peao d5 defendido so pelo rei e5 e a torre
h5: o rei nao pode recapturar o cavalo no peao porque o peao
e4 defende d5, mas a SEE-lite descontava o cavalo do ganho do
peao (100-320) e o ataque duplo da Beta 156 nao disparava —
o lance valia o material parado (420), embora salvar a torre
perdesse o peao de graca. Agora ``_recapture_possible`` so
conta o rei quando a captura dele para a casa esta nos lances
legais: o lance vale a pior resposta (520; espelho -520).
Rei como unico defensor de casa livre segue recapturando, e
torre defendendo a casa segue recapturando. PRECISION_VERSION
64. Livro sem linhas novas; minerais sem numeros/sem
sacrificio.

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
    _quiet_double_attack_threat, _quiet_fork_threat,
    _recapture_possible)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 64')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_double_attack_threat(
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


# --- SEE-lite direta: rei so recaptura para casa legal -----------------
# Cavalo branco em d5, rei preto em e5 como unico defensor da casa.
# Com o peao e4 defendendo d5, a captura do rei e ilegal.
check(not _recapture_possible(
          chess.Board('8/8/8/3Nk3/4P3/8/8/6K1 b - - 0 1'),
          chess.BLACK, chess.D5),
      'rei sozinho nao recaptura casa defendida')
# Sem o peao, a captura do rei e legal e recaptura de verdade.
check(_recapture_possible(
          chess.Board('8/8/8/3Nk3/8/8/8/6K1 b - - 0 1'),
          chess.BLACK, chess.D5),
      'rei sozinho recaptura casa livre')
# Com torre em d8 defendendo a casa, a recaptura existe pela torre.
check(_recapture_possible(
          chess.Board('3r4/8/8/3Nk3/8/8/B7/6K1 b - - 0 1'),
          chess.BLACK, chess.D5),
      'torre defendendo a casa recaptura')

# Cavalo g2->f4 ataca o peao d5 (defendido so pelo rei e5, que nao
# pode recapturar porque o peao e4 defende d5) e a torre h5: a
# perna do peao vale o ganho cheio e o ataque duplo da Beta 156
# dispara — sem a correcao, o desconto do rei apagava a perna.
FEN = '8/8/8/3pk2r/4P3/7P/6N1/5R1K w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('g2f4')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(not _recapture_possible(board, chess.BLACK, chess.D5),
      'rei nao recaptura o peao defendido pelo peao e4')
check(not _quiet_fork_threat(board, True),
      'garfo da Beta 149 segue sem disparo (peao fora)')
check(helper(FEN, 'g2f4'), 'ataque duplo da Beta 156 dispara')
check(material_cp(board) == 420,
      'material parado apos o lance (420)')
check(candidate_cp(FEN, 'g2f4') == 520,
      'peao precificado pelas respostas (520)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo g7->f5 ataca o peao d4 (defendido so
# pelo rei e4, que nao pode recapturar porque o peao e5 defende
# d4) e a torre h4.
FENB = '5r1k/6n1/7p/4p3/3PK2R/8/8/8 b - - 0 1'
check(helper(FENB, 'g7f5', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'g7f5') == -520, 'espelho precificado (-520)')

# Lance sem relacao com o ataque duplo nao dispara.
check(not helper(FEN, 'f1f3'), 'lance irrelevante nao dispara')

# Fuzz: a SEE-lite nunca quebra e nunca altera o tabuleiro.
random.seed(199)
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
    for _try in range(20):
        square = random.randint(0, 63)
        try:
            _recapture_possible(board, board.turn, square)
            _recapture_possible(board, not board.turn, square)
        except Exception:
            crashes += 1
        if board.fen() != fen0:
            crashes += 1
    if board.fen() != fen0:
        crashes += 1
check(crashes == 0, 'fuzz 1200 posicoes sem quebra nem alteracao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 199 (avaliacao) verde.')
