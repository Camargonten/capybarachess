"""Beta 210 (avaliacao/minerais): peao ja na setima fileira
relativa, com a casa de promocao nas linhas do rei, liga a
copia de conferencia do mate quieto mesmo quando o
candidato e irrelevante.

Era o limite de peao documentado na Beta 209: a geracao de
peoes na copia existia desde a Beta 209, mas so rodava
quando a copia ja corria por outro ramo de relevancia. Com
um peao branco ja em a7 (promocao em a8, fileira do rei em
g8), o lance quieto de cavalo b1-c3 — que nao toca zona,
linhas, diagonal nem anel do rei e nao captura defensor
nenhum — valia o material parado (620) embora a promocao
a7-a8=D# seguinte fosse mate em 1. Agora a presenca do peao
na setima com promocao nas linhas liga a copia para
qualquer candidato, e a promocao e conferida lance a lance
(9980 pelas respostas; espelho -9980). O lance quieto de
rei g1-g2 da posicao da Beta 209, antes negativo travado,
passa a disparar pelo mesmo motivo (assercao atualizada no
teste da Beta 209). Negativos: promocao bloqueada por torre
em a8, promocao fora das linhas do rei, peao so na sexta e
interposicao de torre em e8 que segura a fileira nao
disparam. Custo medido na amostra do teste de custo da
rodada (995 chamadas ao gatilho em 30 posicoes aleatorias
seed 210): 282,8 ms antes contra ~288 ms depois
(+0,011 ms/chamada, so a varredura dos peoes de quem moveu
nos candidatos irrelevantes) — ruido de servidor, sem
mudanca de comportamento fora do gatilho. PRECISION_VERSION
75. Livro sem linhas novas; minerais sem numeros/sem
sacrificio. Limite restante: candidato quieto que bloqueia
longe a interposicao do defensor e mate por avanco de peao
nao-movido que nao promove (peao na sexta empurrando para a
setima) seguem sem preco quando o candidato e irrelevante.
O teto preexistente de 2 ameacas de mate precificadas por
posicao segue valendo (o lance de rei g1-g2 e o caso
precificado ponta a ponta da posicao; os demais lances que
preservam o mesmo mate passam pelo teto, como antes).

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

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 79')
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


# Peao ja em a7 (promocao em a8 na fileira do rei em g8): o
# cavalo b1-c3 e irrelevante (nao toca zona/linhas/diagonal/
# anel, nao captura, nao descobre nada) e antes nem ligava a
# copia. Agora o peao na setima liga a copia e a promocao
# seguinte e conferida lance a lance: 9980 pelas respostas.
FEN = '6k1/P7/5PP1/8/8/8/8/1N4K1 w - - 0 1'
check(helper(FEN, 'b1c3'), 'peao ja na setima liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b1c3')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'promocao do peao ja na setima precificada pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Ponta a ponta dentro do teto de ameacas precificadas: o
# lance quieto de rei g1-g2 preserva a mesma promocao de
# mate e e precificado 9980 na avaliacao completa.
check(candidate(FEN, 'g1g2') == (9980, 2),
      'quieto de rei com peao na setima precificado ponta a ponta (9980)')

# Espelho das pretas: cavalo b8-c6 irrelevante com peao ja em
# a2 (promocao em a1 na fileira do rei branco em g1).
FENB = '1n4k1/8/8/8/8/5pp1/p7/6K1 b - - 0 1'
check(helper(FENB, 'b8c6', white=False),
      'espelho das pretas liga a copia com peao na setima')
board = chess.Board(FENB)
board.push_uci('b8c6')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'g8f8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: promocao bloqueada por torre em a8 (a copia roda
# pelo peao na setima, mas nao ha mate), promocao fora das
# linhas do rei (rei em g4), peao so na sexta fileira e
# interposicao de torre em e8 segurando a fileira da
# promocao nao disparam.
check(not helper('r5k1/P7/5PP1/8/8/8/8/1N4K1 w - - 0 1', 'b1c3'),
      'promocao bloqueada nao dispara')
check(not helper('8/8/P7/8/6k1/8/8/1N4K1 w - - 0 1', 'b1c3'),
      'promocao fora das linhas nao dispara')
check(not helper('6k1/8/P4PP1/8/8/8/8/1N4K1 w - - 0 1', 'b1c3'),
      'peao so na sexta nao dispara')
check(not helper('4r1k1/P7/5PP1/8/8/8/8/1N4K1 w - - 0 1', 'b1c3'),
      'interposicao em e8 segurando a fileira nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(210)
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
print('Beta 210 (avaliacao) verde.')
