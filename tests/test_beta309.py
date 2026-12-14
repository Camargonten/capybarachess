"""Beta 309: latencia do POST /presence/ping (limpeza da gemea BLOB).

Antes (Beta 308): todo ping executava o DELETE da gemea BLOB da propria
presenca (Beta 119) — 5 SQL no trace no ping quente (sessao, BEGIN,
DELETE gemea, INSERT upsert, COMMIT), a cada ~45 s por conta logada.
Agora o DELETE da gemea roda no maximo 1x/60 s por conta/processo (o 1o
ping limpa a propria gemea na hora, contrato da Beta 119 intacto) e a
varredura global da gemea entrou na limpeza periodica de 1 min de
cleanup_ephemeral_sessions (core/db.py), cobrindo quem nao pinga de
novo. Medido local (sonda 308 vs 309): ping quente 5 -> 4 SQL no trace
(endpoint: 2 -> 1 statements), payloads identicos; ping frio (limpeza
do minuto) 12 -> 13 pela varredura. Leituras de presenca toleram a
gemea desde a Beta 124 (EXISTS / ORDER BY last_seen DESC LIMIT 1) —
provado aqui com a gemea presente.
DATABASE_PATH=/tmp/b309.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta309.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b309.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402
import blueprints.social as social_mod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!309xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:  # rerun no mesmo banco local
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo das Betas 297-308)
_stats = {'sql': 0, 'queries': []}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
    conn = _orig_get_conn()
    try:
        conn.set_trace_callback(
            lambda s: (_stats.__setitem__('sql', _stats['sql'] + 1),
                       _stats['queries'].append(s)))
    except Exception:
        pass
    return conn


dbmod.get_db_connection = _counting_conn


def counted(fn):
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def has(queries, needle):
    return any(needle in q for q in queries)


def presence_rows(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT typeof(username) AS t, CAST(last_seen_at AS TEXT) AS ls "
            "FROM user_presence WHERE CAST(username AS TEXT) = ? "
            "ORDER BY CAST(last_seen_at AS TEXT) DESC", (username,)).fetchall()


def set_presence(username, modifier):
    with get_db() as conn:
        conn.execute(
            "UPDATE user_presence SET last_seen_at = datetime('now', ?) "
            "WHERE CAST(username AS TEXT) = ?", (modifier, username))


a = client('qa309')
b = client('qb309')
c = client('qc309')

# 1) ping frio grava presenca canonica; ping quente nao repete o DELETE.
r = a.post('/presence/ping', json={})
check(r.status_code == 200 and r.get_json() == {'success': True},
      'ping 1: payload {"success":true}')
rows = presence_rows('qa309')
check(len(rows) == 1 and rows[0]['t'] == 'text',
      'ping 1: presenca TEXT unica gravada')
r, n1, q1 = counted(lambda: a.post('/presence/ping', json={}))
check(r.status_code == 200 and r.get_json() == {'success': True},
      'ping quente: payload igual')
check(not has(q1, 'username <> CAST(username AS TEXT)'),
      'ping quente: sem DELETE da gemea (throttle Beta 309)')
check(n1 <= 4, f'ping quente <= 4 SQL no trace (medido na sonda: 4; 308 fazia 5)')

# 2) semantica da Beta 136 intacta: fresca nao regrava, velha/futura sim.
antes = presence_rows('qa309')[0]['ls']
a.post('/presence/ping', json={})
check(presence_rows('qa309')[0]['ls'] == antes,
      'fresca (<30 s): ping nao regrava')
set_presence('qa309', '-40 seconds')
antes = presence_rows('qa309')[0]['ls']
a.post('/presence/ping', json={})
check(presence_rows('qa309')[0]['ls'] > antes,
      'velha (40 s): ping regrava fresca')
set_presence('qa309', '+60 seconds')
a.post('/presence/ping', json={})
with get_db() as conn:
    teto = conn.execute("SELECT datetime('now', '+6 seconds') AS t").fetchone()['t']
check(presence_rows('qa309')[0]['ls'] < teto,
      'futura (+60 s): ping corrige alem da tolerancia')

# 3) contrato Beta 119: so gemea BLOB -> 1o ping da conta normaliza na hora.
with get_db() as conn:
    conn.execute("DELETE FROM user_presence WHERE CAST(username AS TEXT) = 'qc309'")
    conn.execute("INSERT INTO user_presence (username, last_seen_at) "
                 "VALUES (CAST('qc309' AS BLOB), CURRENT_TIMESTAMP)")
check([r['t'] for r in presence_rows('qc309')] == ['blob'],
      'gemea BLOB sozinha semeada')
r = c.post('/presence/ping', json={})
rows = presence_rows('qc309')
check(r.status_code == 200 and len(rows) == 1 and rows[0]['t'] == 'text',
      '1o ping normaliza a gemea BLOB na hora (Beta 119)')
check(social_mod._last_presence_twin_cleanup.get('qc309', 0) > 0,
      'throttle registrou a limpeza da conta')
r, n2, q2 = counted(lambda: c.post('/presence/ping', json={}))
check(r.status_code == 200 and not has(q2, 'username <> CAST(username AS TEXT)'),
      '2o ping da conta: sem DELETE da gemea')

# 4) gemea presente durante o throttle nao muda nada visivel (Beta 124).
with get_db() as conn:
    conn.execute("INSERT INTO user_presence (username, last_seen_at) "
                 "VALUES (CAST('qa309' AS BLOB), datetime('now', '-3600 seconds'))")
a.post('/presence/ping', json={})  # quente: throttle nao limpa agora
check(len(presence_rows('qa309')) == 2,
      'gemea coexiste ate a varredura (janela do throttle)')
with get_db() as conn:
    online = conn.execute(
        "SELECT 1 FROM user_presence WHERE CAST(username AS TEXT) = 'qa309' "
        "AND julianday(CAST(last_seen_at AS TEXT)) BETWEEN "
        "julianday('now', '-90 seconds') AND julianday('now', '+5 seconds')").fetchone()
    ultima = conn.execute(
        "SELECT p.last_seen_at FROM user_presence p "
        "WHERE CAST(p.username AS TEXT) = 'qa309' "
        "ORDER BY CAST(p.last_seen_at AS TEXT) DESC LIMIT 1").fetchone()
check(online is not None, 'EXISTS de online segue verdadeiro com a gemea velha')
check(ultima is not None and ultima['last_seen_at'] == presence_rows('qa309')[0]['ls'],
      'subquery de clube (ORDER BY DESC LIMIT 1) pega a linha fresca')
r = a.get('/ranking/online')
nomes = [x['username'] for x in (r.get_json() or {}).get('ranking', [])]
check(nomes.count('qa309') == 1, 'ranking nao duplica com a gemea presente')

# 5) varredura global de 1 min remove a gemea (ping ou chamada direta).
dbmod._last_queue_cleanup = 0.0
a.post('/presence/ping', json={})
check(len(presence_rows('qa309')) == 1,
      'varredura na limpeza remove a gemea do ping')
with get_db() as conn:
    conn.execute("INSERT INTO user_presence (username, last_seen_at) "
                 "VALUES (CAST('qb309' AS BLOB), datetime('now', '-3600 seconds'))")
check(len(presence_rows('qb309')) == 1 and presence_rows('qb309')[0]['t'] == 'blob',
      'qb309 so com gemea BLOB (nunca pingou)')
dbmod._last_queue_cleanup = 0.0
with get_db() as conn:
    dbmod.cleanup_ephemeral_sessions(conn, 'qa309')
check(presence_rows('qb309') == [],
      'varredura global cobre quem nao pinga de novo')

# 6) anonimo nao pinga nem grava presenca.
anon = app.test_client()
r = anon.post('/presence/ping', json={})
check(r.status_code == 401, 'anonimo: 401')
check(presence_rows('qb309') == [], 'anonimo nao gravou presenca nova')

print()
if errors:
    print(f'{len(errors)} FALHA(S)'); sys.exit(1)
print('Beta 309: todas as verificacoes passaram.')
