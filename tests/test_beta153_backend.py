"""Beta 153 (backend): SELECT * fora dos caminhos quentes de partida
e de presente (MELHORIAS_300 #51/#101, parcial).

Antes: 20 `SELECT * FROM games` (state/move/resign/draw/takeback/
timeout/abort/dica/fila ranqueada) e 2 `SELECT * FROM gift_requests`
(respond/cancel) liam a linha inteira; toda coluna nova no schema
mudava o payload lido sem ninguem decidir. Agora a linha de partida
vem da lista explicita unica `_GAME_ROW_COLUMNS` (conferida contra o
schema real) e o presente le so as colunas que usa/estorna. Restam
SELECT * de clubes/guerras em social.py: item segue aberto (parcial).
DATABASE_PATH=/tmp/b153back.db python3 tests/test_beta153_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b153back.db')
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


from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.security import hash_password  # noqa: E402
from blueprints.game import _GAME_ROW_COLUMNS  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-153'
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row

# --- estatico: nenhum SELECT * de games/gift_requests sobrou --------
game_src = open(os.path.join(ROOT, 'blueprints', 'game.py'),
                encoding='utf-8').read()
social_src = open(os.path.join(ROOT, 'blueprints', 'social.py'),
                  encoding='utf-8').read()
check('SELECT * FROM games' not in game_src,
      'nenhum SELECT * FROM games em blueprints/game.py (300#51)')
check(game_src.count('SELECT {_GAME_ROW_COLUMNS} FROM games') == 19,  # Beta 162: helper de timeout unificou leituras
      'os 19 sitios leem pela lista explicita unica (300#51)')
check('SELECT * FROM gift_requests' not in social_src,
      'nenhum SELECT * FROM gift_requests em blueprints/social.py (300#101)')

# --- a lista e exatamente o schema (nem falta, nem sobra, nem repete)
cols = [c.strip() for c in _GAME_ROW_COLUMNS.split(',')]
schema = [r['name'] for r in db.execute('PRAGMA table_info(games)')]
check(sorted(cols) == sorted(schema) and len(cols) == len(set(cols)),
      f'lista == schema real de games ({len(cols)} colunas) (300#51)')

# --- funcional: partida contra bot (state + abort leem a linha) -----
for name in ('alice153', 'bob153'):
    db.execute(
        "INSERT INTO users (username, display_name, password, coins, "
        "rating, calibrated, is_admin) VALUES (?, ?, ?, 1000, 400, 1, 0)",
        (name, name, hash_password(PW)))
db.commit()


def login(name):
    client = app.test_client()
    resp = client.post('/login', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code)
    return client


alice, bob = login('alice153'), login('bob153')
r = alice.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                     'time_control': '180,2',
                                     'bot_number': 1, 'bot_rating': 500,
                                     'rated': False})
gid = (r.get_json() or {}).get('game_id')
check(r.status_code == 200 and gid, 'cria partida contra bot (300#51)')
r = alice.get(f'/game/{gid}/state')
check(r.status_code == 200
      and (r.get_json() or {}).get('status') in ('active', 'waiting'),
      f'state le a linha pela lista explicita ({r.status_code}) (300#51)')

# Coluna nova no schema NAO entra no payload sozinha (o ponto do #101):
# com SELECT * ela vazaria para quem le a linha; com a lista, nao.
db.execute("ALTER TABLE games ADD COLUMN segredo153 TEXT DEFAULT 'x153'")
db.commit()
r = alice.get(f'/game/{gid}/state')
check(r.status_code == 200 and 'x153' not in r.get_data(as_text=True)
      and 'segredo153' not in r.get_data(as_text=True),
      'coluna nova nao vaza no state sem entrar na lista (300#101)')
r = alice.post(f'/game/{gid}/abort', json={})
check(r.status_code == 200, f'abort segue funcionando ({r.status_code}) (300#51)')


def coins(name):
    return db.execute('SELECT coins FROM users WHERE username = ?',
                      (name,)).fetchone()['coins']


def gift(sender, recipient, item='banner_pawn', price=20, fee=50,
         message='oi153'):
    cur = db.execute(
        'INSERT INTO gift_requests (sender, recipient, item_id, message, '
        'item_price, fee) VALUES (?, ?, ?, ?, ?, ?)',
        (sender, recipient, item, message, price, fee))
    db.commit()
    return cur.lastrowid


# --- presente: aceitar le sender/message/item e entrega -------------
g1 = gift('bob153', 'alice153')
r = alice.post('/gifts/respond', json={'gift_id': g1, 'accept': True})
body = r.get_json() or {}
check(r.status_code == 200 and body.get('sender') == 'bob153'
      and body.get('message') == 'oi153'
      and body.get('item_id') == 'banner_pawn',
      f'aceitar presente devolve sender/message/item ({r.status_code}) (300#101)')

# Terceiro nao responde presente alheio (permissao intacta).
g2 = gift('bob153', 'alice153', item='banner_knight', price=50)
r = bob.post('/gifts/respond', json={'gift_id': g2, 'accept': True})
check(r.status_code == 404,
      f'remetente nao aceita o proprio presente ({r.status_code}) (300#101)')

# Recusar com preco/taxa corrompidos: estorno clampado, sem cunhar.
before = coins('bob153')
g3 = gift('bob153', 'alice153', item='banner_rook', price='lixo',
          fee=999999)
r = alice.post('/gifts/respond', json={'gift_id': g3, 'accept': False})
check(r.status_code == 200 and coins('bob153') == before + 50,
      'recusa com preco corrompido estorna so a taxa clampada (300#101)')

# Cancelar: estorno 1x; segundo cancelamento (corrida sequencial)
# cai no 404 e nao estorna de novo.
before = coins('alice153')
g4 = gift('alice153', 'bob153', item='frame_oak', price=60, fee=50)
r1 = alice.post('/gifts/cancel', json={'gift_id': g4})
r2 = alice.post('/gifts/cancel', json={'gift_id': g4})
check(r1.status_code == 200 and (r1.get_json() or {}).get('refunded') == 110
      and r2.status_code == 404 and coins('alice153') == before + 110,
      'cancelar estorna 110 uma vez so; repetido e 404 (300#101)')
r = alice.post('/gifts/cancel', json={'gift_id': g2})  # g2: bob -> alice
check(r.status_code == 404,
      f'destinatario nao cancela presente alheio ({r.status_code}) (300#101)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
