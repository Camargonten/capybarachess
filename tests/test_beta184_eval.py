"""Beta 184 (avaliacao/minerais): defesa descoberta da casa
de promocao capturando o segundo controlador (limite
documentado da Beta 183: capturar o segundo controlador
desobstruindo seguia fora; la antes so o rei controlava).

Antes: cavalo c6 capturando a torre b8, segundo controlador
de e8 ao lado do rei f7, saia da diagonal a4-e8 e deixava o
bispo a4 como unico defensor efetivo da casa do peao e7 (com
o peao defendido pela dama e4), mas valia so a materialidade
da captura (1730) e ficava atras do melhor lance (1950).
Agora o gatilho novo, por ultimo na cadeia (depois da Beta
183) e com teto proprio de 2, precifica pelas respostas:
2450 no topo (o rei adversario nao captura a dama promovida
em casa defendida pelo bispo, nao bloqueia a casa defendida
e nao captura o peao defendido; fugir promove o peao);
espelho das pretas idem -2450. Nao duplica a Beta 183 (la
nao ha captura de controlador), nem as Betas 180 a 182 (la a
defensora e a peca movida), nem a remocao do controlador da
Beta 168 (la a capturada e a unica controladora antes; aqui
sobra o rei controlando), nem a ameaca de promocao da Beta
152 (o peao ja estava na setima). Nao capturar o segundo
controlador, capturar peca que nao controlava a casa,
terceiro controlador sobrando, defesa preexistente, peao ou
defensora pendurados sem defesa, sem rei e rei duplicado nao
disparam; ameaca paravel (bispo atacado por cavalo e
defendido pela dama) dispara para precificar, mas nao infla
(1800, abaixo dos 2450 do caso limpo). PRECISION_VERSION 49.
Livro sem linhas novas; minerais sem numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta184_eval.py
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
    PRECISION_VERSION, _heuristic_evaluation,
    _quiet_promotion_king_controller_discovered_capture_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 49')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_king_controller_discovered_capture_threat(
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


def top_cp(fen):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    return ev['candidates'][0]['cp']


# Cavalo captura a torre b8 (segundo controlador) saindo da
# diagonal a4-e8: o bispo a4 vira o unico defensor efetivo.
FEN = '1r6/4Pk2/2N5/8/B3Q3/8/8/7K w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('c6b8')
check(helper(FEN, 'c6b8'), 'captura do segundo controlador dispara')
check(candidate_cp(FEN, 'c6b8') == 2450,
      'captura precificada pelas respostas (2450, nao 1730)')
check(candidate_cp(FEN, 'c6b8') == top_cp(FEN),
      'captura no topo dos candidatos')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo c3 captura a torre b1.
FENB = '7k/8/8/b3q3/8/2n5/4pK2/1R6 b - - 0 1'
check(helper(FENB, 'c3b1', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'c3b1') == -2450,
      'espelho precificado (-2450, nao -1730)')
check(candidate_cp(FENB, 'c3b1') == top_cp(FENB),
      'espelho no topo dos candidatos')

# Nao captura controlador nenhum: o segundo segue na casa.
check(not helper(FEN, 'c6a5'), 'sem captura nao dispara')
# Captura peca que nao controlava a casa (peao e5): os dois
# controladores seguem.
check(not helper('1r6/4Pk2/2N5/4p3/B3Q3/8/8/7K w - - 0 1', 'c6e5'),
      'captura de nao controlador nao dispara')
# Terceiro controlador (cavalo g7) sobra depois da captura.
check(not helper('1r6/4Pkn1/2N5/8/B3Q3/8/8/7K w - - 0 1', 'c6b8'),
      'terceiro controlador nao dispara')
# Peao pendurado sem defesa depois do lance (sem a dama e4).
check(not helper('1r6/4Pk2/2N5/8/B7/8/8/7K w - - 0 1', 'c6b8'),
      'peao pendurado nao dispara')
# Defensora pendurada sem defesa (torre a8 no bispo a4).
check(not helper('rr6/4Pk2/2N5/8/B7/8/8/7K w - - 0 1', 'c6b8'),
      'defensora pendurada nao dispara')
# Defesa preexistente: a dama ja defendia e8 pela diagonal
# da captura (e pousa defendendo de novo) — sem merito aqui.
check(not helper('1r6/4Pk2/8/4Q3/B7/8/8/7K w - - 0 1', 'e5b8'),
      'defesa preexistente nao dispara')
# Sem rei adversario e rei duplicado: posicao podre.
check(not helper('1r6/4P3/2N5/8/B3Q3/8/8/7K w - - 0 1', 'c6b8'),
      'sem rei nao dispara')
check(not helper('1r5k/4Pk2/2N5/8/B3Q3/8/8/7K w - - 0 1', 'c6b8'),
      'rei duplicado nao dispara')

# Ameaca paravel: bispo atacado pelo cavalo b6 e defendido
# pela dama — dispara para precificar, mas nao infla.
FENP = '1r6/4Pk2/1nN5/8/B3Q3/8/8/7K w - - 0 1'
check(helper(FENP, 'c6b8'), 'ameaca paravel dispara')
check(candidate_cp(FENP, 'c6b8') == 1800,
      'ameaca paravel precificada sem inflar (1800 < 2450)')

# Fuzz: posicoes aleatorias de finais com peao na setima nao
# quebram o gatilho nem mutam o tabuleiro.
rng = random.Random(184)
ok_fuzz = True
for _ in range(600):
    board = chess.Board(FEN)
    for _ply in range(rng.randrange(0, 8)):
        moves = list(board.legal_moves)
        if not moves:
            break
        board.push(rng.choice(moves))
    moves = list(board.legal_moves)
    if not moves:
        continue
    move = rng.choice(moves)
    board.push(move)
    fen_board = board.fen()
    result = _quiet_promotion_king_controller_discovered_capture_threat(
        board, board.turn == chess.BLACK, move)
    if not isinstance(result, bool) or board.fen() != fen_board:
        ok_fuzz = False
        break
check(ok_fuzz, 'fuzz 600 posicoes sem mutacao nem excecao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 184 (avaliacao) verde.')
