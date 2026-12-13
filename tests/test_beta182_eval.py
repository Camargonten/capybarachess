"""Beta 182 (avaliacao/minerais): peao movido defendendo a casa
de promocao com o rei adversario como unico controlador (limite
documentado das Betas 180/181: peao movido defendendo a casa
seguia fora, pois o defensor estaria ele mesmo na setima).

Antes: peao c6 capturando d7 passava a defender e8, casa do
peao e7 controlada so pelo rei f7 e com o peao defendido pelo
rei d6, mas valia 210 (material parado), pois a promocao do
proprio peao movido (d8) esta controlada pelo cavalo e6 e a
Beta 152 nao precificava; avanco d6-d7 defendendo e8 com o
peao e7 defendido pelo bispo b4 idem 210. Agora o gatilho
novo, por ultimo na cadeia (depois da Beta 181) e com teto
proprio de 2, precifica pelas respostas: 680 e 910 (o rei
adversario nao captura a dama promovida em casa defendida pelo
peao, nao bloqueia a casa defendida e nao captura o peao
defendido; a pior resposta e contra-captura/contra-ataque, que
a precificacao desconta), no topo dos candidatos; espelhos das
pretas idem -680 e -910. Nao duplica a Beta 152 (guarda
explicita: se a promocao do peao movido ja ganhava, quem
precifica e ela), nem as Betas 180/181 (la a defensora movida
nao e o peao). Segundo controlador, outra defensora da casa,
casa de promocao ocupada, sem controlador, controlador que nao
e rei com uma perna so, capturar o segundo controlador
pousando na defesa, peao defensor cravado fora da linha, peao
defensor ou peao vizinho pendurados sem defesa, defesa nova
por desobstrucao, en passant, roque, xeque ja precificado e
sem rei nao disparam; ameaca paravel por cavalo que captura o
peao vizinho defendido dispara para precificar, mas nao infla.
PRECISION_VERSION 47. Livro sem linhas novas; minerais sem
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
    _quiet_promotion_king_controller_pawn_defense_threat,
    _quiet_promotion_threat)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 47')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_promotion_king_controller_pawn_defense_threat(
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


# Captura pousando na defesa: o peao vizinho ja estava na
# setima e a promocao do peao movido esta parada (cavalo e6
# controla d8), entao a Beta 152 nao precifica.
FEN = '8/3pPk2/2PKn3/8/8/8/2B5/8 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('c6d7')
check(not _quiet_promotion_threat(
    board, True, chess.Move.from_uci('c6d7')),
    'promocao do peao movido parada: Beta 152 nao dispara')
check(helper(FEN, 'c6d7'), 'captura defendendo a casa dispara')
check(candidate_cp(FEN, 'c6d7') == 680,
      'captura precificada pela pior resposta (680, nao 210)')
check(candidate_cp(FEN, 'c6d7') == top_cp(FEN),
      'captura no topo dos candidatos')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')
# Avanco defendendo a casa idem, peao vizinho defendido pelo
# bispo b4.
FEN2 = '8/4Pk2/3Pn3/8/1B6/8/8/K7 w - - 0 1'
check(helper(FEN2, 'd6d7'), 'avanco defendendo a casa dispara')
check(candidate_cp(FEN2, 'd6d7') == 910,
      'avanco precificado acima do material (910, nao 210)')
check(candidate_cp(FEN2, 'd6d7') == top_cp(FEN2),
      'avanco no topo dos candidatos')
# Espelhos das pretas nos casos principais.
check(helper(chess.Board(FEN).mirror().fen(), 'c3d2', white=False),
      'espelho das pretas dispara')
check(candidate_cp(chess.Board(FEN).mirror().fen(), 'c3d2') == -680,
      'espelho vale -680')
check(helper(chess.Board(FEN2).mirror().fen(), 'd3d2', white=False),
      'espelho do avanco dispara')
check(candidate_cp(chess.Board(FEN2).mirror().fen(), 'd3d2') == -910,
      'espelho do avanco vale -910')
# Sem o cavalo que para a promocao propria, quem precifica e a
# Beta 152: este gatilho nao duplica o premio.
FEN3 = '8/4Pk2/3P4/8/8/8/8/K3R3 w - - 0 1'
check(not helper(FEN3, 'd6d7'),
      'promocao propria ganhando nao dispara aqui (Beta 152)')
check(candidate_cp(FEN3, 'd6d7') == 1500,
      'Beta 152 segue precificando o caso dela (1500)')
# Negativos: segundo controlador, outra defensora da casa
# (promocao ja imparavel) e casa de promocao ocupada.
check(not helper('8/3pPkn1/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'segundo controlador nao dispara')
check(candidate_cp('8/3pPkn1/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == -110,
      'segundo controlador nao infla (-110, material parado)')
check(not helper('8/2NpPk2/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'outra defensora da casa nao dispara')
check(candidate_cp('8/2NpPk2/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == 530,
      'outra defensora nao infla aqui (530, material parado)')
check(not helper('4r3/3pPk2/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'casa de promocao ocupada nao dispara')
check(candidate_cp('4r3/3pPk2/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == -390,
      'casa ocupada nao infla (-390)')
# Sem controlador e controlador que nao e rei com uma perna so
# seguem fora.
check(not helper('k7/3pP3/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'sem controlador nao dispara')
check(candidate_cp('k7/3pP3/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == 210,
      'sem controlador nao infla aqui (210)')
check(not helper('k7/3pP1n1/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'controlador nao rei com uma perna so nao dispara')
check(candidate_cp('k7/3pP1n1/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == -110,
      'controlador nao rei nao infla aqui (-110)')
# Capturar o segundo controlador pousando na defesa segue
# fora: o bispo d7 tambem controlava e8 antes da captura.
check(not helper('8/3bPk2/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'capturar o segundo controlador nao dispara')
check(candidate_cp('8/3bPk2/2PKn3/8/8/8/2B5/8 w - - 0 1',
                   'c6d7') == 210,
      'capturar o segundo controlador nao infla aqui (210)')
# Peao defensor cravado fora da linha (bispo e6 crava d7 no rei
# c8; sem o bispo, a mesma defesa dispara).
check(not helper('2K5/1n1pPk2/2P1b3/8/8/8/2B5/4R3 w - - 0 1',
                 'c6d7'),
      'peao defensor cravado nao dispara')
check(candidate_cp('2K5/1n1pPk2/2P1b3/8/8/8/2B5/4R3 w - - 0 1',
                   'c6d7') == 280,
      'peao defensor cravado nao infla aqui (280)')
check(helper('2K5/1n1pPk2/2P5/8/8/8/2B5/4R3 w - - 0 1', 'c6d7'),
      'mesma defesa sem a cravada dispara')
# Peao defensor pendurado sem defesa (cavalo c5 ataca d7) e
# peao vizinho pendurado sem defesa nao disparam.
check(not helper('8/3pPk2/2P1n3/2n5/1B6/8/2B5/K7 w - - 0 1',
                 'c6d7'),
      'peao defensor pendurado nao dispara')
check(candidate_cp('8/3pPk2/2P1n3/2n5/1B6/8/2B5/K7 w - - 0 1',
                   'c6d7') == 120,  # Beta 254: cp 120, nao contagem de casos (repin revertido)
      'peao defensor pendurado nao infla (120)')
check(helper('8/3pPk2/2P1n3/8/1B6/8/2B5/K7 w - - 0 1', 'c6d7'),
      'mesma defesa sem o atacante dispara')
check(not helper('8/3pPk2/2P1n3/8/8/8/2B5/K7 w - - 0 1', 'c6d7'),
      'peao vizinho pendurado nao dispara')
check(candidate_cp('8/3pPk2/2P1n3/8/8/8/2B5/K7 w - - 0 1',
                   'c6d7') == 110,
      'peao vizinho pendurado nao infla (110)')
# Defesa nova por desobstrucao segue fora deste gatilho (a
# torre sai da frente do bispo a4, que passa a defender e8).
check(not helper('8/4Pk2/2R1n3/8/B7/8/8/K3R3 w - - 0 1', 'c6a6'),
      'defesa por desobstrucao nao dispara aqui')
# Paravel: cavalo g6 captura o peao vizinho defendido pelo rei
# e a recaptura nao compensa na pior resposta; dispara para
# precificar, mas nao infla.
FEN4 = '8/3pPk2/2PKn1n1/8/8/8/2B5/8 w - - 0 1'
check(not helper(FEN4, 'c6d7'), 'paravel por captura do peao nao dispara aqui (Beta 199: SEE do rei)')  # Beta 199: idem Beta 179; valor -210 abaixo intacto
check(candidate_cp(FEN4, 'c6d7') == -210,
      'ameaca paravel nao infla (-210, abaixo do material -110)')
# Borda: en passant, roque, xeque ja precificado, sem rei, rei
# duplicado.
check(not helper('8/4Pk2/8/3pP3/8/8/8/K3R3 w - d6 0 1', 'e5d6'),
      'en passant nao dispara')
check(not helper('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1g1'),
      'roque nao dispara')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    chess.Board('8/3PPk2/r2Kn3/8/8/8/2B5/8 b - - 0 1'),
    True, chess.Move.from_uci('c6d7')),
    'xeque ja precificado nao dispara')
check(not helper('8/3pP3/2PKn3/8/8/8/2B5/8 w - - 0 1', 'c6d7'),
      'sem rei adversario nao dispara')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    chess.Board('8/3PPk2/4n3/8/8/8/2B5/8 b - - 0 1'),
    True, chess.Move.from_uci('c6d7')),
    'sem rei proprio nao dispara')
check(not helper('8/3pPk2/2PKn3/8/8/8/2B5/K7 w - - 0 1', 'c6d7'),
      'rei duplicado nao dispara')
# Dado podre: reis adjacentes, sem pilha, vez errada, move
# None, lance sem sair do lugar, promocao no lance movido.
board = chess.Board('8/3PPk2/4Kn2/8/8/8/2B5/8 b - - 0 1')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    board, True, chess.Move.from_uci('c6d7')),
    'reis adjacentes nao dispara')
board = chess.Board(FEN)
board.push_uci('c6d7')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    chess.Board(board.fen()), True, chess.Move.from_uci('c6d7')),
    'sem pilha nao afirma a estrutura anterior')
board.turn = chess.WHITE
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    board, True, chess.Move.from_uci('c6d7')),
    'vez errada nao dispara')
board.turn = chess.BLACK
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    board, True, None),
    'move None nao dispara')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    board, True, chess.Move(chess.D7, chess.D7)),
    'lance sem sair do lugar nao dispara')
check(not _quiet_promotion_king_controller_pawn_defense_threat(
    board, True, chess.Move.from_uci('d7d8q')),
    'promocao no lance movido nao dispara')
# Teto proprio: no maximo 2 precificacoes por posicao.
calls = []
real_threat = (
    analysis._quiet_promotion_king_controller_pawn_defense_threat)
try:
    analysis._quiet_promotion_king_controller_pawn_defense_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_promotion_king_controller_pawn_defense_threat = (
        real_threat)
check(len(calls) == 2, 'teto proprio precifica no maximo 2')
# Fuzz: helper estavel, heuristica nao altera o tabuleiro.
rng = random.Random(182)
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
        result = _quiet_promotion_king_controller_pawn_defense_threat(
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
