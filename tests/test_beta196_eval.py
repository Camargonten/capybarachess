"""Beta 196 (avaliacao/minerais): ataque duplo em dois peoes
com defesa cruzada e movida pendurada precificado na
heuristica sem Stockfish.

Era o limite documentado do ataque duplo com defesa cruzada
e movida pendurada da Beta 193 ("dois peoes como alvos"): o
alvo maior precisava ser peca de menor para cima, entao o
cavalo pendurado atacando dois peoes (um sem defesa, outro
defendido so por ele) seguia no SEE-lite parado. Exemplo:
cavalo e3-d5 atacando os peoes b4 (sem defesa efetiva) e c3
(defendido so por b4), coberto pelo peao c6 e com o bispo b5
recapturando em c6: o peao maior agora entra na conta da
Beta 156 como alvo, a pior resposta (c6xd5, Bxc6) precifica
o lance em +30 contra o material parado +350. Alvo maior
defendido (peao a5 tambem defende b4), segundo defensor do
peao menor (peao d4 tambem defende c3), movida defendida
(peao e4 cobre d5 — territorio da Beta 162), sem pendura
(sem o peao c6) e lance irrelevante nao disparam neste
gatilho. PRECISION_VERSION 61. Livro sem linhas novas;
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
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_double_attack_cross_defense_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 61')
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


# Cavalo e3->d5 ataca o peao b4 (sem defesa efetiva: alvo
# maior da Beta 196) e o peao c3 (defendido so por b4), com
# o peao c6 cobrindo d5 (movida pendurada) e o bispo b5
# recapturando em c6: a pior resposta precifica o lance.
FEN = '6k1/8/2p5/1B6/1p6/2p1N3/8/4K3 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e3d5')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(helper(FEN, 'e3d5'), 'ataque duplo em dois peoes dispara')
check(material_cp(board) == 350,
      'material parado apos o lance (350)')
check(candidate_cp(FEN, 'e3d5') == 30,
      'pior resposta precificada (30, nao 350)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo e6->d4 ataca os peoes brancos
# b5 (sem defesa) e c6 (defendido so por b5), coberto pelo
# peao branco c3, com o bispo preto b4 recapturando em c3.
FENB = '4k3/8/2P1n3/1P6/1b6/2P5/8/6K1 b - - 0 1'
check(helper(FENB, 'e6d4', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'e6d4') == -30, 'espelho precificado (-30)')

# Alvo maior defendido pelo peao a5: ganho abaixo de um peao,
# sem alvo maior neste gatilho.
FEND = '6k1/8/2p5/p7/1p6/2p1N3/8/4K3 w - - 0 1'
check(not helper(FEND, 'e3d5'), 'alvo maior defendido nao dispara')
# Segundo defensor do peao c3 (peao d4 tambem defende c3):
# fugir com o peao maior nao abandona nada.
FEN2 = '6k1/8/2p5/8/1p1p4/2p1N3/8/4K3 w - - 0 1'
check(not helper(FEN2, 'e3d5'), 'segundo defensor nao dispara')
# Movida defendida pelo peao e4: territorio da Beta 162,
# este gatilho (pendurada) nao dispara.
FENH = '6k1/8/2p5/8/1p2P3/2p1N3/8/4K3 w - - 0 1'
check(not helper(FENH, 'e3d5'), 'movida defendida nao dispara')
# Sem o peao c6 cobrindo d5 nao ha pendura.
FENN = '6k1/8/8/8/1p6/2p1N3/8/4K3 w - - 0 1'
check(not helper(FENN, 'e3d5'), 'sem pendura nao dispara')
# Lance sem relacao com o ataque nao dispara.
check(not helper(FEN, 'e3f5'), 'lance irrelevante nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(196)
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
print('Beta 196 (avaliacao) verde.')
