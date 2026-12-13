"""Expande os puzzles de Estudos para 250 por tema (2.500 no total).

Os puzzles já existentes são preservados para não apagar o progresso salvo;

Uso: python3 tools/generate_puzzles.py
Saída: static/capybara-puzzles.js
"""
import json
import os
import random
import sys

import chess

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = [
    "attack", "defense", "mate1", "mate2", "mate3",
    "pawn", "knight", "bishop", "queen", "king",
]
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
          chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}
TARGET_PER_THEME = 250
rng = random.Random(20261208)
used_fens = set()


def make_board(placements, turn=chess.WHITE):
    board = chess.Board(fen=None)
    board.turn = turn
    for square, piece in placements:
        board.set_piece_at(square, piece)
    return board


def random_squares(count, pawn_indexes=()):
    while True:
        squares = rng.sample(range(64), count)
        if any(chess.square_rank(squares[i]) in (0, 7) for i in pawn_indexes):
            continue
        return squares


def kings_ok(board):
    wk = board.king(chess.WHITE)
    bk = board.king(chess.BLACK)
    return wk is not None and bk is not None and chess.square_distance(wk, bk) >= 2


def start_ok(board, allow_check=False):
    return (
        kings_ok(board)
        and board.is_valid()
        and (allow_check or not board.is_check())
        and not board.is_game_over()
    )


def destination_safe(board, move):
    board.push(move)
    safe = not board.is_attacked_by(board.turn, move.to_square)
    board.pop()
    return safe


def add_puzzle(puzzles, theme, board, moves, accepts=None):
    fen = board.fen()
    if fen in used_fens:
        return False
    # Confere a linha inteira antes de aceitar o puzzle.
    test = board.copy()
    for uci in moves:
        move = chess.Move.from_uci(uci)
        if move not in test.legal_moves:
            return False
        test.push(move)
    if theme.startswith("mate") and not test.is_checkmate():
        return False
    # Beta 126: linha de mate tem de exigir todos os lances do tema
    # (mate3 com 3 lances era mate em 2 contra defesa cooperativa).
    if theme.startswith("mate") and len(moves) != 2 * int(theme[-1]) - 1:
        return False
    used_fens.add(fen)
    puzzles.append({
        "id": f"{theme}-{len(puzzles) + 1:03d}",
        "theme": theme,
        "fen": fen,
        "moves": moves,
        "accepts": accepts or [],
    })
    return True


def maybe_mirror(board, moves, accepts, index):
    """Parte dos puzzles é das pretas, para não ficar tudo igual."""
    if index % 3 != 2:
        return board, moves, accepts
    mirrored = board.mirror()
    def flip(uci):
        move = chess.Move.from_uci(uci)
        return chess.Move(
            chess.square_mirror(move.from_square),
            chess.square_mirror(move.to_square),
            promotion=move.promotion,
        ).uci()
    return mirrored, [flip(m) for m in moves], [flip(m) for m in (accepts or [])]


def capture_puzzle(theme, attacker_types, target_types=(chess.QUEEN, chess.ROOK),
                   extra_black=1):
    for _ in range(4000):
        attacker = rng.choice(attacker_types)
        target = rng.choice(target_types)
        squares = random_squares(4 + extra_black)
        placements = [
            (squares[0], chess.Piece(chess.KING, chess.WHITE)),
            (squares[1], chess.Piece(chess.KING, chess.BLACK)),
            (squares[2], chess.Piece(attacker, chess.WHITE)),
            (squares[3], chess.Piece(target, chess.BLACK)),
        ]
        for square in squares[4:]:
            placements.append((square, chess.Piece(rng.choice([chess.PAWN, chess.KNIGHT]), chess.BLACK)))
        board = make_board(placements)
        if not start_ok(board):
            continue
        move = chess.Move(squares[2], squares[3])
        if move in board.legal_moves and destination_safe(board, move):
            accepts = [
                m.uci() for m in board.legal_moves
                if board.piece_at(m.from_square).piece_type == attacker
                and board.is_capture(m)
                and VALUES[board.piece_at(m.to_square).piece_type] >= 5
                and destination_safe(board, m)
            ]
            return board, [move.uci()], accepts
    raise RuntimeError(f"não gerou {theme}")


def defense_puzzle():
    for _ in range(6000):
        target = rng.choice([chess.QUEEN, chess.ROOK])
        attacker = rng.choice([chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK])
        squares = random_squares(5, pawn_indexes=(3,) if attacker == chess.PAWN else ())
        placements = [
            (squares[0], chess.Piece(chess.KING, chess.WHITE)),
            (squares[1], chess.Piece(chess.KING, chess.BLACK)),
            (squares[2], chess.Piece(target, chess.WHITE)),
            (squares[3], chess.Piece(attacker, chess.BLACK)),
            (squares[4], chess.Piece(chess.PAWN, chess.WHITE)),
        ]
        board = make_board(placements)
        if not start_ok(board):
            continue
        if not board.is_attacked_by(chess.BLACK, squares[2]):
            continue
        safe_moves = []
        for move in board.legal_moves:
            if move.from_square != squares[2]:
                continue
            if destination_safe(board, move):
                safe_moves.append(move)
        if not safe_moves:
            continue
        safe_moves.sort(key=lambda m: (m.to_square == squares[3], board.is_capture(m)), reverse=True)
        return board, [safe_moves[0].uci()], [m.uci() for m in safe_moves[:12]]
    raise RuntimeError("não gerou defense")


def pawn_puzzle(index):
    for _ in range(4000):
        kind = index % 5
        file = rng.randrange(8)
        if kind in (0, 1):  # promoção avançando
            pawn_sq = chess.square(file, 6)
            target_sq = None
            solution = chess.Move(pawn_sq, chess.square(file, 7), promotion=chess.QUEEN)
        elif kind in (2, 3):  # promoção capturando
            if file == 0:
                target_file = 1
            elif file == 7:
                target_file = 6
            else:
                target_file = file + rng.choice([-1, 1])
            pawn_sq = chess.square(file, 6)
            target_sq = chess.square(target_file, 7)
            solution = chess.Move(pawn_sq, target_sq, promotion=chess.QUEEN)
        else:  # avanço para a sétima atacando peça
            pawn_sq = chess.square(file, 5)
            target_file = file + (1 if file < 7 else -1)
            target_sq = chess.square(target_file, 7)
            solution = chess.Move(pawn_sq, chess.square(file, 6))
        occupied = {pawn_sq, target_sq}
        kings = []
        while len(kings) < 2:
            square = rng.randrange(64)
            if square not in occupied and square not in kings:
                kings.append(square)
        placements = [
            (kings[0], chess.Piece(chess.KING, chess.WHITE)),
            (kings[1], chess.Piece(chess.KING, chess.BLACK)),
            (pawn_sq, chess.Piece(chess.PAWN, chess.WHITE)),
        ]
        if target_sq is not None:
            placements.append((target_sq, chess.Piece(rng.choice([chess.ROOK, chess.KNIGHT, chess.BISHOP]), chess.BLACK)))
        board = make_board(placements)
        if start_ok(board) and solution in board.legal_moves:
            accepts = [m.uci() for m in board.legal_moves
                       if board.piece_at(m.from_square).piece_type == chess.PAWN
                       and (m.promotion == chess.QUEEN or chess.square_rank(m.to_square) == 6)]
            return board, [solution.uci()], accepts
    raise RuntimeError("não gerou pawn")


def knight_puzzle():
    for _ in range(8000):
        squares = random_squares(4)
        board = make_board([
            (squares[0], chess.Piece(chess.KING, chess.WHITE)),
            (squares[1], chess.Piece(chess.KING, chess.BLACK)),
            (squares[2], chess.Piece(chess.KNIGHT, chess.WHITE)),
            (squares[3], chess.Piece(chess.QUEEN, chess.BLACK)),
        ])
        if not start_ok(board):
            continue
        good = []
        for move in board.legal_moves:
            if move.from_square != squares[2]:
                continue
            captured = board.piece_at(move.to_square)
            board.push(move)
            fork = board.is_check() and board.is_attacked_by(chess.WHITE, squares[3])
            board.pop()
            if fork or (captured and captured.piece_type == chess.QUEEN and destination_safe(board, move)):
                good.append(move)
        if good:
            good.sort(key=lambda m: board.is_capture(m), reverse=True)
            return board, [good[0].uci()], [m.uci() for m in good]
    raise RuntimeError("não gerou knight")


def king_puzzle(index):
    for _ in range(8000):
        if index % 4 == 3:  # rei captura peça pendurada
            squares = random_squares(3)
            board = make_board([
                (squares[0], chess.Piece(chess.KING, chess.WHITE)),
                (squares[1], chess.Piece(chess.KING, chess.BLACK)),
                (squares[2], chess.Piece(chess.ROOK, chess.BLACK)),
            ])
            move = chess.Move(squares[0], squares[2])
            if start_ok(board) and move in board.legal_moves and destination_safe(board, move):
                return board, [move.uci()], [move.uci()]
            continue
        attacker = rng.choice([chess.ROOK, chess.QUEEN, chess.KNIGHT, chess.BISHOP, chess.PAWN])
        squares = random_squares(3, pawn_indexes=(2,) if attacker == chess.PAWN else ())
        board = make_board([
            (squares[0], chess.Piece(chess.KING, chess.WHITE)),
            (squares[1], chess.Piece(chess.KING, chess.BLACK)),
            (squares[2], chess.Piece(attacker, chess.BLACK)),
        ])
        if not start_ok(board, allow_check=True) or not board.is_check():
            continue
        king_moves = [m for m in board.legal_moves if m.from_square == squares[0]]
        if not king_moves:
            continue
        king_moves.sort(key=lambda m: m.to_square == squares[2], reverse=True)
        return board, [king_moves[0].uci()], [m.uci() for m in king_moves]
    raise RuntimeError("não gerou king")


def can_mate(board, white_moves):
    if board.is_checkmate():
        return board.turn == chess.BLACK
    if white_moves <= 0:
        return False
    if board.turn == chess.WHITE:
        moves = list(board.legal_moves)
        moves.sort(key=lambda m: (board.gives_check(m), board.is_capture(m)), reverse=True)
        for move in moves:
            board.push(move)
            ok = board.is_checkmate() or (white_moves > 1 and can_mate(board, white_moves - 1))
            board.pop()
            if ok:
                return True
        return False
    moves = list(board.legal_moves)
    if not moves:
        return False
    for move in moves:
        board.push(move)
        ok = can_mate(board, white_moves)
        board.pop()
        if not ok:
            return False
    return True


def mate_line(board, white_moves):
    line = []
    current = board.copy()
    remaining = white_moves
    while remaining > 0:
        candidates = []
        for move in current.legal_moves:
            current.push(move)
            ok = current.is_checkmate() if remaining == 1 else can_mate(current, remaining - 1)
            current.pop()
            if ok:
                candidates.append(move)
        if not candidates:
            return None
        candidates.sort(key=lambda m: (current.gives_check(m), current.is_capture(m)), reverse=True)
        move = candidates[0]
        line.append(move.uci())
        current.push(move)
        remaining -= 1
        if current.is_checkmate():
            return line
        replies = list(current.legal_moves)
        if not replies:
            return None
        # Escolhe a defesa que mantém o mate no prazo (a mais resistente primeiro).
        replies.sort(key=lambda m: current.is_capture(m), reverse=True)
        reply = None
        for candidate in replies:
            current.push(candidate)
            ok = can_mate(current, remaining)
            # Prefere a defesa mais resistente: a que realmente exige
            # todos os lances restantes para o mate.
            resistant = ok and remaining > 1 and not can_mate(current, remaining - 1)
            current.pop()
            if resistant:
                reply = candidate
                break
            if ok and reply is None:
                reply = candidate
        if reply is None:
            return None
        line.append(reply.uci())
        current.push(reply)
    return line if current.is_checkmate() else None


def mate_puzzle(white_moves):
    edge_squares = [
        square for square in range(64)
        if chess.square_file(square) in (0, 7) or chess.square_rank(square) in (0, 7)
    ]
    for _ in range(30000):
        if white_moves == 1:
            squares = random_squares(6, pawn_indexes=(4, 5))
        else:
            # Mate em 2/3 nasce quase sempre com o rei defensor na borda e
            # peões fechando as fugas; sortear o tabuleiro inteiro era lento demais.
            black_king = rng.choice(edge_squares)
            near = [square for square in range(64)
                    if 1 <= chess.square_distance(square, black_king) <= 2
                    and chess.square_rank(square) not in (0, 7)]
            if len(near) < 2:
                continue
            pawns = rng.sample(near, 2)
            rest = [square for square in range(64)
                    if square not in pawns + [black_king]
                    and chess.square_distance(square, black_king) >= 2]
            white_king, queen, rook = rng.sample(rest, 3)
            squares = [white_king, queen, rook, black_king, pawns[0], pawns[1]]
        board = make_board([
            (squares[0], chess.Piece(chess.KING, chess.WHITE)),
            (squares[1], chess.Piece(chess.QUEEN, chess.WHITE)),
            (squares[2], chess.Piece(chess.ROOK, chess.WHITE)),
            (squares[3], chess.Piece(chess.KING, chess.BLACK)),
            (squares[4], chess.Piece(chess.PAWN, chess.BLACK)),
            (squares[5], chess.Piece(chess.PAWN, chess.BLACK)),
        ])
        if not start_ok(board):
            continue
        if can_mate(board, white_moves) and not can_mate(board, white_moves - 1):
            line = mate_line(board, white_moves)
            if line:
                return board, line, []
    raise RuntimeError(f"não gerou mate{white_moves}")


def load_existing():
    output = os.path.join(BASE_DIR, "static", "capybara-puzzles.js")
    grouped = {theme: [] for theme in THEMES}
    if not os.path.exists(output):
        return grouped
    raw = open(output, encoding="utf-8").read().strip()
    prefix = "window.CAPYBARA_PUZZLES = "
    if not raw.startswith(prefix):
        return grouped
    # Beta 129 (500#408): JSON corrompido/forma errada regenera do zero
    # com aviso, sem traceback nem herdar puzzle podre.
    try:
        existing = json.loads(raw[len(prefix):].removesuffix(";"))
    except ValueError:
        print("capybara-puzzles.js corrompido; regenerando do zero")
        return grouped
    if not isinstance(existing, list):
        return grouped
    for puzzle in existing:
        if isinstance(puzzle, dict) and puzzle.get("theme") in grouped \
                and isinstance(puzzle.get("fen"), str):
            grouped[puzzle["theme"]].append(puzzle)
            used_fens.add(puzzle["fen"])
    return grouped


def generate_theme(theme, existing=None):
    puzzles = list(existing or [])
    attempts = 0
    while len(puzzles) < TARGET_PER_THEME:
        attempts += 1
        if attempts > 20000:
            raise RuntimeError(f"puzzles repetidos demais em {theme}")
        index = len(puzzles)
        if theme == "attack":
            board, moves, accepts = capture_puzzle(theme, [chess.QUEEN, chess.ROOK, chess.KNIGHT, chess.BISHOP])
        elif theme == "defense":
            board, moves, accepts = defense_puzzle()
        elif theme == "mate1":
            board, moves, accepts = mate_puzzle(1)
        elif theme == "mate2":
            board, moves, accepts = mate_puzzle(2)
        elif theme == "mate3":
            board, moves, accepts = mate_puzzle(3)
        elif theme == "pawn":
            board, moves, accepts = pawn_puzzle(index)
        elif theme == "knight":
            board, moves, accepts = knight_puzzle()
        elif theme == "bishop":
            board, moves, accepts = capture_puzzle(theme, [chess.BISHOP])
        elif theme == "queen":
            board, moves, accepts = capture_puzzle(theme, [chess.QUEEN])
        elif theme == "king":
            board, moves, accepts = king_puzzle(index)
        else:
            raise ValueError(theme)
        board, moves, accepts = maybe_mirror(board, moves, accepts, index)
        if add_puzzle(puzzles, theme, board, moves, accepts) and len(puzzles) % 25 == 0:
            print(theme, len(puzzles), flush=True)
    return puzzles


def write_puzzles(puzzles):
    output = os.path.join(BASE_DIR, "static", "capybara-puzzles.js")
    tmp = output + ".tmp"  # Beta 129 (500#409): atomico
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write("window.CAPYBARA_PUZZLES = ")
        json.dump(puzzles, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write(";\n")
    os.replace(tmp, output)
    return output


def main():
    existing = load_existing()
    by_theme = {theme: list(existing[theme]) for theme in THEMES}
    for theme in THEMES:
        by_theme[theme] = generate_theme(theme, by_theme[theme])
        print(theme, len(by_theme[theme]), flush=True)
        # Salva a cada tema: se interromper, o próximo uso continua daqui.
        write_puzzles([puzzle for name in THEMES for puzzle in by_theme[name]])
    puzzles = [puzzle for name in THEMES for puzzle in by_theme[name]]
    # Beta 129 (500#410): validacao real, nao assert (some com -O).
    if len(puzzles) != TARGET_PER_THEME * len(THEMES):
        raise RuntimeError("total de puzzles fora do alvo")
    if len({p["fen"] for p in puzzles}) != len(puzzles):
        raise RuntimeError("FEN de puzzle duplicada")
    if len({p["id"] for p in puzzles}) != len(puzzles):
        raise RuntimeError("id de puzzle duplicado")
    output = write_puzzles(puzzles)
    print("total", len(puzzles), output)


if __name__ == "__main__":
    sys.exit(main())
