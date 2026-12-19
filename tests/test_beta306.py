"""Beta 306: latencia social — hash da foto gravado fora do ranking.

Antes (Beta 305): o padrao de hash gravado (avatar_hash, Beta 305)
valia so no GET /ranking/online. Os outros usos do _avatar_fields
— busca de jogadores (GET /users/search, ate 10 + passada sem
acento de ate 300 linhas), perfil (GET /players/<username>),
amigos (GET /friends) e membros de clube (GET /clubs/<id>, ate
500) — liam a coluna avatar (base64 de ate ~900 KB por linha) em
TODA chamada com opt-in, mesmo na chamada quente em que o payload
omitida o blob (Beta 157): o custo morava na leitura do banco
(round-trip Render<->Neon em producao) e no sha256 em Python.
Agora os quatro leem so o avatar_hash gravado na consulta
principal e as fotos de quem mudou (ou sem hash gravado) vem
numa segunda consulta so pelos ids que faltam, com reparo unico
do hash gravado ('0' = sem foto confirmado) — o mesmo helper
(_stored_avatar_fields/_fill_pending_avatars) que o ranking
passou a usar. Sem opt-in, o blob volta inline como antes.
Payloads frios/quentes identicos em bytes aos da Beta 305
(sonda local 305 vs 306, fotos de 200 KB e 50 KB: search
250.490/444 B, perfil 200.430/407 B, amigos 200.285/262 B,
clube 258.911/8.865 B — clube so difere no timestamp da sonda);
SQL quente inalterado (3/9/4/33), leitura de blob na quente de
~250 mil chars para ~16 chars de hash por linha, 0 consultas
com a coluna avatar na quente (305 tinha 1-2 por endpoint).
Conferencia 5x (corrida): reparo do hash guardado pelo hash
lido na fase 1, p/ troca de foto concorrente nao ser
sobrescrita pelo digest velho (check 15).
DATABASE_PATH=/tmp/b306.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta306.py
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b306.db')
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
PW = 'Capy!306xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-305)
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


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:16] if text else ''


_BLOB_RE = re.compile(r'\bavatar\b')  # coluna avatar (blob), nao avatar_hash


def no_blob(queries):
    return not any(_BLOB_RE.search(q) for q in queries)


def stored_hash(username):
    with get_db() as conn:
        row = conn.execute(
            "SELECT avatar_hash FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
    return row['avatar_hash'] if row else None


me = client('me306')
client('big306a')
client('big306b')
client('none306')
client('blob306')
anon = app.test_client()

AV_A = 'data:image/png;base64,' + 'A' * 200000
AV_B = 'data:image/png;base64,' + 'B' * 50000
with get_db() as conn:
    # avatar_hash='' simula linha legada pre-Beta 305 (sem reparo ainda).
    conn.execute("UPDATE users SET avatar=?, avatar_hash='', rating=2100 WHERE username='big306a'", (AV_A,))
    conn.execute("UPDATE users SET avatar=?, avatar_hash='', rating=2000 WHERE username='big306b'", (AV_B,))
    conn.execute("UPDATE users SET avatar=?, avatar_hash='' WHERE username='blob306'", (AV_B[:1000].encode('utf-8'),))
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('me306','big306a','accepted')")
    cur = conn.execute("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube 306','big306a','public')")
    club_id = cur.lastrowid
    cur = conn.execute("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube Privado 306','big306a','private')")
    private_id = cur.lastrowid
    for member in ('me306', 'big306a', 'big306b', 'none306'):
        conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?,?,'member')", (club_id, member))
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?,?,'member')", (private_id, 'big306a'))

H_A, H_B = digest(AV_A), digest(AV_B)
WARM = f'big306a:{H_A},big306b:{H_B}'


def by_name(entries, name):
    return next((e for e in entries if e.get('username') == name), {})


# 1) busca fria (opt-in vazio): foto integral + hash; reparo grava.
r = me.get('/users/search?query=big306&avatar_hashes=')
check(r.status_code == 200, 'busca fria responde 200')
entries = {e['username']: e for e in r.get_json()['users']}
check(entries['big306a']['avatar'] == AV_A and entries['big306a']['avatar_hash'] == H_A
      and entries['big306a']['avatar_unchanged'] is False, 'busca fria: foto integral do big306a com hash')
check(entries['big306b']['avatar'] == AV_B, 'busca fria: foto integral do big306b')
check(stored_hash('big306a') == H_A and stored_hash('big306b') == H_B,
      'busca fria: reparo gravou os hashes')

# 2) busca quente: nao le blob nenhum, mesmos 3 SQL de antes.
r, n_sql, queries = counted(lambda: me.get(f'/users/search?query=big306&avatar_hashes={WARM}'))
entries = {e['username']: e for e in r.get_json()['users']}
check(entries['big306a']['avatar'] == '' and entries['big306a']['avatar_unchanged'] is True
      and entries['big306b']['avatar_unchanged'] is True, 'busca quente: fotos omitidas com hash')
check(no_blob(queries), 'busca quente: nenhuma leitura de blob')
check(n_sql == 3, f'busca quente: 3 SQL como antes (veio {n_sql})')

# 3) perfil: hash gravado lixo cai p/ o blob, responde certo e repara.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar_hash='lixo' WHERE username='big306a'")
r = me.get('/players/big306a?avatar_hash=')
body = r.get_json()
check(r.status_code == 200 and body.get('avatar') == AV_A and body.get('avatar_hash') == H_A
      and body.get('avatar_unchanged') is False, 'perfil frio: foto integral com hash gravado lixo')
check(stored_hash('big306a') == H_A, 'perfil frio: hash gravado reparado')

# 4) perfil quente (unico e mapa): sem blob; Ciclo 12: historico
# em duas fases soma 1 SQL quando a pagina nao enche (fixture
# pequena; perfil cheio para na fase A) — 9 -> 10. Ciclo 13:
# amizade 3->1 + online fundido na leitura do jogador — 10 -> 8
# exato medido nesta fixture.
r, n_sql, queries = counted(lambda: me.get(f'/players/big306a?avatar_hash={H_A}'))
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_unchanged') is True
      and body.get('avatar_hash') == H_A, 'perfil quente (unico): inalterado sem blob')
check(no_blob(queries), 'perfil quente (unico): nenhuma leitura de blob')
check(n_sql == 8, f'perfil quente: 8 SQL Ciclo 13 fusoes (veio {n_sql})')
r = me.get(f'/players/big306a?avatar_hashes=big306a:{H_A}')
check(r.get_json().get('avatar_unchanged') is True, 'perfil quente (mapa): inalterado')

# 5) amigos: frio integral, quente sem blob (2 SQL desde a Beta 328).
r = me.get('/friends?avatar_hashes=')
entry = by_name(r.get_json()['friend_details'], 'big306a')
check(entry.get('avatar') == AV_A and entry.get('avatar_hash') == H_A, 'amigos frio: foto integral')
r, n_sql, queries = counted(lambda: me.get(f'/friends?avatar_hashes={WARM}'))
entry = by_name(r.get_json()['friend_details'], 'big306a')
check(entry.get('avatar') == '' and entry.get('avatar_unchanged') is True, 'amigos quente: inalterado')
check(no_blob(queries), 'amigos quente: nenhuma leitura de blob')
check(n_sql == 2, f'amigos quente: 2 SQL desde a Beta 328 (veio {n_sql})')

# 6) clube: frio integral + sentinela do sem-foto; quente sem blob (31 SQL; era 33 ate a Beta 317 — Beta 318 fundiu total+semana de mensagens; Beta 320 fundiu tambem os check-ins da semana, -1).
r = me.get(f'/clubs/{club_id}?avatar_hashes=')
members = {e['username']: e for e in r.get_json()['members']}
check(members['big306a']['avatar'] == AV_A and members['big306a']['avatar_hash'] == H_A,
      'clube frio: foto integral do big306a')
check(members['none306']['avatar'] == '' and members['none306']['avatar_hash'] == '',
      'clube frio: sem foto segue vazio')
check(stored_hash('none306') == '0', "clube frio: reparo vira sentinela '0' do sem-foto")
r, n_sql, queries = counted(lambda: me.get(f'/clubs/{club_id}?avatar_hashes={WARM}'))
members = {e['username']: e for e in r.get_json()['members']}
check(members['big306a']['avatar_unchanged'] is True and members['big306b']['avatar_unchanged'] is True,
      'clube quente: membros inalterados')
check(no_blob(queries), 'clube quente: nenhuma leitura de blob')
check(n_sql == 26, f'clube quente: 26 SQL (veio {n_sql})')  # Ciclo 4: cache de identidades+fusões

# 7) sem opt-in: blob inline, sem campos de hash (como antes) nos 4.
r = me.get('/users/search?query=big306')
e = {x['username']: x for x in r.get_json()['users']}['big306a']
check(e['avatar'] == AV_A and 'avatar_hash' not in e, 'sem opt-in busca: integral sem hash')
r = me.get('/players/big306a')
check(r.get_json().get('avatar') == AV_A and 'avatar_hash' not in r.get_json(), 'sem opt-in perfil: integral sem hash')
r = me.get('/friends')
e = by_name(r.get_json()['friend_details'], 'big306a')
check(e.get('avatar') == AV_A and 'avatar_hash' not in e, 'sem opt-in amigos: integral sem hash')
r = me.get(f'/clubs/{club_id}')
e = by_name(r.get_json()['members'], 'big306a')
check(e.get('avatar') == AV_A and 'avatar_hash' not in e, 'sem opt-in clube: integral sem hash')

# 8) hash gravado lixo na busca: reconhece pelo blob e repara.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar_hash='lixo' WHERE username='big306a'")
r = me.get(f'/users/search?query=big306&avatar_hashes={WARM}')
e = {x['username']: x for x in r.get_json()['users']}['big306a']
check(e.get('avatar_unchanged') is True and e.get('avatar_hash') == H_A,
      'busca hash lixo: inalterado reconhecido pelo blob')
check(stored_hash('big306a') == H_A, 'busca hash lixo: reparado')

# 9) foto removida com hash velho gravado: payload vazio + sentinela.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar='', avatar_hash='abc123' WHERE username='big306b'")
r = me.get(f'/players/big306b?avatar_hash={H_B}')
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False, 'foto removida: payload vazio como antes')
check(stored_hash('big306b') == '0', 'foto removida: reparo vira sentinela')
with get_db() as conn:  # restaura p/ os checks seguintes
    conn.execute("UPDATE users SET avatar=?, avatar_hash=? WHERE username='big306b'", (AV_B, H_B))

# 10) cliente com hash velho: volta integral.
r = me.get('/users/search?query=big306&avatar_hashes=big306a:0000000000000000')
e = {x['username']: x for x in r.get_json()['users']}['big306a']
check(e['avatar'] == AV_A and e['avatar_unchanged'] is False, 'hash velho do cliente: foto integral de novo')

# 11) BLOB legado: texto saneado com hash certo; quente seguinte sem blob.
r = me.get('/players/blob306?avatar_hashes=')
body = r.get_json()
check(r.status_code == 200 and body.get('avatar') == AV_B[:1000]
      and body.get('avatar_hash') == digest(AV_B[:1000]), 'blob legado: texto saneado com hash certo')
check(stored_hash('blob306') == digest(AV_B[:1000]), 'blob legado: hash reparado')
r, n_sql, queries = counted(lambda: me.get(f'/players/blob306?avatar_hash={digest(AV_B[:1000])}'))
check(r.get_json().get('avatar_unchanged') is True and no_blob(queries),
      'blob legado quente: inalterado sem reler o blob')

# 12) sentinela '0': sem foto resolve sem blob mesmo com hash qualquer.
r, n_sql, queries = counted(lambda: me.get(f'/players/none306?avatar_hash={H_A}'))
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False and no_blob(queries),
      "sentinela '0': vazio sem ler blob")

# 13) guardas: anonimo sem foto; clube privado p/ nao-membro sem vazar hash.
limiter._requests.clear()
r = anon.get(f'/friends?avatar_hashes={WARM}')
check(r.status_code == 401 and AV_A.encode() not in r.get_data(), 'amigos anonimo: 401 sem foto')
limiter._requests.clear()
r = anon.get(f'/players/big306a?avatar_hash={H_A}')
check(r.status_code == 401 and AV_A.encode() not in r.get_data(), 'perfil anonimo: 401 sem foto')
r = me.get(f'/clubs/{private_id}?avatar_hashes={WARM}')
check(r.status_code == 403 and b'avatar_hash' not in r.get_data()
      and AV_A.encode() not in r.get_data(), 'clube privado nao-membro: 403 sem foto nem hash')

# 14) ranking (helper unico pos-refactor): quente segue omitindo.
r = me.get(f'/ranking/online?avatar_hashes=big306a:{H_A}')
e = by_name(r.get_json()['ranking'], 'big306a')
check(e.get('avatar') == '' and e.get('avatar_unchanged') is True
      and e.get('avatar_hash') == H_A, 'ranking quente: helper unico nao quebrou')

# 15) corrida do reparo (conferencia 5x Beta 306): foto trocada entre
# a fase 1 e o reparo — UPDATE guardado pelo hash lido nao sobrescreve
# o hash novo ja gravado pelo escritor da foto (avatar+hash juntos).
from blueprints.social import _fill_pending_avatars  # noqa: E402
with get_db() as conn:
    _row = conn.execute(
        "SELECT id FROM users WHERE CAST(username AS TEXT) = 'big306b'").fetchone()
    _uid_b = _row['id']
    _entry = [{'avatar': '', 'avatar_hash': '', 'avatar_unchanged': False}]
    # fase 1 leu 'velho'; entrementes o banco ja tem o hash certo H_B
    # (escritor gravou avatar+hash). Reparo com stored velho nao casa.
    _fill_pending_avatars(conn, _entry, [(0, _uid_b, 'big306b', 'velho')], {})
    check(_entry[0].get('avatar') == AV_B, 'corrida: fase 2 preenche com o blob real')
check(stored_hash('big306b') == H_B,
      'corrida: reparo guardado nao sobrescreve hash novo')

print('ERROS:', len(errors))
for e in errors:
    print(' -', e)
sys.exit(1 if errors else 0)
