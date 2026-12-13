"""Beta 226 (métricas): contadores por área operacional (500#220).

A Beta 224 fechou as métricas do pool do motor (#354) e a Beta 152
os alertas de rajada (#77), mas o item 220 pedia contadores das
áreas de fallback do motor, liquidação perdida, deadlock/busy,
rate-limit e farm. Esta rodada adiciona contadores em memória
(sem PII, nunca levantam exceção) nos pontos centrais existentes
e prova cada um:

- farm_guard: liquidação online com o par já em 3+ liquidações em
  24h (fator 0,5) conta 1; par novo não conta;
- settlement_lost/engine_fallback/engine_busy/rate_limit: os
  pontos de hook existem no código (checagem estrutural, como nas
  rodadas anteriores) e o registro recusa tipo fora da lista.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_metrics.py
"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as handle:
        return handle.read()


from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core import metrics, rating as rating_mod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True

# --- registro de contadores: lista fechada, sem PII, nunca quebra -----
metrics.reset_counters()
# Beta 227 (500#220 fechado): db_busy entra na lista fechada.
check(metrics.counters_snapshot() == {
    'engine_fallback': 0, 'settlement_lost': 0, 'engine_busy': 0,
    'rate_limit': 0, 'farm_guard': 0, 'db_busy': 0},
    'contadores nascem zerados')
check(metrics.record_counter('farm_guard') is True
      and metrics.counters_snapshot()['farm_guard'] == 1,
      'record_counter conta tipo válido')
check(metrics.record_counter('tipo_inventado') is False
      and metrics.record_counter(None) is False
      and metrics.record_counter(123) is False,
      'tipo fora da lista é recusado sem contar')
check(metrics.record_counter('farm_guard') is True
      and metrics.counters_snapshot()['farm_guard'] == 2,
      'contador acumula no processo')

# --- pontos de hook presentes (estrutural) ------------------------------
rating_src = read('core', 'rating.py')
check(rating_src.count("record_counter('settlement_lost')") == 4,
      'rating.py conta liquidação perdida nos 4 pontos de aviso')
check("record_counter('farm_guard')" in rating_src,
      'rating.py conta o anti-farm do par')
analysis_src = read('core', 'analysis.py')
check(analysis_src.count("record_counter('engine_fallback')") == 2,
      'analysis.py conta o fallback p/ heurística (2 pontos)')
engine_src = read('core', 'engine.py')
check(engine_src.count("record_counter('engine_fallback')") == 3,
      'engine.py conta o fallback do lance do bot (3 pontos)')
check(engine_src.count("record_counter('engine_busy')") == 2,
      'engine.py conta busy do pool nos 2 pontos existentes')
security_src = read('core', 'security.py')
check("record_counter('rate_limit')" in security_src,
      'security.py conta o rate-limit recusado')

# --- farm_guard funcional: par repetido conta, par novo não -------------
clients = {}
for name in ('ana226', 'bia226', 'caio226', 'duda226'):
    limiter._requests.clear()
    c = app.test_client()
    check(c.post('/register', json={
        'username': name, 'password': 'senha-forte-226'}).status_code == 200,
        f'registro {name}')
    clients[name] = c
limiter._requests.clear()


def ex(sql, params=()):
    import sqlite3
    db = sqlite3.connect(os.environ['DATABASE_PATH'])
    db.execute(sql, params)
    db.commit()
    db.close()


def make_game(gid, white, black):
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner) VALUES (?, ?, ?, ?, 'pvp', "
       "'resigned', 'white')", (gid, white, black, white))


def prior_settlement(gid, white, black, created_at):
    make_game(gid, white, black)
    for user in (white, black):
        ex("INSERT INTO game_rating_results (game_id, username, kind, "
           "old_rating, new_rating, delta, phase, created_at) "
           "VALUES (?, ?, 'online', 1000, 1010, 10, 'fide', ?)",
           (gid, user, created_at))


def settle(gid, white, black, winner='white'):
    make_game(gid, white, black)
    with get_db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        rating_mod.settle_pvp_ratings(conn, gid, white, black, winner)


ex("UPDATE users SET rating = 1000, calib2_games = 10 "
   "WHERE username IN ('ana226', 'bia226', 'caio226', 'duda226')")
_now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
_stamp = _now.strftime('%Y-%m-%d %H:%M:%S')

# par novo: fator integral, nada conta
metrics.reset_counters()
settle('g226novo', 'ana226', 'bia226')
check(metrics.counters_snapshot()['farm_guard'] == 0,
      'par novo liquida sem contar farm_guard')

# par com 3 liquidações em 24h: fator 0,5, conta 1
for i in range(3):
    prior_settlement(f'g226prior{i}', 'caio226', 'duda226', _stamp)
metrics.reset_counters()
settle('g226farm', 'caio226', 'duda226')
check(metrics.counters_snapshot()['farm_guard'] == 1,
      'par repetido (fator < 1) conta 1 farm_guard')

print()
if errors:
    print(f'{len(errors)} FALHA(S): {errors}')
    sys.exit(1)
print('test_beta226_metrics: tudo ok')
