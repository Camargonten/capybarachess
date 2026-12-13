"""Beta 191 (avaliacao/minerais): peao encurralado com lances
legais, mas todos os destinos atacados, precificado no gatilho
da peca encurralada (Beta 153/187).

Era o subconjunto que faltava: a Beta 187 so precificava o peao
sem NENHUM lance legal; com lance legal para casa atacada o peao
seguia sem preco, embora mover perca o peao do mesmo jeito.
Cavalo a6->c5 ataca o peao a4, cujo unico lance legal (a3) e
atacado pelo peao b2: dispara e precifica pelas respostas
(320 -> 420 na casa, espelho -420). Peao com destino nao
atacado, peao defendido (ganho menor que um peao) e lance sem
relacao nao disparam; o peao sem lance legal da Beta 187 segue
disparando (650). PRECISION_VERSION 56. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.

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
    PRECISION_VERSION, _heuristic_evaluation, _quiet_trapped_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 56')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_trapped_threat(
        board, white, chess.Move.from_uci(uci))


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


# Cavalo a6->c5 ataca o peao a4; o unico lance legal do peao
# (a3) e atacado pelo peao b2: todos os destinos atacados.
FEN = '4k3/8/N7/8/p7/8/1P6/4K3 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a6c5')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(helper(FEN, 'a6c5'), 'peao com destinos atacados dispara')
check(candidate_cp(FEN, 'a6c5') == 420,
      'peao precificado pelas respostas (420, nao 320)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo a3->c4 ataca o peao a5, cujo unico
# lance legal (a6) e atacado pelo peao b7.
FENB = '4k3/1p6/8/P7/8/n7/8/4K3 b - - 0 1'
check(helper(FENB, 'a3c4', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'a3c4') == -420,
      'espelho precificado (-420)')

# Fuga segura: sem o peao b2, a3 nao e atacada e o ataque e simples.
check(not helper('4k3/8/N7/8/p7/8/8/4K3 w - - 0 1', 'a6c5'),
      'destino nao atacado nao dispara')
# Peao defendido pelo peao b5: ganho menor que um peao, sem preco.
check(not helper('4k3/8/N7/1p6/p7/8/1P6/4K3 w - - 0 1', 'a6c5'),
      'peao defendido nao dispara')
# Lance sem relacao com o peao nao dispara.
check(not helper(FEN, 'a6b4'), 'lance irrelevante nao dispara')
# Regressao Beta 187: peao sem lance legal nenhum (bloqueado
# pelo bispo a3) segue disparando e precificando (650).
FEN187 = '6k1/8/N7/8/p7/B7/8/6K1 w - - 0 1'
check(helper(FEN187, 'a6c5'), 'beta187 sem lance legal segue disparando')
check(candidate_cp(FEN187, 'a6c5') == 650,
      'beta187 precificado (650)')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(191)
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
            _quiet_trapped_threat(board, board.turn == chess.BLACK, mv)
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
print('Beta 191 (avaliacao) verde.')
