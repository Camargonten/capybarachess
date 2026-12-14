"""Beta 74: revisão 5x da avaliação/minerais/Livro da Beta 73.

Regressões reproduzidas antes da correção:
1. Mate entregue tinha perda efetiva 12 e precisão ~58%.
2. Mate em 5+ valia menos que +1500cp e candidatos acima do teto da
   curva eram ordenados pelo UCI.
3. A volatilidade incluía a própria queda do lance.
4. Voltar a uma posição do banco após sair da teoria virava Livro.
5. Refinamento diluía/ordenava mal o orçamento e deixava tempo sem uso.
6. Cache JSON válido com formato errado era aceito.
7. Explorar posição sobrescrevia a análise original no cliente e os
   contadores de minerais ficavam sem rótulo.
"""
import json
import math
import os
import random
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import chess
import chess.engine

import core.analysis as analysis
from core.analysis import (
    MoveContext, analyze_game, analyze_position, classify_move,
    effective_loss, expected_white, move_accuracy, win_pct,
    _book_infos, _build_contexts, _extract_candidates,
    _local_volatility, _refinement_allocations, PRECISION_VERSION,
    analysis_cache_versions,  # Beta 137: cache exige versoes do motor/livro
)
from core.opening_book import opening_book_stats

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def ctx(**kw):
    base = dict(expected_best=50.0, expected_played=50.0,
                expected_second=45.0, rank=1, reasonable_count=3,
                legal_count=30, tactical_count=0)
    base.update(kw)
    return MoveContext(**base)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


# --- Passada 1: fórmulas, mate e ordenação de candidatos ---------------
mate_ctx = ctx(expected_best=expected_white(mate_white=1),
               expected_played=expected_white(mate_white=1),
               expected_second=90.0, reasonable_count=1,
               delivered_mate=True, mate_before=1, mate_after=0)
check(effective_loss(mate_ctx) == 0.0
      and move_accuracy(mate_ctx.expected_best,
                        mate_ctx.expected_played, mate_ctx) == 100.0,
      'mate entregue: perda zero e precisão 100')
check(expected_white(mate_white=10) > win_pct(1500)
      > expected_white(mate_white=-10),
      'mate forçado longo vale mais que vantagem de +1500cp')
check(expected_white(mate_white=1) > expected_white(mate_white=10)
      > expected_white(mate_white=30) > win_pct(1500),
      'escala de mate é monotônica e fica acima dos centipeões')

board = chess.Board()
infos = [
    {'score': chess.engine.PovScore(chess.engine.Cp(cp), chess.WHITE),
     'pv': [chess.Move.from_uci(uci)], 'depth': 20}
    for uci, cp in [('e2e4', 3000), ('a2a3', 1600), ('d2d4', 1700)]
]
check([c['uci'] for c in _extract_candidates(infos, board)]
      == ['e2e4', 'd2d4', 'a2a3'],
      'candidatos acima do teto da curva ordenam pelo cp, não pelo UCI')
mate_infos = [
    {'score': chess.engine.PovScore(chess.engine.Cp(1500), chess.WHITE),
     'pv': [chess.Move.from_uci('a2a3')], 'depth': 20},
    {'score': chess.engine.PovScore(chess.engine.Mate(8), chess.WHITE),
     'pv': [chess.Move.from_uci('e2e4')], 'depth': 20},
]
check(_extract_candidates(mate_infos, board)[0]['uci'] == 'e2e4',
      'mate em 8 é o melhor candidato, não +1500cp sem mate')
check(PRECISION_VERSION == 88, 'cache da Beta 74 invalidado')  # Beta 145

# --- Passada 2: borda, corrompidos e Livro como transição --------------
check(_local_volatility([50, 50, 50, 10, 10], 2) == 0.0,
      'volatilidade não usa a própria queda do lance')
check(_local_volatility([50, 70, 50, 70, 50], 2) == 20.0,
      'volatilidade mede as transições vizinhas')


def book_flags(sans):
    position = chess.Board()
    boards = [position.copy()]
    moves = []
    for san in sans.split():
        move = position.push_san(san)
        moves.append(move.uci())
        boards.append(position.copy())
    return [info is not None for info in _book_infos(boards, moves)]


check(book_flags('Nh3 e5 g3') == [True, False, False],
      'voltar ao banco após sair da teoria não vira Livro')
check(all(book_flags(
    'e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Bg5 e6 f4 Qb6 Qd2 Qxb2 Rb1 Qa3')),
    'teoria profunda contínua segue Livro')
check(all(book_flags('Nf3 d5 d4 Nf6 c4 e6 Nc3 Be7 Bg5 h6 Bh4 O-O e3 b6')),
    'transposição teórica contínua segue Livro')
stats = opening_book_stats()
check(stats['loaded'] and stats['positions'] == 7983  # Beta 111: + posição inicial
      and stats['named'] == 3865,
      'banco validado posição a posição continua completo')

for bad_moves in ('e2e4', b'e2e4', [123], [None]):
    try:
        analyze_game(bad_moves, total_budget=1.0)
        raised = False
    except ValueError:
        raised = True
    check(raised, f'histórico inválido recusado: {bad_moves!r}')

# Fuzz determinístico do classificador: categoria sempre conhecida e
# perda efetiva/precisão sempre finitas e dentro da escala.
rng = random.Random(74)
valid_categories = set(analysis.CATEGORIES)
fuzz_ok = True
for _ in range(20000):
    best = rng.uniform(0, 100)
    played = rng.uniform(0, 100)
    second = rng.uniform(0, best) if rng.random() < 0.9 else None
    sample = ctx(
        expected_best=best, expected_played=played,
        expected_second=second,
        rank=rng.choice([None, 1, 2, 5]),
        reasonable_count=rng.randint(1, 12),
        legal_count=rng.randint(1, 60),
        tactical_count=rng.randint(0, 20),
        only_move=rng.random() < 0.05,
        forced=rng.random() < 0.05,
        obvious_recapture=rng.random() < 0.1,
        delivered_mate=rng.random() < 0.02,
        mate_before=rng.choice([None, -5, -1, 1, 5]),
        mate_after=rng.choice([None, -5, -1, 0, 1, 5]),
    )
    loss = effective_loss(sample)
    accuracy = move_accuracy(best, played, sample)
    if (classify_move(sample) not in valid_categories
            or not math.isfinite(loss) or loss < 0
            or not 0 <= accuracy <= 100):
        fuzz_ok = False
        break
check(fuzz_ok, 'fuzz de 20 mil contextos sem categoria/valor inválido')

# --- Passada 3: refinamento, truncamento MultiPV e cache ----------------
equal = _refinement_allocations([1.0] * 80, 25.2, [0.2] * 80)
check(len(equal) == 32 and abs(sum(equal.values()) - 25.2) < 1e-9
      and max(equal.values()) - min(equal.values()) < 1e-9,
      'refinamento concentra nas críticas, usa o pool e não depende da ordem')
focused = _refinement_allocations([100.0] + [1.0] * 100, 25.2,
                                  [0.2] * 101)
check(focused[0] == analysis.ANALYSIS_MAX_REFINEMENT_SECONDS
      and abs(sum(focused.values()) - 25.2) < 1e-9,
      'posição mais crítica recebe o teto sem estourar o pool')
minimum = _refinement_allocations([10.0, 9.0], 3.0, [1.0, 0.1])
check(minimum[0] >= 1.35 and sum(minimum.values()) <= 3.0 + 1e-9,
      'refinamento supera a busca da 1ª passada na posição crítica')
tiny = _refinement_allocations([10.0], 0.3, [1.0])
check(abs(sum(tiny.values()) - 0.3) < 1e-9,
      'pool menor que a concessão mínima não estoura o orçamento')

# Todas as 5 linhas MultiPV razoáveis com 20 lances legais: escassez
# não pode fingir que só existem 5 alternativas razoáveis.
start = chess.Board()
after = start.copy()
move = chess.Move.from_uci('e2e4')
after.push(move)
candidates = []
for uci in ('e2e4', 'd2d4', 'g1f3', 'c2c4', 'g2g3'):
    candidates.append({'uci': uci, 'cp': 20, 'mate': None,
                       'win_white': 52.0, 'depth': 20})
evaluations = [
    {'cp': 20, 'mate': None, 'win_white': 52.0,
     'candidates': candidates, 'depth': 20, 'seconds': 0.2},
    {'cp': 20, 'mate': None, 'win_white': 52.0,
     'candidates': [], 'depth': 20, 'seconds': 0.2},
]
features = [
    {'legal_count': 20, 'tactical_count': 0, 'in_check': False,
     'phase': 'opening', 'terminal': False},
    {'legal_count': 20, 'tactical_count': 0, 'in_check': False,
     'phase': 'opening', 'terminal': False},
]
built = _build_contexts([start, after], [move], ['e2e4'], evaluations,
                        features, [None])
check(built[0].reasonable_count >= 6,
      'MultiPV truncado usa sentinela 6+ para alternativas razoáveis')

import blueprints.game as game_module


class FakeCursor:
    def __init__(self, payload):
        self.payload = payload

    def fetchone(self):
        return {'payload': self.payload}


class FakeConnection:
    def __init__(self, payload):
        self.payload = payload

    def execute(self, *_args):
        return FakeCursor(self.payload)


bad_cache = json.dumps({'precision_version': PRECISION_VERSION})
check(game_module._cached_analysis(FakeConnection(bad_cache), 'g', 3) is None,
      'cache com formato errado recalcula')
# Beta 75: cache íntegro precisa passar na validação profunda.
_move = {'category': 'bom', 'accuracy': 90.0,
         'win_before': 50.0, 'win_after': 49.0}
_position = {'win_white': 50.0, 'cp': 10, 'mate': None}
good_cache = json.dumps({
    'precision_version': PRECISION_VERSION,
    **analysis_cache_versions(),  # Beta 137: engine_version/book_version atuais
    'moves': [dict(_move) for _ in range(3)],
    'positions': [dict(_position) for _ in range(4)],
    'accuracy': {'white': 90.0, 'black': None},
    'counts': {'white': {'bom': 2}, 'black': {'bom': 1}},
    'categories': {},
})
check(game_module._cached_analysis(FakeConnection(good_cache), 'g', 3)
      is not None,
      'cache íntegro continua reaproveitado')

# --- Passada 4: cliente da revisão --------------------------------------
html = read('templates', 'index.html', 'index.html')
check('exploreAnalysisPosition' in html
      and 'replayAnalysis.positions[replayIndex] = data.position' not in html,
      'explorar posição não sobrescreve a análise original')
check('function replayGo(index) { clearExplore();' in html,
      'navegar na revisão limpa a exploração anterior')
check('catLabel(cat)' in html and 'MINERAL_ORDER' in html,
      'contadores de minerais têm nome traduzido')
check('escapeHtml(opening.name' in html,
      'nome da abertura continua escapado na tela')

# --- Passada 5: casos reais e motor falso --------------------------------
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
            infos.append({
                'score': chess.engine.PovScore(
                    chess.engine.Cp(cp), chess.WHITE),
                'pv': [legal], 'depth': 20,
            })
        return infos


def uci_line(sans):
    position = chess.Board()
    moves = []
    for san in sans.split():
        moves.append(position.push_san(san).uci())
    return moves


fools_mate = analyze_game(
    uci_line('f3 e5 g4 Qh4#'), total_budget=2.0,
    engine_factory=lambda timeout=15.0: FakeEngine())
check(fools_mate['moves'][-1]['accuracy'] == 100.0,
      'mate do pastor: lance de mate com precisão 100')
terminal = analyze_position(
    chess.Board('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'),
    engine_factory=lambda timeout=15.0: FakeEngine())
check('book' in terminal and terminal['best_uci'] is None,
      'posição terminal mantém o contrato com book/best_uci')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta74 ok')
