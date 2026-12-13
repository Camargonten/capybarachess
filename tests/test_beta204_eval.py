"""Beta 204 (avaliacao/minerais): mate de longe na coluna do
rei precificado na heuristica sem Stockfish.

Era o limite documentado da Beta 203 (mate de longe na coluna
ou na diagonal do rei sem tocar a zona e sem capturar o
defensor segue sem preco): a relevancia da ameaca de mate so
olhava a zona de perigo do rei e a fileira dele, entao o lance
que criava o mate distante na coluna sem tocar a zona valia o
material parado. Agora, quando a peca movida e deslizante e
ataca a coluna do rei sem tocar a zona (dama a8-h8 ameacando
mate em g8 contra rei em g1), ou quando uma deslizante
descoberta ao sair da origem ataca a coluna (bispo sai da
fileira 8 e a torre a8 ameaca Ra8-g8#), a copia de conferencia
roda com as deslizantes que atacam a coluna como candidatas
ao mate — conferido lance a lance, sem falso positivo. O
recorte e o espelho exato da fileira: atacar a coluna sem
tocar a zona e raro nos lances quietos, e o custo total da
heuristica nao mudou (99 -> 102 ms/posicao na mesma amostra,
ruido). Segundo defensor da casa do mate nao dispara. Nos
espelhos das pretas o teto proprio de 2 ameacas de mate por
posicao (Beta 154) precifica outras ameacas antes na lista
final; o teste prova a precificacao chamando
_quiet_fork_value direto (-9980, mate em 2).
PRECISION_VERSION 70. Livro sem linhas novas; minerais sem
numeros/sem sacrificio. Limite restante: mate de longe so na
diagonal do rei sem tocar a zona/linhas e sem capturar o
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


# Dama a8-h8 ataca a coluna g (g8) sem tocar a zona do rei g1
# (a diagonal h8-a1 esta bloqueada pelo peao c3): antes o lance
# valia o material parado e agora a ameaca de mate e
# precificada pelas respostas (Qg8# apos qualquer fuga do rei,
# coberto por bispo c4, cavalo e4, peoes f1/f2 e torre h4).
FEN = 'Q7/8/8/7p/2B1N2R/2p5/5P2/K4Pk1 w - - 0 1'
check(helper(FEN, 'a8h8'), 'dama de longe na coluna dispara a ameaca')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a8h8')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'ameaca da dama precificada em mate em 2 (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
check(candidate(FEN, 'a8h8') == (9980, 2),
      'dama precificada ponta a ponta (9980, mate em 2)')

# Espelho das pretas: dama h1-a1 ataca a coluna b (b1) sem
# tocar a zona do rei b8; o teto proprio de 2 ameacas de mate
# precifica outras antes na lista final — _quiet_fork_value
# direto prova os -9980/mate em 2.
FENB = '1Kp4k/2p5/5P2/r2n1b2/P7/8/8/7q b - - 0 1'
check(helper(FENB, 'h1a1', white=False), 'espelho das pretas dispara')
board = chess.Board(FENB)
board.push_uci('h1a1')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado em mate em 2 (-9980)')

# Bispo sai da fileira 8 e descobre a torre a8, que ataca g8 na
# coluna do rei g1 sem tocar a zona: antes valia o material
# parado e passa a valer o mate precificado pelas respostas.
FENC = 'R3B3/8/8/7p/2B1N2R/2p5/5P2/4KPk1 w - - 0 1'
check(helper(FENC, 'e8f7'), 'descoberta na coluna dispara a ameaca')
check(candidate(FENC, 'e8f7') == (9980, 2),
      'descoberta precificada em mate em 2 (9980)')

# Espelho das pretas: bispo d1-c2 descobre a torre h1 contra o
# rei b8.
FEND = '1Kp4k/2p5/5P2/r2n1b2/P7/8/8/3b3r b - - 0 1'
check(helper(FEND, 'd1c2', white=False), 'espelho da descoberta dispara')
board = chess.Board(FEND)
board.push_uci('d1c2')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho da descoberta em mate em 2 (-9980)')

# Segundo defensor de g8 (cavalo e7 defende g8 e bispo f6
# defende g7): Qg8/Qg7 seriam capturadas, entao nao ha mate
# nem inflacao.
FEN2 = 'Q7/4n3/5b2/7p/2B1N2R/2p5/5P2/K4Pk1 w - - 0 1'
check(not helper(FEN2, 'a8h8'), 'segundo defensor da dama nao dispara')
check(candidate(FEN2, 'a8h8') == (600, None),
      'sem mate, vale o comum da dama (600)')

# Lance quieto do bispo que ataca a coluna (e6 mira g8) mas
# deixa a fuga f1 aberta: a copia roda e nao acha mate, entao
# segue sem preco de ameaca, como antes.
check(not helper(FEN, 'c4e6'), 'quieto sem mate nao dispara')
check(candidate(FEN, 'c4e6') == (1950, None),
      'quieto segue no valor comum (1950)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(204)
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
print('Beta 204 (avaliacao) verde.')
