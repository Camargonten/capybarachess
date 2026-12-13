"""Beta 147 (frente avaliacao/minerais/livro): xeque que ganha peca
e mate em 2 comecando com xeque na heuristica sem motor.

Reproduzido antes: Nc7+ (garfo rei/torre) valia o material parado
(-80) e nem entrava nos candidatos; Qd8+ forcando Rxd8 e Rxd8#
valia como lance comum e perder o mate em 2 nao tinha piso de mate
perdido. A heuristica so olhava material imediato menos a pior
captura de resposta; xeque consome o tempo do adversario, entao
agora cada resposta legal ao xeque e precificada pelo material apos
ela mais a melhor captura seguinte (ou mate), e o candidato vale a
pior resposta.
DATABASE_PATH=/tmp/b147eval.db python3 tests/test_beta147_eval.py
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
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 15 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# --- Garfo com xeque ganha a torre ---------------------------------
# Nc7+ ataca rei e torre; o rei foge e Nxa8 ganha a torre limpa.
FEN_FORK = 'r3k3/8/4N3/8/8/8/7P/4K3 w - - 0 1'
board = chess.Board(FEN_FORK)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e6c7'
      and ev['candidates'][0]['cp'] == 420,
      'garfo com xeque e o melhor candidato ganhando a torre')
ctx = context_of(board, 'e6c7')
check(ctx.rank == 1 and classify_move(ctx) in (
    'excelente', 'brilhante', 'super_brilhante'),
    'garfo com xeque e mineral raro, nao lance comum')
ctx = context_of(board, 'e1d1')
check(classify_move(ctx) == 'capivara',
      'ignorar o garfo e seguir perdendo e capivara')
# Espelho das pretas: Nc2+ ganha a torre de a1.
board_black = chess.Board(FEN_FORK).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e3c2'
      and ev['candidates'][0]['cp'] == -420,
      'espelho pretas: garfo com xeque ganha a torre')

# --- Borda: garfo sem peao so empata (material insuficiente) -------
# Sem o peao de h2, Nxa8 deixa rei+cavalo contra rei: empate
# automatico, nao vitoria de cavalo no papel.
ev = _heuristic_evaluation(
    chess.Board('r3k3/8/4N3/8/8/8/8/4K3 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'e6c7'
      and ev['candidates'][0]['cp'] == 0,
      'garfo que deixa material insuficiente vale empate')

# --- Borda: peca defendida desconta a recaptura --------------------
# Bispo em b7 defende a8: Nxa8 Bxa8 ganha so a diferenca torre-cavalo.
ev = _heuristic_evaluation(
    chess.Board('r3k3/1b6/4N3/8/8/8/7P/4K3 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'e6c7'
      and ev['candidates'][0]['cp'] == -230,
      'torre defendida: garfo vale so a diferenca da troca')

# --- Mate em 2 comecando com xeque ---------------------------------
# Qd8+ Rxd8 (unica) Rxd8#. Antes parecia lance comum de +600.
FEN_MATE2 = 'r5k1/5ppp/8/8/8/3Q4/8/3R2K1 w - - 0 1'
board = chess.Board(FEN_MATE2)
ev = _heuristic_evaluation(board)
check(ev['candidates'][0]['uci'] == 'd3d8'
      and ev['candidates'][0]['mate'] == 2,
      'sacrificio que forca mate em 2 e mate, nao perda de dama')
ctx = context_of(board, 'd3d8')
check(ctx.rank == 1 and ctx.mate_before == 2
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'jogar o mate em 2 e o melhor lance')
ctx = context_of(board, 'd1a1')
check(ctx.mate_before == 2 and classify_move(ctx) == 'capivara',
      'perder o mate em 2 forcado e capivara')
# Espelho das pretas: Qd1+ Rxd1 Rxd1#.
board_black = chess.Board(FEN_MATE2).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'd6d1'
      and ev['candidates'][0]['mate'] == -2,
      'espelho pretas: mate em 2 comecando com xeque')

# --- Controle: sacrificio com xeque sem mate segue ruim ------------
# Mesma posicao sem a torre de d1: Qd8+ Rxd8 perde a dama de verdade.
board = chess.Board('r5k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(all(c['uci'] != 'd1d8' for c in ev['candidates']),
      'sacrificio com xeque sem mate sai dos candidatos')
ctx = context_of(board, 'd1d8')
check(classify_move(ctx) == 'capivara',
      'pendurar a dama com xeque segue capivara')

# --- Xeque ganha o peao que ia promover ----------------------------
# Qa2+ da xeque na diagonal e captura o peao de e2 no lance seguinte;
# antes so Qxe2 direto aparecia no topo.
ev = _heuristic_evaluation(
    chess.Board('1p4k1/8/Q7/8/8/8/4p1PP/7K w - - 0 1'))
check(any(c['uci'] == 'a6a2' and c['cp'] == 1000
          for c in ev['candidates']),
      'xeque que ganha o peao prestes a promover entra no topo')

# --- Regressao: SEE-lite e posicao inicial intactos ----------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')
ev = _heuristic_evaluation(
    chess.Board('6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1'))
check(ev['candidates'][0]['cp'] == 700
      and all(c['uci'] != 'd1d5' for c in ev['candidates']),
      'SEE-lite de captura da Beta 145 segue valendo (Qxd5 defendido)')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta147_eval: tudo verde')
