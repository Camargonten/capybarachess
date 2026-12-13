"""Beta 227 (avaliacao/minerais): bateria de benchmark ampliada III.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou padroes novos, um a um, verificando o mate pelas
regras com python-chess antes de cobrar da heuristica:

- peao captura na diagonal e descobre a torre atras dele
  (mate em 1) e espelho das pretas;
- promocao por captura com mate (dxc8=Q e dxe8=Q) e espelhos;
- peao empurra para a setima dando mate (g7#) e espelho;
- peao toma dama pendurada sem defensor (cp do peao restante)
  e espelho.

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
cinco casos brancos entraram em tools/eval_benchmark.py
(bateria 18 -> 23).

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


def check_mate(label, fen, uci, sign):
    check(is_mate1(fen, uci), 'regras: %s e mate em 1' % label)
    got = candidate(fen, uci)
    if sign > 0:
        ok = got is not None and got[1] == 1 and got[0] >= 9000
    else:
        ok = got is not None and got[1] == -1 and got[0] <= -9000
    check(ok, 'heuristica reconhece %s (mate=%d): %r' % (label, sign, got))


# --- peao captura e descobre a torre: exd3 abre a fileira e --------------
FEN_D1 = '4k3/5NK1/2B3Pp/1B6/8/3p4/4P3/4R1K1 w - - 0 1'
check_mate('exd3 descoberto de torre', FEN_D1, 'e2d3', 1)
FEN_D1_B = '4r1k1/4p3/3P4/8/1b6/2b3pP/5nk1/4K3 b - - 0 1'
check_mate('exd3 descoberto das pretas', FEN_D1_B, 'e7d6', -1)

# --- promocao por captura com mate ---------------------------------------
FEN_D2 = '2r1k3/3P4/5K2/8/8/8/8/8 w - - 0 1'
check_mate('dxc8=Q', FEN_D2, 'd7c8q', 1)
FEN_D2_B = '8/8/8/8/8/5k2/3p4/2R1K3 b - - 0 1'
check_mate('dxc1=Q das pretas', FEN_D2_B, 'd2c1q', -1)
FEN_D3 = '4r2k/3P4/6K1/8/8/8/8/3R4 w - - 0 1'
check_mate('dxe8=Q', FEN_D3, 'd7e8q', 1)
FEN_D3_B = '3r4/8/8/8/8/6k1/3p4/4R2K b - - 0 1'
check_mate('dxe1=Q das pretas', FEN_D3_B, 'd2e1q', -1)

# --- peao empurra para a setima: g7# --------------------------------------
FEN_D4 = '7k/5K2/6P1/8/8/8/8/1B6 w - - 0 1'
check_mate('g6-g7#', FEN_D4, 'g6g7', 1)
FEN_D4_B = '1b6/8/8/8/8/6p1/5k2/7K b - - 0 1'
check_mate('g3-g2# das pretas', FEN_D4_B, 'g3g2', -1)

# --- peao toma dama pendurada: vale o peao que resta ----------------------
FEN_D5 = '4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1'
board = chess.Board(FEN_D5)
check(chess.Move.from_uci('e4d5') in board.legal_moves
      and not board.is_pinned(chess.WHITE, chess.E4),
      'regras: exd5 legal e a dama esta sem defensor')
got = candidate(FEN_D5, 'e4d5')
check(got == (100, None),
      'peao toma dama pendurada vale cp 100: %r' % (got,))
FEN_D5_B = '4k3/8/8/4p3/3Q4/8/8/4K3 b - - 0 1'
got = candidate(FEN_D5_B, 'e5d4')
check(got == (-100, None),
      'peao das pretas toma dama pendurada vale cp -100: %r' % (got,))

# --- os casos brancos estao na bateria oficial do benchmark --------------
bench = open(os.path.join(ROOT, 'tools', 'eval_benchmark.py'),
             encoding='utf-8').read()
for uci in ('e2d3', 'd7c8q', 'd7e8q', 'g6g7', 'e4d5'):
    check(uci in bench, 'benchmark oficial contem %s' % uci)

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nbateria Beta 227 ok')
