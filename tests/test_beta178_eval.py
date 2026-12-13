"""Beta 178 (avaliacao/minerais): peao movido desobstruindo na
defesa cruzada da promocao com o rei na outra perna (limite
documentado das Betas 176 e 177: a desobstrucao com rei na
outra perna exigia peca movida que nao fosse peao, e a
desobstrucao de peao com rei na outra perna exigia a captura
en passant tirando o peao adversario da linha).

Antes: peao c5-c6 saia da diagonal do bispo a3, que passava a
atacar o cavalo d6 unico controlador da casa e8 do peao e7
defendida pelo rei f8, mas valia 210 (material parado); e
peao e5-e6 saia da diagonal do bispo b2, que passava a
defender a casa h8 do peao h7 com o rei g5 ja atacando o
controlador g6, idem 210. Agora o gatilho novo, por ultimo na
cadeia e com teto proprio de 2, precifica pelas respostas:
530 nas duas orientacoes (bloquear perde o controlador para o
rei ou para a deslizante, ficar perde ele para a outra perna
e fugir promove), no topo dos candidatos. Captura comum
desobstruindo e avanco duplo tambem disparam; espelhos das
pretas idem. Segundo controlador, outra peca fazendo a perna
do rei (desobstrucao da Beta 173) ou a perna da deslizante
(dilema preexistente), rei fazendo as duas pernas, controlador
defendido (o rei nao captura casa defendida), controlador
defendido demais, peao movido pendurado, peao movido pousando
ainda na linha, peao chegando a setima desobstruindo, peao da
setima cravado fora da coluna, casa de promocao ocupada,
captura en passant (Beta 177), sem a perna do rei, reis
adjacentes, xeque ja precificado e sem rei nao disparam;
ameaca paravel por captura do peao da setima e por
contra-xeque dispara para precificar, mas nao infla.
PRECISION_VERSION 43. Livro sem linhas novas; minerais sem
numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta178_eval.py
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
    _quiet_promotion_cross_pawn_clearance_king_leg_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 43')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_pawn_clearance_king_leg_threat(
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


# Deslizante desobstruida pelo peao movido ataca o
# controlador; o rei defende a casa de promocao.
FEN = 'k4K2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'c5c6'), 'peao desobstruindo com rei defendendo a casa dispara')
check(candidate_cp(FEN, 'c5c6') == 530,
      'lance precificado pela pior resposta (530, nao 210)')
check(candidate_cp(FEN, 'c5c6') == top_cp(FEN),
      'lance no topo dos candidatos')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Deslizante desobstruida defende a casa; o rei ataca o
# controlador.
FEN2 = 'k7/7P/6n1/4P1K1/8/8/1B6/8 w - - 0 1'
check(helper(FEN2, 'e5e6'), 'peao desobstruindo com rei atacando o controlador dispara')
check(candidate_cp(FEN2, 'e5e6') == 530,
      'outra orientacao precificada (530, nao 210)')
check(candidate_cp(FEN2, 'e5e6') == top_cp(FEN2),
      'outra orientacao no topo dos candidatos')
# Captura comum e avanco duplo tambem tiram o peao da linha.
check(helper('k4K2/4P3/1p1n4/2P5/8/B7/8/8 w - - 0 1', 'c5b6'),
      'captura comum desobstruindo dispara')
check(candidate_cp('k4K2/4P3/1p1n4/2P5/8/B7/8/8 w - - 0 1',
                   'c5b6') == 430,
      'captura comum precificada acima do material (430, nao 210)')
check(helper('k7/7P/6n1/6K1/8/8/1P6/B7 w - - 0 1', 'b2b4'),
      'avanco duplo desobstruindo dispara')
check(candidate_cp('k7/7P/6n1/6K1/8/8/1P6/B7 w - - 0 1',
                   'b2b4') == 530,
      'avanco duplo precificado (530, nao 210)')
# Espelho das pretas nas duas orientacoes.
check(helper(chess.Board(FEN).mirror().fen(), 'c4c3', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'c4c3') == -530,
      'espelho vale -530')
check(helper(chess.Board(FEN2).mirror().fen(), 'e4e3', white=False),
      'espelho da outra orientacao dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'e4e3') == -530,
      'espelho da outra orientacao vale -530')
# Negativos: segundo controlador nas duas orientacoes.
check(not helper('k4K2/4P1n1/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'segundo controlador nao dispara')
check(not helper('k7/6bP/6n1/4P1K1/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'segundo controlador (outra orientacao) nao dispara')
# Outra peca fazendo a perna do rei e a Beta 173, nao esta;
# terceira peca fazendo a perna da deslizante e dilema que ja
# existia antes do lance.
check(not helper('k4K2/4P3/3n4/2P4B/8/B7/8/8 w - - 0 1', 'c5c6'),
      'outra peca defendendo a casa nao dispara aqui')
check(not helper('k7/7P/6n1/4P1KP/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'outra peca atacando o controlador nao dispara aqui')
check(not helper('k4K2/4P3/3n4/2P1P3/8/B7/8/8 w - - 0 1', 'c5c6'),
      'terceira peca atacando o controlador nao dispara')
check(not helper('k7/6PP/6n1/4P1K1/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'terceira peca defendendo a casa nao dispara')
# Rei fazendo as duas pernas: dilema preexistente, sem merito.
check(not helper('k7/3KP3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'rei nas duas pernas nao dispara')
check(not helper('k7/6KP/6n1/4P3/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'rei nas duas pernas (outra orientacao) nao dispara')
# Controlador defendido: o rei nao captura casa defendida; e
# defendido demais para a deslizante capturar com ganho.
check(not helper('k7/7P/6n1/4P1K1/4b3/8/1B6/8 w - - 0 1', 'e5e6'),
      'controlador defendido nao dispara (rei nao captura)')
check(not helper('k4K2/2b1P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'controlador defendido demais nao dispara')
# Peao movido pendurado sem defesa nas duas orientacoes.
check(not helper('k4K2/1p2P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'peao movido pendurado nao dispara')
check(not helper('k7/3p3P/6n1/4P1K1/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'peao movido pendurado (outra orientacao) nao dispara')
# Peao movido pousando na linha da deslizante continua
# bloqueando: a torre c1 nao passa a atacar o controlador c7.
check(not helper('5K2/2n1P3/8/8/2P5/8/8/2R4k w - - 0 1', 'c4c5'),
      'peao movido ainda bloqueando nao dispara')
# Peao que chega a setima desobstruindo segue fora: o dilema
# seria do proprio peao que acabou de chegar, nao de um peao
# ja na setima (a ameaca de promocao da Beta 152 cobre o caso
# em que promover ja ganha; aqui nao ganha e vale o material).
check(not helper('5r1k/2K5/3P4/8/1B6/8/8/8 w - - 0 1', 'd6d7'),
      'peao chegando a setima desobstruindo nao dispara')
check(candidate_cp('5r1k/2K5/3P4/8/1B6/8/8/8 w - - 0 1',
                   'd6d7') == -70,
      'peao chegando a setima nao infla (-70, material parado)')
# Peao da setima cravado fora da coluna (torre a7 crava f7 no
# rei g7); sem a torre, a mesma desobstrucao dispara (a
# precificacao nao infla: o bispo controlador captura a
# deslizante na resposta).
check(not helper('8/r4PK1/3b4/2P5/8/B7/8/7k w - - 0 1', 'c5c6'),
      'peao da setima cravado fora da coluna nao dispara')
check(helper('8/5PK1/3b4/2P5/8/B7/8/7k w - - 0 1', 'c5c6'),
      'mesma desobstrucao sem a cravada dispara')
# Casa de promocao ocupada; captura en passant e a Beta 177,
# nao esta; sem a perna do rei.
check(not helper('k3bK2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'casa de promocao ocupada nao dispara')
check(not helper('k6r/7P/6n1/4P1K1/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'casa de promocao ocupada (outra orientacao) nao dispara')
check(not helper('k4K2/4P3/3n4/1Pp5/8/B7/8/8 w - c6 0 1', 'b5c6'),
      'captura en passant nao dispara aqui')
check(not helper('7k/4P3/3n4/2P5/8/B7/8/K7 w - - 0 1', 'c5c6'),
      'sem a perna do rei nao dispara')
check(candidate_cp('7k/4P3/3n4/2P5/8/B7/8/K7 w - - 0 1',
                   'c5c6') == 210,
      'sem a perna do rei o lance nao infla (210)')
check(not helper('7k/7P/6n1/4P3/8/8/1B6/K7 w - - 0 1', 'e5e6'),
      'sem a perna do rei (outra orientacao) nao dispara')
# Paravel: bispo h4 captura o peao da setima na resposta;
# dispara para precificar, mas vale o material, sem o premio
# do dilema.
FEN3 = 'k4K2/4P3/3n4/2P5/7b/B7/8/8 w - - 0 1'
check(helper(FEN3, 'c5c6'), 'paravel por captura do peao da setima dispara')
check(candidate_cp(FEN3, 'c5c6') == -120,
      'ameaca paravel nao infla (-120, material parado)')
# Paravel por contra-xeque tambem nao infla: cavalo f6-e4 da
# xeque no rei g5 e a precificacao fica no material.
check(helper('7k/4P3/5n2/1P4K1/B7/8/8/8 w - - 0 1', 'b5b6'),
      'paravel por contra-xeque dispara o gatilho')
check(candidate_cp('7k/4P3/5n2/1P4K1/B7/8/8/8 w - - 0 1',
                   'b5b6') == 210,
      'contra-xeque nao infla (210)')
# Borda: xeque descoberto ja precificado, rei/peao movido
# promovendo, sem rei.
check(not helper('1k3K2/4P3/3n4/2P5/8/B7/8/1R6 w - - 0 1', 'c5c6'),
      'xeque ja precificado nao dispara')
check(not helper(FEN, 'f8g8'), 'rei movido nao dispara')
check(not helper(FEN, 'e7e8q'), 'peao movido (promocao) nao dispara')
check(not helper('5K2/4P3/3n4/2P5/8/B7/8/8 w - - 0 1', 'c5c6'),
      'sem rei adversario nao dispara')
check(not helper('k7/7P/6n1/4P3/8/8/1B6/8 w - - 0 1', 'e5e6'),
      'sem rei proprio nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada,
# was_en_passant verdadeiro, geometria de peao invalida
# (para tras, avanco duplo fora da casa inicial, diagonal
# para casa vazia sem ser en passant), move None.
board = chess.Board('5Kk1/4P3/2Pn4/8/8/B7/8/8 b - - 0 1')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('c5c6')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('c5c6')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('c5c6')),
    'sem pilha nao afirma a desobstrucao')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('c5c6'),
    was_en_passant=True),
    'was_en_passant verdadeiro nao dispara')
board.turn = chess.WHITE
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('c5c6')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('c6c5')),
    'geometria para tras nao dispara')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('c4c6')),
    'avanco duplo fora da casa inicial nao dispara')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('b5c6')),
    'diagonal para casa vazia nao dispara')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_cross_pawn_clearance_king_leg_threat(
    board, True, chess.Move(chess.C6, chess.C6)),
    'lance sem sair do lugar nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = (
    analysis._quiet_promotion_cross_pawn_clearance_king_leg_threat)
try:
    analysis._quiet_promotion_cross_pawn_clearance_king_leg_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_cross_pawn_clearance_king_leg_threat = (
        real_threat)
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(178)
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
            _quiet_promotion_cross_pawn_clearance_king_leg_threat(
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
