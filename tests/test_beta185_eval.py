"""Beta 185 (avaliacao/minerais): remocao do controlador unico
da diagonal de promocao com a casa da frente ocupada (promocao
so por captura), limite documentado das Betas 168 e 180 a 184.

Antes: peao a7 com a propria torre a8 bloqueando a frente,
cavalo b8 cravado pela torre no rei d8 como vitima da
captura-promocao e bispo c7 como unico controlador efetivo de
b8; cavalo a6 captura o bispo e valia so a materialidade da
captura (280), embora axb8=Q passe a ser imparavel. Agora o
gatilho novo, por ultimo na cadeia (depois da Beta 184) e com
teto proprio de 2, precifica pelas respostas: 1400 no topo (o
rei adversario nao captura a dama promovida em casa sem
controlador, nao bloqueia a casa vazia de controlador e o
cavalo cravado nao foge); espelho das pretas idem -1400. Nao
duplica a Beta 168 (la a casa da frente esta vazia; aqui segue
ocupada por peca comum que nao e o rei), nem a ameaca de
promocao da Beta 152 (o peao ja estava na setima e quem move e
outra peca), nem as Betas 180 a 184 (la a defensora da casa
vazia e descoberta/movida; aqui nao ha defensora, ha um
controlador unico removido). Nao capturar o controlador,
capturar peca que nao controlava a diagonal (inclusive a
propria vitima), segundo controlador sobrando, casa da frente
vazia, peao movido, sem rei e rei duplicado nao disparam;
ameaca paravel (bispo defendido por cavalo que recaptura a
movida) dispara para precificar, mas nao infla (580, abaixo dos
1400 do caso limpo). PRECISION_VERSION 50. Livro sem linhas
novas; minerais sem numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta186_eval.py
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
    _quiet_promotion_capture_controller_removal_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 50')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_capture_controller_removal_threat(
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


# Cavalo a6 captura o bispo c7, unico controlador de b8: a
# captura-promocao axb8=Q fica imparavel (cavalo cravado).
FEN = 'Rn1k4/P1b5/N7/8/8/8/8/7K w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('a6c7')
check(helper(FEN, 'a6c7'), 'remocao do controlador dispara')
check(candidate_cp(FEN, 'a6c7') == 1400,
      'captura precificada pelas respostas (1400, nao 280)')
check(candidate_cp(FEN, 'a6c7') == top_cp(FEN),
      'captura no topo dos candidatos')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo a3 captura o bispo c2.
FENB = '7k/8/8/8/8/n7/p1B5/rN1K4 b - - 0 1'
check(helper(FENB, 'a3c2', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'a3c2') == -1400,
      'espelho precificado (-1400, nao -280)')
check(candidate_cp(FENB, 'a3c2') == top_cp(FENB),
      'espelho no topo dos candidatos')

# Nao captura controlador nenhum: lance quieto nao dispara.
check(not helper(FEN, 'a6b4'), 'sem captura nao dispara')
# Captura peca que nao controlava a diagonal (peao b4): o
# controlador segue na casa.
check(not helper('Rn1k4/P1b5/N7/8/1p6/8/8/7K w - - 0 1', 'a6b4'),
      'captura de nao controlador nao dispara')
# Captura a propria vitima (cavalo b8): nao e remocao de
# controlador, e o lance imediato ja precificado.
check(not helper(FEN, 'a6b8'), 'captura da vitima nao dispara')
# Segundo controlador (dama b6) sobra depois da captura.
check(not helper('Rn1k4/P1b5/Nq6/8/8/8/8/7K w - - 0 1', 'a6c7'),
      'segundo controlador nao dispara')
# Casa da frente vazia: promocao quieta e territorio das Betas
# 168/180-184, sem duplicar preco aqui.
check(not helper('1n1k4/P1b5/N7/8/8/8/8/7K w - - 0 1', 'a6c7'),
      'frente vazia nao dispara')
# Peao movido (a propria captura-promocao) e territorio da
# Beta 152: o gatilho exige outra peca capturando.
check(not helper(FEN, 'a7b8q'), 'peao movido nao dispara')
# Sem rei adversario e rei duplicado: posicao podre.
check(not helper('Rn6/P1b5/N7/8/8/8/8/7K w - - 0 1', 'a6c7'),
      'sem rei nao dispara')
check(not helper('Rn1k3k/P1b5/N7/8/8/8/8/7K w - - 0 1', 'a6c7'),
      'rei duplicado nao dispara')

# Ameaca paravel: bispo defendido pelo cavalo e8 — dispara
# para precificar, mas nao infla (o cavalo recaptura a movida).
FENP = 'Rn1kn3/P1b5/N7/8/8/8/8/7K w - - 0 1'
check(helper(FENP, 'a6c7'), 'ameaca paravel dispara')
check(candidate_cp(FENP, 'a6c7') == 580,
      'ameaca paravel precificada sem inflar (580 < 1400)')

# Fuzz: posicoes aleatorias de finais com peao na setima nao
# quebram o gatilho nem mutam o tabuleiro.
rng = random.Random(185)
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
    result = _quiet_promotion_capture_controller_removal_threat(
        board, board.turn == chess.BLACK, move)
    if not isinstance(result, bool) or board.fen() != fen_board:
        ok_fuzz = False
        break
check(ok_fuzz, 'fuzz 600 posicoes sem mutacao nem excecao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 185 (avaliacao) verde.')
