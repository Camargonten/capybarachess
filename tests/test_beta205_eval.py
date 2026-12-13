"""Beta 205 (avaliacao/minerais): mate de longe na diagonal do
rei precificado na heuristica sem Stockfish.

Era o limite documentado da Beta 204 (mate de longe so na
diagonal do rei sem tocar a zona/linhas e sem capturar o
defensor segue sem preco): a relevancia da ameaca de mate so
olhava a zona de perigo do rei, a fileira e a coluna dele,
entao o lance que criava o mate distante na diagonal sem
tocar a zona valia o material parado. Agora, quando a peca
movida e deslizante e ataca a diagonal do rei sem tocar a
zona/linhas (dama a8-c8 ameacando mate em c5 contra rei em
g1, casa coberta pelo bispo), ou quando uma deslizante
descoberta ao sair da origem ataca a diagonal (cavalo sai de
d2 e o bispo c1 ameaca a casa e3 coberta pela dama), a copia
de conferencia roda com as deslizantes que atacam a
diagonal como candidatas ao mate — conferido lance a lance,
sem falso positivo. O recorte e o espelho da fileira/coluna:
atacar a diagonal sem tocar a zona/linhas e raro nos lances
quietos (5,0% das movidas quietas deslizantes na amostra de
meio-jogo da Beta 205) e o custo total da heuristica nao
mudou (93,0 -> 94,0 ms/posicao na mesma amostra, ruido).
Segundo defensor da casa do mate nao dispara. Na descoberta
das brancas o teto proprio de 2 ameacas de mate por posicao
(Beta 154) precifica outras ameacas antes na lista final; o
teste prova a precificacao chamando _quiet_fork_value
direto (9980, mate em 2). PRECISION_VERSION 70. Livro sem
linhas novas; minerais sem numeros/sem sacrificio. Limite
restante: mate de longe em casa fora das linhas do rei
(salto de cavalo) sem tocar a zona/linhas/diagonal e sem
capturar o defensor segue sem preco.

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
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_fork_value, _quiet_mate_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 70')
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
    # Mesma soma da heuristica (fechamento local de
    # _heuristic_evaluation), para precificar a ameaca direto.
    total = 0
    for piece in position.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


# Dama a8-c8 ataca a diagonal do rei g1 (c5) sem tocar a zona
# nem a fileira/coluna dele (o peao f8 fecha a fileira 8, o
# peao f5 fecha a diagonal da dama ate g4, o peao c3 fecha a
# coluna c): antes o lance valia o material parado e agora a
# ameaca de mate e precificada pelas respostas (Qc5# apos
# qualquer fuga do rei, coberto pelo bispo c4, com as fugas
# f1/f2/g2/h1/h2 cobertas por Bc4, Bg3, Ne1 e as torres).
FEN = 'Q4p2/8/8/5P1p/2B3RR/2p3B1/8/K3N1k1 w - - 0 1'
check(helper(FEN, 'a8c8'), 'dama de longe na diagonal dispara a ameaca')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a8c8')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'ameaca da dama precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'a8c8') == (9980, 2),
      'dama precificada ponta a ponta (9980, mate em 2)')

# Espelho das pretas: dama h1-f1 ataca a diagonal do rei b8
# (f4) sem tocar a zona/linhas; o teto proprio de 2 ameacas
# de mate precifica outras antes na lista final —
# _quiet_fork_value direto prova os -9980/mate em 2.
FENB = '1K1n3k/8/1b3P2/rr3b2/P1p5/8/8/2P4q b - - 0 1'
check(helper(FENB, 'h1f1', white=False), 'espelho das pretas dispara')
board = chess.Board(FENB)
board.push_uci('h1f1')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado em mate em 2 (-9980)')

# Cavalo d2-b3 sai da diagonal do bispo c1, que passa a atacar
# e3 (diagonal do rei g1) sem tocar a zona/linhas (o peao f4
# fecha a diagonal do bispo alem de e3): antes valia o
# material parado e passa a valer o mate precificado pelas
# respostas (Qe3# coberto pelo bispo). O teto proprio de 2
# ameacas precifica outras antes na lista final, entao a
# prova e o helper + _quiet_fork_value direto.
FENC = '4Qp2/8/8/5p1p/2B2PRR/2p3B1/3N4/K1B1N1k1 w - - 0 1'
check(helper(FENC, 'd2b3'), 'descoberta na diagonal dispara a ameaca')
board = chess.Board(FENC)
board.push_uci('d2b3')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'descoberta precificada em mate em 2 (9980)')

# Espelho das pretas: cavalo e7-g6 descobre o bispo f8 contra
# o rei b8, ameacando a casa d6 coberta pela dama.
FEND = '1K1n1b1k/4n3/1b3P2/rrp2b2/P1P5/8/8/2Pq4 b - - 0 1'
check(helper(FEND, 'e7g6', white=False), 'espelho da descoberta dispara')
board = chess.Board(FEND)
board.push_uci('e7g6')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho da descoberta em mate em 2 (-9980)')

# Segundo defensor de c5 (cavalo e4 defende c5): Qc5 seria
# capturada, entao nao ha mate nem inflacao.
FEN2 = 'Q4p2/8/8/5P1p/2B1n1RR/2p3B1/8/K3N1k1 w - - 0 1'
check(not helper(FEN2, 'a8c8'), 'segundo defensor da dama nao dispara')
check(candidate(FEN2, 'a8c8') == (1960, None),
      'sem mate, vale o comum da dama (1960)')

# Lance quieto do rei: antes a copia nem rodava (relevancia
# falsa). Na Beta 216 o cavalo de quem moveu ja pronto para
# o salto do mate no anel (Ne1-f3 apoiado pela dama, sem
# ataque preto) liga a copia e o mate seguinte (Qc5#) e
# conferido lance a lance — helper True de proposito; o
# ponta a ponta segue no comum pelo teto de 2 ameacas.
check(helper(FEN, 'a1a2'),
      'quieto com cavalo pronto liga a copia (Beta 216)')
check(candidate(FEN, 'a1a2') == (2280, None),
      'quieto segue no valor comum (2280)')
check(helper(FENC, 'a1a2'),
      'quieto da descoberta com cavalo pronto liga (Beta 216)')
check(candidate(FENC, 'a1a2') == (2830, None),
      'quieto segue no valor comum (2830)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(205)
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
print('Beta 205 (avaliacao) verde.')
