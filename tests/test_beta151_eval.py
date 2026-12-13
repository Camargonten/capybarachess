"""Beta 151 (frente avaliacao/minerais/livro): espeto silencioso
precificado por respostas na heuristica sem motor.

Reproduzido antes: Bc1 (espeto na dama de g5 com a torre de h6
atras, sem xeque; a dama sai defendendo a torre e ainda perde a
troca Bxh6) valia o material parado (-650), empatava com lance
quieto de bispo que jogava fora a troca e nao saia no topo. A
heuristica so precificava ameaca silenciosa de garfo (Beta 149) e
cravada (Beta 150); espeto seguia sem preco. Agora candidato que
cria espeto (ou raio-X inverso, peca menor na frente) com ganho
SEE-lite de pelo menos um peao capturando a peca da frente ou a
de tras e precificado pela pior resposta legal, na mesma variante
barata do garfo/cravada, com o mesmo teto de 4 ameacas silenciosas
por posicao. Espeto que nao ganha (atras defendido, atacante caro,
linha bloqueada, peca propria atras, deslizante cravada fora da
linha) nao dispara e nao infla a avaliacao.
DATABASE_PATH=/tmp/b151eval.db python3 tests/test_beta152_eval.py
"""
import os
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
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_skewer_threat, classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 16 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# --- Espeto silencioso ganha a troca --------------------------------
# Bc1 espeta Qg5 com Rh6 atras, sem xeque. A melhor defesa (dama
# sai defendendo a torre) ainda perde a troca: Bxh6. Material
# parado -650, valor real -650 + (500 - 330) = -480.
FEN_SKEWER = '4k3/pp6/7r/6q1/8/B7/4NPPP/6K1 w - - 0 1'
board = chess.Board(FEN_SKEWER)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'a3c1'
      and ev['candidates'][0]['cp'] == -480 and ev['cp'] == -480,
      'espeto silencioso e o melhor candidato ganhando a troca')
ctx = context_of(board, 'a3c1')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'espeto silencioso nao sai mais como lance comum')
ctx = context_of(board, 'a3b2')
check(ctx.rank is not None and ctx.rank > 1 and ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'lance quieto que joga fora o espeto mostra a perda')
# Espelho das pretas: Bc8 espeta Qg4 com Rh3 atras, mesmo ganho
# invertido.
board_black = chess.Board(FEN_SKEWER).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'a6c8'
      and ev['candidates'][0]['cp'] == 480 and ev['cp'] == 480,
      'espelho pretas: espeto silencioso ganha a troca')

# --- Helper direto: gatilho so com espeto que ganha -----------------
board = chess.Board(FEN_SKEWER)
board.push_uci('a3c1')
check(_quiet_skewer_threat(board, True, chess.Move.from_uci('a3c1')),
      'helper: espeto em dama com torre atras dispara')
board = chess.Board(FEN_SKEWER)
board.push_uci('a3b2')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('a3b2')),
      'helper: lance quieto sem espeto nao dispara')
check(not _quiet_skewer_threat(chess.Board(), True,
                               chess.Move.from_uci('e2e4')),
      'helper: posicao inicial nao tem espeto')
# Raio-X inverso: torre na frente, dama atras. A melhor defesa e
# a dama sair defendendo a torre; capturar a torre defendida ainda
# ganha a troca: -650 + (500 - 330) = -480, igual ao espeto.
ev = _heuristic_evaluation(
    chess.Board('4k3/pp6/7q/6r1/8/B7/4NPPP/6K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'a3c1'
      and ev['candidates'][0]['cp'] == -480,
      'raio-X inverso (torre na frente, dama atras) ganha a troca')
# Espeto descoberto: o peao sai da diagonal e e o bispo de c1 que
# espeta a dama; a origem do lance esta na linha do espeto.
board = chess.Board('k7/pp6/7r/6q1/8/4P3/4NPPP/2B3K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['candidates'][0]['uci'] == 'e3e4'
      and ev['candidates'][0]['cp'] == -380,
      'espeto descoberto tambem ganha a troca')
board.push_uci('e3e4')
check(_quiet_skewer_threat(board, True, chess.Move.from_uci('e3e4')),
      'helper: espeto descoberto dispara')
# Dama atras de dama: a da frente sai defendendo a de tras, mas
# capturar a de tras ainda ganha a troca com folga.
ev = _heuristic_evaluation(
    chess.Board('4k3/pp6/7q/6q1/8/B7/4NPPP/6K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'a3c1'
      and ev['candidates'][0]['cp'] == -800,
      'espeto em dama com dama atras ganha a troca')

# --- Controle: espeto que nao ganha nao infla -----------------------
# Cavalo atras defendido pela dama: a dama sai defendendo o cavalo
# e capturar o cavalo defendido perde; gatilho nao dispara e Bc1
# fica no material parado (-470), sem premio inventado.
board = chess.Board('4k3/pp6/7n/6q1/8/B7/4NPPP/6K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(any(c['uci'] == 'a3c1' and c['cp'] == -470
          for c in ev['candidates']),
      'espeto com peca de tras defendida nao e premiado')
board.push_uci('a3c1')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('a3c1')),
      'helper: peca de tras defendida nao dispara')
# Atacante caro: torre espeta dama com torre atras, mas a dama sai
# defendendo a torre e capturar a torre com a torre nao ganha.
board = chess.Board('4k3/pp6/8/4q2r/8/8/5PPP/R5K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(all(c['uci'] != 'a1a5' for c in ev['candidates']),
      'espeto de torre em dama/torre nao e premiado')
board.push_uci('a1a5')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('a1a5')),
      'helper: atacante caro nao dispara')
# Linha bloqueada: peao entre a dama e a torre quebra o espeto.
# Beta 195: o bispo c1 espeta a dama f4 com o peao g5 atras,
# defendido so pela dama — o gatilho novo precifica a ameaca
# (pior resposta: dama toma h2 e a contra-captura come o ganho
# do bispo, -850 em vez do material parado -750).
board = chess.Board('4k3/pp6/7r/6p1/5q2/B7/4NPPP/6K1 w - - 0 1')
_real_multipv = analysis.ANALYSIS_FIRST_PASS_MULTIPV
try:
    analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
    ev = _heuristic_evaluation(board)
finally:
    analysis.ANALYSIS_FIRST_PASS_MULTIPV = _real_multipv
check(any(c['uci'] == 'a3c1' and c['cp'] == -850
          for c in ev['candidates']),
      'espeto bloqueado por peao nao e premiado')
board.push_uci('a3c1')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('a3c1')),
      'helper: linha bloqueada nao dispara')
# Peca propria atras da dama nao e espeto.
board = chess.Board('4k3/pp6/7R/6q1/8/B7/4NPPP/6K1 w - - 0 1')
board.push_uci('a3c1')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('a3c1')),
      'helper: peca propria atras nao dispara')
# Deslizante cravada: bispo cravado na coluna do rei nao captura
# fora da linha da cravada; sem a torre que crava, o mesmo espeto
# dispara (par de controle).
board = chess.Board('3rk3/pp6/7r/6q1/8/8/3B1PPP/3K4 b - - 0 1')
check(not _quiet_skewer_threat(board, True,
                               chess.Move.from_uci('e3d2')),
      'helper: bispo cravado fora da linha nao dispara')
board = chess.Board('4k3/pp6/7r/6q1/8/8/3B1PPP/3K4 b - - 0 1')
check(_quiet_skewer_threat(board, True, chess.Move.from_uci('e3d2')),
      'helper: mesmo espeto sem cravada dispara')

# --- Borda: posicao corrompida nao quebra ---------------------------
# Sem reis no tabuleiro a heuristica nao pode explodir (dado
# corrompido nao vira erro 500 na revisao).
board = chess.Board('8/8/7r/6q1/8/B7/8/8 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem reis nao quebra a heuristica')

# --- Regressao: posicao inicial intacta ----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta152_eval: tudo verde')
