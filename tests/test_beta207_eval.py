"""Beta 207 (avaliacao/minerais): mate de longe de deslizante
distante precificado tambem quando o candidato ja e relevante
pela zona do rei, na heuristica sem Stockfish.

Era o limite documentado da Beta 206 (mate de longe sem tocar
a zona/linhas/diagonal/anel e sem capturar o defensor): a
geracao das deslizantes distantes na copia de conferencia so
rodava quando o candidato entrava pelo ramo distante, entao
quem ja era relevante por atacar/pousar/descobrir a zona
seguia sem gerar a torre/bispo que fecha o mate de longe —
cavalo cobre a fuga em f8 e a torre h1 fecha em h8 (e5d7),
dama cobre e7/f8 e o bispo e2 fecha em h5 (a4b4). Agora a
geracao roda sempre que a copia roda (a porta de relevancia
nao muda; o mate continua conferido lance a lance na copia,
entao falso positivo nao existe). A precificacao pelas
respostas decide o valor: ameaca paravel (bispo recua para
g7 defendendo h8) vale o material das respostas (720), nao
infla para mate. Segundo defensor de h8 (bispo em g7) e lance
quieto sem mate nao disparam. PRECISION_VERSION 72. Livro
sem linhas novas; minerais sem numeros/sem sacrificio.
Limite restante: candidato que nao toca zona/linhas/diagonal/
anel nem captura o defensor segue sem preco mesmo criando o
mate, e mate por avanco de peao que nao e a movida e nao ataca
a zona tambem segue sem geracao.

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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 72')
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


# Cavalo e5-d7 ja e relevante pela zona (ataca/pousa na zona
# do rei d8) e cobre f8; a torre h1 distante fecha em h8# na
# copia. Antes a geracao da torre nao rodava (distant desligado)
# e o lance seguia sem preco; agora a ameaca e precificada
# pelas respostas: o bispo h8 recua para g7 defendendo h8,
# entao vale 720, nao mate inflado.
FEN = '3k3b/p1p1pQ2/1rbpPr2/4N1p1/p1PPP1n1/1P4P1/R3K3/1N3BBR w - - 1 33'
check(helper(FEN, 'e5d7'), 'candidato relevante gera a torre distante')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('e5d7')
check(_quiet_fork_value(board, True, material_cp) == (720, None),
      'ameaca paravel precificada pelas respostas (720)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'e5d7') == (720, None),
      'candidato precificado ponta a ponta (720)')

# Dama a4-b4 ja e relevante pela zona (cobre e7/f8) e o bispo
# e2 distante fecha em h5#. Antes sem geracao do bispo; agora
# a ameaca entra e vale pelas respostas (-330).
FEN2 = 'rn1qk1nr/1bpp4/p3p2b/1p1P1ppp/Q6P/N1P1P3/PP2BPPR/R3K1N1 w Qq - 0 15'
check(helper(FEN2, 'a4b4'), 'dama relevante gera o bispo distante')
board = chess.Board(FEN2)
board.push_uci('a4b4')
check(_quiet_fork_value(board, True, material_cp) == (-330, None),
      'ameaca do bispo precificada pelas respostas (-330)')
check(candidate(FEN2, 'a4b4') == (-330, None),
      'dama precificada ponta a ponta (-330)')

# Espelho das pretas: torre g2-c2 ja e relevante pela zona e a
# dama b3 distante fecha em b1# na copia.
FENB = '1rb1k2n/3pp2N/p7/pBp2n2/3PpQ2/1qP1b2P/R5r1/1N3K1R b - - 3 32'
check(helper(FENB, 'g2c2', white=False), 'espelho das pretas gera a dama distante')
board = chess.Board(FENB)
board.push_uci('g2c2')
check(_quiet_fork_value(board, False, material_cp) == (-540, None),
      'espelho precificado pelas respostas (-540)')

# Segundo defensor de h8 (bispo g7): Rh8 seria capturado,
# entao nao ha mate nem inflacao.
FEN2D = '3k3b/p1p1pQb1/1rbpPr2/4N1p1/p1PPP1n1/1P4P1/R3K3/1N3BBR w - - 1 33'
check(not helper(FEN2D, 'e5d7'), 'segundo defensor de h8 nao dispara')

# Lance quieto que nao cria ameaca: a copia nem roda
# (relevancia falsa) e o valor segue o comum, como antes.
check(not helper(FEN, 'b1a3'), 'quieto sem mate nao dispara')
check(candidate(FEN, 'b1a3') == (820, None),
      'quieto segue no valor comum (820)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(207)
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
print('Beta 207 (avaliacao) verde.')
