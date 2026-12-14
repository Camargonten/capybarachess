"""Beta 308: latencia do poll da fila ranqueada (GET /matchmaking/ranked/status).

Antes (Beta 307): o poll quente de quem esta esperando (a cada ~2 s)
fazia 10 SQL no endpoint — presenca throttled, heartbeat throttled,
SELECT da vaga, SELECT DISTINCT da canonizacao de ritmos, SELECT da
propria vaga DE NOVO (o rematch relia a linha que o status acabara
de ler), SELECT users.rating separado (refresh Beta 134), SELECT de
partida ativa propria, INSERT de presenca incondicional DE NOVO (o
status ja tinha gravado a presenca throttled no topo), SELECT do
candidato e COUNT de esperando. Agora a consulta da vaga ja traz
rating/min/max da vaga + user_rating/user_exists da conta em
subqueries (mesma leitura/transacao), o rematch reaproveita a linha
e o rating pre-lido, nao repete o INSERT de presenca (presence_done)
e a varredura de canonizacao roda no maximo 1x/60 s por processo
neste caminho (a propria vaga legada canoniza na hora, checagem
local sem SQL; o join canoniza sem throttle a cada entrada, como
sempre). Medido local (sonda 307 vs 308): poll quente esperando
13 -> 9 SQL no trace (10 -> 6 no endpoint; 1o poll 10 com a
canonizacao), payloads identicos campo a campo (idle/waiting/
matched/join/leave/ping). O caminho de pareamento do poll (claim
guardado, trava do par, corrida Beta 68) nao mudou — so as
leituras repetidas sairam.
DATABASE_PATH=/tmp/b308.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta308.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b308.db')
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
PW = 'Capy!308xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-307)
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


def count_has(queries, needle):
    return sum(1 for q in queries if needle in q)


def queue_row(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT status, game_id, rating, min_rating, max_rating, "
            "CAST(time_control AS TEXT) AS tc FROM ranked_queue "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()


def reset_queue():
    with get_db() as conn:
        conn.execute("DELETE FROM ranked_queue")
        conn.execute("DELETE FROM games")


a = client('qa308')
b = client('qb308')
c = client('qc308')
with get_db() as conn:
    conn.execute("UPDATE users SET google_sub='g308a' WHERE username='qa308'")
    conn.execute("UPDATE users SET google_sub='g308b' WHERE username='qb308'")
    conn.execute("UPDATE users SET google_sub='g308c' WHERE username='qc308'")

# 1) idle: payload e custo (sem vaga, sem rematch).
r, n_sql, q = counted(lambda: a.get('/matchmaking/ranked/status'))
check(r.status_code == 200 and r.get_json() == {'status': 'idle'},
      'idle: payload {"status":"idle"}')
check(not has(q, 'rematch') and not has(q, 'FROM ranked_queue q'),
      'idle: sem busca de candidato')

# 2) entra sozinho e poll quente: sem releituras da Beta 307.
r = a.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200 and r.get_json().get('status') == 'queued',
      'join A sozinho: queued')
r, n_sql1, q1 = counted(lambda: a.get('/matchmaking/ranked/status'))
body = r.get_json()
check(r.status_code == 200 and body.get('status') == 'waiting'
      and body.get('waiting_players') == 1
      and body.get('allow_other_time_control') is False
      and isinstance(body.get('queued_seconds'), int),
      'waiting 1: payload igual ao da 307')
r, n_sql2, q2 = counted(lambda: a.get('/matchmaking/ranked/status'))
check(r.status_code == 200 and r.get_json().get('status') == 'waiting',
      'waiting 2 (quente): payload igual')
check(count_has(q2, 'INSERT INTO user_presence') == 1,
      'quente: 1 so INSERT de presenca (o do topo, throttled)')
check(not any(qq.strip().upper().startswith('SELECT RATING FROM USERS')
              for qq in q2),
      'quente: sem SELECT users.rating separado (vem na subquery)')
check(not has(q2, 'SELECT DISTINCT CAST(time_control AS TEXT)'),
      'quente: canonizacao throttled fora do poll quente')
check(n_sql2 < n_sql1,
      f'quente mais barato que o 1o poll ({n_sql1} -> {n_sql2} SQL no trace)')
check(n_sql2 <= 9,
      f'quente <= 9 SQL no trace (medido na sonda: 9; 307 fazia 13)')

# 3) refresh de rating continua valendo com o pre-lido (Beta 134).
with get_db() as conn:
    conn.execute("UPDATE users SET rating = rating + 137 WHERE username='qa308'")
r = a.get('/matchmaking/ranked/status')
row = queue_row('qa308')
check(r.get_json().get('status') == 'waiting' and row is not None
      and row['rating'] == 400 + 137,
      'refresh: rating da vaga acompanhou a conta (+137) no poll')

# 4) propria vaga legada canoniza na hora no poll (sem esperar o throttle).
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET time_control='0180,2' "
                 "WHERE CAST(username AS TEXT)='qa308'")
r = a.get('/matchmaking/ranked/status')
row = queue_row('qa308')
check(r.get_json().get('status') == 'waiting' and row['tc'] == '180,2',
      'legada propria: poll canonizou 0180,2 -> 180,2 na hora')

# 5) pareamento pelo poll (rematch com vaga pre-lida): B entra na fila
#    direto no banco (presenca fresca + heartbeat fresco), A polla e casa.
reset_queue()
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 400 WHERE username = 'qa308'")
r = a.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.get_json().get('status') == 'queued', 'rematch: A na fila')
with get_db() as conn:
    conn.execute("""
        INSERT INTO ranked_queue (username, rating, min_rating, max_rating,
            time_control, status, game_id, queued_at, heartbeat_at,
            allow_other_time_control)
        VALUES ('qb308', 400, 0, 2147483647, '180,2', 'waiting', NULL,
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0)""")
    conn.execute("""
        INSERT INTO user_presence (username, last_seen_at)
        VALUES ('qb308', CURRENT_TIMESTAMP)
        ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP""")
r = a.get('/matchmaking/ranked/status')
body = r.get_json()
check(body.get('status') == 'matched' and body.get('game_id'),
      'rematch: poll pareou A com B (vaga pre-lida)')
with get_db() as conn:
    game = conn.execute(
        "SELECT white_user, black_user, status FROM games WHERE CAST(id AS TEXT) = ?",
        (body.get('game_id') or '',)).fetchone()
check(game is not None and game['status'] == 'active'
      and {game['white_user'], game['black_user']} == {'qa308', 'qb308'},
      'rematch: partida ativa criada com os dois')

# 6) conta apagada com vaga aberta: a camada de auth nao autentica
#    mais a sessao (401, sem 500) — mesmo comportamento da 307; e o
#    refresh pre-lido com user_exists NULL devolve None sem lancar
#    (coberto aqui pelo poll nao estourar; o caminho waiting com
#    conta viva e o dos checks 2-5).
reset_queue()
r = c.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.get_json().get('status') == 'queued', 'orfa: C na fila')
with get_db() as conn:
    conn.execute("DELETE FROM users WHERE CAST(username AS TEXT) = 'qc308'")
r = c.get('/matchmaking/ranked/status')
check(r.status_code == 401,
      'orfa: poll sem a conta = 401 da auth (sem 500)')

# 7) join continua pareando na entrada (caminho sem throttle intacto).
reset_queue()
r = a.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.get_json().get('status') == 'queued', 'join: A na fila')
r = b.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200 and r.get_json().get('status') == 'matched'
      and r.get_json().get('game_id'),
      'join: B pareou na entrada como antes')

# 8) leave e idle de novo.
reset_queue()
r = a.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
a.post('/matchmaking/ranked/leave', json={})
r = a.get('/matchmaking/ranked/status')
check(r.get_json() == {'status': 'idle'}, 'leave: volta a idle')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('test_beta308 OK')
