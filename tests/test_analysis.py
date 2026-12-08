"""Avaliação de partida: lógica pura (sem Stockfish) das categorias."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
from core.analysis import classify, is_sacrifice, move_accuracy, win_pct  # noqa: E402

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


check(abs(win_pct(0) - 50) < 0.1, 'barrinha igual em 0cp')
check(win_pct(300) > 70, 'barrinha sobe com vantagem branca')
check(win_pct(-300) < 30, 'barrinha desce com vantagem preta')
check(abs(move_accuracy(50, 50) - 90.91) < 0.1, 'precisão calibrada -10%')
check(move_accuracy(60, 20) < 30, 'precisão despenca em capivara')
check(classify(1, 20, 55, True, False) == 'super_brilhante', 'super brilhante salva perdida')
check(classify(1, 60, 62, True, False) == 'brilhante', 'brilhante sacrifício funciona')
check(classify(1, 55, 56, False, True) == 'wow', 'wow lance único')
check(classify(1, 55, 55, False, False) == 'melhor', 'melhor é 1º Stockfish')
check(classify(2, 55, 53, False, False) == 'segundo', 'segundo é 2º Stockfish')
check(classify(3, 55, 50, False, False) == 'ok', 'ok é 3º Stockfish')
check(classify(None, 60, 45, False, False) == 'loucura', 'loucura perde vantagem')
check(classify(None, 60, 20, False, False) == 'capivara', 'capivara extremamente perdedor')

# Sacrifício de dama por peão atacado.
board = chess.Board('rnb1kbnr/pppp1ppp/8/4p3/4Pq2/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 1')
check(is_sacrifice(board, chess.Move.from_uci('d1h5')) is False, 'dama não atacada não é sacrifício')
board2 = chess.Board('4k3/5ppp/8/8/8/8/5PPP/3QK3 w - - 0 1')
check(is_sacrifice(board2, chess.Move.from_uci('d1d7')) is True, 'dama entregue em f7 atacada é sacrifício')

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
