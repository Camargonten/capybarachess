"""Beta 157 (backend): avatar fora das listas sociais repetidas
(300#149, parcial -- segue a Beta 156 no /auth/me).

Antes: o avatar base64 (ate ~1 MB por pessoa) voltava inteiro em
toda lista social -- ranking (100), busca (10), perfil, amigos e
membros de clube (ate 500). Agora, opt-in pela presenca de
?avatar_hashes=usuario:hash,usuario2:hash (perfil tambem aceita o
?avatar_hash= unico do /auth/me): entrada inalterada vem com
avatar='' + avatar_unchanged=True e o cliente mantem a copia
local; com o parametro (mesmo vazio) cada entrada traz avatar_hash
p/ guardar. Sem o parametro o payload e identico ao de antes e o
servidor nem hasheia as fotos -- cliente atual nao muda. Parcial:
falta o cliente enviar o mapa e guardar as copias, e a foto segue
na linha users.
DATABASE_PATH=/tmp/b157back.db python3 tests/test_beta157_backend.py
"""
import hashlib
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b157back.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:16]


from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-157'
db = sqlite3.connect(os.environ['DATABASE_PATH'])


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    limiter._requests.clear()
    return client


def get(client, path, query=None):
    limiter._requests.clear()
    resp = client.get(path, query_string=query or {})
    return resp, resp.get_json() or {}


def by_name(entries, name):
    return next((e for e in entries if e.get('username') == name), {})


alice = register('alice157')
bob = register('bob157')
carol = register('carol157')
mallory = register('mallory157')
AV_BOB = 'data:image/png;base64,' + 'B' * 200000
AV_CAROL = 'data:image/png;base64,' + 'C' * 5000
db.execute("UPDATE users SET avatar = ?, rating = 2000 WHERE username = 'bob157'", (AV_BOB,))
db.execute("UPDATE users SET avatar = ?, rating = 1900 WHERE username = 'carol157'", (AV_CAROL,))
db.execute("UPDATE users SET rating = 1800 WHERE username = 'alice157'")
# Nome com espaco (valido) direto na tabela: chave do mapa tem que casar.
AV_DAVE = 'data:image/png;base64,' + 'D' * 3000
db.execute("INSERT INTO users (username, display_name, password, rating, avatar) "
           "VALUES ('dave 157', 'dave 157', 'x', 1700, ?)", (AV_DAVE,))
db.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('alice157', 'bob157', 'accepted')")
db.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('carol157', 'alice157', 'accepted')")
cur = db.execute("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube 157', 'bob157', 'public')")
club_id = cur.lastrowid
cur = db.execute("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube Privado 157', 'bob157', 'private')")
private_id = cur.lastrowid
for cid, members in ((club_id, ('bob157', 'carol157', 'alice157')),
                     (private_id, ('bob157', 'alice157'))):
    for member in members:
        db.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'member')",
                   (cid, member))
db.commit()

# --- ranking sem parametro: payload de antes, sem hash ---------------
resp, body = get(alice, '/ranking/online')
entry = by_name(body.get('ranking', []), 'bob157')
check(entry.get('avatar') == AV_BOB and 'avatar_hash' not in entry
      and 'avatar_unchanged' not in entry and len(resp.get_data()) > 200000,
      f"ranking sem parametro: integral, sem campos novos, {len(resp.get_data())}B (300#149)")

# --- ranking com parametro vazio: aprende os hashes ------------------
resp, body = get(alice, '/ranking/online', {'avatar_hashes': ''})
entry = by_name(body.get('ranking', []), 'bob157')
mine = by_name(body.get('ranking', []), 'alice157')
check(entry.get('avatar') == AV_BOB and entry.get('avatar_hash') == digest(AV_BOB)
      and entry.get('avatar_unchanged') is False
      and mine.get('avatar') == '' and mine.get('avatar_hash') == ''
      and mine.get('avatar_unchanged') is False,
      'ranking ?avatar_hashes= vazio: hash p/ guardar, sem foto hash vazio (300#149)')

# --- ranking com mapa: so o inalterado some --------------------------
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'bob157:{digest(AV_BOB)},dave 157:{digest(AV_DAVE)}'})
bob_e = by_name(body.get('ranking', []), 'bob157')
carol_e = by_name(body.get('ranking', []), 'carol157')
dave_e = by_name(body.get('ranking', []), 'dave 157')
check(bob_e.get('avatar') == '' and bob_e.get('avatar_unchanged') is True
      and bob_e.get('avatar_hash') == digest(AV_BOB)
      and carol_e.get('avatar') == AV_CAROL
      and carol_e.get('avatar_unchanged') is False
      and dave_e.get('avatar') == '' and dave_e.get('avatar_unchanged') is True
      and len(resp.get_data()) < 20000,
      f"ranking com mapa: inalterados omitidos (incl. nome com espaco), "
      f"resposta {len(resp.get_data())}B (300#149)")

# --- mapa lixo/gigante/duplicado: integral, sem 500 ------------------
for label, mapa in (
        ('hash errado', f'bob157:{"0" * 16}'),
        ('sem dois-pontos', 'bob157'),
        ('hash maiusculo', f'bob157:{digest(AV_BOB).upper()}'),
        ('hash com lixo', 'bob157:zzzzzzzzzzzzzzzz'),
        ('gigante', 'x' * 100000),
        ('so virgulas', ',' * 50000)):
    resp, body = get(alice, '/ranking/online', {'avatar_hashes': mapa})
    entry = by_name(body.get('ranking', []), 'bob157')
    check(resp.status_code == 200 and entry.get('avatar') == AV_BOB
          and entry.get('avatar_unchanged') is False,
          f'mapa invalido ({label}): avatar integral (300#149)')
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'bob157:{"0" * 16},bob157:{digest(AV_BOB)}'})
check(by_name(body.get('ranking', []), 'bob157').get('avatar_unchanged') is True,
      'par duplicado: ultimo vence (300#149)')
cheio = ','.join(f'u{i}:{"0" * 16}' for i in range(600))
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'{cheio},bob157:{digest(AV_BOB)}'})
check(resp.status_code == 200
      and by_name(body.get('ranking', []), 'bob157').get('avatar') == AV_BOB,
      'teto de 600 entradas: alem dele a foto volta integral (300#149)')

# --- busca: mesmo contrato; anonimo segue sem lista ------------------
resp, body = get(alice, '/users/search', {'query': 'bob157'})
entry = by_name(body.get('users', []), 'bob157')
check(entry.get('avatar') == AV_BOB and 'avatar_hash' not in entry,
      'busca sem parametro: integral, sem campos novos (300#149)')
resp, body = get(alice, '/users/search',
                 {'query': 'bob157', 'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
entry = by_name(body.get('users', []), 'bob157')
check(entry.get('avatar') == '' and entry.get('avatar_unchanged') is True
      and len(resp.get_data()) < 2000,
      f"busca com mapa: omitido, resposta {len(resp.get_data())}B (300#149)")
anon = app.test_client()
resp, body = get(anon, '/users/search',
                 {'query': 'bob157', 'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
check(resp.status_code == 401 and AV_BOB.encode() not in resp.get_data(),
      'busca anonima com mapa alheio: 401 (guard global), sem foto (300#149)')

# --- perfil: mapa e avatar_hash unico; sem parametro, o de antes -----
resp, body = get(alice, '/players/bob157')
check(body.get('avatar') == AV_BOB and 'avatar_hash' not in body,
      'perfil sem parametro: integral, sem campos novos (300#149)')
for label, query in (('avatar_hash unico', {'avatar_hash': digest(AV_BOB)}),
                     ('mapa', {'avatar_hashes': f'bob157:{digest(AV_BOB)}'})):
    resp, body = get(alice, '/players/bob157', query)
    check(body.get('avatar') == '' and body.get('avatar_unchanged') is True
          and body.get('avatar_hash') == digest(AV_BOB)
          and len(resp.get_data()) < 5000,
          f'perfil com {label}: omitido, {len(resp.get_data())}B (300#149)')
resp, body = get(mallory, '/players/bob157', {'avatar_hash': '0' * 16})
check(body.get('avatar') == AV_BOB and body.get('avatar_unchanged') is False,
      'perfil de terceiro com hash errado: integral (publico, como antes) (300#149)')

# --- amigos: mapa omite os dois; anonimo 401 sem foto ----------------
resp, body = get(alice, '/friends')
entry = by_name(body.get('friend_details', []), 'bob157')
check(entry.get('avatar') == AV_BOB and 'avatar_hash' not in entry,
      'amigos sem parametro: integral, sem campos novos (300#149)')
resp, body = get(alice, '/friends',
                 {'avatar_hashes': f'bob157:{digest(AV_BOB)},carol157:{digest(AV_CAROL)}'})
details = body.get('friend_details', [])
check(by_name(details, 'bob157').get('avatar_unchanged') is True
      and by_name(details, 'carol157').get('avatar_unchanged') is True
      and len(resp.get_data()) < 2000,
      f"amigos com mapa: omitidos, resposta {len(resp.get_data())}B (300#149)")
resp, body = get(anon, '/friends', {'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
check(resp.status_code == 401 and AV_BOB.encode() not in resp.get_data(),
      'amigos anonimo com mapa alheio: 401 sem foto (300#149)')

# --- clube: membros com mapa; privado p/ nao-membro segue 403 --------
resp, body = get(alice, f'/clubs/{club_id}')
entry = by_name(body.get('members', []), 'bob157')
check(entry.get('avatar') == AV_BOB and 'avatar_hash' not in entry,
      'clube sem parametro: integral, sem campos novos (300#149)')
resp, body = get(alice, f'/clubs/{club_id}',
                 {'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
members = body.get('members', [])
check(by_name(members, 'bob157').get('avatar_unchanged') is True
      and by_name(members, 'carol157').get('avatar') == AV_CAROL
      and len(resp.get_data()) < 20000,
      f"clube com mapa: inalterado omitido, resposta {len(resp.get_data())}B (300#149)")
resp, body = get(mallory, f'/clubs/{private_id}',
                 {'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
check(resp.status_code == 403 and AV_BOB.encode() not in resp.get_data()
      and b'avatar_hash' not in resp.get_data(),
      'clube privado p/ nao-membro com mapa: 403 sem foto nem hash (300#149)')

# --- trocou/removeu a foto: hash velho nao segura --------------------
# Beta 305: a simulacao grava avatar_hash junto, como todo escritor
# real da coluna faz desde entao (troca/remocao/reset em user.py);
# o guarda em test_beta320.py falha se aparecer escritor sem hash.
novo = 'data:image/png;base64,' + 'N' * 4000
db.execute("UPDATE users SET avatar = ?, avatar_hash = ? WHERE username = 'bob157'",
           (novo, digest(novo)))
db.commit()
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'bob157:{digest(AV_BOB)}'})
entry = by_name(body.get('ranking', []), 'bob157')
check(entry.get('avatar') == novo and entry.get('avatar_hash') == digest(novo)
      and entry.get('avatar_unchanged') is False,
      'foto trocada: hash velho recebe a nova integral (300#149)')
db.execute("UPDATE users SET avatar = '', avatar_hash = '' WHERE username = 'bob157'")  # Beta 305: remocao real zera junto
db.commit()
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'bob157:{digest(novo)}'})
entry = by_name(body.get('ranking', []), 'bob157')
check(entry.get('avatar') == '' and entry.get('avatar_hash') == ''
      and entry.get('avatar_unchanged') is False,
      'foto removida: vazio explicito, nunca inalterado (300#149)')

# --- dado corrompido: avatar em BLOB saneado e hasheado --------------
db.execute("UPDATE users SET avatar = ? WHERE username = 'carol157'",
           (sqlite3.Binary(b'data:image/png;base64,\xff\xfe'),))
db.commit()
blob_text = b'data:image/png;base64,\xff\xfe'.decode('utf-8', 'replace')
resp, body = get(alice, '/ranking/online', {'avatar_hashes': ''})
entry = by_name(body.get('ranking', []), 'carol157')
check(resp.status_code == 200 and entry.get('avatar') == blob_text
      and entry.get('avatar_hash') == digest(blob_text),
      'avatar BLOB saneado e hasheado sobre o texto saneado (300#149)')
resp, body = get(alice, '/ranking/online',
                 {'avatar_hashes': f'carol157:{digest(blob_text)}'})
check(by_name(body.get('ranking', []), 'carol157').get('avatar_unchanged') is True,
      'hash do BLOB saneado tambem omite (300#149)')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
