"""Beta 166 (frente avaliacao/minerais): desobstrucao en passant
precificada por respostas na heuristica sem motor.

Escolha: limite documentado da desobstrucao da Beta 163 e da
desobstrucao com defesa cruzada da Beta 164 — nelas a peca
movida sai da frente da deslizante pela casa de origem, mas na
captura en passant quem bloqueava a linha era o peao capturado,
que sai do tabuleiro sem passar pela origem nem pelo destino.
Aqui a deslizante alinhada com a casa do peao capturado passa a
atacar o alvo atras dela e outra peca ataca um segundo alvo
(com ganho, um deles peao) ou o segundo alvo so e defendido
pelo alvo da deslizante (defesa cruzada).

Reproduzido antes: peao e5xd6 en passant tirava o peao d5 da
diagonal do bispo a2, que passava a atacar a torre e6, com o
cavalo e7 atacando o peao c6, mas o lance valia so o peao
capturado no SEE-lite (570) — salvar a torre perdia o peao c6
e recapturar o peao d6 perdia a torre para o cavalo f5. Agora
a desobstrucao e precificada pela pior resposta legal, com
teto proprio de 2: o lance vale 670, no topo. Na variante de
defesa cruzada (segundo alvo peao f6 so defendido pela torre)
o lance sai de 150 para 250. Com segundo defensor do segundo
alvo (peao b7 defendendo c6) ou alvo da deslizante defendido
demais para a dama capturar com ganho, o gatilho nem dispara;
e quando a torre foge defendendo o segundo alvo e ainda
contra-captura o bispo, o gatilho dispara para precificar mas
o lance segue valendo o SEE-lite: ameaca paravel nao infla.
DATABASE_PATH=/tmp/b166eval.db python3 tests/test_beta166_eval.py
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
    _position_features, _quiet_en_passant_clearance_threat,
    classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 31 da desobstrucao en passant')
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
    return _quiet_en_passant_clearance_threat(
        board, mover_is_white, chess.Move.from_uci(uci), **kwargs)


# --- Desobstrucao en passant ganha o segundo alvo --------------------
# Peao e5xd6 tira o peao d5 da diagonal do bispo a2, que passa a
# atacar a torre e6; o cavalo e7 ataca o peao c6 e o cavalo f5
# defende o peao d6. Salvar a torre perde o peao c6, recapturar
# o peao d6 perde a torre.
FEN_MAIN = '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'e5d6') == 670 and ev['cp'] == 670
      and ev['mate'] is None,
      'en passant da desobstrucao sobe ao topo acima do peao capturado')
check(helper_after(FEN_MAIN, 'e5d6'),
      'helper: desobstrucao en passant dispara')
ctx = context_of(board, 'e5d6')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'desobstrucao en passant nao sai como lance neutro')
# Bispo a2-b3 ignora a desobstrucao e nao ganha o segundo alvo.
ctx = context_of(board, 'a2b3')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar a desobstrucao mostra a perda')
# Espelho das pretas: peao e4xd3 tira o peao d4 da diagonal do
# bispo a7, que passa a atacar a torre e3, com cavalo atacando c3.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'e4d3') == -670 and ev['cp'] == -670
      and ev['mate'] is None,
      'espelho pretas: en passant desobstrui o bispo')
# Defesa cruzada pela casa capturada: o segundo alvo e o peao f6,
# atacado pelo cavalo e4 e so defendido pela torre e6 que o bispo
# passou a atacar; fugir com a torre indefende o peao.
FEN_CROSS = '7k/8/2p1rp2/3pP3/4N3/5P2/B7/6K1 w - d6 0 1'
check(helper_after(FEN_CROSS, 'e5d6'),
      'helper: defesa cruzada en passant dispara')
check(all_candidate_cp(FEN_CROSS, 'e5d6') == 250,
      'defesa cruzada en passant vale o segundo alvo')

# --- Controles: segundo defensor/defesa demais nao inflam ----------
# Peao b7 e segundo defensor do peao c6: salvar a torre nao
# indefende o segundo alvo e o gatilho nem dispara.
FEN_SECOND = '7k/1p2N3/2p1r3/3pPN2/8/8/B7/6K1 w - d6 0 1'
check(all_candidate_cp(FEN_SECOND, 'e5d6') == 370,
      'segundo defensor do segundo alvo nao infla o lance')
check(not helper_after(FEN_SECOND, 'e5d6'),
      'helper: segundo defensor nao dispara')
# Dama a2 capturando a torre defendida pelo peao f7 nao ganha um
# peao: fora do subconjunto seguro.
FEN_QUEEN = '7k/4Np2/2p1r3/3pPN2/8/8/Q7/6K1 w - d6 0 1'
check(all_candidate_cp(FEN_QUEEN, 'e5d6') == 940,
      'alvo defendido demais nao infla o lance')
check(not helper_after(FEN_QUEEN, 'e5d6'),
      'helper: alvo defendido demais nao dispara')
# Torre que foge defendendo o peao g5 (torre g6) e ainda
# contra-captura o bispo a2 (torre e2): o gatilho dispara para
# precificar, mas o lance vale so o peao capturado.
FEN_FLEE = '7k/8/2p1r3/3pP1p1/4N3/5P2/B7/6K1 w - d6 0 1'
check(all_candidate_cp(FEN_FLEE, 'e5d6') == 150,
      'torre que foge defendendo nao infla o lance')
check(helper_after(FEN_FLEE, 'e5d6'),
      'helper: ameaca paravel dispara para precificar')

# --- Estrutura incompleta nao dispara -------------------------------
# Sem cavalo e7 ninguem ataca o peao c6: desobstrucao simples a
# torre apenas foge e nada se ganha.
check(not helper_after(
          '7k/8/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: sem segunda perna nao dispara')
# Captura comum do cavalo d6: o peao d5 continua bloqueando a
# diagonal do bispo e nenhum peao saiu da linha.
check(not helper_after(
          '7k/4N3/K1pnr3/3pPN2/8/8/B7/1P6 w - - 0 1', 'e5d6'),
      'helper: captura comum nao dispara')
# Bispo a2 cravado pela torre a8 no rei a1: capturar a torre e6
# sai da linha da cravada e nao e lance legal do bispo.
check(not helper_after(
          'r6k/4N3/2p1r3/3pPN2/8/8/B7/KP6 w - d6 0 1', 'e5d6'),
      'helper: deslizante cravada nao dispara')
# Cavalo e7 cravado pela torre a7 no rei h7: capturar o peao c6
# sai da linha da cravada.
check(not helper_after(
          'k7/r3N2K/2p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: segundo atacante cravado nao dispara')
# Peao movido pendurado sem defesa: sem o cavalo f5 a torre
# recaptura o peao d6 defendendo o peao c6 e nada se ganha.
check(not helper_after(
          '7k/4N3/K1p1r3/3pP3/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: peao pendurado nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '8/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '7k/4N3/2p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('e5d6')
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move(chess.D6, chess.D6),
          was_en_passant=True),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5e6'),
          was_en_passant=True),
      'helper: peao reto nao e en passant')
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6q'),
          was_en_passant=True),
      'helper: promocao nao e en passant')
board.turn = chess.WHITE
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6'),
          was_en_passant=True),
      'helper: vez errada nao dispara')
check(not _quiet_en_passant_clearance_threat(board, True, None),
      'helper: lance ausente nao dispara')
# Casa do peao capturado ocupada de novo e dado podre: a linha
# da deslizante continua bloqueada.
board = chess.Board(FEN_MAIN)
board.push_uci('e5d6')
board.set_piece_at(chess.D5, chess.Piece(chess.PAWN, chess.BLACK))
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6'),
          was_en_passant=True),
      'helper: casa capturada ocupada nao dispara')
# Sem pilha e sem a cadeia informar, nao da para afirmar que um
# peao saiu da casa capturada; com was_en_passant=False idem.
board = chess.Board(FEN_MAIN)
board.push_uci('e5d6')
board.clear_stack()
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6')),
      'helper: sem pilha nem was_en_passant nao dispara')
check(not _quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6'),
          was_en_passant=False),
      'helper: was_en_passant falso nao dispara')
check(_quiet_en_passant_clearance_threat(
          board, True, chess.Move.from_uci('e5d6'),
          was_en_passant=True),
      'helper: cadeia informando en passant dispara sem pilha')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_en_passant_clearance_threat
try:
    analysis._quiet_en_passant_clearance_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_en_passant_clearance_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 desobstrucoes en passant')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta166_eval: tudo verde')
