"""Beta 164 (frente avaliacao/minerais): desobstrucao com defesa
cruzada precificada por respostas na heuristica sem motor.

Escolha: era o limite documentado da desobstrucao da Beta 163
(e do descoberto da Beta 155). A peca movida sai da frente da
deslizante, que passa a atacar um alvo, mas o segundo alvo so
e defendido pelo primeiro, entao o ganho dele ficava abaixo de
um peao e o lance valia o material parado.

Reproduzido antes: cavalo b2-a4 saia da diagonal do bispo a1,
que passava a atacar a torre h8, com o outro cavalo atacando o
peao h7 bloqueado pelo peao h6 e defendido so pela torre, mas
o lance valia o material parado (470), embora salvar a torre
perdesse o peao. Agora a desobstrucao com defesa cruzada e
precificada pela pior resposta legal, com teto proprio de 2: o
lance vale 570, no topo. Com segundo defensor do peao (bispo
g6) o gatilho nem dispara e o lance vale o material (140); e
quando a torre foge ainda defendendo o segundo alvo, o
gatilho dispara para precificar mas o lance segue valendo o
material parado (470): ameaca paravel nao infla.
DATABASE_PATH=/tmp/b164eval.db python3 tests/test_beta164_eval.py
"""
import os
import re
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
    _position_features, _quiet_clearance_cross_defense_threat,
    classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION subiu com a defesa cruzada descoberta')
# Versao do app e da integracao do pai: so o formato e conferido,
# sem pinar o numero da beta.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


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
    return _quiet_clearance_cross_defense_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Desobstrucao com defesa cruzada ganha o peao -------------------
# Cavalo b2-a4 desobstrui o bispo a1 para a torre h8; o cavalo g5
# ataca o peao h7 bloqueado pelo peao h6 e defendido so pela
# torre. Rei branco em e1 para a torre fugindo para g8 nao cravar
# o cavalo g5 na coluna g.
FEN_MAIN = '4k2r/7p/7P/6N1/8/8/1N6/B3K3 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'b2a4') == 570 and ev['cp'] == 570
      and ev['mate'] is None,
      'cavalo da desobstrucao sobe ao topo acima do material')
check(helper_after(FEN_MAIN, 'b2a4'),
      'helper: desobstrucao com defesa cruzada dispara')
ctx = context_of(board, 'b2a4')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'desobstrucao com defesa cruzada nao sai como lance neutro')
# Cavalo g5-h3 tira o atacante do peao h7 e nao desobstrui nada.
ctx = context_of(board, 'g5h3')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a desobstrucao mostra a perda')
# Espelho das pretas: cavalo b7-d6 desobstrui o bispo a8 para a
# torre h1, com o outro cavalo atacando o peao h2 defendido so
# pela torre (o teto de 2 precifica os dois primeiros cavalos
# na ordem legal).
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'b7d6') == -570 and ev['cp'] == -570
      and ev['mate'] is None,
      'espelho pretas: cavalo desobstrui bispo para a torre')
# A propria peca movida atacando o segundo alvo tambem conta
# (defesa cruzada do descoberto da Beta 155): cavalo c3-e4
# desobstrui o bispo a1 para a torre f6 e ataca o peao d6
# defendido so por ela.
check(helper_after(
          '6k1/8/3p1r2/3P4/8/2N5/8/B5K1 w - - 0 1', 'c3e4'),
      'helper: peca movida no segundo alvo dispara')

# --- Controles: segundo defensor e ameaca paravel nao inflam -------
# Bispo g6 e segundo defensor do peao h7: fugir com a torre nao
# abandona o peao e o gatilho nem dispara.
FEN_SECOND = '4k2r/7p/6bP/6N1/8/8/1N6/B3K3 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_SECOND))
check(candidate_cp(ev, 'b2a4') == 140,
      'segundo defensor do peao nao infla o lance')
check(not helper_after(FEN_SECOND, 'b2a4'),
      'helper: segundo defensor nao dispara')
# Torre d4 foge para e4 ainda defendendo o peao f4 atacado pelo
# cavalo h3: o gatilho dispara para precificar, mas o lance vale
# so o material parado.
FEN_FLEE = '6k1/8/8/8/3r1p2/7N/1N2P3/B5K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_FLEE))
check(candidate_cp(ev, 'b2d3') == 470,
      'torre que foge defendendo o peao nao infla o lance')
check(helper_after(FEN_FLEE, 'b2d3'),
      'helper: ameaca paravel dispara para precificar')
# Segunda perna com ganho de pelo menos um peao ja e a
# desobstrucao da Beta 163: nao duplica.
check(not helper_after(
          '6kr/8/7P/6P1/5p2/7N/1N4P1/B5K1 w - - 0 1', 'b2a4'),
      'helper: segunda perna com ganho nao dispara')

# --- Estrutura incompleta nao dispara -------------------------------
# Lance que nao desobstrui linha nenhuma (cavalo g5-h3, bispo
# segue tapado pelo cavalo b2).
check(not helper_after(FEN_MAIN, 'g5h3'),
      'helper: lance sem desobstrucao nao dispara')
# Peca movida pendurada sem defesa (peao b5 ataca o cavalo a4):
# cai na resposta e a ameaca nao consome tempo.
check(not helper_after(
          '4k2r/7p/7P/1p4N1/8/8/1N6/B3K3 w - - 0 1', 'b2a4'),
      'helper: peca movida pendurada nao dispara')
# Deslizante cravada fora da linha (torre e8 crava o bispo e2 no
# rei e1; o cavalo f3-d4 desobstruiria o bispo para a torre h5,
# que defende sozinha o peao h4 atacado pelo cavalo g2). Sem a
# torre que crava, a mesma estrutura dispara.
check(not helper_after(
          '4r1k1/8/8/7r/7p/5N2/4B1N1/4K3 w - - 0 1', 'f3d4'),
      'helper: deslizante cravada nao dispara')
check(helper_after(
          '6k1/8/8/7r/7p/5N2/4B1N1/4K3 w - - 0 1', 'f3d4'),
      'helper: mesma desobstrucao sem cravada dispara')
# Segundo atacante cravado fora da linha (torre g8 crava o
# cavalo g5 no rei g1; capturar o peao h7 sai da coluna da
# cravada).
check(not helper_after(
          '4k1rr/7p/7P/6N1/8/8/1N6/B5K1 w - - 0 1', 'b2a4'),
      'helper: segundo atacante cravado nao dispara')
# En passant que desobstrui pela origem: peao e5 captura d6, o
# bispo b2 passa a atacar a torre h8 e o cavalo g5 ataca o peao
# h7 defendido so por ela.
check(helper_after(
          '4k2r/7p/7P/3pP1N1/8/8/1B6/4K3 w - d6 0 1', 'e5d6'),
      'helper: en passant com desobstrucao dispara')
# Promocao que desobstrui pela origem: peao b7 vira dama em b8,
# o bispo a6 passa a atacar a torre c8 e o cavalo e6 ataca o
# peao c7 defendido so por ela (rei preto fora da oitava para a
# dama nao cravar a torre defensora).
check(helper_after(
          '2r5/1Pp5/B1P1N2k/8/8/8/8/1R4K1 w - - 0 1', 'b7b8q'),
      'helper: promocao com desobstrucao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '7r/7p/7P/6N1/8/8/1N6/B3K3 w - - 0 1', 'b2a4'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '4k2r/7p/7P/6N1/8/8/1N6/B7 w - - 0 1', 'b2a4'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('7r/7p/7P/6N1/8/8/1N6/B3K3 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque descoberto ja e precificado por respostas: nao duplica
# (rei g7 na diagonal do bispo desobstruido).
board = chess.Board('7r/6k1/7P/6N1/8/8/1N6/B3K3 w - - 0 1')
board.push_uci('b2a4')
check(board.is_check()
      and not _quiet_clearance_cross_defense_threat(
          board, True, chess.Move.from_uci('b2a4')),
      'helper: xeque descoberto nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('b2a4')
check(not _quiet_clearance_cross_defense_threat(
          board, True, chess.Move(chess.A4, chess.A4)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_clearance_cross_defense_threat(
          board, True, chess.Move.from_uci('a4h8')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_clearance_cross_defense_threat(
          board, True, chess.Move.from_uci('b2a4')),
      'helper: vez errada nao dispara')
check(not _quiet_clearance_cross_defense_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_clearance_cross_defense_threat
try:
    analysis._quiet_clearance_cross_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_clearance_cross_defense_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 desobstrucoes cruzadas')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta164_eval: tudo verde')
