"""Beta 310: latencia dos polls GET /challenges/direct e GET /messages.

Antes (Beta 309): o poll de desafios diretos (a cada 8 s, toda conta
logada) fazia 2 SELECTs sequenciais (entrada e saida) e o poll do chat
de amigo (a cada 4 s) fazia 5 SQL no endpoint (canonico, amizade,
bloqueio, mensagens, identidades). Agora os dois fundem consultas:
desafios em 1 UNION ALL rotulado (kind 0/1, LIMIT por ramo como
antes) e o chat le as identidades primeiro (acerto exato ja resolve
canonico + mapa da Beta 294) e funde amizade+bloqueio em 1 UNION ALL
com LIMIT 1 por ramo. Medido local (sonda 309 vs 310): desafios
quente 3 -> 2 SQL no trace (endpoint 2 -> 1), chat quente 6 -> 4 SQL
no trace (endpoint 5 -> 3), payloads identicos campo a campo.
DATABASE_PATH=/tmp/b310.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta310.py
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b310.db')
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
PW = 'Capy!310xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-309)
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
    limiter._requests.clear()
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def has(queries, needle):
    return any(needle in q for q in queries)


a = client('qa310')
b = client('qb310')
c = client('qc310')
d = client('qd310')

with get_db() as conn:
    conn.execute("UPDATE users SET display_name='Ana310', active_banner='banner_a', active_frame='frame_a' "
                 "WHERE CAST(username AS TEXT) = 'qa310'")
    conn.execute("UPDATE users SET display_name='Beto310', active_banner='banner_b', active_frame='frame_b' "
                 "WHERE CAST(username AS TEXT) = 'qb310'")
    # amizade a-b normal; d so tem linha com status em BLOB (Beta 116)
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('qa310','qb310','accepted')")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) "
                 "VALUES ('qa310','qd310', CAST('accepted' AS BLOB))")
    conn.execute("INSERT INTO messages (sender, recipient, content) VALUES ('qb310','qa310','oi ana')")
    conn.execute("INSERT INTO messages (sender, recipient, content) VALUES ('qa310','qb310','oi beto')")
    # desafios: entrada/saida frescos, vencido, destinatario apagado,
    # remetente apagado (JOIN exclui) e status em BLOB (aparece)
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                 "VALUES ('qb310','qa310','180,2','pending')")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                 "VALUES ('qa310','qb310','300,3','pending')")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
                 "VALUES ('qb310','qa310','60,1','pending', datetime('now','-31 minutes'))")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                 "VALUES ('qa310','ghost310','120,2','pending')")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                 "VALUES ('ghost310','qa310','120,2','pending')")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                 "VALUES ('qb310','qa310','240,4', CAST('pending' AS BLOB))")

# 1) GET /challenges/direct quente: 1 SELECT fundido, payload identico.
social_mod._last_direct_challenge_sweep = time.time()
r, n1, q1 = counted(lambda: a.get('/challenges/direct'))
data = r.get_json() or {}
check(r.status_code == 200, 'desafios: 200')
check(n1 <= 2, f'desafios quente <= 2 SQL no trace (medido na sonda: 2; 309 fazia 3)')
check(has(q1, 'UNION ALL') and not has(q1, 'FROM direct_challenges c JOIN users u ON CAST(u.username AS TEXT) = CAST(c.sender AS TEXT)\n            WHERE CAST(c.recipient'),
      'desafios: SELECT unico fundido (UNION ALL)')
inc = data.get('incoming', [])
out = data.get('outgoing', [])
check([x['sender'] for x in inc] == ['qb310', 'qb310'],
      'desafios: entrada so do remetente existente, vencido fora')
check([x['time_control'] for x in inc] == ['240,4', '180,2'],
      'desafios: entrada em BLOB aparece e ordem id DESC preservada')
check(inc and inc[0]['display_name'] == 'Beto310' and inc[0]['active_banner'] == 'banner_b'
      and inc[0]['formatted_id'] == '#02',
      'desafios: nome/capa atuais e formatted_id do remetente')
check([x['recipient'] for x in out] == ['ghost310', 'qb310'],
      'desafios: saida mantem destinatario apagado (LEFT JOIN) e ordem id DESC')
check(out and out[0]['recipient_display_name'] == 'ghost310' and out[0]['recipient_banner'] == ''
      and out[0]['status'] == 'pending' and out[0]['game_id'] == '',
      'desafios: fallback de nome p/ conta apagada na saida')
check(out[-1]['recipient_display_name'] == 'Beto310' and out[-1]['recipient_banner'] == 'banner_b',
      'desafios: nome/capa atuais do destinatario na saida')
r = c.get('/challenges/direct')
check(r.status_code == 200 and r.get_json() == {'incoming': [], 'outgoing': []},
      'desafios: terceiro sem nada recebe listas vazias')

# 2) varredura do minuto segue expirando o vencido (Beta 70 intacta).
social_mod._last_direct_challenge_sweep = 0.0
r = a.get('/challenges/direct')
with get_db() as conn:
    velho = conn.execute("SELECT CAST(status AS TEXT) AS s FROM direct_challenges "
                         "WHERE CAST(recipient AS TEXT) = 'qa310' "
                         "AND CAST(created_at AS TEXT) < datetime('now','-30 minutes')").fetchone()
check(velho is not None and velho['s'] == 'expired',
      'desafios: varredura expira pendente vencido')

# 3) limites por ramo preservados: 12 entradas -> 10, 25 saidas -> 20.
with get_db() as conn:
    for i in range(12):
        conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                     "VALUES ('qb310','qa310','180,2','pending')")
    for i in range(25):
        conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status) "
                     "VALUES ('qa310','qb310','180,2','pending')")
r = a.get('/challenges/direct')
data = r.get_json() or {}
check(len(data.get('incoming', [])) == 10, 'desafios: entrada limitada a 10')
check(len(data.get('outgoing', [])) == 20, 'desafios: saida limitada a 20')
inc_ids = [x['id'] for x in data.get('incoming', [])]
out_ids = [x['id'] for x in data.get('outgoing', [])]
check(inc_ids == sorted(inc_ids, reverse=True) and out_ids == sorted(out_ids, reverse=True),
      'desafios: ordem DESC dentro de cada lista apos o corte')

# 4) GET /messages quente: identidades+checagem fundidas, payload igual.
r, n2, q2 = counted(lambda: a.get('/messages?user=qa310&friend=qb310'))
data = r.get_json() or {}
check(r.status_code == 200, 'chat: 200')
check(n2 <= 4, f'chat quente <= 4 SQL no trace (medido na sonda: 4; 309 fazia 6)')
check(not has(q2, 'FROM friend_requests\n        WHERE CAST(status AS TEXT) = \'accepted\' AND (\n            (CAST(sender AS TEXT)'),
      'chat: sem SELECT de amizade separado')
msgs = data.get('messages', [])
check([m['content'] for m in msgs] == ['oi ana', 'oi beto'],
      'chat: ultimas mensagens em ordem crescente')
check(msgs and msgs[0]['sender_display_name'] == 'Beto310' and msgs[1]['sender_display_name'] == 'Ana310',
      'chat: nome atual de cada remetente')
check(data.get('friend_display_name') == 'Beto310' and data.get('friend_banner') == 'banner_b'
      and data.get('friend_frame') == 'frame_b',
      'chat: cabecalho com nome/capa/moldura atuais do amigo')
r, n3, _q3 = counted(lambda: a.get('/messages?user=qa310&friend=qb310&after=1'))
check(r.status_code == 200 and [m['content'] for m in (r.get_json() or {}).get('messages', [])] == ['oi beto']
      and n3 <= 4, 'chat: after=1 pagina e segue fundido')

# 5) canonico por caixa diferente cai no fallback e resolve igual.
r = a.get('/messages?user=qa310&friend=QB310')
check(r.status_code == 200 and [m['content'] for m in (r.get_json() or {}).get('messages', [])] == ['oi ana', 'oi beto'],
      'chat: friend em caixa alta resolve pela varredura (Beta 128)')
# amizade so com status em BLOB tambem abre (sem mensagens ainda)
r = a.get('/messages?user=qa310&friend=qd310')
check(r.status_code == 200 and (r.get_json() or {}).get('messages') == [],
      'chat: status BLOB de amizade aceita (Beta 116)')

# 6) nao-amigo, vazio e anonimo: mesmos erros de antes.
r = a.get('/messages?user=qa310&friend=qc310')
check(r.status_code == 403 and (r.get_json() or {}).get('error') == 'Você só pode conversar com amigos confirmados.',
      'chat: nao-amigo 403 generico')
r = a.get('/messages?user=qa310&friend=')
check(r.status_code == 403, 'chat: friend vazio 403')
r = a.get('/messages?user=qa310&friend=qa310')
check(r.status_code == 403, 'chat: consigo mesmo sem linha de amizade 403')
anon = app.test_client()
check(anon.get('/messages?user=qa310&friend=qb310').status_code == 401, 'chat: anonimo 401')
check(anon.get('/challenges/direct').status_code == 401, 'desafios: anonimo 401')

# 7) bloqueio barra mesmo com amizades duplicadas (LIMIT 1 por ramo).
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('qb310','qa310','accepted')")
    conn.execute("INSERT INTO user_blocks (blocker, blocked) VALUES ('qb310','qa310')")
r = a.get('/messages?user=qa310&friend=qb310')
check(r.status_code == 403, 'chat: bloqueio barra mesmo com amizade duplicada')
with get_db() as conn:
    conn.execute("DELETE FROM user_blocks WHERE CAST(blocker AS TEXT) = 'qb310'")
r = a.get('/messages?user=qa310&friend=qb310')
check(r.status_code == 200, 'chat: sem bloqueio volta a abrir')

print()
if errors:
    print(f'{len(errors)} FALHA(S)'); sys.exit(1)
print('Beta 310: todas as verificacoes passaram.')
