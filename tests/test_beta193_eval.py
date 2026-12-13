"""Beta 193 (avaliacao/minerais): ataque duplo silencioso com
defesa cruzada e peca movida pendurada precificado na
heuristica sem Stockfish.

Era o subconjunto que a defesa cruzada da Beta 162 deixa de
fora de proposito: a movida pendurada cai na resposta, entao a
ameaca nao consumia tempo e o lance valia o material parado.
Aqui, com o peao como segundo alvo defendido efetivamente so
pelo alvo maior, o lance e precificado pelas respostas: a pior
resposta toma a movida pendurada e o candidato desce ao valor
real. Cavalo e3-d5 atacando a torre b6 e o peao b4 (defendido
so pela torre), com o peao c6 cobrindo d5: dispara e precifica
(-180 de material -> -500 na casa, o cavalo tomado pelo peao;
espelho +500). Movida defendida segue na Beta 162, segundo
defensor do peao, peao defendido por outra peca que nao o alvo
maior e lance irrelevante nao disparam neste gatilho.
PRECISION_VERSION 58. Livro sem linhas novas; minerais sem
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
    _quiet_cross_defense_threat,
    _quiet_double_attack_cross_defense_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 58')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_double_attack_cross_defense_threat(
        board, white, chess.Move.from_uci(uci))


def helper162(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_cross_defense_threat(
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


# Cavalo e3->d5 garfa a torre b6 e o peao b4 (defendido so pela
# torre), mas pousa pendurado no peao c6: a Beta 162 exclui a
# movida pendurada, este gatilho precifica pelas respostas.
FEN = '6k1/1p6/1rp5/8/1p6/4N3/5PPP/6K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e3d5')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(not _quiet_cross_defense_threat(board, True,
                                      chess.Move.from_uci('e3d5')),
      'defesa cruzada da Beta 162 segue sem disparo (pendurada)')
check(helper(FEN, 'e3d5'), 'defesa cruzada pendurada dispara')
check(material_cp(board) == -180,
      'material parado apos o lance (-180)')
check(candidate_cp(FEN, 'e3d5') == -500,
      'movida pendurada cobrada pelas respostas (-500)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo e6->d4 garfa a torre b3 e o peao
# b5 (defendido so pela torre), pendurado no peao c3.
FENB = '6K1/5ppp/4n3/1P6/8/1RP5/1P6/6k1 b - - 0 1'
check(helper(FENB, 'e6d4', white=False),
      'espelho das pretas dispara')
check(not helper162(FENB, 'e6d4', white=False),
      'espelho tambem fora da Beta 162')
check(candidate_cp(FENB, 'e6d4') == 500,
      'espelho precificado (500)')

# Sem o peao c6 a movida esta defendida (ninguem a ataca): a
# Beta 162 precifica e este gatilho nao dispara.
FEND = '6k1/1p6/1r6/8/1p6/4N3/5PPP/6K1 w - - 0 1'
check(not helper(FEND, 'e3d5'), 'movida defendida nao dispara')
check(helper162(FEND, 'e3d5'), 'beta162 segue disparando no proprio')
# Segundo defensor do peao b4 (peao a5 tambem defende): fugir
# com a torre nao abandona o peao.
FENS = '6k1/1p6/1rp5/p7/1p6/4N3/5PPP/6K1 w - - 0 1'
check(not helper(FENS, 'e3d5'), 'segundo defensor nao dispara')
# Peao defendido por peao (c5), nao pelo alvo maior (torre f6):
# sem defesa cruzada entre os alvos, nao dispara.
FENP = '6k1/8/5r2/2p5/1p6/4N3/5PPP/6K1 w - - 0 1'
check(not helper(FENP, 'e3d5'),
      'peao defendido por outro peao nao dispara')
# Lance sem relacao com o ataque nao dispara.
check(not helper(FEN, 'e3g4'), 'lance irrelevante nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(193)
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
            _quiet_double_attack_cross_defense_threat(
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
print('Beta 193 (avaliacao) verde.')
