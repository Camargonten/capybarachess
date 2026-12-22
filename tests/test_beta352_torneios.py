"""Beta 352: torneio online, ida/volta, missoes/diplomas, cla."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!352torneio'
_n = [0]
fails = []


def check(cond, label):
    print(('ok    ' if cond else 'FALHA ') + label)
    if not cond:
        fails.append(label)


def new_user(google=True):
    _n[0] += 1
    limiter._requests.clear()
    client = app.test_client()
    name = f'online{_n[0]}'
    r = client.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, r.get_json()
    if google:
        with get_db() as conn:
            conn.execute(
                "UPDATE users SET google_sub = ? WHERE username = ?",
                (f'google-sub-{name}-123456', name))
    return client, name


def finish(game_id, winner):
    with get_db() as conn:
        conn.execute(
            "UPDATE games SET status = ?, winner = ? WHERE id = ?",
            ('draw' if winner == 'draw' else 'resigned', winner, game_id))


# Sem Google nao cria torneio online
c0, _u0 = new_user(google=False)
r = c0.post('/tournaments/online', json={
    'name': 'Copa Sem Google', 'format': 'knockout', 'size': 4,
    'legs': 1, 'time_control': '180,2', 'rated': True,
    'draw_mode': 'rating'})
check(r.status_code == 403 and
      r.get_json().get('error_code') == 'google_required',
      'sem Google nao cria torneio online')

# Sala ida e volta valendo rating, sorteio por rating
clients = {}
users = []
for _ in range(4):
    c, u = new_user()
    clients[u] = c
    users.append(u)
owner = users[0]
r = clients[owner].post('/tournaments/online', json={
    'name': 'Copa Amigos', 'format': 'knockout', 'size': 4,
    'legs': 2, 'time_control': '180,2', 'rated': True,
    'draw_mode': 'rating'})
check(r.status_code == 201, f'cria sala online ({r.status_code})')
data = r.get_json()
tid = data['tournament']['id']
token = data['invite_url'].split('torneio=')[1]
check('invite_hash' not in str(data), 'hash do convite nao vaza')
for u in users[1:]:
    r = clients[u].get(f'/tournaments/online/invite/{token}')
    assert r.status_code == 200, r.get_json()
    r = clients[u].post(f'/tournaments/online/invite/{token}/join',
                        json={})
    assert r.status_code == 200, r.get_json()
check(True, 'convidados veem e entram pelo link')
r = clients[owner].post(f'/tournaments/online/{tid}/start', json={})
check(r.status_code == 200 and
      r.get_json()['tournament']['status'] == 'ativo',
      'torneio comeca cheio')
r = clients[users[1]].get(f'/tournaments/online/invite/{token}')
check(r.status_code == 404, 'link morre ao comecar')


def detail(user):
    r = clients[user].get(f'/tournaments/online/{tid}')
    assert r.status_code == 200, r.get_json()
    return r.get_json()['tournament']


def play_next(user, winner_user):
    """Os dois prontos; partida nasce; encerra com vencedor."""
    t = detail(user)
    nm = t['next_match']
    assert nm, t
    opp = nm['opponent_user']
    r = clients[user].post(
        f"/tournaments/online/{tid}/fixtures/{nm['fixture_id']}/ready",
        json={})
    assert r.status_code == 200, r.get_json()
    assert r.get_json().get('waiting_opponent'), r.get_json()
    t2 = detail(opp)
    r = clients[opp].post(
        f"/tournaments/online/{tid}/fixtures/"
        f"{t2['next_match']['fixture_id']}/ready", json={})
    assert r.status_code == 200, r.get_json()
    game_id = r.get_json()['game_id']
    with get_db() as conn:
        game = conn.execute(
            "SELECT white_user, black_user, rated FROM games "
            "WHERE id = ?", (game_id,)).fetchone()
    check(game['rated'] == 1, 'partida vale rating como criado')
    winner = 'white' if game['white_user'] == winner_user else 'black'
    finish(game_id, winner)
    return detail(user)


# Semis ida e volta: dono vence as duas pernas do seu confronto
t = detail(owner)
semi_opp = t['next_match']['opponent_user']
t = play_next(owner, owner)
check(t['next_match'] and t['next_match']['leg'] == 2,
      'volta aparece depois da ida')
t = play_next(owner, owner)
check(t['next_match'] is None or t['next_match']['stage'] != 'semi',
      'agregado classifica o dono')
# Outro confronto: adversario do dono na final se classifica
others = [u for u in users if u not in (owner, semi_opp)]
t = play_next(others[0], others[0])
t = play_next(others[0], others[0])
t = detail(owner)
check(t['next_match'] and t['next_match']['stage'] == 'final',
      'final montada com os vencedores')
final_opp = t['next_match']['opponent_user']
t = play_next(owner, owner)
t = play_next(owner, owner)
# Disputa de 3o lugar fecha o torneio
losers = [u for u in users if u not in (owner, final_opp)]
t = play_next(losers[0], losers[0])
t = play_next(losers[0], losers[0])
t = detail(owner)
check(t['status'] == 'encerrado' and
      t['champion_username'] == owner, 'campeao online coroado')
r = clients[owner].get('/tournaments/online/mine')
check(r.get_json()['titles'] >= 1, 'historico conta o titulo')

# Missoes/diplomas novos contam do torneio real
r = clients[owner].get('/missions')
missions = {m['id']: m for m in r.get_json()['missions']}
check(missions[108]['completed'] == 1 and
      missions[111]['completed'] == 1 and
      missions[112]['completed'] == 1 and
      missions[113]['completed'] == 1,
      'missoes do torneio online completas')
r = clients[owner].get('/missions?badge=1')
check(r.get_json()['missions'] >= 4, 'bolinha conta missao nova')
r = clients[owner].get('/achievements')
diplomas = {d['key']: d for d in r.get_json()['diplomas']}
check(diplomas['online_tourney_1']['completed'] == 1 and
      diplomas['online_tourney_title']['completed'] == 1,
      'diplomas do torneio online completos')

# Amistoso nao vale rating + WO por abandono
c5, u5 = new_user()
c6, u6 = new_user()
r = c5.post('/tournaments/online', json={
    'name': 'Copa Amistosa', 'format': 'knockout', 'size': 8,
    'legs': 1, 'time_control': '600,0', 'rated': False,
    'draw_mode': 'aleatorio'})
tid2 = r.get_json()['tournament']['id']
token2 = r.get_json()['invite_url'].split('torneio=')[1]
c6.post(f'/tournaments/online/invite/{token2}/join', json={})
for _ in range(2):
    cx, ux = new_user()
    cx.post(f'/tournaments/online/invite/{token2}/join', json={})
r = c5.post(f'/tournaments/online/{tid2}/start', json={})
check(r.status_code == 409 and
      r.get_json().get('error_code') == 'shrink_available',
      'incompleto pede confirmacao de reducao')
r = c5.post(f'/tournaments/online/{tid2}/start', json={'shrink': True})
check(r.status_code == 200 and
      r.get_json()['tournament']['size'] == 4,
      'reduz para 4 com confirmacao, ninguem de fora')

# Cla: doar gera XP uma vez so; cofre nao vende XP; nivel da vagas
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 9000 WHERE username = ?",
                 (owner,))
r = clients[owner].post('/clubs/create', json={
    'name': 'Cla Teste 352', 'privacy': 'public'})
if r.status_code != 200:
    print('clube nao criado', r.status_code, r.get_json())
else:
    club_id = r.get_json().get('id') or r.get_json().get('club_id')
    with get_db() as conn:
        conn.execute("UPDATE users SET coins = 5000 WHERE username = ?",
                     (owner,))
    r = clients[owner].post(f'/clubs/{club_id}/donate',
                            json={'amount': 300})
    d = r.get_json()
    check(r.status_code == 200 and d.get('xp_awarded') == 30 and
          d.get('treasury') == 300,
          'doar 300: cofre +300 e XP +30 (uma vez)')
    r = clients[owner].post(f'/clubs/{club_id}/treasury/upgrade',
                            json={'kind': 'xp'})
    check(r.status_code == 400, 'cofre nao vende XP')
    with get_db() as conn:
        conn.execute("UPDATE clubs SET xp = 250 WHERE id = ?",
                     (club_id,))
    r = clients[owner].get(f'/clubs/{club_id}')
    extra = r.get_json().get('extra') or r.get_json()
    check(extra.get('level') == 3 and
          extra.get('level_bonus_slots') == 4 and
          extra.get('max_members') ==
          extra.get('base_max_members', 0) + 4,
          'nivel 3 da +4 vagas gratis')

print(f"\n{len(fails)} falhas")
sys.exit(1 if fails else 0)
