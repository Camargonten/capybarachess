"""Beta 159 (frente avaliacao/minerais): interferencia precificada
por respostas na heuristica sem motor.

Escolha: interferencia, no subconjunto seguro em que ela ganha de
verdade. Interferencia generica nao ganha sozinha (o alvo foge, ou
a deslizante captura a peca interposta e volta a defender o alvo),
entao o gatilho exige alvo sem fuga segura, interposta defendida
e deslizante defensora valendo pelo menos a interposta.

Reproduzido antes: cavalo b5-d6 se interpunha entre a torre d8 e
o peao d5 defendido por ela e atacado pelo cavalo e3, mas o lance
valia o material parado (340, empatado com lance quieto). Nenhum
gatilho anterior disparava: um alvo so (peao), sem cravada,
espeto, garfo, encurralamento de menor ou mate ameacado. Agora a
interferencia e precificada pela pior resposta legal, com teto
proprio de 2: capturar o cavalo perde a torre para o peao c5,
qualquer outra resposta perde o peao d5, e o lance vale 440.
Ameaca paravel (segundo defensor do peao, contra-captura da
torre a7 ou contra-xeque na coluna g sem o peao g2) nao infla.
DATABASE_PATH=/tmp/b159eval.db python3 tests/test_beta159_eval.py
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
    _position_features, _quiet_interference_threat, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 26 invalida cache da heuristica antiga')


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
    return _quiet_interference_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Interferência ganha material -----------------------------------
# Cavalo b5-d6 corta a defesa da torre d8 sobre o peao d5 (sem
# fuga, bloqueado pelo peao d4 e atacado pelo cavalo e3); o peao
# g2 impede o contra-xeque da torre na coluna g. O lance vale
# o material parado (340) mais o peao.
FEN_MAIN = '3r3k/8/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'b5d6'
      and ev['candidates'][0]['cp'] == 440
      and ev['mate'] is None,
      'cavalo que interfere e o topo acima do material parado')
check(helper_after(FEN_MAIN, 'b5d6'),
      'helper: interferencia dispara')
ctx = context_of(board, 'b5d6')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'interferir nao sai mais como lance comum')
ctx = context_of(board, 'g1h1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a interferencia mostra a perda')
# Espelho das pretas: cavalo b4-d3 corta a defesa da torre d1
# sobre o peao d4.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'b4d3'
      and ev['candidates'][0]['cp'] == -440 and ev['mate'] is None,
      'espelho pretas: cavalo interfere na defesa da torre')

# --- Controle: ameaça parável não infla -----------------------------
# Segundo defensor do peao (peao e6): o alvo nao fica sem defesa
# e o gatilho nem dispara; a posicao fica no material parado.
FEN_SECOND = '3r3k/8/4p3/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_SECOND))
check(ev['cp'] == 340 and candidate_cp(ev, 'b5d6') == 240,
      'segundo defensor nao infla o lance (240); peao e6 encurralado vale 340 (Beta 191)')
check(not helper_after(FEN_SECOND, 'b5d6'),
      'helper: alvo ainda defendido nao dispara')
# Contra-captura: torre h7 captura a torre a7 depois da
# interferencia; o gatilho dispara para precificar, mas o lance
# nao entra no topo nem levanta a posicao acima do parado (340).
FEN_COUNTER = '3r3k/R6r/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_COUNTER))
check(ev['cp'] == 340
      and candidate_cp(ev, 'b5d6') in (None, -60),
      'contra-captura nao infla a posicao')
check(helper_after(FEN_COUNTER, 'b5d6'),
      'helper: ameaca paravel dispara para precificar')
# Contra-xeque: sem o peao g2, a torre responde xeque na coluna
# g e o peao d5 nao cai; o lance fica no material parado.
FEN_CHECK = '3r3k/8/8/1NPp4/3P4/4N3/8/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_CHECK))
check(ev['cp'] == 240 and candidate_cp(ev, 'b5d6') == 240,
      'contra-xeque nao infla a posicao')
check(helper_after(FEN_CHECK, 'b5d6'),
      'helper: contra-xeque dispara para precificar')

# --- Estrutura incompleta não dispara -------------------------------
# Alvo com fuga segura (sem o peao d4 bloqueando, o peao d5 avanca).
check(not helper_after(
          '3r3k/8/8/1NPp4/8/4N3/6P1/6K1 w - - 0 1', 'b5d6'),
      'helper: alvo com fuga segura nao dispara')
# Interposta sem defesa (sem o peao c5): a torre captura o cavalo
# e volta a defender o peao.
check(not helper_after(
          '3r3k/8/8/1N1p4/3P4/4N3/6P1/6K1 w - - 0 1', 'b5d6'),
      'helper: interposta sem defesa nao dispara')
# Interposta mais valiosa que a deslizante (dama b6-d6 contra a
# torre): capturar a interposta sai no lucro mesmo recapturada.
check(not helper_after(
          '3r3k/8/1Q6/2Pp4/3P4/4N3/6P1/6K1 w - - 0 1', 'b6d6'),
      'helper: interposta mais valiosa nao dispara')
# Atacante cravado no rei (cavalo e3 entre a torre e8 e o rei
# e1): capturar o peao fora da linha da cravada e ilegal.
check(not helper_after(
          '3rr2k/8/8/1NPp4/3P4/4N3/8/4K3 w - - 0 1', 'b5d6'),
      'helper: atacante cravado nao dispara')
# Sem linha de defesa para cortar (torre a8 nao defende o peao).
check(not helper_after(
          'r6k/8/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1', 'b5d6'),
      'helper: sem defesa na linha nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '3r4/8/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1', 'b5d6'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '3r3k/8/8/1NPp4/3P4/4N3/6P1/8 w - - 0 1', 'b5d6'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('3r4/8/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('3r4/5k2/8/1NPp4/3P4/4N3/6P1/6K1 w - - 0 1')
board.push_uci('b5d6')
check(board.is_check()
      and not _quiet_interference_threat(
          board, True, chess.Move.from_uci('b5d6')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('b5d6')
check(not _quiet_interference_threat(
          board, True, chess.Move(chess.D6, chess.D6)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_interference_threat(
          board, True, chess.Move.from_uci('d6d8')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_interference_threat(
          board, True, chess.Move.from_uci('b5d6')),
      'helper: vez errada nao dispara')
check(not _quiet_interference_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto próprio: no máximo 2 precificações por posição ------------
calls = []
real_threat = analysis._quiet_interference_threat
try:
    analysis._quiet_interference_threat = (
        lambda board_, mover_, move_: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_interference_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 interferencias')

# --- Regressão: posição inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta159_eval: tudo verde')
