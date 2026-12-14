"""Beta 75: segunda revisão 5x da avaliação (Betas 73–74).

Bugs reproduzidos antes da correção:
1. Quase-melhor forçado/único/recaptura óbvia furava o teto de
   raridade e virava diamante preto.
2. Contexto com NaN/infinito gerava mineral/precisão sem saneamento;
   depth NaN do motor derrubava a extração de candidatos; linha
   duplicada do motor ficava com a pior avaliação.
3. Apressar o próprio mate forçado ganhava precisão ~100; adiar mate
   em 1 para mate em 3 parecia lance perfeito.
4. MultiPV incompleto fingia escassez de alternativas.
5. Cache com categoria/número podre ou histórico de mesmo tamanho com
   lances diferentes era reaproveitado.
6. Exploração no cliente aceitava resposta fora de ordem.
Melhorias cobertas: recaptura óbvia por valor, prazo e
reuso de posição repetida na 1ª passada, retry curto em falha de
posição, refinamento com teto adaptativo em partida curta, peso menor
para mate em 1 óbvio, cp_played/history_hash, mate terminal = 0,
banco de aberturas com teto por linha e nome duplicado protegido.
"""
import hashlib
import json
import math
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import chess
import chess.engine

import core.analysis as analysis
from core.analysis import (
    MoveContext, analyze_game, analyze_position, classify_move,
    difficulty_score, effective_loss, expected_white, move_accuracy,
    overall_accuracy, _build_contexts, _extract_candidates,
    _refinement_allocations, PRECISION_VERSION, analysis_cache_versions,
)
from core.opening_book import opening_book_stats

errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def ctx(**kw):
    base = dict(expected_best=50.0, expected_played=50.0,
                expected_second=20.0, rank=1, reasonable_count=1,
                legal_count=30, tactical_count=10)
    base.update(kw)
    return MoveContext(**base)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


check(PRECISION_VERSION == 88, 'cache da Beta 74 invalidado')  # Beta 145

# --- Passada 1: tetos, mate adiado/apressado, saneamento ----------------
for label, kw in [('forçado', {'forced': True}),
                  ('único', {'only_move': True})]:
    near = ctx(expected_played=49.5, rank=2, **kw)
    check(classify_move(near) == 'melhor',
          f'quase-melhor {label} respeita teto de rubi')
near_recap = ctx(expected_played=49.5, rank=2, obvious_recapture=True)
check(classify_move(near_recap) == 'excelente',
      'quase-melhor recaptura óbvia respeita teto de diamante preto')

hasten = ctx(expected_best=expected_white(mate_white=-10),
             expected_played=expected_white(mate_white=-1),
             expected_second=0.0, rank=2, reasonable_count=3,
             mate_before=-10, mate_after=-1)
check(effective_loss(hasten) >= 6.5
      and move_accuracy(hasten.best, hasten.played, hasten) < 90,
      'apressar o próprio mate forçado não ganha precisão ~100')
delay = ctx(expected_best=expected_white(mate_white=1),
            expected_played=expected_white(mate_white=3),
            expected_second=90.0, rank=2, reasonable_count=2,
            mate_before=1, mate_after=3)
check(effective_loss(delay) >= 3.5,
      'adiar mate em 1 para mate em 3 não parece lance perfeito')

for best, played in [(math.nan, 50.0), (50.0, math.nan),
                     (math.inf, 50.0), (50.0, -math.inf)]:
    sample = ctx(expected_best=best, expected_played=played,
                 expected_second=40.0, reasonable_count=3)
    check(math.isfinite(effective_loss(sample))
          and math.isfinite(difficulty_score(sample))
          and classify_move(sample) in analysis.CATEGORIES
          and 0 <= move_accuracy(best, played, sample) <= 100,
          f'contexto {best}/{played} saneado')
check(overall_accuracy([(math.nan, 1), (50, math.inf), ('x', 1),
                        (80, 1)]) == 80.0,
      'precisão da partida ignora entrada podre')

board = chess.Board()
infos = [{'score': chess.engine.PovScore(chess.engine.Cp(10), chess.WHITE),
          'pv': [chess.Move.from_uci('e2e4')], 'depth': math.nan}]
check(_extract_candidates(infos, board)[0]['depth'] is None,
      'depth NaN do motor não derruba a extração')
dup = [
    {'score': chess.engine.PovScore(chess.engine.Cp(-500), chess.WHITE),
     'pv': [chess.Move.from_uci('e2e4')], 'depth': 10},
    {'score': chess.engine.PovScore(chess.engine.Cp(500), chess.WHITE),
     'pv': [chess.Move.from_uci('e2e4')], 'depth': 20},
    {'score': chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE),
     'pv': [chess.Move.from_uci('d2d4')], 'depth': 20},
]
extracted = _extract_candidates(dup, board)
check(extracted[0]['uci'] == 'e2e4' and extracted[0]['cp'] == 500,
      'linha duplicada do motor fica com a melhor avaliação')

# --- Passada 2: MultiPV incompleto e recaptura por valor ----------------
start = chess.Board()
after = start.copy()
move = chess.Move.from_uci('e2e4')
after.push(move)
features = [{'legal_count': 20, 'tactical_count': 0, 'in_check': False,
             'phase': 'opening', 'terminal': False}] * 2
evaluations = [
    {'cp': 20, 'mate': None, 'win_white': 52.0, 'multipv': 5,
     'candidates': [{'uci': 'e2e4', 'cp': 20, 'mate': None,
                     'win_white': 52.0, 'depth': 20}],
     'depth': 20, 'seconds': 0.2},
    {'cp': 20, 'mate': None, 'win_white': 52.0, 'multipv': 5,
     'candidates': [], 'depth': 20, 'seconds': 0.2},
]
built = _build_contexts([start, after], [move], ['e2e4'], evaluations,
                        features, [None])
check(built[0].reasonable_count >= 6,
      'MultiPV incompleto não finge escassez de alternativas')


def contexts_of(sans):
    position = chess.Board()
    boards = [position.copy()]
    moves = []
    for san in sans.split():
        moves.append(position.push_san(san))
        boards.append(position.copy())
    feats = [analysis._position_features(b) for b in boards]
    evals = [{'cp': 0, 'mate': None, 'win_white': 50.0, 'multipv': 5,
              'candidates': [], 'depth': 1, 'seconds': 0.1}
             for _ in boards]
    return _build_contexts(boards, moves, [m.uci() for m in moves],
                           evals, feats, [None] * len(moves))


# Peão recaptura cavalo: óbvia. Dama recaptura torre: não é óbvia.
check(contexts_of('e4 d5 exd5 Qxd5 Nc3 Qd8')[0].obvious_recapture is False
      and contexts_of('e4 Nf6 e5 Nd5 c4 Nb6 d4 d6 exd6 cxd6')[-1]
      .obvious_recapture is True,
      'recaptura óbvia depende do valor das peças')
# En passant nunca é recaptura: o lance anterior é avanço duplo.
ep = contexts_of('e4 a6 e5 d5 exd6')
check(ep[-1].obvious_recapture is False,
      'captura en passant não é marcada como recaptura')

# --- Passada 3: prazo, reuso, retry e refinamento adaptativo ------------
class CountingEngine:
    def __init__(self, fail_first=False):
        self.calls = 0
        self.fail_first = fail_first

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def configure(self, _options):
        pass

    def analyse(self, position, _limit, multipv=1):
        self.calls += 1
        if self.fail_first and self.calls == 1:
            raise RuntimeError('falha transitória')
        infos = []
        for index, legal in enumerate(list(position.legal_moves)[:multipv]):
            cp = 30 - 10 * index
            if position.turn == chess.BLACK:
                cp = -cp
            infos.append({'score': chess.engine.PovScore(
                chess.engine.Cp(cp), chess.WHITE),
                'pv': [legal], 'depth': 20})
        return infos


def uci_line(sans):
    position = chess.Board()
    return [position.push_san(san).uci() for san in sans.split()]


# Posição repetida (vai e volta de cavalos) não busca de novo.
engine = CountingEngine()
result = analyze_game(uci_line('Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1 Ng8'),
                      total_budget=2.0,
                      engine_factory=lambda timeout=15.0: engine)
check(engine.calls < 9, 'posição repetida reaproveita a avaliação')
check(result['history_hash'] == hashlib.sha256(
    '\n'.join(uci_line('Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1 Ng8'))
    .encode()).hexdigest(), 'análise carrega o hash do histórico')
check(all('cp_played' in item for item in result['moves']),
      'cp do lance jogado separado do cp da posição seguinte')

flaky = CountingEngine(fail_first=True)
result = analyze_game(uci_line('e4 e5 Nf3 Nc6'), total_budget=2.0,
                      engine_factory=lambda timeout=15.0: flaky)
check(len(result['moves']) == 4,
      'falha numa posição tenta de novo curto, sem perder a revisão')

short = _refinement_allocations([10.0, 9.0], 7.0, [0.2, 0.2])
check(abs(sum(short.values()) - 7.0) < 1e-9
      and max(short.values()) > analysis.ANALYSIS_MAX_REFINEMENT_SECONDS,
      'partida curta usa o pool com teto adaptativo')
many = _refinement_allocations([1.0] * 80, 25.2, [0.2] * 80)
check(max(many.values()) <= analysis.ANALYSIS_MAX_REFINEMENT_SECONDS + 1e-9,
      'com muitas críticas o teto continua 2,2 s')

terminal = analyze_position(chess.Board(
    'rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'),
    engine_factory=lambda timeout=15.0: CountingEngine())
check(terminal['mate'] == 0 and terminal['win_white'] == 0.0,
      'mate já entregue é mate 0 com chance 0')

# --- Passada 4: cache profundo, hash e cliente ---------------------------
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


def payload_for(moves, **overrides):
    payload = {
        'precision_version': PRECISION_VERSION,
        **analysis_cache_versions(),  # Beta 137: engine/book atuais
        'history_hash': hashlib.sha256(
            '\n'.join(moves).encode()).hexdigest(),
        'moves': [{'category': 'bom', 'accuracy': 90.0,
                   'win_before': 50.0, 'win_after': 49.0}
                  for _ in moves],
        'positions': [{'win_white': 50.0, 'cp': 10, 'mate': None}
                      for _ in range(len(moves) + 1)],
        'accuracy': {'white': 90.0, 'black': None},
        'counts': {'white': {'bom': 1}, 'black': {'bom': 1}},  # Beta 129: soma por lado
        'categories': {},
    }
    payload.update(overrides)
    return json.dumps(payload)


moves = ['e2e4', 'e7e5']
check(game_module._cached_analysis(
    FakeConnection(payload_for(moves)), 'g', 2, moves) is not None,
    'cache íntegro com hash do histórico reaproveita')
check(game_module._cached_analysis(
    FakeConnection(payload_for(moves)), 'g', 2, ['d2d4', 'd7d5']) is None,
    'mesmo tamanho com lances diferentes não reaproveita cache')
bad_category = payload_for(moves)
bad_category = bad_category.replace('"bom"', '"inventado"', 1)
check(game_module._cached_analysis(
    FakeConnection(bad_category), 'g', 2, moves) is None,
    'cache com categoria inventada recalcula')
nan_payload = payload_for(moves).replace('90.0', 'NaN', 1)
check(game_module._cached_analysis(
    FakeConnection(nan_payload), 'g', 2, moves) is None,
    'cache com NaN recalcula')

html = read('templates', 'index.html', 'index.html')
check('exploreRequestSeq' in html
      and 'requestSeq === exploreRequestSeq' in html,
      'exploração ignora resposta fora de ordem')
check('MINERAL_ORDER' in html, 'contadores ordenados por raridade')
check('Number.isFinite(Number(rawPos.win_white))' in html,
      'barrinha saneia número podre')
game_py = read('blueprints', 'game.py')
check('@rate_limit(max_requests=GAME_ANALYSIS_POSITION_RATE_LIMIT, window_seconds=GAME_RATE_WINDOW_SECONDS)\ndef analysis_position' in game_py,  # Beta 182: constante nomeada, mesmo valor 30/60
      'exploração com rate limit que não monopoliza o motor')

stats = opening_book_stats()
check(stats['loaded'] and stats['positions'] == 7983  # Beta 111: + posição inicial
      and stats['named'] == 3865,
      'banco de aberturas continua completo após o endurecimento')
book_py = read('core', 'opening_book.py')
check('readline(4097)' in book_py and 'ord(ch) == 127' in book_py,
      'loader do banco limita linha e rejeita DEL')

# --- Passada 5: casos reais ----------------------------------------------
fools = analyze_game(uci_line('f3 e5 g4 Qh4#'), total_budget=2.0,
                     engine_factory=lambda timeout=15.0: CountingEngine())
check(fools['moves'][-1]['accuracy'] == 100.0,
      'mate do pastor segue com precisão 100')
try:
    analyze_game(['e2e4'] * 1001, total_budget=1.0)
    raised = False
except ValueError:
    raised = True
check(raised, 'histórico gigante recusado antes de montar tabuleiros')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta76 ok')
