"""Beta 163 (frente avaliacao/minerais): desobstrucao dupla
precificada por respostas na heuristica sem motor.

Escolha: o descoberto (Beta 155) e o ataque duplo (Beta 156)
exigem que a propria peca movida ataque o segundo alvo. Na
desobstrucao a peca movida apenas sai da frente da deslizante e
quem ataca o segundo alvo e outra peca, entao o lance valia o
material parado.

Reproduzido antes: cavalo b2-a4 saia da diagonal do bispo a1,
que passava a atacar a torre h8 defendida pelo rei, com o outro
cavalo atacando o peao f4 indefeso (peao h6 tapa a fuga da torre
pela coluna h defendendo o peao), mas o lance valia o material
parado (670) e parecia perda de um peao para o topo (770),
embora salvar a torre perdesse o peao. Agora a desobstrucao e
precificada pela pior resposta legal, com teto proprio de 2: o
lance vale 770, empatado no topo. Sem o peao h6 a torre foge
para h4 defendendo o peao f4 e o lance segue valendo o material
parado (570): ameaca paravel nao infla.
DATABASE_PATH=/tmp/b163eval.db python3 tests/test_beta163_eval.py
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
    _position_features, _quiet_clearance_threat, classify_move)

check(PRECISION_VERSION >= 28,
      'PRECISION_VERSION subiu com a desobstrucao')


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
    return _quiet_clearance_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Desobstrucao ganha material ------------------------------------
# Cavalo b2-a4 desobstrui o bispo a1 para a torre h8; o cavalo h3
# ataca o peao f4 indefeso e o peao h6 tapa a coluna h.
FEN_MAIN = '6kr/8/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'b2a4') == 770 and ev['cp'] == 770
      and ev['mate'] is None,
      'cavalo da desobstrucao empata no topo acima do material')
check(helper_after(FEN_MAIN, 'b2a4'),
      'helper: desobstrucao dispara')
ctx = context_of(board, 'b2a4')
check(ctx.loss == 0 and ctx.rank == 2
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'desobstrucao nao sai mais como perda de peao')
# Cavalo h3-f2 tira o atacante do peao f4 e nao desobstrui nada.
ctx = context_of(board, 'h3f2')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a desobstrucao mostra a perda')
# Espelho das pretas: cavalo b7-c5 desobstrui o bispo a8 para a
# torre h1, com o outro cavalo atacando o peao f5.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'b7c5') == -770 and ev['cp'] == -770
      and ev['mate'] is None,
      'espelho pretas: cavalo desobstrui bispo para a torre')

# --- Controle: ameaca paravel nao infla -----------------------------
# Sem o peao h6 a torre foge para h4 defendendo o peao f4: o
# gatilho dispara para precificar, mas o lance vale so o material
# parado.
FEN_FLEE = '6kr/8/8/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_FLEE))
check(candidate_cp(ev, 'b2a4') == 570,
      'torre que foge defendendo o peao nao infla o lance')
check(helper_after(FEN_FLEE, 'b2a4'),
      'helper: ameaca paravel dispara para precificar')
# Segunda perna defendida (cavalo e6 defende o peao f4): capturar
# o peao perde a troca e o gatilho nem dispara.
check(not helper_after(
          '6kr/8/4n2P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: segunda perna defendida nao dispara')
# Alvo da deslizante defendido demais (cavalo h8 defendido pelo
# rei: bispo captura perdendo a troca) nao dispara.
check(not helper_after(
          '6kn/8/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: alvo da deslizante sem ganho nao dispara')
# Dois alvos de menor para cima ja sao o garfo da Beta 149.
check(not helper_after(
          '6kr/8/7P/6P1/5n2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: sem perna de peao nao dispara')

# --- Estrutura incompleta nao dispara -------------------------------
# Lance que nao desobstrui linha nenhuma (cavalo h3-f2, bispo
# segue tapado pelo cavalo b2).
check(not helper_after(FEN_MAIN, 'h3f2'),
      'helper: lance sem desobstrucao nao dispara')
# Peca movida pendurada sem defesa (peao b5 ataca o cavalo a4):
# cai na resposta e a ameaca nao consome tempo.
check(not helper_after(
          '6kr/8/7P/1p4P1/5p2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: peca movida pendurada nao dispara')
# Deslizante cravada fora da linha (torre e8 crava o bispo e2 no
# rei e1; o cavalo f3-d4 desobstruiria o bispo para a torre h5,
# com o cavalo c3 atacando o peao a4). Sem a torre que crava, a
# mesma estrutura dispara.
check(not helper_after(
          '4r1k1/8/8/7r/p7/2N2N2/4B3/4K3 w - - 0 1', 'f3d4'),
      'helper: deslizante cravada nao dispara')
check(helper_after(
          '6k1/8/8/7r/p7/2N2N2/4B3/4K3 w - - 0 1', 'f3d4'),
      'helper: mesma desobstrucao sem cravada dispara')
# Segundo atacante cravado fora da linha (torre h8 crava o cavalo
# h3 no rei h1; capturar o peao f4 sai da coluna da cravada).
check(not helper_after(
          '6kr/8/8/6P1/5p2/7N/1N4P1/B6K w - - 0 1', 'b2a4'),
      'helper: segundo atacante cravado nao dispara')
# En passant que desobstrui pela origem: peao e5 captura d6, o
# bispo b2 passa a atacar a torre h8 e o cavalo h3 ataca o peao
# f4.
check(helper_after(
          '6kr/8/7P/3pP1P1/5p2/7N/1B4P1/6K1 w - d6 0 1', 'e5d6'),
      'helper: en passant com desobstrucao dispara')
# Promocao que desobstrui pela origem: peao b7 vira dama em b8, o
# bispo a6 passa a atacar a torre c8 e o cavalo h3 ataca o peao
# f4.
check(helper_after(
          '2r3k1/1P6/B7/8/5p2/7N/6P1/1R4K1 w - - 0 1', 'b7b8q'),
      'helper: promocao com desobstrucao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '7r/8/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '6kr/8/7P/6P1/5p2/7N/1N4P1/B7 w - - 0 1', 'b2a4'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('7r/8/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque descoberto ja e precificado por respostas: nao duplica
# (rei g7 na diagonal do bispo desobstruido).
board = chess.Board('7r/6k1/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1')
board.push_uci('b2a4')
check(board.is_check()
      and not _quiet_clearance_threat(
          board, True, chess.Move.from_uci('b2a4')),
      'helper: xeque descoberto nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('b2a4')
check(not _quiet_clearance_threat(
          board, True, chess.Move(chess.A4, chess.A4)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_clearance_threat(
          board, True, chess.Move.from_uci('a4h8')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_clearance_threat(
          board, True, chess.Move.from_uci('b2a4')),
      'helper: vez errada nao dispara')
check(not _quiet_clearance_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_clearance_threat
try:
    analysis._quiet_clearance_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_clearance_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 desobstrucoes')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta163_eval: tudo verde')
