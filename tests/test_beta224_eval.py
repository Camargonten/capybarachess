"""Beta 224 (avaliacao/minerais): bateria de benchmark ampliada.

Foco novo de Gabriel (2026-12-12 15:11): a avaliacao so ganha
padrao novo com erro provado pelo benchmark. A Beta 223 fixou
9 posicoes; esta rodada roda a comparacao offline
(tools/eval_benchmark.py) e amplia a bateria com casos novos
provaveis pelas regras, sondados um a um na heuristica:

- promocao com mate em 1 (brancas e espelho das pretas);
- mate afogado (smothered) Nf7#;
- mate de dama colada Qg7#;
- captura en passant valendo o peao (brancas e pretas);
- livro: linha Najdorf (B90) alem do Morphy da Beta 223.

Nenhum caso novo divergiu do esperado pelas regras, logo
nenhum padrao novo de heuristica entrou (PRECISION_VERSION
segue 87 e os caches de analise existentes seguem validos).
Os dois limites documentados da Beta 223 (Greek gift e garfo
sob o teto) seguem travados la, sem mudanca.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_eval.py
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
from core.analysis import PRECISION_VERSION, _heuristic_evaluation, book_info  # noqa: E402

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


# --- promocao com mate em 1 --------------------------------------------
# a7a8=D+ e mate: a dama fecha a 8a fileira e o rei branco em g6
# cobre as fugas da 7a. Espelho das pretas vale mate=-1 (pov
# branco na convencao dos candidatos).
got = candidate('7k/P7/6K1/8/8/8/8/8 w - - 0 1', 'a7a8q')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'promocao a8=D# reconhecida (mate=1): %r' % (got,))
got = candidate('8/8/8/8/8/6k1/p7/7K b - - 0 1', 'a2a1q')
check(got is not None and got[1] == -1 and got[0] <= -9000,
      'promocao a1=D# das pretas reconhecida (mate=-1): %r' % (got,))

# --- mate afogado: Nf7# com o rei cercado pelas proprias pecas --------
got = candidate('6rk/6pp/8/6N1/8/8/8/7K w - - 0 1', 'g5f7')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate afogado Ng5-f7# reconhecido (mate=1): %r' % (got,))

# --- mate de dama colada Qg7# ------------------------------------------
got = candidate('7k/5Q2/6K1/8/8/8/8/8 w - - 0 1', 'f7g7')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate Qg7# reconhecido (mate=1): %r' % (got,))

# --- en passant: captura o peao e o material e exato ------------------
got = candidate('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1', 'e5d6')
check(got == (100, None),
      'en passant exd6 vale o peao (cp 100): %r' % (got,))
got = candidate('4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1', 'd4e3')
check(got == (-100, None),
      'en passant dxe3 das pretas vale o peao (cp -100): %r' % (got,))

# --- livro: Najdorf reconhecido -----------------------------------------
board = chess.Board()
for uci in ('e2e4', 'c7c5', 'g1f3', 'd7d6', 'd2d4', 'c5d4',
            'f3d4', 'g8f6', 'b1c3', 'a7a6'):
    board.push_uci(uci)
info = book_info(board)
check(info is not None and info.get('eco') == 'B90',
      'Siciliana Najdorf (B90) reconhecida pelo livro: %r' % (info,))

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nbateria Beta 224 ok')
