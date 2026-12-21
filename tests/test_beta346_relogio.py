"""Beta 346: relogio do bot em 0 encerra a partida (relato do Gabriel).

Politica: bot sem graca de lag (bandeira em <= 0 apos pensar de
verdade), ausencia do jogador nao conta contra o bot (Beta 295),
pensamento real cobrado em /move, resgate, restore e criacao,
incremento so sem estourar, mostrador nunca 0:00 active na vez do
bot. PvP e lag humano intocados.

Rode contra banco descartavel:
    DATABASE_PATH=/tmp/beta346-relogio.db python3 tests/test_beta346_relogio.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if not os.environ.get('DATABASE_PATH'):
    os.environ['DATABASE_PATH'] = os.path.join(
        tempfile.mkdtemp(prefix='beta346-relogio-'), 'test.db')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


# --- unidade: predicados e engine ---
from blueprints.game import bot_clock_expired, clock_expired  # noqa: E402
check(bot_clock_expired(0) and bot_clock_expired(-0.1)
      and not bot_clock_expired(0.01), 'bot: bandeira em <= 0, sem graca')
check(not clock_expired(-0.4) and clock_expired(-0.6),
      'humano: graca de lag de 0,5 s preservada')

import chess  # noqa: E402
from core import engine as engine_mod  # noqa: E402
check(engine_mod.get_bot_move_fide(chess.Board(), 2850, remaining_time=0)
      == (None, 0), 'engine: relogio zerado nem busca')

# teto duro do piso de busca pelo restante
_captured = {}
_orig_candidates = engine_mod.STOCKFISH_CANDIDATES
_orig_ctx = engine_mod.stockfish_engine
_orig_pick = engine_mod._pick_bot_move
try:
    engine_mod.STOCKFISH_CANDIDATES = ['fake']
    from contextlib import contextmanager

    @contextmanager
    def _fake_ctx(**kwargs):
        yield object()

    def _fake_pick(engine, board, rating, profile, think_ms):
        _captured['think_ms'] = think_ms
        return next(iter(board.legal_moves)).uci()

    engine_mod.stockfish_engine = _fake_ctx
    engine_mod._pick_bot_move = _fake_pick
    engine_mod.get_bot_move_fide(chess.Board(), 2850, remaining_time=0.1)
    check(_captured['think_ms'] <= 50,
          f"engine: piso 250ms limitado a restante-50ms ({_captured['think_ms']}ms)")
    engine_mod.get_bot_move_fide(chess.Board(), 2850, remaining_time=1.0)
    check(_captured['think_ms'] == 250,
          f"engine: piso elite mantido com folga ({_captured['think_ms']}ms)")
finally:
    engine_mod.STOCKFISH_CANDIDATES = _orig_candidates
    engine_mod.stockfish_engine = _orig_ctx
    engine_mod._pick_bot_move = _orig_pick

# bot fraco: analyse com Limit(time=...)
_limits = []


class _FakeEngine:
    def analyse(self, board, limit, multipv=None):
        _limits.append(limit)
        move = next(iter(board.legal_moves))
        return [{'pv': [move], 'score': chess.engine.PovScore(
            chess.engine.Cp(0), board.turn)}]


import random as _random
for _seed in range(50):  # pula o lance de blunder ate cair no analyse
    _random.seed(_seed)
    engine_mod._pick_bot_move(_FakeEngine(), chess.Board(), 500, {}, 120)
    if _limits:
        break
check(_limits and _limits[0].time is not None and _limits[0].time <= 0.12,
      f'engine: bot fraco analyse com teto de tempo ({_limits[0].time if _limits else None})')

_kvk = chess.Board('8/8/8/8/8/8/8/K6k b - - 0 1')
check(engine_mod.check_timeout_fide(_kvk, 'black')[0] == 'draw',
      'FIDE: bandeira com adversario so de rei = empate')
_kq = chess.Board('8/8/8/8/8/8/8/KQ5k b - - 0 1')
check(engine_mod.check_timeout_fide(_kq, 'black')[0] == 'white',
      'FIDE: bandeira com material de mate = vitoria')

# --- API ---
import xadrez  # noqa: E402
from blueprints import game as game_mod  # noqa: E402
from core.constants import TIME_CONTROLS  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
client = app.test_client()
r = client.post('/register', json={'username': 'relogio346',
                                   'password': 'Cavalo#xadrez92'})
check(r.status_code == 200, f'registro ({r.status_code})')

fake = {'think_ms': 100, 'move': None, 'sleep': 0.0}


def fake_engine(board, rating, remaining_time=None, raise_on_busy=False,
                min_think_seconds=None):
    if fake['sleep']:
        time.sleep(fake['sleep'])
    move = fake['move'] or next(iter(board.legal_moves)).uci()
    return move, fake['think_ms']


game_mod.get_bot_move_fide = fake_engine


def new_game(tc='60,0', color='white'):
    limiter._requests.clear()  # muitos cenarios seguidos no mesmo minuto
    fake.update(think_ms=100, move=None, sleep=0.0)
    r = client.post('/game/create', json={
        'mode': 'bot', 'color': color, 'time_control': tc,
        'bot_number': 1, 'rated': False})
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()['game_id']


def seed(gid, fen=None, history=None, turn=None, white_time=None,
         black_time=None, last_ago=0.0):
    sets, args = [], []
    if fen is not None:
        sets.append('fen = ?'); args.append(fen)
    if history is not None:
        sets.append('history = ?'); args.append(json.dumps(history))
    if turn is not None:
        sets.append('turn = ?'); args.append(turn)
    if white_time is not None:
        sets.append('white_time = ?'); args.append(white_time)
    if black_time is not None:
        sets.append('black_time = ?'); args.append(black_time)
    sets.append('last_move_time = ?'); args.append(time.time() - last_ago)
    args.append(gid)
    with get_db() as conn:
        conn.execute(f"UPDATE games SET {', '.join(sets)} WHERE id = ?", args)


def abort(gid):
    r = client.post(f'/game/{gid}/resign', json={})
    if r.status_code != 200:
        print('abort falhou', gid, r.status_code, r.get_json())


AFTER_E4 = 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'
AFTER_E4E5 = 'rnb1kbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
H_E4 = [{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'}]
H_E4E5 = H_E4 + [{'uci': 'e7e5', 'san': 'e5', 'turn': 'b'}]

# A) /move: bot pretas ja em 0 nao joga lance extra
gid = new_game()
seed(gid, black_time=0.0, white_time=60)
d = client.post(f'/game/{gid}/move', json={'move': 'e2e4'}).get_json()
check(d.get('game_over') and d.get('status') == 'timeout'
      and d.get('winner') == 'white' and not d.get('bot_move'),
      f"/move bot pretas em 0 = timeout sem lance ({d.get('status')}/{d.get('winner')})")

# B) /move: bot brancas estoura pensando (think 5 s com 0,3 s)
gid = new_game(color='black')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=0.3, black_time=60)
fake.update(think_ms=5000)
d = client.post(f'/game/{gid}/move', json={'move': 'e7e5'}).get_json()
check(d.get('game_over') and d.get('status') == 'timeout'
      and d.get('winner') == 'black' and not d.get('bot_move'),
      f"/move bot brancas estourou pensando = timeout ({d.get('status')}/{d.get('winner')})")

# C) incremento salva quem nao estourou; nao ressuscita quem estourou
gid = new_game(tc='60,1', color='black')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=2.0, black_time=60)
fake.update(think_ms=1000)
d = client.post(f'/game/{gid}/move', json={'move': 'e7e5'}).get_json()
check(not d.get('game_over') and d.get('bot_move')
      and abs(d.get('white_time', 0) - 2.0) < 0.15,
      f"incremento: 2,0 - 1,0 + 1 = 2,0 ativo ({d.get('white_time')})")
abort(gid)
gid = new_game(tc='60,1', color='black')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=0.5, black_time=60)
fake.update(think_ms=1000)
d = client.post(f'/game/{gid}/move', json={'move': 'e7e5'}).get_json()
check(d.get('game_over') and d.get('winner') == 'black',
      'incremento nao ressuscita bot estourado')

# D) jogador estoura de verdade
gid = new_game()
seed(gid, white_time=0.1, black_time=60, last_ago=5.0)
d = client.post(f'/game/{gid}/move', json={
    'move': 'e2e4', 'client_elapsed_ms': 5000}).get_json()
check(d.get('game_over') and d.get('winner') == 'black',
      f"jogador estourou = timeout ({d.get('winner')})")

# E) resgate em todos os ritmos preset: bot 0,4 pensando 1 s cai
for tc in TIME_CONTROLS:
    gid = new_game(tc=tc)
    seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
         white_time=float(tc.split(',')[0]), black_time=0.4, last_ago=10.0)
    fake.update(think_ms=1000)
    d = client.get(f'/game/{gid}/state').get_json()
    check(d.get('status') == 'timeout' and d.get('winner') == 'white',
          f"resgate {tc}: bot estourou pensando = timeout ({d.get('status')})")

# E2) resgate sobrevivendo: ausencia longa nao conta, pensamento conta
gid = new_game(tc='60,1')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=5.0, last_ago=3600.0)
fake.update(think_ms=1000)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'active' and 4.8 <= d.get('black_time', 0) <= 5.1,
      f"resgate: ausencia 1h nao conta, think 1s + inc 1 ({d.get('black_time')})")
abort(gid)

# E3) fallback do resgate (think=0) cobra a parede real
gid = new_game()
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=0.2, last_ago=30.0)
fake.update(think_ms=0, sleep=0.35)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'white',
      f"resgate fallback: parede 0,35s com 0,2s = timeout ({d.get('status')})")

# F) mate pensando alem do relogio = timeout, nao mate
gid = new_game()
seed(gid, fen='rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2',
     history=[{'uci': 'f2f3', 'san': 'f3', 'turn': 'w'},
              {'uci': 'e7e5', 'san': 'e5', 'turn': 'b'},
              {'uci': 'g2g4', 'san': 'g4', 'turn': 'w'}],
     turn='b', white_time=60, black_time=1.0, last_ago=10.0)
fake.update(think_ms=5000, move='d8h4')
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'white',
      f"mate no estouro nao vale ({d.get('status')}/{d.get('winner')})")

# G) material insuficiente do jogador = empate FIDE
gid = new_game()
seed(gid, fen='8/8/8/8/8/8/8/K6k b - - 0 1',
     history=H_E4, turn='b', white_time=60, black_time=0.0, last_ago=10.0)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') in ('timeout', 'draw', 'insufficient_material') and d.get('winner') == 'draw',
      f"material insuficiente = empate ({d.get('status')}/{d.get('winner')})")

# H) claim: bot gravado 0 cai; bot 0,3 com ausencia nao cai e
#    mostrador nao mostra 0 active
gid = new_game()
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=0.0, last_ago=1.0)
d = client.post(f'/game/{gid}/claim_timeout', json={}).get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'white',
      f"claim bot em 0 = timeout ({d.get('status')})")
gid = new_game()
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=0.3, last_ago=100.0)
d = client.post(f'/game/{gid}/claim_timeout', json={}).get_json()
check(d.get('success') is False,
      'claim negado: ausencia nao derruba bot com 0,3 gravado')
fake.update(think_ms=100)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'active' and d.get('black_time', 0) > 0,
      f"poll resgata e relogio do bot > 0 ({d.get('black_time')})")
abort(gid)

# H2) mostrador do /state na vez do bot nunca 0 active (sem resgate:
#     lease ocupada simulada por last_move recente + relogio baixo)
gid = new_game()
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=0.3, last_ago=0.1)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'active' and d.get('black_time', 0) > 0
      and d.get('bot_pending') is True,
      f"mostrador bot > 0 active + bot_pending ({d.get('black_time')})")
abort(gid)

# I) premove sem entrega verificada nao ressuscita; honesto fica
gid = new_game()
seed(gid, fen=AFTER_E4E5, history=H_E4E5, turn='w',
     white_time=1.0, black_time=60, last_ago=1.2)
d = client.post(f'/game/{gid}/move', json={
    'move': 'd2d4', 'is_premove': True, 'client_elapsed_ms': 0}).get_json()
check(d.get('game_over') and d.get('winner') == 'black',
      f"premove sem entrega apos zero na parede = timeout ({d.get('winner')})")
gid = new_game()
seed(gid, fen=AFTER_E4E5, history=H_E4E5, turn='w',
     white_time=60, black_time=60, last_ago=0.0)
client.get(f'/game/{gid}/state')  # entrega verificada desta posicao
seed(gid, white_time=1.0, last_ago=1.2)
fake.update(think_ms=100)
d = client.post(f'/game/{gid}/move', json={
    'move': 'd2d4', 'is_premove': True, 'client_elapsed_ms': 0}).get_json()
check(not d.get('game_over') and d.get('bot_move'),
      'premove honesto com entrega verificada sobrevive')
abort(gid)

# J) lag humano preservado
gid = new_game()
seed(gid, white_time=1.0, black_time=60, last_ago=1.3)
fake.update(think_ms=100)
d = client.post(f'/game/{gid}/move', json={
    'move': 'e2e4', 'client_elapsed_ms': 900}).get_json()
check(not d.get('game_over') and d.get('bot_move'),
      'lag humano: lance a tempo com rede lenta sobrevive')
abort(gid)

# K) restore: saved_at descontado, zerado nao restaura, bot pensando
r = client.post('/game/restore', json={
    'history': ['e2e4', 'e7e5'], 'bot_number': 1, 'color': 'white',
    'time_control': '60,0', 'white_time': 30, 'black_time': 60,
    'saved_at': int((time.time() - 40) * 1000)})
check(r.status_code == 400,
      f"restore: idade do snapshot zera jogador = nao restaura ({r.status_code})")
fake.update(think_ms=100)
r = client.post('/game/restore', json={
    'history': ['e2e4'], 'bot_number': 1, 'color': 'white',
    'time_control': '60,0', 'white_time': 60, 'black_time': 30,
    'saved_at': int((time.time() - 3600) * 1000)})
check(r.status_code == 200,
      f"restore: vez do bot desconto com teto 12s ({r.status_code})")
if r.status_code == 200:
    abort(r.get_json()['game_id'])
fake.update(think_ms=5000)
r = client.post('/game/restore', json={
    'history': ['e2e4'], 'bot_number': 1, 'color': 'white',
    'time_control': '60,0', 'white_time': 60, 'black_time': 0.5,
    'saved_at': int(time.time() * 1000)})
check(r.status_code == 400,
      f"restore: bot estourou pensando = nao restaura ({r.status_code})")

# L) draw_offer alinhado ao claim (ausencia nao derruba bot)
gid = new_game()
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=60, black_time=5.0, last_ago=100.0)
r = client.post(f'/game/{gid}/draw_offer', json={})
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') in ('active', 'timeout') and r.status_code != 500,
      f"draw_offer sem 500 ({r.status_code})")
with get_db() as conn:
    row = conn.execute('SELECT status FROM games WHERE id = ?',
                       (gid,)).fetchone()
check(row[0] == 'active',
      f"draw_offer nao derrubou bot pela ausencia ({row[0]})")
abort(gid)


# --- Juiz Beta 346: bandeira gravada do bot independente da vez ---
# Bot pretas em 0, vez do jogador (brancas): state/claim/move/settle.
for via in ('state', 'claim', 'move', 'settle'):
    gid = new_game()
    seed(gid, fen=AFTER_E4E5, history=H_E4E5, turn='w',
         white_time=60, black_time=0.0, last_ago=1.0)
    if via == 'state':
        d = client.get(f'/game/{gid}/state').get_json()
    elif via == 'claim':
        d = client.post(f'/game/{gid}/claim_timeout', json={}).get_json()
    elif via == 'move':
        # ambos zerados na parede: bandeira antiga do bot primeiro
        seed(gid, white_time=0.1, last_ago=5.0)
        d = client.post(f'/game/{gid}/move', json={
            'move': 'd2d4', 'client_elapsed_ms': 5000}).get_json()
    else:
        r = client.post(f'/game/{gid}/draw_offer', json={})
        d = r.get_json()
    check(d.get('status') == 'timeout' and d.get('winner') == 'white',
          f"juiz bot pretas 0 vez do jogador via {via} = timeout brancas ({d.get('status')}/{d.get('winner')})")

# Bot brancas em 0, vez do jogador (pretas): state/claim/move.
for via in ('state', 'claim', 'move'):
    gid = new_game(color='black')
    seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
         white_time=0.0, black_time=60, last_ago=1.0)
    if via == 'state':
        d = client.get(f'/game/{gid}/state').get_json()
    elif via == 'claim':
        d = client.post(f'/game/{gid}/claim_timeout', json={}).get_json()
    else:
        seed(gid, black_time=0.1, last_ago=5.0)
        d = client.post(f'/game/{gid}/move', json={
            'move': 'e7e5', 'client_elapsed_ms': 5000}).get_json()
    check(d.get('status') == 'timeout' and d.get('winner') == 'black',
          f"juiz bot brancas 0 vez do jogador via {via} = timeout pretas ({d.get('status')}/{d.get('winner')})")

# Mate nao passa na frente da bandeira caida (nem do jogador, nem do bot)
gid = new_game()
seed(gid, fen='r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 0 4',
     history=H_E4E5, turn='b', white_time=60, black_time=0.0, last_ago=1.0)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'white',
      f"juiz mate do jogador apos bandeira = timeout ({d.get('status')})")
gid = new_game()
seed(gid, fen='rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3',
     history=H_E4, turn='w', white_time=60, black_time=0.0, last_ago=1.0)
d = client.post(f'/game/{gid}/claim_timeout', json={}).get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'white',
      f"juiz mate do bot com bandeira caida nao vale ({d.get('status')}/{d.get('winner')})")

# Criacao: bot brancas estoura pensando o 1o lance = nasce timeout,
# sem lance gravado e sem partida ativa.
limiter._requests.clear()
fake.update(think_ms=100, move=None, sleep=0.0)
_orig_elapsed = game_mod._bot_clock_elapsed
game_mod._bot_clock_elapsed = lambda started, think: 61.0
try:
    r = client.post('/game/create', json={
        'mode': 'bot', 'color': 'black', 'time_control': '60,0',
        'bot_number': 1, 'rated': False})
finally:
    game_mod._bot_clock_elapsed = _orig_elapsed
d = r.get_json()
check(d.get('status') == 'timeout' and d.get('winner') == 'black'
      and d.get('history') == [] and d.get('white_time') == 0,
      f"juiz criacao estourada nasce timeout sem lance ({d.get('status')}/{d.get('winner')}/{d.get('history')})")
with get_db() as conn:
    row = conn.execute('SELECT status, winner FROM games WHERE id = ?',
                       (d['game_id'],)).fetchone()
check(row[0] == 'timeout' and row[1] == 'black',
      f"juiz criacao gravada timeout no banco ({row[0]}/{row[1]})")

# Restore: saved_at obrigatorio, numerico, finito, nao-futuro.
for label, saved in [('sem saved_at', None), ('futuro', int((time.time() + 3600) * 1000)),
                     ('texto', 'ontem'), ('bool', True)]:
    payload = {'history': [], 'bot_number': 1, 'color': 'white',
               'time_control': '60,0', 'white_time': 60, 'black_time': 60}
    if saved is not None:
        payload['saved_at'] = saved
    r = client.post('/game/restore', json=payload)
    check(r.status_code == 400,
          f"juiz restore {label} recusado ({r.status_code})")

# --- Ultima correcao 346 (juizes) ---
# 3) resign/draw com bandeira do bot caída preservam o relogio de
# quem nao caiu no banco (bot pretas em 0 zerava white_time 60 -> 0).
for via in ('resign', 'draw_offer', 'claim_draw'):
    gid = new_game()
    seed(gid, fen=AFTER_E4E5, history=H_E4E5, turn='w',
         white_time=60, black_time=0.0, last_ago=1.0)
    d = client.post(f'/game/{gid}/{via}', json={}).get_json()
    with get_db() as conn:
        row = conn.execute(
            'SELECT status, winner, white_time, black_time FROM games WHERE id = ?',
            (gid,)).fetchone()
    check(row[0] == 'timeout' and row[1] == 'white'
          and row[2] == 60 and row[3] == 0,
          f"juiz {via} bot pretas caido: jogador preserva 60 no banco ({tuple(row)})")
# espelho: bot brancas caido, jogador de pretas preserva.
gid = new_game(color='black')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=0.0, black_time=60, last_ago=1.0)
client.post(f'/game/{gid}/resign', json={})
with get_db() as conn:
    row = conn.execute(
        'SELECT status, winner, white_time, black_time FROM games WHERE id = ?',
        (gid,)).fetchone()
check(row[0] == 'timeout' and row[1] == 'black'
      and row[2] == 0 and row[3] == 60,
      f"juiz resign bot brancas caido: jogador preserva 60 ({tuple(row)})")

# 4) mostrador do bot vivo (< 50 ms gravado) nunca 0 na vez do jogador.
gid = new_game()
seed(gid, fen=AFTER_E4E5, history=H_E4E5, turn='w',
     white_time=60, black_time=0.03, last_ago=0.0)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'active' and d.get('black_time', 0) > 0,
      f"juiz payload bot pretas 0,03 vez do jogador > 0 ({d.get('black_time')})")
abort(gid)
gid = new_game(color='black')
seed(gid, fen=AFTER_E4, history=H_E4, turn='b',
     white_time=0.03, black_time=60, last_ago=0.0)
d = client.get(f'/game/{gid}/state').get_json()
check(d.get('status') == 'active' and d.get('white_time', 0) > 0,
      f"juiz payload bot brancas 0,03 vez do jogador > 0 ({d.get('white_time')})")
abort(gid)
from blueprints.game import _bot_display_clock  # noqa: E402
check(_bot_display_clock(0.03, True) > 0
      and _bot_display_clock(0.0, True) == 0
      and _bot_display_clock(0.03, False) == 0.0,
      'juiz piso payload: bot vivo > 0, bandeira 0, humano intacto')

# 5) saved_at poucos segundos no futuro (celular adiantado) restaura
# com idade clampada em 0; alem da tolerancia segue recusando.
fake.update(think_ms=100)
r = client.post('/game/restore', json={
    'history': [], 'bot_number': 1, 'color': 'white',
    'time_control': '60,0', 'white_time': 60, 'black_time': 60,
    'saved_at': int((time.time() + 2) * 1000)})
check(r.status_code == 200,
      f"juiz restore saved_at +2s restaura ({r.status_code})")
if r.status_code == 200:
    _gid = r.get_json()['game_id']
    with get_db() as conn:
        row = conn.execute(
            'SELECT white_time FROM games WHERE id = ?', (_gid,)).fetchone()
    check(row[0] == 60,
          f"juiz restore +2s idade clampada em 0, sem desconto ({row[0]})")
    abort(_gid)
r = client.post('/game/restore', json={
    'history': [], 'bot_number': 1, 'color': 'white',
    'time_control': '60,0', 'white_time': 60, 'black_time': 60,
    'saved_at': int((time.time() + 300) * 1000)})
check(r.status_code == 400,
      f"juiz restore saved_at +300s recusado ({r.status_code})")

# --- front executavel (Node): teto autoritativo + piso do bot ---
tpl = read('templates', 'index.html', 'index.html')
for needle, label in [
        ("addEventListener('online'", 'front: online ressincroniza'),
        ('resyncClockOnReturn();', 'front: resync na volta/online'),
        ("addEventListener('pagehide'", 'front: pagehide salva snapshot'),
        ('saved_at: snapshot.savedAt', 'front: restore manda saved_at'),
        ('authoritative', 'front: setClocks autoritativo'),
        ('timeoutClaimBackoffMs', 'front: claim negado com backoff'),
        ('function botClockAtFloor()', 'front: piso do bot detectado'),
        ('botClockAtFloor()))', 'front: tick claim automatico no piso'),
        ('opponentTime <= 0 || botClockAtFloor()', 'front: botao claim no piso'),
        ('playerTime > 0 ? 0.05 : 0', 'front: espectador com piso'),
        ('state.server_time < lastStateServerTime', 'front: guarda server_time')]:
    check(needle in tpl, label)
check(tpl.count('state.server_time < lastStateServerTime') >= 3,
      'front: guarda server_time em poll, sync autoritativo e espectador')
claim_fn = tpl.split('function claimTimeoutNow()')[1].split(
    'async function claimVictoryByTimeout')[0]
check('AbortController' in claim_fn and 'controller.abort()' in claim_fn,
      'front: claim com abort/timeout')

node = subprocess.run(['node', '--version'], capture_output=True, text=True)
if node.returncode == 0:
    start = tpl.index('let turnStartedAt')
    end = tpl.index('function instrumentGameClock')
    snippet = tpl[start:end]
    # advanceClocks fica depois de instrumentGameClock no template
    adv_start = tpl.index('function advanceClocks()')
    adv_end = tpl.index('// Beta 151', adv_start)
    snippet += tpl[adv_start:adv_end]
    harness = """
let __now = 100000;
const performance = { now: () => __now };
let playerTime = 60, opponentTime = 0, clockAnchorAt = __now;
let matchActive = true, clockEnabled = true, localTerminalFreeze = false;
let currentGameId = 'g1', currentGameHistory = [], playerColorChoice = 'white';
let increment = 0, activeGameMeta = { gameType: 'bot' };
let queuedPremoves = [];
const game = { turn: () => 'b', fen: () => 'fen-b' };
function isMyTurnNow() { return false; }
function saveActiveGameSnapshot() {}
""" + snippet + """
const out = [];
setClocks(60, 0);                       // reset: teto do bot em 0
out.push(opponentTime);
setClocks(60, 5);                       // sem autoritativo: preso no teto
out.push(opponentTime);
setClocks(60, 5, 0, { authoritative: true });  // bot jogou: destrava
out.push(opponentTime);
opponentTime = 0.2; clockAnchorAt = __now; __now += 10000;
advanceClocks();                        // aba oculta 10 s na vez do bot
out.push(opponentTime);
activeGameMeta = { gameType: 'pvp' };
opponentTime = 0.2; clockAnchorAt = __now; __now += 10000;
advanceClocks();                        // PvP zera normal
out.push(opponentTime);
console.log(JSON.stringify(out));
"""
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
        fh.write(harness)
        path = fh.name
    try:
        run = subprocess.run(['node', path], capture_output=True, text=True)
        values = json.loads(run.stdout.strip() or '[]')
    finally:
        os.unlink(path)
    check(values == [0, 0, 5, 0.05, 0],
          f'front Node: teto/autoritativo/piso bot/PvP ({values}) {run.stderr[:200]}')
    fmt_start = tpl.index('function formatClock(seconds)')
    fmt = tpl[fmt_start:tpl.index('function botClockAtFloor()', fmt_start)]
    fmt_harness = fmt + """
console.log(JSON.stringify([formatClock(0.05), formatClock(0.5),
  formatClock(0), formatClock(65), formatClock(59.99),
  formatClock(0.005), formatClock(0.041), formatClock(0.009),
  formatClock(0.99), formatClock(0.991), formatClock(0.999),
  formatClock(1.0)]));
"""
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
        fh.write(fmt_harness); fmt_path = fh.name
    try:
        run = subprocess.run(['node', fmt_path], capture_output=True, text=True)
        fmts = json.loads(run.stdout.strip() or '[]')
    finally:
        os.unlink(fmt_path)
    check(fmts and fmts[0]['main'] == '00:00.05' and fmts[1]['main'] == '00:00.50'
          and fmts[2]['main'] == '00:00' and fmts[3]['main'] == '01:05'
          and fmts[4]['main'] == '00:59'
          and fmts[5]['main'] == '00:00.01'
          and fmts[6]['main'] == '00:00.05'
          and fmts[7]['main'] == '00:00.01'
          and fmts[8]['main'] == '00:00.99'
          and fmts[9]['main'] == '00:01.00' and fmts[9]['ms'] == ''
          and fmts[10]['main'] == '00:01.00' and fmts[10]['ms'] == ''
          and fmts[11]['main'] == '00:01' and fmts[11]['ms'] == '.00',
          f'front Node: main nunca 00:00/00:00.100 com tempo vivo ({fmts})')
else:
    check(False, 'node disponivel p/ prova do front')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
