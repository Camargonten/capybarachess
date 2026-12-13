"""Beta 187 (avaliacao/minerais): peao encurralado sem NENHUM lance
legal precificado no gatilho de peca encurralada da Beta 153.

Antes: peao bloqueado na frente e sem captura (portanto sem lance
legal nenhum), atacado com ganho pelo lance candidato, nao
disparava o gatilho — o peao entrava na varredura como limite
documentado da Beta 153 (promocao/en passant mudariam a conta).
Agora o peao entra so no caso seguro: sem lance legal nenhum nao
ha promocao nem en passant para contar, e a precificacao por
respostas decide o valor. Cavalo que encurrala o peao a4
bloqueado pelo bispo a3: 550 -> 650 (o peao); espelho das pretas
-550 -> -650. Peao com qualquer lance legal (a3 livre para
empurrar), peao defendido (torre na coluna) e lance irrelevante
nao disparam. PRECISION_VERSION 52. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta187_eval.py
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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 52')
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


# Cavalo a6->c5 ataca o peao a4 preto, bloqueado pelo bispo a3 e
# sem captura: peao sem lance legal nenhum.
FEN = '6k1/8/N7/8/p7/B7/8/6K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a6c5')
check(not list(board.generate_legal_moves(
    from_mask=chess.BB_SQUARES[chess.A4])),
    'peao a4 sem lance legal apos o candidato')
check(helper(FEN, 'a6c5'), 'peao encurralado dispara')
check(candidate_cp(FEN, 'a6c5') == 650,
      'peao precificado pelas respostas (650, nao 550)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo a3->c4 ataca o peao a5 branco,
# bloqueado pelo bispo a6 preto.
FENB = '6K1/8/b7/P7/8/n7/8/6k1 b - - 0 1'
check(helper(FENB, 'a3c4', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'a3c4') == -650,
      'espelho precificado (-650, nao -550)')

# Peao com lance legal (a3 livre para empurrar): limite da
# Beta 153 intacto, nada dispara.
check(not helper('6k1/8/N7/8/p7/8/8/6K1 w - - 0 1', 'a6c5'),
      'peao com fuga para empurrar nao dispara')
# Peao defendido pela torre na coluna: ganho abaixo de um peao.
check(not helper('r5k1/8/N7/8/p7/B7/8/6K1 w - - 0 1', 'a6c5'),
      'peao defendido nao dispara')
# Lance irrelevante (rei anda) nao ataca nem cobre o peao.
check(not helper(FEN, 'g1g2'), 'lance irrelevante nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(187)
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
print('Beta 187 (avaliacao) verde.')
