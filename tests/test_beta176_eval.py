"""Beta 176 (avaliacao/minerais): desobstrucao na defesa
cruzada da promocao com o rei na outra perna (limite
documentado das Betas 173 e 175: a desobstrucao exigia outra
perna de peca/peao, e a outra perna de rei exigia a propria
peca movida fazendo a perna nova).

Antes: cavalo b7-a5 saia da fileira da torre a7, que passava
a atacar o cavalo c7 unico controlador da casa e8 do peao e7
defendida pelo rei f7, mas valia 1120 (material parado); e
cavalo b8-a6 saia da fileira da torre a8, que passava a
defender a casa d8 do peao d7 com o rei d6 ja atacando o
controlador e6, idem 930. Agora o gatilho novo, por ultimo
na cadeia e com teto proprio de 2, precifica pelas respostas:
1440 (bloquear e8 perde o controlador para o rei, ficar
perde ele para a torre e fugir promove) e 1250 (bloquear d8
perde o controlador para a torre, ficar perde ele para o rei
e fugir promove), no topo dos candidatos. Espelhos das
pretas idem. Segundo controlador, outra peca fazendo a perna
do rei (desobstrucao da Beta 173) ou a perna da deslizante
(dilema preexistente), rei fazendo as duas pernas,
controlador defendido (o rei nao captura casa defendida),
controlador defendido demais, peca movida pendurada ou
fazendo perna (Beta 175), deslizante cravada fora da linha,
peao da setima cravado fora da coluna, casa de promocao
ocupada, perna preexistente, sem a perna do rei, reis
adjacentes, roque, en passant, rei/peao movido, controlador
rei e xeque nao disparam; ameaca paravel por contra-xeque e
por contra-captura dispara para precificar, mas nao infla.
PRECISION_VERSION segue 40 aqui: a integracao da beta sobe
para 41. Livro sem linhas novas; minerais sem numeros/sem
sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta176_eval.py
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
    _quiet_promotion_cross_clearance_king_leg_threat)

# A integracao da Beta 176 sobe a precisao para 41; nesta
# frente so se exige que ela nao volte atras da Beta 175.
check(PRECISION_VERSION == 87, 'PRECISION_VERSION 40 (sobe na integracao)')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_clearance_king_leg_threat(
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


# Deslizante desobstruida ataca o controlador; o rei defende
# a casa de promocao.
FEN = '8/RNn1PK2/2N5/2P5/1P6/8/8/7k w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'b7a5'), 'desobstrucao com rei defendendo a casa dispara')
check(candidate_cp(FEN, 'b7a5') == 1440,
      'lance precificado pela pior resposta (1440, nao 1120)')
check(candidate_cp(FEN, 'b7a5') == top_cp(FEN),
      'lance no topo dos candidatos')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Capturar desobstruindo tambem dispara e precifica.
check(helper('8/RNn1PK2/2N5/p1P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'captura desobstruindo dispara')
check(candidate_cp('8/RNn1PK2/2N5/p1P5/1P6/8/8/7k w - - 0 1',
                   'b7a5') == 1440,
      'captura desobstruindo precifica (1440)')
# Deslizante desobstruida defende a casa; o rei ataca o
# controlador.
FEN2 = 'RN6/1B1P4/3Kn3/8/8/8/8/6k1 w - - 0 1'
check(helper(FEN2, 'b8a6'), 'desobstrucao com rei atacando o controlador dispara')
check(candidate_cp(FEN2, 'b8a6') == 1250,
      'outra orientacao precificada (1250, nao 930)')
check(candidate_cp(FEN2, 'b8a6') == top_cp(FEN2),
      'outra orientacao no topo dos candidatos')
check(helper('RN6/1B1P4/p2Kn3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'captura desobstruindo (outra orientacao) dispara')
check(candidate_cp('RN6/1B1P4/p2Kn3/8/8/8/8/6k1 w - - 0 1',
                   'b8a6') == 1250,
      'captura desobstruindo (outra orientacao) precifica (1250)')
# Espelho das pretas nas duas orientacoes.
check(helper(chess.Board(FEN).mirror().fen(), 'b2a4', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'b2a4') == -1440,
      'espelho vale -1440')
check(helper(chess.Board(FEN2).mirror().fen(), 'b1a3', white=False),
      'espelho da outra orientacao dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'b1a3') == -1250,
      'espelho da outra orientacao vale -1250')
# Negativos: segundo controlador nas duas orientacoes.
check(not helper('8/RNn1PKn1/2N5/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'segundo controlador nao dispara')
check(not helper('RN5r/1B1P4/3Kn3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'segundo controlador (outra orientacao) nao dispara')
# Outra peca fazendo a perna do rei e a Beta 173, nao esta;
# terceira peca fazendo a perna da deslizante e dilema que ja
# existia antes do lance.
check(not helper('8/RNn1PK2/2NN4/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'outra peca defendendo a casa nao dispara aqui')
check(not helper('RN6/1B1P4/3Kn3/5P2/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'outra peca atacando o controlador nao dispara aqui')
check(not helper('8/RNn1PK2/2N5/2P1B3/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'terceira peca atacando o controlador nao dispara')
check(not helper('RN6/1B1P4/3Kn3/B7/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'terceira peca defendendo a casa nao dispara')
# Rei fazendo as duas pernas: dilema preexistente, sem merito.
check(not helper('8/RNnKP3/2N5/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'rei nas duas pernas nao dispara')
check(not helper('RN6/1B1PK3/4n3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'rei nas duas pernas (outra orientacao) nao dispara')
# Controlador defendido: o rei nao captura casa defendida; e
# defendido demais para a deslizante capturar com ganho.
check(not helper('RN6/1B1P1b2/3Kn3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'controlador defendido nao dispara (rei nao captura)')
check(not helper('1b6/RNn1PK2/2N5/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'controlador defendido demais nao dispara')
# Peca movida pendurada sem defesa nas duas orientacoes
# (deslizante e bispo; o destino nao e defendido por ela).
check(not helper('8/2n1PK2/1N6/Bp6/8/8/8/7k w - - 0 1', 'b6a4'),
      'peca movida pendurada nao dispara')
check(not helper('7k/3P4/1N1Kn3/Bp6/8/8/8/8 w - - 0 1', 'b6a4'),
      'peca movida pendurada (outra orientacao) nao dispara')
# Peca movida fazendo perna e a Beta 175, nao esta.
check(not helper(FEN, 'b7d6'), 'movida fazendo perna nao dispara aqui')
check(not helper(FEN2, 'b8c6'),
      'movida fazendo perna (outra orientacao) nao dispara aqui')
# Deslizante cravada fora da linha da perna (bispo a2 crava a
# torre c4 no rei f7); sem o bispo, a mesma desobstrucao
# dispara e precifica.
check(not helper('8/2n1PK2/2N5/8/2R5/8/b7/7k w - - 0 1', 'c6a5'),
      'deslizante cravada fora da linha nao dispara')
check(helper('8/2n1PK2/2N5/8/2R5/8/8/7k w - - 0 1', 'c6a5'),
      'mesma desobstrucao sem a cravada dispara')
check(candidate_cp('8/2n1PK2/2N5/8/2R5/8/8/7k w - - 0 1',
                   'c6a5') == 600,
      'mesma desobstrucao sem a cravada precifica (600)')
# Peao da setima cravado fora da coluna (bispo e8 crava d7 no
# rei c6); casa ocupada; perna preexistente; sem a outra
# perna; controlador rei.
check(not helper('RN2b3/1B1P4/1bK5/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'peao da setima cravado fora da coluna nao dispara')
check(not helper('4R3/RNn1PK2/2N5/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'casa de promocao ocupada nao dispara')
check(not helper('RN1R4/1B1P4/3Kn3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'casa de promocao ocupada (outra orientacao) nao dispara')
check(not helper('8/R1n1PK2/8/8/1N6/8/8/7k w - - 0 1', 'b4c2'),
      'perna preexistente nao dispara')
check(not helper('R7/1B1P4/1N1Kn3/8/8/8/8/6k1 w - - 0 1', 'b6a4'),
      'perna preexistente (outra orientacao) nao dispara')
check(not helper('8/RNn1P2K/2N5/2P5/1P6/8/8/7k w - - 0 1', 'b7a5'),
      'sem a perna do rei nao dispara')
check(candidate_cp('8/RNn1P2K/2N5/2P5/1P6/8/8/7k w - - 0 1',
                   'b7a5') == 1120,
      'sem a perna do rei o lance nao infla (1120)')
check(not helper('RN6/1B1P4/4n3/8/K7/8/8/6k1 w - - 0 1', 'b8a6'),
      'sem a perna do rei (outra orientacao) nao dispara')
check(not helper('3k4/RN2PK2/2N5/2P5/1P6/8/8/8 w - - 0 1', 'b7a5'),
      'controlador rei nao dispara')
# Paravel: torre d1 responde com contra-xeque em f1 (ou
# defendendo a casa em d7); dispara para precificar, mas vale
# o material, sem o premio do dilema.
FEN3 = '8/RNn1PK2/2N5/2P5/1P6/8/8/3r3k w - - 0 1'
check(helper(FEN3, 'b7a5'), 'paravel por contra-xeque dispara o gatilho')
check(candidate_cp(FEN3, 'b7a5') == 620,
      'ameaca paravel nao infla (620)')
# Paravel por contra-captura da peca movida defendida tambem
# nao infla: torre a1 captura a6 e a precificacao fica no
# material.
check(helper('RN6/1B1P4/3Kn3/8/8/8/8/r5k1 w - - 0 1', 'b8a6'),
      'paravel por contra-captura dispara o gatilho')
check(candidate_cp('RN6/1B1P4/3Kn3/8/8/8/8/r5k1 w - - 0 1',
                   'b8a6') == 430,
      'contra-captura da movida nao infla (430)')
# Borda: xeque descoberto ja precificado, roque, en passant,
# rei/peao movido, sem rei.
check(not helper('RN5k/1B1P4/3Kn3/8/8/8/8/8 w - - 0 1', 'b8a6'),
      'xeque ja precificado nao dispara')
check(not helper('7k/RNn1P3/2N5/2P5/1P6/8/8/4K2R w K - 0 1', 'e1g1'),
      'roque nao dispara')
check(not helper('8/RNn1PK2/8/1Pp5/8/8/8/7k w - c6 0 1', 'b5c6'),
      'en passant nao dispara')
check(not helper(FEN, 'f7f8'), 'rei movido nao dispara')
check(not helper(FEN, 'e7e8q'), 'peao movido (promocao) nao dispara')
check(not helper('8/RNn1PK2/2N5/2P5/1P6/8/8/8 w - - 0 1', 'b7a5'),
      'sem rei adversario nao dispara')
check(not helper('RN6/1B1P4/4n3/8/8/8/8/6k1 w - - 0 1', 'b8a6'),
      'sem rei proprio nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada, move None.
board = chess.Board('8/R1n1PKk1/2N5/2P5/1P6/8/8/8 b - - 0 1')
check(not _quiet_promotion_cross_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('b7a5')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('b7a5')
check(not _quiet_promotion_cross_clearance_king_leg_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('b7a5')),
    'sem pilha nao afirma a desobstrucao')
board.turn = chess.WHITE
check(not _quiet_promotion_cross_clearance_king_leg_threat(
    board, True, chess.Move.from_uci('b7a5')),
    'vez errada nao dispara')
check(not _quiet_promotion_cross_clearance_king_leg_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_cross_clearance_king_leg_threat(
    board, True, chess.Move(chess.A5, chess.A5)),
    'lance sem sair do lugar nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = analysis._quiet_promotion_cross_clearance_king_leg_threat
try:
    analysis._quiet_promotion_cross_clearance_king_leg_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_cross_clearance_king_leg_threat = real_threat
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(176)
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
        result = _quiet_promotion_cross_clearance_king_leg_threat(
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
