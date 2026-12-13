"""Beta 167 (frente avaliacao/minerais): ataque ao controlador
unico da casa de promocao precificado por respostas na
heuristica sem motor.

Escolha: limites documentados da sobrecarga da Beta 173 (isca
quieta sem captura nao ganhava nada, porque o controlador
bloqueava a casa de promocao sem custo) e da ameaca de
promocao da Beta 152 (peao ja na setima com lance de apoio
seguia sem preco). Aqui a peca movida ataca o controlador
unico da casa de promocao e defende a casa: ficar perde o
controlador, bloquear perde o controlador para quem defende a
casa e fugir libera a promocao.

Reproduzido antes: torre h8-d8 atacava o cavalo d6, unico
controlador da casa e8 do peao e7, defendendo e8, mas valia o
material parado (280) e ficava atras da promocao imediata
(500) — salvar o cavalo bloqueando e8 perdia o cavalo para a
torre e fugir promovia o peao. Agora o ataque e precificado
pela pior resposta legal, com teto proprio de 2: o lance vale
600, no topo. Com segundo controlador da casa, controlador
defendido demais ou peca movida pendurada, o gatilho nem
dispara; e quando o controlador bispo recua pela diagonal
seguindo controlando a casa, ou a peca movida defendida e
capturada, o gatilho dispara para precificar mas o lance
segue valendo o SEE-lite: ameaca paravel nao infla.
DATABASE_PATH=/tmp/b167eval.db python3 tests/test_beta167_eval.py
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
    _position_features, _quiet_promotion_controller_attack_threat,
    classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 32 do ataque ao controlador da promocao')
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


def helper_after(fen, uci, mover_is_white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_controller_attack_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Ataque ao controlador ganha o cavalo ou promove ---------------
# Torre h8-d8 ataca o cavalo d6, unico controlador da casa e8
# do peao e7, e defende e8. Ficar perde o cavalo, bloquear em
# e8 perde o cavalo para a torre e fugir libera a promocao.
FEN_MAIN = '7R/4P3/3n4/8/8/8/k7/2K5 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'h8d8') == 600 and ev['cp'] == 600
      and ev['mate'] is None
      and ev['candidates'][0]['uci'] == 'h8d8',
      'ataque ao controlador sobe ao topo acima do material parado')
check(helper_after(FEN_MAIN, 'h8d8'),
      'helper: ataque ao controlador dispara')
ctx = context_of(board, 'h8d8')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'ataque ao controlador nao sai como lance neutro')
# Torre h8-h7 ignora o controlador e nao ganha o cavalo.
ctx = context_of(board, 'h8h7')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o controlador mostra a perda')
# Espelho das pretas: torre h1-d1 ataca o cavalo d3, unico
# controlador da casa e1 do peao e2, defendendo e1.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'h1d1') == -600 and ev['cp'] == -600
      and ev['mate'] is None,
      'espelho pretas: torre ataca o controlador da promocao')

# --- Controles: segundo controlador/defesa nao inflam --------------
# Bispo a4 e segundo controlador da casa e8: capturar o cavalo
# nao libera a promocao e o gatilho nem dispara.
FEN_SECOND = '7R/4P3/3n4/8/b7/8/k7/2K5 w - - 0 1'
check(all_candidate_cp(FEN_SECOND, 'h8d8') == -50,
      'segundo controlador da casa nao infla o lance')
check(not helper_after(FEN_SECOND, 'h8d8'),
      'helper: segundo controlador nao dispara')
# Peao c7 defende o cavalo controlador: captura-lo com a torre
# nao ganha um peao e o controlador simplesmente fica.
FEN_DEFENDED = '7R/2p1P3/3n4/8/8/8/k7/2K5 w - - 0 1'
check(all_candidate_cp(FEN_DEFENDED, 'h8d8') == 180,
      'controlador defendido demais nao infla o lance')
check(not helper_after(FEN_DEFENDED, 'h8d8'),
      'helper: controlador defendido nao dispara')
# Dama a7-d7 ataca o cavalo e defende e8, mas esta pendurada
# para o peao c8 sem defesa: cai na resposta e o dilema some.
FEN_HANGING = '2p5/Q3P3/3n4/8/8/8/8/K6k w - - 0 1'
check(all_candidate_cp(FEN_HANGING, 'a7d7') == -320,
      'peca movida pendurada nao infla o lance')
check(not helper_after(FEN_HANGING, 'a7d7'),
      'helper: peca movida pendurada nao dispara')

# --- Paravel: dispara para precificar, mas nao infla ---------------
# Bispo controlador recua pela diagonal (c6/b5/a4) seguindo
# controlando e8: o cavalo f6 nao ganha nada.
FEN_RETREAT = 'k7/3bP3/8/8/6N1/8/8/K7 w - - 0 1'
check(all_candidate_cp(FEN_RETREAT, 'g4f6') == 90,
      'controlador que recua controlando a casa nao infla')
check(helper_after(FEN_RETREAT, 'g4f6'),
      'helper: ameaca paravel do bispo dispara para precificar')
# Dama d7 defendida pelo bispo b5 e capturada pelo peao c8:
# a recaptura do bispo vale so o peao, como no SEE-lite.
FEN_PARRY = '2p5/Q3P3/3n4/1B6/8/8/8/K6k w - - 0 1'
check(all_candidate_cp(FEN_PARRY, 'a7d7') == 110,
      'captura da peca movida defendida nao infla o lance')
check(helper_after(FEN_PARRY, 'a7d7'),
      'helper: ameaca paravel da dama dispara para precificar')

# --- Estrutura incompleta nao dispara -------------------------------
# Sem peao na setima nao ha casa de promocao para disputar.
check(not helper_after(
          '7R/8/3n4/8/8/8/k7/2K5 w - - 0 1', 'h8d8'),
      'helper: sem peao na setima nao dispara')
# Casa de promocao ocupada pelo bispo e8: promocao so por
# captura segue sem preco.
board = chess.Board('3Rb3/4P3/3n4/8/8/8/k7/2K5 b - - 0 1')
check(not _quiet_promotion_controller_attack_threat(
          board, True, chess.Move.from_uci('h8d8')),
      'helper: casa de promocao ocupada nao dispara')
# Torre d1-d5 ataca o cavalo mas nao defende a casa e8:
# bloquear a casa nao custa o controlador.
check(not helper_after(
          '8/4P3/3n4/8/8/8/k7/2KR4 w - - 0 1', 'd1d5'),
      'helper: sem defender a casa nao dispara')
# Torre h8-f8 defende a casa e8 mas nao ataca o cavalo:
# o controlador simplesmente fica.
check(not helper_after(FEN_MAIN, 'h8f8'),
      'helper: sem atacar o controlador nao dispara')
# Dama e6 cravada pelo bispo b3 no rei g8: capturar o cavalo
# d6 ou defender e8 sai da linha da cravada.
board = chess.Board('6K1/4P3/3nQ3/8/8/1b6/8/k7 b - - 0 1')
check(not _quiet_promotion_controller_attack_threat(
          board, True, chess.Move.from_uci('e1e6')),
      'helper: peca movida cravada nao dispara')
# Peao chegando a setima e a ameaca da Beta 152, nao esta.
check(not helper_after(
          '7R/8/3n1P2/8/8/8/k7/2K5 w - - 0 1', 'f6f7'),
      'helper: peao movido nao dispara')
# Captura en passant e lance de peao: fora do subconjunto.
check(not helper_after(
          '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: en passant nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '7R/4P3/3n4/8/8/8/8/2K5 w - - 0 1', 'h8d8'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '7R/4P3/3n4/8/8/8/k7/8 w - - 0 1', 'h8d8'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('7R/4P3/3n4/8/8/8/8/2K5 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('h8d8')
check(not _quiet_promotion_controller_attack_threat(
          board, True, chess.Move(chess.D8, chess.D8)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_promotion_controller_attack_threat(
          board, True, chess.Move.from_uci('h8h7')),
      'helper: lance que nao corresponde ao tabuleiro nao dispara')
board.turn = chess.WHITE
check(not _quiet_promotion_controller_attack_threat(
          board, True, chess.Move.from_uci('h8d8')),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_controller_attack_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_controller_attack_threat
try:
    analysis._quiet_promotion_controller_attack_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_controller_attack_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 ataques ao controlador')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta167_eval: tudo verde')
