"""Beta 160 (frente avaliacao/minerais): remocao do defensor
precificada por respostas na heuristica sem motor.

Escolha: remocao do defensor unico, limite documentado da
Beta 153. A peca movida captura a unica peca que defendia um
alvo atacado por outra peca: recapturar a peca movida deixa o
alvo cair no lance seguinte e salvar o alvo perde a peca
capturada.

Reproduzido antes: bispo d1xc2 capturava o cavalo defensor unico
da torre a1 atacada pelo cavalo b3, mas o lance valia a troca
perdida no SEE-lite (-510, fora dos candidatos; topo era cavalo
b3xa1 com -320). Nenhum gatilho anterior disparava: um alvo so,
sem cravada, espeto, garfo, encurralamento ou mate ameacado.
Agora a remocao e precificada pela pior resposta legal, com
teto proprio de 2: recapturar com o bispo b1 perde a torre para
o cavalo, salvar a torre perde o cavalo defensor, e o lance
vale -180 no topo. Ameaca paravel (segundo defensor da torre ou
recapturador que pousa defendendo a torre de novo) nao infla.
DATABASE_PATH=/tmp/b160eval.db python3 tests/test_beta162_eval.py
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
    _position_features, _quiet_defender_removal_threat,
    classify_move)

check(PRECISION_VERSION == 87,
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
    return _quiet_defender_removal_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Remoção do defensor ganha material -----------------------------
# Bispo d1xc2 remove o cavalo defensor unico da torre a1 atacada
# pelo cavalo b3; o bispo b1 recaptura e perde a torre, salvar a
# torre perde o cavalo defensor.
FEN_MAIN = '7K/8/8/8/8/1N6/2n5/rb1B1k2 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'd1c2'
      and ev['candidates'][0]['cp'] == -180
      and ev['mate'] is None,
      'bispo que remove o defensor e o topo acima da troca perdida')
check(helper_after(FEN_MAIN, 'd1c2'),
      'helper: remocao do defensor dispara')
ctx = context_of(board, 'd1c2')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'remover o defensor nao sai mais como lance comum')
ctx = context_of(board, 'b3c5')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a remocao mostra a perda')
# Espelho das pretas: bispo d8xc7 remove o defensor da torre a8.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'd8c7'
      and ev['candidates'][0]['cp'] == 180 and ev['mate'] is None,
      'espelho pretas: bispo remove o defensor da torre')

# --- Controle: ameaça parável não infla -----------------------------
# Segundo defensor da torre (peao b2): o alvo nao fica sem defesa
# e o gatilho nem dispara.
FEN_SECOND = '7K/8/8/8/8/1N6/1pn5/rb1B1k2 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_SECOND))
check(ev['cp'] == -600
      and candidate_cp(ev, 'd1c2') in (None, -610),
      'segundo defensor nao infla a posicao')
check(not helper_after(FEN_SECOND, 'd1c2'),
      'helper: alvo ainda defendido nao dispara')
# Recapturador pousa defendendo o alvo de novo (cavalo a3xc2
# volta a defender a torre a1): o gatilho dispara para
# precificar, mas o lance nao passa da captura direta da torre.
FEN_RECAP = '7K/8/8/8/8/nN6/2n5/r2B1k2 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_RECAP))
check(ev['cp'] == -310 and candidate_cp(ev, 'd1c2') == -320,
      'recaptura que redefende o alvo nao infla a posicao')
check(helper_after(FEN_RECAP, 'd1c2'),
      'helper: ameaca paravel dispara para precificar')

# --- Estrutura incompleta não dispara -------------------------------
# Sem recaptura possivel (sem o bispo b1): a captura ja vale o
# material cheio no SEE-lite e nao ha dilema.
check(not helper_after(
          '7K/8/8/8/8/1N6/2n5/r2B1k2 w - - 0 1', 'd1c2'),
      'helper: peca movida sem recaptura nao dispara')
# Alvo sem atacante (sem o cavalo b3): ninguem captura a torre
# depois da recaptura.
check(not helper_after(
          '7K/8/8/8/8/8/2n5/rb1B1k2 w - - 0 1', 'd1c2'),
      'helper: alvo sem atacante nao dispara')
# Defensor cravado no rei (cavalo d3 entre o bispo f1 e o rei
# a6) nao defendia a torre c1 de verdade: captura-lo nao cria
# dilema novo.
board = chess.Board('7K/8/k7/4N3/8/3n4/N7/1br2B2 w - - 0 1')
board.push_uci('e5d3')
check(not board.is_check()
      and not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('e5d3')),
      'helper: defensor cravado nao dispara')
# Lance quieto nao remove defensor.
check(not helper_after(FEN_MAIN, 'd1e2'),
      'helper: lance quieto nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('d1c2')
check(not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('d1c2'),
          was_capture=False),
      'helper: was_capture falso nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '7K/8/8/8/8/1N6/2n5/rb1B4 w - - 0 1', 'd1c2'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '8/8/8/8/8/1N6/2n5/rb1B1k2 w - - 0 1', 'd1c2'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('7K/8/8/8/8/1N6/2n5/rb1B4 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('7K/8/6k1/8/8/1N6/2n5/rb1B4 w - - 0 1')
board.push_uci('d1c2')
check(board.is_check()
      and not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('d1c2')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('d1c2')
check(not _quiet_defender_removal_threat(
          board, True, chess.Move(chess.C2, chess.C2)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('c2b1')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('d1c2')),
      'helper: vez errada nao dispara')
check(not _quiet_defender_removal_threat(board, True, None),
      'helper: lance ausente nao dispara')
# Sem o candidato no topo da pilha nao da para saber quem foi
# capturado: nao dispara (limite documentado).
board = chess.Board(FEN_MAIN)
board.push_uci('d1c2')
board = board.copy(stack=False)
check(not _quiet_defender_removal_threat(
          board, True, chess.Move.from_uci('d1c2')),
      'helper: sem pilha do candidato nao dispara')

# --- Teto próprio: no máximo 2 precificações por posição ------------
calls = []
real_threat = analysis._quiet_defender_removal_threat
try:
    analysis._quiet_defender_removal_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_defender_removal_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 remocoes de defensor')

# --- Regressão: posição inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta162_eval: tudo verde')
