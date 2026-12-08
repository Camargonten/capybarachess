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
check(classify(3, 50, 49, 0, True) == 'livro', 'teoria é livro')
check(classify(1, 55, 56, 20, False) == 'super_brilhante', 'diamante rosa lance dificílimo')
check(classify(1, 55, 56, 10, False) == 'brilhante', 'diamante lance difícil')
check(classify(1, 55, 56, 6, False) == 'excelente', 'diamante preto excelente')
check(classify(1, 55, 55, 1, False) == 'melhor', 'rubi melhor lance')
check(classify(2, 55, 53, 1, False) == 'bom', 'esmeralda bom')
check(classify(3, 55, 50, 1, False) == 'ok', 'ouro ok')
check(classify(None, 60, 52, 0, False) == 'imprecisao', 'cobre imprecisão')
check(classify(None, 60, 47, 0, False) == 'erro', 'ferro erro')
check(classify(None, 60, 40, 0, False) == 'gafe', 'carvão gafe')
check(classify(None, 60, 20, 0, False) == 'capivara', 'pedra capivarada')

# Sacrifício de dama por peão atacado.
board = chess.Board('rnb1kbnr/pppp1ppp/8/4p3/4Pq2/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 1')
check(is_sacrifice(board, chess.Move.from_uci('d1h5')) is False, 'dama não atacada não é sacrifício')
board2 = chess.Board('4k3/5ppp/8/8/8/8/5PPP/3QK3 w - - 0 1')
check(is_sacrifice(board2, chess.Move.from_uci('d1d7')) is True, 'dama entregue em f7 atacada é sacrifício')

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
