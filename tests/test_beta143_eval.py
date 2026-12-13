"""Beta 143 frente avaliação/minerais (sem motor, heurística e teto).

Reproduzido antes da correção (sonda):
- Posição com mate em 1 avaliada pela heurística (prazo da 1ª
  passada estourado, sem Stockfish): mate=None e cp saturado na
  curva (~99,6). Jogar outro lance ganhador perdia o mate sem o
  piso de mate perdido e o mineral saía "ouro" (ok), não ferro.
  Espelhado: entregar mate em 1 ao adversário na posição seguinte
  também não gerava o piso de mate cedido.
- Teto de refinamento por env aceita até 10 s (500#379), mas
  _evaluate_position cortava qualquer busca em 5 s: configurar
  6–10 s alocava tempo que a busca nunca usava.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import chess
import chess.engine

import core.analysis as analysis
from core.analysis import (
    classify_move, effective_loss, _build_contexts, _evaluate_position,
    _heuristic_evaluation, _position_features, _refinement_allocations,
)

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def context_of(fen, uci):
    """MoveContext montado só com avaliações heurísticas (sem motor)."""
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    boards = [board, after]
    evaluations = [_heuristic_evaluation(board),
                   _heuristic_evaluation(after)]
    features = [_position_features(position) for position in boards]
    return _build_contexts(boards, [move], [uci], evaluations,
                           features, [None])[0]


# --- Mate em 1 na heurística: brancas --------------------------------
# Torre e1 dá mate em e8; qualquer outro lance mantém vantagem.
MATE_WHITE = '6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1'
board = chess.Board(MATE_WHITE)
fen_before = board.fen()
evaluation = _heuristic_evaluation(board)
check(board.fen() == fen_before, 'heurística não altera o tabuleiro')
check(evaluation['mate'] == 1 and evaluation['cp'] == 9990
      and evaluation['win_white'] > 99.9,
      'heurística reconhece mate em 1 das brancas (mate/cp/escala)')
check(evaluation['candidates'][0]['uci'] == 'e1e8'
      and evaluation['candidates'][0]['mate'] == 1,
      'candidato de mate vem primeiro e marcado como mate')
check(evaluation['estimated'] is True,
      'avaliação heurística continua marcada como estimada')

ctx = context_of(MATE_WHITE, 'g2g3')
check(ctx.mate_before == 1 and effective_loss(ctx) >= 12.0
      and classify_move(ctx) == 'erro',
      'perder mate em 1 na heurística tem piso de mate (ferro, não ouro)')

ctx = context_of(MATE_WHITE, 'e1e8')
check(ctx.delivered_mate and effective_loss(ctx) == 0.0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'entregar o mate em 1 não sofre piso nem vira erro')

# --- Mate em 1 na heurística: pretas (espelho) -----------------------
MATE_BLACK = '4r1k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1'
evaluation = _heuristic_evaluation(chess.Board(MATE_BLACK))
check(evaluation['mate'] == -1 and evaluation['cp'] == -9990
      and evaluation['win_white'] < 0.1,
      'heurística reconhece mate em 1 das pretas (sinal espelhado)')
ctx = context_of(MATE_BLACK, 'g7g6')
check(ctx.mate_before == 1 and effective_loss(ctx) >= 12.0,
      'pretas perderem mate em 1 também tem piso (perspectiva de quem move)')

# --- Mate cedido detectado pela posição seguinte ---------------------
# Brancas com peça a mais, mas Kh1 deixa Ra1# das pretas.
CONCEDE = '6k1/5ppp/4B3/1N6/8/8/r4PPP/6K1 w - - 0 1'
ctx = context_of(CONCEDE, 'g1h1')
check(ctx.mate_after == -1 and effective_loss(ctx) >= 20.0
      and classify_move(ctx) in ('gafe', 'capivara'),
      'ceder mate em 1 na heurística tem piso de mate cedido')

# --- Sem mate: heurística segue material, sem inventar mate ----------
evaluation = _heuristic_evaluation(chess.Board())
check(evaluation['mate'] is None
      and all(candidate['mate'] is None
              for candidate in evaluation['candidates']),
      'posição inicial heurística sem mate inventado')

# --- Teto de busca alinhado ao refinamento configurável --------------
class FakeEngine:
    """Motor falso que só registra o limite de tempo pedido."""

    def __init__(self):
        self.limits = []

    def analyse(self, board, limit, multipv=None):
        self.limits.append(limit.time)
        moves = list(board.legal_moves)[:multipv or 1]
        return [{'score': chess.engine.PovScore(
                     chess.engine.Cp(30 - index), chess.WHITE),
                 'pv': [move], 'depth': 12}
                for index, move in enumerate(moves)]


engine = FakeEngine()
board = chess.Board()
result = _evaluate_position(engine, board, 8.0, 5)
check(engine.limits[-1] == 8.0 and result['seconds'] == 8.0,
      'busca de refinamento de 8 s não é cortada em 5 s')
_evaluate_position(engine, board, 999.0, 5)
check(engine.limits[-1] == analysis.ANALYSIS_MAX_POSITION_SECONDS == 10.0,
      'tempo absurdo continua cortado no teto absoluto de 10 s')
_evaluate_position(engine, board, float('nan'), 5)
check(engine.limits[-1] == 0.05,
      'tempo NaN cai no padrão curto, sem busca inválida')
allocations = _refinement_allocations(
    [100.0, 1.0], 30.0, [0.2, 0.2], max_refinement_seconds=8.0)
check(allocations[0] == 8.0
      and allocations[0] <= analysis.ANALYSIS_MAX_POSITION_SECONDS,
      'alocação de refinamento de 8 s cabe no teto de busca')

print()
if errors:
    print(f'{len(errors)} FALHA(S): {errors}')
    sys.exit(1)
print('test_beta143_eval: tudo ok')
