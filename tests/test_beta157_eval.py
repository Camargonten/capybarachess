"""Beta 157 (frente avaliacao/minerais): cravada relativa
explorada por atacante barato precificada por respostas na
heuristica sem motor.

Reproduzido antes: bispo b2 cravava o cavalo d4 (defendido pelo
peao c5) na torre f6 e o peao e2-e3 passava a atacar o cavalo,
mas o lance valia o material parado (650, fora do topo; o topo
era capturar o peao c5 por 750). O espeto (Beta 151) exige ganho
capturando a peca da frente com a propria deslizante e o garfo
exige dois alvos atacados com ganho: nenhum disparava. Agora a
cravada relativa com atacante barato e precificada pela pior
resposta legal, com teto proprio de 2: ficar perde o cavalo pelo
peao, sair expoe a torre ao bispo, e o lance vale 870. Ameaca
paravel (peao f4 captura o atacante) nao infla.
DATABASE_PATH=/tmp/b157eval.db python3 tests/test_beta157_eval.py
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
    _position_features, _quiet_pin_threat,
    _quiet_relative_pin_threat, _quiet_skewer_threat, classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 22 invalida cache da heuristica antiga')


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
    return _quiet_relative_pin_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Cravada relativa ganha material --------------------------------
# Bispo b2 crava o cavalo d4 na torre f6; peao e3 ataca o cavalo
# defendido pelo peao c5. Ficar perde o cavalo pelo peao (+220),
# sair expoe a torre ao bispo: o lance vale 650 + 220.
FEN_PIN = 'k7/8/5r2/2p5/N2n4/1P4N1/PB2PPPP/6K1 w - - 0 1'
board = chess.Board(FEN_PIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e2e3'
      and ev['candidates'][0]['cp'] == 870
      and ev['mate'] is None,
      'peao que explora a cravada relativa e o topo acima do material')
check(helper_after(FEN_PIN, 'e2e3'),
      'helper: cravada relativa com atacante barato dispara')
ctx = context_of(board, 'e2e3')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'explorar a cravada relativa nao sai mais como lance comum')
ctx = context_of(board, 'a4c3')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a cravada relativa mostra a perda')
# Espelho das pretas: peao e6 ataca o cavalo d5 cravado na torre.
board_black = chess.Board(FEN_PIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e7e6'
      and ev['candidates'][0]['cp'] == -870 and ev['mate'] is None,
      'espelho pretas: peao explora a cravada relativa')

# --- Variantes do gatilho -------------------------------------------
# Deslizante movida cria a cravada, peao ja atacava a frente.
check(helper_after('k7/8/5q2/8/3n4/4P3/8/B5K1 w - - 0 1', 'a1b2'),
      'helper: deslizante movida criando a cravada dispara')
# Linha descoberta: peao c3 sai da diagonal do bispo e o peao e3
# ja atacava o cavalo cravado na dama.
check(helper_after('k7/8/5q2/8/3n4/2P1P3/1B6/6K1 w - - 0 1', 'c3c4'),
      'helper: cravada relativa descoberta dispara')
# Atacante barato e a peca movida (posicao principal) e a peca de
# tras pode ser a dama: bispo crava cavalo na dama, peao ataca.
check(helper_after('k7/8/5q2/8/3n4/8/1B2P3/6K1 w - - 0 1', 'e2e3'),
      'helper: cravada relativa na dama dispara')
# Sem atacante barato, o espeto tambem nao dispara (capturar o
# cavalo defendido com o bispo perde a troca): sem preco novo.
board = chess.Board('k7/8/5q2/8/3n4/8/8/B5K1 w - - 0 1')
board.push_uci('a1b2')
check(not _quiet_relative_pin_threat(
          board, True, chess.Move.from_uci('a1b2'))
      and not _quiet_skewer_threat(
          board, True, chess.Move.from_uci('a1b2')),
      'helper: cravada relativa sem atacante barato nao dispara')
# Rei atras e a cravada da Beta 150: helper novo nao duplica e a
# cravada no rei continua disparando.
board = chess.Board('8/8/5k2/8/3n4/8/1B2P3/6K1 w - - 0 1')
board.push_uci('e2e3')
check(not _quiet_relative_pin_threat(
          board, True, chess.Move.from_uci('e2e3'))
      and _quiet_pin_threat(board, True, chess.Move.from_uci('e2e3')),
      'helper: rei atras fica com a cravada no rei')
# Cravada relativa antiga sem relacao com o lance nao dispara.
check(not helper_after('k7/8/5q2/8/3n4/4P3/1B6/6K1 w - - 0 1', 'g1h1'),
      'helper: cravada relativa antiga nao dispara')

# --- Controle: ameaca paravel nao infla -----------------------------
# Peao f4 captura o peao atacante: o gatilho dispara para
# precificar, mas o valor fica no material parado (-890) e o
# lance nao entra no topo.
FEN_PARRY = 'k7/8/5q2/8/3n1p2/8/1B2P3/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_PARRY))
check(ev['cp'] == -890
      and candidate_cp(ev, 'e2e3') in (None, -890, -990),
      'ameaca paravel nao infla a posicao')
check(helper_after(FEN_PARRY, 'e2e3'),
      'helper: ameaca paravel dispara para precificar')

# --- SEE: sem ganho nas duas pernas nao dispara ---------------------
# Atacante do mesmo valor da frente defendida: ganho zero.
check(not helper_after('k7/8/5q2/N7/3n4/8/1B6/6K1 w - - 0 1', 'a5c6'),
      'helper: atacante sem ganho na frente nao dispara')
# Peca de tras defendida e do valor da deslizante: ganho zero.
check(not helper_after(
          'k7/6p1/5b2/8/3n4/8/1B2P3/6K1 w - - 0 1', 'e2e3'),
      'helper: peca de tras sem ganho nao dispara')
# Frente e peao defendido: atacante peao ganha zero.
check(not helper_after('k7/8/5q2/8/3p4/8/1B2P3/6K1 w - - 0 1', 'e2e3'),
      'helper: peao defendido na frente nao dispara')
# Deslizante cravada no rei nao captura a de tras fora da linha.
check(not helper_after(
          '1r6/8/5q2/8/3n4/8/1B2P3/1K6 w - - 0 1', 'e2e3'),
      'helper: deslizante cravada nao crava relativo')
# Atacante barato cravado no rei nao captura a frente.
check(not helper_after(
          'k3r3/8/5q2/8/3n4/8/1B2P3/4K3 w - - 0 1', 'e2e3'),
      'helper: atacante cravado nao explora a cravada')

# --- Borda: rei, vez, roque e dado podre ----------------------------
board = chess.Board('8/8/5r2/2p5/N2n4/1P4N1/PB2PPPP/6K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/8/5q2/8/3n4/8/1B2P3/6K1 w - - 0 1', 'e2e3'),
      'helper: sem rei adversario nao dispara')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('8/8/5q2/8/3n1k2/8/1B2P3/6K1 w - - 0 1')
board.push_uci('e2e3')
check(board.is_check()
      and not _quiet_relative_pin_threat(
          board, True, chess.Move.from_uci('e2e3')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          'k7/8/5q2/8/3n4/4P3/1B6/R3K3 w Q - 0 1', 'e1c1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_PIN)
board.push_uci('e2e3')
check(not _quiet_relative_pin_threat(
          board, True, chess.Move(chess.E3, chess.E3)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_relative_pin_threat(
          board, True, chess.Move.from_uci('e3d4')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_relative_pin_threat(
          board, True, chess.Move.from_uci('e2e3')),
      'helper: vez errada nao dispara')
check(not _quiet_relative_pin_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_relative_pin_threat
try:
    analysis._quiet_relative_pin_threat = (
        lambda board_, mover_, move_: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_relative_pin_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 cravadas relativas')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta157_eval: tudo verde')
