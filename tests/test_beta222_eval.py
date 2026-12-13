"""Beta 222 (avaliacao/minerais): peao de quem moveu ja
pronto para capturar para a casa das linhas do rei liga a
copia de conferencia do mate quieto mesmo com candidato
irrelevante — a captura e conferida lance a lance.

Era um limite restante documentado da Beta 221: candidato
quieto que nao toca zona/linhas/diagonal/anel, nao
captura o defensor, sem peao de quem moveu na
segunda..setima com promocao nas linhas, sem peao pronto
para avancar as linhas (simples ou duplo), sem cavalo
pronto para o anel/linhas e sem deslizante pronta para a
zona/linhas seguia sem preco mesmo com o mate em 1
seguinte existindo (captura de peao para casa das linhas).
Com peao em b5 pronto para bxc6# contra o rei em d7 (casa
da captura c6 na diagonal do rei; o avanco b6 e a promocao
b8 fora das linhas, entao os recortes das Betas 210-215,
220 e 221 nao ligavam), o lance quieto de rei e1-d1 — que
nao toca zona, linhas, diagonal nem anel e nao captura
defensor nenhum — valia o material parado embora b5xc6
fosse mate em 1 descoberto (a torre a5 fecha a fileira 5;
o peao c6 preto esta cravado pelo bispo b7 contra o rei e
nao pode capturar o peao de b5). Agora o recorte peao +
casa de captura diagonal ocupada por adversario que nao o
rei e nas linhas liga a copia para qualquer candidato e a
captura e conferida lance a lance: ameaca precificada
pelas respostas em 9980 e espelho -9980 ponta a ponta.
Nas brancas o ponta a ponta do candidato segue sem o mate
pelo teto preexistente de 2 ameacas de mate precificadas
por posicao, consumido antes por outros candidatos
(precedente das Betas 206/217/218/221, documentado).
Negativos: sem a torre a5 o descoberto nao e mate, sem o
bispo b7 a cravada some e o peao preto captura o de b5
(preco nao dispara) e peao longe das linhas (peao em g5)
nao liga a copia.
PRECISION_VERSION 87. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
Limite restante: candidato quieto que bloqueia longe a
interposicao do defensor segue sem preco quando nao toca
zona/linhas/diagonal/anel, nao captura o defensor, nao ha
peao de quem moveu na segunda..setima com promocao nas
linhas, nenhum peao pronto para avancar as linhas, para o
avanco duplo as linhas nem para capturar as linhas, nao ha
cavalo pronto para o anel, nenhuma deslizante pronta para
a zona nem para as linhas e nenhum cavalo pronto para as
linhas (casa ocupada, sem apoio ou defendida ficam fora
pelo custo); teto de 2 ameacas segue valendo.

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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 87')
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


# Peao em b5 pronto para bxc6# descoberto (casa da captura
# c6 na diagonal do rei d5; avanco b6 e promocao b8 fora das
# linhas): o rei e1-d1 e irrelevante e antes nem ligava a
# copia. Agora o recorte peao + captura para as linhas liga
# a copia e a captura e conferida lance a lance: 9980 pelas
# respostas. O peao preto em h7 existe so para o adversario
# ter lance legal sem abrir fuga nem defender c6. Ponta a
# ponta das brancas segue sem o mate pelo teto de 2 ameacas
# ja consumido por outros candidatos (precedente Beta 221).
FEN = '8/1B2B2p/P1p5/RP1k1P1Q/8/1P2PP2/4R3/4K3 w - - 0 1'
check(helper(FEN, 'e1d1'),
      'peao pronto p/ capturar as linhas liga a copia p/ candidato irrelevante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e1d1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'captura do peao precificada pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'e1d1') == (2960, None),
      'quieto das brancas segue sem o mate pelo teto de 2 ameacas (2960)')

# Espelho das pretas: peao em b4 pronto para bxc3# descoberto
# contra o rei branco em d4 (casa da captura c3 na diagonal),
# rei e8-d8 irrelevante e o mate seguinte precificado ponta
# a ponta.
FENB = '4k3/4r3/1p2pp2/8/rp1K1p1q/p1P5/1b2b2P/8 b - - 0 1'
check(helper(FENB, 'e8d8', white=False),
      'espelho das pretas liga a copia com peao pronto p/ capturar')
board = chess.Board(FENB)
board.push_uci('e8d8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
check(candidate(FENB, 'e8d8') == (-9980, -2),
      'espelho ponta a ponta (-9980)')

# Negativos: sem a torre a5 o descoberto nao e mate, sem o
# bispo b7 a cravada some e o peao preto captura o de b5, e
# peao em g5 (capturas f6/h6 fora das linhas) nao liga.
check(not helper('8/1B2B2p/P1p5/1P1k1P1Q/8/1P2PP2/4R3/4K3 w - - 0 1', 'e1d1'),
      'captura sem a torre nao dispara')
check(not helper('8/4B2p/P1p5/RP1k1P1Q/8/1P2PP2/4R3/4K3 w - - 0 1', 'e1d1'),
      'captura sem a cravada nao dispara')
check(not helper('8/1B2B2p/P1p5/R2k1PPQ/8/1P2PP2/4R3/4K3 w - - 0 1', 'e1d1'),
      'peao longe das linhas nao dispara')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(222)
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
print('Beta 222 (avaliacao) verde.')
