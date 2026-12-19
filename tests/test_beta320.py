"""Beta 320: latencia no detalhe do clube — check-ins da semana fundidos.

Antes (Beta 319): _club_extra_payload fazia a SELECT fundida da Beta
318 (total + semana de club_messages) e, em seguida, um COUNT separado
em club_events (check-ins da semana, kind='checkin') a cada
GET /clubs/<id>. Agora as duas leituras viram 1 UNION ALL rotulado
('msg'/'chk'): cada ramo e um agregado sem GROUP BY (1 linha mesmo no
clube vazio), com os mesmos predicados CAST, a mesma janela
_club_week_bounds e o mesmo filtro club_id = ?. Medido local (sonda
319 vs 320, probe320.py): membro quente 36 -> 35 SQL no trace;
visitante 22 -> 21; clube vazio 35 -> 34; payloads identicos campo a
campo (so timestamps/codigos de convite da semeadura diferem).
DATABASE_PATH=/tmp/b320.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import ast as _ast
import datetime
import inspect
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b320.db')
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
PW = 'Capy!320xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-319)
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


def seed_checkins(club_id, actor, n_week, n_old, n_other_kind_week=0):
    now = datetime.datetime.utcnow()
    wk = now.strftime('%Y-%m-%d %H:%M:%S')
    old = (now - datetime.timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')
    with get_db() as conn:
        for i in range(n_week):
            conn.execute(
                "INSERT INTO club_events (club_id, kind, actor, created_at) VALUES (?,?,?,?)",
                (club_id, 'checkin', actor, wk))
        for i in range(n_old):
            conn.execute(
                "INSERT INTO club_events (club_id, kind, actor, created_at) VALUES (?,?,?,?)",
                (club_id, 'checkin', actor, old))
        for i in range(n_other_kind_week):
            conn.execute(
                "INSERT INTO club_events (club_id, kind, actor, created_at) VALUES (?,?,?,?)",
                (club_id, 'donation', actor, wk))


FUSED = "'msg' AS k"
OLD_CHECKIN_COUNT = 'COUNT(*) AS n FROM club_events'

# 1) membro quente: 3 msg/semana + 2 velhas, 2 check-ins/semana + 1 velho
#    + 1 donation na semana -> missoes 3/2, relatorio 3/2, UNION ALL 1x
#    e nenhum COUNT separado de check-ins
lider = client('lider320t')
cid = make_club(lider, 'Clube Teste 320', 'lider320t')
seed_messages(cid, 'lider320t', 3, 2)
seed_checkins(cid, 'lider320t', 2, 1, n_other_kind_week=1)
r, n_sql, queries, _conn = counted(lambda: lider.get(f'/clubs/{cid}'))
body = r.get_json(silent=True) or {}
extra = body.get('extra') or {}
check(r.status_code == 200, 'membro: detalhe do clube 200')
check(sum(1 for q in queries if FUSED in q) == 1,
      'UNION ALL fundida (msg+chk) roda 1x')
check(not any(OLD_CHECKIN_COUNT in ' '.join(q.split()) and FUSED not in q
              for q in queries if 'club_events' in q),
      'sem COUNT separado de check-ins')
missions = {m['key']: m for m in extra.get('missions') or []}
check(missions.get('messages', {}).get('progress') == 3,
      'missao messages: 3 da semana (velhas fora)')
check(missions.get('checkins', {}).get('progress') == 2,
      'missao checkins: 2 da semana (velho e outro kind fora)')
check((extra.get('weekly_report') or {}).get('messages') == 3,
      'relatorio semanal: 3 mensagens')
check((extra.get('weekly_report') or {}).get('checkins') == 2,
      'relatorio semanal: 2 check-ins')
check(n_sql == 28, f'membro quente: 28 SQL (veio {n_sql})')  # Ciclo 4: cache identidades+fusões

# 2) visitante: contagens zeradas no payload (Beta 138) sem calcular (Ciclo 13)
visit = client('visit320t')
r, n_sql, queries, _conn = counted(lambda: visit.get(f'/clubs/{cid}'))
extra_v = (r.get_json(silent=True) or {}).get('extra') or {}
check(r.status_code == 200, 'visitante: 200')
check(sum(1 for q in queries if FUSED in q) == 0,
      'visitante: sem UNION ALL fundida (Ciclo 13 pula contagem zerada)')
check((extra_v.get('weekly_report') or {}).get('messages') == 0
      and (extra_v.get('weekly_report') or {}).get('checkins') == 0,
      'visitante: relatorio zerado (Beta 138)')
check(n_sql == 12, f'visitante: 12 SQL (veio {n_sql})')  # Ciclo 13: sem war_points/contagens zeradas  # Ciclo 4: cache identidades+fusões

# 3) anônimo: 401 sem tocar o banco
anon = app.test_client()
r, n_sql, _q, _c = counted(lambda: anon.get(f'/clubs/{cid}'))
check(r.status_code == 401, 'anonimo: 401')
check(n_sql == 0, f'anonimo: 0 SQL (veio {n_sql})')

# 4) clube sem mensagens/check-ins: tudo 0 (COALESCE/COUNT), sem 500
cid_vazio = make_club(lider, 'Clube Vazio 320', 'lider320t')
r, n_sql, queries, _conn = counted(lambda: lider.get(f'/clubs/{cid_vazio}'))
extra_e = (r.get_json(silent=True) or {}).get('extra') or {}
check(r.status_code == 200, 'clube vazio: 200')
check((extra_e.get('weekly_report') or {}).get('messages') == 0
      and (extra_e.get('weekly_report') or {}).get('checkins') == 0,
      'clube vazio: semana 0/0')
check(n_sql == 28, f'clube vazio: 28 SQL (veio {n_sql})')  # Ciclo 4

# 5) chat50: 50 mensagens no total desbloqueia a conquista (total_n)
cid50 = make_club(lider, 'Clube Chat50 320', 'lider320t')
seed_messages(cid50, 'lider320t', 50, 0)
r = lider.get(f'/clubs/{cid50}')
extra50 = (r.get_json(silent=True) or {}).get('extra') or {}
ach50 = {a['key']: a for a in extra50.get('achievements') or []}
check(r.status_code == 200 and ach50.get('chat50', {}).get('unlocked') is True,
      'chat50 desbloqueado com 50 no total')

# 6) guarda de fonte + traducao PostgreSQL da leitura fundida
src_social = inspect.getsource(social_mod)
check('AS total_n' in src_social and 'AS week_n' in src_social
      and 'AS checkins_n' in src_social,
      'fonte: total_n + week_n + checkins_n na mesma leitura')
_func_src = inspect.getsource(social_mod._club_extra_payload)
check(OLD_CHECKIN_COUNT not in _func_src,
      'fonte: nenhum COUNT separado de check-ins restou no _club_extra_payload')
_tree = _ast.parse(inspect.getsource(social_mod))
fused_sql = None
for _node in _ast.walk(_tree):
    if isinstance(_node, _ast.FunctionDef) and _node.name == '_club_extra_payload':
        for _sub in _ast.walk(_node):
            if isinstance(_sub, _ast.Call) and _sub.args:
                _parts = [n.value for n in _ast.walk(_sub.args[0])
                          if isinstance(n, _ast.Constant) and isinstance(n.value, str)]
                _joined = ''.join(_parts)
                if 'checkins_n' in _joined:
                    fused_sql = _joined
check(fused_sql is not None and fused_sql.count('?') == 6,
      'fonte: SQL fundida com 6 placeholders')
tr = translate_sql(fused_sql or '')
check('?' not in tr.sql and tr.sql.count('%s') == 6,
      'PG: 6 placeholders ? -> %s, sem residuo')
check('UNION ALL' in tr.sql and 'CAST(kind AS TEXT)' in tr.sql
      and 'COALESCE(SUM(CASE WHEN' in tr.sql,
      'PG: UNION ALL, CAST e COALESCE/SUM(CASE) sobrevivem a traducao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta320 PASS')
