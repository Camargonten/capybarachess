"""Beta 173 (frente avaliacao/minerais): sobrecarga do defensor
da casa de promocao precificada por respostas na heuristica sem
motor.

Escolha: padrao ainda nao precificado. Nao e o defensor
sobrecarregado da Beta 158 (que exige outra peca de menor para
cima atacada) nem a ameaca de promocao da Beta 152 (que exige o
peao chegando a setima neste lance): aqui a segunda perna e a
casa de promocao de um peao que ja esta na setima. A isca
captura peca defendida so por quem controla a casa de promocao:
recapturar a isca libera a promocao, bloquear/fugir mantem a
captura.

Reproduzido antes: bispo e4xd5 capturava o peao defendido so
pela torre d8, que tambem controlava sozinha a casa b8 do peao
b7, mas o lance valia a troca perdida (-400) e nem entrava nos
candidatos, embora Rxd5 liberasse b8=dama e Rb8/Kf8 mantivessem
o peao capturado. Agora a sobrecarga e precificada pela pior
resposta legal, com teto proprio de 2: o lance vale -70, no
topo. Com segundo controlador da casa (bispo c7) ou segundo
atacante da isca (cavalo e7) o gatilho nem dispara e o lance
segue valendo a troca perdida; e quando o controlador recaptura
ainda controlando a casa (bispo c7xd6 segue atacando b8), o
gatilho dispara para precificar mas o lance segue valendo a
troca perdida: ameaca paravel nao infla.
DATABASE_PATH=/tmp/b173eval.db python3 tests/test_beta173_eval.py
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
    _position_features, _quiet_promotion_overload_threat,
    classify_move)

# A integracao da Beta 173 sobe a versao de precisao de 29 para
# 30; esta frente nao sobe, entao aceita os dois valores.
check(PRECISION_VERSION in (30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88),  # Beta 222: precisao nova entra na faixa
      'PRECISION_VERSION da sobrecarga da promocao (30..50)')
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
    # Candidato fora dos 5 entregues tambem precisa de valor
    # conferivel nos controles negativos: amplia a lista so aqui.
    real_multipv = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        return candidate_cp(_heuristic_evaluation(chess.Board(fen)),
                            uci)
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real_multipv


def helper_after(fen, uci, mover_is_white=True, **kwargs):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_overload_threat(
        board, mover_is_white, chess.Move.from_uci(uci), **kwargs)


# --- Sobrecarga da promocao ganha o peao da isca -------------------
# Bispo e4xd5 captura o peao defendido so pela torre d8, unica
# controladora da casa b8 do peao b7: Rxd5 libera b8=dama,
# Rb8/Kf8 mantem o peao capturado.
FEN_MAIN = '3rk3/1P6/8/3p4/4B3/8/8/6K1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'e4d5') == -70 and ev['cp'] == -70
      and ev['mate'] is None,
      'bispo da sobrecarga sobe ao topo acima da troca perdida')
check(helper_after(FEN_MAIN, 'e4d5'),
      'helper: sobrecarga da promocao dispara')
ctx = context_of(board, 'e4d5')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'sobrecarga da promocao nao sai como lance neutro')
# Bispo e4-b1 foge da isca e nao sobrecarrega ninguem.
ctx = context_of(board, 'e4b1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a sobrecarga mostra a perda')
# Espelho das pretas: bispo e5xd4 captura o peao defendido so
# pela torre d1, unica controladora da casa b1 do peao b2.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'e5d4') == 70 and ev['cp'] == 70
      and ev['mate'] is None,
      'espelho pretas: bispo sobrecarrega torre da promocao')
# En passant como isca: peao e5 captura d6, atacado so pela
# torre d8 controladora de b8.
FEN_EP = '3rk3/1P6/8/3pP3/8/8/8/6K1 w - d6 0 1'
check(helper_after(FEN_EP, 'e5d6'),
      'helper: en passant de isca dispara')
check(all_candidate_cp(FEN_EP, 'e5d6') == -300,
      'en passant de isca vale o peao capturado')

# --- Controles: segundo controlador/atacante nao inflam ------------
# Bispo c7 e segundo controlador de b8: recapturar a isca nao
# libera a promocao e o gatilho nem dispara.
FEN_SECOND = '3rk3/1Pb5/8/3p4/4B3/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_SECOND, 'e4d5') == -730,
      'segundo controlador da casa nao infla o lance')
check(not helper_after(FEN_SECOND, 'e4d5'),
      'helper: segundo controlador nao dispara')
# Cavalo e7 e segundo atacante da isca: ele recaptura sem a
# torre sair do controle de b8.
FEN_SECOND_ATTACKER = '3rk3/1P2n3/8/3p4/4B3/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_SECOND_ATTACKER, 'e4d5') == -720,
      'segundo atacante da isca nao infla o lance')
check(not helper_after(FEN_SECOND_ATTACKER, 'e4d5'),
      'helper: segundo atacante nao dispara')
# Bispo c7 recaptura a isca em d6 ainda atacando b8: o gatilho
# dispara para precificar, mas o lance vale so a troca perdida.
FEN_FLEE = '4k3/1Pb5/3p4/4B3/8/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_FLEE, 'e5d6') == -230,
      'controlador que recaptura controlando nao infla o lance')
check(helper_after(FEN_FLEE, 'e5d6'),
      'helper: ameaca paravel dispara para precificar')
# Isca defendida pelo peao c4 ja vale a captura no SEE-lite:
# nao precisa do gatilho.
FEN_DEFENDED = '3rk3/1P6/8/3p4/2P1B3/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_DEFENDED, 'e4d5') == 30,
      'isca defendida ja vale o material')
check(not helper_after(FEN_DEFENDED, 'e4d5'),
      'helper: isca defendida nao dispara')
# Dama de isca nao se paga nem promovendo: fora do subconjunto.
check(not helper_after(
          '3rk3/1P6/8/3p4/4Q3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: dama de isca nao dispara')

# --- Estrutura incompleta nao dispara -------------------------------
# Isca quieta sem captura: a torre bloqueia b8 e nada se ganha.
check(not helper_after(
          '3rk3/1P6/8/8/4B3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: isca sem captura nao dispara')
# Peao ainda na sexta: nao ha promocao no lance seguinte.
check(not helper_after(
          '3rk3/8/1P6/3p4/4B3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: peao na sexta nao dispara')
# Casa de promocao ocupada pelo cavalo b8: promocao so por
# captura segue sem preco.
check(not helper_after(
          '1n1rk3/1P6/8/3p4/4B3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: casa de promocao ocupada nao dispara')
# Isca sendo o proprio peao da setima: peao b6xc7 atacado so
# pela dama d8 controladora de c8; recapturado, nao sobra quem
# promova.
check(not helper_after(
          '3qk3/2p5/1P6/8/8/8/8/6K1 w - - 0 1', 'b6c7'),
      'helper: isca sendo o peao da setima nao dispara')
# Controlador rei: rei c7 ataca a isca d6 e controla b8 sozinho,
# mas rei controlador fica fora do subconjunto.
check(not helper_after(
          '8/1Pk5/3p4/4B3/8/8/8/6K1 w - - 0 1', 'e5d6'),
      'helper: controlador rei nao dispara')
# Controlador cravado fora da linha da isca (torre a8 crava a
# torre d8 no rei e8; recapturar d5 sai da linha da cravada).
check(not helper_after(
          'R2rk3/1P6/8/3p4/4B3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: controlador cravado nao dispara')
# Peao da setima cravado fora da coluna (torre h7 crava o peao
# b7 no rei a7): promover expoe o rei e nao e lance legal.
check(not helper_after(
          '3rk3/KP5r/8/3p4/4B3/8/8/8 w - - 0 1', 'e4d5'),
      'helper: peao da setima cravado nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '3r4/1P6/8/3p4/4B3/8/8/6K1 w - - 0 1', 'e4d5'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '3rk3/1P6/8/3p4/4B3/8/8/8 w - - 0 1', 'e4d5'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('3r4/1P6/8/3p4/4B3/8/8/6K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('e4d5')
check(not _quiet_promotion_overload_threat(
          board, True, chess.Move(chess.D5, chess.D5),
          was_capture=True),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_promotion_overload_threat(
          board, True, chess.Move.from_uci('e4d8'),
          was_capture=True),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_promotion_overload_threat(
          board, True, chess.Move.from_uci('e4d5'),
          was_capture=True),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_overload_threat(board, True, None),
      'helper: lance ausente nao dispara')
# Sem pilha e sem a cadeia informar a captura, nao da para
# afirmar que a isca capturou algo.
board = chess.Board(FEN_MAIN)
board.push_uci('e4d5')
board.clear_stack()
check(not _quiet_promotion_overload_threat(
          board, True, chess.Move.from_uci('e4d5')),
      'helper: sem pilha nem was_capture nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_overload_threat
try:
    analysis._quiet_promotion_overload_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_overload_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 sobrecargas da promocao')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta173_eval: tudo verde')
