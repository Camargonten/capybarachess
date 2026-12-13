"""Beta 72: correções de backend social/clubes.

Cobre por HTTP, com banco descartável: rendição sem troféu/XP e cooldown,
histórico mínimo e expulso sem pontuar, XP de enquete 1x/dia e de entrada
1x, pedido recusado refeito, guerra pendente expirada, private_password
sem senha, settings com max_members 510, clube apagado sem guerra órfã,
silenciado no chat da guerra, colíder sem gastar cofre/render/mudar
privacidade, CSV escapado, options inválidas, rating NULL, redação para
não-membro, meta semanal só PvP e miudezas de validação.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta72.db python3 tests/test_beta72_social.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Senha72!x'
HISTORY12 = json.dumps([{'uci': 'e2e4', 'san': 'e4'}] * 12)


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def make_user(name):
    limiter._requests.clear()
    client = app.test_client()
    assert client.post('/register', json={'username': name, 'password': PASSWORD}).status_code == 200, name
    return client


def extra(client, club_id):
    limiter._requests.clear()
    return client.get(f'/clubs/{club_id}').get_json()['extra']


ana = make_user('ana72')      # líder do clube A
bia = make_user('bia72')      # vice
caio = make_user('caio72')    # colíder
duda = make_user('duda72')    # membro
enzo = make_user('enzo72')    # líder do clube B
fabi = make_user('fabi72')    # membro do clube B
gabi = make_user('gabi72')    # líder do clube C (aprovação)
heitor = make_user('heitor72')
ivan = make_user('ivan72')
jose = make_user('jose72')
karen = make_user('karen72')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 9000, rating = 900")

limiter._requests.clear()
club_a = ana.post('/clubs/create', json={'name': 'Clube Alfa 72'}).get_json()['club_id']
club_b = enzo.post('/clubs/create', json={'name': 'Clube Beta 72'}).get_json()['club_id']
for client in (bia, caio, duda):
    assert client.post('/clubs/join', json={'club_id': club_a}).status_code == 200
assert fabi.post('/clubs/join', json={'club_id': club_b}).status_code == 200
limiter._requests.clear()
ana.post(f'/clubs/{club_a}/members/role', json={'username': 'bia72', 'role': 'vice'})
ana.post(f'/clubs/{club_a}/members/role', json={'username': 'caio72', 'role': 'coleader'})

check(len(extra(ana, club_a)['invite_code'] or '') >= 10,
      'código de convite novo tem 10+ hex')

# --- XP de enquete 1x/dia + options inválidas ----------------------------
limiter._requests.clear()
xp_before = extra(ana, club_a)['xp']
check(caio.post(f'/clubs/{club_a}/polls',
                json={'question': 'Treino?', 'options': ['Sim', 'Não']}).status_code == 200,
      'colíder cria enquete')
check(caio.post(f'/clubs/{club_a}/polls',
                json={'question': 'Outra?', 'options': ['A', 'B']}).status_code == 200,
      'segunda enquete no dia é criada')
check(extra(ana, club_a)['xp'] == xp_before + 5,
      'XP de enquete só na primeira criação do dia')
for bad in ('SimNão', [1, 2], ['só uma'], ['a'] * 11, ['a', '  '], {'a': 1}):
    limiter._requests.clear()
    check(caio.post(f'/clubs/{club_a}/polls',
                    json={'question': 'X?', 'options': bad}).status_code == 400,
          f'options inválidas {bad!r} recebem 400')

# --- Settings: max 510, private_password sem senha, colíder --------------
limiter._requests.clear()
# Beta 97: aumentar vagas nas settings não é mais grátis (upgrade do cofre).
check(ana.post(f'/clubs/{club_a}/settings',
               json={'max_members': 510}).status_code == 400,
      'settings com max_members acima do teto comprado é 400')
check(ana.post(f'/clubs/{club_a}/settings',
               json={'privacy': 'private_password'}).status_code == 400,
      'private_password sem senha recebe 400')
check(caio.post(f'/clubs/{club_a}/settings',
                json={'privacy': 'private_approval'}).status_code == 403,
      'colíder não muda privacidade')
check(caio.post(f'/clubs/{club_a}/settings',
                json={'announcement': 'Treino sábado', 'privacy': 'public'}).status_code == 200,
      'colíder edita anúncio reenviando a privacidade atual')
check(ana.post(f'/clubs/{club_a}/settings',
               json={'recruiting_open': 1}).status_code == 400,
      'recruiting_open não-bool recebe 400')
check(ana.post(f'/clubs/{club_a}/pin',
               json={'message_id': 'abc'}).status_code == 400,
      'pin com message_id inválido recebe 400')
check(ana.post(f'/clubs/{club_a}/events',
               json={'title': 'Passado', 'starts_at': '2000-01-01 10:00'}).status_code == 400,
      'evento no passado recebe 400')

# --- Colíder não gasta o cofre -------------------------------------------
limiter._requests.clear()
assert ana.post(f'/clubs/{club_a}/donate', json={'amount': 600}).status_code == 200
check(caio.post(f'/clubs/{club_a}/treasury/upgrade',
                json={'kind': 'slots'}).status_code == 403,
      'colíder não gasta o cofre')
check(ana.post(f'/clubs/{club_a}/treasury/upgrade',
               json={'kind': 'slots'}).status_code == 200,
      'líder gasta o cofre')

# --- Pedido recusado pode ser refeito -------------------------------------
limiter._requests.clear()
club_c = gabi.post('/clubs/create', json={
    'name': 'Clube Gama 72', 'privacy': 'private_approval'}).get_json()['club_id']
assert duda.post('/clubs/join', json={'club_id': club_c}).get_json().get('pending_approval')
assert gabi.post(f'/clubs/{club_c}/join_requests/respond',
                 json={'username': 'duda72', 'accept': False}).status_code == 200
limiter._requests.clear()
# Beta 121: recusa tem cooldown de 24h (anti-spam a lideranca).
again = duda.post('/clubs/join', json={'club_id': club_c})
check(again.status_code == 429, 'pedido recusado tem cooldown de 24h')
with get_db() as conn:
    conn.execute("UPDATE club_join_requests SET created_at = datetime('now', '-25 hours') "
                 "WHERE club_id = ? AND username = 'duda72'", (club_c,))
limiter._requests.clear()
again = duda.post('/clubs/join', json={'club_id': club_c})
check(again.status_code == 200 and again.get_json().get('pending_approval'),
      'pedido recusado pode ser refeito apos o cooldown')
requests = gabi.get(f'/clubs/{club_c}').get_json()['join_requests']
check(any(r['username'] == 'duda72' for r in requests),
      'pedido refeito volta a aparecer como pendente')
check(heitor.post(f'/clubs/{club_c}/follow', json={'follow': True}).status_code == 403,
      'seguir clube privado é recusado')

# --- Guerra: rendição instantânea sem troféu/XP + cooldown ----------------
limiter._requests.clear()
xp_a = extra(ana, club_a)['xp']
war = ana.post(f'/clubs/{club_a}/wars',
               json={'opponent_club_id': club_b, 'duration_hours': 24}).get_json()
war_id = war['war_id']
assert enzo.post(f'/clubs/{club_b}/wars/{war_id}/respond',
                 json={'accept': True}).status_code == 200
limiter._requests.clear()
check(enzo.post(f'/clubs/{club_b}/wars/{war_id}/surrender', json={}).status_code == 200,
      'rendição instantânea encerra a guerra')
after = extra(ana, club_a)
check(after['current_war'] is None and after['trophies'] == 0 and after['xp'] == xp_a,
      'rendição sem partidas pontuadas não dá troféu nem XP')
limiter._requests.clear()
check(ana.post(f'/clubs/{club_a}/wars',
               json={'opponent_club_id': club_b, 'duration_hours': 24}).status_code == 409,
      'cooldown de 1h entre o mesmo par de clubes')

# --- Guerra pendente expirada não é aceita --------------------------------
limiter._requests.clear()
club_d = heitor.post('/clubs/create', json={'name': 'Clube Delta 72'}).get_json()['club_id']
club_e = ivan.post('/clubs/create', json={'name': 'Clube Eco 72'}).get_json()['club_id']
war_de = heitor.post(f'/clubs/{club_d}/wars',
                     json={'opponent_club_id': club_e, 'duration_hours': 24}).get_json()['war_id']
with get_db() as conn:
    conn.execute("UPDATE club_wars SET created_at = datetime('now', '-49 hours') WHERE id = ?",
                 (war_de,))
limiter._requests.clear()
check(ivan.post(f'/clubs/{club_e}/wars/{war_de}/respond',
                json={'accept': True}).status_code == 404,
      'guerra pendente com mais de 48h não é aceita')
with get_db() as conn:
    status = conn.execute("SELECT status FROM club_wars WHERE id = ?", (war_de,)).fetchone()['status']
check(status == 'expired', 'guerra pendente vencida expira no responder')

# --- Guerra de verdade: expulso não pontua, silêncio, colíder não rende ---
with get_db() as conn:  # pula o cooldown para o restante do teste
    conn.execute("UPDATE club_wars SET finished_at = datetime('now', '-2 hours') "
                 "WHERE club_a = ? AND club_b = ?", (club_a, club_b))
limiter._requests.clear()
war2 = ana.post(f'/clubs/{club_a}/wars',
                json={'opponent_club_id': club_b, 'duration_hours': 24}).get_json()['war_id']
assert enzo.post(f'/clubs/{club_b}/wars/{war2}/respond',
                 json={'accept': True}).status_code == 200
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('war72expulso', 'duda72', 'fabi72', 'duda72', 'pvp', 'checkmate', 'white', ?, CURRENT_TIMESTAMP)",
        (HISTORY12,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('war72curta', 'bia72', 'fabi72', 'bia72', 'pvp', 'checkmate', 'white', '[]', CURRENT_TIMESTAMP)")
limiter._requests.clear()
assert ana.post(f'/clubs/{club_a}/members/kick',
                json={'username': 'duda72', 'ban': False}).status_code == 200
war_detail = extra(ana, club_a)['current_war']
check(war_detail['games'] == 0 and war_detail['score'] == 0,
      'expulso não pontua e partida sem histórico mínimo não conta')
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('war72game1', 'bia72', 'fabi72', 'bia72', 'pvp', 'checkmate', 'white', ?, CURRENT_TIMESTAMP)",
        (HISTORY12,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('war72game2', 'caio72', 'enzo72', 'caio72', 'pvp', 'draw_agreed', 'draw', ?, CURRENT_TIMESTAMP)",
        (HISTORY12,))
war_detail = extra(ana, club_a)['current_war']
check(war_detail['games'] == 2 and war_detail['score'] == 1.5,
      'duas partidas com histórico pontuam (1.5 x 0.5)')
limiter._requests.clear()
assert ana.post(f'/clubs/{club_a}/members/mute',
                json={'username': 'bia72', 'hours': 24}).status_code == 200
check(bia.post(f'/clubs/{club_a}/wars/{war2}/message',
               json={'content': 'oi'}).status_code == 403,
      'silenciado não fala no chat da guerra')
check(caio.post(f'/clubs/{club_a}/wars/{war2}/surrender', json={}).status_code == 403,
      'colíder não rende a guerra')
limiter._requests.clear()
ana.post(f'/clubs/{club_a}/members/mute', json={'username': 'bia72', 'hours': 0})
check(enzo.post(f'/clubs/{club_b}/wars/{war2}/surrender', json={}).status_code == 200,
      'líder rende após partidas pontuadas')
check(extra(ana, club_a)['trophies'] == 1,
      'guerra com 2+ partidas pontuadas paga troféu')

# --- Não-membro não vê interno do clube público ---------------------------
limiter._requests.clear()
public = heitor.get(f'/clubs/{club_a}').get_json()['extra']
check(public['treasury'] == 0 and public['feed'] == []
      and public['live_games'] == [] and public['recent_games'] == [],
      'não-membro não vê cofre/feed/ids de partidas')
check(all('last_seen_at' not in m and m['donated'] == 0 and m['checkins'] == 0
          for m in public['members_stats']),
      'não-membro não vê last_seen/doações/check-ins')
check(all(w['messages'] == [] for w in public['war_history']),
      'não-membro não vê mensagens da guerra')

# --- CSV escapado ----------------------------------------------------------
limiter._requests.clear()
ana.post(f'/clubs/{club_a}/members/profile',
         json={'username': 'bia72', 'nickname': '=2+5'})
ana.post(f'/clubs/{club_a}/members/profile',
         json={'username': 'caio72', 'nickname': 'a,b'})
export = ana.get(f'/clubs/{club_a}/export.csv').get_data(as_text=True)
check("'=2+5" in export, 'CSV prefixa célula de fórmula com apóstrofo')
check('"a,b"' in export, 'CSV usa quoting para vírgula')

# --- XP de entrada 1x + rating NULL no detalhe -----------------------------
limiter._requests.clear()
xp_a = extra(ana, club_a)['xp']
with get_db() as conn:
    conn.execute("UPDATE users SET rating = NULL WHERE username = 'duda72'")
check(duda.post('/clubs/join', json={'club_id': club_a}).status_code == 200,
      'expulso sem ban volta ao clube')
check(extra(ana, club_a)['xp'] == xp_a, 'XP de entrada só uma vez por usuário/clube')
detail = ana.get(f'/clubs/{club_a}')
check(detail.status_code == 200, 'detalhe com rating NULL responde 200')
ratings = {m['username']: m['rating'] for m in detail.get_json()['members']}
check(ratings.get('duda72') == 400, 'rating NULL vira 400 no detalhe')

# --- Meta semanal: bot não conta, PvP conta --------------------------------
limiter._requests.clear()
club_g = karen.post('/clubs/create', json={'name': 'Clube Golf 72'}).get_json()['club_id']
karen.post(f'/clubs/{club_g}/settings', json={'weekly_goal': 1})
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('goal72bot', 'karen72', 'bot', 'karen72', 'bot', 'checkmate', 'white', ?, CURRENT_TIMESTAMP)",
        (HISTORY12,))
limiter._requests.clear()
check(karen.post(f'/clubs/{club_g}/goal/claim', json={}).status_code == 400,
      'meta semanal não conta partida contra bot')
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, history, updated_at) "
        "VALUES ('goal72pvp', 'karen72', 'gabi72', 'karen72', 'pvp', 'checkmate', 'white', ?, CURRENT_TIMESTAMP)",
        (HISTORY12,))
check(karen.post(f'/clubs/{club_g}/goal/claim', json={}).status_code == 200,
      'meta semanal conta PvP da semana corrente')

# --- Convite expirado -------------------------------------------------------
limiter._requests.clear()
invite = ana.post(f'/clubs/{club_a}/invite', json={'username': 'heitor72'}).get_json()
with get_db() as conn:
    conn.execute("UPDATE club_invites SET created_at = datetime('now', '-31 days') WHERE id = ?",
                 (invite['invite_id'],))
check(heitor.get('/clubs/invites/me').get_json()['invites'] == [],
      'convite com mais de 30 dias some da lista')
check(heitor.post(f"/clubs/invites/{invite['invite_id']}/respond",
                  json={'accept': True}).status_code == 410,
      'convite expirado não é aceitável')

# --- Clube apagado não deixa guerra aceitável ------------------------------
limiter._requests.clear()
club_f = jose.post('/clubs/create', json={'name': 'Clube Fox 72'}).get_json()['club_id']
war_f = jose.post(f'/clubs/{club_f}/wars',
                  json={'opponent_club_id': club_b, 'duration_hours': 24}).get_json()['war_id']
check(jose.post(f'/clubs/{club_f}/leave', json={}).status_code == 200,
      'líder sozinho sai e apaga o clube')
with get_db() as conn:
    orphans = conn.execute(
        "SELECT COUNT(*) AS n FROM club_wars WHERE club_a = ? OR club_b = ?",
        (club_f, club_f)).fetchone()['n']
check(orphans == 0, 'clube apagado não deixa guerra órfã')
limiter._requests.clear()
check(enzo.post(f'/clubs/{club_b}/wars/{war_f}/respond',
                json={'accept': True}).status_code == 404,
      'guerra de clube apagado não é aceitável')

# --- Validação/500 ----------------------------------------------------------
limiter._requests.clear()
check(ana.get('/clubs/99999999999999999999').status_code == 404,
      'id de clube gigante responde 404, não 500')
check(ana.get('/users/search?query=%23' + '9' * 50).status_code == 200,
      'busca # com dígitos demais não quebra')
check(ana.get('/clubs/list?q=%25').status_code == 200,
      'busca de clubes com % literal não quebra')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Beta 72 social: todas as verificações passaram.')
