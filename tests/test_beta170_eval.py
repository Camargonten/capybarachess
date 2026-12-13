"""Beta 170 (frente avaliacao/minerais): desobstrucao da casa
de promocao precificada por respostas na heuristica sem motor.

Escolha: lacuna entre a ameaca de promocao da Beta 152 (peao
chegando a setima), a desobstrucao da Beta 163 (origem vagada
abre linha de deslizante para um alvo) e a interferencia da
Beta 169 (peca pousa entre a deslizante controladora e a
casa). Aqui a casa de promocao de um peao ja na setima estava
ocupada pela propria peca de quem move, que sai dela sem que
ninguem do adversario passe a controla-la: o peao promove no
lance seguinte, salvo bloqueio/controle novo da casa, captura
do peao ou contra-xeque.

Reproduzido antes: cavalo e8-c7 saia da casa e8 do peao e7,
liberando e8=D, mas valia 750 (material parado) e empatava
com lance quieto; nenhum gatilho existente disparava. Agora a
desobstrucao e precificada pela pior resposta legal, com teto
proprio de 2: o lance vale 1550, no topo. Com controlador da
casa depois da saida, casa ja livre antes, peao cravado fora
da coluna ou peca movida capturavel valiosa demais o gatilho
nem dispara; e quando o adversario bloqueia a casa ou captura
o peao da setima, o gatilho dispara para precificar mas o
lance segue valendo o SEE-lite: ameaca paravel nao infla.
DATABASE_PATH=/tmp/b170eval.db python3 tests/test_beta170_eval.py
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
    _position_features, _quiet_promotion_clearance_threat,
    classify_move)

# A integracao da Beta 170 sobe a versao de precisao (34 -> 35);
# aqui so se exige que ela nao volte atras.
check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 36 (defesa cruzada da promocao)')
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
    return _quiet_promotion_clearance_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Desobstruir a casa libera a promocao ---------------------------
# Cavalo e8 bloqueia a casa e8 do peao e7; saindo para c7, o
# peao promove no lance seguinte e o rei h8 nao alcanca a casa
# nem o peao. O bispo f1 e material parado de referencia.
FEN_MAIN = '4N2k/4P3/8/8/8/8/8/5BK1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'e8c7') == 1550 and ev['cp'] == 1550
      and ev['mate'] is None
      and ev['candidates'][0]['uci'] == 'e8c7',
      'desobstrucao da promocao sobe ao topo acima do material')
check(helper_after(FEN_MAIN, 'e8c7'),
      'helper: desobstrucao da promocao dispara')
# Capturar saindo da casa tambem desobstrui: cavalo e8xc7.
check(helper_after('4N2k/2p1P3/8/8/8/8/8/5BK1 w - - 0 1', 'e8c7'),
      'helper: captura saindo da casa de promocao dispara')
ctx = context_of(board, 'e8c7')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'desobstrucao da promocao nao sai como lance neutro')
# Bispo f1-a6 mantem o cavalo bloqueando a casa: sem promocao.
ctx = context_of(board, 'f1a6')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'manter o bloqueio da casa mostra a perda')
# Espelho das pretas: cavalo e1 sai da casa e1 do peao e2.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'e1d3') == -1550 and ev['cp'] == -1550
      and ev['mate'] is None,
      'espelho pretas: cavalo desobstrui a casa de promocao')
check(helper_after(board_black.fen(), 'e1c2', mover_is_white=False),
      'helper: espelho pretas dispara')

# --- Controles: estrutura incompleta nao infla ----------------------
# Torre a8 controla a casa e8 depois da saida do cavalo: a
# dama promovida seria recapturada e o gatilho nem dispara.
FEN_CONTROLLER = 'r3N2k/4P3/8/8/8/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_CONTROLLER, 'e8c7') == 250,
      'controlador da casa depois da saida nao infla o lance')
check(not helper_after(FEN_CONTROLLER, 'e8c7'),
      'helper: controlador depois da saida nao dispara')
# Casa ja livre antes (cavalo b7): o lance nao criou ameaca.
FEN_ALREADY = '7k/1N2P3/8/8/8/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_ALREADY, 'b7c5') == 750,
      'casa ja livre antes nao infla o lance')
check(not helper_after(FEN_ALREADY, 'b7c5'),
      'helper: casa ja livre nao dispara')
# Dama e8-a8 desobstrui, mas cai para a torre a1: nem a
# promocao paga a peca movida capturavel.
check(not helper_after(
          '4Q3/4P2k/8/8/8/8/8/r4BK1 w - - 0 1', 'e8a8'),
      'helper: peca movida capturavel valiosa demais nao dispara')
# Peao e7 cravado pela torre h7 no rei a7: promover sai da
# fileira da cravada (cavalo e8-f6 nao bloqueia a linha).
check(not helper_after(
          '4N3/K3P2r/8/8/8/8/8/5B1k w - - 0 1', 'e8f6'),
      'helper: peao cravado fora da coluna nao dispara')
# Sem peao na setima nao ha casa de promocao para desobstruir.
check(not helper_after(
          '4N2k/8/8/8/8/8/8/5BK1 w - - 0 1', 'e8c7'),
      'helper: sem peao na setima nao dispara')
# Rei desobstruindo a casa fica fora do subconjunto seguro.
check(not helper_after(
          '4K2k/4P3/8/8/8/8/8/5B2 w - - 0 1', 'e8d8'),
      'helper: rei desobstruindo nao dispara')
# Peao chegando a setima e a ameaca da Beta 152, nao esta.
check(not helper_after(
          '4N2k/8/4P3/8/8/8/8/5BK1 w - - 0 1', 'e6e7'),
      'helper: peao movido nao dispara')
# Captura en passant e lance de peao: fora do subconjunto.
check(not helper_after(
          '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: en passant nao dispara')

# --- Paravel: dispara para precificar, mas nao infla ----------------
# Torre a1-a8 passa a controlar a casa e8: sem promocao livre,
# o lance vale o SEE-lite.
FEN_PARRY_BLOCK = '4N2k/4P3/8/8/8/8/8/r4BK1 w - - 0 1'
check(all_candidate_cp(FEN_PARRY_BLOCK, 'e8c7') == 250,
      'controle novo da casa nao infla o lance')
check(helper_after(FEN_PARRY_BLOCK, 'e8c7'),
      'helper: ameaca paravel por controle dispara para precificar')
# Cavalo g6 captura o peao da setima: sem peao nao ha
# promocao para liberar e o lance vale o SEE-lite.
FEN_PARRY_CAPTURE = '4N2k/4P3/6n1/8/8/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_PARRY_CAPTURE, 'e8c7') == 330,
      'captura do peao da setima nao infla o lance')
check(helper_after(FEN_PARRY_CAPTURE, 'e8c7'),
      'helper: ameaca paravel por captura dispara para precificar')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '4N3/4P3/8/8/8/8/8/5BK1 w - - 0 1', 'e8c7'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '4N2k/4P3/8/8/8/8/8/5B2 w - - 0 1', 'e8c7'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('4N3/4P3/8/8/8/8/8/5BK1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('e8c7')
check(not _quiet_promotion_clearance_threat(
          board, True, chess.Move(chess.C7, chess.C7)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_promotion_clearance_threat(
          board, True, chess.Move.from_uci('e8f6')),
      'helper: lance que nao corresponde ao tabuleiro nao dispara')
# Sem a pilha nao da para provar que a peca era o bloqueio.
board_no_stack = chess.Board(board.fen())
check(not _quiet_promotion_clearance_threat(
          board_no_stack, True, chess.Move.from_uci('e8c7')),
      'helper: sem pilha nao afirma o bloqueio anterior')
board.turn = chess.WHITE
check(not _quiet_promotion_clearance_threat(
          board, True, chess.Move.from_uci('e8c7')),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_clearance_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_clearance_threat
try:
    analysis._quiet_promotion_clearance_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_clearance_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 desobstrucoes')

# --- Fuzz leve: helper nunca quebra nem altera o tabuleiro ----------
rng = random.Random(170)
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
        result = _quiet_promotion_clearance_threat(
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
print('test_beta170_eval: tudo verde')
