"""Beta 180 (avaliacao/minerais): defesa nova da casa de
promocao com o rei adversario como unico controlador (limite
documentado das Betas 173 a 179: controlador rei ficava fora
de toda a familia da promocao).

Antes: bispo c2-a4 passava a defender e8, casa do peao e7
controlada so pelo rei f7 e com o peao defendido pelo rei d6,
mas valia 430 (material parado); cavalo d5-c7 defendendo e8
valia 420 e captura pousando na defesa idem 430. Agora o
gatilho novo, por ultimo na cadeia e com teto proprio de 2,
precifica pelas respostas: 1230, 1220 e 1230 (o rei nao
captura a dama promovida em casa defendida, nao bloqueia a
casa defendida e nao captura o peao defendido; fugir promove
o peao), no topo dos candidatos; espelhos das pretas idem
-1230/-1220. Nao duplica a ameaca de promocao da Beta 152:
la o peao chega a setima neste lance, aqui o peao ja estava
la e quem se move e o defensor; e nao e a defesa cruzada das
Betas 171 a 179, em que o controlador nao e o rei e as duas
pernas sao necessarias — com controlador rei, atacar ele
seria xeque e a perna de defesa sozinha basta. Segundo
controlador, outra defensora da casa, defesa preexistente,
defensora ou peao pendurados, casa de promocao ocupada, sem
controlador, controlador que nao e rei com uma perna so,
rei/peao movidos defendendo, peao cravado fora da coluna,
defensora cravada fora da linha, capturar o segundo
controlador pousando na defesa, xeque ja precificado e sem
rei nao disparam; ameaca paravel por torre que volta a
controlar a casa dispara para precificar, mas nao infla.
PRECISION_VERSION 45. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta180_eval.py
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
    _quiet_promotion_king_controller_defense_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 45')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_king_controller_defense_threat(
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


# Bispo passa a defender a casa controlada so pelo rei; o peao
# da setima ja estava la e esta defendido pelo rei proprio.
FEN = '8/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'c2a4'), 'defesa nova com controlador rei dispara')
check(candidate_cp(FEN, 'c2a4') == 1230,
      'lance precificado pela pior resposta (1230, nao 430)')
check(candidate_cp(FEN, 'c2a4') == top_cp(FEN),
      'lance no topo dos candidatos')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Cavalo defendendo a casa e captura pousando na defesa idem.
FEN2 = '8/4Pk2/3K4/3N4/8/8/8/8 w - - 0 1'
check(helper(FEN2, 'd5c7'), 'cavalo defendendo a casa dispara')
check(candidate_cp(FEN2, 'd5c7') == 1220,
      'cavalo precificado acima do material (1220, nao 420)')
check(candidate_cp(FEN2, 'd5c7') == top_cp(FEN2),
      'cavalo no topo dos candidatos')
FEN3 = '8/4Pk2/3K4/8/p7/8/2B5/8 w - - 0 1'
check(helper(FEN3, 'c2a4'), 'captura pousando na defesa dispara')
check(candidate_cp(FEN3, 'c2a4') == 1230,
      'captura precificada acima do material (1230, nao 430)')
# Espelhos das pretas nos tres casos.
check(helper(chess.Board(FEN).mirror().fen(), 'c7a5', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'c7a5') == -1230,
      'espelho vale -1230')
check(helper(chess.Board(FEN2).mirror().fen(), 'd4c2', white=False),
      'espelho do cavalo dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'd4c2') == -1220,
      'espelho do cavalo vale -1220')
check(helper(chess.Board(FEN3).mirror().fen(), 'c7a5', white=False),
      'espelho da captura dispara')
check(candidate_cp(chess.Board(FEN3).mirror().fen(), 'c7a5') == -1230,
      'espelho da captura vale -1230')
# Negativos: segundo controlador, outra defensora da casa
# (promocao ja imparavel) e defesa preexistente da movida.
check(not helper('8/4Pk2/3n4/8/8/8/2B5/K3R3 w - - 0 1', 'c2a4'),
      'segundo controlador nao dispara')
check(candidate_cp('8/4Pk2/3n4/8/8/8/2B5/K3R3 w - - 0 1',
                   'c2a4') == 610,
      'segundo controlador nao infla (610, material parado)')
check(not helper('8/4Pk2/3K4/1B6/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'outra defensora da casa nao dispara')
check(candidate_cp('8/4Pk2/3K4/1B6/8/8/2B5/8 w - - 0 1',
                   'c2a4') == 760,
      'outra defensora nao infla aqui (760, material parado)')
check(not helper('8/4Pk2/3K4/8/B7/8/8/8 w - - 0 1', 'a4b5'),
      'defesa preexistente nao dispara')
check(candidate_cp('8/4Pk2/3K4/8/B7/8/8/8 w - - 0 1',
                   'a4b5') == 430,
      'defesa preexistente nao infla (430)')
# Defensora pendurada sem defesa e peao pendurado sem defesa:
# caem na resposta e o dilema some.
check(not helper('8/4Pk2/3K4/1p6/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'defensora pendurada nao dispara')
check(candidate_cp('8/4Pk2/3K4/1p6/8/8/2B5/8 w - - 0 1',
                   'c2a4') == 0,
      'defensora pendurada nao infla (0)')
check(not helper('8/4Pk2/8/8/8/8/2B5/K7 w - - 0 1', 'c2a4'),
      'peao pendurado nao dispara')
check(candidate_cp('8/4Pk2/8/8/8/8/2B5/K7 w - - 0 1',
                   'c2a4') == 330,
      'peao pendurado nao infla (330, rei captura o peao)')
# Casa de promocao ocupada, sem controlador e controlador que
# nao e rei com uma perna so seguem fora.
check(not helper('4r3/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'casa de promocao ocupada nao dispara')
check(candidate_cp('4r3/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1',
                   'c2a4') == -170,
      'casa ocupada nao infla (-170)')  # Beta 199: SEE do rei recalcula a pior resposta
check(not helper('k7/4P3/3K4/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'sem controlador nao dispara')
check(candidate_cp('k7/4P3/3K4/8/8/8/2B5/8 w - - 0 1',
                   'c2a4') == 430,
      'sem controlador nao infla aqui (430)')
check(not helper('k7/4P3/3n4/8/8/8/2B5/K3R3 w - - 0 1', 'c2a4'),
      'controlador nao rei com uma perna so nao dispara')
check(candidate_cp('k7/4P3/3n4/8/8/8/2B5/K3R3 w - - 0 1',
                   'c2a4') == 610,
      'controlador nao rei nao infla aqui (610)')
# Rei ou peao movidos defendendo a casa seguem fora (o peao
# que chega a setima defendendo a casa vizinha e precificado
# pela propria promocao da Beta 152, nao por este gatilho).
check(not helper(FEN, 'd6d7'), 'rei movido defendendo nao dispara')
check(candidate_cp(FEN, 'd6d7') == 1230,
      'rei movido precificado na Beta 181 (1230)')
check(not helper('8/4Pk2/3P4/8/8/8/8/K3R3 w - - 0 1', 'd6d7'),
      'peao movido defendendo nao dispara')
# Peao cravado fora da coluna (bispo f8 crava e7 no rei d6) e
# defensora cravada fora da linha (cavalo c7 cravado pelo
# bispo e5 no rei b8; sem o bispo, a mesma defesa dispara).
check(not helper('5b2/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'peao cravado fora da coluna nao dispara')
check(candidate_cp('5b2/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1',
                   'c2a4') == 0,
      'peao cravado nao infla (0, material parado)')  # Beta 199: idem
check(not helper('1K6/2p1Pk2/8/3Nb3/8/8/8/4R3 w - - 0 1', 'd5c7'),
      'defensora cravada fora da linha nao dispara')
check(candidate_cp('1K6/2p1Pk2/8/3Nb3/8/8/8/4R3 w - - 0 1',
                   'd5c7') == 490,
      'defensora cravada nao infla (490)')
check(helper('1K6/4Pk2/8/3N4/8/8/8/4R3 w - - 0 1', 'd5c7'),
      'mesma defesa sem a cravada dispara')
# Capturar o segundo controlador pousando na defesa segue
# fora: antes havia dois controladores da casa.
check(not helper('8/4Pk2/3K4/8/b7/8/2B5/8 w - - 0 1', 'c2a4'),
      'capturar o segundo controlador nao dispara')
check(candidate_cp('8/4Pk2/3K4/8/b7/8/2B5/8 w - - 0 1',
                   'c2a4') == 430,
      'capturar o segundo controlador nao infla aqui (430)')
# Paravel: torre h7 volta a h8 e passa a controlar a casa
# (captura a dama promovida); dispara para precificar, mas
# vale o material parado, sem o premio da promocao.
FEN4 = '8/4Pk1r/5p2/8/8/8/2B5/K3R3 w - - 0 1'
check(helper(FEN4, 'c2a4'), 'paravel por controle novo da casa dispara')
check(candidate_cp(FEN4, 'c2a4') == 330,
      'ameaca paravel nao infla (330, material parado)')
# Borda: xeque ja precificado, sem rei.
check(not helper('8/3kP3/5K2/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'xeque ja precificado nao dispara')
check(not helper('8/4P3/3K4/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'sem rei adversario nao dispara')
check(not helper('8/4Pk2/8/8/8/8/2B5/8 w - - 0 1', 'c2a4'),
      'sem rei proprio nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada, move
# None, lance sem sair do lugar, promocao no lance movido.
board = chess.Board('8/4Pk2/4K3/8/8/8/2B5/8 b - - 0 1')
check(not _quiet_promotion_king_controller_defense_threat(
    board, True, chess.Move.from_uci('c2a4')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('c2a4')
check(not _quiet_promotion_king_controller_defense_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('c2a4')),
    'sem pilha nao afirma a defesa nova')
board.turn = chess.WHITE
check(not _quiet_promotion_king_controller_defense_threat(
    board, True, chess.Move.from_uci('c2a4')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_king_controller_defense_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_king_controller_defense_threat(
    board, True, chess.Move(chess.A4, chess.A4)),
    'lance sem sair do lugar nao dispara')
check(not _quiet_promotion_king_controller_defense_threat(
    board, True, chess.Move.from_uci('a4a8q')),
    'promocao no lance movido nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = analysis._quiet_promotion_king_controller_defense_threat
try:
    analysis._quiet_promotion_king_controller_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_king_controller_defense_threat = real_threat
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(180)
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
        result = _quiet_promotion_king_controller_defense_threat(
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
