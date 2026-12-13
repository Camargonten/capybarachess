"""Beta 216 (avaliacao/minerais): cavalo de quem moveu ja
pronto para o salto do mate no anel do rei liga a copia de
conferencia do mate quieto mesmo com candidato
irrelevante — o salto e conferido lance a lance.

Era um limite restante documentado da Beta 215: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao captura
o defensor, sem peao de quem moveu na segunda..setima com
promocao nas linhas e sem cavalo pronto para o anel seguia
sem preco mesmo criando/preservando o mate. Com cavalo em
e4 atacando d6 (casa vazia do anel do rei em e8, apoiada
pela dama em d1 e sem ataque das pretas), o lance quieto
de rei h1-g1 — que nao toca zona, linhas, diagonal nem
anel e nao captura defensor nenhum — valia o material
parado (1950) embora e4-d6# fosse mate em 1 (dama cobre
d7/d8, bispo g5 cobre e7/d8, torre f1 cobre f7/f8).
Agora o recorte cavalo + casa livre do anel + apoio de
outra peca de quem moveu + sem ataque do adversario liga
a copia para qualquer candidato (raro: ~2% dos lances
quietos nas amostras da Beta 216) e o salto e conferido
lance a lance: ameaca precificada pelas respostas em
9980 e espelho -9980 ponta a ponta nas pretas. Nas
brancas o ponta a ponta segue 1950 pelo teto preexistente
de 2 ameacas de mate precificadas por posicao (consumido
antes pelo rei/torre/dama que tambem preservam o mate),
como documentado na Beta 206. Negativos: sem apoio na
casa do salto (torre em a1, sem mate), casa do anel
ocupada por peao adversario (sem mate), casa defendida
por bispo adversario em e5 (ataca d6/f6) e cavalo longe
do anel nao disparam. PRECISION_VERSION 81. Livro sem
linhas novas; minerais sem numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas e nao ha cavalo pronto para o salto do mate no
anel pelo recorte da Beta 216 (casa ocupada, sem apoio ou
defendida pelo adversario ficam fora pelo custo).

DATABASE_PATH=<descartavel> python3 tests/test_beta216_eval.py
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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 81')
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


# Cavalo em e4 pronto para d6# (anel do rei e8, casa livre,
# apoio da dama d1, sem ataque preto): o rei h1-g1 e
# irrelevante e antes nem ligava a copia (valia 1950).
# Agora o recorte liga a copia e o salto e conferido lance
# a lance: 9980 pelas respostas. O peao preto em h5 existe
# so para o adversario ter lance legal (h5-h4).
FEN = '4k3/8/8/6Bp/4N3/8/8/3Q1R1K w - - 0 1'
check(helper(FEN, 'h1g1'),
      'cavalo pronto p/ anel liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('h1g1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'salto do cavalo precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Ponta a ponta nas brancas: teto de 2 ameacas consumido
# antes (Beta 206); o valor direto acima segue 9980.
check(candidate(FEN, 'h1g1') == (1950, None),
      'quieto das brancas fora do teto de ameacas (1950)')

# Espelho das pretas: cavalo em e5 pronto para d3# (anel do
# rei e1, apoio da dama d8), rei h8-g8 irrelevante e o salto
# seguinte precificado ponta a ponta.
FENB = '3q1r1k/8/8/4n3/6bP/8/8/4K3 b - - 0 1'
check(helper(FENB, 'h8g8', white=False),
      'espelho das pretas liga a copia com cavalo pronto')
board = chess.Board(FENB)
board.push_uci('h8g8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'h8g8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem apoio na casa do salto (torre em a1 no
# lugar da dama, sem mate em 1), casa do anel ocupada por
# peao adversario em d6 (sem mate), casa defendida pelo
# bispo adversario em e5 (ataca d6/f6) e cavalo longe do
# anel (a4) nao disparam.
check(not helper('4k3/8/8/6Bp/4N3/8/8/R4R1K w - - 0 1', 'h1g1'),
      'sem apoio na casa do salto nao dispara')
check(not helper('4k3/8/3p4/6Bp/4N3/8/8/R4R1K w - - 0 1', 'h1g1'),
      'casa do anel ocupada nao dispara')
# Beta 218: nesta posicao o recorte das linhas liga a
# copia (dama d1 ataca e1 da coluna do rei, apoiada pela
# torre f1 e sem ataque preto) e o Qd8# seguinte e
# conferido lance a lance — mate de verdade, entao
# dispara; o ponta a ponta segue 1620 pelo teto (abaixo).
check(helper('4k3/8/8/4b1Bp/4N3/8/8/3Q1R1K w - - 0 1', 'h1g1'),
      'casa defendida mas mate nas linhas dispara (Beta 218)')
check(candidate('4k3/8/8/4b1Bp/4N3/8/8/3Q1R1K w - - 0 1',
                'h1g1') == (1620, None),
      'defendido segue no valor comum (1620)')
# Beta 217: com o cavalo longe a copia agora roda pela
# deslizante pronta (torre f1 ataca f6 vazia da zona,
# apoiada pelo bispo g5 e sem ataque preto) e o Qd8# e
# conferido lance a lance; o ponta a ponta segue 1950
# pelo teto de ameacas (conferido acima nas brancas).
check(helper('4k3/8/8/6Bp/N7/8/8/3Q1R1K w - - 0 1', 'h1g1'),
      'cavalo longe: copia roda pela deslizante pronta (Beta 217)')
check(not helper('4k3/8/8/6Bp/N7/8/8/R2Q3K w - - 0 1', 'h1g1'),
      'cavalo e torre longe do anel nao disparam')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(216)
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
print('Beta 216 (avaliacao) verde.')
