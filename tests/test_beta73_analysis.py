"""Beta 73: precisão da avaliação, minerais racionais e Livro real.

Cobre: tabela de casos do classificador (função pura), perda efetiva
contextual, precisão, alocação adaptativa de tempo, banco de teoria
por posição (profundo, transposição, fora de teoria, tamanho) e a
análise completa com motor falso determinístico (sem Stockfish local).
"""
import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import chess
import chess.engine

from core.analysis import (
    MoveContext, analyze_game, analyze_position, classify_move,
    effective_loss, expected_white, move_accuracy, overall_accuracy,
    _first_pass_allocations, _refinement_allocations, PRECISION_VERSION,
)
from core.opening_book import book_info, is_book_position, opening_book_stats

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def ctx(**kw):
    base = dict(expected_best=50.0, expected_played=50.0,
                expected_second=45.0, rank=1, reasonable_count=3,
                legal_count=30, tactical_count=0)
    base.update(kw)
    return MoveContext(**base)


# --- Tabela do classificador -------------------------------------------
check(classify_move(ctx(in_book=True, expected_played=0.0)) == 'livro',
      'teoria é Livro mesmo com perda enorme no papel')
check(classify_move(ctx(expected_second=25.0, reasonable_count=1,
                        legal_count=40, tactical_count=8)) == 'super_brilhante',
      'único lance que segura posição complexa = diamante rosa')
check(classify_move(ctx(expected_second=38.0, reasonable_count=2)) == 'brilhante',
      'melhor lance difícil = diamante')
check(classify_move(ctx(expected_second=45.0, reasonable_count=3)) == 'excelente',
      'melhor lance com gap moderado = diamante preto')
check(classify_move(ctx(expected_second=50.0, reasonable_count=5)) == 'melhor',
      'melhor lance óbvio entre vários iguais = rubi')
check(classify_move(ctx(expected_second=25.0, reasonable_count=1,
                        legal_count=40, tactical_count=8,
                        only_move=True)) == 'melhor',
      'lance único tem teto: nunca diamante rosa')
check(classify_move(ctx(expected_second=25.0, reasonable_count=1,
                        legal_count=40, tactical_count=8,
                        obvious_recapture=True)) == 'excelente',
      'recaptura óbvia tem teto de diamante preto')
check(classify_move(ctx(rank=2, expected_played=47.5)) == 'bom',
      'perda pequena fora do melhor = esmeralda')
check(classify_move(ctx(rank=2, expected_played=49.6,
                        expected_second=25.0, reasonable_count=1,
                        legal_count=40, tactical_count=8)) == 'excelente',
      'quase-melhor em posição difícil = diamante preto, nunca acima')
for played, expected in [(15.0, 'capivara'), (25.0, 'gafe'),
                         (35.0, 'erro'), (42.0, 'imprecisao'),
                         (45.0, 'ok')]:
    check(classify_move(ctx(rank=None, expected_played=played)) == expected,
          f'faixa de perda -> {expected}')
check(classify_move(ctx(expected_best=99.9, expected_played=90.0,
                        expected_second=90.0, mate_before=1,
                        mate_after=None)) == 'erro',
      'perder mate mas seguir ganho = ferro, não pedra')
check(classify_move(ctx(expected_best=99.9, expected_played=50.0,
                        expected_second=50.0, mate_before=1,
                        mate_after=None, rank=None)) == 'capivara',
      'perder mate e devolver o jogo = pedra')
check(classify_move(ctx(expected_played=0.2, expected_second=40.0,
                        mate_after=-2, rank=None)) == 'capivara',
      'ceder mate forçado = pedra')
check(classify_move(ctx(delivered_mate=True, expected_best=99.9,
                        expected_played=99.9, expected_second=99.0,
                        reasonable_count=5)) == 'melhor',
      'mate óbvio = rubi')
check(classify_move(ctx(expected_best=5.0, expected_played=5.0,
                        expected_second=0.5, reasonable_count=1,
                        legal_count=40, tactical_count=8,
                        mate_before=-3, mate_after=-5)) == 'excelente',
      'melhor defesa ainda sofrendo mate tem teto')

# --- Perda efetiva e precisão ------------------------------------------
check(abs(effective_loss(ctx(expected_best=98.0, expected_played=90.0))
          - 3.6) < 1e-9,
      'escorregar em posição decidida pesa menos (8 -> 3,6)')
check(effective_loss(ctx(expected_best=55.0, expected_played=47.0)) == 8.0,
      'perda em posição igualada pesa cheio')
check(move_accuracy(50, 50) > move_accuracy(50, 45) > move_accuracy(50, 20),
      'precisão do lance cai com a perda')
check(overall_accuracy([(100.0, 1.0)] * 9 + [(10.0, 1.0)]) < 90.0,
      'uma capivarada não some entre lances triviais')
check(PRECISION_VERSION == 87, 'cache de algoritmo antigo invalidado')  # Beta 145
check(expected_white(mate_white=1) > expected_white(mate_white=10) > 97.0,
      'mate curto vale mais que mate longo')
check(expected_white(mate_white=-1) < expected_white(mate_white=-10) < 3.0,
      'mate sofrido curto é pior que longo')

# --- Alocação adaptativa ------------------------------------------------
features = [
    {'terminal': False, 'legal_count': 30, 'tactical_count': 9,
     'in_check': False, 'phase': 'middlegame'},
    {'terminal': False, 'legal_count': 1, 'tactical_count': 0,
     'in_check': True, 'phase': 'middlegame'},
    {'terminal': True, 'legal_count': 0, 'tactical_count': 0,
     'in_check': True, 'phase': 'endgame'},
]
alloc = _first_pass_allocations([None] * 3, features,
                                [False, False, False], 1.0)
check(sum(alloc) <= 1.0 + 1e-9 and alloc[2] == 0.0 and alloc[0] > alloc[1],
      '1ª passada: soma no orçamento, terminal zero, complexa > forçada')
refine = _refinement_allocations([10.0, 0.0, 5.0], 3.0)
check(sum(refine.values()) <= 3.0 + 1e-9 and 1 not in refine,
      'refinamento: soma no orçamento e ignora posição sem criticidade')

# --- Banco de teoria (Livro por posição) --------------------------------
stats = opening_book_stats()
check(stats['loaded'] and stats['positions'] >= 7000
      and stats['named'] >= 3000,
      f"banco real carregado ({stats['positions']} posições, "
      f"{stats['named']} nomeadas)")
data_path = os.path.join(BASE_DIR, 'core', 'data', 'opening_book.tsv.gz')
check(os.path.getsize(data_path) < 200_000,
      f"banco compacto ({os.path.getsize(data_path)} bytes)")


def board_after(sans):
    board = chess.Board()
    for san in sans.split():
        board.push_san(san)
    return board


najdorf = 'e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Qb6 Qd2 Qxb2 Rb1 Qa3'
board = chess.Board()
all_book = True
for san in najdorf.split():
    board.push_san(san)
    all_book = all_book and is_book_position(board)
check(all_book, 'Najdorf Peão Envenenado até o lance 9 é Livro lance a lance')
info = book_info(board)
check(info and info['eco'] == 'B97' and 'Poisoned Pawn' in info['name'],
      'nome/ECO da linha profunda identificados')
ruy = board_after('e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 '
                  'c3 O-O h3 Nb8 d4 Nbd7')
check(is_book_position(ruy), 'Ruy Lopez fechada no lance 10 é Livro')
transposed = board_after('Nf3 d5 d4 Nf6 c4 e6 Nc3 Be7 Bg5 h6 Bh4 O-O e3 b6')
direct = board_after('d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6')
check(transposed.epd() == direct.epd() and is_book_position(transposed),
      'transposição para posição teórica é Livro')
check(not is_book_position(board_after('e4 e5 Qh5 Nc6 Qxf7')),
      'erro aleatório cedo não é Livro')
started = time.perf_counter()
for _ in range(1000):
    is_book_position(ruy)
check(time.perf_counter() - started < 1.0,
      'consulta ao banco é rápida (1000x < 1s)')

# --- Análise completa com motor falso -----------------------------------
class FakeEngine:
    """Motor determinístico: candidatos = primeiros lances legais."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def configure(self, _options):
        pass

    def analyse(self, board, _limit, multipv=1):
        infos = []
        for index, move in enumerate(list(board.legal_moves)[:multipv]):
            cp = 30 - 10 * index
            if board.turn == chess.BLACK:
                cp = -cp
            infos.append({
                'score': chess.engine.PovScore(
                    chess.engine.Cp(cp), chess.WHITE),
                'pv': [move],
                'depth': 20,
            })
        return infos


def uci_line(sans):
    board = chess.Board()
    moves = []
    for san in sans.split():
        move = board.push_san(san)
        moves.append(move.uci())
    return moves


result = analyze_game(uci_line(najdorf), total_budget=2.0,
                      engine_factory=lambda timeout=15.0: FakeEngine())
check(all(move['category'] == 'livro' for move in result['moves']),
      'partida teórica profunda: todos os lances Livro')
check(result['opening'] and result['opening']['eco'] == 'B97'
      and result['opening']['book_plies'] == 18,
      'abertura da partida com ECO e profundidade do livro')
check(result['accuracy'] == {'white': None, 'black': None},
      'só teoria: precisão sem média (não inventa número)')
check(result['precision_version'] == PRECISION_VERSION,
      'resultado carrega a versão do algoritmo')

position = analyze_position(ruy, engine_factory=lambda timeout=15.0: FakeEngine())
check(position['book'] is not None, 'analyze_position informa o Livro')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta73 ok')
