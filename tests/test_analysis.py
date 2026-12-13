"""Avaliação de partida: lógica pura (sem Stockfish) das categorias."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.analysis import MoveContext, classify_move, move_accuracy, win_pct  # noqa: E402


def classify(rank, win_before, win_after, gap, in_book):
    # Beta 139 (300#190): o wrapper legado saiu da producao; o teste
    # monta o MoveContext direto, como o classificador real recebe.
    return classify_move(MoveContext(
        expected_best=win_before, expected_played=win_after,
        expected_second=None if gap is None else max(0.0, win_before - gap),
        rank=rank, reasonable_count=1 if (gap or 0) >= 5 else 3,
        legal_count=30, in_book=in_book))

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


check(abs(win_pct(0) - 50) < 0.1, 'barrinha igual em 0cp')
check(win_pct(300) > 70, 'barrinha sobe com vantagem branca')
check(win_pct(-300) < 30, 'barrinha desce com vantagem preta')
check(abs(move_accuracy(50, 50) - 100.0) < 0.1, 'precisão Lichess: sem queda = 100')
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

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
