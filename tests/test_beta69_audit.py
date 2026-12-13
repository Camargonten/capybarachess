"""Beta 69: senha sem teto de tentativas e cota de abortos furada por corrida.

Dois bugs reproduzidos antes da correção:

1. ``POST /account/password`` era o único POST autenticado sensível sem
   ``@rate_limit`` (logout/logout_all são benignos). Com uma sessão válida
   (cookie vazado), a senha atual podia ser testada sem teto: 8 tentativas
   erradas respondiam 8×403, nenhuma 429. Correção: ``rate_limit(5, 60)``
   por usuário+endpoint, como no restante do app.

2. A cota diária de abortos (7 em 24 h) era conferida sob a trava POR JOGO
   (``game:{id}``). No PostgreSQL (READ COMMITTED), abortar dois jogos ao
   mesmo tempo lia o mesmo ``used`` nas duas transações e os dois passavam
   — 8 abortos no dia. Correção: a trava comum ``user-games:{username}``
   (``lock_user_games_pair``, a mesma do /game/create) antes da contagem,
   serializando abortos de jogos diferentes do mesmo usuário.

1. Sequência antiga de SQL reproduzida (duas conexões leem used=6, as duas
   inserem, total 8).
2. HTTP: tentativas de senha errada passam a receber 429 após o limite; a
   troca correta continua funcionando antes do limite.
3. HTTP: com 6 abortos no dia, o 7º aborto passa e o 8º recebe 429.
4. Guardas estruturais: o decorator no endpoint de senha e a trava
   user-games antes da contagem no abort.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta69.db python3 tests/test_beta69_audit.py
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Senha!69abc'


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


# --- 1. Sequência antiga reproduzida em SQL puro -------------------------
db_path = os.environ['DATABASE_PATH']
seed = sqlite3.connect(db_path)
seed.execute("DELETE FROM game_aborts WHERE username = 'quota69'")
for i in range(6):
    seed.execute(
        "INSERT INTO game_aborts (game_id, username) VALUES (?, 'quota69')", (f'seed69-{i}',))
seed.commit()
seed.close()

conn_a = sqlite3.connect(db_path)
conn_b = sqlite3.connect(db_path)
used_a = conn_a.execute(
    "SELECT COUNT(*) FROM game_aborts WHERE username = 'quota69' "
    "AND aborted_at >= datetime('now', '-24 hours')").fetchone()[0]
used_b = conn_b.execute(
    "SELECT COUNT(*) FROM game_aborts WHERE username = 'quota69' "
    "AND aborted_at >= datetime('now', '-24 hours')").fetchone()[0]
check(used_a == 6 and used_b == 6, 'as duas transações leem used=6 e passam na conferência antiga')
conn_a.execute("INSERT INTO game_aborts (game_id, username) VALUES ('race-a', 'quota69')")
conn_a.commit()
conn_b.execute("INSERT INTO game_aborts (game_id, username) VALUES ('race-b', 'quota69')")
conn_b.commit()
total = conn_a.execute("SELECT COUNT(*) FROM game_aborts WHERE username = 'quota69'").fetchone()[0]
check(total == 8, 'sequência antiga grava 8 abortos no dia (cota furada)')
conn_a.close(); conn_b.close()

# --- 2. Senha: teto de tentativas ----------------------------------------
alice = client()
reg = alice.post('/register', json={'username': 'quota69', 'password': PASSWORD})
check(reg.status_code == 200, 'registra quota69')
limiter._requests.clear()

codes = []
for _ in range(8):
    resp = alice.post('/account/password', json={
        'current_password': 'errada!999', 'new_password': 'Nova!1234'})
    codes.append(resp.status_code)
check(codes[:5] == [403] * 5 and 429 in codes[5:],
      f'senha errada: 5×403 e depois 429 (veio {codes})')

# Troca correta antes do limite continua funcionando (cliente novo, balde novo).
bob = client()
reg_bob = bob.post('/register', json={'username': 'troca69', 'password': PASSWORD})
check(reg_bob.status_code == 200, 'registra troca69')
limiter._requests.clear()
ok_change = bob.post('/account/password', json={
    'current_password': PASSWORD, 'new_password': 'Nova!1234'})
check(ok_change.status_code == 200, 'troca de senha correta funciona')
rel = bob.post('/login', json={'username': 'troca69', 'password': 'Nova!1234'})
check(rel.status_code == 200, 'login com a senha nova funciona')

# --- 3. Cota de abortos por HTTP ------------------------------------------
with get_db() as conn:
    conn.execute("DELETE FROM game_aborts WHERE username = 'quota69'")
    for i in range(6):
        conn.execute(
            "INSERT INTO game_aborts (game_id, username) VALUES (?, 'quota69')", (f'http69-{i}',))

def bot_game_id(c):
    r = c.post('/game/create', json={
        'mode': 'bot', 'color': 'white', 'time_control': '180,2',
        'bot_number': 1, 'bot_rating': 500, 'rated': True})
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()['game_id']

limiter._requests.clear()
gid1 = bot_game_id(alice)
abort1 = alice.post(f'/game/{gid1}/abort', json={})
check(abort1.status_code == 200, '7º aborto do dia passa')
gid2 = bot_game_id(alice)
abort2 = alice.post(f'/game/{gid2}/abort', json={})
check(abort2.status_code == 429, '8º aborto do dia recebe 429')

# --- 4. Guardas estruturais ------------------------------------------------
auth_src = read('blueprints', 'auth.py')
check("rate_limit(max_requests=AUTH_PASSWORD_CHANGE_RATE_LIMIT," in auth_src.split('def change_password')[0][-400:]
      and "AUTH_PASSWORD_CHANGE_RATE_LIMIT = 5" in auth_src
      and "AUTH_RATE_WINDOW_SECONDS = 60" in auth_src,
      'change_password tem rate limit de 5/min')
game_src = read('blueprints', 'game.py')
abort_body = game_src.split('def game_abort')[1].split("used = conn.execute")[0]
check('lock_user_games_pair(conn, username, username)' in abort_body,
      'abort toma a trava user-games antes da contagem da cota')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Beta 69: todas as verificações passaram.')
