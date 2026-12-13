"""Beta 197 (avaliacao/minerais): remocao do defensor unico com
rei recapturador impedido e atacante que so ataca depois
precificada no gatilho proprio.

Era o limite documentado da Beta 186: la o atacante ja atacava
o alvo antes do lance. Aqui nenhum atacante efetivo atacava
antes (fora a origem): quem ataca depois e a peca descoberta
pela saida da movida da linha dela, ou liberada da cravada
quando o cravador — o defensor capturado — cai. Cavalo b6xc4
captura a dama cravadora e unica defensora do cavalo e6
encurralado: 1720 -> 2020 na casa (espelho -2020). Bispo
d7xe6 descobre a torre sobre o bispo d8, mas o bispo foge:
dispara para precificar e nao infla (1000, espelho -1000).
Sem defesa da movida o rei recaptura legal e nao dispara;
segundo defensor, atacante ja efetivo antes (Beta 186),
lance quieto e tabuleiro sem o lance na pilha nao disparam.
PRECISION_VERSION 54. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta189_eval.py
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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 54')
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


# Caso despinado: cavalo b6xc4 captura a dama c4, que cravava a
# torre e4 no rei h4 e era a unica defensora do cavalo e6 preto,
# encurralado (todas as fugas atacadas por brancas). O cavalo
# pousa defendido (torre e4 e cavalo e3) com o rei b5 como unico
# recapturador, impedido pela defesa. Antes da Beta 197: 1720.
FENU = '8/1P2P1P1/1N1PnP1P/1k6/1Pq1R2K/2P1N1P1/8/8 w - - 0 1'
board = chess.Board(FENU)
fen_before = board.fen()
board.push_uci('b6c4')
check(board.is_pinned(chess.WHITE, chess.E4) is False
      and not board.is_check(), 'torre liberada sem xeque')
check(helper(FENU, 'b6c4'), 'defensor removido despinando dispara')
check(candidate_cp(FENU, 'b6c4') == 2020,
      'alvo encurralado precificado pelas respostas (2020, nao 1720)')
board = chess.Board(FENU)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo b3xc5 captura a dama c5 cravadora
# do unico defensor do cavalo e3 branco encurralado.
FENB = '8/8/2p1n1p1/1pQ1r2k/1K6/1n1pNp1p/1p2p1p1/8 b - - 0 1'
check(helper(FENB, 'b3c5', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'b3c5') == -2020,
      'espelho precificado (-2020, nao -1720)')

# Caso descoberto: bispo d7xe6 captura o cavalo unico defensor
# do bispo d8 e descobre a torre d1; o rei e5 e o unico
# recapturador, impedido pelo peao f5. O bispo d8 foge (c7/b6
# livres): dispara para precificar, mas nao infla (1000).
FEND = '3b4/3B4/4nP2/4kPP1/1P6/6P1/8/3R2K1 w - - 0 1'
check(helper(FEND, 'd7e6'), 'atacante descoberto dispara')
check(candidate_cp(FEND, 'd7e6') == 1000,
      'ameaca paravel nao infla (1000)')
check(helper('3r2k1/8/6p1/1p6/4Kpp1/4Np2/3b4/3B4 b - - 0 1',
             'd2e3', white=False), 'espelho descoberto dispara')
check(candidate_cp('3r2k1/8/6p1/1p6/4Kpp1/4Np2/3b4/3B4 b - - 0 1',
                   'd2e3') == -1000, 'espelho descoberto nao infla')

# Sem defesa da peca movida (sem peao f5): o rei recaptura
# legal e o caso nao e deste gatilho.
check(not helper('3b4/3B4/4nP2/4k1P1/1P6/6P1/8/3R2K1 w - - 0 1',
                 'd7e6'), 'rei recapturando legal nao dispara')
# Segundo defensor (cavalo c6 tambem defende d8): nao e unico.
check(not helper('3b4/3B4/2n1nP2/4kPP1/1P6/6P1/8/3R2K1 w - - 0 1',
                 'd7e6'), 'segundo defensor nao dispara')
# Atacante ja efetivo antes (bispo f7xe6, torre d1 ja atacava
# d8): territorio da Beta 186, nao deste gatilho.
FENA = '3b4/5B2/4nP2/4kPP1/1P6/6P1/8/3R2K1 w - - 0 1'
check(not helper(FENA, 'f7e6'), 'atacante antes nao dispara aqui')
board = chess.Board(FENA)
board.push_uci('f7e6')
check(_quiet_defender_removal_king_threat(
    board, True, chess.Move.from_uci('f7e6'), was_capture=True),
    'atacante antes e o caso da Beta 186')
# Lance quieto nao remove defensor nenhum.
check(not helper(FEND, 'd7e6', was_capture=False),
      'lance quieto nao dispara')
# Sem o lance no topo da pilha nao ha como saber quem foi
# capturado nem quem ele defendia.
board = chess.Board(FEND)
check(not _quiet_defender_removal_king_discovered_threat(
    board, True, chess.Move.from_uci('d7e6'), was_capture=True),
    'sem pilha nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(197)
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
print('Beta 197 (avaliacao) verde.')
