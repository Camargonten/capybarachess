"""Beta 174 (avaliacao/minerais): desobstrucao en passant na
defesa cruzada da promocao (limite documentado da Beta 173:
quem bloqueava a linha era o peao capturado en passant, que
sai sem passar pela origem nem pelo destino).

Antes: peao b5xc6 en passant tirava o peao c5 da diagonal do
bispo a3, que passava a atacar o cavalo d6, unico controlador
da casa de promocao e8 defendida pelo bispo h5 — mas o lance
valia 540 (material parado). Agora dispara e a precificacao
por respostas vale 860 (ficar ou bloquear perde o cavalo,
fugir promove). A outra orientacao idem: peao c5xb6 en
passant tira o peao b5 da diagonal do bispo a4, que passa a
defender e8, com o peao g5 ja atacando o controlador f6:
310 -> 530 (rei g7 defende o controlador na resposta e a
recaptura limita o ganho). Segundo controlador, outra perna
ausente ou de rei, controlador defendido demais, peao movido
pendurado, deslizante cravada fora da linha, peao da outra
perna cravado fora da linha, peao da setima cravado fora da
coluna, captura comum com perna preexistente, peao movido
ainda bloqueando a linha e peao movido fazendo a perna nao
disparam; ameaca paravel (bispo captura o peao da setima)
nao infla. Espelho das pretas idem. PRECISION_VERSION 39.
Livro sem linhas novas; minerais sem numeros/sem sacrificio.
DATABASE_PATH=/tmp/b174eval.db python3 tests/test_beta174_eval.py
"""
import os
import random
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
    PRECISION_VERSION, _heuristic_evaluation,
    _quiet_promotion_cross_en_passant_clearance_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 39')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_en_passant_clearance_threat(
        board, white, chess.Move.from_uci(uci))


def candidate_cp(fen, uci):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp']
    return None


# Deslizante desobstruida ataca o controlador; bispo defende a casa.
FEN = 'k7/4P3/3n4/1Pp4B/8/B7/8/6K1 w - c6 0 1'
check(helper(FEN, 'b5c6'), 'en passant desobstrui ataque ao controlador')
check(candidate_cp(FEN, 'b5c6') == 860,
      'lance precificado pela pior resposta (860, nao 540)')
# Deslizante desobstruida defende a casa; peao ataca o controlador.
FEN2 = '7k/4P3/5n2/1pP3P1/B7/8/8/6K1 w - b6 0 1'
check(helper(FEN2, 'c5b6'), 'en passant desobstrui defesa da casa')
check(candidate_cp(FEN2, 'c5b6') == 530,
      'outra orientacao precificada (530, nao 310)')
# Espelho das pretas.
check(helper(chess.Board(FEN).mirror().fen(), 'b4c3', white=False),
      'espelho das pretas')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'b4c3') == -860,
      'espelho vale -860')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'c4b3') == -530,
      'espelho da outra orientacao vale -530')
# Negativos: segundo controlador; outra perna ausente ou de rei.
check(not helper('k7/4P1n1/3n4/1Pp4B/8/B7/8/6K1 w - c6 0 1', 'b5c6'),
      'segundo controlador nao dispara')
check(not helper('k7/4P3/3n4/1Pp5/8/B7/8/6K1 w - c6 0 1', 'b5c6'),
      'sem a outra perna nao dispara')
check(not helper('7k/4P3/5n2/1pP5/B7/8/8/6K1 w - b6 0 1', 'c5b6'),
      'sem a outra perna (outra orientacao) nao dispara')
check(not helper('k4K2/4P3/3n4/1Pp5/8/B7/8/8 w - c6 0 1', 'b5c6'),
      'outra perna de rei segue fora')
check(not helper('7k/4P3/5nK1/1pP5/B7/8/8/8 w - b6 0 1', 'c5b6'),
      'outra perna de rei (outra orientacao) segue fora')
# Controlador defendido demais; peao movido pendurado sem defesa.
check(not helper('k7/4P3/3n4/1Pp1b2B/8/B7/8/6K1 w - c6 0 1', 'b5c6'),
      'controlador defendido demais nao dispara')
check(not helper('7k/4P1p1/5n2/1pP4N/B7/8/8/6K1 w - b6 0 1', 'c5b6'),
      'controlador defendido demais (outra orientacao) nao dispara')
check(not helper('k7/1p2P3/3n4/1Pp4B/8/B7/8/6K1 w - c6 0 1', 'b5c6'),
      'peao movido pendurado nao dispara')
check(not helper('7k/p3P3/5n2/1pP3P1/B7/8/8/6K1 w - b6 0 1', 'c5b6'),
      'peao movido pendurado (outra orientacao) nao dispara')
# Deslizante cravada fora da linha; peao da outra perna cravado
# fora da linha; peao da setima cravado fora da coluna.
check(not helper('rk6/4P3/3n4/1Pp4B/8/B7/8/K7 w - c6 0 1', 'b5c6'),
      'deslizante cravada nao faz a perna')
check(not helper('k4nr1/4P3/5n2/1pP3P1/B7/8/8/6K1 w - b6 0 1', 'c5b6'),
      'peao da outra perna cravado nao faz a perna')
check(not helper('k2b4/4P3/3n1K2/1Pp4B/8/B7/8/8 w - c6 0 1', 'b5c6'),
      'peao da setima cravado fora da coluna nao dispara')
# Captura comum com a perna preexistente (sem en passant);
# peao movido ainda bloqueando a linha da torre; peao movido
# fazendo a perna nao e desobstrucao.
check(not helper('k7/4P3/2pn4/1P5B/8/B7/8/6K1 w - - 0 1', 'b5c6'),
      'captura comum sem en passant nao dispara')
check(not helper('2r4k/4P3/8/1Pp4B/8/8/8/2R3K1 w - c6 0 1', 'b5c6'),
      'peao movido ainda bloqueando nao dispara')
check(not helper('7k/2n1P3/3P4/1pP5/B7/8/8/6K1 w - b6 0 1', 'c5b6'),
      'peao movido fazendo a perna nao e desobstrucao')
# Paravel: bispo captura o peao da setima na resposta (e
# recaptura em d6 se o controlador cair); o gatilho dispara,
# mas a precificacao nao infla: vale 110, sem o ganho do
# controlador nem da promocao que a ameaca prometia.
FEN3 = 'k4b2/4P3/3n4/1Pp4B/8/B7/8/6K1 w - c6 0 1'
check(helper(FEN3, 'b5c6'), 'paravel ainda dispara o gatilho')
check(candidate_cp(FEN3, 'b5c6') == 110,
      'ameaca paravel nao infla (110, sem o ganho do controlador)')
# Dado podre nao quebra nem afirma ameaca.
board = chess.Board(FEN)
check(not _quiet_promotion_cross_en_passant_clearance_threat(
    board, True, chess.Move.from_uci('b5c6')),
    'sem candidato empilhado nao dispara')
check(not _quiet_promotion_cross_en_passant_clearance_threat(
    board, True, None),
    'move None nao dispara')
board.push_uci('b5c6')
check(not _quiet_promotion_cross_en_passant_clearance_threat(
    board, True, chess.Move.from_uci('b5c6'), was_en_passant=False),
    'cadeia dizendo que nao foi en passant nao dispara')
# Fuzz: heuristica nao altera o tabuleiro nem quebra.
random.seed(174)
for _ in range(40):
    board = chess.Board()
    for _ply in range(random.randrange(0, 60)):
        moves = list(board.legal_moves)
        if not moves:
            break
        board.push(random.choice(moves))
    fen_before = board.fen()
    _heuristic_evaluation(board)
    check(board.fen() == fen_before, 'fuzz: tabuleiro intacto')
    if errors:
        break

print('FALHAS:', errors if errors else 'nenhuma')
sys.exit(1 if errors else 0)
