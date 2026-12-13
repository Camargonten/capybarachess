"""Beta 169 (frente avaliacao/minerais): interferencia na casa
de promocao precificada por respostas na heuristica sem motor.

Escolha: lacuna entre a interferencia da Beta 159 (atras da
interposta ha uma peca defendida sem fuga) e as Betas
173/167/168 (capturar a isca defendida pelo controlador,
atacar o controlador defendendo a casa, remover o
controlador). Aqui a peca movida pousa entre a unica
deslizante que controlava sozinha a casa de promocao de um
peao ja na setima e a propria casa vazia, defendida e nao
mais valiosa que a deslizante: capturar a interposta perde a
deslizante na recaptura (que pode ser a promocao capturando)
e nao capturar libera a promocao.

Reproduzido antes: cavalo b7-d8 se interpunha entre a torre
a8, unica controladora da casa e8 do peao e7, e a casa,
defendido pelo proprio peao, mas valia 250 (material parado)
e empatava com lance quieto. Agora a interferencia e
precificada pela pior resposta legal, com teto proprio de 2:
o lance vale 1050, no topo. Com segundo controlador, casa ja
livre antes, interposta sem defesa ou mais valiosa que a
deslizante o gatilho nem dispara; e quando o adversario
captura o peao da setima, o gatilho dispara para precificar
mas o lance segue valendo o SEE-lite: ameaca paravel nao
infla.
DATABASE_PATH=/tmp/b169eval.db python3 tests/test_beta169_eval.py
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
    _position_features, _quiet_promotion_interference_threat,
    classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 34 da interferencia na casa de promocao')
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
    return _quiet_promotion_interference_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Interpor corta o controle e libera a promocao ------------------
# Cavalo b7-d8 pousa entre a torre a8, unica controladora da
# casa e8 do peao e7, e a casa; o peao defende o cavalo, entao
# capturar o cavalo perde a torre para exd8=D e nao capturar
# libera e8=D. O bispo f1 fecha o contra-xeque da torre na
# primeira fileira.
FEN_MAIN = 'r6k/1N2P3/8/8/8/8/8/5BK1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'b7d8') == 1050 and ev['cp'] == 1050
      and ev['mate'] is None
      and ev['candidates'][0]['uci'] == 'b7d8',
      'interferencia na promocao sobe ao topo acima do material')
check(helper_after(FEN_MAIN, 'b7d8'),
      'helper: interferencia na promocao dispara')
ctx = context_of(board, 'b7d8')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'interferencia na promocao nao sai como lance neutro')
# Cavalo b7-c5 ignora a linha da torre e nao libera a promocao.
ctx = context_of(board, 'b7c5')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a linha do controlador mostra a perda')
# Espelho das pretas: cavalo b2-d1 se interpoe entre a torre
# a1, unica controladora da casa e1 do peao e2, e a casa.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'b2d1') == -1050 and ev['cp'] == -1050
      and ev['mate'] is None,
      'espelho pretas: cavalo corta o controle da promocao')

# --- Controles: estrutura incompleta nao infla ----------------------
# Bispo a4 e segundo controlador da casa e8: cortar a linha
# da torre nao libera a promocao e o gatilho nem dispara.
FEN_SECOND = 'r6k/1N2P3/8/8/b7/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_SECOND, 'b7d8') == -80,
      'segundo controlador da casa nao infla o lance')
check(not helper_after(FEN_SECOND, 'b7d8'),
      'helper: segundo controlador nao dispara')
# Cavalo c8 ja bloqueava a torre antes: a casa ja estava
# livre e o lance nao criou ameaca nenhuma.
FEN_ALREADY = 'r1n4k/1N2P3/8/8/8/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_ALREADY, 'b7d8') == -170,
      'casa ja livre antes nao infla o lance')
check(not helper_after(FEN_ALREADY, 'b7d8'),
      'helper: casa ja livre nao dispara')
# Cavalo b4-c6 se interpoe entre o bispo a4 e a casa e8, mas
# sem defesa: o bispo captura e volta a controlar a casa.
FEN_UNDEFENDED = '7k/4P3/8/8/bN6/8/8/6K1 w - - 0 1'
check(all_candidate_cp(FEN_UNDEFENDED, 'b4c6') == -230,
      'interposta sem defesa nao infla o lance')
check(not helper_after(FEN_UNDEFENDED, 'b4c6'),
      'helper: interposta sem defesa nao dispara')
# Dama c7-d8 se interpoe defendida pelo peao, mas vale mais
# que a torre: capturar a interposta sai no lucro mesmo
# recapturada, fora do subconjunto seguro.
check(not helper_after(
          'r6k/2Q1P3/8/8/8/8/8/5BK1 w - - 0 1', 'c7d8'),
      'helper: interposta mais valiosa que a deslizante nao dispara')
# Peao e7 cravado pela torre h7 no rei a7: promover sai da
# fileira da cravada, cortar o controle nao libera nada.
check(not helper_after(
          '8/K3P2r/8/4N3/b7/8/8/2R4k w - - 0 1', 'e5c6'),
      'helper: peao cravado fora da coluna nao dispara')
# Sem peao na setima nao ha casa de promocao para liberar.
check(not helper_after(
          'r6k/1N6/8/8/8/8/8/5BK1 w - - 0 1', 'b7d8'),
      'helper: sem peao na setima nao dispara')
# Casa de promocao ocupada pelo bispo e8: promocao so por
# captura segue sem preco.
board = chess.Board('r3b2k/1N2P3/8/8/8/8/8/5BK1 b - - 0 1')
check(not _quiet_promotion_interference_threat(
          board, True, chess.Move.from_uci('b7d8')),
      'helper: casa de promocao ocupada nao dispara')
# Peao chegando a setima e a ameaca da Beta 152, nao esta.
check(not helper_after(
          'r6k/1N6/4P3/8/8/8/8/5BK1 w - - 0 1', 'e6e7'),
      'helper: peao movido nao dispara')
# Captura en passant e lance de peao: fora do subconjunto.
check(not helper_after(
          '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: en passant nao dispara')

# --- Paravel: dispara para precificar, mas nao infla ----------------
# Cavalo g6 captura o peao da setima: sem peao nao ha promocao
# para liberar e o lance vale o SEE-lite.
FEN_PARRY = 'r6k/1N2P3/6n1/8/8/8/8/5BK1 w - - 0 1'
check(all_candidate_cp(FEN_PARRY, 'b7d8') == -170,
      'captura do peao da setima nao infla o lance')
check(helper_after(FEN_PARRY, 'b7d8'),
      'helper: ameaca paravel dispara para precificar')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          'r7/1N2P3/8/8/8/8/8/5BK1 w - - 0 1', 'b7d8'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          'r6k/1N2P3/8/8/8/8/8/5B2 w - - 0 1', 'b7d8'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('r7/1N2P3/8/8/8/8/8/5BK1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('b7d8')
check(not _quiet_promotion_interference_threat(
          board, True, chess.Move(chess.D8, chess.D8)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_promotion_interference_threat(
          board, True, chess.Move.from_uci('b7c5')),
      'helper: lance que nao corresponde ao tabuleiro nao dispara')
# Sem a pilha nao da para provar que a casa era controlada.
board_no_stack = chess.Board(board.fen())
check(not _quiet_promotion_interference_threat(
          board_no_stack, True, chess.Move.from_uci('b7d8')),
      'helper: sem pilha nao afirma o controle anterior')
board.turn = chess.WHITE
check(not _quiet_promotion_interference_threat(
          board, True, chess.Move.from_uci('b7d8')),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_interference_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_interference_threat
try:
    analysis._quiet_promotion_interference_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_interference_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 interferencias')

# --- Fuzz leve: helper nunca quebra nem altera o tabuleiro ----------
rng = random.Random(169)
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
        result = _quiet_promotion_interference_threat(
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
print('test_beta169_eval: tudo verde')
