"""Beta 311: latencia do poll do chat da partida, do GET /game/active
e do POST /messages.

Antes (Beta 310): GET /game/<id>/chat (poll de 6 s) e GET /game/active
abriam DOIS get_db por chamada (o segundo so p/ player_identities,
ate sem linhas no active) e o POST /messages fazia 3 checagens
separadas (conta existe, amizade, bloqueio) dentro da transacao.
Agora o chat e o active resolvem as identidades na mesma conexao da
leitura principal (1 contexto a menos por poll) e o POST funde as 3
checagens em 1 UNION ALL rotulado com LIMIT 1 por ramo (mesmos
predicados CAST; as 3 falhas dao o mesmo 403 generico, e a trava do
par continua antes, na mesma transacao do INSERT). Medido local
(sonda 310 vs 311): chat quente conn 3 -> 2 (auth+endpoint), active
quente conn 3 -> 2 (vazio tambem), POST /messages ok 8 -> 6 SQL no
trace; payloads identicos campo a campo (exceto created_at da
semeadura na sonda).
DATABASE_PATH=/tmp/b311.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta311.py
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b311.db')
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
PW = 'Capy!311xyz'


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


# contagem de SQL e de conexoes (mesmo metodo das Betas 297-310)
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


def has(queries, needle):
    return any(needle in q for q in queries)


a = client('qa311')
b = client('qb311')
c = client('qc311')
d = client('qd311')

FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
with get_db() as conn:
    conn.execute("UPDATE users SET display_name='Ana311', active_banner='banner_a', active_frame='frame_a' "
                 "WHERE CAST(username AS TEXT) = 'qa311'")
    conn.execute("UPDATE users SET display_name='Beto311', active_banner='banner_b', active_frame='frame_b' "
                 "WHERE CAST(username AS TEXT) = 'qb311'")
    conn.execute("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
                 " time_initial, time_increment, white_time, black_time, last_move_time,"
                 " turn, status, rated, fen, history, updated_at, created_at)"
                 " VALUES ('chat311g','qa311','qb311','qa311','pvp',180,2,180,180,?,"
                 " 'w','active',0, ?, '[]', '2026-01-02 00:00:00','2026-01-01 00:00:00')",
                 (time.time(), FEN))
    conn.execute("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
                 " time_initial, time_increment, white_time, black_time, last_move_time,"
                 " turn, status, rated, fen, history, updated_at, created_at)"
                 " VALUES ('active311g2','qc311','qa311','qc311','pvp',300,3,300,300,?,"
                 " 'w','active',0, ?, '[]', '2026-01-03 00:00:00','2026-01-01 00:00:00')",
                 (time.time(), FEN))
    # partida contra bot (chat nao existe) e desafio aguardando (criador le)
    conn.execute("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
                 " time_initial, time_increment, white_time, black_time, last_move_time,"
                 " turn, status, rated, fen, history)"
                 " VALUES ('bot311g','qa311','Bot: 1','qa311','bot',180,2,180,180,?,"
                 " 'w','finished',0, ?, '[]')", (time.time(), FEN))
    conn.execute("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
                 " time_initial, time_increment, white_time, black_time, last_move_time,"
                 " turn, status, rated, fen, history)"
                 " VALUES ('wait311g','qa311','','qa311','pvp',180,2,180,180,?,"
                 " 'w','waiting',0, ?, '[]')", (time.time(), FEN))
    conn.execute("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat311g','qb311','oi ana')")
    conn.execute("INSERT INTO game_chat (game_id, sender, message) VALUES ('chat311g','qa311','oi beto')")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('qa311','qb311','accepted')")

# 1) GET chat quente: 1 contexto de endpoint (conn=2 com a auth), payload igual.
r, n1, q1, conn1 = counted(lambda: a.get('/game/chat311g/chat?after=0'))
data = r.get_json() or {}
check(r.status_code == 200, 'chat: 200')
check(conn1 == 2, f'chat quente abre 2 conexoes no total (auth+endpoint; 310 abria 3) [conn={conn1}]')
check(n1 <= 4, f'chat quente <= 4 SQL no trace (medido na sonda: 4)')
msgs = data.get('messages', [])
check([m['message'] for m in msgs] == ['oi ana', 'oi beto'], 'chat: mensagens em ordem crescente')
check(msgs and msgs[0]['sender_display_name'] == 'Beto311' and msgs[1]['sender_display_name'] == 'Ana311',
      'chat: nome atual de cada remetente (identidades na mesma conexao)')
check(data.get('has_more') is False and data.get('next_after') == 2, 'chat: has_more/next_after')
r, n2, _q2, conn2 = counted(lambda: a.get('/game/chat311g/chat?after=1'))
check(r.status_code == 200 and [m['message'] for m in (r.get_json() or {}).get('messages', [])] == ['oi beto']
      and conn2 == 2, 'chat: after=1 pagina e segue com 1 contexto')

# 2) bloqueio e mute filtram a leitura do remetente (Beta 147/148 intactos).
with get_db() as conn:
    conn.execute("INSERT INTO user_blocks (blocker, blocked) VALUES ('qa311','qb311')")
r = a.get('/game/chat311g/chat?after=0')
check([m['message'] for m in (r.get_json() or {}).get('messages', [])] == ['oi beto'],
      'chat: mensagem de quem bloqueou some p/ o bloqueante')
with get_db() as conn:
    conn.execute("DELETE FROM user_blocks WHERE CAST(blocker AS TEXT) = 'qa311'")
    conn.execute("INSERT INTO user_mutes (muter, muted) VALUES ('qa311','qb311')")
r = a.get('/game/chat311g/chat?after=0')
check([m['message'] for m in (r.get_json() or {}).get('messages', [])] == ['oi beto'],
      'chat: mensagem de quem silenciou some p/ o mudo')
with get_db() as conn:
    conn.execute("DELETE FROM user_mutes WHERE CAST(muter AS TEXT) = 'qa311'")
r = a.get('/game/chat311g/chat?after=0')
check(len((r.get_json() or {}).get('messages', [])) == 2, 'chat: sem filtro volta a ver as duas')

# 3) acessos negados iguais aos de antes.
check(c.get('/game/chat311g/chat?after=0').status_code == 403, 'chat: terceiro 403')
check(a.get('/game/bot311g/chat?after=0').status_code == 400, 'chat: partida de bot 400')
check(a.get('/game/naoexiste311/chat?after=0').status_code == 404, 'chat: partida inexistente 404')
check(a.get('/game/chat311g/chat?after=lixo').status_code == 400, 'chat: after invalido 400')
check(a.get('/game/wait311g/chat?after=0').status_code == 200, 'chat: criador aguardando le (Beta 72)')
anon = app.test_client()
check(anon.get('/game/chat311g/chat?after=0').status_code == 401, 'chat: anonimo 401')

# 4) GET /game/active quente: 1 contexto de endpoint, ordem e nomes atuais.
r, n3, _q3, conn3 = counted(lambda: a.get('/game/active'))
data = r.get_json() or {}
games = data.get('games', [])
check(r.status_code == 200 and conn3 == 2,
      f'active quente abre 2 conexoes no total (310 abria 3) [conn={conn3}]')
check([g['game_id'] for g in games] == ['active311g2', 'chat311g'],
      'active: mais recente primeiro (updated_at DESC)')
check(data.get('game_id') == 'active311g2', 'active: game_id e o mais recente')
check(games and games[0]['opponent'] == 'qc311' and games[0]['opponent_display_name'] == 'qc311'
      and games[0]['your_turn'] is False, 'active: adversario preto/branco e sua vez pelo FEN')
check(len(games) > 1 and games[1]['opponent_display_name'] == 'Beto311'
      and games[1]['opponent_banner'] == 'banner_b' and games[1]['your_turn'] is True,
      'active: nome/capa atuais do adversario e sua vez')
r, n4, _q4, conn4 = counted(lambda: d.get('/game/active'))
check(r.status_code == 200 and r.get_json() == {'game_id': None, 'games': []} and conn4 == 2,
      'active: sem partida ativa lista vazia, sem 2o contexto')

# 5) POST /messages ok: checagens fundidas (8 -> 6 SQL no trace), grava 1 vez.
r, n5, q5, _c5 = counted(lambda: a.post('/messages', json={
    'sender': 'qa311', 'recipient': 'qb311', 'content': 'oi beto 311'}))
check(r.status_code == 200 and (r.get_json() or {}).get('success') is True, 'post: amigo envia (200)')
check(n5 <= 6, f'post quente <= 6 SQL no trace (medido na sonda: 6; 310 fazia 8) [n={n5}]')
check(has(q5, 'UNION ALL'), 'post: checagens fundidas em 1 UNION ALL')
with get_db() as conn:
    row = conn.execute("SELECT COUNT(*) AS n FROM messages WHERE CAST(sender AS TEXT) = 'qa311' "
                       "AND CAST(content AS TEXT) = 'oi beto 311'").fetchone()
check(row['n'] == 1, 'post: mensagem gravada uma vez')

# 6) falhas iguais: mesmo 403 generico (nao-amigo, apagado, consigo mesmo).
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'qc311', 'content': 'oi?'})
check(r.status_code == 403 and (r.get_json() or {}).get('error') == 'Você só pode conversar com amigos confirmados.',
      'post: nao-amigo 403 generico')
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'ghost311', 'content': 'oi?'})
check(r.status_code == 403 and (r.get_json() or {}).get('error') == 'Você só pode conversar com amigos confirmados.',
      'post: destinatario apagado 403 generico (Beta 133)')
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'qa311', 'content': 'oi?'})
check(r.status_code == 403, 'post: consigo mesmo 403')

# 7) bloqueio barra mesmo com amizade duplicada (LIMIT 1 por ramo).
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('qb311','qa311','accepted')")
    conn.execute("INSERT INTO user_blocks (blocker, blocked) VALUES ('qb311','qa311')")
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'qb311', 'content': 'bloqueado?'})
check(r.status_code == 403, 'post: bloqueio barra mesmo com amizade duplicada')
with get_db() as conn:
    conn.execute("DELETE FROM user_blocks WHERE CAST(blocker AS TEXT) = 'qb311'")
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'qb311', 'content': 'voltou'})
check(r.status_code == 200, 'post: sem bloqueio volta a enviar')

# 8) amizade com status em BLOB continua aceita no envio (Beta 116).
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) "
                 "VALUES ('qa311','qc311', CAST('accepted' AS BLOB))")
r = a.post('/messages', json={'sender': 'qa311', 'recipient': 'qc311', 'content': 'blob311'})
check(r.status_code == 200, 'post: amizade em BLOB envia (Beta 116)')
check(anon.post('/messages', json={'sender': 'qa311', 'recipient': 'qb311', 'content': 'x'}).status_code in (401, 403),
      'post: anonimo nao envia')

print()
if errors:
    print(f'{len(errors)} FALHA(S)'); sys.exit(1)
print('Beta 311: todas as verificacoes passaram.')
