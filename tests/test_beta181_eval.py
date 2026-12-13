"""Beta 181 (avaliacao/minerais): rei movido defendendo a casa
de promocao com o rei adversario como unico controlador (parte
do limite documentado da Beta 180: rei ou peao movido defendendo
a casa seguia fora; o peao movido segue fora, pois defensor peao
estaria ele mesmo na setima, territorio da Beta 152).

Antes: rei d6-d7 passava a defender e8, casa do peao e7
controlada so pelo rei f7, mas valia 430 com bispo c2 (material
parado) e 100 so com rei e peao; rei c8-d8 defendendo e8 e
captura do rei pousando na defesa idem 430. Agora o gatilho
novo, por ultimo na cadeia (depois da Beta 180) e com teto
proprio de 2, precifica pelas respostas: 1230, 900 e 1230 (o
rei adversario nao captura a dama promovida em casa defendida
pelo rei, nao bloqueia a casa defendida e nao captura o peao
defendido pelo rei; fugir promove o peao), empatado no topo dos
candidatos; espelho das pretas idem -1230. Nao duplica a ameaca
de promocao da Beta 152 (la o peao chega a setima neste lance;
aqui o peao ja estava la e quem se move e o rei) nem a Beta 180
(la a defensora movida nao e o rei). Segundo controlador, outra
defensora da casa, defesa preexistente do rei, casa de promocao
ocupada, sem controlador, controlador que nao e rei com uma
perna so, peao cravado fora da coluna (bispo f6 crava e7 no rei
d8), capturar o segundo controlador pousando na defesa, peca
movida que nao e o rei, peao movido defendendo, roque, xeque ja
precificado e sem rei nao disparam; ameaca paravel por torre
que captura o peao defendido ou da contra-xeque afastando o rei
defensor dispara para precificar, mas nao infla.
PRECISION_VERSION 46. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta182_eval.py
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
    _quiet_promotion_king_controller_king_defense_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 46')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_king_controller_king_defense_threat(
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


# Rei passa a defender a casa controlada so pelo rei adversario;
# o peao da setima ja estava la.
FEN = '8/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'd6d7'), 'rei movido defendendo a casa dispara')
check(candidate_cp(FEN, 'd6d7') == 1230,
      'lance precificado pela pior resposta (1230, nao 430)')
check(candidate_cp(FEN, 'd6d7') == top_cp(FEN),
      'lance empatado no topo dos candidatos')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# So rei e peao: a promocao inteira entra no preco.
FEN2 = '8/4Pk2/3K4/8/8/8/8/8 w - - 0 1'
check(helper(FEN2, 'd6d7'), 'rei e peao sozinhos dispara')
check(candidate_cp(FEN2, 'd6d7') == 900,
      'rei e peao precificado acima do material (900, nao 100)')
check(candidate_cp(FEN2, 'd6d7') == top_cp(FEN2),
      'rei e peao no topo dos candidatos')
# Rei pousando na oitava defendendo a casa e captura do rei
# pousando na defesa idem.
FEN3 = '2K5/4Pk2/8/8/8/8/2B5/8 w - - 0 1'
check(helper(FEN3, 'c8d8'), 'rei na oitava defendendo a casa dispara')
check(candidate_cp(FEN3, 'c8d8') == 1230,
      'rei na oitava precificado acima do material (1230, nao 430)')
FEN4 = '8/3pPk2/3K4/8/8/8/2B5/8 w - - 0 1'
check(helper(FEN4, 'd6d7'), 'captura do rei pousando na defesa dispara')
check(candidate_cp(FEN4, 'd6d7') == 1230,
      'captura do rei precificada acima do material (1230, nao 430)')
# Espelhos das pretas nos casos principais.
check(helper(chess.Board(FEN).mirror().fen(), 'd3d2', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'd3d2') == -1230,
      'espelho vale -1230')
check(helper(chess.Board(FEN2).mirror().fen(), 'd3d2', white=False),
      'espelho rei e peao dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'd3d2') == -900,
      'espelho rei e peao vale -900')
check(helper(chess.Board(FEN4).mirror().fen(), 'd3d2', white=False),
      'espelho da captura do rei dispara')
check(candidate_cp(chess.Board(FEN4).mirror().fen(), 'd3d2') == -1230,
      'espelho da captura do rei vale -1230')
# Negativos: segundo controlador, outra defensora da casa
# (promocao ja imparavel) e defesa preexistente do rei.
check(not helper('8/4Pkn1/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'segundo controlador nao dispara')
check(candidate_cp('8/4Pkn1/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == 110,
      'segundo controlador nao infla (110, material parado)')
check(not helper('8/2N1Pk2/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'outra defensora da casa nao dispara')
check(candidate_cp('8/2N1Pk2/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == 750,
      'outra defensora nao infla aqui (750, material parado)')
check(not helper('3K4/4Pk2/8/8/8/8/2B5/8 w - - 0 1', 'd8d7'),
      'defesa preexistente do rei nao dispara')
check(candidate_cp('3K4/4Pk2/8/8/8/8/2B5/8 w - - 0 1',
                   'd8d7') == 430,
      'defesa preexistente nao infla aqui (430)')
# Casa de promocao ocupada, sem controlador e controlador que
# nao e rei com uma perna so seguem fora.
check(not helper('4r3/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'casa de promocao ocupada nao dispara')
check(candidate_cp('4r3/4Pk2/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == -170,
      'casa ocupada nao infla (-170)')  # Beta 199: SEE do rei recalcula a pior resposta
check(not helper('k7/4P3/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'sem controlador nao dispara')
check(candidate_cp('k7/4P3/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == 430,
      'sem controlador nao infla aqui (430)')
check(not helper('k7/4P1n1/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'controlador nao rei com uma perna so nao dispara')
check(candidate_cp('k7/4P1n1/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == 110,
      'controlador nao rei nao infla aqui (110)')
# Peao cravado fora da coluna (bispo f6 crava e7 no rei d8;
# sem o bispo, a mesma defesa dispara).
check(not helper('2K5/4Pk2/5b2/8/8/8/2B5/8 w - - 0 1', 'c8d8'),
      'peao cravado fora da coluna nao dispara')
check(candidate_cp('2K5/4Pk2/5b2/8/8/8/2B5/8 w - - 0 1',
                   'c8d8') == 0,
      'peao cravado nao infla (0)')  # Beta 199: idem (material 100)
check(helper(FEN3, 'c8d8'),
      'mesma defesa sem a cravada dispara')
# Capturar o segundo controlador pousando na defesa segue
# fora: antes havia dois controladores da casa.
check(not helper('8/3bPk2/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'capturar o segundo controlador nao dispara')
check(candidate_cp('8/3bPk2/3K4/8/8/8/2B5/8 w - - 0 1',
                   'd6d7') == 430,
      'capturar o segundo controlador nao infla aqui (430)')
# Peca movida que nao e o rei e da Beta 180, nao deste gatilho;
# peao movido defendendo a casa segue fora.
check(not helper(FEN, 'c2a4'),
      'peca movida que nao e o rei nao dispara aqui')
check(not helper('8/4Pk2/3P4/8/8/8/8/K3R3 w - - 0 1', 'd6d7'),
      'peao movido defendendo nao dispara')
# Paravel: torre captura o peao defendido pelo rei (a
# recaptura nao compensa na pior resposta) e torre da
# contra-xeque na setima afastando o rei defensor; dispara
# para precificar, mas nao infla.
FEN5 = '8/4Pk2/3K4/8/8/8/2B5/4r3 w - - 0 1'
check(not helper(FEN5, 'd6d7'), 'paravel por captura do peao nao dispara aqui (Beta 199: SEE do rei)')  # Beta 199: idem Beta 179; valor -170 abaixo intacto
check(candidate_cp(FEN5, 'd6d7') == -170,
      'ameaca paravel nao infla (-170, abaixo do material -70)')
FEN6 = '8/4Pk2/3K4/8/8/8/2B5/r7 w - - 0 1'
check(helper(FEN6, 'd6d7'), 'paravel por contra-xeque dispara')
check(candidate_cp(FEN6, 'd6d7') == -70,
      'contra-xeque nao infla (-70, material parado)')
# Borda: xeque ja precificado, sem rei, rei duplicado, roque.
check(not _quiet_promotion_king_controller_king_defense_threat(
    chess.Board('8/3KPk2/8/8/8/8/2B5/5R2 b - - 0 1'),
    True, chess.Move.from_uci('d6d7')),
    'xeque ja precificado nao dispara')
check(not helper('8/4P3/3K4/8/8/8/2B5/8 w - - 0 1', 'd6d7'),
      'sem rei adversario nao dispara')
check(not _quiet_promotion_king_controller_king_defense_threat(
    chess.Board('8/4Pk2/8/8/8/8/2B5/8 b - - 0 1'),
    True, chess.Move.from_uci('d6d7')),
    'sem rei proprio nao dispara')
check(not helper('8/4Pk2/3K4/8/8/8/2B5/K7 w - - 0 1', 'd6d7'),
      'rei duplicado nao dispara')
check(not helper('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1g1'),
      'roque nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada, move
# None, lance sem sair do lugar, promocao no lance movido.
board = chess.Board('8/4Pk2/4K3/8/8/8/2B5/8 b - - 0 1')
check(not _quiet_promotion_king_controller_king_defense_threat(
    board, True, chess.Move.from_uci('e6d7')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('d6d7')
check(not _quiet_promotion_king_controller_king_defense_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('d6d7')),
    'sem pilha nao afirma a defesa nova')
board.turn = chess.WHITE
check(not _quiet_promotion_king_controller_king_defense_threat(
    board, True, chess.Move.from_uci('d6d7')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_king_controller_king_defense_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_king_controller_king_defense_threat(
    board, True, chess.Move(chess.D7, chess.D7)),
    'lance sem sair do lugar nao dispara')
check(not _quiet_promotion_king_controller_king_defense_threat(
    board, True, chess.Move.from_uci('d7d8q')),
    'promocao no lance movido nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = (
    analysis._quiet_promotion_king_controller_king_defense_threat)
try:
    analysis._quiet_promotion_king_controller_king_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_king_controller_king_defense_threat = (
        real_threat)
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(181)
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
        result = _quiet_promotion_king_controller_king_defense_threat(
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
