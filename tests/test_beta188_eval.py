"""Beta 188 (avaliacao/minerais): captura do defensor unico do
alvo encurralado precificada no gatilho proprio, fim da cadeia.

Era o limite restante documentado da Beta 153: quando o lance
captura o defensor do alvo encurralado, mas a peca movida nao
ataca o alvo nem cobre fuga dele, o gatilho de relevanca nao
disparava e o alvo valia o material parado. Agora, sem nenhum
recapturador efetivo da peca movida (com recapturador comum e a
Beta 160; com o rei como unico, a Beta 186), capturado como
unico defensor efetivo antes, alvo indefeso e sem fuga legal
para casa nao atacada depois, a precificacao por respostas
decide o valor. Bispo f6xe7 captura o cavalo unico defensor do
bispo c8 encurralado: 900 -> 1130 (o bispo); espelho das pretas
-900 -> -1130. Fuga livre, segundo defensor, lance quieto,
captura do proprio alvo e tabuleiro sem o lance na pilha nao
disparam. PRECISION_VERSION 53. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.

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
    _quiet_trapped_defender_removal_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 53')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True, was_capture=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_trapped_defender_removal_threat(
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


# Bispo f6xe7 captura o cavalo unico defensor do bispo c8 preto,
# encurralado (fugas b7/a6/d7/e6 todas atacadas ou defendidas) e
# atacado pela torre c1; a peca movida nao ataca o alvo.
FEN = '2b3k1/4n3/P3PB2/1P1P4/8/8/8/2R3K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('f6e7')
check(not list(board.attackers(chess.BLACK, chess.E7)),
      'peca movida sem recapturador apos o candidato')
check(helper(FEN, 'f6e7'), 'defensor unico removido dispara')
check(candidate_cp(FEN, 'f6e7') == 1130,
      'alvo encurralado precificado pelas respostas (1130, nao 900)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: bispo f3xe2 captura o cavalo unico defensor
# do bispo c1 branco, atacado pela torre c8.
FENB = '2r3k1/8/8/8/1p1p4/p3pb2/4N3/2B3K1 b - - 0 1'
check(helper(FENB, 'f3e2', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'f3e2') == -1130,
      'espelho precificado (-1130, nao -900)')

# Fuga livre (sem peao e6, d7 nao atacada): alvo nao encurralado.
check(not helper('2b3k1/4n3/P4B2/1P1P4/8/8/8/2R3K1 w - - 0 1',
                 'f6e7'),
      'alvo com fuga para casa livre nao dispara')
# Segundo defensor (cavalo b6 tambem defende c8): nao e unico.
check(not helper('2b3k1/4n3/Pn2PB2/1P1P4/8/8/8/2R3K1 w - - 0 1',
                 'f6e7'),
      'segundo defensor nao dispara')
# Lance quieto nao remove defensor nenhum.
check(not helper(FEN, 'c1c2', was_capture=False),
      'lance quieto nao dispara')
# Capturar o proprio alvo nao e remocao de defensor.
check(not helper(FEN, 'c1c8'), 'captura do alvo nao dispara')
# Sem o lance no topo da pilha nao ha como saber quem foi capturado.
board = chess.Board(FEN)
check(not _quiet_trapped_defender_removal_threat(
    board, True, chess.Move.from_uci('f6e7'), was_capture=True),
    'sem pilha nao dispara')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(188)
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
            _quiet_trapped_defender_removal_threat(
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
print('Beta 188 (avaliacao) verde.')
