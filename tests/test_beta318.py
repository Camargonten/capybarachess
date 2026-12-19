"""Beta 318: latencia no detalhe do clube — contagens de mensagens fundidas.

Antes (Beta 317): _club_extra_payload fazia 2 COUNTs sequenciais em
club_messages (total historico + semana corrente) a cada
GET /clubs/<id>. Agora viram 1 SELECT com COUNT(*) AS total_n +
COALESCE(SUM(CASE...), 0) AS week_n, com o mesmo predicado CAST da
semana (CAST(sent_at AS TEXT) >= ? AND < ?) e o mesmo filtro
club_id = ?. Medido local (sonda 317 vs 318): membro quente 37 -> 36
SQL no trace; visitante 23 -> 22; clube vazio 36 -> 35; payloads
identicos campo a campo (so timestamps da semeadura diferem entre
as duas sondas).
DATABASE_PATH=/tmp/b318.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import ast as _ast
import datetime
import inspect
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b318.db')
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
from core.db_postgres import translate_sql  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402
import blueprints.social as social_mod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!318xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-317)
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


def make_club(c, name, username):
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET coins = 100000 WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
            (username,))
    r = c.post('/clubs/create', json={
        'name': name, 'description': 't', 'badge_id': 1,
        'privacy': 'public', 'password': '', 'min_rating': 0})
    assert r.status_code == 200, (name, r.status_code, r.data[:160])
    return r.get_json()['club_id']


def seed_messages(club_id, sender, n_week, n_old):
    now = datetime.datetime.utcnow()
    wk = now.strftime('%Y-%m-%d %H:%M:%S')
    old = (now - datetime.timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')
    with get_db() as conn:
        for i in range(n_week):
            conn.execute(
                "INSERT INTO club_messages (club_id, sender, content, sent_at) VALUES (?,?,?,?)",
                (club_id, sender, f'semana {i}', wk))
        for i in range(n_old):
            conn.execute(
                "INSERT INTO club_messages (club_id, sender, content, sent_at) VALUES (?,?,?,?)",
                (club_id, sender, f'velha {i}', old))


FUSED = 'COALESCE(SUM(CASE WHEN CAST(sent_at AS TEXT)'
OLD_TOTAL = 'SELECT COUNT(*) AS n FROM club_messages WHERE club_id = ?'
OLD_WEEK = 'AND CAST(sent_at AS TEXT) >= ? AND CAST(sent_at AS TEXT) < ?'

# 1) membro quente: 3 da semana + 2 velhas -> missao 3, relatorio 3,
#    SELECT fundida 1x e nenhum dos COUNTs antigos
lider = client('lider318t')
cid = make_club(lider, 'Clube Teste 318', 'lider318t')
seed_messages(cid, 'lider318t', 3, 2)
r, n_sql, queries, _conn = counted(lambda: lider.get(f'/clubs/{cid}'))
body = r.get_json(silent=True) or {}
extra = body.get('extra') or {}
check(r.status_code == 200, 'membro: detalhe do clube 200')
check(sum(1 for q in queries if FUSED in q) == 1,
      'SELECT fundida de mensagens roda 1x')
check(not any(OLD_TOTAL in q for q in queries),
      'sem COUNT separado do total')
check(not any(OLD_WEEK in ' '.join(q.split()) and FUSED not in q
              for q in queries if 'club_messages' in q),
      'sem COUNT separado da semana')
missions = {m['key']: m for m in extra.get('missions') or []}
check(missions.get('messages', {}).get('progress') == 3,
      'missao messages: 3 da semana (velhas fora)')
check((extra.get('weekly_report') or {}).get('messages') == 3,
      'relatorio semanal: 3 mensagens')
check(n_sql == 28, f'membro quente: 28 SQL (veio {n_sql})')  # Ciclo 4: cache identidades+fusões  # Beta 320: check-ins fundidos (-1)

# 2) visitante: contagens zeradas no payload (Beta 138) sem calcular (Ciclo 13)
visit = client('visit318t')
r, n_sql, queries, _conn = counted(lambda: visit.get(f'/clubs/{cid}'))
extra_v = (r.get_json(silent=True) or {}).get('extra') or {}
check(r.status_code == 200, 'visitante: 200')
check(sum(1 for q in queries if FUSED in q) == 0,
      'visitante: sem SELECT fundida (Ciclo 13 pula contagem zerada)')
check((extra_v.get('weekly_report') or {}).get('messages') == 0,
      'visitante: relatorio zerado (Beta 138)')
check(n_sql == 12, f'visitante: 12 SQL (veio {n_sql})')  # Ciclo 13: sem war_points/contagens zeradas  # Ciclo 4: cache identidades+fusões

# 3) anônimo: 401 sem tocar o banco
anon = app.test_client()
r, n_sql, _q, _c = counted(lambda: anon.get(f'/clubs/{cid}'))
check(r.status_code == 401, 'anonimo: 401')
check(n_sql == 0, f'anonimo: 0 SQL (veio {n_sql})')

# 4) clube sem mensagens: total 0 / semana 0 pelo COALESCE, sem 500
cid_vazio = make_club(lider, 'Clube Vazio 318', 'lider318t')
r, n_sql, queries, _conn = counted(lambda: lider.get(f'/clubs/{cid_vazio}'))
extra_e = (r.get_json(silent=True) or {}).get('extra') or {}
check(r.status_code == 200, 'clube vazio: 200')
check((extra_e.get('weekly_report') or {}).get('messages') == 0,
      'clube vazio: semana 0 (COALESCE)')
check(n_sql == 28, f'clube vazio: 28 SQL (veio {n_sql})')  # Ciclo 4  # Beta 320: -1

# 5) chat50: 50 mensagens no total desbloqueia a conquista (total_n)
cid50 = make_club(lider, 'Clube Chat50 318', 'lider318t')
seed_messages(cid50, 'lider318t', 50, 0)
r = lider.get(f'/clubs/{cid50}')
extra50 = (r.get_json(silent=True) or {}).get('extra') or {}
ach50 = {a['key']: a for a in extra50.get('achievements') or []}
check(r.status_code == 200 and ach50.get('chat50', {}).get('unlocked') is True,
      'chat50 desbloqueado com 50 no total')

# 6) guarda de fonte + traducao PostgreSQL da SELECT fundida
src_social = inspect.getsource(social_mod)
check('AS total_n' in src_social and 'AS week_n' in src_social,
      'fonte: COUNT total_n + SUM week_n')
check(src_social.count(OLD_TOTAL) == 0 and src_social.count('AS n FROM club_messages') == 0,
      'fonte: nenhum COUNT separado de mensagens restou')
_tree = _ast.parse(inspect.getsource(social_mod))
fused_sql = None
for _node in _ast.walk(_tree):
    if isinstance(_node, _ast.FunctionDef) and _node.name == '_club_extra_payload':
        for _sub in _ast.walk(_node):
            if isinstance(_sub, _ast.Call) and _sub.args:
                _parts = [n.value for n in _ast.walk(_sub.args[0])
                          if isinstance(n, _ast.Constant) and isinstance(n.value, str)]
                _joined = ''.join(_parts)
                if 'week_n' in _joined:
                    fused_sql = _joined
check(fused_sql is not None and fused_sql.count('?') == 6,
      'fonte: SQL fundida com 6 placeholders (Beta 320 somou o ramo chk)')
tr = translate_sql(fused_sql or '')
check('?' not in tr.sql and tr.sql.count('%s') == 6,
      'PG: 6 placeholders ? -> %s, sem residuo (Beta 320)')
check('COALESCE(SUM(CASE WHEN' in tr.sql and 'CAST(sent_at AS TEXT)' in tr.sql,
      'PG: COALESCE/SUM(CASE) e CAST sobrevivem a traducao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta320 PASS')
