"""Beta 183 (avaliacao/minerais): defesa descoberta da casa
de promocao com o rei adversario como unico controlador
(limite documentado das Betas 180 a 182: defesa nova por
desobstrucao de terceira peca seguia fora; la quem passa a
defender e a propria peca movida).

Antes: torre c6-b6 saindo da diagonal a4-e8 passava a deixar
o bispo a4 defendendo e8, casa do peao e7 controlada so pelo
rei f7 e com o peao defendido pelo rei d6, mas valia 930
(material parado); cavalo c6-b8 desobstruindo o mesmo bispo
valia 750; cavalo c8-b6 desobstruindo a torre a8 pela oitava
idem o material. Agora o gatilho novo, por ultimo na cadeia
(depois da Beta 182) e com teto proprio de 2, precifica pelas
respostas: 1730, 1730, 1550 e 1720 (o rei adversario nao
captura a dama promovida em casa defendida pelo bispo/torre,
nao bloqueia a casa defendida e nao captura o peao defendido;
fugir promove o peao), no topo dos candidatos; espelho das
pretas idem -1730. Nao duplica as Betas 180 a 182 (la a
defensora e a peca movida; aqui a defensora nao se moveu e a
origem da movida estava entre ela e a casa) nem a ameaca de
promocao da Beta 152 (la o peao chega a setima neste lance;
aqui o peao ja estava la). Defesa preexistente (inclusive
pela propria peca que sai da linha), segundo controlador,
outra defensora da casa, casa de promocao ocupada, sem
controlador, controlador que nao e rei com uma perna so,
defensora deslizante pendurada sem defesa, peao pendurado
sem defesa, peca que sai mas segue entre a defensora e a
casa, defensora movida (territorio das Betas 180 a 182),
capturar o segundo controlador desobstruindo, roque, en
passant e sem rei nao disparam; ameaca paravel (bispo
atacado por cavalo e defendido por cavalo proprio) dispara
para precificar, mas nao infla (920, abaixo do material
1250). PRECISION_VERSION 48. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.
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
    _quiet_promotion_king_controller_discovered_defense_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 49')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_king_controller_discovered_defense_threat(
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


# Torre sai da diagonal a4-e8: o bispo a4 passa a ser o unico
# defensor efetivo da casa do peao e7 (antes nenhum).
FEN = '8/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('c6b6')
check(helper(FEN, 'c6b6'), 'torre desobstruindo o bispo dispara')
check(candidate_cp(FEN, 'c6b6') == 1730,
      'torre precificada pelas respostas (1730, nao 930)')
check(candidate_cp(FEN, 'c6b6') == top_cp(FEN),
      'torre no topo dos candidatos')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Torre sobe saindo da diagonal idem.
check(helper(FEN, 'c6c7'), 'torre c6-c7 desobstruindo dispara')
check(candidate_cp(FEN, 'c6c7') == 1730,
      'torre c6-c7 precificada (1730, nao 930)')
# Cavalo sai da diagonal desobstruindo o mesmo bispo.
FEN2 = '8/4Pk2/2NK4/8/B7/8/8/8 w - - 0 1'
check(helper(FEN2, 'c6b8'), 'cavalo desobstruindo o bispo dispara')
check(candidate_cp(FEN2, 'c6b8') == 1550,
      'cavalo precificado acima do material (1550, nao 750)')
check(candidate_cp(FEN2, 'c6b8') == top_cp(FEN2),
      'cavalo no topo dos candidatos')
# Cavalo sai da oitava desobstruindo a torre a8.
FEN3 = 'R1N5/4Pk2/3K4/8/8/8/8/8 w - - 0 1'
check(helper(FEN3, 'c8b6'), 'cavalo desobstruindo a torre dispara')
check(candidate_cp(FEN3, 'c8b6') == 1720,
      'torre pela oitava precificada (1720)')
check(candidate_cp(FEN3, 'c8b6') == top_cp(FEN3),
      'torre pela oitava no topo dos candidatos')
# Espelho das pretas no caso principal (torre c3-c7 desobstruindo
# o bispo a5; o teto proprio consome os lances avaliados antes
# na ordem da casa, entao o espelho pinado e o que precifica).
MIRROR = chess.Board(FEN).mirror().fen()
check(helper(MIRROR, 'c3c7', white=False), 'espelho das pretas dispara')
check(candidate_cp(MIRROR, 'c3c7') == -1730, 'espelho vale -1730')
# Paravel: bispo atacado pelo cavalo b6 e defendido pelo cavalo
# c3; capturar o bispo e recapturar tira a defesa, entao dispara
# para precificar, mas nao infla (920 < material parado 1250).
FEN4 = '8/4Pk2/1nRK4/8/B7/2N5/8/8 w - - 0 1'
check(helper(FEN4, 'c6c7'), 'paravel com defensora defendida dispara')
check(candidate_cp(FEN4, 'c6c7') == 920,
      'ameaca paravel nao infla (920, abaixo do material 1250)')
# Negativos: defesa preexistente, segundo controlador e outra
# defensora da casa (promocao ja imparavel antes do lance).
check(not helper('8/4Pk2/3K3R/8/B7/8/8/8 w - - 0 1', 'h6h5'),
      'defesa preexistente nao dispara')
check(candidate_cp('8/4Pk2/3K3R/8/B7/8/8/8 w - - 0 1', 'h6h5') == 930,
      'defesa preexistente nao infla aqui (930)')
check(not helper('8/4Pk2/2RK1n2/8/B7/8/8/8 w - - 0 1', 'c6a6'),
      'segundo controlador nao dispara')
check(candidate_cp('8/4Pk2/2RK1n2/8/B7/8/8/8 w - - 0 1',
                   'c6a6') == 610,
      'segundo controlador nao infla (610)')
check(not helper('8/2N1Pk2/2RK4/8/B7/8/8/8 w - - 0 1', 'c6a6'),
      'outra defensora da casa nao dispara')
check(candidate_cp('8/2N1Pk2/2RK4/8/B7/8/8/8 w - - 0 1',
                   'c6a6') == 1250,
      'outra defensora nao infla aqui (1250, material parado)')
# Casa de promocao ocupada, sem controlador e controlador que
# nao e rei com uma perna so seguem fora.
check(not helper('4r3/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1', 'c6a6'),
      'casa de promocao ocupada nao dispara')
check(candidate_cp('4r3/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1',
                   'c6a6') == 330,
      'casa ocupada nao infla (330)')  # Beta 199: SEE do rei recalcula a pior resposta
check(not helper('k7/4P3/2RK4/8/B7/8/8/8 w - - 0 1', 'c6a6'),
      'sem controlador nao dispara')
check(candidate_cp('k7/4P3/2RK4/8/B7/8/8/8 w - - 0 1',
                   'c6a6') == 1230,
      'sem controlador nao infla aqui (1230)')
check(not helper('k7/4P3/2RK1n2/8/B7/8/8/8 w - - 0 1', 'c6a6'),
      'controlador nao rei com uma perna so nao dispara')
check(candidate_cp('k7/4P3/2RK1n2/8/B7/8/8/8 w - - 0 1',
                   'c6a6') == 610,
      'controlador nao rei nao infla aqui (610)')
# Defensora pendurada sem defesa (torre a8 ataca o bispo a4) e
# peao pendurado sem defesa nao disparam.
check(not helper('r7/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1', 'c6b6'),
      'defensora pendurada nao dispara')
check(candidate_cp('r7/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1',
                   'c6b6') == 100,
      'defensora pendurada nao infla (100)')
check(not helper('8/4Pk2/2R5/8/B7/8/8/K7 w - - 0 1', 'c6a6'),
      'peao pendurado nao dispara')
check(candidate_cp('8/4Pk2/2R5/8/B7/8/8/K7 w - - 0 1',
                   'c6a6') == 830,
      'peao pendurado nao infla (830)')
# Peca que sai mas segue entre a defensora e a casa: a torre
# c8-b8 continua na oitava entre a torre a8 e e8, e quem
# defenderia e a propria peca movida (Beta 180); o bispo c6-b5
# segue na diagonal a4-e8 e tambem vira o defensor (idem).
check(not helper('R1R5/4Pk2/3K4/8/8/8/8/8 w - - 0 1', 'c8b8'),
      'peca que segue na linha nao dispara aqui')
check(candidate_cp('R1R5/4Pk2/3K4/8/8/8/8/8 w - - 0 1',
                   'c8b8') == 1100,
      'peca que segue na linha nao infla aqui (1100)')
check(not helper('8/4Pk2/2BK4/8/B7/8/8/8 w - - 0 1', 'c6b5'),
      'bispo que segue na diagonal nao dispara aqui')
check(candidate_cp('8/4Pk2/2BK4/8/B7/8/8/8 w - - 0 1',
                   'c6b5') == 760,
      'bispo que segue na diagonal nao infla aqui (760)')
# A peca que sai da linha ja defendia a casa antes (bispo c6
# defendia e8): defesa preexistente pela propria peca, fora.
check(not helper('8/4Pk2/2BK4/8/B7/8/8/8 w - - 0 1', 'c6a8'),
      'defesa preexistente pela peca que sai nao dispara')
check(candidate_cp('8/4Pk2/2BK4/8/B7/8/8/8 w - - 0 1',
                   'c6a8') == 760,
      'defesa preexistente pela peca que sai nao infla (760)')
# Capturar o segundo controlador desobstruindo segue fora: a
# torre c6 captura a torre c8 que tambem controlava e8.
check(not helper('2r5/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1', 'c6c8'),
      'capturar o segundo controlador nao dispara')
check(candidate_cp('2r5/4Pk2/2RK4/8/B7/8/8/8 w - - 0 1',
                   'c6c8') == 930,
      'capturar o segundo controlador nao infla aqui (930)')
# Borda: en passant, roque, sem rei, rei duplicado e reis
# adjacentes nao disparam.
check(not helper('8/4Pk2/8/3pP3/8/8/8/K3R3 w - d6 0 1', 'e5d6'),
      'en passant nao dispara')
check(not helper('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1g1'),
      'roque nao dispara')
check(not helper('8/4P3/2RK4/8/B7/8/8/8 w - - 0 1', 'c6b6'),
      'sem rei adversario nao dispara')
check(not helper('8/4Pk2/2R5/8/B7/8/8/8 w - - 0 1', 'c6b6'),
      'sem rei proprio nao dispara')
check(not helper('8/4Pk2/2RK4/8/B7/8/8/K7 w - - 0 1', 'c6b6'),
      'rei duplicado nao dispara')
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    chess.Board('8/4Pk2/1R2K3/8/B7/8/8/8 b - - 0 1'),
    True, chess.Move.from_uci('c6b6')),
    'reis adjacentes nao disparam')
# Dado podre: sem pilha, vez errada, move None, lance sem sair
# do lugar e promocao no lance movido.
board = chess.Board(FEN)
board.push_uci('c6b6')
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('c6b6')),
    'sem pilha nao afirma a estrutura anterior')
board.turn = chess.WHITE
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    board, True, chess.Move.from_uci('c6b6')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    board, True, chess.Move(chess.B6, chess.B6)),
    'lance sem sair do lugar nao dispara')
check(not _quiet_promotion_king_controller_discovered_defense_threat(
    board, True, chess.Move.from_uci('c6b7q')),
    'promocao no lance movido nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = (
    analysis._quiet_promotion_king_controller_discovered_defense_threat)
try:
    analysis._quiet_promotion_king_controller_discovered_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_king_controller_discovered_defense_threat = (
        real_threat)
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(183)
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
        result = _quiet_promotion_king_controller_discovered_defense_threat(
            board, mover_is_white, move)
        if not isinstance(result, bool) or board.fen() != fen_before:
            fuzz_ok = False
            break
    if not fuzz_ok:
        break
check(fuzz_ok, 'fuzz: helper estavel e sem efeito colateral')
for _game in range(20):
    board = chess.Board()
    for _ply in range(rng.randrange(0, 60)):
        legal = list(board.legal_moves)
        if not legal:
            break
        board.push(rng.choice(legal))
    fen_before = board.fen()
    _heuristic_evaluation(board)
    check(board.fen() == fen_before, 'fuzz: tabuleiro intacto')
    if errors:
        break
# Regressao: posicao inicial segue empatada.
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print('FALHAS:', errors if errors else 'nenhuma')
sys.exit(1 if errors else 0)
