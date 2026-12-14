"""Beta 156 (backend): avatar fora do /auth/me repetido (300#149 parcial).

Antes: o avatar base64 (ate ~1 MB) voltava inteiro em todo /auth/me,
mesmo quando o cliente ja tinha exatamente essa foto. Agora o payload
traz avatar_hash; quem devolve ?avatar_hash=<hash atual> recebe
avatar='' + avatar_unchanged=True e mantem a copia local (mesmo
contrato do estado da partida, Beta 138). Sem parametro, com hash
errado/velho ou apos trocar/remover a foto, o avatar integral (ou o
vazio) volta -- cliente atual nao muda. Falta o cliente enviar o hash
e guardar a copia: por isso parcial, nao fecha o item (a foto tambem
segue na linha users e nas listas sociais).
DATABASE_PATH=/tmp/b156back.db python3 tests/test_beta156_backend.py
"""
import hashlib
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b156back.db')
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
PW = 'senha-forte-156'
db = sqlite3.connect(os.environ['DATABASE_PATH'])


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    limiter._requests.clear()
    return client, resp.get_json() or {}


def me(client, query=''):
    limiter._requests.clear()
    resp = client.get('/auth/me' + query)
    return resp, resp.get_json() or {}


# --- sem foto: hash vazio nunca conta como inalterado ---------------
alice, payload = register('alice156')
# Cadastro devolve payload minimo (sem avatar); quem traz foto+hash e
# o /auth/me (e o login). Conta nova: hash vazio, nunca inalterado.
_, body = me(alice)
check('avatar' not in payload and body.get('avatar') == ''
      and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False,
      'conta nova sem foto: avatar/hash vazios, unchanged=False (300#149)')
_, body = me(alice, '?avatar_hash=')
check(body.get('avatar') == '' and body.get('avatar_unchanged') is False,
      'hash vazio nao marca inalterado (300#149)')

# --- com foto grande: sem parametro vem inteira + hash ---------------
avatar = 'data:image/png;base64,' + 'A' * 200000
db.execute("UPDATE users SET avatar = ?, avatar_hash = ? WHERE username = 'alice156'",
           (avatar, digest(avatar)))  # Beta 307: escritor real grava avatar+hash juntos (Beta 305)
db.commit()
resp, body = me(alice)
check(body.get('avatar') == avatar
      and body.get('avatar_hash') == digest(avatar)
      and body.get('avatar_unchanged') is False
      and len(resp.get_data()) > 200000,
      'sem parametro: avatar integral + hash (cliente atual) (300#149)')

# --- hash atual: foto nao viaja de novo ------------------------------
resp, body = me(alice, f"?avatar_hash={digest(avatar)}")
check(resp.status_code == 200 and body.get('avatar') == ''
      and body.get('avatar_hash') == digest(avatar)
      and body.get('avatar_unchanged') is True
      and len(resp.get_data()) < 2000,
      f"hash atual: avatar omitido, resposta {len(resp.get_data())}B (300#149)")

# --- hash errado/lixo/gigante: volta inteira, sem 500 ----------------
for bad in ('0' * 16, 'lixo', 'A' * 5000, '%20' + digest(avatar)):
    resp, body = me(alice, f'?avatar_hash={bad}')
    check(resp.status_code == 200 and body.get('avatar') == avatar
          and body.get('avatar_unchanged') is False,
          f'hash invalido {bad[:12]!r}: avatar integral (300#149)')

# --- trocou a foto (outro aparelho): hash velho nao segura a nova ----
novo = 'data:image/png;base64,' + 'B' * 5000
db.execute("UPDATE users SET avatar = ?, avatar_hash = ? WHERE username = 'alice156'",
           (novo, digest(novo)))  # Beta 307: idem
db.commit()
_, body = me(alice, f"?avatar_hash={digest(avatar)}")
check(body.get('avatar') == novo
      and body.get('avatar_hash') == digest(novo)
      and body.get('avatar_unchanged') is False,
      'foto trocada: hash velho recebe a nova integral (300#149)')
_, body = me(alice, f"?avatar_hash={digest(novo)}")
check(body.get('avatar') == '' and body.get('avatar_unchanged') is True,
      'hash da foto nova omite de novo (300#149)')

# --- removeu a foto: nem hash velho nem vazio marcam inalterado ------
db.execute("UPDATE users SET avatar = '', avatar_hash = '' WHERE username = 'alice156'")  # Beta 307: remocao real zera junto
db.commit()
for query in (f"?avatar_hash={digest(novo)}", '?avatar_hash=', ''):
    _, body = me(alice, query)
    check(body.get('avatar') == '' and body.get('avatar_hash') == ''
          and body.get('avatar_unchanged') is False,
          f'foto removida ({query[:20]}): vazio explicito (300#149)')

# --- dado corrompido: avatar em BLOB nao derruba nem vaza cru --------
db.execute("UPDATE users SET avatar = ?, avatar_hash = '' WHERE username = 'alice156'",
           (sqlite3.Binary(b'data:image/png;base64,\xff\xfe'),))  # Beta 307: legado pre-305 nasce com hash vazio
db.commit()
resp, body = me(alice)
blob_text = b'data:image/png;base64,\xff\xfe'.decode('utf-8', 'replace')
check(resp.status_code == 200 and body.get('avatar') == blob_text
      and body.get('avatar_hash') == digest(blob_text),
      'avatar BLOB saneado e hasheado sobre o texto saneado (300#149)')
_, body = me(alice, f"?avatar_hash={digest(blob_text)}")
check(body.get('avatar_unchanged') is True and body.get('avatar') == '',
      'hash do BLOB saneado tambem omite (300#149)')

# --- permissao: anonimo e outra conta nao pegam a foto da alice -----
anon = app.test_client()
limiter._requests.clear()
resp = anon.get(f"/auth/me?avatar_hash={digest(blob_text)}")
check(resp.status_code == 401
      and blob_text.encode('utf-8', 'replace') not in resp.get_data(),
      'anonimo com hash alheio: 401 sem foto (300#149)')
mallory, _ = register('mallory156')
_, body = me(mallory, f"?avatar_hash={digest(blob_text)}")
check(body.get('username') == 'mallory156' and body.get('avatar') == ''
      and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False,
      'outra conta com hash alheio: so o proprio payload vazio (300#149)')

# --- login devolve foto integral + hash p/ o cliente guardar ---------
db.execute("UPDATE users SET avatar = ?, avatar_hash = ? WHERE username = 'alice156'",
           (avatar, digest(avatar)))  # Beta 307: idem
db.commit()
limiter._requests.clear()
fresh = app.test_client()
resp = fresh.post('/login', json={'username': 'alice156', 'password': PW})
body = resp.get_json() or {}
check(resp.status_code == 200 and body.get('avatar') == avatar
      and body.get('avatar_hash') == digest(avatar)
      and body.get('avatar_unchanged') is False,
      'login: avatar integral + hash (300#149)')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
