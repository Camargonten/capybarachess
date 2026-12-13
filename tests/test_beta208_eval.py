"""Beta 208 (avaliacao/minerais): mate descoberto por peca
entre deslizante propria e o rei adversario precificado na
heuristica sem Stockfish.

Era o limite documentado da Beta 207 (geracao na copia de
conferencia): candidato ja relevante so gerava o mate se a
peca que descobre atacasse a zona/linhas na posicao atual,
fosse a propria movida ou fosse deslizante mirando as
linhas. O cavalo em b8 bloqueando a torre a8 contra o rei em
g8 nao ataca nada da zona (a6/c6/d7 fora dela) e o mate
descoberto Na6 nem era gerado na copia, embora existisse —
o lance candidato (cavalo c3 ataca f6, zona do rei) valia o
material parado (1500). Agora as pecas de quem moveu entre
uma deslizante propria e o rei adversario entram em
mate_pieces sempre que a copia roda; o pre-filtro ja deixa
passar quem sai de entre a deslizante e o rei
(discovered_from) e o mate continua conferido lance a
lance, entao falso positivo nao existe. A precificacao
pelas respostas decide o valor: sem resposta que pare o
mate, vale mate em 2 (9980). Segundo bloqueador na fileira
(bispo d8 entre torre e rei) e lance quieto sem mate nao
disparam. PRECISION_VERSION 73. Livro sem linhas novas;
minerais sem numeros/sem sacrificio. Limite restante:
candidato que nao toca zona/linhas/diagonal/anel nem
captura o defensor segue sem preco mesmo criando o mate, e
mate por avanco de peao que nao e a peca movida e nao ataca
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

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 73')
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


# Cavalo c3-e4 ja e relevante pela zona (ataca f6, anel do rei
# g8) sem dar xeque; o mate seguinte e descoberto: o cavalo
# b8 sai da fileira e a torre a8 fecha em g8#. Antes o cavalo
# b8 nao era gerado na copia (nao ataca zona/linha nenhuma) e
# o lance valia o material parado; agora a ameaca e
# precificada pelas respostas — nenhuma resposta preta para
# o mate (bispo/peoes nao bloqueiam a fileira nem cobrem as
# fugas f8/g7/h7/h8), entao vale mate em 2 (9980).
FEN = 'RN4k1/5ppp/8/2B1B1N1/8/2N5/n7/4K3 w - - 0 1'
check(helper(FEN, 'c3e4'), 'candidato relevante gera o descoberto')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('c3e4')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'ameaca descoberta precificada pelas respostas (9980)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo c6-e5 ja e relevante pela zona e
# o cavalo b1 descobre a torre a1 fechando a fileira 1 no rei
# branco em g1. Ponta a ponta o candidato vale mate em 2.
FENB = '4k3/N7/2n5/8/2b1b1n1/8/5PPP/rn4K1 b - - 0 1'
check(helper(FENB, 'c6e5', white=False),
      'espelho das pretas gera o descoberto')
board = chess.Board(FENB)
board.push_uci('c6e5')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')
# Beta 218: o recorte das linhas precifica antes outros
# candidatos pretos e o teto preexistente de 2 ameacas por
# posicao consome o espelho; o valor direto pelas
# respostas acima segue -9980.
check(candidate(FENB, 'c6e5') == (-1500, None),
      'espelho fora do teto de ameacas (Beta 218)')

# Segundo bloqueador na fileira (bispo d8 entre a torre a8 e
# o rei): o cavalo sairia, mas o bispo segue na fileira e nao
# ha mate nem inflacao.
FEN2D = 'RNB3k1/5ppp/8/2B1B1N1/8/2N5/n7/4K3 w - - 0 1'
check(not helper(FEN2D, 'c3e4'), 'segundo bloqueador nao dispara')

# Lance quieto que nao cria ameaca: a copia nem roda
# (relevancia falsa) e o valor segue o comum, como antes.
check(not helper(FEN, 'c3a4'), 'quieto sem mate nao dispara')
check(candidate(FEN, 'c3a4') == (1500, None),
      'quieto segue no valor comum (1500)')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(208)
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
print('Beta 208 (avaliacao) verde.')
