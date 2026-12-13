"""Beta 220 (avaliacao/minerais): peao de quem moveu ja
pronto para avancar para a casa das linhas do rei liga a
copia de conferencia do mate quieto mesmo com candidato
irrelevante — o avanco e conferido lance a lance.

Era um limite restante documentado da Beta 219: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao captura
o defensor, sem peao de quem moveu na segunda..setima com
promocao nas linhas, sem cavalo pronto para o anel/linhas
e sem deslizante pronta para a zona/linhas seguia sem preco
mesmo com o mate em 1 seguinte existindo (avanco de peao
para casa das linhas que nao e a casa de promocao). Com
peao em a4 pronto para a5# contra o rei em b6 (casa de
avanco a5 na diagonal do rei; a promocao a8 nao esta nas
linhas, entao o recorte das Betas 210-215 nao ligava), o
lance quieto de cavalo h8-g6 — que nao toca zona, linhas,
diagonal nem anel e nao captura defensor nenhum — valia o
material parado (1610) embora a4-a5 fosse mate em 1 (xeque
do peao na quinta; cavalos a7/c5/b3 e bispo b8 cobrem as
fugas e o cavalo b3 defende a5). Agora o recorte peao +
casa de avanco vazia nas linhas liga a copia para qualquer
candidato e o avanco e conferido lance a lance: ameaca
precificada pelas respostas em 9980 e espelho -9980 ponta
a ponta nas pretas.
Negativos: avanco sem mate (sem o cavalo a7 que cobre b5/c6),
avanco bloqueado por peao preto em a5 e peao longe das
linhas (peao em a2, avanco a3 fora das linhas) nao disparam.
PRECISION_VERSION 85. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas, nenhum peao pronto para avancar as linhas, nao ha
cavalo pronto para o anel, nenhuma deslizante pronta para
a zona nem para as linhas e nenhum cavalo pronto para as
linhas (casa ocupada, sem apoio ou defendida ficam fora
pelo custo).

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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 85')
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


# Peao em a4 pronto para a5# (casa de avanco a5 na diagonal
# do rei b6; promocao a8 fora das linhas): o cavalo h8-g6 e
# irrelevante e antes nem ligava a copia (valia 1610). Agora
# o recorte peao + avanco vazio nas linhas liga a copia e o
# avanco e conferido lance a lance: 9980 pelas respostas.
# O peao preto em h7 existe so para o adversario ter lance
# legal sem abrir fuga nem defender a5.
FEN = '1B5N/N6p/1k6/2N5/P7/1N6/8/4K3 w - - 0 1'
check(helper(FEN, 'h8g6'),
      'peao pronto p/ avancar as linhas liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('h8g6')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'avanco do peao precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'h8g6') == (9980, 2),
      'quieto das brancas precificado ponta a ponta (9980)')

# Espelho das pretas: peao em a5 pronto para a4# contra o
# rei branco em b3 (casa de avanco a4 na diagonal), cavalo
# a8-c7 irrelevante e o mate seguinte precificado ponta a
# ponta.
FENB = 'n7/8/1n6/p7/2n5/1K6/n6P/1b2k3 b - - 0 1'
check(helper(FENB, 'a8c7', white=False),
      'espelho das pretas liga a copia com peao pronto')
board = chess.Board(FENB)
board.push_uci('a8c7')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'a8c7') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem o cavalo a7 o avanco nao e mate (b5/c6
# abertos), peao preto em a5 bloqueia o avanco e peao em a2
# (avanco a3 fora das linhas) nao liga a copia.
check(not helper('1B5N/7p/1k6/2N5/P7/1N6/8/4K3 w - - 0 1', 'h8g6'),
      'avanco sem mate nao dispara')
check(not helper('1B5N/N6p/1k6/p1N5/P7/1N6/8/4K3 w - - 0 1', 'h8g6'),
      'avanco bloqueado nao dispara')
check(not helper('1B5N/N6p/1k6/2N5/8/1N6/P7/4K3 w - - 0 1', 'h8g6'),
      'peao longe das linhas nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(220)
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
print('Beta 220 (avaliacao) verde.')
