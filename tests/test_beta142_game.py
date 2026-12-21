"""Beta 142 frente avaliação/jogo.

Reproduzido antes da correção (sonda):
- _position_features em 241 posições repetidas: ~80 ms regenerando
  legais/checks; contagem tática exata além da maior faixa usada (8).
- Refinamento ignorava a fronteira de saída do livro (scores da
  posição de saída sem bônus) e tratava posição só estimada pela
  heurística igual a posição medida pelo motor.
- Constantes de orçamento sem env: servidor maior não ampliava a
  busca sem editar código (500#379).
- Limiares de mineral espalhados (300#194), alocações das duas
  passadas duplicadas (300#195), _build_contexts misturando tudo
  (300#196) e win_before/cp_after enganosos no payload (300#201).
"""
import os
import random
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import chess
import chess.engine

import core.analysis as analysis
from core.analysis import (
    MoveContext, analyze_game, analysis_budget_config,
    analysis_cache_versions, analysis_cache_versions_match,
    classify_move, _criticality_scores, _distribute_capped,
    _first_pass_allocations, _position_features,
    _refinement_allocations,
)

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


# --- 500#366: features rápidas sem mudar a semântica -----------------
def old_features(board):
    legal = list(board.legal_moves)
    tactical = sum(1 for move in legal
                   if board.is_capture(move) or board.gives_check(move))
    return (len(legal), min(tactical, analysis.TACTICAL_COUNT_CAP),
            board.is_check(), board.is_game_over())


random.seed(7)
boards = []
for _game in range(6):
    board = chess.Board()
    for _ply in range(80):
        legal = list(board.legal_moves)
        if not legal:
            break
        board.push(random.choice(legal))
        boards.append(board.copy())
# Ida-e-volta longa: repetição quíntupla e relógio de meios-lances.
shuffle = chess.Board()
for uci in ['g1f3', 'g8f6', 'f3g1', 'f6g8'] * 8:
    shuffle.push_uci(uci)
    boards.append(shuffle.copy())
cache = {}
equivalent = True
for board in boards:
    feat = _position_features(board, cache)
    got = (feat['legal_count'], feat['tactical_count'],
           feat['in_check'], feat['terminal'])
    if got != old_features(board):
        equivalent = False
        print('divergiu', board.fen(), got, old_features(board))
check(equivalent, 'features novas == lógica antiga em 500+ posições (500#366)')
check(len(cache) < len(boards), 'cache por EPD reaproveita posição repetida')
# Fase não vaza do cache: mesma posição, número de lance diferente.
early = chess.Board()
late = chess.Board()
late.fullmove_number = 30
check(_position_features(early, cache)['phase'] == 'opening'
      and _position_features(late, cache)['phase'] == 'middlegame',
      'fase calculada por ocorrência, não pelo cache')
check(_position_features(chess.Board(
    '7k/5Q2/6K1/8/8/8/8/8 b - - 0 1'))['terminal'] is True,
    'afogamento continua terminal')

# --- 500#377: fronteira do livro + posição estimada ------------------
book_ctx = MoveContext(50, 50, 49, rank=1, in_book=True)
exit_ctx = MoveContext(50, 49.5, 49.0, rank=2)
next_ctx = MoveContext(50, 49.5, 49.0, rank=2)
scores = _criticality_scores([book_ctx, exit_ctx, next_ctx],
                             [{}, {}, {}, {}])
plain = _criticality_scores([exit_ctx, next_ctx], [{}, {}, {}])
check(scores[1] == plain[0] + 3.0,
      'posição de saída do livro ganha bônus de refinamento (500#377)')
check(scores[0] == 0.0, 'lance de teoria em si continua sem refinamento')
forced_exit = MoveContext(50, 50, 49, rank=1, only_move=True)
scores_forced = _criticality_scores([book_ctx, forced_exit], [{}, {}, {}])
check(scores_forced[1] == 0.0, 'saída forçada não ganha bônus')
estimated = _criticality_scores([exit_ctx], [{'estimated': True}, {}])
measured = _criticality_scores([exit_ctx], [{}, {}])
check(estimated[0] == measured[0] + 6.0,
      'posição só estimada pela heurística refina primeiro')

# --- 500#379: orçamento por ambiente ---------------------------------
env_names = [name for name, _d, _lo, _hi in analysis._ANALYSIS_ENV.values()]
saved = {name: os.environ.get(name) for name in env_names}
try:
    for name in env_names:
        os.environ.pop(name, None)
    default = analysis_budget_config()
    # Latência (Hugo/Gabriel): teto 42 -> 30 s e 1,05 -> 0,70
    # s/posição (0,4 x 1,75); pin antigo atualizado de propósito.
    check(default['total_budget_seconds'] == 30.0
          and default['first_pass_multipv'] == 5
          and default['refinement_multipv'] == 8,
          'sem env, orçamento padrão novo (teto 30 s)')
    check(analysis.ANALYSIS_BUDGET_SECONDS_PER_POSITION == 0.7
          and abs(analysis.analysis_eta_seconds(40) - 28.7) < 1e-9
          and abs(analysis.analysis_eta_seconds(20) - 14.7) < 1e-9
          and analysis.analysis_eta_seconds(80) == 30.0
          and analysis.analysis_eta_seconds(0) == 2.0,
          'ETA: min(30, max(2, (lances+1) x 0,70))')
    legacy_cache = {key: value for key, value in
                    analysis_cache_versions().items()
                    if key != 'budget_version'}
    check(analysis_cache_versions_match(legacy_cache),
          'cache antigo sem budget_version vale no orçamento padrão')
    os.environ['CAPYBARA_ANALYSIS_TOTAL_BUDGET_SECONDS'] = '120'
    os.environ['CAPYBARA_ANALYSIS_FIRST_PASS_MULTIPV'] = '8'
    os.environ['CAPYBARA_ANALYSIS_REFINEMENT_MULTIPV'] = '3'
    os.environ['CAPYBARA_ANALYSIS_MAX_REFINEMENT_SECONDS'] = 'lixo'
    config = analysis_budget_config()
    check(config['total_budget_seconds'] == 120.0
          and config['first_pass_multipv'] == 8
          and config['refinement_multipv'] == 8
          and config['max_refinement_seconds'] == 2.2,
          'env amplia orçamento; refinamento nunca abaixo da varredura')
    check(not analysis_cache_versions_match(legacy_cache),
          'orçamento ampliado invalida cache do orçamento padrão')
    os.environ['CAPYBARA_ANALYSIS_TOTAL_BUDGET_SECONDS'] = '99999'
    check(analysis_budget_config()['total_budget_seconds'] == 300.0,
          'env absurda é limitada à faixa segura')
finally:
    for name, value in saved.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value

# --- 300#194/#195: limiares únicos e distribuição única --------------
check(analysis.MINERAL_LOSS_THRESHOLDS[0] == (30.0, 'capivara')
      and analysis.MINERAL_RARITY_THRESHOLDS[0] == (72.0, 'super_brilhante'),
      'limiares de mineral centralizados (300#194)')
for loss, expected in [(30, 'capivara'), (20, 'gafe'), (12, 'erro'),
                       (6.5, 'imprecisao'), (3.5, 'ok'), (1.6, 'bom')]:
    got = classify_move(MoveContext(50, 50 - loss, 49, rank=3))
    check(got == expected, f'perda {loss} continua {expected}')
source = read('core', 'analysis.py')
check(source.count('def _distribute_capped') == 1
      and source.count('_distribute_capped(') == 3,
      'alocações das duas passadas usam a distribuição única (300#195)')
features = [{'legal_count': 20, 'tactical_count': 0, 'in_check': False,
             'phase': 'middlegame', 'terminal': False}] * 3
alloc = _first_pass_allocations([None] * 3, features,
                                [False] * 3, 3.0)
check(abs(sum(alloc) - 3.0) < 1e-9 and alloc[0] == alloc[1] == alloc[2],
      'varredura distribui o pool inteiro entre iguais')
refine = _refinement_allocations([10.0, 0.0, 5.0], 3.0)
check(abs(sum(refine.values()) - 3.0) < 1e-9 and 1 not in refine,
      'refinamento distribui o pool só nas críticas')
big = _refinement_allocations([100.0, 1.0], 30.0, [0.2, 0.2],
                              max_refinement_seconds=6.0)
check(big[0] == 6.0 and sum(big.values()) <= 30.0,
      'teto de refinamento da env é respeitado (pool excedente não vaza)')
check(_distribute_capped({}, {0: 1.0}, 0.0, 1.0) == {},
      'distribuição sem orçamento não inventa tempo')

# --- 300#196/#201: contextos extraídos e nomes claros ----------------
check('def _candidate_summary' in source
      and 'def _mate_after_move' in source
      and 'def _is_obvious_recapture' in source,
      '_build_contexts decomposto (300#196)')


class FakeEngine:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def configure(self, _options):
        pass

    def analyse(self, position, _limit, multipv=1):
        infos = []
        for index, legal in enumerate(list(position.legal_moves)[:multipv]):
            cp = 30 - 10 * index
            if position.turn == chess.BLACK:
                cp = -cp
            infos.append({'score': chess.engine.PovScore(
                chess.engine.Cp(cp), chess.WHITE),
                'pv': [legal], 'depth': 20})
        return infos


result = analyze_game(['e2e4', 'e7e5', 'g1f3'], total_budget=2.0,
                      engine_factory=lambda timeout=15.0: FakeEngine())
# Beta 144 (300#201): legados sairam da emissao; so nomes claros.
check(all('expected_best' in move and 'expected_played' in move
          and 'cp_best' in move and 'cp_next_best' in move
          and 'win_before' not in move and 'win_after' not in move
          and 'cp_before' not in move and 'cp_after' not in move
          for move in result['moves']),
      'payload so com nomes claros, sem legados (300#201)')
check(result['analysis_budget_seconds'] == 2.0,
      'orçamento pedido continua respeitado')

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
