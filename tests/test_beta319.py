"""Beta 319: latencia no envio de presente — contagens de pendentes fundidas.

Antes (Beta 318): send_gift fazia 2 COUNTs sequenciais em gift_requests
(pendentes do remetente + pendentes do destinatario, mesma janela
_gift_window) a cada POST /gifts. Agora viram 1 SELECT com
COALESCE(SUM(CASE...), 0) AS sender_n / AS recipient_n sobre
(sender = ? OR recipient = ?), com o mesmo predicado CAST e a mesma
janela. A linha X->Y conta nos dois lados como nos COUNTs antigos.
Medido local (sonda 318 vs 319, probe319.py): envio ok 14 -> 13 SQL no
trace; teto do remetente 10 -> 9; teto do destinatario 10 -> 9;
payloads identicos campo a campo.
DATABASE_PATH=/tmp/b319.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import ast as _ast
import inspect
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b319.db')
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
PW = 'Capy!319xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo das Betas 297-318)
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


FUSED = 'COALESCE(SUM(CASE WHEN CAST(sender AS TEXT)'
OLD_SENDER = 'SELECT COUNT(*) AS n FROM gift_requests WHERE CAST(sender AS TEXT) = CAST(? AS TEXT) AND'
OLD_RECIP = 'SELECT COUNT(*) AS n FROM gift_requests WHERE CAST(recipient AS TEXT) = CAST(? AS TEXT) AND'


def seed_gifts(sender, recipient, n, when='now', prefix='seed319'):
    _when_sql = "datetime('now')" if when == 'now' else f"datetime('now', '{when}')"
    with get_db() as conn:
        for i in range(n):
            conn.execute(
                "INSERT INTO gift_requests (sender, recipient, item_id, message, "
                "item_price, fee, status, created_at) VALUES (?,?,?,'',30,50,'pending',"
                f" {_when_sql})",
                (sender, recipient, f'{prefix}_{i}'))


def clear_gifts():
    with get_db() as conn:
        conn.execute("DELETE FROM gift_requests")


def pending_n():
    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM gift_requests").fetchone()['n']


ana = client('ana319t')
bia = client('bia319t')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 1000000 WHERE CAST(username AS TEXT) = 'ana319t'")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) "
                 "VALUES ('ana319t','bia319t','accepted', datetime('now'))")

# 1) envio ok: SELECT fundida 1x, nenhum COUNT separado, 13 SQL
clear_gifts()
r, n_sql, queries, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_pawn'}))
check(r.status_code == 200, f'envio ok: 200 (veio {r.status_code})')
check(sum(1 for q in queries if FUSED in q) == 1, 'SELECT fundida roda 1x')
check(not any(OLD_SENDER in ' '.join(q.split()) for q in queries),
      'sem COUNT separado do remetente')
check(not any(OLD_RECIP in ' '.join(q.split()) for q in queries),
      'sem COUNT separado do destinatario')
check(n_sql == 13, f'envio ok: 13 SQL (veio {n_sql})')
check(pending_n() == 1, 'envio ok: 1 presente gravado')

# 2) duplicado pendente (mesmo item): 409 intacto, nada novo gravado
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_pawn'}))
check(r.status_code == 409, f'duplicado pendente: 409 (veio {r.status_code})')
check(pending_n() == 1, 'duplicado: nada novo gravado')

# 3) borda do teto do remetente: 19 envia, 20 recusa sem gravar
clear_gifts()
seed_gifts('ana319t', 'bia319t', 19)
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_bishop'}))
check(r.status_code == 200, f'19 pendentes do remetente: envia (veio {r.status_code})')
clear_gifts()
seed_gifts('ana319t', 'bia319t', 20)
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_rook'}))
check(r.status_code == 429, f'20 pendentes do remetente: 429 (veio {r.status_code})')
check(n_sql == 9, f'teto remetente: 9 SQL (veio {n_sql})')
check(pending_n() == 20, 'teto remetente: recusado nao grava')

# 4) borda do teto do destinatario: 49 envia, 50 recusa sem gravar
clear_gifts()
with get_db() as conn:
    for i in range(49):
        conn.execute(
            "INSERT INTO gift_requests (sender, recipient, item_id, message, "
            "item_price, fee, status, created_at) VALUES (?,?,?,'',30,50,'pending',"
            " datetime('now'))", (f'out{i}319t', 'bia319t', f'seed319_{i}'))
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_queen'}))
check(r.status_code == 200, f'49 pendentes do destinatario: envia (veio {r.status_code})')
clear_gifts()
with get_db() as conn:
    for i in range(50):
        conn.execute(
            "INSERT INTO gift_requests (sender, recipient, item_id, message, "
            "item_price, fee, status, created_at) VALUES (?,?,?,'',30,50,'pending',"
            " datetime('now'))", (f'out{i}319t', 'bia319t', f'seed319_{i}'))
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_king'}))
check(r.status_code == 429, f'50 pendentes do destinatario: 429 (veio {r.status_code})')
check(n_sql == 9, f'teto destinatario: 9 SQL (veio {n_sql})')
check(pending_n() == 50, 'teto destinatario: recusado nao grava')

# 5) pendentes vencidos (30 dias) fora da janela nao contam
clear_gifts()
seed_gifts('ana319t', 'bia319t', 25, when='-30 days')
r, n_sql, _q, _c = counted(lambda: ana.post(
    '/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_check'}))
check(r.status_code == 200, f'vencidos fora da janela: envia (veio {r.status_code})')

# 6) nao-amigo 403 / anonimo 401 intactos
carol = client('carol319t')
r = counted(lambda: ana.post('/gifts', json={'recipient': 'carol319t', 'item_id': 'banner_mate'}))[0]
check(r.status_code == 403, f'nao-amigo: 403 (veio {r.status_code})')
anon = app.test_client()
r = counted(lambda: anon.post('/gifts', json={'recipient': 'bia319t', 'item_id': 'banner_mate'}))[0]
check(r.status_code == 401, f'anonimo: 401 (veio {r.status_code})')

# 7) guarda de fonte + traducao PostgreSQL da SELECT fundida
src_social = inspect.getsource(social_mod)
check('AS sender_n' in src_social and 'AS recipient_n' in src_social,
      'fonte: SUM sender_n + recipient_n')
check(src_social.count('SELECT COUNT(*) AS n FROM gift_requests') == 0,
      'fonte: nenhum COUNT separado de presentes restou')
_tree = _ast.parse(inspect.getsource(social_mod))
fused_sql = None
for _node in _ast.walk(_tree):
    if isinstance(_node, _ast.FunctionDef) and _node.name == 'send_gift':
        for _sub in _ast.walk(_node):
            if isinstance(_sub, _ast.Call) and _sub.args:
                _parts = [n.value for n in _ast.walk(_sub.args[0])
                          if isinstance(n, _ast.Constant) and isinstance(n.value, str)]
                _joined = ''.join(_parts)
                if 'recipient_n' in _joined:
                    fused_sql = _joined
check(fused_sql is not None and fused_sql.count('?') == 4,
      'fonte: SQL fundida com 4 placeholders')
tr = translate_sql(fused_sql or '')
check('?' not in tr.sql and tr.sql.count('%s') == 4,
      f'PG: 4x %s sem residuo de ? ({tr.sql.count("%s")}x)')
check('SUM(CASE WHEN' in tr.sql and 'COALESCE' in tr.sql,
      'PG: SUM(CASE)/COALESCE intactos')

print()
if errors:
    print('FALHAS:', len(errors))
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('BETA319 OK')
