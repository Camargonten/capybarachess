"""Beta 190 (avaliacao/minerais): remocao do defensor unico com
rei recapturador impedido e a propria peca movida como novo
atacante precificada no gatilho da Beta 197.

Era o subconjunto que faltava naquele gatilho: o atacante que
so ataca depois do lance podia ser a peca descoberta ou a
liberada da cravada, mas nao a propria movida pousando atacante
(sem atacar efetivamente o alvo da origem — com ataque antes e
a Beta 186, conferido na posicao anterior). Bispo b2xd4 captura
a dama unica defensora do cavalo e5, pousa defendido pelo peao
e3 com o rei c4 como unico recapturador (impedido pela defesa)
e ataca o cavalo da casa nova: dispara e precifica pelas
respostas; o cavalo foge (f3 livre), entao o valor nao infla
(710, espelho -710) — igual ao caso descoberto da Beta 197.
Sem defesa da movida o rei recaptura legal; segundo defensor,
atacante ja efetivo antes (Beta 186), lance quieto e tabuleiro
sem o lance na pilha nao disparam. PRECISION_VERSION 55. Livro
sem linhas novas; minerais sem numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta191_eval.py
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
    _quiet_defender_removal_king_discovered_threat,
    _quiet_defender_removal_king_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 55')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True, was_capture=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_defender_removal_king_discovered_threat(
        board, white, chess.Move.from_uci(uci),
        was_capture=was_capture)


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


# Bispo b2xd4 captura a dama d4, unica defensora do cavalo e5.
# O bispo pousa defendido (peao e3) com o rei c4 como unico
# recapturador, impedido pela defesa, e ataca o cavalo da casa
# nova sem o atacar da origem (a dama bloqueava a diagonal).
# O cavalo foge para f3: dispara para precificar e nao infla.
FEN = '8/8/4P1P1/1P1PnP2/2kq4/4P2P/1BP5/K7 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b2d4')
check(not board.is_check(), 'bispo pousa sem xeque')
check(helper(FEN, 'b2d4'), 'movida como novo atacante dispara')
check(candidate_cp(FEN, 'b2d4') == 710,
      'ameaca paravel nao infla (710)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: bispo b7xd5 captura a dama d5, unica
# defensora do cavalo e4 branco.
FENB = 'k7/1bp5/4p2p/2KQ4/1p1pNp2/4p1p1/8/8 b - - 0 1'
check(helper(FENB, 'b7d5', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'b7d5') == -710,
      'espelho precificado (-710)')

# Sem defesa da peca movida (sem peao e3): o rei recaptura legal
# e o caso nao e deste gatilho.
check(not helper('8/8/4P1P1/1P1PnP2/2kq4/6P1/1BP5/K7 w - - 0 1',
                 'b2d4'), 'rei recapturando legal nao dispara')
# Segundo defensor (peao d6 tambem defende e5): nao e unico.
check(not helper('8/8/3p2P1/1P1PnP2/2kq4/4P2P/1BP5/K7 w - - 0 1',
                 'b2d4'), 'segundo defensor nao dispara')
# Atacante ja efetivo antes (bispo f7xe6, torre d1 ja atacava
# d8): territorio da Beta 186, nao deste gatilho (caso da
# Beta 197, conferido de novo com a extensao).
FENA = '3b4/5B2/4nP2/4kPP1/1P6/6P1/8/3R2K1 w - - 0 1'
check(not helper(FENA, 'f7e6'), 'atacante antes nao dispara aqui')
board = chess.Board(FENA)
board.push_uci('f7e6')
check(_quiet_defender_removal_king_threat(
    board, True, chess.Move.from_uci('f7e6'), was_capture=True),
    'atacante antes e o caso da Beta 186')
# Lance quieto nao remove defensor nenhum.
check(not helper(FEN, 'b2d4', was_capture=False),
      'lance quieto nao dispara')
# Sem o lance no topo da pilha nao ha como saber quem foi
# capturado nem quem ele defendia.
board = chess.Board(FEN)
check(not _quiet_defender_removal_king_discovered_threat(
    board, True, chess.Move.from_uci('b2d4'), was_capture=True),
    'sem pilha nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(190)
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
        was_capture = board.is_capture(mv)
        board.push(mv)
        try:
            _quiet_defender_removal_king_discovered_threat(
                board, board.turn == chess.BLACK, mv,
                was_capture=was_capture)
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
print('Beta 190 (avaliacao) verde.')
