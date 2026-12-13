"""Beta 158 (frente avaliacao/minerais): defensor sobrecarregado
precificado por respostas na heuristica sem motor.

Reproduzido antes: bispo a7 capturava o peao d4 defendido so
pela dama c4, que tambem defendia a torre a6 atacada pela torre
a1, mas o lance valia a troca perdida no SEE-lite (-900, fora do
topo; o topo era o material parado, -670). Nenhum gatilho
anterior disparava: um alvo so com ganho, sem cravada, espeto,
garfo ou mate ameacado. Agora o defensor sobrecarregado e
precificado pela pior resposta legal, com teto proprio de 2:
recapturar abandona a torre, salvar a torre perde o peao, e o
lance vale -570. Ameaca paravel (torre h1 contra-captura a torre
a1) nao infla.
DATABASE_PATH=/tmp/b158eval.db python3 tests/test_beta158_eval.py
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
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_overloaded_defender_threat,
    classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 23 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


def candidate_cp(ev, uci):
    for candidate in ev['candidates']:
        if candidate['uci'] == uci:
            return candidate['cp']
    return None


def helper_after(fen, uci, mover_is_white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_overloaded_defender_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Defensor sobrecarregado ganha material -------------------------
# Bispo a7xd4: dama c4 recaptura e abandona a torre a6 para a
# torre a1; salvar a torre perde o peao. O lance vale -670 + 100.
FEN_MAIN = '8/B4k2/r7/8/2qp4/5K2/8/R7 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'a7d4'
      and ev['candidates'][0]['cp'] == -570
      and ev['mate'] is None,
      'bispo que desvia o defensor e o topo acima do material')
check(helper_after(FEN_MAIN, 'a7d4'),
      'helper: defensor sobrecarregado dispara')
ctx = context_of(board, 'a7d4')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'desviar o defensor nao sai mais como lance comum')
ctx = context_of(board, 'a1b1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o desvio mostra a perda')
# Espelho das pretas: bispo a2xd5 desvia a dama c5 da torre a3.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'a2d5'
      and ev['candidates'][0]['cp'] == 570 and ev['mate'] is None,
      'espelho pretas: bispo desvia o defensor sobrecarregado')

# --- Controle: ameaca paravel nao infla -----------------------------
# Torre h1 contra-captura a torre a1 depois do desvio: o gatilho
# dispara para precificar, mas o lance nao entra no topo nem
# levanta a posicao acima do melhor lance real (-1000).
FEN_PARRY = '8/B4k2/r7/8/2qp4/5K2/8/R6r w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_PARRY))
check(ev['cp'] == -1000
      and candidate_cp(ev, 'a7d4') in (None, -1400),
      'ameaca paravel nao infla a posicao')
check(helper_after(FEN_PARRY, 'a7d4'),
      'helper: ameaca paravel dispara para precificar')

# --- Estrutura incompleta nao dispara -------------------------------
# Terceiro defensor da torre (peao b7): desvio nao abandona nada.
check(not helper_after(
          '8/Bp3k2/r7/8/2qp4/5K2/8/R7 w - - 0 1', 'a7d4'),
      'helper: torre com outro defensor nao dispara')
# Segundo recapturador da isca (peao e5): um recaptura sem
# abandonar a torre.
check(not helper_after(
          '8/B4k2/r7/4p3/2qp4/5K2/8/R7 w - - 0 1', 'a7d4'),
      'helper: isca com dois recapturadores nao dispara')
# Defensor pousa na casa da isca ainda defendendo a torre (dama
# d8xd5 segue defendendo a torre a8 na diagonal).
check(not helper_after(
          'r2q3k/8/8/3p4/8/4N3/8/R5K1 w - - 0 1', 'e3d5'),
      'helper: defensor que segue defendendo nao dispara')
# Defensor cravado no rei nao recaptura fora da linha da cravada.
check(not helper_after(
          '2k5/B7/r7/8/2qp4/5K2/8/R1R5 w - - 0 1', 'a7d4'),
      'helper: defensor cravado nao dispara')
# Isca sem recuo seguro (peao a3 com a4 coberta pelo bispo b5):
# o preco nao supoe que ela sobrevive encurralada.
check(not helper_after(
          '8/k7/4R1b1/1b6/8/p2q4/1P5K/8 w - - 0 1', 'b2a3'),
      'helper: isca sem recuo seguro nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '8/B7/r7/8/2qp4/5K2/8/R7 w - - 0 1', 'a7d4'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '8/B4k2/r7/8/2qp4/8/8/R7 w - - 0 1', 'a7d4'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/B7/r7/8/2qp4/5K2/8/R7 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('8/B5k1/r7/8/2qp4/5K2/8/R7 w - - 0 1')
board.push_uci('a7d4')
check(board.is_check()
      and not _quiet_overloaded_defender_threat(
          board, True, chess.Move.from_uci('a7d4')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('a7d4')
check(not _quiet_overloaded_defender_threat(
          board, True, chess.Move(chess.D4, chess.D4)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_overloaded_defender_threat(
          board, True, chess.Move.from_uci('d4c4')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_overloaded_defender_threat(
          board, True, chess.Move.from_uci('a7d4')),
      'helper: vez errada nao dispara')
check(not _quiet_overloaded_defender_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_overloaded_defender_threat
try:
    analysis._quiet_overloaded_defender_threat = (
        lambda board_, mover_, move_: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_overloaded_defender_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 defensores sobrecarregados')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta158_eval: tudo verde')
