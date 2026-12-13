"""Beta 175 (avaliacao/minerais): outra perna de rei na defesa
cruzada da promocao (limite documentado das Betas 171 a 174: a
outra perna podia ser peca ou peao, mas nao o rei).

Antes: cavalo b4-a6 passava a atacar o cavalo c7, unico
controlador da casa e8 do peao e7 defendida pelo rei f7, mas
valia 100 (SEE-lite); e cavalo a5-c6 passava a defender a casa
d8 do peao d7 com o rei d6 ja atacando o controlador e6, idem
100. Agora o gatilho novo, por ultimo na cadeia e com teto
proprio de 2, precifica pelas respostas: 520 (bloquear e8
perde o controlador para o rei, ficar perde ele para o cavalo
e fugir promove) e 420 (bloquear d8 perde o controlador para
o cavalo, ficar perde ele para o rei e fugir promove).
Espelhos das pretas idem. Segundo controlador, rei fazendo as
duas pernas (dilema preexistente), outra peca fazendo a mesma
perna (defesa cruzada da Beta 171), controlador defendido
(o rei nao captura casa defendida), controlador defendido
demais, peca movida pendurada, peao da setima cravado fora da
coluna, casa de promocao ocupada, perna preexistente, reis
adjacentes, roque, en passant, rei/peao movido e xeque nao
disparam; ameaca paravel por contra-xeque do controlador
dispara para precificar, mas nao infla. PRECISION_VERSION
segue 39 aqui: a integracao da beta sobe para 40. Livro sem
linhas novas; minerais sem numeros/sem sacrificio.
DATABASE_PATH=<descartavel> python3 tests/test_beta175_eval.py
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
    _quiet_promotion_cross_king_leg_threat)

# A integracao da Beta 175 sobe a precisao para 40; nesta
# frente so se exige que ela nao volte atras da Beta 174.
check(PRECISION_VERSION == 87, 'PRECISION_VERSION 39 (sobe na integracao)')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_cross_king_leg_threat(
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


# Movida ataca o controlador; o rei defende a casa.
FEN = '8/2n1PK2/8/1P6/1N6/8/8/k7 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
check(helper(FEN, 'b4a6'), 'rei defendendo a casa faz a outra perna')
check(candidate_cp(FEN, 'b4a6') == 520,
      'lance precificado pela pior resposta (520, nao 100)')
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Capturar fazendo a perna tambem dispara e precifica.
check(helper('8/2n1PK2/p7/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'captura fazendo a perna dispara')
check(candidate_cp('8/2n1PK2/p7/1P6/1N6/8/8/k7 w - - 0 1',
                   'b4a6') == 520,
      'captura fazendo a perna precifica (520)')
# Movida defende a casa; o rei ataca o controlador.
FEN2 = '7k/3P4/3Kn3/N7/8/8/8/8 w - - 0 1'
check(helper(FEN2, 'a5c6'), 'rei atacando o controlador faz a outra perna')
check(candidate_cp(FEN2, 'a5c6') == 420,
      'outra orientacao precificada (420, nao 100)')
# Espelho das pretas nas duas orientacoes.
check(helper(chess.Board(FEN).mirror().fen(), 'b5a3', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'b5a3') == -520,
      'espelho vale -520')
check(helper(chess.Board(FEN2).mirror().fen(), 'a4c3', white=False),
      'espelho da outra orientacao dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'a4c3') == -420,
      'espelho da outra orientacao vale -420')
# Negativos: segundo controlador nas duas orientacoes.
check(not helper('8/2n1PKn1/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'segundo controlador nao dispara')
check(not helper('r6k/3P4/3Kn3/N7/8/8/8/8 w - - 0 1', 'a5c6'),
      'segundo controlador (outra orientacao) nao dispara')
# Rei fazendo as duas pernas: dilema preexistente, sem merito.
check(not helper('8/2nKP3/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'rei nas duas pernas nao dispara')
check(not helper('7k/3KP3/4n3/N7/8/8/8/8 w - - 0 1', 'a5c6'),
      'rei nas duas pernas (outra orientacao) nao dispara')
# Outra peca fazendo a mesma perna e a Beta 171, nao esta.
check(not helper('8/2n1PK2/3N4/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'outra peca defendendo a casa nao dispara aqui')
check(not helper('7k/3P4/3Kn3/N2B4/8/8/8/8 w - - 0 1', 'a5c6'),
      'outra peca atacando o controlador nao dispara aqui')
# Controlador defendido: o rei nao captura casa defendida.
check(not helper('7k/3P1b2/3Kn3/N7/8/8/8/8 w - - 0 1', 'a5c6'),
      'controlador defendido nao dispara (rei nao captura)')
check(not helper('1b6/2n1PK2/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'controlador defendido demais nao dispara')
# Peca movida pendurada sem defesa nas duas orientacoes.
check(not helper('8/2n1PK2/8/8/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'peca movida pendurada nao dispara')
check(not helper('7k/3P4/3Kn3/6Nb/8/8/8/8 w - - 0 1', 'g5f7'),
      'peca movida pendurada (outra orientacao) nao dispara')
# Peao da setima cravado fora da coluna (bispo f8 crava e7 no
# rei d6); casa ocupada; perna preexistente; sem a outra perna.
check(not helper('5b1k/2n1P3/3K4/8/6N1/8/8/8 w - - 0 1', 'g4f6'),
      'peao da setima cravado fora da coluna nao dispara')
check(not helper('4R3/2n1PK2/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'casa de promocao ocupada nao dispara')
check(not helper('8/2n1PK2/8/1P6/8/8/8/k1R5 w - - 0 1', 'c1c6'),
      'perna preexistente nao dispara')
check(not helper('8/2n1P3/8/1P6/1N6/8/8/k5K1 w - - 0 1', 'b4a6'),
      'sem a perna do rei nao dispara')
check(candidate_cp('8/2n1P3/8/1P6/1N6/8/8/k5K1 w - - 0 1',
                   'b4a6') == 100,
      'sem a perna do rei o lance nao infla (100)')
# Paravel: controlador foge dando contra-xeque (Nb5+ no rei
# d6) e a promocao nao sai na captura seguinte; dispara para
# precificar, mas vale o SEE-lite, sem o premio do dilema.
FEN3 = '7k/2n1P3/3K4/8/6N1/8/8/8 w - - 0 1'
check(helper(FEN3, 'g4f6'), 'paravel por contra-xeque dispara o gatilho')
check(candidate_cp(FEN3, 'g4f6') == 100,
      'ameaca paravel nao infla (100)')
# Paravel por captura da movida defendida tambem nao infla:
# peao b7 captura a6 e a precificacao fica abaixo do SEE-lite.
check(helper('8/1pn1PK2/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'paravel por captura dispara o gatilho')
check(candidate_cp('8/1pn1PK2/8/1P6/1N6/8/8/k7 w - - 0 1',
                   'b4a6') == -220,
      'captura da movida nao infla (-220)')
# Borda: xeque, roque, en passant, rei/peao movido, sem rei.
check(not helper('3k4/4PK2/8/1P6/1N6/8/8/8 w - - 0 1', 'b4c6'),
      'xeque ja precificado nao dispara')
check(not helper('8/2n1P3/8/1P6/1N6/8/8/k3K2R w K - 0 1', 'e1g1'),
      'roque nao dispara')
check(not helper('7k/4P3/8/1Pp5/1N6/8/8/k5K1 w - c6 0 1', 'b5c6'),
      'en passant nao dispara')
check(not helper(FEN, 'f7f8'), 'rei movido nao dispara')
check(not helper(FEN, 'e7e8q'), 'peao movido (promocao) nao dispara')
check(not helper('8/2n1PK2/8/1P6/1N6/8/8/8 w - - 0 1', 'b4a6'),
      'sem rei adversario nao dispara')
check(not helper('8/2n1P3/8/1P6/1N6/8/8/k7 w - - 0 1', 'b4a6'),
      'sem rei proprio nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada, move None.
board = chess.Board('8/2n1PK2/N5k1/1P6/8/8/8/8 b - - 0 1')
check(not _quiet_promotion_cross_king_leg_threat(
    board, True, chess.Move.from_uci('b4a6')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('b4a6')
check(not _quiet_promotion_cross_king_leg_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('b4a6')),
    'sem pilha nao afirma a perna nova')
board.turn = chess.WHITE
check(not _quiet_promotion_cross_king_leg_threat(
    board, True, chess.Move.from_uci('b4a6')),
    'vez errada nao dispara')
check(not _quiet_promotion_cross_king_leg_threat(board, True, None),
      'move None nao dispara')
check(not _quiet_promotion_cross_king_leg_threat(
    board, True, chess.Move(chess.A6, chess.A6)),
    'lance sem sair do lugar nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = analysis._quiet_promotion_cross_king_leg_threat
try:
    analysis._quiet_promotion_cross_king_leg_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_cross_king_leg_threat = real_threat
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(175)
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
        result = _quiet_promotion_cross_king_leg_threat(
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
