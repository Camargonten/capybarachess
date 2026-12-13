"""Beta 217 (avaliacao/minerais): deslizante de quem moveu
ja pronta para o mate na zona de perigo liga a copia de
conferencia do mate quieto mesmo com candidato
irrelevante — o mate e conferido lance a lance.

Era um limite restante documentado da Beta 216: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao captura
o defensor, sem peao de quem moveu na segunda..setima com
promocao nas linhas, sem cavalo pronto para o anel e sem
deslizante pronta para a zona seguia sem preco mesmo com
o mate em 1 seguinte existindo. Com torre em e1 pronta
para Te8# (casa vazia e8 da zona do rei em g8, apoiada
pelo bispo g6 e sem ataque das pretas), o lance quieto de
rei h1-g1 — que nao toca zona, linhas, diagonal nem anel
e nao captura defensor nenhum — valia o material parado
(1060) embora Te8# fosse mate em 1 (bispos f6/g6 cobrem
f7/g7/h7, a torre cobre f8/h8). Agora o recorte
deslizante + casa livre da zona + apoio de outra peca de
quem moveu + sem ataque do adversario liga a copia para
qualquer candidato e o mate e conferido lance a lance:
ameaca precificada pelas respostas em 9980 e espelho
-9980 ponta a ponta nas pretas. Nas brancas o ponta a
ponta segue 1060 pelo teto preexistente de 2 ameacas de
mate precificadas por posicao (consumido antes pelos
bispos que tambem preservam o mate), como documentado na
Beta 206; o valor direto pelas respostas segue 9980.
Negativos: sem apoio na casa do mate (sem o bispo g6, sem
mate), casa do mate ocupada por torre adversaria em e8,
casa defendida pela torre adversaria em a8 (ataca e8) e
deslizante longe (torre em a1) nao disparam.
PRECISION_VERSION 83. Livro sem linhas novas; minerais
sem numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas, nao ha cavalo pronto para o anel pelo recorte da
Beta 216 e nenhuma deslizante pronta para a zona pelo
recorte da Beta 217 (casa ocupada, sem apoio ou defendida
pelo adversario ficam fora pelo custo).

DATABASE_PATH=<descartavel> python3 tests/test_beta217_eval.py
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

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 83')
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


# Torre em e1 pronta para Te8# (casa vazia da zona do rei
# g8, apoio do bispo g6, sem ataque preto): o rei h1-g1 e
# irrelevante e antes nem ligava a copia (valia 1060).
# Agora o recorte liga a copia e o mate e conferido lance
# a lance: 9980 pelas respostas. O peao preto em a3 existe
# so para o adversario ter lance legal sem abrir fuga.
FEN = '6k1/8/5BB1/8/8/p7/8/4R2K w - - 0 1'
check(helper(FEN, 'h1g1'),
      'deslizante pronta p/ zona liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('h1g1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'mate da torre precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Ponta a ponta nas brancas: teto de 2 ameacas consumido
# antes (Beta 206); o valor direto acima segue 9980.
check(candidate(FEN, 'h1g1') == (1060, None),
      'quieto das brancas fora do teto de ameacas (1060)')

# Espelho das pretas: torre em e8 pronta para Te1# (casa
# vazia da zona do rei g1, apoio do bispo g3), rei h8-g8
# irrelevante e o mate seguinte precificado ponta a ponta.
FENB = '4r2k/8/P7/8/8/5bb1/8/6K1 b - - 0 1'
check(helper(FENB, 'h8g8', white=False),
      'espelho das pretas liga a copia com torre pronta')
board = chess.Board(FENB)
board.push_uci('h8g8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'h8g8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem apoio na casa do mate (sem o bispo g6,
# sem mate em 1), casa do mate ocupada por torre adversaria
# em e8, casa defendida pela torre adversaria em a8 (ataca
# e8 pela fileira) e torre longe da zona (a1) nao disparam.
check(not helper('6k1/8/5B2/8/8/p7/8/4R2K w - - 0 1', 'h1g1'),
      'sem apoio na casa do mate nao dispara')
check(not helper('4r1k1/8/5BB1/8/8/p7/8/4R2K w - - 0 1', 'h1g1'),
      'casa do mate ocupada nao dispara')
check(not helper('r5k1/8/5BB1/8/8/p7/8/4R2K w - - 0 1', 'h1g1'),
      'casa defendida pelo adversario nao dispara')
check(not helper('6k1/8/5BB1/8/8/p7/8/R6K w - - 0 1', 'h1g1'),
      'deslizante longe da zona nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(217)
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
print('Beta 217 (avaliacao) verde.')
