"""Beta 173 (avaliacao/minerais): desobstrucao na defesa cruzada
da promocao (limite documentado da Beta 171: perna nova criada
por desobstrucao de terceira peca).

Antes: cavalo c4-b6 saia da coluna da torre, que passava a
atacar o cavalo c7, unico controlador da casa de promocao e8
defendida pelo bispo h5 — mas a peca movida nao fazia perna
nenhuma e o lance valia 930 (material parado). Agora dispara e
a precificacao por respostas vale 1250 (ficar ou bloquear perde
o cavalo, fugir promove). A outra orientacao idem: cavalo
f7-h8 sai da diagonal do bispo, que passa a defender e8, com o
peao b6 ja atacando o controlador: 530 -> 850. Segundo
controlador, outra perna ausente ou de rei, controlador
defendido demais, peca movida pendurada, deslizante cravada
fora da linha, peao cravado fora da coluna, perna preexistente
e peca movida ainda bloqueando nao disparam; ameaca paravel
(torre captura o peao da setima) nao infla. Espelho das pretas
idem. PRECISION_VERSION 38. Livro sem linhas novas; minerais
sem numeros/sem sacrificio.
DATABASE_PATH=/tmp/b173eval.db python3 tests/test_beta174_eval.py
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
    _quiet_promotion_cross_clearance_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 38')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_clearance_threat(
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
FEN = '8/2n1P3/8/7B/2N5/8/k7/2R3K1 w - - 0 1'
check(helper(FEN, 'c4b6'), 'desobstrucao ataca o controlador')
check(candidate_cp(FEN, 'c4b6') == 1250,
      'lance precificado pela pior resposta (1250, nao 930)')
# Deslizante desobstruida defende a casa; peao ataca o controlador.
FEN2 = '8/2n1PN2/1P6/7B/8/8/8/k5K1 w - - 0 1'
check(helper(FEN2, 'f7h8'), 'desobstrucao defende a casa')
check(candidate_cp(FEN2, 'f7h8') == 850,
      'outra orientacao precificada (850, nao 530)')
# Peao na outra perna defendendo a casa tambem entra (Beta 172).
check(helper('8/2n1PP2/8/8/2N5/8/k7/2R3K1 w - - 0 1', 'c4b6'),
      'peao na outra perna defende a casa')
# Espelho das pretas.
check(helper(chess.Board(FEN).mirror().fen(), 'c5d7', white=False),
      'espelho das pretas')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'c5d7') == -1250,
      'espelho vale -1250')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'f2g4') == -850,
      'espelho da outra orientacao vale -850')
# Negativos: segundo controlador; outra perna ausente ou de rei.
check(not helper('8/2nbP3/8/7B/2N5/8/k7/2R3K1 w - - 0 1', 'c4b6'),
      'segundo controlador nao dispara')
check(not helper('8/2n1P3/8/8/2N5/8/k7/2R3K1 w - - 0 1', 'c4b6'),
      'sem a outra perna nao dispara')
check(not helper('8/2n1P3/5K2/8/2N5/8/k7/2R5 w - - 0 1', 'c4b6'),
      'outra perna de rei segue fora')
# Controlador defendido demais; peca movida pendurada sem defesa.
check(not helper('1p6/2n1P3/8/7B/2N5/8/k7/2R3K1 w - - 0 1', 'c4b6'),
      'controlador defendido demais nao dispara')
check(not helper('8/p1n1P3/8/7B/2N5/8/k7/2R3K1 w - - 0 1', 'c4b6'),
      'peca movida pendurada nao dispara')
# Deslizante cravada fora da linha; peao cravado fora da coluna.
check(not helper('8/2n1PN1K/1P6/7B/8/8/8/k6r w - - 0 1', 'f7h8'),
      'deslizante cravada nao faz a perna')
check(not helper('8/r1n1P2K/8/7B/2N5/8/k7/2R5 w - - 0 1', 'c4b6'),
      'peao cravado fora da coluna nao dispara')
# Perna preexistente (sem desobstrucao); movida ainda bloqueando;
# movida fazendo a perna e a Beta 171, nao esta.
check(not helper('8/2n1P3/8/7B/8/8/k6N/2R3K1 w - - 0 1', 'h2f3'),
      'perna preexistente sem desobstrucao nao dispara')
check(not helper('8/2n1P3/8/7B/2P5/8/k7/2R3K1 w - - 0 1', 'c4c5'),
      'peca movida ainda bloqueando nao dispara')
check(not helper(FEN, 'c4d6'),
      'peca movida fazendo a perna nao e desobstrucao')
# Paravel: torre captura o peao da setima (ou o bispo da outra
# perna) na resposta; o gatilho dispara, mas a precificacao nao
# infla: pior resposta captura o peao e vale 330, sem o
# ganho do controlador que a ameaca prometia.
FEN3 = '8/2n1P2r/8/7B/2N5/8/k7/2R3K1 w - - 0 1'
check(helper(FEN3, 'c4b6'), 'paravel ainda dispara o gatilho')
check(candidate_cp(FEN3, 'c4b6') == 330,
      'ameaca paravel nao infla (330, sem o ganho do controlador)')
# Dado podre nao quebra nem afirma ameaca.
board = chess.Board(FEN)
check(not _quiet_promotion_cross_clearance_threat(
    board, True, chess.Move.from_uci('c4b6')),
    'sem candidato empilhado nao dispara')
check(not _quiet_promotion_cross_clearance_threat(board, True, None),
      'move None nao dispara')
# Fuzz: heuristica nao altera o tabuleiro nem quebra.
random.seed(173)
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
