"""Beta 165 (frente backend) — 300#40: helper unico da vaga
'waiting' e da consulta de candidato da fila ranqueada.

Antes o INSERT 'waiting' vivia copiado nos tres desfechos do join
(sem candidato, par ocupado, reivindicacao perdida) e a consulta
de candidato vivia copiada no join e no poll, ja divergindo.
Agora _insert_ranked_queue_waiting e _find_ranked_queue_candidate
(blueprints/game.py) sao o unico lugar; as diferencas reais sao
parametros explicitos: cruzado consentido so no poll (Beta 164) e
ordem so-por-espera so no join de faixa aberta. Este teste prova
comportamento preservado: ordem fechada x aberta, guardas do
candidato (Google, presenca/heartbeat frescos, fora de PvP ativa,
faixas dos dois lados, CAST p/ BLOB), os tres desfechos que
gravam 'waiting' e consentimento fail-closed.

DATABASE_PATH=/tmp/beta165_backend.db python3 tests/test_beta165_backend.py
"""
import itertools
import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta165_backend.db')

import xadrez  # noqa: E402
import blueprints.game as game_module  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

from _csrf_client import install as _install_csrf_client  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
suffix = secrets.token_hex(3)
_ips = itertools.count(1)
PASSWORD = 'senha-forte-165'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def make_user(tag, rating=1000):
    name = 'b165%s%s' % (tag, suffix)
    cli = app.test_client()
    cli.environ_base['REMOTE_ADDR'] = '10.165.0.%d' % next(_ips)
    limiter._requests.clear()
    r = cli.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (name, r.status_code)
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET google_sub = ?, google_email = ?, "
            "calibrated = 1, rating = ? WHERE username = ?",
            ('sub-' + name, name + '@example.com', rating, name))
    return name, cli


alice_name, alice = make_user('a', 1000)
bob_name, bob = make_user('b', 1200)
carol_name, carol = make_user('c', 1010)
dave_name, dave = make_user('d', 1000)
NAMES = (alice_name, bob_name, carol_name, dave_name)


def reset():
    limiter._requests.clear()
    with get_db() as conn:
        conn.execute("DELETE FROM ranked_queue")
        conn.execute(
            "UPDATE games SET status = 'aborted', winner = 'aborted' "
            "WHERE CAST(status AS TEXT) = 'active' AND ("
            "CAST(white_user AS TEXT) IN (?, ?, ?, ?) OR "
            "CAST(black_user AS TEXT) IN (?, ?, ?, ?))",
            NAMES + NAMES)
        for name in NAMES:
            conn.execute(
                "INSERT INTO user_presence (username, last_seen_at) "
                "VALUES (?, CURRENT_TIMESTAMP) ON CONFLICT(username) "
                "DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP", (name,))


def seed_queue(name, rating, time_control='180,2', queued_seconds=5,
               min_rating=0, max_rating=2147483647, allow=0):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO ranked_queue (username, rating, min_rating, "
            "max_rating, time_control, status, game_id, queued_at, "
            "heartbeat_at, allow_other_time_control) VALUES "
            "(?, ?, ?, ?, ?, 'waiting', NULL, datetime('now', ?), "
            "CURRENT_TIMESTAMP, ?)",
            (name, rating, min_rating, max_rating, time_control,
             '-%d seconds' % queued_seconds, allow))


def join(cli, payload):
    limiter._requests.clear()
    return cli.post('/matchmaking/ranked/join', json=payload)


def poll(cli):
    limiter._requests.clear()
    return cli.get('/matchmaking/ranked/status')


def queue_row(name):
    with get_db() as conn:
        return conn.execute(
            "SELECT status, time_control, game_id, queued_at, "
            "heartbeat_at, rating, min_rating, max_rating, "
            "allow_other_time_control FROM ranked_queue "
            "WHERE CAST(username AS TEXT) = ?", (name,)).fetchone()


def active_games():
    with get_db() as conn:
        return conn.execute(
            "SELECT id, white_user, black_user, time_initial, "
            "time_increment FROM games "
            "WHERE CAST(status AS TEXT) = 'active' AND ("
            "CAST(white_user AS TEXT) IN (?, ?, ?, ?) OR "
            "CAST(black_user AS TEXT) IN (?, ?, ?, ?))",
            NAMES + NAMES).fetchall()


def find_candidate(**overrides):
    args = dict(username=alice_name, time_control='180,2',
                minimum_rating=900, maximum_rating=1200, rating=1000)
    args.update(overrides)
    with get_db() as conn:
        row = game_module._find_ranked_queue_candidate(conn, **args)
    return row['username'] if row else None


# --- 1) duplicacao removida de verdade (estatico) ---
src = open(os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'blueprints', 'game.py'),
    encoding='utf-8').read()
check(src.count("'waiting', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP") == 1,
      'um unico INSERT waiting (antes 3 copias)')
check(src.count('JOIN user_presence p') == 1
      and src.count("TRIM(COALESCE(CAST(u.google_sub AS TEXT), '')) != ''") == 1,
      'uma unica consulta de candidato (antes join + poll)')
check(src.count('_insert_ranked_queue_waiting(') == 4
      and src.count('_find_ranked_queue_candidate(') == 3,
      'helpers usados nos 3 desfechos do join e nos 2 chamadores')

# --- 2) sem candidato: join grava waiting completo ---
reset()
data = join(alice, {'time_control': '180,2',
                    'allow_other_time_control': True}).get_json()
row = queue_row(alice_name)
check(data.get('status') == 'queued' and row['status'] == 'waiting'
      and row['game_id'] is None and row['queued_at']
      and row['heartbeat_at'] and row['rating'] == 1000
      and row['allow_other_time_control'] == 1,
      'sem candidato entra waiting com heartbeat e consentimento')

# --- 3) faixa fechada: rating mais proximo vence espera maior ---
reset()
seed_queue(bob_name, 1200, queued_seconds=60)
seed_queue(carol_name, 1010, queued_seconds=5)
data = join(alice, {'time_control': '180,2'}).get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and {games[0]['white_user'], games[0]['black_user']}
      == {alice_name, carol_name}
      and queue_row(bob_name)['status'] == 'waiting',
      'faixa fechada pareia o rating mais proximo, nao o mais antigo')

# --- 4) faixa aberta: so a espera manda (ordem antiga do join) ---
reset()
seed_queue(bob_name, 1200, queued_seconds=60)
seed_queue(carol_name, 1010, queued_seconds=5)
data = join(alice, {'time_control': '180,2', 'min_offset': -9999,
                    'max_offset': 9999}).get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and {games[0]['white_user'], games[0]['black_user']}
      == {alice_name, bob_name},
      'faixa aberta pareia quem espera ha mais tempo')

# --- 5) cruzado: join nao cruza; poll consentido cruza (Beta 164) ---
reset()
seed_queue(bob_name, 1000, time_control='300,0', queued_seconds=60, allow=1)
data = join(alice, {'time_control': '180,2',
                    'allow_other_time_control': True}).get_json()
check(data.get('status') == 'queued' and not active_games(),
      'join nao pareia outro ritmo na entrada')
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET queued_at = datetime('now', '-60 seconds'), "
        "heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?",
        (alice_name,))
data = poll(alice).get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and games[0]['time_initial'] in (180, 300),
      'poll com consentimento dos dois pareia o cruzado uma vez')

# --- 6) guardas do candidato (helper direto) ---
reset()
seed_queue(bob_name, 1000)
check(find_candidate() == bob_name, 'candidato valido e achado')
check(find_candidate(username=bob_name) is None,
      'candidato nunca e o proprio jogador')
check(find_candidate(minimum_rating=1001) is None,
      'rating do candidato fora da faixa de quem busca nao pareia')
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET min_rating = 1001 "
                 "WHERE username = ?", (bob_name,))
check(find_candidate() is None,
      'faixa do candidato sem incluir quem busca nao pareia')
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET min_rating = 0 "
                 "WHERE username = ?", (bob_name,))
    conn.execute("UPDATE users SET google_sub = NULL WHERE username = ?",
                 (bob_name,))
check(find_candidate() is None, 'candidato sem Google nao pareia')
with get_db() as conn:
    conn.execute("UPDATE users SET google_sub = ? WHERE username = ?",
                 ('sub-' + bob_name, bob_name))
    conn.execute("UPDATE user_presence SET "
                 "last_seen_at = datetime('now', '-121 seconds') "
                 "WHERE username = ?", (bob_name,))
check(find_candidate() is None, 'presenca velha nao pareia')
with get_db() as conn:
    conn.execute("UPDATE user_presence SET last_seen_at = CURRENT_TIMESTAMP "
                 "WHERE username = ?", (bob_name,))
    conn.execute("UPDATE ranked_queue SET "
                 "heartbeat_at = datetime('now', '-91 seconds'), "
                 "queued_at = datetime('now', '-91 seconds') "
                 "WHERE username = ?", (bob_name,))
check(find_candidate() is None, 'heartbeat velho nao pareia')
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP "
                 "WHERE username = ?", (bob_name,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, game_type) VALUES (?, ?, ?, ?, 'active', 'pvp')",
        ('b165busy' + suffix, bob_name, carol_name, bob_name))
check(find_candidate() is None, 'candidato em PvP ativa nao pareia')
reset()

# --- 7) dados corrompidos: BLOB casa, consentimento lixo nao ---
seed_queue(bob_name, 1000, time_control='300,0', queued_seconds=60, allow=1)
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET rating = CAST('1000' AS BLOB), "
        "min_rating = CAST('0' AS BLOB), "
        "max_rating = CAST('2147483647' AS BLOB), "
        "status = CAST('waiting' AS BLOB), "
        "allow_other_time_control = CAST('1' AS BLOB) "
        "WHERE username = ?", (bob_name,))
check(find_candidate(allow_cross_time_control=True) is None,
      'consentimento em BLOB nao autoriza cruzado')
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET allow_other_time_control = 1, "
                 "time_control = '180,2' WHERE username = ?", (bob_name,))
check(find_candidate() == bob_name,
      'rating/faixa/status em BLOB ainda pareiam no ritmo exato')
with get_db() as conn:
    conn.execute("UPDATE ranked_queue SET time_control = '300,0' "
                 "WHERE username = ?", (bob_name,))
check(find_candidate(allow_cross_time_control=1) is None
      and find_candidate(allow_cross_time_control=True) == bob_name,
      'cruzado so liga com True booleano (1 nao e consentimento novo)')
reset()
with get_db() as conn:
    game_module._insert_ranked_queue_waiting(
        conn, alice_name, 1000, 900, 1200, '180,2', 1)
check(queue_row(alice_name)['allow_other_time_control'] == 0,
      'helper grava consentimento 0 p/ valor nao-booleano')

# --- 8) par ocupado na corrida: volta waiting sem duplicar ---
# (o join encerra a PvP antiga de quem entra antes de buscar; o
# busy_now e a janela entre a busca do candidato e a trava do par)
reset()
seed_queue(bob_name, 1000)
real_lock = game_module.lock_user_games_pair


def busy_during_claim(conn, first, second):
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, game_type) VALUES (?, ?, ?, ?, 'active', 'pvp')",
        ('b165self' + suffix, alice_name, carol_name, alice_name))
    return real_lock(conn, first, second)


game_module.lock_user_games_pair = busy_during_claim
try:
    data = join(alice, {'time_control': '180,2'}).get_json()
finally:
    game_module.lock_user_games_pair = real_lock
check(data.get('status') == 'queued'
      and queue_row(alice_name)['status'] == 'waiting'
      and queue_row(bob_name)['status'] == 'waiting'
      and len(active_games()) == 1,
      'par ocupado na corrida volta waiting, sem 2a partida')

# --- 9) reivindicacao perdida na corrida: volta waiting ---
reset()
seed_queue(bob_name, 1000)
real_lock = game_module.lock_user_games_pair


def steal_during_claim(conn, first, second):
    # Janela real: candidato escolhido, claim ainda nao feito.
    conn.execute(
        "UPDATE ranked_queue SET status = 'matched', game_id = 'outra' "
        "WHERE CAST(username AS TEXT) = ?", (bob_name,))
    return real_lock(conn, first, second)


game_module.lock_user_games_pair = steal_during_claim
try:
    data = join(alice, {'time_control': '180,2'}).get_json()
finally:
    game_module.lock_user_games_pair = real_lock
check(data.get('status') == 'queued'
      and queue_row(alice_name)['status'] == 'waiting'
      and not active_games(),
      'claim perdido volta waiting sem criar partida duplicada')

# --- 10) anonimo nao entra (sem oraculo novo) ---
reset()
anon = app.test_client()
anon.environ_base['REMOTE_ADDR'] = '10.165.9.9'
limiter._requests.clear()
check(anon.post('/matchmaking/ranked/join',
                json={'time_control': '180,2'}).status_code == 401,
      'anonimo nao entra na fila')

reset()
print()
sys.exit(1 if errors else 0)
