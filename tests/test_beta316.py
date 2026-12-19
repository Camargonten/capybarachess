"""Beta 316: latencia do /ranking/online — total fundido na SELECT do ranking.

Antes (Beta 315): o GET /ranking/online (poll de 15 s) fazia a SELECT
do top 100 e, logo depois, um SELECT COUNT(*) separado so para o
total_players do payload (2 statements no caminho quente anonimo).
Agora o total e uma subconsulta escalar na mesma SELECT (padrao da
Beta 312 no /auth/me): 1 statement a menos por chamada, payload
identico. Sem nenhuma linha ranqueada, o total e 0 por definicao
(nenhum usuario com rating => COUNT tambem daria 0). Medido local
(sonda 315 vs 316, probe316.py): anonimo quente 2 -> 1 SQL; logado
no topo 3 -> 2; logado fora do top 100, 5 -> 4; payloads identicos
campo a campo nos cinco casos.
DATABASE_PATH=/tmp/b316.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b316.db')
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
PW = 'Capy!316xyz'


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


# Contagem de SQL por requisicao (mesmo truque da sonda): envolve as
# conexoes novas com trace callback durante a chamada.
_stats = {'sql': 0}
_orig = dbmod.get_db_connection


def _counting():
    c = _orig()
    try:
        c.set_trace_callback(lambda _s: _stats.__setitem__('sql', _stats['sql'] + 1))
    except Exception:
        pass
    return c


def get_counted(cl, path):
    dbmod.get_db_connection = _counting
    _stats['sql'] = 0
    try:
        r = cl.get(path)
    finally:
        dbmod.get_db_connection = _orig
    return r, _stats['sql']


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


social_src = read('blueprints', 'social.py')
# Ciclo 7: rating efetivo calculado 1x na CTE eff materializada,
# total por COUNT(*) OVER () no top100, corte antes do detalhe.
check('COUNT(*) OVER () AS total_players' in social_src
      and "WITH eff AS MATERIALIZED (" in social_src
      and 'WHERE rating IS NOT NULL' in social_src
      and 'LIMIT {ONLINE_RANKING_LIMIT}' in social_src
      # Ciclo 7: COALESCE multilinha na CTE (mesma subquery escalar).
      and "COALESCE((SELECT op.rating FROM online_profiles op" in social_src
      and "AND CAST(op.mode AS TEXT) = '{mode}')," in social_src
      and "u.rating) AS rating" in social_src,
      'total do modo por COUNT(*) OVER () na CTE eff do ranking')
check("conn.execute(\"SELECT COUNT(*) AS n FROM users WHERE rating IS NOT NULL\")" not in social_src,
      'COUNT separado removido do ranking_online')

# --- Banco vazio de ranqueados: total 0 por definicao, sem 500 ---
a = client('qa316a')
b = client('qb316b')
c = client('qc316c')
with get_db() as conn:
    conn.execute("UPDATE users SET rating=NULL WHERE CAST(username AS TEXT) IN ('qa316a','qb316b','qc316c')")
r, sql = get_counted(app.test_client(), '/ranking/online')
d = r.get_json(silent=True) or {}
check(r.status_code == 200 and d.get('ranking') == [] and d.get('total_players') == 0,
      f"sem ranqueados: ranking [] e total 0 ({r.status_code}, {d.get('total_players')})")

# --- Com ranqueados: total exclui rating NULL; quente anonimo = 1 SQL ---
with get_db() as conn:
    conn.execute("UPDATE users SET rating=2100 WHERE CAST(username AS TEXT)='qa316a'")
    conn.execute("UPDATE users SET rating=1800 WHERE CAST(username AS TEXT)='qb316b'")
    # qc316c segue com rating NULL: fora do ranking e fora do total.
r, sql = get_counted(app.test_client(), '/ranking/online')
d = r.get_json(silent=True) or {}
check(r.status_code == 200 and d.get('total_players') == 2,
      f"total conta so quem tem rating ({d.get('total_players')})")
check([x['username'] for x in d.get('ranking') or []] == ['qa316a', 'qb316b'],
      'ordem do ranking intacta (2100 antes de 1800)')
check(sql == 1, f'anonimo quente: 1 SQL ({sql})')
check(d.get('current_user_rank') is None, 'anonimo sem rank proprio')

r, sql = get_counted(a, '/ranking/online')
d = r.get_json(silent=True) or {}
check(d.get('current_user_rank') == 1 and d.get('total_players') == 2,
      f"logado no topo: rank 1 e total 2 ({d.get('current_user_rank')}, {d.get('total_players')})")

r, sql = get_counted(c, '/ranking/online?mode=rapid')
d = r.get_json(silent=True) or {}
check(r.status_code == 200 and d.get('total_players') == 2 and d.get('current_user_rank') is None,
      'logado sem rating: rank None, total igual, modo rapid ok')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta320 PASS')
