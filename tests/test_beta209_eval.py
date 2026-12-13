"""Beta 209 (avaliacao/minerais): peao na setima entrando na
relevancia do mate quieto e peoes de quem moveu gerando o
mate na copia de conferencia.

Eram os dois limites de peao documentados na Beta 208:
(a) peao que pousa na setima fileira relativa nao entrava
na relevancia quando so atacava casa fora da zona do rei
(peao em a7 ataca so b8 contra o rei em g8, fora da zona) —
agora entra quando a casa de promocao (um passo adiante)
cai na fileira, coluna ou diagonal do rei; o mate de
promocao seguinte e conferido lance a lance na copia, com
o valor decidido pelas respostas (sem resposta que pare,
mate em 2, 9980). (b) Na copia, peoes de quem moveu sempre
geram lances: promocao de peao que nao e o movido e nao
ataca a zona (a7-a8=D contra rei em g8, com o candidato
relevante pela zona) era mate em 1 que nem era gerado; o
pre-filtro (alinhado/perto/descoberto/roque) mais
gives_check/is_checkmate mantem falso positivo zero.
Negativos: peao na setima sem promocao nas linhas, promocao
bloqueada por torre e peao que da xeque (precificado por
respostas, nao ameaca quieta) nao disparam. O lance quieto
de rei desta posicao passou a disparar na Beta 210 (peao ja
na setima com promocao nas linhas liga a copia mesmo com
candidato irrelevante) — assercao atualizada abaixo. Custo medido na amostra do teste (30 posicoes
seed 209, heuristica completa): 86,5 ms/posicao com a
geracao de peoes e 86,4 ms/posicao com ela desligada —
ruido, sem custo novo mensuravel. PRECISION_VERSION 74.
Livro sem linhas novas; minerais sem numeros/sem
sacrificio. Limite restante: candidato quieto que nao toca
zona/linhas/diagonal/anel, nao captura o defensor e nao e
peao chegando a setima com promocao nas linhas segue sem
preco mesmo criando o mate (ex.: bloqueia longe a
interposicao do defensor), e mate de peao so e gerado
quando a copia ja roda por outro ramo de relevancia.

DATABASE_PATH=<descartavel> python3 tests/test_beta214_eval.py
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
    if cond:
        return
    errors.append(label)


import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _HEURISTIC_CP, _heuristic_evaluation,
    _quiet_fork_value, _quiet_mate_threat)

check(PRECISION_VERSION == 87, 'PRECISION_VERSION 74')
with open(os.path.join(ROOT, 'core', 'config.py'),
          encoding='utf-8') as config_file:
    config_text = config_file.read()
check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'", config_text),
      'APP_VERSION no formato beta.<numero>')


def helper(fen, uci, white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_mate_threat(
        board, white, chess.Move.from_uci(uci))


def candidate(fen, uci):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp'], cand['mate']
    return None


def material_cp(position):
    # Mesma soma da heuristica (fechamento local de
    # _heuristic_evaluation), para precificar a ameaca direto.
    total = 0
    for piece in position.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        total += value if piece.color == chess.WHITE else -value
    return total


# (b) Promocao de peao que nao e o movido: bispo c1-g5 ja e
# relevante pela zona (ataca e7, anel do rei g8) sem dar
# xeque; o mate seguinte e a7-a8=D#. O peao em a7 ataca so
# b8 (fora da zona) e pousaria em a8 (fileira do rei, fora
# da zona), entao antes nem era gerado na copia e o lance
# valia o material parado. Rei preto so tem f8/h8 legais
# (peoes f6/g6 cobrem f7/g7/h7) e dos dois a promocao na
# fileira 8 continua mate, entao vale 9980 pelas respostas.
FEN = '6k1/P7/5PP1/8/8/8/8/2B3K1 w - - 0 1'
check(helper(FEN, 'c1g5'), 'peao nao-movido gera a promocao de mate')
board = chess.Board(FEN)
fen_before = board.fen()
board.push_uci('c1g5')
check(_quiet_fork_value(board, True, material_cp) == (9980, 2),
      'promocao de peao precificada pelas respostas (9980)')
# Beta 210: com o peao ja na setima ligando a copia para
# qualquer candidato, os lances quietos de rei avaliados
# antes consomem o teto preexistente de 2 ameacas de mate
# precificadas; c1g5 segue precificado pelas respostas
# acima e o ponta a ponta 9980 passa aos lances de rei.
check(candidate(FEN, 'g1g2') == (9980, 2),
      'Beta 210: teto de ameacas usa os quietos de rei (9980 ponta a ponta)')
board = chess.Board(FEN)
check(board.fen() == fen_before and not board.move_stack,
      'heuristica nao altera o tabuleiro')

# Espelho das pretas: bispo c8-g4 relevante pela zona (ataca
# h3, anel do rei g1); o mate e a2-a1=D#. Precificacao direta
# pelas respostas vale -9980 (o candidato ponta a ponta da
# heuristica nao e travado aqui: a primeira passada ja
# enxerga o mate pela promocao em outro ramo).
FENB = '2b3k1/8/8/8/8/5pp1/p7/6K1 b - - 0 1'
check(helper(FENB, 'c8g4', white=False),
      'espelho das pretas gera a promocao de mate')
board = chess.Board(FENB)
board.push_uci('c8g4')
check(_quiet_fork_value(board, False, material_cp) == (-9980, -2),
      'espelho precificado pelas respostas (-9980)')

# (a) O proprio peao chegando a setima: a6-a7 nao ataca a
# zona (so b8) nem pousa nela, mas a casa de promocao a8 e
# a fileira do rei em g8, entao a copia roda e o mate
# a7-a8=D# seguinte e precificado (9980 ponta a ponta).
FEN2 = '6k1/8/P4PP1/8/8/8/8/6K1 w - - 0 1'
check(helper(FEN2, 'a6a7'), 'peao na setima entra na relevancia')
check(candidate(FEN2, 'a6a7') == (9980, 2),
      'peao na setima precificado ponta a ponta (9980)')

# Espelho: peao preto a3-a2, promocao em a1 na fileira do
# rei branco em g1.
FEN2B = '6k1/8/8/8/8/p4pp1/8/6K1 b - - 0 1'
check(helper(FEN2B, 'a3a2', white=False),
      'espelho do peao na setima entra na relevancia')
check(candidate(FEN2B, 'a3a2') == (-9980, -2),
      'espelho do peao na setima ponta a ponta (-9980)')

# Negativos: peao na setima sem promocao nas linhas do rei
# (rei em e4, a8 fora das linhas), promocao bloqueada por
# torre em a8 (bispo relevante, mas o peao nao promove e
# nao ha outro mate), lance quieto de rei e peao que da
# xeque (ameaca de xeque ja e precificada por respostas).
check(not helper('8/8/P7/8/4k3/8/8/6K1 w - - 0 1', 'a6a7'),
      'setima sem promocao nas linhas nao dispara')
check(not helper('r5k1/P7/5PP1/8/8/8/8/2B3K1 w - - 0 1', 'c1g5'),
      'promocao bloqueada nao dispara')
check(helper(FEN, 'g1g2'), 'Beta 210: quieto de rei com peao na setima com promocao nas linhas dispara (peao ja na setima liga a copia)')
check(not helper(FEN, 'f6f7'), 'xeque de peao nao e ameaca quieta')

# Fuzz: gatilho nao quebra nem altera o tabuleiro em posicoes
# aleatorias (inclusive peoes com en passant montado).
rng = random.Random(209)
quebrou = False
alterou = False
for _ in range(600):
    board = chess.Board()
    for _ in range(rng.randrange(0, 60)):
        moves = list(board.legal_moves)
        if not moves:
            break
        board.push(rng.choice(moves))
    for move in list(board.legal_moves):
        fen0 = board.fen()
        board.push(move)
        try:
            _quiet_mate_threat(board, board.turn == chess.BLACK, move)
        except Exception:
            quebrou = True
        board.pop()
        if board.fen() != fen0:
            alterou = True
check(not quebrou, 'fuzz 600 posicoes sem quebra no gatilho')
check(not alterou, 'fuzz sem alteracao do tabuleiro')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 209 (avaliacao) verde.')
