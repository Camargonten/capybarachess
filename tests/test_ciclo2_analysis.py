"""Ciclo 2: analise longa nao estoura o orcamento (heuristica com prazo).

Motor fake que dorme a alocacao + 50 ms de overhead por chamada,
partida sintetica longa, orcamento pequeno: a parede tem de ficar
perto do orcamento (antes: ~20 s com orcamento de 5 s).
"""
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import chess
import chess.engine
from core.analysis import analyze_game, _cheap_evaluation

# Avaliacao barata: formato e velocidade
ev = _cheap_evaluation(chess.Board())
check(ev['cp'] == 0 and ev['estimated'] and ev['candidates'] == [],
      'cheap: posicao inicial cp 0, estimada, sem candidatos')
board = chess.Board()
board.push_san('e4'); board.push_san('d5'); board.push_san('exd5')
check(_cheap_evaluation(board)['cp'] == 100, 'cheap: peao a mais = +100')


class FakeEngine:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def configure(self, options):
        pass

    def analyse(self, board, limit, multipv=1):
        time.sleep((limit.time or 0) + 0.05)
        moves = list(board.legal_moves)[:max(1, multipv)]
        return [{'pv': [m], 'depth': 10,
                 'score': chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE)}
                for m in moves]


def fake_factory(timeout=None):
    return FakeEngine()


# Partida longa e variada (sem repeticao que reusaria avaliacao)
rng = random.Random(42)
board = chess.Board()
moves = []
while len(moves) < 160 and not board.is_game_over():
    legal = [m for m in board.legal_moves
             if not board.is_capture(m) or rng.random() < 0.3]
    move = rng.choice(legal or list(board.legal_moves))
    moves.append(move.uci())
    board.push(move)
check(len(moves) >= 120, f'partida sintetica longa ({len(moves)} meios-lances)')

started = time.monotonic()
result = analyze_game(moves, total_budget=5.0, engine_factory=fake_factory)
wall = time.monotonic() - started
check(wall <= 7.5, f'parede {wall:.1f}s com orcamento 5s (antes ~20s)')
check(isinstance(result, dict) and result.get('moves'),
      'resultado completo devolvido')

# Partida curta com orcamento folgado: nenhuma degradacao forcada
started = time.monotonic()
short = analyze_game(['e2e4', 'e7e5', 'g1f3', 'b8c6'],
                     total_budget=10.0, engine_factory=fake_factory)
check(time.monotonic() - started < 10 and short.get('moves'),
      'partida curta ok dentro do orcamento')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
