"""Beta 186 (avaliacao/minerais): remocao do defensor unico com
o rei adversario como unico recapturador e a peca movida
defendida, limite documentado da Beta 160 (e da SEE-lite da
Beta 148).

Antes: bispo captura o cavalo unico defensor da torre atacada
pela dama, pousando defendido por peao e com o rei adversario
como unico atacante da casa; o SEE-lite contava o rei como
recapturador e o lance valia a troca empatada (ganho 0), embora
o rei nao possa recapturar casa defendida e a torre caia se nao
fugir. Agora o gatilho novo, por ultimo na cadeia (depois da
Beta 185) e com teto proprio de 2, precifica pelas respostas:
530 no topo dos candidatos da casa (o peao g4 defende a dama de
Rxh5 e a torre so escapa perdendo o cavalo limpo); espelho das
pretas idem -530. Nao duplica a Beta 160 (la ha recapturador que
nao e o rei; aqui so o rei ataca a casa e esta impedido pela
defesa), nem a captura comum sem recapturador (rei longe: o
SEE-lite ja paga o cavalo cheio e o gatilho nao dispara). Nao
dispara sem captura, sem defesa da peca movida (rei recaptura
legal), com recapturador que nao e o rei (territorio da Beta
160), com segundo defensor da torre, nem com a torre ainda
defendida. Ameaça paravel (sem o peao g4, a torre captura a dama
em h5) dispara para precificar, mas nao infla (-70, abaixo do
material parado). PRECISION_VERSION 51. Livro sem linhas novas;
minerais sem numeros/sem sacrificio.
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
    _quiet_defender_removal_king_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 51')
# Versao do app e da integracao: so o formato e conferido.
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_defender_removal_king_threat(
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


# Bispo d4 captura o cavalo e3, unico defensor da torre d5
# atacada pela dama h5; bispo defendido pelo peao f2 e o rei d3
# e o unico atacante da casa (recapturar seria ilegal).
FEN = '8/8/8/3r3Q/3B2P1/3kn3/5P2/6K1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('d4e3')
check(helper(FEN, 'd4e3'), 'remocao com rei impedido dispara')
check(candidate_cp(FEN, 'd4e3') == 530,
      'captura precificada pelas respostas (530, nao 0)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: bispo d5 captura o cavalo e6.
FENB = '6k1/5p2/4NK2/3b2p1/3R3q/8/8/8 b - - 0 1'
check(helper(FENB, 'd5e6', white=False),
      'espelho das pretas dispara')
check(candidate_cp(FENB, 'd5e6') == -530,
      'espelho precificado (-530, nao 0)')

# Sem o peao f2 a peca movida nao esta defendida: o rei
# recaptura legal e nada liberou.
check(not helper('8/8/8/3r3Q/3B2P1/3kn3/8/6K1 w - - 0 1', 'd4e3'),
      'sem defesa o rei recaptura e nao dispara')
# Recapturador que nao e o rei (peao f4): territorio da Beta 160.
check(not helper('8/8/8/3r3Q/3B1pP1/3kn3/5P2/6K1 w - - 0 1',
                 'd4e3'),
      'recapturador comum nao dispara neste gatilho')
# Lance quieto nao remove defensor nenhum.
check(not helper(FEN, 'd4c5'), 'sem captura nao dispara')
# Rei longe da casa: sem recaptura impedida; o SEE-lite ja paga
# o cavalo cheio (530) sem este gatilho.
FEN_FAR = '7k/8/8/3r3Q/3B2P1/4n3/5P2/6K1 w - - 0 1'
check(not helper(FEN_FAR, 'd4e3'), 'rei longe nao dispara')
check(candidate_cp(FEN_FAR, 'd4e3') == 530,
      'sem recapturador o SEE-lite paga o material (530)')
# Segundo defensor da torre (bispo c6): remover o cavalo nao
# abandona nada.
check(not helper('8/8/2b5/3r3Q/3B2P1/3kn3/5P2/6K1 w - - 0 1',
                 'd4e3'),
      'segundo defensor nao dispara')
# Ameaça paravel: sem o peao g4 a torre captura a dama em h5;
# dispara para precificar, mas o valor nao infla.
FEN_PAR = '8/8/8/3r3Q/3B4/3kn3/5P2/6K1 w - - 0 1'
check(helper(FEN_PAR, 'd4e3'), 'ameaca paravel dispara')
check(candidate_cp(FEN_PAR, 'd4e3') == -70,
      'ameaca paravel nao infla (-70)')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(186)
crashes = 0
for _ in range(1200):
    board = chess.Board()
    for _step in range(random.randint(5, 60)):
        if board.is_game_over():
            break
        board.push(random.choice(list(board.legal_moves)))
    if board.is_game_over():
        continue
    fen0 = board.fen()
    for mv in list(board.legal_moves):
        was = board.is_capture(mv)
        board.push(mv)
        try:
            _quiet_defender_removal_king_threat(
                board, board.turn == chess.BLACK, mv,
                was_capture=was)
        except Exception as exc:  # noqa: BLE001 - fuzz quer contar
            crashes += 1
            print('CRASH', fen0, mv.uci(), exc)
        board.pop()
    if board.fen() != fen0:
        crashes += 1
        print('TABULEIRO ALTERADO', fen0)
check(crashes == 0, 'fuzz sem crash nem alteracao (1200 posicoes)')

if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('tudo ok')
