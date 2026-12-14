"""Beta 312: latencia do GET /auth/me — total de conquistas fundido
na SELECT dos selos.

Antes (Beta 311): build_auth_payload fazia 2 statements em toda
chamada do /auth/me so para os selos — um COUNT(*) separado e a
SELECT dos 100 mais recentes. Agora o total e uma subconsulta
escalar na mesma SELECT (o total e o mesmo em todas as linhas;
sem nenhuma linha, o total e 0 por definicao). Ordem, LIMIT,
saneamento BLOB e payload seguem identicos. Medido local
(sonda 311 vs 312): /auth/me quente 8 -> 7 SQL no trace (1
statement a menos na conexao do payload), payload identico
campo a campo nas variantes quente/hash errado/sem selos/selo
BLOB.
DATABASE_PATH=/tmp/b312.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta312.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b312.db')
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

app = _install(xadrez.app)
errors = []
PW = 'Capy!312xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-311)
_stats = {'sql': 0, 'queries': [], 'conn': 0}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
    _stats['conn'] += 1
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
    limiter._requests.clear()
    _stats['sql'] = 0
    _stats['queries'] = []
    _stats['conn'] = 0
    result = fn()
    return result, _stats['sql'], list(_stats['queries']), _stats['conn']


a = client('qa312a')
b = client('qb312b')
c = client('qc312c')
with get_db() as conn:
    for i in range(150):
        conn.execute(
            "INSERT INTO achievements (username, seal, earned_at) VALUES (?, ?, ?)",
            ('qa312a', f'selo{i:03d}', f'2026-01-01 00:{i // 60:02d}:{i % 60:02d}'))
    conn.execute(
        "INSERT INTO achievements (username, seal, earned_at) VALUES (?, ?, ?)",
        ('qc312c', sqlite3.Binary(b'selo-blob'), '2026-01-03 00:00:00'))
    conn.execute(
        "INSERT INTO achievements (username, seal, earned_at) VALUES (?, ?, ?)",
        ('qc312c', 'selo-normal', '2026-01-04 00:00:00'))

# 1a chamada: repara o hash da foto (avatar vazio -> '0'); as
# seguintes sao a quente medida.
r1 = a.get('/auth/me')
check(r1.status_code == 200, 'qa /auth/me 1a chamada 200')

(body, sql_n, queries, _conn) = counted(lambda: a.get('/auth/me'))
check(body.status_code == 200, 'qa /auth/me quente 200')
me = body.get_json(silent=True) or {}
ach_q = [q for q in queries if 'achievements' in q]
check(len(ach_q) == 1,
      f'conquistas em 1 statement na quente (veio {len(ach_q)})')
check('COUNT(*)' in ach_q[0] and 'AS total' in ach_q[0],
      'o statement unico traz o total como subconsulta escalar')
check(me.get('achievements_total') == 150,
      f"total 150 com 150 selos (veio {me.get('achievements_total')})")
check(me.get('achievements_truncated') is True,
      'truncado=True com 150 selos')
selos = me.get('achievements') or []
check(len(selos) == 100, f'payload limita em 100 selos (veio {len(selos)})')
check(selos[0] == 'selo050' and selos[-1] == 'selo149',
      'ordem cronologica ascendente apos o corte dos 100 mais recentes')

# hash errado do cliente: mesmo payload de conquistas
(body2, _n2, _q2, _c2) = counted(lambda: a.get('/auth/me?avatar_hash=lixo'))
me2 = body2.get_json(silent=True) or {}
check(me2.get('achievements') == selos
      and me2.get('achievements_total') == 150,
      'hash errado mantem selos e total identicos')

# conta sem selo nenhum: total 0 sem linha (o ramo vazio da fusao)
rb = b.get('/auth/me')
meb = rb.get_json(silent=True) or {}
check(rb.status_code == 200 and meb.get('achievements') == []
      and meb.get('achievements_total') == 0
      and meb.get('achievements_truncated') is False,
      'sem selos: lista vazia, total 0, nao truncado')

# selo BLOB decodifica como antes (Beta 93) e entra no total
rc = c.get('/auth/me')
mec = rc.get_json(silent=True) or {}
check(rc.status_code == 200 and mec.get('achievements_total') == 2
      and mec.get('achievements') == ['selo-blob', 'selo-normal'],
      'selo BLOB decodificado e contado no total')

# guarda por fonte: nenhum COUNT solto de conquistas restou no auth
_auth_src = open(os.path.join(ROOT, 'blueprints', 'auth.py'),
                 encoding='utf-8').read()
check('SELECT COUNT(*) AS total FROM achievements' not in _auth_src,
      'COUNT solto de conquistas removido do auth.py')
check('(SELECT COUNT(*) FROM achievements' in _auth_src,
      'subconsulta escalar do total presente no auth.py')

# anonimo segue 401 sem vazar payload
anon = app.test_client()
ra = anon.get('/auth/me')
check(ra.status_code == 401, 'anonimo 401 no /auth/me')

print()
if errors:
    print(f'{len(errors)} FALHA(s):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('test_beta312 PASS')
