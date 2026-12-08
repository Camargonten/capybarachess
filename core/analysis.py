"""Avaliação de partida (game review) com Stockfish de verdade.

Como funciona (para o próximo programador):
1. Cada posição da partida é analisada pelo Stockfish com MultiPV=3
   (0,25 s/posição, Hash 64) — nada é aleatório.
2. A barrinha lateral mostra a chance de vitória das brancas derivada
   da avaliação pela fórmula pública do Lichess (win_pct).
3. A precisão de cada lance cai conforme a chance de vitória entregue
   ao adversário, calibrada em -10% a pedido do Gabriel.
4. O mineral do lance vale pela DIFICULDADE de achá-lo: quanto o
   melhor lance ganha do 2º melhor na barrinha (gap), mais raro o
   mineral. Queda grande de chance vira cobre/ferro/carvão/pedra.
   Lance de teoria conhecida (BOOK_LINES) é Livro. Sem números e
   sem critério de sacrifício.
5. positions[i].best_uci é o melhor lance da posição i — o frontend
   desenha a seta centrada nas casas de origem/destino.
O resultado é cacheado no banco por partida (precision_version invalida
cache antigo quando a fórmula muda).
"""
import math

import chess
import chess.engine

from core.engine import stockfish_engine

PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
                chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

CATEGORIES = {
    'livro': {'label': 'Livro (teoria)', 'icon': '📖', 'color': '#a16207'},
    'super_brilhante': {'label': 'Diamante rosa', 'icon': '💎', 'color': '#ec4899'},
    'brilhante': {'label': 'Diamante', 'icon': '💎', 'color': '#06b6d4'},
    'excelente': {'label': 'Diamante preto', 'icon': '◆', 'color': '#111827'},
    'melhor': {'label': 'Rubi', 'icon': '🔴', 'color': '#dc2626'},
    'bom': {'label': 'Esmeralda', 'icon': '🟢', 'color': '#16a34a'},
    'ok': {'label': 'Ouro', 'icon': '🟡', 'color': '#eab308'},
    'imprecisao': {'label': 'Cobre', 'icon': '🟠', 'color': '#ea580c'},
    'erro': {'label': 'Ferro', 'icon': '⚙️', 'color': '#64748b'},
    'gafe': {'label': 'Carvão', 'icon': '⚫', 'color': '#1f2937'},
    'capivara': {'label': 'Pedra (capivarada)', 'icon': '🪨', 'color': '#78716c'},
}

# Linhas de teoria conhecidas (prefixos UCI): lance dentro delas é Livro.
BOOK_LINES = [
    'e2e4 e7e5 g1f3 b8c6 f1b5', 'e2e4 e7e5 g1f3 b8c6 f1c4',
    'e2e4 e7e5 g1f3 g8f6', 'e2e4 c7c5 g1f3', 'e2e4 e7e6 d2d4',
    'e2e4 c7c6 d2d4', 'e2e4 d7d6 d2d4', 'e2e4 d7d5',
    'd2d4 d7d5 c2c4', 'd2d4 g8f6 c2c4', 'd2d4 d7d5 g1f3',
    'c2c4 e7e5', 'c2c4 c7c5', 'g1f3 d7d5', 'g1f3 g8f6',
    'e2e4 e7e5 f1c4', 'e2e4 e7e5 d2d4', 'd2d4 f7f5',
    'e2e4 g7g6 d2d4', 'e2e4 b7b6 d2d4',
]
BOOK_PREFIXES = set()
for _line in BOOK_LINES:
    _parts = _line.split()
    for _i in range(1, len(_parts) + 1):
        BOOK_PREFIXES.add(' '.join(_parts[:_i]))


def win_pct(cp_white: float) -> float:
    """Chance de vitória das brancas (0-100) a partir de centipawns.

    Fórmula do Lichess: 50 + 50 * (2 / (1 + exp(-0.00368208*cp)) - 1).
    É exatamente o que a barrinha mostra: se a avaliação sobe, a
    barrinha sobe na mesma proporção.
    """
    cp = max(-1500.0, min(1500.0, float(cp_white)))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def move_accuracy(win_before: float, win_after: float) -> float:
    """Precisão do lance (0-100) pela queda de chance de vitória do jogador."""
    drop = max(0.0, win_before - win_after)
    raw = max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * drop) - 3.1669))
    return round(raw / 1.1, 2)  # calibração: a fórmula crua inflava ~10%


def _score_white(score: chess.engine.PovScore):
    """(cp das brancas, mate das brancas ou None)."""
    white = score.white()
    if white.is_mate():
        mate = white.mate()
        return (10000 if mate > 0 else -10000), mate
    return white.score() or 0, None


def is_sacrifice(board: chess.Board, move: chess.Move) -> bool:
    """Sacrifício: entrega material líquido e a peça pode ser capturada.

    Compara o valor da peça movida com o da peça capturada; se o jogador
    entrega pelo menos uma peça menor (diferença >= 2) e a peça movida
    fica atacada pelo adversário, é sacrifício. Promoção não conta.
    """
    piece = board.piece_at(move.from_square)
    if not piece or move.promotion:
        return False
    captured = board.piece_at(move.to_square)
    if board.is_en_passant(move):
        captured_value = 1
    else:
        captured_value = PIECE_VALUES[captured.piece_type] if captured else 0
    given = PIECE_VALUES[piece.piece_type] - captured_value
    if given < 2:
        return False
    board.push(move)
    try:
        return board.is_attacked_by(board.turn, move.to_square)
    finally:
        board.pop()


def classify(rank, win_before, win_after, gap, in_book):
    """Mineral do lance: raridade = dificuldade de achar (gap pro 2º
    melhor na barrinha) + qualidade (queda de chance de vitória)."""
    if in_book:
        return 'livro'
    drop = win_before - win_after
    if drop >= 25:
        return 'capivara'
    if drop >= 18:
        return 'gafe'
    if drop >= 12:
        return 'erro'
    if drop >= 7:
        return 'imprecisao'
    if rank == 1 and gap >= 15 and drop <= 2:
        return 'super_brilhante'
    if rank == 1 and gap >= 9 and drop <= 2:
        return 'brilhante'
    if rank == 1 and gap >= 5 and drop <= 3:
        return 'excelente'
    if rank == 1:
        return 'melhor'
    if drop <= 3:
        return 'bom'
    return 'ok'


def analyze_game(moves_uci, seconds_per_position=0.25):
    """Analisa a partida inteira. Retorna dict pronto para JSON.

    Para cada posição (inicial + após cada lance) guarda avaliação das
    brancas (cp/mate) e chance de vitória das brancas (a barrinha).
    Para cada lance: classificação, ícone, cor, precisão e o melhor
    lance do Stockfish na posição.
    """
    board = chess.Board()
    boards = [board.copy()]
    moves = []
    for uci in moves_uci:
        move = chess.Move.from_uci(uci)
        moves.append(move)
        board.push(move)
        boards.append(board.copy())

    evaluations = []   # por posição: (cp_white, mate_white, win_white)
    top_moves = []     # por posição: [(uci, cp_white)] top 3
    with stockfish_engine(timeout=15.0) as engine:
        engine.configure({'Threads': 1, 'Hash': 64, 'UCI_LimitStrength': False})
        for position in boards:
            if position.is_game_over():
                if position.is_checkmate():
                    cp = -10000 if position.turn == chess.WHITE else 10000
                    mate = 0
                else:
                    cp, mate = 0, None
                evaluations.append((cp, mate, win_pct(cp)))
                top_moves.append([])
                continue
            infos = engine.analyse(
                position,
                chess.engine.Limit(time=seconds_per_position),
                multipv=3,
            )
            if isinstance(infos, dict):
                infos = [infos]
            ranked = []
            for info in infos:
                pv = info.get('pv') or []
                if not pv:
                    continue
                cp, _mate = _score_white(info['score'])
                ranked.append((pv[0].uci(), cp))
            cp, mate = _score_white(infos[0]['score'])
            evaluations.append((cp, mate, win_pct(cp)))
            top_moves.append(ranked)

    reviewed = []
    accuracies = {chess.WHITE: [], chess.BLACK: []}
    counts = {chess.WHITE: {}, chess.BLACK: {}}
    replay = chess.Board()
    for index, move in enumerate(moves):
        mover = replay.turn
        san = replay.san(move)
        sacrifice = False
        in_book = ' '.join(moves_uci[:index + 1]) in BOOK_PREFIXES
        cp_before, _m1, win_white_before = evaluations[index]
        cp_after, _m2, win_white_after = evaluations[index + 1]
        if mover == chess.WHITE:
            win_before, win_after = win_white_before, win_white_after
        else:
            win_before, win_after = 100 - win_white_before, 100 - win_white_after
        ranked = top_moves[index]
        rank = next((i + 1 for i, (uci, _cp) in enumerate(ranked)
                     if uci == move.uci()), None)
        # Dificuldade: quanto o melhor lance ganha do 2º melhor na barrinha.
        gap = 0.0
        if len(ranked) >= 2:
            second_win = win_pct(ranked[1][1]) if mover == chess.WHITE else 100 - win_pct(ranked[1][1])
            gap = max(0.0, win_before - second_win)
        category = classify(rank, win_before, win_after, gap, in_book)
        accuracy = move_accuracy(win_before, win_after)
        accuracies[mover].append(accuracy)
        counts[mover][category] = counts[mover].get(category, 0) + 1
        best_san = None
        if ranked:
            try:
                best_san = replay.san(chess.Move.from_uci(ranked[0][0]))
            except (ValueError, AssertionError):
                best_san = None
        reviewed.append({
            'ply': index + 1,
            'san': san,
            'uci': move.uci(),
            'color': 'white' if mover == chess.WHITE else 'black',
            'category': category,
            'label': CATEGORIES[category]['label'],
            'icon': CATEGORIES[category]['icon'],
            'color_hex': CATEGORIES[category]['color'],
            'rank': rank,
            'sacrifice': sacrifice,
            'accuracy': round(accuracy, 1),
            'win_before': round(win_before, 1),
            'win_after': round(win_after, 1),
            'cp_before': cp_before,
            'cp_after': cp_after,
            'best_san': best_san,
        })
        replay.push(move)

    def overall(values):
        return round(sum(values) / len(values), 1) if values else None

    return {
        'positions': [
            {'cp': cp, 'mate': mate, 'win_white': round(win, 1),
             'best_uci': top_moves[i][0][0] if top_moves[i] else None}
            for i, (cp, mate, win) in enumerate(evaluations)
        ],
        'moves': reviewed,
        'accuracy': {'white': overall(accuracies[chess.WHITE]),
                     'black': overall(accuracies[chess.BLACK])},
        'counts': {'white': counts[chess.WHITE], 'black': counts[chess.BLACK]},
        'categories': CATEGORIES,
        'engine': 'Stockfish',
        'precision_version': 3,
        'seconds_per_position': seconds_per_position,
    }


def analyze_position(board, seconds=0.35):
    with stockfish_engine(timeout=15.0) as engine:
        engine.configure({'Threads': 1, 'Hash': 64, 'UCI_LimitStrength': False})
        infos = engine.analyse(board, chess.engine.Limit(time=seconds), multipv=3)
    if isinstance(infos, dict):
        infos = [infos]
    cp, mate = _score_white(infos[0]['score'])
    best = infos[0].get('pv', [None])[0]
    return {'cp': cp, 'mate': mate, 'win_white': round(win_pct(cp), 1),
            'best_uci': best.uci() if best else None}
