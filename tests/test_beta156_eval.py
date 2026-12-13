"""Beta 156 (frente avaliacao/minerais): ataque duplo silencioso
com perna de peao precificado por respostas na heuristica sem
motor, e contra-captura sem contar a peca que captura.

Reproduzido antes: Ne4-f6 atacava a dama de e8 e o peao indefeso
de h7 sem deslizante atras da origem, mas valia o material parado
e nem entrava no topo. O garfo (Beta 149) exclui peao como alvo e
o descoberto (Beta 155) exige deslizante atras; o ataque duplo da
propria peca movida com perna de peao ficava sem preco. Agora ele
e precificado pela pior resposta legal, com teto proprio de 2.
A precificacao tambem nao conta mais contra-captura sobre a peca
que vai capturar o alvo (ela sai da casa) nem contra-captura da
peca capturada: dama/bispo atacando o cavalo nao defendem mais o
peao no papel. Ameaca paravel (dama foge defendendo o peao) nao
infla.
DATABASE_PATH=/tmp/b156eval.db python3 tests/test_beta156_eval.py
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
    PRECISION_VERSION, _build_contexts, _counter_capture_gain,
    _heuristic_evaluation, _position_features,
    _quiet_double_attack_threat, _quiet_fork_threat, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 21 invalida cache da heuristica antiga')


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
    return _quiet_double_attack_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Ataque duplo dama + peao ganha material -----------------------
# Torre g8 bloqueia a fuga Qh8 defendendo h7 e o peao f7 bloqueia
# a defesa pela setima fileira: a dama salva-se e o peao (ou a
# torre) cai.
FEN_DOUBLE = 'k3q1r1/5p1p/8/8/4N3/8/5K2/8 w - - 0 1'
board = chess.Board(FEN_DOUBLE)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e4f6'
      and ev['candidates'][0]['cp'] == -1100
      and ev['mate'] is None,
      'cavalo que ataca dama e peao e o topo acima do material')
check(helper_after(FEN_DOUBLE, 'e4f6'),
      'helper: ataque duplo dama + peao dispara')
ctx = context_of(board, 'e4f6')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'ataque duplo nao sai mais como lance comum')
ctx = context_of(board, 'e4c3')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o ataque duplo mostra a perda')
# Espelho das pretas: Ne5-f3 ataca a dama e o peao h2.
board_black = chess.Board(FEN_DOUBLE).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e5f3'
      and ev['candidates'][0]['cp'] == 1100 and ev['mate'] is None,
      'espelho pretas: cavalo ataca dama e peao')

# --- Variantes do gatilho -------------------------------------------
# Peao + peao indefesos: cavalo ataca os dois peoes.
check(helper_after('7k/1p3p2/8/8/4N3/8/5K2/8 w - - 0 1', 'e4d6'),
      'helper: ataque duplo peao + peao dispara')
# Peca movida e peao: peao ataca dama e peao indefeso.
check(helper_after('k7/8/3qPp2/8/4P3/8/5K2/8 w - - 0 1', 'e4e5'),
      'helper: peao que ataca dama e peao dispara')
# Ataque simples a peao, sem segunda perna: nao dispara.
check(not helper_after(FEN_DOUBLE, 'e4g5'),
      'helper: ataque simples nao dispara')
# Duplo so de pecas ja e o garfo da Beta 149: helper novo nao
# duplica e o garfo continua disparando.
board = chess.Board('k3q1r1/5p2/8/8/4N3/8/5K2/8 w - - 0 1')
board.push_uci('e4f6')
check(not _quiet_double_attack_threat(
          board, True, chess.Move.from_uci('e4f6'))
      and _quiet_fork_threat(board, True),
      'helper: duplo so de pecas fica com o garfo')

# --- Controle: ameaca paravel nao infla -----------------------------
# Sem torre g8, Qh8 foge defendendo o peao h7: o gatilho dispara
# para precificar, mas o valor fica no material parado (-780).
FEN_PARRY = 'k3q3/5p1p/8/8/4N3/8/5K2/8 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_PARRY))
check(ev['cp'] == -780 and candidate_cp(ev, 'e4f6') in (None, -780),
      'ameaca paravel nao infla a posicao')
check(helper_after(FEN_PARRY, 'e4f6'),
      'helper: ameaca paravel dispara para precificar')

# --- SEE: alvo defendido sem ganho nao e perna ----------------------
# Peao h7 defendido pelo bispo g8: capturar qualquer alvo perde o
# cavalo, entao nao ha segunda perna.
check(not helper_after(
          'k3q1b1/5p1p/8/8/4N3/8/5K2/8 w - - 0 1', 'e4f6'),
      'helper: peao defendido nao e segunda perna')
# Peca movida cravada nao captura fora da linha da cravada.
check(not helper_after(
          'k3qr2/7p/8/8/4N3/8/5K2/8 w - - 0 1', 'e4f6'),
      'helper: cavalo cravado nao ataca duplo')

# --- Contra-captura nao conta quem captura nem quem e capturado ----
# Bispo e7 ataca o cavalo f6: sem exclusao a contra-captura vale o
# cavalo (320); excluindo a origem de quem captura o peao, vale 0.
board = chess.Board('k3q3/4bp1p/5N2/8/8/8/5K2/8 w - - 0 1')
check(_counter_capture_gain(board, chess.WHITE, chess.BLACK) == 320,
      'contra-captura comum segue contando o cavalo atacado')
check(_counter_capture_gain(
          board, chess.WHITE, chess.BLACK,
          exclude_square=chess.F6,
          exclude_attacker_square=chess.H7) == 0,
      'contra-captura exclui quem captura e quem e capturado')

# --- Borda: rei, vez, roque e dado podre ----------------------------
board = chess.Board('4q1r1/5p1p/8/8/4N3/8/5K2/8 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('4k3/7p/8/8/4N3/8/5K2/8 w - - 0 1')
board.push_uci('e4f6')
check(board.is_check()
      and not _quiet_double_attack_threat(
          board, True, chess.Move.from_uci('e4f6')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          'k3q3/5p1p/8/8/4N3/8/8/4K2R w K - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_DOUBLE)
board.push_uci('e4f6')
check(not _quiet_double_attack_threat(
          board, True, chess.Move.from_uci('e2e4')),
      'helper: lance podre sem peca no destino nao dispara')
check(not _quiet_double_attack_threat(
          board, True, chess.Move.from_uci('e4f7')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_double_attack_threat(
          board, True, chess.Move.from_uci('e4f6')),
      'helper: vez errada nao dispara')
check(not _quiet_double_attack_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
priced = []
real_threat = analysis._quiet_double_attack_threat
real_value = analysis._quiet_threat_value
try:
    analysis._quiet_double_attack_threat = (
        lambda board_, mover_, move_: True)

    def counting_value(board_, mover_, material_cp_):
        priced.append(1)
        return material_cp_(board_), None

    analysis._quiet_threat_value = counting_value
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_double_attack_threat = real_threat
    analysis._quiet_threat_value = real_value
check(len(priced) == 2,
      'teto proprio precifica no maximo 2 ataques duplos por posicao')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta156_eval: tudo verde')
