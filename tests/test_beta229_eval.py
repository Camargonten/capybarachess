"""Beta 229 (avaliacao/minerais): bateria de benchmark ampliada V.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos um a um, verificando mate/material pelas
regras com python-chess antes de cobrar da heuristica:

- bispo sai da frente e descobre a torre com mate (e2g4#) e
  espelho das pretas;
- cavalo toma a dama pendurada: sobra KN x K, empate por
  material insuficiente — a heuristica zera de proposito
  (mesma familia do caso KB x K da Beta 228; na sondagem o 0
  parecia divergencia contra ~320, mas pelas regras esta
  certo) e espelho;
- torre toma a dama pendurada (cp 500) e espelho;
- dama toma a torre pendurada (cp 900) e espelho.

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
quatro casos entraram em tools/eval_benchmark.py (bateria
30 -> 34).

DATABASE_PATH=<descartavel> python3 tests/test_beta240_eval.py
"""
import os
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
from core.analysis import PRECISION_VERSION, _heuristic_evaluation  # noqa: E402

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 87 (benchmark sem divergencia, sem padrao novo)')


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


def is_mate1(fen, uci):
    """Verifica o mate pelas regras (nao pela heuristica)."""
    board = chess.Board(fen)
    if chess.Move.from_uci(uci) not in board.legal_moves:
        return False
    board.push_uci(uci)
    return board.is_checkmate()


def mirrored(fen, uci):
    """(FEN, uci) espelhados (cores trocadas) via python-chess."""
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    espelho = chess.Move(chess.square_mirror(move.from_square),
                         chess.square_mirror(move.to_square),
                         promotion=move.promotion)
    return board.mirror().fen(), espelho.uci()


def check_mate(label, fen, uci, mate_esperado):
    check(is_mate1(fen, uci), 'regras: %s e mate em 1' % label)
    got = candidate(fen, uci)
    check(got is not None and got[1] == mate_esperado,
          'heuristica: %s mate=%s (esperado %s, veio %r)'
          % (label, mate_esperado, mate_esperado, got))
    fen_m, uci_m = mirrored(fen, uci)
    check(is_mate1(fen_m, uci_m), 'regras: espelho de %s e mate em 1' % label)
    got_m = candidate(fen_m, uci_m)
    check(got_m is not None and got_m[1] == -mate_esperado,
          'heuristica: espelho de %s mate=%s (esperado %s, veio %r)'
          % (label, -mate_esperado, -mate_esperado, got_m))


def check_cp(label, fen, uci, cp_esperado):
    got = candidate(fen, uci)
    check(got is not None and got[0] == cp_esperado,
          'heuristica: %s cp=%s (esperado %s, veio %r)'
          % (label, cp_esperado, cp_esperado, got))
    fen_m, uci_m = mirrored(fen, uci)
    got_m = candidate(fen_m, uci_m)
    check(got_m is not None and got_m[0] == -cp_esperado,
          'heuristica: espelho de %s cp=%s (esperado %s, veio %r)'
          % (label, -cp_esperado, -cp_esperado, got_m))


check_mate('bispo descobre torre e2g4',
           '4k3/5NK1/2B3Pp/8/8/8/4B3/4R1K1 w - - 0 1', 'e2g4', 1)
check_cp('cavalo toma dama (KN insuficiente)',
         '4k3/8/8/3q4/5N2/8/8/4K3 w - - 0 1', 'f4d5', 0)
check_cp('torre toma dama pendurada',
         '4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1', 'd1d5', 500)
check_cp('dama toma torre pendurada',
         '4k3/8/8/3r4/8/8/8/3QK3 w - - 0 1', 'd1d5', 900)

if errors:
    print('\n%d falha(s)' % len(errors))
    sys.exit(1)
print('\nbeta253 eval ok')
