"""Beta 168 (frente avaliacao/minerais): remocao do controlador
unico da casa de promocao precificada por respostas na
heuristica sem motor.

Escolha: limite entre a sobrecarga da Beta 173 (a isca e outra
peca defendida so pelo controlador) e o ataque ao controlador
da Beta 167 (a peca movida ataca sem capturar e defende a
casa). Aqui a peca movida captura o proprio controlador unico
da casa de promocao de um peao ja na setima: recapturar sem
passar a controlar a casa libera a promocao.

Reproduzido antes: torre a6xd6 capturava o cavalo d6, unico
controlador da casa e8 do peao e7, mas valia 0 no SEE-lite
(peao c7 recaptura a torre) e ficava atras do lance quieto
(180) — a recaptura liberava e8=D. Agora a remocao e
precificada pela pior resposta legal, com teto proprio de 2:
o lance vale 800, no topo. Com segundo controlador da casa ou
controlador descoberto depois da captura o gatilho nem
dispara; e quando a recaptura pousa controlando a casa de
novo, o gatilho dispara para precificar mas o lance segue
valendo o SEE-lite: ameaca paravel nao infla.
DATABASE_PATH=/tmp/b168eval.db python3 tests/test_beta168_eval.py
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
    _position_features, _quiet_promotion_controller_removal_threat,
    classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 33 da remocao do controlador da promocao')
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
    return _quiet_promotion_controller_removal_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Remover o controlador libera a promocao -----------------------
# Torre a6xd6 captura o cavalo, unico controlador da casa e8
# do peao e7. Peao c7 recaptura a torre sem controlar e8 e o
# peao promove; nao recapturar mantem a torre e tambem promove.
FEN_MAIN = '8/2p1P3/R2n4/8/8/8/7k/2K5 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(candidate_cp(ev, 'a6d6') == 800 and ev['cp'] == 800
      and ev['mate'] is None
      and ev['candidates'][0]['uci'] == 'a6d6',
      'remocao do controlador sobe ao topo acima do material parado')
check(helper_after(FEN_MAIN, 'a6d6'),
      'helper: remocao do controlador dispara')
ctx = context_of(board, 'a6d6')
check(ctx.loss == 0 and ctx.rank == 1
      and classify_move(ctx) in ('bom', 'melhor', 'excelente',
                                 'brilhante', 'super_brilhante'),
      'remocao do controlador nao sai como lance neutro')
# Torre a6-a1 ignora o controlador e nao libera a promocao.
ctx = context_of(board, 'a6a1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o controlador mostra a perda')
# Espelho das pretas: torre a3xd3 captura o cavalo d3, unico
# controlador da casa e1 do peao e2.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(candidate_cp(ev, 'a3d3') == -800 and ev['cp'] == -800
      and ev['mate'] is None,
      'espelho pretas: torre remove o controlador da promocao')

# --- Controles: segundo controlador nao infla ----------------------
# Bispo a4 e segundo controlador da casa e8: capturar o cavalo
# nao libera a promocao e o gatilho nem dispara.
FEN_SECOND = '8/2p1P3/R2n4/8/b7/8/7k/2K5 w - - 0 1'
check(all_candidate_cp(FEN_SECOND, 'a6d6') == -330,
      'segundo controlador da casa nao infla o lance')
check(not helper_after(FEN_SECOND, 'a6d6'),
      'helper: segundo controlador nao dispara')
# Cavalo g8xf6 remove o controlador, mas a origem vagada abre a
# oitava fileira da dama h8, que passa a controlar e8: nada
# liberou e o gatilho nem dispara.
FEN_DISCOVERED = '4P1Nq/8/5n2/8/8/8/7k/2K5 w - - 0 1'
check(all_candidate_cp(FEN_DISCOVERED, 'g8f6') == -800,
      'controlador descoberto depois da captura nao infla')
check(not helper_after(FEN_DISCOVERED, 'g8f6'),
      'helper: controlador descoberto nao dispara')

# --- Paravel: dispara para precificar, mas nao infla ---------------
# Cavalo e4 recaptura a torre em d6 pousando de novo como
# controlador da casa e8: a promocao segue recapturada e o
# lance vale o SEE-lite.
FEN_PARRY = '8/4P3/R2n4/8/4n3/8/7k/2K5 w - - 0 1'
check(all_candidate_cp(FEN_PARRY, 'a6d6') == -220,
      'recaptura que volta a controlar a casa nao infla')
check(helper_after(FEN_PARRY, 'a6d6'),
      'helper: ameaca paravel dispara para precificar')
# Dama h5 recaptura o cavalo em f7 controlando e8: idem.
FEN_PARRY_QUEEN = '8/4Pb2/8/6Nq/8/8/7k/2K5 w - - 0 1'
check(all_candidate_cp(FEN_PARRY_QUEEN, 'g5f7') == -800,
      'recaptura da dama controlando a casa nao infla')
check(helper_after(FEN_PARRY_QUEEN, 'g5f7'),
      'helper: ameaca paravel da dama dispara para precificar')

# --- Estrutura incompleta nao dispara -------------------------------
# Sem peao na setima nao ha casa de promocao para liberar.
check(not helper_after(
          '8/2p5/R2n4/8/8/8/7k/2K5 w - - 0 1', 'a6d6'),
      'helper: sem peao na setima nao dispara')
# Casa de promocao ocupada pelo bispo e8: promocao so por
# captura segue sem preco.
board = chess.Board('4b3/2p1P3/R2R4/8/8/8/7k/2K5 b - - 0 1')
check(not _quiet_promotion_controller_removal_threat(
          board, True, chess.Move.from_uci('a6d6')),
      'helper: casa de promocao ocupada nao dispara')
# Capturar peca que nao controla a casa nao libera nada: torre
# a6xc6 captura peao, cavalo d6 segue controlando e8.
check(not helper_after(
          '8/4P3/R1pn4/8/8/8/7k/2K5 w - - 0 1', 'a6c6'),
      'helper: captura de quem nao controla nao dispara')
# Lance quieto atacando o controlador e a Beta 167, nao esta.
check(not helper_after(
          '7R/2p1P3/3n4/8/8/8/7k/2K5 w - - 0 1', 'h8d8'),
      'helper: ataque quieto ao controlador nao dispara')
# Peao e7 cravado pelo bispo h4 no rei d8: promover sai da
# diagonal da cravada, remover o controlador nao libera nada.
check(not helper_after(
          '3K4/4P3/R2n4/8/7b/8/7k/8 w - - 0 1', 'a6d6'),
      'helper: peao cravado fora da coluna nao dispara')
# Peao chegando a setima e a ameaca da Beta 152, nao esta.
check(not helper_after(
          '8/8/R2n1P2/8/8/8/7k/2K5 w - - 0 1', 'f6f7'),
      'helper: peao movido nao dispara')
# Captura en passant e lance de peao: fora do subconjunto.
check(not helper_after(
          '7k/4N3/K1p1r3/3pPN2/8/8/B7/1P6 w - d6 0 1', 'e5d6'),
      'helper: en passant nao dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '8/2p1P3/R2n4/8/8/8/8/2K5 w - - 0 1', 'a6d6'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '8/2p1P3/R2n4/8/8/8/7k/8 w - - 0 1', 'a6d6'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/2p1P3/R2n4/8/8/8/8/2K5 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('a6d6')
check(not _quiet_promotion_controller_removal_threat(
          board, True, chess.Move(chess.D6, chess.D6)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_promotion_controller_removal_threat(
          board, True, chess.Move.from_uci('a6a1')),
      'helper: lance que nao corresponde ao tabuleiro nao dispara')
# Sem a pilha nao da para provar quem foi capturado.
board_no_stack = chess.Board(board.fen())
check(not _quiet_promotion_controller_removal_threat(
          board_no_stack, True, chess.Move.from_uci('a6d6'),
          was_capture=True),
      'helper: sem pilha nao afirma a captura')
board.turn = chess.WHITE
check(not _quiet_promotion_controller_removal_threat(
          board, True, chess.Move.from_uci('a6d6')),
      'helper: vez errada nao dispara')
check(not _quiet_promotion_controller_removal_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_promotion_controller_removal_threat
try:
    analysis._quiet_promotion_controller_removal_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_controller_removal_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 remocoes de controlador')

# --- Fuzz leve: helper nunca quebra nem altera o tabuleiro ----------
rng = random.Random(168)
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
        result = _quiet_promotion_controller_removal_threat(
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
print('test_beta168_eval: tudo verde')
