"""Beta 314: latencia do GET /friends — lista + detalhes numa SELECT so.

Antes (Beta 313): a rota fazia 2 statements para os amigos (nomes
numa SELECT DISTINCT, depois os detalhes com IN (...) numa segunda
SELECT) + 1 dos pedidos recebidos. Agora a subconsulta DISTINCT de
nomes vira a base de um JOIN com users que ja traz as colunas do
detalhe (avatar/hash conforme o opt-in, capa, moldura, presenca) na
mesma leitura: 1 statement a menos por chamada com amigos. Ordem
NOCASE, LIMIT, DISTINCT, predicados CAST e o ramo de avatar
(frio/quente/fase 2) ficam identicos — users.username e UNIQUE
(LOWER unico), entao o JOIN nao duplica amigo. Medido local
(sonda 313 vs 314, probe314.py): quente com amigos 4 -> 3 SQL no
trace; payloads identicos campo a campo em todas as variantes
(com amigos, sem amigos, hash errado, anonimo 401).
DATABASE_PATH=/tmp/b314.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta320.py
"""
import hashlib
import inspect
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b314.db')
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
PW = 'Capy!314xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-313)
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


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:16] if text else ''


_BLOB_RE = re.compile(r'\bavatar\b')  # coluna avatar (blob), nao avatar_hash


def no_blob(queries):
    return not any(_BLOB_RE.search(q) for q in queries)


a = client('qa314a')
b = client('qb314b')
c = client('qc314c')
d = client('qd314d')
e = client('qe314e')
anon = app.test_client()

AV_B = 'data:image/png;base64,' + 'B' * 50000
with get_db() as conn:
    # amizades aceitas: a-b (duas linhas reciproca legada), a-c
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qa314a','qb314b','accepted','2026-12-01 00:00:00')")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qb314b','qa314a','accepted','2026-12-02 00:00:00')")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qc314c','qa314a','accepted','2026-12-03 00:00:00')")
    # pedido pendente valido (de d) e expirado >30d (de e)
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qd314d','qa314a','pending', datetime('now'))")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qe314e','qa314a','pending','2020-01-05 00:00:00')")
    # amigo aceito cuja conta foi apagada (nao pode aparecer)
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('qa314a','fantasma314','accepted','2026-12-04 00:00:00')")
    # b online (presenca agora), c presente mas invisivel
    conn.execute("INSERT INTO user_presence (username, last_seen_at) VALUES ('qb314b', datetime('now'))")
    conn.execute("INSERT INTO user_presence (username, last_seen_at) VALUES ('qc314c', datetime('now'))")
    conn.execute("UPDATE users SET rating=2100, avatar=?, avatar_hash='' WHERE username='qb314b'", (AV_B,))
    conn.execute("UPDATE users SET presence_invisible='sim' WHERE username='qc314c'")

H_B = digest(AV_B)

# 1) quente com amigos: 2 SQL (era 3 ate a 327; Beta 328 fundiu os pendentes), payload completo
r, n_sql, queries, _conn = counted(lambda: a.get('/friends'))
body = r.get_json()
check(r.status_code == 200, 'GET /friends quente responde 200')
check(n_sql == 2, f'quente com amigos: 2 SQL (veio {n_sql})')
check(body.get('friends') == ['qb314b', 'qc314c'],
      'lista: reciproca legada dedupada, apagado fora, ordem NOCASE')
det = {x['username']: x for x in body.get('friend_details', [])}
check(set(det) == {'qb314b', 'qc314c'}, 'detalhes: um por amigo da lista')
check(det.get('qb314b', {}).get('online') is True, 'b online (presenca recente)')
check(det.get('qc314c', {}).get('online') is False, 'c invisivel aparece offline')
check(det.get('qb314b', {}).get('rating') == 2100, 'rating do amigo preservado')
check(det.get('qb314b', {}).get('display_name') == 'qb314b', 'display_name com fallback')
check(body.get('incoming') == ['qd314d'], 'pedido valido na caixa; expirado fora')
inc = body.get('incoming_details') or []
check(len(inc) == 1 and inc[0].get('username') == 'qd314d'
      and inc[0].get('display_name') == 'qd314d', 'incoming_details do pedido valido')

# 2) avatar frio (opt-in vazio): foto integral + reparo do hash
r = a.get('/friends?avatar_hashes=')
det = {x['username']: x for x in r.get_json()['friend_details']}
check(det['qb314b'].get('avatar') == AV_B and det['qb314b'].get('avatar_hash') == H_B,
      'amigos frio: foto integral com hash reparado')

# 3) avatar quente: sem blob, avatar_unchanged, e segue 2 SQL
r, n_sql, queries, _conn = counted(lambda: a.get(f'/friends?avatar_hashes=qb314b:{H_B}'))
det = {x['username']: x for x in r.get_json()['friend_details']}
check(det['qb314b'].get('avatar') == '' and det['qb314b'].get('avatar_unchanged') is True,
      'amigos quente: inalterado')
check(no_blob(queries), 'amigos quente: nenhuma leitura de blob')
check(n_sql == 2, f'amigos quente: 2 SQL (veio {n_sql})')

# 4) sem amigos: listas vazias, mesma contagem fundida (2 SQL)
r, n_sql, queries, _conn = counted(lambda: d.get('/friends'))
body = r.get_json()
check(r.status_code == 200 and body.get('friends') == [] and body.get('friend_details') == [],
      'sem amigos: listas vazias')
check(n_sql == 2, f'sem amigos: 2 SQL como antes (veio {n_sql})')

# 5) anonimo: 401 igual
r = anon.get('/friends')
check(r.status_code == 401, 'anonimo 401')

# 6) guarda de fonte: a fusao existe e o IN de detalhes sumiu da rota
src_fn = inspect.getsource(social_mod.list_friends)
check('JOIN users u ON CAST(u.username AS TEXT) = CAST(friend AS TEXT)' in src_fn,
      'fusao lista+detalhes presente na rota')
check('sql_placeholders(len(friends))' not in src_fn,
      'sem a segunda SELECT de detalhes (IN) na rota')

# 7) traducao PostgreSQL da forma fundida: placeholders e ORDER BY ok
sql_pg = translate_sql(
    "SELECT friend, u.id FROM (SELECT DISTINCT CAST(fr.sender AS TEXT) AS friend "
    "FROM friend_requests fr WHERE CAST(fr.status AS TEXT) = 'accepted' "
    "AND CAST(fr.sender AS TEXT) = CAST(? AS TEXT)) JOIN users u "
    "ON CAST(u.username AS TEXT) = CAST(friend AS TEXT) "
    "ORDER BY friend COLLATE NOCASE ASC LIMIT 200").sql
check(sql_pg.count('%s') == 1 and '?' not in sql_pg,
      'PG: placeholder traduzido na forma fundida')
check('LOWER(friend)' in sql_pg, 'PG: COLLATE NOCASE vira LOWER(friend)')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('test_beta320 PASS')
