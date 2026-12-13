"""Beta 164 (frente backend) — 300#11: pareamento com outro ritmo
so com consentimento explicito dos dois.

Decisao de UX provada aqui: o ritmo escolhido e o contrato. Antes,
quem esperava 10 s na fila ranqueada era pareado com QUALQUER ritmo
(sem avisar, e arrastando quem tinha acabado de entrar em outro
ritmo). Agora outro ritmo so pareia se os dois enviaram
allow_other_time_control=true no join E os dois esperam ha pelo
menos 10 s; vale o ritmo de quem espera ha mais tempo (empate: o
do adversario, como antes). Sem consentimento (cliente antigo,
ausente, 1, "true", lixo no banco), so o ritmo exato — sem prazo.
Ritmo exato segue pareando como sempre, e tem preferencia sobre o
cruzado consentido. Revogar/trocar de ritmo entre a busca e a
reivindicacao desfaz o pareamento, sem partida duplicada.

DATABASE_PATH=/tmp/beta164_backend.db python3 tests/test_beta164_backend.py
"""
import itertools
import os
import re
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta164_backend.db')

import xadrez  # noqa: E402
import blueprints.game as game_module  # noqa: E402
from core.config import APP_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

from _csrf_client import install as _install_csrf_client  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
suffix = secrets.token_hex(3)
_ips = itertools.count(1)
PASSWORD = 'senha-forte-164'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def make_user(tag):
    name = 'b164%s%s' % (tag, suffix)
    cli = app.test_client()
    cli.environ_base['REMOTE_ADDR'] = '10.164.0.%d' % next(_ips)
    limiter._requests.clear()
    r = cli.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (name, r.status_code)
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET google_sub = ?, google_email = ?, "
            "calibrated = 1, rating = 1000 WHERE username = ?",
            ('sub-' + name, name + '@example.com', name))
    return name, cli


alice_name, alice = make_user('a')
bob_name, bob = make_user('b')
carol_name, carol = make_user('c')
dave_name, dave = make_user('d')
NAMES = (alice_name, bob_name, carol_name, dave_name)


def reset():
    """Fila vazia e nenhuma partida ativa entre os usuarios do teste."""
    limiter._requests.clear()
    with get_db() as conn:
        conn.execute("DELETE FROM ranked_queue")
        conn.execute(
            "UPDATE games SET status = 'aborted', winner = 'aborted' "
            "WHERE CAST(status AS TEXT) = 'active' AND ("
            "CAST(white_user AS TEXT) IN (?, ?, ?, ?) OR "
            "CAST(black_user AS TEXT) IN (?, ?, ?, ?))",
            NAMES + NAMES)


def join(cli, time_control, allow='absent'):
    limiter._requests.clear()
    payload = {'time_control': time_control}
    if allow != 'absent':
        payload['allow_other_time_control'] = allow
    return cli.post('/matchmaking/ranked/join', json=payload)


def poll(cli):
    limiter._requests.clear()
    return cli.get('/matchmaking/ranked/status')


def backdate(name, seconds):
    with get_db() as conn:
        conn.execute(
            "UPDATE ranked_queue SET queued_at = datetime('now', ?), "
            "heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?",
            ('-%d seconds' % seconds, name))
        conn.execute(
            "INSERT INTO user_presence (username, last_seen_at) "
            "VALUES (?, CURRENT_TIMESTAMP) ON CONFLICT(username) "
            "DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP", (name,))


def queue_row(name):
    with get_db() as conn:
        return conn.execute(
            "SELECT status, time_control, game_id, queued_at, "
            "allow_other_time_control FROM ranked_queue "
            "WHERE CAST(username AS TEXT) = ?", (name,)).fetchone()


def active_games():
    with get_db() as conn:
        return conn.execute(
            "SELECT id, white_user, black_user, time_initial, "
            "time_increment FROM games WHERE CAST(status AS TEXT) = 'active' "
            "AND (CAST(white_user AS TEXT) IN (?, ?, ?, ?) OR "
            "CAST(black_user AS TEXT) IN (?, ?, ?, ?))",
            NAMES + NAMES).fetchall()


check(re.fullmatch(r'0\.9\.0-beta\.\d+', APP_VERSION) is not None,
      'APP_VERSION no formato beta.N (%s)' % APP_VERSION)

# --- 1) sem consentimento de ninguem: outro ritmo nunca pareia ---
reset()
r = join(alice, '180,2')
check(r.get_json().get('status') == 'queued'
      and r.get_json().get('allow_other_time_control') is False,
      'join sem o campo nao consente (cliente antigo)')
join(bob, '300,0')
backdate(alice_name, 120)
backdate(bob_name, 120)
check(poll(alice).get_json().get('status') == 'waiting',
      'sem consentimento, 120 s de espera nao pareia outro ritmo (alice)')
check(poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'sem consentimento, 120 s de espera nao pareia outro ritmo (bob)')
check(poll(alice).get_json().get('allow_other_time_control') is False,
      'status expoe o consentimento vigente da propria vaga')

# --- 2) consentimento de um lado so nao basta ---
reset()
r = join(alice, '180,2', allow=True)
check(r.get_json().get('allow_other_time_control') is True
      and queue_row(alice_name)['allow_other_time_control'] == 1,
      'join com true grava o consentimento')
join(bob, '300,0')
backdate(alice_name, 120)
backdate(bob_name, 120)
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'consentimento unilateral nao arrasta quem nao consentiu')

# --- 3) 1 e "true" nao sao consentimento (fail-closed) ---
reset()
r1 = join(carol, '180,2', allow=1)
r2 = join(dave, '300,0', allow='true')
backdate(carol_name, 120)
backdate(dave_name, 120)
check(r1.get_json().get('allow_other_time_control') is False
      and r2.get_json().get('allow_other_time_control') is False
      and queue_row(carol_name)['allow_other_time_control'] == 0
      and queue_row(dave_name)['allow_other_time_control'] == 0,
      'allow=1 e allow="true" nao consentem')
check(poll(carol).get_json().get('status') == 'waiting'
      and not active_games(),
      'valores nao-booleanos nao pareiam outro ritmo')

# --- 4) dois consentem, mas os dois precisam esperar 10 s;
#        vale o ritmo de quem espera ha mais tempo ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(alice_name, 60)  # bob acabou de entrar
check(poll(alice).get_json().get('status') == 'waiting'
      and not active_games(),
      'consentido mas adversario sem 10 s de espera nao pareia')
backdate(bob_name, 30)  # agora os dois esperam; alice ha mais tempo
data = poll(alice).get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and games[0]['time_initial'] == 180
      and games[0]['time_increment'] == 2,
      'dois consentindo e esperando: pareia no ritmo de quem espera mais')
check(poll(bob).get_json().get('game_id') == data.get('game_id'),
      'adversario recebe a mesma partida no poll')
check(poll(alice).get_json().get('game_id') == data.get('game_id')
      and len(active_games()) == 1,
      'poll repetido nao cria segunda partida')

# --- 5) adversario esperando ha mais tempo: vale o ritmo dele ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(alice_name, 30)
backdate(bob_name, 60)
data = poll(alice).get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and games[0]['time_initial'] == 300
      and games[0]['time_increment'] == 0,
      'cruzado consentido vale o ritmo de quem ja esperava mais')

# --- 6) ritmo exato sem consentimento segue pareando (legitimo) ---
reset()
join(alice, '180,2')
data = join(bob, '180,2').get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and games[0]['time_initial'] == 180
      and games[0]['time_increment'] == 2,
      'ritmo exato pareia na hora, sem consentimento cruzado')

# --- 7) exato tem preferencia sobre cruzado consentido no poll ---
reset()
join(bob, '300,0', allow=True)       # cruzado consentido esperando
join(alice, '180,2', allow=True)
# carol entra direto na vaga (join dela parearia no ato com alice);
# a vaga manual prova a ORDEM do poll: exato antes do cruzado.
with get_db() as conn:
    conn.execute(
        "INSERT INTO ranked_queue (username, rating, min_rating, "
        "max_rating, time_control, status, queued_at, heartbeat_at, "
        "allow_other_time_control) VALUES (?, 1000, 0, 2147483647, "
        "'180,2', 'waiting', datetime('now', '-60 seconds'), "
        "CURRENT_TIMESTAMP, 0)", (carol_name,))
    conn.execute(
        "INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, CURRENT_TIMESTAMP) ON CONFLICT(username) "
        "DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP", (carol_name,))
backdate(alice_name, 60)
backdate(bob_name, 90)  # cruzado esperando ha mais tempo que o exato
data = poll(alice).get_json()
games = active_games()
pair = {games[0]['white_user'], games[0]['black_user']} if games else set()
check(data.get('status') == 'matched' and len(games) == 1
      and pair == {alice_name, carol_name}
      and games[0]['time_initial'] == 180,
      'poll prefere ritmo exato ao cruzado consentido mais antigo')
check(queue_row(bob_name)['status'] == 'waiting',
      'cruzado consentido continua esperando apos o exato parear')

# --- 8) ligar/desligar consentimento no re-join preserva a espera ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(alice_name, 60)
backdate(bob_name, 60)
queued_at_before = queue_row(alice_name)['queued_at']
r = join(alice, '180,2', allow=False)  # revoga, mesmo ritmo/faixa
row = queue_row(alice_name)
check(r.get_json().get('status') == 'queued'
      and row['allow_other_time_control'] == 0
      and row['queued_at'] == queued_at_before,
      'revogar no re-join nao zera o tempo de espera')
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'apos revogar, outro ritmo nao pareia mais')
r = join(alice, '180,2', allow=True)  # religa
check(queue_row(alice_name)['allow_other_time_control'] == 1
      and queue_row(alice_name)['queued_at'] == queued_at_before,
      'religar no re-join tambem preserva a espera')
check(poll(alice).get_json().get('status') == 'matched'
      and len(active_games()) == 1,
      'religado o consentimento dos dois, o cruzado pareia')

# --- 9) consentimento corrompido no banco nao conta (BLOB '1') ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET allow_other_time_control = x'31' "
        "WHERE username = ?", (alice_name,))
backdate(alice_name, 60)
backdate(bob_name, 60)
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      "consentimento em BLOB x'31' nao vira consentimento")

# --- 10) queued_at corrompido: sem prova de espera, sem cruzado ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(bob_name, 60)
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET queued_at = 'lixo', "
        "heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?",
        (alice_name,))
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'queued_at corrompido nao prova espera p/ o cruzado')

# --- 10b) flag=2 e queued_at futuro tambem nao consentem/provam ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET allow_other_time_control = 2 "
        "WHERE username = ?", (alice_name,))
backdate(alice_name, 60)
backdate(bob_name, 60)
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'consentimento gravado = 2 nao conta (so o inteiro 1)')
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET allow_other_time_control = 1, "
        "queued_at = datetime('now', '+3600 seconds'), "
        "heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?",
        (alice_name,))
check(poll(alice).get_json().get('status') == 'waiting'
      and poll(bob).get_json().get('status') == 'waiting'
      and not active_games(),
      'queued_at futuro nao prova espera p/ o cruzado')

# --- 11) ritmo legado com zeros casa com a forma canonica ---
reset()
join(alice, '60,0')
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET time_control = '060,00' "
        "WHERE username = ?", (alice_name,))
data = join(bob, '60,0').get_json()
games = active_games()
check(data.get('status') == 'matched' and len(games) == 1
      and games[0]['time_initial'] == 60,
      "vaga legada '060,00' pareia com '60,0' sem consentimento cruzado")

# --- 12) corrida: revogar entre a busca e a reivindicacao desfaz ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(alice_name, 60)
backdate(bob_name, 60)
real_lock = game_module.lock_user_games_pair


def revoke_during_claim(conn, first, second):
    # Janela real da corrida: candidato ja escolhido, claim ainda nao.
    conn.execute(
        "UPDATE ranked_queue SET allow_other_time_control = 0 "
        "WHERE CAST(username AS TEXT) = ?", (bob_name,))
    return real_lock(conn, first, second)


game_module.lock_user_games_pair = revoke_during_claim
try:
    data = poll(alice).get_json()
finally:
    game_module.lock_user_games_pair = real_lock
check(data.get('status') == 'waiting' and not active_games()
      and queue_row(alice_name)['status'] == 'waiting'
      and queue_row(bob_name)['status'] == 'waiting',
      'revogacao no meio da reivindicacao desfaz sem partida')
with get_db() as conn:
    conn.execute(
        "UPDATE ranked_queue SET allow_other_time_control = 1 "
        "WHERE username = ?", (bob_name,))
check(poll(alice).get_json().get('status') == 'matched'
      and len(active_games()) == 1,
      'consentimento restaurado pareia uma unica vez depois')

# --- 13) anonimo nao entra nem consulta; terceiro nao vaza nada ---
reset()
join(alice, '180,2', allow=True)
join(bob, '300,0', allow=True)
backdate(alice_name, 60)
backdate(bob_name, 60)
anon = app.test_client()
anon.environ_base['REMOTE_ADDR'] = '10.164.9.9'
limiter._requests.clear()
check(anon.get('/matchmaking/ranked/status').status_code == 401,
      'anonimo nao consulta a fila')
limiter._requests.clear()
check(anon.post('/matchmaking/ranked/join',
                json={'time_control': '180,2',
                      'allow_other_time_control': True}).status_code == 401,
      'anonimo nao entra na fila')
data = poll(carol).get_json()  # logada, fora da fila
check(data.get('status') == 'idle' and 'game_id' not in data
      and not active_games(),
      'terceiro fora da fila ve idle e nao pareia os outros')

reset()
print()
sys.exit(1 if errors else 0)
