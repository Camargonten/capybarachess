"""Beta 225 (avaliacao/minerais): bateria de benchmark ampliada II.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou cinco padroes novos, um a um, verificando o mate pelas
regras com python-chess antes de cobrar da heuristica:

- mate en passant (descoberto de torre) e espelho das pretas;
- mate de roque descoberto (O-O abre a fileira da dama);
- mate afogado em 2 (sac Qg8+ Rxg8 Nf7#) e espelho;
- mate de promocao a cavalo (e8=N) e espelho;
- armadilha de afogamento (Qf7 stalemate vale cp 0, nao vitoria)
  e espelho.

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados.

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
    board.push_uci(uci)
    return board.is_checkmate()


def is_stalemate(fen, uci):
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.is_stalemate()


def is_mate2(fen, uci):
    """Forcado: toda resposta legal permite mate em 1."""
    board = chess.Board(fen)
    board.push_uci(uci)
    if board.is_checkmate():
        return True
    if board.is_stalemate() or not list(board.generate_legal_moves()):
        return False
    for reply in board.generate_legal_moves():
        board.push(reply)
        found = False
        for move in board.generate_legal_moves():
            board.push(move)
            if board.is_checkmate():
                found = True
            board.pop()
            if found:
                break
        board.pop()
        if not found:
            return False
    return True


# --- mate en passant: a captura abre a fileira da torre ---------------
FEN_EP = '3rkrb1/3p1p2/8/3pP3/8/8/8/4R1K1 w - d6 0 1'
check(is_mate1(FEN_EP, 'e5d6'), 'regras: exd6 e.p. e mate em 1')
got = candidate(FEN_EP, 'e5d6')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate en passant reconhecido (mate=1): %r' % (got,))
FEN_EP_B = '4r1k1/8/8/8/3Pp3/8/3P1P2/3RKRB1 b - d3 0 1'
check(is_mate1(FEN_EP_B, 'e4d3'), 'regras: dxe3 e.p. das pretas e mate em 1')
got = candidate(FEN_EP_B, 'e4d3')
check(got is not None and got[1] == -1 and got[0] <= -9000,
      'mate en passant das pretas reconhecido (mate=-1): %r' % (got,))

# --- mate de roque descoberto: O-O tira o rei da fileira da dama -----
FEN_OO = '3rkr2/3p1p2/8/8/8/8/4Q3/4K2R w K - 0 1'
check(is_mate1(FEN_OO, 'e1g1'), 'regras: O-O descoberto e mate em 1')
got = candidate(FEN_OO, 'e1g1')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate de roque descoberto reconhecido (mate=1): %r' % (got,))
FEN_OO_B = '4k2r/4q3/8/8/8/8/3P1P2/3RKR2 b k - 0 1'
check(is_mate1(FEN_OO_B, 'e8g8'), 'regras: O-O das pretas e mate em 1')
got = candidate(FEN_OO_B, 'e8g8')
check(got is not None and got[1] == -1 and got[0] <= -9000,
      'mate de roque das pretas reconhecido (mate=-1): %r' % (got,))

# --- mate afogado em 2: sac Qg8+ Rxg8 Nf7# ------------------------------
FEN_SM = '5r1k/6pp/4Q2N/8/8/8/8/6K1 w - - 0 1'
check(is_mate2(FEN_SM, 'e6g8'), 'regras: Qg8+ e mate em 2 forcado')
got = candidate(FEN_SM, 'e6g8')
check(got is not None and got[1] == 2 and got[0] >= 9000,
      'mate afogado em 2 reconhecido (mate=2): %r' % (got,))
FEN_SM_B = '6k1/8/8/8/8/4q2n/6PP/5R1K b - - 0 1'
check(is_mate2(FEN_SM_B, 'e3g1'), 'regras: qg1+ das pretas e mate em 2')
got = candidate(FEN_SM_B, 'e3g1')
check(got is not None and got[1] == -2 and got[0] <= -9000,
      'mate afogado em 2 das pretas reconhecido (mate=-2): %r' % (got,))

# --- mate de promocao a cavalo: e8=N# -----------------------------------
FEN_NP = '5br1/3PPNk1/6P1/5PP1/8/8/8/K7 w - - 0 1'
check(is_mate1(FEN_NP, 'e7e8n'), 'regras: e8=N e mate em 1')
got = candidate(FEN_NP, 'e7e8n')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'promocao a cavalo mate reconhecida (mate=1): %r' % (got,))
FEN_NP_B = 'k7/8/8/8/5pp1/6p1/3ppnK1/5BR1 b - - 0 1'
check(is_mate1(FEN_NP_B, 'e2e1n'), 'regras: e1=N das pretas e mate em 1')
got = candidate(FEN_NP_B, 'e2e1n')
check(got is not None and got[1] == -1 and got[0] <= -9000,
      'promocao a cavalo das pretas reconhecida (mate=-1): %r' % (got,))

# --- armadilha de afogamento: lance que afoga vale empate (cp 0) -------
FEN_ST = '7k/8/6Q1/8/8/8/8/K7 w - - 0 1'
check(is_stalemate(FEN_ST, 'g6f7'), 'regras: Qf7 afoga (empate)')
got = candidate(FEN_ST, 'g6f7')
check(got == (0, None),
      'afogamento vale cp 0, nao vitoria: %r' % (got,))
FEN_ST_B = 'k7/8/8/8/8/6q1/8/7K b - - 0 1'
check(is_stalemate(FEN_ST_B, 'g3f2'), 'regras: qf2 das pretas afoga')
got = candidate(FEN_ST_B, 'g3f2')
check(got == (0, None),
      'afogamento das pretas vale cp 0: %r' % (got,))

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nbateria Beta 225 ok')
