"""Beta 315: latencia do poll /state — auto-abort reaproveita a linha ja lida.

Antes (Beta 314): o GET /game/<id>/state (poll de 800 ms durante a
partida) lia a linha completa da partida no topo (_GAME_ROW_COLUMNS)
e, mais adiante na mesma requisicao, auto_abort_idle_game relia as
colunas de relogio/ritmo (time_initial, white_time, black_time,
game_type, rated, classic_mode) numa segunda SELECT so para decidir
o aborto do primeiro lance. Agora o /state passa a linha ja lida
(clock_row=row, parametro opcional com padrao None): 1 statement a
menos por poll. O caminho do /move nao passa a linha e le como
sempre. Medido local (sonda 314 vs 315): quente 6 -> 5 SQL no trace;
payload identico; aborto do primeiro lance provado nos dois caminhos
(/state com a linha reaproveitada e a chamada direta sem ela, que e
a do /move), treino contra bot nunca aborta, anonimo segue 404.
DATABASE_PATH=/tmp/b315.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta315.py
"""
import inspect
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b315.db')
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
import blueprints.game as game_mod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!315xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-314)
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


a = client('qa315a')
b = client('qb315b')
anon = app.test_client()

# partida contra bot pela API (base quente do poll)
r = a.post('/game/create', json={'opponent': 'bot', 'bot_id': 1,
                                 'time_initial': 300, 'time_increment': 0})
check(r.status_code == 200, 'cria partida contra bot')
gid_bot = r.get_json()['game_id']

# 1) quente: 4 SQL no trace (era 6 na 314, 5 na 315; Beta 327 reusa o
# rating da leitura do humano), sem a releitura do relogio
r, n_sql, queries, _conn = counted(lambda: a.get(f'/game/{gid_bot}/state'))
body = r.get_json()
check(r.status_code == 200, 'GET /state quente responde 200')
check(n_sql == 4, f'quente: 4 SQL desde a Beta 327 (veio {n_sql})')
check(not any(q.startswith('SELECT time_initial, white_time, black_time, game_type, rated, classic_mode')
              for q in queries),
      'sem a releitura das colunas de relogio do auto-abort')
check(body.get('status') == 'active', 'payload: partida ativa')
check(str(body.get('fen', '')).startswith('rnbqkbnr'), 'payload: FEN inicial')
check(body.get('turn') in ('w', 'b'), 'payload: vez valida (cor do bot e sorteada)')

# 2) aborto do primeiro lance pelo /state (linha reaproveitada):
#    PvP ranqueada parada ha 30 s sem lance -> aborta no poll
FEN0 = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
OLD = time.time() - 30


def _clone(new_id, **over):
    cols = {
        'id': new_id, 'white_user': 'qa315a', 'black_user': 'qb315b',
        'creator_user': 'qa315a', 'creator_color': 'white',
        'game_type': 'pvp', 'time_initial': 300, 'time_increment': 0,
        'white_time': 300, 'black_time': 300, 'last_move_time': OLD,
        'fen': FEN0, 'history': '[]', 'turn': 'w', 'status': 'active',
        'winner': None, 'termination_reason': None, 'bot_number': 0,
        'bot_rating': 0, 'bot_seal': '', 'classic_mode': '',
        'classic_bot_number': 0, 'rated': 1, 'draw_offered_by': None,
        'takeback_requested_by': None,
    }
    cols.update(over)
    names = list(cols)
    with get_db() as conn:
        conn.execute(
            f"INSERT INTO games ({', '.join(names)}) "
            f"VALUES ({', '.join('?' for _ in names)})",
            tuple(cols[n] for n in names))
    return new_id


def _db_status(gid):
    with get_db() as conn:
        row = conn.execute(
            "SELECT CAST(status AS TEXT) AS s FROM games WHERE CAST(id AS TEXT) = ?",
            (gid,)).fetchone()
    return row['s'] if row else None


_clone('abort315a')
r = a.get('/game/abort315a/state')
body = r.get_json()
check(r.status_code == 200 and body.get('status') == 'aborted',
      '/state aborta primeiro lance parado (linha reaproveitada)')
check(_db_status('abort315a') == 'aborted', 'aborto gravado no banco')
check('abortada automaticamente' in str(body.get('termination_reason', '')),
      'motivo do aborto preservado')

# 3) treino contra bot nunca aborta (limite None), mesmo parado ha 30 s
_clone('treino315', game_type='bot', rated=0, black_user='Bot: Capivarão',
       bot_number=1, bot_rating=800)
r = a.get('/game/treino315/state')
check(r.status_code == 200 and _db_status('treino315') == 'active',
      'treino contra bot segue ativo apos 30 s')

# 4) caminho sem clock_row (o do /move): le como sempre e aborta igual
_clone('abort315b')
with get_db() as conn:
    aborted = game_mod.auto_abort_idle_game(
        conn, 'abort315b', [], 'w', OLD, 'active', FEN0)
check(aborted is True and _db_status('abort315b') == 'aborted',
      'chamada direta sem clock_row aborta (releitura do /move intacta)')

_clone('fresco315', last_move_time=time.time())
with get_db() as conn:
    aborted = game_mod.auto_abort_idle_game(
        conn, 'fresco315', [], 'w', time.time(), 'active', FEN0)
check(aborted is False and _db_status('fresco315') == 'active',
      'primeiro lance fresco nao aborta')

# 5) relogio/ritmo em texto (dado corrompido leve) aborta igual:
#    os valores crus da linha alimentam as mesmas funcoes de antes
_clone('abort315c', time_initial='300', rated='1')
r = a.get('/game/abort315c/state')
check(r.status_code == 200 and _db_status('abort315c') == 'aborted',
      'ritmo em texto: aborto decide igual')

# 6) anonimo segue sem ver a partida
r = anon.get(f'/game/{gid_bot}/state')
check(r.status_code == 404, 'anonimo 404 no /state')

# 7) guarda de fonte: parametro opcional, /state passa a linha, /move nao
src_abort = inspect.getsource(game_mod.auto_abort_idle_game)
check('clock_row=None' in src_abort, 'clock_row opcional (padrao None)')
check('if _clock_row is None:' in src_abort, 'sem linha pronta, rele como sempre')
src_mod = inspect.getsource(game_mod)
check(src_mod.count('clock_row=row') == 1,
      'so o /state passa clock_row=row (1 chamada)')
check('auto_abort_idle_game(conn, game_id, history, turn, last_move_time, status, fen)' in src_mod,
      'chamada do /move segue sem clock_row')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta315 PASS')
