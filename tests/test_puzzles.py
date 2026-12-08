import json
import os
from collections import Counter

import chess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = open(os.path.join(BASE, "static", "capybara-puzzles.js"), encoding="utf-8").read()
puzzles = json.loads(raw.removeprefix("window.CAPYBARA_PUZZLES = ").removesuffix(";\n"))

assert len(puzzles) == 250, len(puzzles)
assert len({p["fen"] for p in puzzles}) == 250, "FEN repetido"
assert len({p["id"] for p in puzzles}) == 250, "id repetido"
counts = Counter(p["theme"] for p in puzzles)
assert counts == {
    "attack": 25, "defense": 25, "mate1": 25, "mate2": 25, "mate3": 25,
    "pawn": 25, "knight": 25, "bishop": 25, "queen": 25, "king": 25,
}, counts

for puzzle in puzzles:
    board = chess.Board(puzzle["fen"])
    assert board.is_valid(), puzzle
    assert puzzle["moves"], puzzle
    for uci in puzzle["moves"]:
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves, (puzzle, board.fen())
        board.push(move)
    if puzzle["theme"].startswith("mate"):
        assert board.is_checkmate(), puzzle
    for uci in puzzle["accepts"]:
        assert chess.Move.from_uci(uci) in chess.Board(puzzle["fen"]).legal_moves, puzzle

print("250 puzzles únicos validados:", dict(counts))
