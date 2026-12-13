"""Beta 162 (frente avaliacao/minerais): ataque duplo com defesa
cruzada precificado por respostas na heuristica sem motor.

Escolha: era o limite documentado do descoberto (Beta 155) e do
ataque duplo (Beta 156). A peca movida ataca dois alvos, mas um
deles so e defendido pelo outro: o SEE-lite descontava a defesa
do segundo alvo e o ganho dele ficava abaixo de um peao, embora
salvar o primeiro alvo abandonasse o segundo.

Reproduzido antes: cavalo g5-f7 atacava o bispo d6 e o peao e5,
que so o bispo defendia (cavalo c7 cravado pela torre c2 no rei
c8 nao foge nem defende; peao d7 tapa a fuga do rei defendendo o
bispo), mas o lance valia o material parado (70) e empatava com
lance quieto, embora o bispo fugisse sem continuar defendendo o
peao (fugas c5/b4/a3/e7/f8; c7/b8 tapadas pelo cavalo cravado).
Agora a defesa cruzada e precificada pela pior resposta legal,
com teto proprio de 2: o lance vale 170 no topo. Segundo
defensor do peao e defensor que foge ainda defendendo (torre que
desliza na fileira do peao) nao inflam.
DATABASE_PATH=/tmp/b162eval.db python3 tests/test_beta162_eval.py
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
    _position_features, _quiet_cross_defense_threat, classify_move)

check(PRECISION_VERSION >= 27,
      'PRECISION_VERSION subiu com a defesa cruzada')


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
    return _quiet_cross_defense_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Defesa cruzada ganha material ----------------------------------
# Cavalo g5-f7 ataca o bispo d6 e o peao e5 defendido so por ele;
# o peao e4 tapa a fuga do peao e5.
FEN_MAIN = '2k5/2np4/3b4/4p1N1/4P3/8/2R5/7K w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'g5f7'
      and ev['candidates'][0]['cp'] == 170
      and ev['mate'] is None,
      'cavalo da defesa cruzada e o topo acima do material')
check(helper_after(FEN_MAIN, 'g5f7'),
      'helper: defesa cruzada dispara')
ctx = context_of(board, 'g5f7')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'defesa cruzada nao sai mais como lance comum')
ctx = context_of(board, 'c2a2')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a defesa cruzada mostra a perda')
# Espelho das pretas: cavalo g4-f2 ataca o bispo d3 e o peao e4.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'g4f2'
      and ev['candidates'][0]['cp'] == -170 and ev['mate'] is None,
      'espelho pretas: cavalo ataca bispo e peao que ele defende')

# --- Controle: ameaca paravel nao infla -----------------------------
# Segundo defensor do peao (peao f6): fugir com o bispo nao
# abandona o peao e o gatilho nem dispara.
FEN_SECOND = '2k5/2np4/3b1p2/4p1N1/4P3/8/2R5/7K w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_SECOND))
check(ev['cp'] == -30
      and candidate_cp(ev, 'g5f7') in (None, -30),
      'segundo defensor nao infla a posicao')
check(not helper_after(FEN_SECOND, 'g5f7'),
      'helper: alvo ainda defendido nao dispara')
# Defensor que foge ainda defendendo: cavalo e3-c4 ataca a torre
# a5 e o peao e5 que so ela defende, mas a torre desliza para
# b5/c5/d5 continuando a defender o peao: o gatilho dispara para
# precificar, mas o lance vale so o material parado.
FEN_FLEE = '6k1/8/8/r3p3/4P3/1P2N3/8/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_FLEE))
check(ev['cp'] == -80
      and candidate_cp(ev, 'e3c4') in (None, -80),
      'defensor que foge defendendo nao infla a posicao')
check(helper_after(FEN_FLEE, 'e3c4'),
      'helper: ameaca paravel dispara para precificar')

# --- Estrutura incompleta nao dispara -------------------------------
# Ataques preexistentes (dama d4 ja atacava o bispo e5 e o peao
# f4 que so ele defende, e desliza para e4): nao e ameaca nova.
check(not helper_after(
          '7k/8/8/4b3/3Q1p2/3P4/8/6K1 w - - 0 1', 'd4e4'),
      'helper: ataques preexistentes nao disparam')
# Peca movida pendurada sem defesa (torre f8 ataca f7): cai na
# resposta e a ameaca nao consome tempo.
check(not helper_after(
          '2k2r2/2np4/3b4/4p1N1/4P3/8/2R5/7K w - - 0 1', 'g5f7'),
      'helper: peca movida pendurada nao dispara')
# Peca movida cravada fora da linha (torre f8 crava o cavalo f7
# no rei f1) nao captura nenhum dos alvos.
check(not helper_after(
          '2k2r2/2np4/3b4/4p1N1/4P3/8/2R5/5K2 w - - 0 1', 'g5f7'),
      'helper: peca movida cravada nao dispara')
# Lance quieto que nao ataca alvo nenhum.
check(not helper_after(FEN_MAIN, 'c2a2'),
      'helper: lance sem ataque duplo nao dispara')
# En passant que pousa atacando a dama e o peao que so ela
# defende, e promocao a cavalo atacando o bispo e o peao que so
# ele defende, disparam.
check(helper_after(
          'k7/2q1p3/8/2PpP3/8/8/8/6K1 w - d6 0 1', 'e5d6'),
      'helper: en passant com defesa cruzada dispara')
check(helper_after(
          'k7/4b1P1/5p2/5P2/8/8/8/6K1 w - - 0 1', 'g7g8n'),
      'helper: promocao com defesa cruzada dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '8/2np4/3b4/4p1N1/4P3/8/2R5/7K w - - 0 1', 'g5f7'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '2k5/2np4/3b4/4p1N1/4P3/8/2R5/8 w - - 0 1', 'g5f7'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/2np4/3b4/4p1N1/4P3/8/2R5/7K w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('7k/2np4/3b4/4p1N1/4P3/8/2R5/7K w - - 0 1')
board.push_uci('g5f7')
check(board.is_check()
      and not _quiet_cross_defense_threat(
          board, True, chess.Move.from_uci('g5f7')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('g5f7')
check(not _quiet_cross_defense_threat(
          board, True, chess.Move(chess.F7, chess.F7)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_cross_defense_threat(
          board, True, chess.Move.from_uci('f7d6')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_cross_defense_threat(
          board, True, chess.Move.from_uci('g5f7')),
      'helper: vez errada nao dispara')
check(not _quiet_cross_defense_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_cross_defense_threat
try:
    analysis._quiet_cross_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_cross_defense_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 defesas cruzadas')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta162_eval: tudo verde')
