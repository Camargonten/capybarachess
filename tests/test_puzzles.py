import json
import os
from collections import Counter

import chess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
raw = open(os.path.join(BASE, "static", "capybara-puzzles.js"), encoding="utf-8").read()
puzzles = json.loads(raw.removeprefix("window.CAPYBARA_PUZZLES = ").removesuffix(";\n"))

assert len(puzzles) == 2500, len(puzzles)
assert len({p["fen"] for p in puzzles}) == 2500, "FEN repetido"
assert len({p["id"] for p in puzzles}) == 2500, "id repetido"
counts = Counter(p["theme"] for p in puzzles)
assert counts == {
    "attack": 250, "defense": 250, "mate1": 250, "mate2": 250, "mate3": 250,
    "pawn": 250, "knight": 250, "bishop": 250, "queen": 250, "king": 250,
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
        # Beta 126: a linha gravada tem de exigir todos os lances do
        # tema (4 mate3 terminavam em 2 contra defesa cooperativa).
        expected_plies = 2 * int(puzzle["theme"][-1]) - 1
        assert len(puzzle["moves"]) == expected_plies, puzzle
    for uci in puzzle["accepts"]:
        assert chess.Move.from_uci(uci) in chess.Board(puzzle["fen"]).legal_moves, puzzle

print("2.500 puzzles únicos validados:", dict(counts))
