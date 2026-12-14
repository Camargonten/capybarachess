"""Beta 71: upgrade de clubes (cargos, guerras e utilidades).

Cobre por HTTP, com banco descartável:
- cargos líder/vice/colíder/membro e permissões no servidor;
- guerra: declarar, aceitar (elenco congelado), pontuar partida encerrada
  uma única vez, MVP, chat, render com troféu/XP e histórico;
- utilidades: configurações, código de convite, ban, seguir, convite,
  cofre/doação/upgrade, check-in, meta, enquete, evento, torneio,
  mensagem fixada/curtida/apagada, ranking de clubes e exportação CSV.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta71.db python3 tests/test_beta71_clubs.py
"""
import os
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
PASSWORD = 'Senha71!x'


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def make_user(name):
    limiter._requests.clear()
    client = app.test_client()
    assert client.post('/register', json={'username': name, 'password': PASSWORD}).status_code == 200, name
    return client


ana = make_user('ana71')      # líder do clube A
bia = make_user('bia71')      # vira vice
caio = make_user('caio71')    # vira colíder
duda = make_user('duda71')    # membro comum
enzo = make_user('enzo71')    # líder do clube B
fabi = make_user('fabi71')    # membro do clube B
gabi = make_user('gabi71')    # fora dos clubes
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000, rating = 900")
    conn.execute("UPDATE users SET google_sub = 'g71a' WHERE username = 'ana71'")
    conn.execute("UPDATE users SET google_sub = 'g71b' WHERE username = 'enzo71'")

limiter._requests.clear()
club_a = ana.post('/clubs/create', json={'name': 'Clube Alfa 71', 'badge_id': 2}).get_json()['club_id']
club_b = enzo.post('/clubs/create', json={'name': 'Clube Beta 71', 'badge_id': 3}).get_json()['club_id']
for client in (bia, caio, duda):
    assert client.post('/clubs/join', json={'club_id': club_a}).status_code == 200
assert fabi.post('/clubs/join', json={'club_id': club_b}).status_code == 200

# --- Cargos e permissões -------------------------------------------------
limiter._requests.clear()
check(duda.post(f'/clubs/{club_a}/members/role',
                json={'username': 'caio71', 'role': 'coleader'}).status_code == 403,
      'membro comum não promove ninguém')
check(ana.post(f'/clubs/{club_a}/members/role',
               json={'username': 'bia71', 'role': 'vice'}).status_code == 200,
      'líder promove vice-líder')
check(bia.post(f'/clubs/{club_a}/members/role',
               json={'username': 'caio71', 'role': 'coleader'}).status_code == 200,
      'vice promove colíder')
check(bia.post(f'/clubs/{club_a}/members/role',
               json={'username': 'duda71', 'role': 'vice'}).status_code == 403,
      'vice não cria outro vice')
check(caio.post(f'/clubs/{club_a}/settings',
                json={'announcement': 'Treino sábado', 'tag': 'ALFA',
                      'slogan': 'Capivaras unidas', 'weekly_goal': 1}).status_code == 200,
      'colíder edita o clube')
check(duda.post(f'/clubs/{club_a}/settings',
                json={'announcement': 'oi'}).status_code == 403,
      'membro comum não edita o clube')
detail = ana.get(f'/clubs/{club_a}').get_json()
extra = detail['extra']
check(extra['my_role'] == 'leader' and extra['announcement'] == 'Treino sábado'
      and extra['tag'] == 'ALFA', 'detalhe traz cargo, anúncio e sigla')
roles = {m['username']: m['role'] for m in detail['members']}
check(roles == {'ana71': 'leader', 'bia71': 'vice', 'caio71': 'coleader', 'duda71': 'member'},
      f'cargos dos quatro membros (veio {roles})')
check(extra['invite_code'], 'liderança vê o código de convite')
check(duda.get(f'/clubs/{club_a}').get_json()['extra']['invite_code'] is None,
      'membro comum não vê o código de convite')

# Pedido de entrada aprovado por colíder (clube com aprovação).
limiter._requests.clear()
club_c = gabi.post('/clubs/create', json={
    'name': 'Clube Gama 71', 'privacy': 'private_approval'}).get_json()['club_id']
assert duda.post('/clubs/join', json={'club_id': club_c}).get_json().get('pending_approval')
check(gabi.post(f'/clubs/{club_c}/members/role',
                json={'username': 'duda71', 'role': 'member'}).status_code in (200, 404),
      'rota de cargo responde sem quebrar')
approved = gabi.post(f'/clubs/{club_c}/join_requests/respond',
                     json={'username': 'duda71', 'accept': True})
check(approved.status_code == 200, 'líder aprova pedido de entrada')

# --- Guerra --------------------------------------------------------------
limiter._requests.clear()
check(duda.post(f'/clubs/{club_a}/wars',
                json={'opponent_club_id': club_b, 'duration_hours': 24}).status_code == 403,
      'membro comum não declara guerra')
war = bia.post(f'/clubs/{club_a}/wars',
               json={'opponent_club_id': club_b, 'duration_hours': 24})
check(war.status_code == 200, 'vice declara guerra')
war_id = war.get_json()['war_id']
check(ana.post(f'/clubs/{club_a}/wars/{war_id}/respond',
               json={'accept': True}).status_code == 404,
      'clube desafiante não aceita a própria guerra')
check(fabi.post(f'/clubs/{club_b}/wars/{war_id}/respond',
                json={'accept': True}).status_code == 403,
      'membro comum do rival não aceita guerra')
check(enzo.post(f'/clubs/{club_b}/wars/{war_id}/respond',
                json={'accept': True}).status_code == 200,
      'líder rival aceita e a guerra começa')
check(ana.post(f'/clubs/{club_a}/wars',
               json={'opponent_club_id': club_b, 'duration_hours': 24}).status_code == 409,
      'segunda guerra com guerra ativa recebe 409')

# Partida encerrada entre membros dos elencos pontua uma única vez.
# Beta 72: guerra só pontua partida com >=10 meios-lances (history abaixo).
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, updated_at, history) "
        "VALUES ('war71game1', 'bia71', 'fabi71', 'bia71', 'pvp', 'checkmate', 'white', CURRENT_TIMESTAMP, ?)", ('[{"uci": "e2e4", "san": "e2e4", "turn": "w"}, {"uci": "e7e5", "san": "e7e5", "turn": "b"}, {"uci": "g1f3", "san": "g1f3", "turn": "w"}, {"uci": "b8c6", "san": "b8c6", "turn": "b"}, {"uci": "f1b5", "san": "f1b5", "turn": "w"}, {"uci": "a7a6", "san": "a7a6", "turn": "b"}, {"uci": "b5a4", "san": "b5a4", "turn": "w"}, {"uci": "g8f6", "san": "g8f6", "turn": "b"}, {"uci": "e1g1", "san": "e1g1", "turn": "w"}, {"uci": "f8e7", "san": "f8e7", "turn": "b"}]',))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, winner, updated_at, history) "
        "VALUES ('war71game2', 'caio71', 'enzo71', 'caio71', 'pvp', 'draw_agreed', 'draw', CURRENT_TIMESTAMP, ?)", ('[{"uci": "e2e4", "san": "e2e4", "turn": "w"}, {"uci": "e7e5", "san": "e7e5", "turn": "b"}, {"uci": "g1f3", "san": "g1f3", "turn": "w"}, {"uci": "b8c6", "san": "b8c6", "turn": "b"}, {"uci": "f1b5", "san": "f1b5", "turn": "w"}, {"uci": "a7a6", "san": "a7a6", "turn": "b"}, {"uci": "b5a4", "san": "b5a4", "turn": "w"}, {"uci": "g8f6", "san": "g8f6", "turn": "b"}, {"uci": "e1g1", "san": "e1g1", "turn": "w"}, {"uci": "f8e7", "san": "f8e7", "turn": "b"}]',))
limiter._requests.clear()
war_detail = ana.get(f'/clubs/{club_a}').get_json()['extra']['current_war']
check(war_detail['score'] == 1.5 and war_detail['opponent_score'] == 0.5
      and war_detail['games'] == 2,
      f"placar da guerra 1.5 x 0.5 em 2 partidas (veio {war_detail['score']} x {war_detail['opponent_score']})")
check(war_detail['mvp'] == 'bia71', 'MVP da guerra é quem mais pontuou')
again = enzo.get(f'/clubs/{club_b}').get_json()['extra']['current_war']
check(again['score'] == 0.5 and again['opponent_score'] == 1.5 and again['games'] == 2,
      'sincronizar de novo não duplica o placar')
check(bia.post(f'/clubs/{club_a}/wars/{war_id}/message',
               json={'content': 'Boa guerra!'}).status_code == 200,
      'chat da guerra aceita mensagem de membro')
check(gabi.post(f'/clubs/{club_a}/wars/{war_id}/message',
                json={'content': 'oi'}).status_code == 403,
      'quem não é do clube não fala no chat da guerra')

# Render: vencedor ganha troféu e XP uma única vez.
limiter._requests.clear()
check(enzo.post(f'/clubs/{club_b}/wars/{war_id}/surrender', json={}).status_code == 200,
      'liderança rival se rende')
after = ana.get(f'/clubs/{club_a}').get_json()['extra']
check(after['current_war'] is None and after['trophies'] == 1
      and after['war_history'] and after['war_history'][0]['winner_club_id'] == club_a,
      'guerra encerrada vai ao histórico com troféu ao vencedor')
check(enzo.post(f'/clubs/{club_b}/wars/{war_id}/surrender', json={}).status_code == 404,
      'render de novo não paga troféu outra vez')
check(ana.get(f'/clubs/{club_a}').get_json()['extra']['trophies'] == 1,
      'troféu continua 1 após render duplicado')

# --- Utilidades ----------------------------------------------------------
limiter._requests.clear()
code = after['invite_code']
joined = gabi.post('/clubs/join-by-code', json={'code': code})
check(joined.status_code == 200 and joined.get_json()['club_id'] == club_a,
      'entrar pelo código de convite')
check(ana.post(f'/clubs/{club_a}/members/kick',
               json={'username': 'gabi71', 'ban': True}).status_code == 200,
      'líder expulsa e bane')
check(gabi.post('/clubs/join-by-code', json={'code': code}).status_code == 403,
      'banido não volta pelo código')
check(ana.post(f'/clubs/{club_a}/members/unban',
               json={'username': 'gabi71'}).status_code == 200, 'desbanir funciona')
check(gabi.post(f'/clubs/{club_a}/follow', json={'follow': True}).status_code == 200,
      'seguir clube')
check(bia.post(f'/clubs/{club_a}/donate', json={'amount': 600}).status_code == 200,
      'doar ao cofre')
check(ana.post(f'/clubs/{club_a}/treasury/upgrade',
               json={'kind': 'slots'}).status_code == 200, 'upgrade de vagas com o cofre')
check(duda.post(f'/clubs/{club_a}/checkin', json={}).status_code == 200, 'check-in diário')
check(duda.post(f'/clubs/{club_a}/checkin', json={}).status_code == 409,
      'check-in repetido no dia recebe 409')
check(ana.post(f'/clubs/{club_a}/goal/claim', json={}).status_code == 200,
      'meta semanal atingida resgata XP')
check(ana.post(f'/clubs/{club_a}/goal/claim', json={}).status_code == 409,
      'meta não resgata duas vezes na semana')

poll = caio.post(f'/clubs/{club_a}/polls',
                 json={'question': 'Treino sábado?', 'options': ['Sim', 'Não']})
check(poll.status_code == 200, 'colíder cria enquete')
poll_id = poll.get_json()['poll_id']
check(duda.post(f'/clubs/{club_a}/polls/{poll_id}/vote',
                json={'option_index': 0}).status_code == 200, 'membro vota na enquete')
# Beta 108 (300#111): evento no máximo ~1 ano à frente — a data fixa
# de 2099 virou data próxima calculada (o comportamento novo é
# provado em tests/test_beta108_audit.py).
import datetime as _dt71
_event_when = (_dt71.datetime.utcnow() + _dt71.timedelta(days=30)).strftime('%Y-%m-%d 19:00')
event = bia.post(f'/clubs/{club_a}/events',
                 json={'title': 'Treino', 'starts_at': _event_when})
check(event.status_code == 200, 'vice cria evento')
check(duda.post(f"/clubs/{club_a}/events/{event.get_json()['event_id']}/rsvp",
                json={'going': True}).status_code == 200, 'membro confirma presença')
check(ana.post(f'/clubs/{club_a}/tournaments',
               json={'name': 'Interno 71', 'days': 7}).status_code == 200,
      'líder cria torneio interno')
invite = ana.post(f'/clubs/{club_a}/invite', json={'username': 'gabi71'})
check(invite.status_code == 200, 'liderança convida jogador')
my_invites = gabi.get('/clubs/invites/me').get_json()['invites']
check(len(my_invites) == 1, 'convidado vê o convite')
check(gabi.post(f"/clubs/invites/{my_invites[0]['id']}/respond",
                json={'accept': True}).status_code == 200, 'convidado aceita e entra')

msg = duda.post(f'/clubs/{club_a}/message', json={'content': 'Mensagem do clube'})
message_id = msg.get_json()['message_id']
check(bia.post(f'/clubs/{club_a}/pin', json={'message_id': message_id}).status_code == 200,
      'liderança fixa mensagem')
check(caio.post(f'/clubs/{club_a}/messages/{message_id}/like', json={}).get_json()['likes'] == 1,
      'curtir mensagem do clube')
check(ana.post(f'/clubs/{club_a}/members/mute',
               json={'username': 'duda71', 'hours': 24}).status_code == 200,
      'silenciar membro')
check(duda.post(f'/clubs/{club_a}/message',
                json={'content': 'oi'}).status_code == 403,
      'silenciado não posta no chat')
check(ana.post(f'/clubs/{club_a}/members/mute',
               json={'username': 'duda71', 'hours': 0}).status_code == 200,
      'remover silêncio')
check(duda.post(f'/clubs/{club_a}/members/profile',
                json={'username': 'duda71', 'nickname': 'Dudinha'}).status_code == 200,
      'apelido no clube')
ranking = ana.get('/clubs/ranking').get_json()['clubs']
check(ranking and ranking[0]['id'] == club_a, 'ranking de clubes põe o vencedor no topo')
export = ana.get(f'/clubs/{club_a}/export.csv')
check(export.status_code == 200 and 'ana71,leader' in export.get_data(as_text=True),
      'exportar membros em CSV')
detail = ana.get(f'/clubs/{club_a}').get_json()['extra']
check(detail['level'] >= 1 and detail['missions'] and detail['achievements']
      and detail['internal_ranking'] and detail['activity'],
      'detalhe traz nível, missões, conquistas, ranking interno e atividade')

# Transferência de liderança por último (muda os cargos).
limiter._requests.clear()
check(bia.post(f'/clubs/{club_a}/members/transfer',
               json={'username': 'caio71'}).status_code == 403,
      'vice não transfere a liderança')
check(ana.post(f'/clubs/{club_a}/members/transfer',
               json={'username': 'bia71'}).status_code == 200,
      'líder transfere a liderança')
roles = {m['username']: m['role']
         for m in bia.get(f'/clubs/{club_a}').get_json()['members']}
check(roles['bia71'] == 'leader' and roles['ana71'] == 'vice',
      'novo líder e antigo líder vira vice')

# --- Guardas estruturais / versão ---------------------------------------
social_src = read('blueprints', 'social.py')
html = read('templates', 'index.html', 'index.html')
check('CLUB_ROLE_RANK' in social_src and 'club_war_games' in social_src,
      'cargos e placar de guerra no servidor')
check('club-war-panel' in html and 'club-utilities-body' in html
      and 'club-management-body' in html, 'painéis de guerra/utilidades/gestão na tela')
check("'0.9.0-beta.300'" in read('core', 'config.py'), 'APP_VERSION beta.204')
check('?v=beta300' in html and '?v=beta300' in read('static', 'sw.js'),
      'assets e precache em beta71')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Beta 71: todas as verificações passaram.')
