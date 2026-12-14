"""Beta 317: latencia na criacao de partida — tetos fundidos numa SELECT.

Antes (Beta 316): _creation_limit_error fazia 2 COUNTs separados
(ativas do jogador + waiting do criador) e e chamado 2x por criacao
(pre-checagem fora da transacao + reconferencia dentro dela), ou
seja 4 leituras de contagem por POST /game/create. Agora as duas
contagens viram 1 SELECT com SUM(CASE...) (active_n/waiting_n) com
os mesmos predicados CAST, limites e mensagens: ativa conta so
white/black; waiting conta creator/white/black. Medido local
(sonda 316 vs 317): criacao ok 8 -> 6 SQL no trace; teto de
pendentes 3 -> 2; teto de ativas 2 -> 2 (curto-circuito ja parava
no primeiro COUNT); payloads de erro identicos campo a campo.
DATABASE_PATH=/tmp/b317.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import inspect
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b317.db')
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
import blueprints.game as game_mod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!317xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-316)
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


def _seed(gid, white, black, creator, gtype, status):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status) "
            "VALUES (?,?,?,?,?,?)", (gid, white, black, creator, gtype, status))


FUSED = 'SUM(CASE WHEN CAST(status AS TEXT)'
OLD_COUNT = "SELECT COUNT(*) AS n FROM games WHERE CAST(status AS TEXT)"

# 1) criacao ok contra bot: 6 SQL no trace (era 8 na 316), com a
#    SELECT fundida 2x (pre-checagem + reconferencia na transacao)
#    e nenhum COUNT separado dos tetos
a = client('qa317a')
r, n_sql, queries, _conn = counted(lambda: a.post(
    '/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'}))
check(r.status_code == 200, 'cria partida contra bot')
check(n_sql == 6, f'criacao ok: 6 SQL (veio {n_sql})')
check(sum(1 for q in queries if FUSED in q) == 2,
      'SELECT fundida dos tetos roda 2x (pre-checagem + transacao)')
check(not any(q.startswith(OLD_COUNT) for q in queries),
      'sem COUNT separado de ativas/waiting')

# 2) teto de ativas (3): mesma mensagem 409 da 316
b = client('qb317b')
for i in range(3):
    _seed(f'a317-{i}', 'qb317b', 'Bot: X', 'qb317b', 'bot', 'active')
r, n_sql, queries, _conn = counted(lambda: b.post(
    '/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'}))
check(r.status_code == 409, 'teto de ativas: 409')
check(r.get_json().get('error') == 'Conclua uma das suas partidas ativas antes de criar outra.',
      'teto de ativas: mensagem identica a 316')
check(sum(1 for q in queries if FUSED in q) == 1,
      'teto de ativas: so a pre-checagem roda (1 SELECT fundida)')

# 3) teto de pendentes (2 ativas + 8 waiting = 10): mensagem de pendentes
c = client('qc317c')
for i in range(2):
    _seed(f'p317a-{i}', 'qc317c', 'Bot: X', 'qc317c', 'bot', 'active')
for i in range(8):
    _seed(f'p317w-{i}', None, None, 'qc317c', 'pvp', 'waiting')
r, n_sql, queries, _conn = counted(lambda: c.post(
    '/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'}))
check(r.status_code == 409, 'teto de pendentes: 409')
check(r.get_json().get('error') == 'Você já tem desafios aguardando demais. Cancele um antes de criar outro.',
      'teto de pendentes: mensagem identica a 316')
check(n_sql == 2, f'teto de pendentes: 2 SQL (veio {n_sql})')

# 4) borda 9 (2 ativas + 7 waiting): cria normal
d = client('qd317d')
for i in range(2):
    _seed(f'b317a-{i}', 'qd317d', 'Bot: X', 'qd317d', 'bot', 'active')
for i in range(7):
    _seed(f'b317w-{i}', None, None, 'qd317d', 'pvp', 'waiting')
r = d.post('/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'})
check(r.status_code == 200, 'borda 9 (2+7 < 10): cria partida')

# 5) linha so com creator e status active NAO conta como ativa
#    (predicado antigo so olhava white/black): 3 dessas nao bloqueiam
e = client('qe317e')
for i in range(3):
    _seed(f'e317-{i}', 'outro1', 'outro2', 'qe317e', 'pvp', 'active')
r = e.post('/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'})
check(r.status_code == 200, 'creator-only active nao conta no teto de ativas')

# 6) waiting onde o usuario e white (nao creator) CONTA no teto de
#    pendentes: 10 waiting como white -> 409 de pendentes
f = client('qf317f')
for i in range(10):
    _seed(f'f317-{i}', 'qf317f', None, 'alguem', 'pvp', 'waiting')
r = f.post('/game/create', json={'mode': 'bot', 'bot_number': 1, 'time_control': '180,2'})
check(r.status_code == 409
      and r.get_json().get('error', '').startswith('Você já tem desafios'),
      'waiting como white conta no teto de pendentes')

# 7) guarda de fonte + traducao PostgreSQL da SELECT fundida
src_game = inspect.getsource(game_mod)
check('AS active_n' in src_game and 'AS waiting_n' in src_game,
      'fonte: SUM(CASE) com active_n/waiting_n')
check(src_game.count(OLD_COUNT) == 0,
      'fonte: nenhum COUNT separado dos tetos restou')
# SQL literal da fonte (o trace do SQLite interpola os valores):
# junta os fragmentos de string do 1o argumento do execute da fusao
import ast as _ast
_tree = _ast.parse(inspect.getsource(game_mod))
fused_sql = None
for _node in _ast.walk(_tree):
    if isinstance(_node, _ast.FunctionDef) and _node.name == 'game_create':
        for _sub in _ast.walk(_node):
            if isinstance(_sub, _ast.FunctionDef) and _sub.name == '_creation_limit_error':
                for _call in _ast.walk(_sub):
                    if isinstance(_call, _ast.Call) and _call.args:
                        _parts = [n.value for n in _ast.walk(_call.args[0])
                                  if isinstance(n, _ast.Constant) and isinstance(n.value, str)]
                        _joined = ''.join(_parts)
                        if 'active_n' in _joined:
                            fused_sql = _joined
check(fused_sql is not None and fused_sql.count('?') == 8,
      'fonte: SQL fundida com 8 placeholders')
tr = translate_sql(fused_sql or '')
check('?' not in tr.sql and tr.sql.count('%s') == 8,
      'PG: 8 placeholders ? -> %s, sem residuo')
check('SUM(CASE WHEN' in tr.sql and 'CAST(status AS TEXT)' in tr.sql,
      'PG: SUM(CASE) e CAST sobrevivem a traducao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta320 PASS')
