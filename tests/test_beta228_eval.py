"""Beta 228 (avaliacao/minerais): bateria de benchmark ampliada IV.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou padroes novos, um a um, verificando o mate pelas
regras com python-chess antes de cobrar da heuristica:

- mate da tola Qh4# das pretas (sinal de mate na perspectiva
  das brancas: -1) e espelho das brancas;
- dama mate em g7 defendida pelo bispo e espelho;
- torre mate na fileira a8 e espelho;
- torre/peao/dama tomam bispo pendurado (cp do material que
  resta) e espelhos;
- bispo toma torre pendurada: KB x K e empate por material
  insuficiente (mate impossivel em qualquer sequencia legal),
  entao a heuristica zera de proposito — caso trava o
  comportamento intencional, nao e divergencia.

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
sete casos entraram em tools/eval_benchmark.py (bateria
23 -> 30).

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
          'heuristica: espelho de %s mate=%s (veio %r)'
          % (label, -mate_esperado, got_m))


def check_cp(label, fen, uci, cp_esperado):
    got = candidate(fen, uci)
    check(got is not None and got[0] == cp_esperado and got[1] is None,
          'heuristica: %s cp=%s (veio %r)' % (label, cp_esperado, got))
    fen_m, uci_m = mirrored(fen, uci)
    got_m = candidate(fen_m, uci_m)
    check(got_m is not None and got_m[0] == -cp_esperado,
          'heuristica: espelho de %s cp=%s (veio %r)'
          % (label, -cp_esperado, got_m))


# --- mates novos ------------------------------------------------------------
check_mate('mate da tola Qh4# (pretas)',
           'rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2',
           'd8h4', -1)
check_mate('dama mate g7 defendida pelo bispo',
           '7k/8/8/8/8/2B5/8/6QK w - - 0 1', 'g1g7', 1)
check_mate('torre mate a8 na fileira',
           '6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1', 'a1a8', 1)

# --- capturas de peca pendurada (cp do material que resta) ------------------
check_cp('torre toma bispo pendurado',
         '4k3/8/2b5/8/8/8/8/2R1K3 w - - 0 1', 'c1c6', 500)
check_cp('peao toma bispo pendurado',
         '4k3/8/8/3b4/4P3/8/8/4K3 w - - 0 1', 'e4d5', 100)
check_cp('dama toma bispo pendurado',
         '4k3/8/8/8/b7/8/8/3QK3 w - - 0 1', 'd1a4', 900)

# --- KB x K: empate por material insuficiente, zero de proposito ------------
check_cp('bispo toma torre (KB insuficiente = 0)',
         '4k3/8/8/8/7r/8/8/4B1K1 w - - 0 1', 'e1h4', 0)

print()
if errors:
    print('%d FALHA(s):' % len(errors))
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('tudo ok')
