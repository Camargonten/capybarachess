"""Beta 171 (frente avaliacao/minerais): defesa cruzada da
promocao precificada por respostas na heuristica sem motor.

Escolha: lacuna da Beta 167, que exige as duas pernas do
dilema na peca movida (atacar o controlador unico da casa de
promocao e defender a casa). Aqui as pernas estao divididas:
a peca movida ataca o controlador e outra peca ja defendia a
casa, ou a peca movida passa a defender a casa e outra peca
ja atacava o controlador. Ficar perde o controlador,
bloquear a casa perde quem bloqueia para quem a defende e
fugir com o controlador libera a promocao.

Reproduzido antes: cavalo b4-a6 passava a atacar o cavalo c7,
unico controlador da casa e8 do peao e7 defendida pelo bispo
g6, mas valia 430 (SEE-lite) e a promocao imediata ocupava o
topo; nenhum gatilho existente disparava. Agora a defesa
cruzada e precificada pela pior resposta legal, com teto
proprio de 2: o lance vale 850, no topo. Sem a outra perna,
com segundo controlador, controlador defendido demais, perna
preexistente, peao cravado fora da coluna ou peca movida
pendurada sem defesa o gatilho nem dispara; e quando o
adversario captura a peca movida defendida ou o controlador
deslizante foge ainda controlando a casa, o gatilho dispara
para precificar mas o lance segue valendo o SEE-lite: ameaca
paravel nao infla.
DATABASE_PATH=/tmp/b171eval.db python3 tests/test_beta171_eval.py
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
    if not cond:
        errors.append(label)


import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_promotion_controller_attack_threat,
    _quiet_promotion_cross_defense_threat, classify_move)

# A integracao da Beta 171 sobe a versao de precisao; aqui so
# se exige que ela nao volte atras da Beta 170.
check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 36 da defesa cruzada da promocao')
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


def all_candidate_cp(fen, uci):
    # Candidato fora dos entregues tambem precisa de valor
    # conferivel nos controles negativos: amplia a lista so aqui.
    real_multipv = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        return candidate_cp(_heuristic_evaluation(chess.Board(fen)),
                            uci)
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real_multipv


def helper_after(fen, uci, mover_is_white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_defense_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Pernas divididas: dilema completo ------------------------------
# Cavalo b4-a6 ataca o cavalo c7, unico controlador da casa
# e8 do peao e7; o bispo g6 ja defendia a casa. Ficar perde o
# controlador, bloquear e8 perde ele para o bispo e fugir
# libera a promocao. O peao b5 defende o cavalo movido.
FEN_MAIN = '8/2n1P3/6B1/1P6/1N6/8/8/k5K1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'b4a6') == 850 and ev['cp'] == 850
      and ev['mate'] is None
      and ev['candidates'][0]['uci'] == 'b4a6',
      'defesa cruzada da promocao sobe ao topo')
check(helper_after(FEN_MAIN, 'b4a6'),
      'helper: peca movida ataca, outra defende a casa')
# Capturar fazendo a perna tambem dispara: cavalo b4xa6.
check(helper_after('8/2n1P3/p5B1/1P6/1N6/8/8/k5K1 w - - 0 1',
                   'b4a6'),
      'helper: captura fazendo a perna dispara')
check(all_candidate_cp(
          '8/2n1P3/p5B1/1P6/1N6/8/8/k5K1 w - - 0 1', 'b4a6')
      == 850,
      'captura fazendo a perna tambem precifica')
# Perna inversa: cavalo g4-f6 passa a defender a casa e8 e o
# bispo d6 ja atacava o controlador c7 (peao e5 defende os
# dois contra a contra-captura do bloqueio).
FEN_VARIANT = '7k/2n1P3/3B4/4P3/6N1/8/8/6K1 w - - 0 1'
check(helper_after(FEN_VARIANT, 'g4f6'),
      'helper: peca movida defende a casa, outra ataca')
check(all_candidate_cp(FEN_VARIANT, 'g4f6') == 850,
      'perna inversa tambem precifica acima do material')
ctx = context_of(board, 'b4a6')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'defesa cruzada da promocao nao sai como lance neutro')
# Rei g1-f1 nao faz perna nenhuma: o dilema nao nasce e a
# perda para a defesa cruzada aparece.
ctx = context_of(board, 'g1f1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'nao fazer a perna mostra a perda')
# Espelho das pretas: cavalo b5-a3 ataca o controlador c2 da
# casa e1 do peao e2, defendida pelo bispo g3.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'b5a3') == -850 and ev['cp'] == -850
      and ev['mate'] is None,
      'espelho pretas: defesa cruzada da promocao no topo')
check(helper_after(board_black.fen(), 'b5a3',
                   mover_is_white=False),
      'helper: espelho pretas dispara')

# --- Controles: estrutura incompleta nao infla ----------------------
# Sem quem defenda a casa (sem bispo g6): bloquear e8 nao
# custa o controlador e o gatilho nem dispara.
FEN_NO_DEFENDER = '8/2n1P3/8/1P6/1N6/8/8/k5K1 w - - 0 1'
check(all_candidate_cp(FEN_NO_DEFENDER, 'b4a6') == 100,
      'sem a perna que defende a casa nao infla o lance')
check(not helper_after(FEN_NO_DEFENDER, 'b4a6'),
      'helper: sem defensor da casa nao dispara')
# Sem quem ataque o controlador: cavalo g4-f6 so defende a
# casa de novo e ninguem cobra o controlador parado.
FEN_NO_ATTACKER = '8/2n1P3/6B1/1P6/6N1/8/8/k5K1 w - - 0 1'
check(all_candidate_cp(FEN_NO_ATTACKER, 'g4f6') == 430,
      'sem a perna que ataca o controlador nao infla o lance')
check(not helper_after(FEN_NO_ATTACKER, 'g4f6'),
      'helper: sem atacante do controlador nao dispara')
# Segundo controlador (cavalo g7 tambem controla e8): cair o
# primeiro nao libera a promocao.
FEN_SECOND = '8/2n1P1n1/6B1/1P6/1N6/8/8/k5K1 w - - 0 1'
check(all_candidate_cp(FEN_SECOND, 'b4a6') == 110,
      'segundo controlador nao infla o lance')
check(not helper_after(FEN_SECOND, 'b4a6'),
      'helper: segundo controlador nao dispara')
# Controlador defendido demais: dama a1-a5 ataca o cavalo c7
# defendido pelo bispo b8; capturar perde a dama no troca.
check(not helper_after(
          '1b5k/2n1P3/6B1/1P6/8/8/8/Q5K1 w - - 0 1', 'a1a5'),
      'helper: controlador defendido demais nao dispara')
# As duas pernas na peca movida e a Beta 167, nao esta.
FEN_BOTH = '7k/2n1P3/8/8/8/8/8/3Q2K1 w - - 0 1'
check(not helper_after(FEN_BOTH, 'd1d7'),
      'helper: duas pernas na movida nao dispara aqui')
board_both = chess.Board(FEN_BOTH)
board_both.push_uci('d1d7')
check(_quiet_promotion_controller_attack_threat(
          board_both, True, chess.Move.from_uci('d1d7')),
      'helper: duas pernas segue sendo a Beta 167')
# Perna preexistente: torre c1 ja atacava o controlador c7
# pela coluna; c1-c6 nao criou dilema nenhum.
check(not helper_after(
          '8/2n1P3/6B1/1P6/8/8/8/k1R3K1 w - - 0 1', 'c1c6'),
      'helper: perna preexistente nao dispara')
# Peca movida pendurada sem defesa (sem peao b5): cai na
# resposta e o dilema some.
FEN_HANGING = '8/2n1P3/6B1/8/1N6/8/8/k5K1 w - - 0 1'
check(all_candidate_cp(FEN_HANGING, 'b4a6') == 110,
      'peca movida pendurada nao infla o lance')
check(not helper_after(FEN_HANGING, 'b4a6'),
      'helper: peca movida pendurada nao dispara')
# Peao e7 cravado pela torre h7 no rei a7: promover sai da
# fileira da cravada (cavalo g3-e4 ataca o controlador d6 e
# o bispo g6 defende a casa).
check(not helper_after(
          '8/K3P2r/3n2B1/8/8/3P2N1/8/6k1 w - - 0 1', 'g3e4'),
      'helper: peao cravado fora da coluna nao dispara')
# Casa da frente ocupada: promocao so por captura fica fora.
check(not helper_after(
          '4b3/2n1P3/6B1/1P6/1N6/8/8/k5K1 w - - 0 1', 'b4a6'),
      'helper: casa de promocao ocupada nao dispara')
# Sem peao na setima nao ha casa de promocao para disputar.
check(not helper_after(
          '8/2n5/6B1/1P6/1N6/8/8/k5K1 w - - 0 1', 'b4a6'),
      'helper: sem peao na setima nao dispara')
# Rei ou peao como peca movida fica fora do subconjunto.
check(not helper_after(FEN_MAIN, 'g1f1'),
      'helper: rei movido nao dispara')
check(not helper_after(FEN_MAIN, 'e7e8q'),
      'helper: peao movido (promocao) nao dispara')

# --- Paravel: dispara para precificar, mas nao infla ----------------
# Peao b7 captura a peca movida defendida pelo peao b5: a
# recaptura e a contra-captura do peao b5 limitam o lance ao
# SEE-lite, sem o premio do dilema.
FEN_PARRY_CAPTURE = '8/1pn1P3/6B1/1P6/1N6/8/8/k5K1 w - - 0 1'
check(all_candidate_cp(FEN_PARRY_CAPTURE, 'b4a6') == 110,
      'captura da peca movida nao infla o lance')
check(helper_after(FEN_PARRY_CAPTURE, 'b4a6'),
      'helper: ameaca paravel por captura dispara p/ precificar')
# Controlador deslizante foge ainda controlando a casa: torre
# a8-b8 segue controlando e8 sem ser atacada pelo cavalo b6.
FEN_PARRY_SLIDER = 'r6k/4PB2/8/3N4/8/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_PARRY_SLIDER, 'd5b6') == 250,
      'controlador que foge controlando nao infla o lance')
check(helper_after(FEN_PARRY_SLIDER, 'd5b6'),
      'helper: ameaca paravel por fuga dispara p/ precificar')

# --- Borda: rei, vez, roque, en passant e dado podre ----------------
check(not helper_after(
          '8/2n1P3/6B1/1P6/1N6/8/8/6K1 w - - 0 1', 'b4a6'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '8/2n1P3/6B1/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/2n1P3/6B1/1P6/1N6/8/8/6K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
check(not helper_after(
          '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: en passant nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('b4a6')
check(not _quiet_promotion_cross_defense_threat(
          board, True, chess.Move(chess.A6, chess.A6)),
      'helper: lance podre sem sair do lugar nao dispara')
check(not _quiet_promotion_cross_defense_threat(
          board, True, chess.Move.from_uci('b4c6')),
      'helper: lance que nao corresponde ao tabuleiro nao dispara')
# Sem a pilha nao da para provar que a perna e nova no lance.
board_no_stack = chess.Board(board.fen())
check(not _quiet_promotion_cross_defense_threat(
          board_no_stack, True, chess.Move.from_uci('b4a6')),
      'helper: sem pilha nao afirma a perna nova')
board.turn = chess.WHITE
check(not _quiet_promotion_cross_defense_threat(
          board, True, chess.Move.from_uci('b4a6')),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_cross_defense_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_cross_defense_threat
try:
    analysis._quiet_promotion_cross_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_cross_defense_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 defesas cruzadas')

# --- Fuzz leve: helper nunca quebra nem altera o tabuleiro ----------
rng = random.Random(171)
fuzz_ok = True
for _game in range(30):
    board = chess.Board()
    for _ply in range(40):
        legal = list(board.legal_moves)
        if not legal:
            break
        move = rng.choice(legal)
        mover_is_white = board.turn == chess.WHITE
        board.push(move)
        fen_before = board.fen()
        result = _quiet_promotion_cross_defense_threat(
            board, mover_is_white, move)
        if not isinstance(result, bool) or board.fen() != fen_before:
            fuzz_ok = False
            break
    if not fuzz_ok:
        break
check(fuzz_ok, 'fuzz: helper estavel e sem efeito colateral')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta171_eval: tudo verde')
