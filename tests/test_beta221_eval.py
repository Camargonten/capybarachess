"""Beta 221 (avaliacao/minerais): peao de quem moveu na
fileira inicial pronto para o avanco duplo para a casa
das linhas do rei liga a copia de conferencia do mate
quieto mesmo com candidato irrelevante — o avanco e
conferido lance a lance.

Era um limite restante documentado da Beta 220: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao
captura o defensor, sem peao de quem moveu na
segunda..setima com promocao nas linhas, sem peao pronto
para avancar as linhas (avanço simples), sem cavalo
pronto para o anel/linhas e sem deslizante pronta para a
zona/linhas seguia sem preco mesmo com o mate em 1
seguinte existindo (avanco duplo de peao para casa das
linhas). Com peao em a2 pronto para a4# contra o rei em
b5 (casa do avanco duplo a4 na diagonal do rei; o avanco
simples a3 e a promocao a8 nao estao nas linhas, entao os
recortes das Betas 210-215 e 220 nao ligavam), o lance
quieto de rei e1-d1 — que nao toca zona, linhas, diagonal
nem anel e nao captura defensor nenhum — valia o material
parado (1290) embora a2-a4 fosse mate em 1 (xeque do peao
na quarta; cavalo b2 defende a4, cavalo a6 ocupa/defende
a6/b4, cavalo c4 ocupa c4 e cobre a5/b6 e bispo b7 cobre
c6). Agora o recorte peao na fileira inicial + casa do
meio e casa do avanco duplo vazias, com o destino nas
linhas, liga a copia para qualquer candidato e o avanco
e conferido lance a lance: ameaca precificada pelas
respostas em 9980 e espelho -9980 ponta a ponta nas
pretas. Nas brancas o ponta a ponta segue no material
pelo teto preexistente de 2 ameacas de mate precificadas
por posicao, consumido antes por outros candidatos
(precedente das Betas 206/217/218, documentado).
Negativos: avanco sem mate (sem o cavalo c4 que cobre
a5/b6), avanco duplo bloqueado no meio por peao preto em
a3 e peao longe das linhas (peao em g2, avanco duplo g4
fora das linhas) nao disparam.
PRECISION_VERSION 87. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas, nenhum peao pronto para avancar as linhas nem
para o avanco duplo as linhas, nao ha cavalo pronto para
o anel, nenhuma deslizante pronta para a zona nem para
as linhas e nenhum cavalo pronto para as linhas (casa
ocupada, sem apoio ou defendida ficam fora pelo custo);
teto de 2 ameacas segue valendo.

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

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 87')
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


# Peao em a2 pronto para a4# (casa do avanco duplo a4 na
# diagonal do rei b5; avanco simples a3 e promocao a8 fora
# das linhas): o rei e1-d1 e irrelevante e antes nem ligava
# a copia (valia 1290). Agora o recorte peao na fileira
# inicial + meio e destino vazios nas linhas liga a copia
# e o avanco e conferido lance a lance: 9980 pelas
# respostas. O peao preto em h7 existe so para o adversario
# ter lance legal sem abrir fuga nem defender a4. Ponta a
# ponta das brancas segue no material pelo teto de 2
# ameacas ja consumido por outros candidatos (precedente
# Beta 218).
FEN = '8/1B5p/N7/1k6/2N5/8/PN6/4K3 w - - 0 1'
check(helper(FEN, 'e1d1'),
      'peao pronto p/ avanco duplo as linhas liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e1d1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'avanco duplo do peao precificado pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'e1d1') == (1290, None),
      'quieto das brancas segue no material pelo teto de 2 ameacas (1290)')

# Espelho das pretas: peao em a7 pronto para a5# contra o
# rei branco em b4 (casa do avanco duplo a5 na diagonal),
# rei e8-d8 irrelevante e o mate seguinte precificado
# ponta a ponta.
FENB = '4k3/pn6/8/2n5/1K6/n7/1b5P/8 b - - 0 1'
check(helper(FENB, 'e8d8', white=False),
      'espelho das pretas liga a copia com peao pronto p/ avanco duplo')
board = chess.Board(FENB)
board.push_uci('e8d8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'e8d8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem o cavalo c4 o avanco nao e mate (a5/b6
# abertos), peao preto em a3 bloqueia o avanco duplo no
# meio e peao em g2 (avanco duplo g4 fora das linhas) nao
# liga a copia.
check(not helper('8/1B5p/N7/1k6/8/8/PN6/4K3 w - - 0 1', 'e1d1'),
      'avanco duplo sem mate nao dispara')
check(not helper('8/1B5p/N7/1k6/2N5/p7/PN6/4K3 w - - 0 1', 'e1d1'),
      'avanco duplo bloqueado no meio nao dispara')
check(not helper('8/1B5p/N7/1k6/2N5/8/1N4P1/4K3 w - - 0 1', 'e1d1'),
      'peao longe das linhas nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(221)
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
print('Beta 221 (avaliacao) verde.')
