"""Beta 179 (avaliacao/minerais): peao chegando a setima
desobstruindo na defesa cruzada da promocao com o rei na outra
perna (limite documentado da Beta 178: la o peao movido
desobstruia a deslizante, mas o peao da setima era outro, ja
estava la).

Antes: peao e6-e7 chegava a setima saindo da fileira da torre
h6, que passava a atacar o cavalo d6 unico controlador da casa
e8 defendida pelo rei f8, mas valia 280 (material parado); e
peao f6xe7 capturando e desobstruindo a mesma torre idem 280.
Agora o gatilho novo, por ultimo na cadeia e com teto proprio
de 2, precifica pelas respostas: 580 nos dois casos (bloquear
perde o controlador para o rei, ficar perde ele para a torre
e fugir promove, com contra-captura da torre descontada), no
topo dos candidatos; espelhos das pretas idem -580. Nao
duplica a ameaca de promocao da Beta 152: com controlador
unico na casa, promover de imediato perde a dama para ele na
conta daquela ameaca, que nao dispara nestes exemplos. A
orientacao espelhada da Beta 178 (deslizante defendendo a
casa) e geometricamente impossivel com o peao chegando: a
linha da origem na sexta ate a casa na oitava nao e linha de
deslizante, e na mesma coluna o peao na setima segue
bloqueando. Segundo controlador, outra peca defendendo a casa
ou atacando o controlador, rei nas duas pernas, controlador
defendido demais, peao pousando ainda na linha, sem a perna
do rei, casa de promocao ocupada, sem a perna da deslizante,
peao cravado fora da coluna, peao ja na setima desobstruindo
(Beta 178), controlador rei, xeque ja precificado e sem rei
nao disparam; ameaca paravel por captura do peao que chegou
defendida por outra peca dispara para precificar, mas nao
infla. PRECISION_VERSION 44. Livro sem linhas novas; minerais
sem numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta179_eval.py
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
    PRECISION_VERSION, _heuristic_evaluation, _quiet_promotion_threat,
    _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 44')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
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


# Peao chegando a setima desobstruindo a torre que ataca o
# controlador; o rei defende a casa de promocao.
FEN = 'k4K2/8/3nP2R/8/8/8/8/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'e6e7'), 'peao chegando a setima desobstruindo dispara')
check(candidate_cp(FEN, 'e6e7') == 580,
      'lance precificado pela pior resposta (580, nao 280)')
check(candidate_cp(FEN, 'e6e7') == top_cp(FEN),
      'lance no topo dos candidatos')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Sem duplicar a Beta 152: promover de imediato perde a dama
# para o controlador unico, entao a ameaca de promocao nao
# dispara nestes exemplos e quem precifica e o gatilho novo.
board.push_uci('e6e7')
check(not _quiet_promotion_threat(
    board, True, chess.Move.from_uci('e6e7')),
    'ameaca de promocao da Beta 152 nao duplica o caso')
# Captura comum chegando a setima tambem tira o peao da linha.
FEN2 = 'k4K2/4p3/3n1P1R/8/8/8/8/8 w - - 0 1'
check(helper(FEN2, 'f6e7'), 'captura chegando a setima desobstruindo dispara')
check(candidate_cp(FEN2, 'f6e7') == 580,
      'captura precificada acima do material (580, nao 280)')
check(candidate_cp(FEN2, 'f6e7') == top_cp(FEN2),
      'captura no topo dos candidatos')
board = chess.Board(FEN2)
board.push_uci('f6e7')
check(not _quiet_promotion_threat(
    board, True, chess.Move.from_uci('f6e7')),
    'Beta 152 tambem nao duplica a captura')
# Espelho das pretas nos dois casos.
check(helper(chess.Board(FEN).mirror().fen(), 'e3e2', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'e3e2') == -580,
      'espelho vale -580')
check(helper(chess.Board(FEN2).mirror().fen(), 'f3e2', white=False),
      'espelho da captura dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'f3e2') == -580,
      'espelho da captura vale -580')
# Negativos: segundo controlador, outra peca fazendo a perna
# do rei ou a perna da deslizante, rei nas duas pernas.
check(not helper('k4K2/8/3nP2R/1b6/8/8/8/8 w - - 0 1', 'e6e7'),
      'segundo controlador nao dispara')
check(candidate_cp('k4K2/8/3nP2R/1b6/8/8/8/8 w - - 0 1',
                   'e6e7') == -50,
      'segundo controlador nao infla (-50, material parado)')
check(not helper('k4K2/8/3nP2R/8/B7/8/8/8 w - - 0 1', 'e6e7'),
      'outra peca defendendo a casa nao dispara aqui')
check(not helper('k4K2/8/3nP2R/2P5/8/8/8/8 w - - 0 1', 'e6e7'),
      'outra peca atacando o controlador nao dispara')
check(candidate_cp('k4K2/8/3nP2R/2P5/8/8/8/8 w - - 0 1',
                   'e6e7') == 380,
      'outra peca atacando o controlador nao infla aqui (380)')
check(not helper('k7/3K4/3nP2R/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'rei nas duas pernas nao dispara')
# Controlador defendido demais para a torre capturar com
# ganho: simplesmente fica controlando a casa.
check(not helper('k4K2/2p5/3nP2R/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'controlador defendido demais nao dispara')
check(candidate_cp('k4K2/2p5/3nP2R/8/8/8/8/8 w - - 0 1',
                   'e6e7') == 180,
      'controlador defendido nao infla (180, material parado)')
# Peao pousando na linha da deslizante continua bloqueando: a
# torre e1 nao passa a defender a casa e8.
check(not helper('k4K2/8/3nP3/8/8/8/8/4R3 w - - 0 1', 'e6e7'),
      'peao chegando ainda bloqueando nao dispara')
check(candidate_cp('k4K2/8/3nP3/8/8/8/8/4R3 w - - 0 1',
                   'e6e7') == 280,
      'ainda bloqueando nao infla (280)')
# Sem a perna do rei, casa de promocao ocupada e sem a perna
# da deslizante.
check(not helper('k7/8/3nP2R/8/8/8/8/K7 w - - 0 1', 'e6e7'),
      'sem a perna do rei nao dispara')
check(candidate_cp('k7/8/3nP2R/8/8/8/8/K7 w - - 0 1',
                   'e6e7') == 280,
      'sem a perna do rei nao infla (280)')
check(not helper('k3bK2/8/3nP2R/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'casa de promocao ocupada nao dispara')
check(not helper('k4K2/8/3nP3/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'sem a perna da deslizante nao dispara')
check(candidate_cp('k4K2/8/3nP3/8/8/8/8/8 w - - 0 1',
                   'e6e7') == -220,
      'sem a perna da deslizante nao infla (-220)')
# Peao que chega cravado fora da coluna (bispo g5 crava e7 no
# rei d8 pela diagonal); sem o bispo, a mesma captura dispara.
check(not helper('k2K4/4p3/3n1P1R/6b1/8/8/8/8 w - - 0 1', 'f6e7'),
      'peao chegando cravado fora da coluna nao dispara')
check(helper('k2K4/4p3/3n1P1R/8/8/8/8/8 w - - 0 1', 'f6e7'),
      'mesma captura sem a cravada dispara')
# Peao ja na setima desobstruindo e a Beta 178, nao esta;
# controlador rei segue fora.
check(not helper('k4K2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'peao ja na setima nao dispara aqui (Beta 178)')
check(candidate_cp('k4K2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1',
                   'c5c6') == 530,
      'caso da Beta 178 segue precificado por ela (530)')
check(not helper('5k2/4P3/3K4/8/8/1B6/8/8 w - - 0 1', 'b3a4'),
      'controlador rei nao dispara')
# Paravel: bispo h4 captura o peao que chegou, defendido pelo
# cavalo c6 (o rei nao recaptura casa defendida); dispara para
# precificar, mas vale o material apos a captura, sem o premio
# do dilema.
FEN3 = 'k4K2/8/2nnP2R/8/7b/8/8/8 w - - 0 1'
check(not helper(FEN3, 'e6e7'), 'paravel por captura defendida do peao nao dispara aqui (Beta 199: SEE do rei)')  # Beta 199: a recaptura do rei na casa defendida nao conta mais; o valor -470 segue pela SEE da Beta 145 abaixo
check(candidate_cp(FEN3, 'e6e7') == -470,
      'ameaca paravel nao infla (-470, sem premio do dilema)')
# Borda: xeque descoberto ja precificado, rei/peao movido
# promovendo, sem rei.
check(not helper('2k2K2/8/3nP2R/8/8/7B/8/8 w - - 0 1', 'e6e7'),
      'xeque ja precificado nao dispara')
check(not helper(FEN, 'f8g8'), 'rei movido nao dispara')
check(not helper('k4K2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'e7e8q'),
      'peao movido (promocao) nao dispara')
check(not helper('5K2/8/3nP2R/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'sem rei adversario nao dispara')
check(not helper('k7/8/3nP2R/8/8/8/8/8 w - - 0 1', 'e6e7'),
      'sem rei proprio nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada,
# was_en_passant verdadeiro, geometria de peao invalida
# (para tras, avanco duplo ate a setima, diagonal sem peao na
# origem), move None.
board = chess.Board('5Kk1/4P3/3n4/6R1/8/8/8/8 b - - 0 1')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('e6e7')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('e6e7')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('e6e7')),
    'sem pilha nao afirma a desobstrucao')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('e6e7'),
    was_en_passant=True),
    'was_en_passant verdadeiro nao dispara')
board.turn = chess.WHITE
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('e6e7')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('e7e6')),
    'geometria para tras nao dispara')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('e5e7')),
    'avanco duplo ate a setima nao dispara')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('d6e7')),
    'diagonal sem peao na origem nao dispara')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
    board, True, chess.Move(chess.E7, chess.E7)),
    'lance sem sair do lugar nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = (
    analysis
    ._quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat)
try:
    analysis._quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat = (
        real_threat)
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(179)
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
        result = (
            _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
                board, mover_is_white, move))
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
