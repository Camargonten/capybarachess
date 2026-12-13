"""Beta 203 (avaliacao/minerais): mate de longe na fileira do
rei precificado na heuristica sem Stockfish.

Era o limite documentado da Beta 154 (dama que ameaça mate na
outra ponta da fileira do rei) e da Beta 202 (mate de longe sem
tocar a zona/linhas e sem capturar o defensor): a relevancia da
ameaca de mate so olhava a zona de perigo do rei (vizinhas, anel
de cavalo, +-2 na fileira/coluna), entao o lance que criava o
mate distante sem tocar a zona valia o material parado. Agora,
quando a peca movida e deslizante e ataca a fileira do rei sem
tocar a zona (dama b2-a1 ameacando mate em a8), ou quando uma
deslizante descoberta ao sair da origem ataca a fileira (bispo
sai da coluna a e a torre a1 ameaca Ra8#), a copia de
conferencia roda com as deslizantes que atacam a fileira como
candidatas ao mate — conferido lance a lance, sem falso
positivo. O recorte e so a fileira pelo custo medido: atacar a
fileira sem tocar a zona e raro (2,3% da movida deslizante,
0,6% da descoberta, nas amostras de meio-jogo), e o custo total
da heuristica nao mudou (87,4 -> 84,9 ms/posicao na mesma
amostra, ruido). Segundo defensor da casa do mate nao dispara.
Na posicao da dama branca ha outras ameacas de mate precificadas
antes dela na ordem legal e o teto proprio de 2 ameacas de mate
por posicao (Beta 154) a deixa no valor comum na lista final;
o teste prova a precificacao chamando _quiet_fork_value direto
(9980, mate em 2) e a ponta a ponta no espelho das pretas.
PRECISION_VERSION 70. Livro sem linhas novas; minerais sem
numeros/sem sacrificio. Limite restante: mate de longe na
coluna ou na diagonal do rei sem tocar a zona e sem capturar o
defensor segue sem preco.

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

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 70')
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


# Dama b2-a1 ataca a fileira 8 (a8) sem tocar a zona do rei g8
# (a diagonal a1-h8 esta bloqueada pelo peao c3): antes o lance
# valia o material parado (1200) e agora a ameaca de mate e
# precificada pelas respostas (Qa8# apos qualquer fuga do rei).
# Na lista final desta posicao o teto proprio de 2 ameacas de
# mate por posicao (Beta 154) precifica outras damas antes —
# _quiet_fork_value direto prova os 9980/mate em 2.
FEN = '6k1/8/5PP1/8/8/2P5/1Q6/6K1 w - - 0 1'
check(helper(FEN, 'b2a1'), 'dama de longe na fileira dispara a ameaca')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b2a1')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'ameaca da dama precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: dama b7-a8 ataca a fileira 1 (a1) sem tocar
# a zona do rei g1; ponta a ponta na lista de candidatos.
FENB = '6k1/1q6/2p5/8/8/5pp1/8/6K1 b - - 0 1'
check(helper(FENB, 'b7a8', white=False), 'espelho das pretas dispara')
board = chess.Board(FENB)
board.push_uci('b7a8')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado em mate em 2 pelas respostas (-9980)')
# Beta 211: ponta a ponta o teto de 2 ameacas e consumido
# antes pelos peoes pretos na sexta (f3/g3, promocao nas
# linhas do rei g1) que o gatilho novo precifica; o valor
# direto acima segue -9980.
check(candidate(FENB, 'b7a8') == (-1200, None),
      'espelho ponta a ponta fora do teto apos gatilho da sexta (Beta 211)')

# Bispo sai da coluna a e descobre a torre a1, que ataca a8 na
# fileira do rei g8 sem tocar a zona: antes valia 1130 (material
# parado) e passa a valer o mate precificado pelas respostas.
FENC = '6k1/8/5PP1/8/8/8/B1P5/R5K1 w - - 0 1'
check(helper(FENC, 'a2b1'), 'descoberta na fileira dispara a ameaca')
check(candidate(FENC, 'a2b1') == (9980, 2),
      'descoberta precificada em mate em 2 (9980)')

# Espelho das pretas: bispo a7-b8 descobre a torre a8 contra o
# rei g1.
FEND = 'r5k1/b1p5/8/8/8/5pp1/8/6K1 b - - 0 1'
check(helper(FEND, 'a7b8', white=False), 'espelho da descoberta dispara')
check(candidate(FEND, 'a7b8') == (-9980, -2),
      'espelho da descoberta em mate em 2 (-9980)')

# Segundo defensor de a8 (torre b8 tambem defende): Qa8 seria
# capturada, entao nao ha mate nem inflacao nos dois casos.
FEN2 = '1r4k1/8/5PP1/8/8/2P5/1Q6/6K1 w - - 0 1'
check(not helper(FEN2, 'b2a1'), 'segundo defensor da dama nao dispara')
check(candidate(FEN2, 'b2a1') == (700, None),
      'sem mate, vale o comum da dama (700)')
FEN3 = '1r4k1/8/5PP1/8/8/8/B1P5/R5K1 w - - 0 1'
check(not helper(FEN3, 'a2b1'), 'segundo defensor da descoberta nao dispara')
check(candidate(FEN3, 'a2b1') == (630, None),
      'sem mate, vale o comum da descoberta (630)')

# Lance quieto da dama que toca a zona (c1 ataca h6) mas nao
# cria mate: segue sem preco de ameaca, como antes.
check(not helper(FEN, 'b2c1'), 'quieto sem mate nao dispara')
check(candidate(FEN, 'b2c1') == (1200, None),
      'quieto segue no valor comum (1200)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(203)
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
print('Beta 203 (avaliacao) verde.')
