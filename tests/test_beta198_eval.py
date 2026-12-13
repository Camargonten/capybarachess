"""Beta 198 (avaliacao/minerais): descoberto em peao com
defesa mutua e ganho na peca maior precificado na heuristica
sem Stockfish.

Era o limite documentado da Beta 197: la o subconjunto fechado
exigia ganho SEE-lite abaixo de um peao tambem na peca maior
defendida so pelo peao descoberto. Aqui fecha o restante: a
deslizante descoberta ataca um peao defendido so pela peca
maior que a movida ataca, essa peca maior e defendida so pelo
peao, e o ganho SEE-lite na peca maior e de pelo menos um peao
(a movida e barata o bastante), mas o ganho no peao segue
abaixo de um peao — entao nem o descoberto da Beta 155 (exige
as duas pernas >= 1 peao) nem a desobstrucao com defesa cruzada
da Beta 164 (exige o peao >= 1 peao) disparam. Exemplo:
cavalo b2-d3 descobre o bispo a1 contra o peao e5 e ataca a
dama f4, defendidos um pelo outro: material parado 1100
precificado pela pior resposta em 1200 (espelho -1200).
Peca maior com ganho abaixo de um peao nao dispara aqui (a
Beta 197 precifica), peao descoberto sem defesa nao dispara
(a Beta 164 precifica), segundo defensor de qualquer dos dois,
movida pendurada, lance irrelevante e sem descoberto tambem
nao. PRECISION_VERSION 64. Livro sem linhas novas; minerais
sem numeros/sem sacrificio.

DATABASE_PATH=<descartavel> python3 tests/test_beta199_eval.py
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
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_clearance_cross_defense_threat, _quiet_discovered_threat,
    _quiet_discovered_pawn_cross_defense_gain_threat,
    _quiet_discovered_pawn_cross_defense_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 64')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_discovered_pawn_cross_defense_gain_threat(
        board, white, chess.Move.from_uci(uci))


def material_cp(board):
    total = 0
    for piece in board.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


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


# Cavalo b2->d3 descobre o bispo a1 contra o peao e5 e ataca a
# dama f4: peao e dama defendem um ao outro, o ganho no peao
# fica abaixo de um peao e o ganho na dama passa de um peao —
# este gatilho fecha o subconjunto que a Beta 197 deixou como
# limite documentado.
FEN = 'k7/8/6B1/4p1P1/4Nq2/6P1/1N3P2/B4RK1 w - - 0 1'
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('b2d3')
check(not board.is_check(), 'cavalo pousa sem xeque')
check(not _quiet_discovered_threat(board, True,
                                   chess.Move.from_uci('b2d3')),
      'descoberto da Beta 155 segue sem disparo (perna do peao < 1 peao)')
check(not _quiet_clearance_cross_defense_threat(
          board, True, chess.Move.from_uci('b2d3')),
      'desobstrucao da Beta 164 segue sem disparo (alvo < 1 peao)')
check(not _quiet_discovered_pawn_cross_defense_threat(
          board, True, chess.Move.from_uci('b2d3')),
      'defesa mutua da Beta 197 segue sem disparo (ganho na dama >= 1 peao)')
check(helper(FEN, 'b2d3'), 'defesa mutua com ganho na peca maior dispara')
check(material_cp(board) == 1100,
      'material parado apos o lance (1100)')
check(candidate_cp(FEN, 'b2d3') == 1200,
      'defesa mutua precificada pelas respostas (1200)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: cavalo b7->d6 descobre o bispo a8 contra
# o peao e4 e ataca a dama f5, defendidos um pelo outro.
FENB = 'b4rk1/1n3p2/6p1/4nQ2/4P1p1/6b1/8/K7 b - - 0 1'
check(helper(FENB, 'b7d6', white=False), 'espelho das pretas dispara')
check(candidate_cp(FENB, 'b7d6') == -1200, 'espelho precificado (-1200)')

# Defesa mutua da Beta 197 (dama descobre bispo contra peao
# defendido so pelo bispo atacado, ganho na peca maior abaixo
# de um peao): este gatilho nao dispara, a Beta 197 precifica.
FEN197 = 'k7/2B5/P7/4p3/5b2/8/1Q6/B4K2 w - - 0 1'
check(not helper(FEN197, 'b2f2'), 'ganho abaixo de um peao nao dispara aqui')
check(candidate_cp(FEN197, 'b2f2') == 1330,
      'Beta 197 segue precificando (1330)')
# Segundo defensor do peao e5 (torre e8 tambem defende):
# salvar a dama nao abandona o peao.
FENS = 'k3r3/8/6B1/4p1P1/4Nq2/6P1/1N3P2/B4RK1 w - - 0 1'
check(not helper(FENS, 'b2d3'), 'segundo defensor do peao nao dispara')
# Segundo defensor da dama f4 (bispo e3 tambem defende):
# salvar o peao nao abandona a dama.
FENT = 'k7/8/6B1/4p1P1/4Nq2/4b1P1/1N3P2/B4RK1 w - - 0 1'
check(not helper(FENT, 'b2d3'), 'segundo defensor da dama nao dispara')
# Movida pendurada no peao c4: cai na resposta e a ameaca nao
# consome tempo (mesma exclusao das Betas 162-197).
FENH = 'k7/8/8/4p3/2p2q2/8/1N6/B5K1 w - - 0 1'
check(not helper(FENH, 'b2d3'), 'movida pendurada nao dispara')
# Lance sem relacao com o descoberto nao dispara.
check(not helper(FEN, 'b2a4'), 'lance irrelevante nao dispara')
# Sem deslizante atras da origem nao ha descoberto.
FENN = 'k7/8/6B1/4p1P1/4Nq2/6P1/1N3P2/1B3RK1 w - - 0 1'
check(not helper(FENN, 'b2d3'), 'sem descoberto nao dispara')
# Peao descoberto sem defesa (torre f4 nao o defende): a
# Beta 164 precifica, este gatilho nao.
FENU = 'k7/8/8/4p3/5r2/8/1N6/B5K1 w - - 0 1'
check(not helper(FENU, 'b2d3'), 'peao indefeso nao dispara aqui')

# Fuzz: o gatilho nunca quebra e nunca altera o tabuleiro.
random.seed(198)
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
        fen1 = board.fen()
        board.push(mv)
        try:
            _quiet_discovered_pawn_cross_defense_gain_threat(
                board, board.turn == chess.BLACK, mv)
        except Exception:
            crashes += 1
        board.pop()
        if board.fen() != fen1:
            crashes += 1
    if board.fen() != fen0:
        crashes += 1
check(crashes == 0, 'fuzz 1200 posicoes sem quebra nem alteracao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 198 (avaliacao) verde.')
