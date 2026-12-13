"""Beta 219 (avaliacao/minerais): cavalo de quem moveu ja
pronto para a casa das linhas do rei liga a copia de
conferencia do mate quieto mesmo com candidato irrelevante
— o salto e conferido lance a lance.

Era um limite restante documentado da Beta 218: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao captura
o defensor, sem peao de quem moveu na segunda..setima com
promocao nas linhas, sem cavalo pronto para o anel e sem
deslizante pronta para a zona/linhas seguia sem preco mesmo
com o mate em 1 seguinte existindo (salto de cavalo para
casa das linhas descobrindo a deslizante). Com cavalo em d5
pronto para Nb4 descobrindo o bispo a8 contra o rei em e4
(casa vazia b4 da fileira do rei, apoiada pelo peao c3 e sem
ataque das pretas), o lance quieto de rei a1-b1 — que nao
toca zona, linhas, diagonal nem anel e nao captura defensor
nenhum — valia o material parado (1470) embora Nb4# fosse
mate em 1 (bispo a8 cobre d5, peoes cobrem e5/f5/f4/e3/f3 e
o cavalo cobre d3; a unica resposta legal, b3-b2, nao para
o salto). Agora o recorte cavalo + casa livre das linhas +
apoio de outra peca de quem moveu + sem ataque do adversario
liga a copia para qualquer candidato e o mate e conferido
lance a lance: ameaca precificada pelas respostas em 9980 e
espelho -9980 ponta a ponta nas pretas.
Negativos: sem apoio na casa do mate (sem o peao c3, sem
mate em 1), casa do mate ocupada por peao adversario em b4,
casa defendida pela torre adversaria em b8 (ataca b4 pela
coluna) e cavalo longe das linhas nao disparam.
PRECISION_VERSION 84. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas, nao ha cavalo pronto para o anel, nenhuma deslizante
pronta para a zona nem para as linhas e nenhum cavalo
pronto para as linhas (casa ocupada, sem apoio ou defendida
ficam fora pelo custo).

DATABASE_PATH=<descartavel> python3 tests/test_beta222_eval.py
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
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_fork_value, _quiet_mate_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 84')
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


def material_cp(position):
    total = 0
    for piece in position.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


# Cavalo em d5 pronto para Nb4# (casa vazia b4 da fileira do
# rei e4, apoio do peao c3, sem ataque preto): o rei a1-b1 e
# irrelevante e antes nem ligava a copia (valia 1470). Agora
# o recorte liga a copia e o mate e conferido lance a lance:
# 9980 pelas respostas. O peao preto em b3 existe so para o
# adversario ter lance legal sem abrir fuga nem bloquear a
# diagonal a8-e4; o cavalo c1 cobre d3 sem disparar sozinho.
FEN = 'B7/8/8/3N4/4kPP1/1pP3P1/5PP1/K1N5 w - - 0 1'
check(helper(FEN, 'a1b1'),
      'cavalo pronto p/ linhas liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a1b1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'mate descoberto do cavalo precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'a1b1') == (9980, 2),
      'quieto das brancas precificado ponta a ponta (9980)')

# Espelho das pretas: cavalo em d4 pronto para Nb5#
# descobrindo o bispo a1 contra o rei e5 (casa vazia b5 da
# fileira do rei, apoio do peao c6), rei a8-b8 irrelevante e
# o mate seguinte precificado ponta a ponta.
FENB = 'k1n5/5pp1/1Pp3p1/4Kpp1/3n4/8/8/b7 b - - 0 1'
check(helper(FENB, 'a8b8', white=False),
      'espelho das pretas liga a copia com cavalo pronto')
board = chess.Board(FENB)
board.push_uci('a8b8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'a8b8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem apoio na casa do mate (sem o peao c3, sem
# mate em 1), casa do mate ocupada por peao adversario em b4,
# casa defendida pela torre adversaria em b8 (ataca b4 pela
# coluna) e cavalo longe das linhas nao disparam.
# Beta 220: nos dois negativos do meio o apoio do peao c3 virou
# cavalo em a6 (e os peoes f4/f2 sairam) — os peoes c3/f4/f2
# avancariam para casas das linhas do rei e ligariam a copia
# pelo recorte de peao da Beta 220, mudando a intencao destes
# negativos (casa ocupada/defendida do cavalo).
check(not helper('B7/8/8/3N4/4kPP1/1p4P1/5PP1/K1N5 w - - 0 1', 'a1b1'),
      'sem apoio na casa do mate nao dispara')
check(not helper('B7/8/N7/3N4/1p2k1P1/1p6/6P1/K1N5 w - - 0 1', 'a1b1'),
      'casa do mate ocupada nao dispara')
check(not helper('Br6/8/N7/3N4/4k1P1/1p6/6P1/K1N5 w - - 0 1', 'a1b1'),
      'casa defendida pelo adversario nao dispara')
check(not helper('B6N/8/8/8/4kPP1/1pP3P1/5PP1/K1N5 w - - 0 1', 'a1b1'),
      'cavalo longe das linhas nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(219)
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
print('Beta 219 (avaliacao) verde.')
