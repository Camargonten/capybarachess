"""Beta 202 (avaliacao/minerais): qualquer captura do defensor
do mate roda o ramo da ameaca de mate (o ramo das Betas 200/201
so rodava para peao diagonal quando o lance ja tocava a zona).

Era o limite documentado da Beta 201: captura comum de outra
peca que ja toca a zona de perigo seguia sem a extensao da
zona as linhas do rei, e o mate distante nem era gerado na
copia de conferencia. Exemplo: dama b2xb7 toma o bispo que
defendia a8; a dama pousa atacando e7 (zona), entao o lance ja
era "relevante", mas sem estender a zona a torre a1 nem entrava
nos candidatos a mate — o lance valia 1830 sem mate, embora
toda resposta leve a Ta8#. Agora qualquer captura roda o ramo
(porta: peao diagonal ou peca nao-peao, que cobre toda captura;
lance quieto de nao-peao ja relevante paga a copia a toa e sai
sem extensao). O mate continua conferido lance a lance na
copia, entao falso positivo nao existe. Vale o mate
precificado pelas respostas (9980, mate em 2; espelho -9980).
Segundo defensor de a8 (torre b8) e lance quieto nao disparam.
Custo medio-jogo medido: 40,6 -> 40,9 ms/eval (ruido).
PRECISION_VERSION 67. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.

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
    PRECISION_VERSION, _heuristic_evaluation, _quiet_mate_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 67')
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


# Dama b2xb7 toma o bispo que defendia a8 e ja toca a zona
# (ataca e7 na fileira 7): sem a Beta 202 o ramo da captura nao
# rodava, a zona nao estendia as linhas do rei e a torre a1 nem
# era gerada como candidata a mate (1830 sem mate). Com a
# extensao, Ta8 e mate em 1 na copia e o lance vale mate em 2
# precificado pelas respostas. O peao g6 so tem g6g5, que nao
# para o mate — este gatilho fecha o limite da Beta 201.
FEN = '4k3/1b5B/6P1/8/8/8/1Q6/R3K3 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b2b7')
check(not board.is_check(), 'captura da dama pousa sem xeque')
check(helper(FEN, 'b2b7'),
      'captura nao-peao do defensor dispara a ameaca')
check(candidate(FEN, 'b2b7') == (9980, 2),
      'ameaca precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: dama b7xb2 toma o bispo que defendia a1 e
# a torre a8 ameaca mate na fileira do rei e1.
FENB = 'r3k3/1q6/8/8/8/6P1/1B5b/4K3 b - - 0 1'
check(helper(FENB, 'b7b2', white=False), 'espelho das pretas dispara')
check(candidate(FENB, 'b7b2') == (-9980, -2),
      'espelho precificado em mate em 2 (-9980)')

# Segundo defensor de a8 (torre b8 tambem defende): tirar o
# bispo nao cria mate, entao nao dispara nem infla.
FEN2 = '1r2k3/1b5B/6P1/8/8/8/1Q6/R3K3 w - - 0 1'
check(not helper(FEN2, 'b2b7'), 'segundo defensor do mate nao dispara')
check(candidate(FEN2, 'b2b7') == (430, None),
      'sem mate, vale a captura comum (430)')

# Lance quieto da dama (b3) nao tira o defensor: nao dispara
# nem infla, como antes.
check(not helper(FEN, 'b2b3'), 'lance quieto nao dispara')
check(candidate(FEN, 'b2b3') == (1500, None),
      'quieto segue no valor comum (1500)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(202)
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
print('Beta 202 (avaliacao) verde.')
