"""Ciclo 3 (clubes Fase C + guia i18n): acao de clube sem recarregar
o detalhe inteiro (reports/ciclo3-clubes.md, tabela acao a acao) e
guia Camargo em zh/uk/tr/ar (ciclo3-caca-nova.md item 5).

Prova:
- back: cada acao devolve os campos aditivos do patch (mensagem
  completa, coins na doacao, votes/my_vote, going_count, poll/event/
  tournament/challenge criados, current_war/historico, settings
  ecoadas, membro aprovado, ban, estado XP/cofre/vagas...). Aba
  antiga ignora os campos novos.
- front (sonda DOM em node, extraindo as funcoes reais do
  index.html): clubAction com patch NAO chama loadActiveClub (0 GET
  de detalhe) e re-renderiza local; sem patch utilizavel (back
  velho simulado) cai na recarga; transferir lideranca recarrega.
- guia: zh/uk/tr/ar com as mesmas 8 frases dos outros idiomas.

Banco descartavel, sem producao:
    DATABASE_PATH=/tmp/ciclo3clubes.db python3 tests/test_ciclo3_clubes.py
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'SenhaC3!x'


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    return client


ana = register('anac3')      # lider do clube A
bia = register('biac3')      # membro (vira vice)
caio = register('caioc3')    # membro (expulso/banido)
duda = register('dudac3')    # fora: segue/convite
enzo = register('enzoc3')    # lider do clube B
fabi = register('fabic3')    # lider do clube C
gabi = register('gabic3')    # candidata (pedido de entrada)
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000, rating = 900")
    conn.execute(
        "UPDATE users SET google_sub = 'g-c3' WHERE username = 'anac3'")

limiter._requests.clear()
club_a = ana.post('/clubs/create',
                  json={'name': 'Clube Fase C', 'badge_id': 2}
                  ).get_json()['club_id']
club_b = enzo.post('/clubs/create',
                   json={'name': 'Clube Rival C', 'badge_id': 3}
                   ).get_json()['club_id']
club_c = fabi.post('/clubs/create',
                   json={'name': 'Clube Rival D', 'badge_id': 4}
                   ).get_json()['club_id']
for client in (bia, caio):
    assert client.post('/clubs/join',
                       json={'club_id': club_a}).status_code == 200

# --- Chat / mural ---------------------------------------------------------
limiter._requests.clear()
msg = bia.post(f'/clubs/{club_a}/message', json={'content': 'oi clube'})
body = msg.get_json()
check(msg.status_code == 200 and body['message']['content'] == 'oi clube'
      and body['message']['sender'] == 'biac3'
      and body['message']['id'] == body['message_id']
      and body['message']['likes'] == 0,
      'chat: resposta traz message completa p/ append local')
message_id = body['message_id']
like = ana.post(f'/clubs/{club_a}/messages/{message_id}/like', json={})
check(like.get_json().get('likes') == 1
      and like.get_json().get('message_id') == message_id,
      'curtir: likes + message_id')
pin = ana.post(f'/clubs/{club_a}/pin', json={'message_id': message_id})
check(pin.get_json().get('pinned_message', {}).get('id') == message_id
      and pin.get_json()['pinned_message']['content'] == 'oi clube',
      'fixar: pinned_message montada')
msg2 = bia.post(f'/clubs/{club_a}/message', json={'content': 'apagar'})
deleted = bia.post(
    f"/clubs/{club_a}/messages/{msg2.get_json()['message_id']}/delete",
    json={})
check(deleted.get_json().get('message_id')
      == msg2.get_json()['message_id'],
      'apagar mensagem: message_id na resposta')
challenge = ana.post(f'/clubs/{club_a}/challenge',
                     json={'time_control': '180,2', 'mode': 'blitz'})
check(challenge.status_code == 200
      and challenge.get_json().get('challenge', {}).get('creator') == 'anac3'
      and challenge.get_json()['challenge']['mode'] == 'blitz',
      'desafio: objeto criado p/ prepend local')

# --- Economia / estado ------------------------------------------------------
limiter._requests.clear()
before_coins = 5000 - 600  # criar o clube custou 600
donate = ana.post(f'/clubs/{club_a}/donate', json={'amount': 600})
donate_body = donate.get_json()
check(donate.status_code == 200
      and donate_body.get('coins') == before_coins - 600
      and donate_body.get('treasury') == 600
      and donate_body.get('donated') == 600
      and isinstance(donate_body.get('xp'), int)
      and isinstance(donate_body.get('level'), int),
      f"doar: coins/treasury/donated/xp/level (veio {donate_body})")
upgrade = ana.post(f'/clubs/{club_a}/treasury/upgrade',
                   json={'kind': 'slots'})
check(upgrade.get_json().get('treasury') == 100
      and upgrade.get_json().get('max_members') == 60,
      'upgrade do cofre: treasury + max_members')
checkin = bia.post(f'/clubs/{club_a}/checkin', json={})
check(checkin.status_code == 200
      and checkin.get_json().get('checkins', 0) >= 1
      and isinstance(checkin.get_json().get('xp'), int),
      'check-in: checkins + xp/level')
follow = duda.post(f'/clubs/{club_a}/follow', json={'follow': True})
check(follow.get_json().get('following') is True
      and follow.get_json().get('followers') == 1,
      'seguir: following + followers')
ana.post(f'/clubs/{club_a}/settings', json={'weekly_goal': 1})
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, updated_at, history) VALUES "
        "('c3goalgame', 'anac3', 'biac3', 'anac3', 'pvp', 'checkmate', "
        "'white', CURRENT_TIMESTAMP, '[]')")
goal = ana.post(f'/clubs/{club_a}/goal/claim', json={})
check(goal.status_code == 200
      and goal.get_json().get('goal_claimed') is True
      and isinstance(goal.get_json().get('xp'), int),
      'meta semanal: goal_claimed + xp/level')

# --- Enquete / evento / torneio ---------------------------------------------
limiter._requests.clear()
poll = ana.post(f'/clubs/{club_a}/polls',
                json={'question': 'Treino?', 'options': ['Sim', 'Nao']})
poll_body = poll.get_json()
check(poll.status_code == 200
      and poll_body.get('poll', {}).get('question') == 'Treino?'
      and poll_body['poll']['votes'] == [0, 0]
      and poll_body['poll']['my_vote'] is None,
      'criar enquete: poll completa')
poll_id = poll_body['poll_id']
vote = bia.post(f'/clubs/{club_a}/polls/{poll_id}/vote',
                json={'option_index': 0})
check(vote.get_json().get('votes') == [1, 0]
      and vote.get_json().get('my_vote') == 0,
      'votar: votes recontados + my_vote')
close = ana.post(f'/clubs/{club_a}/polls/{poll_id}/close', json={})
check(close.get_json().get('status') == 'closed'
      and close.get_json().get('poll', {}).get('status') == 'closed',
      'fechar enquete: status closed')
when = (datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(days=30)).strftime('%Y-%m-%d 19:00')
event = ana.post(f'/clubs/{club_a}/events',
                 json={'title': 'Treino C', 'starts_at': when})
event_body = event.get_json()
check(event.status_code == 200
      and event_body.get('event', {}).get('title') == 'Treino C'
      and event_body['event']['going_count'] == 0,
      'criar evento: event completo')
rsvp = bia.post(f"/clubs/{club_a}/events/{event_body['event_id']}/rsvp",
                json={'going': True})
check(rsvp.get_json().get('going') is True
      and rsvp.get_json().get('going_count') == 1
      and rsvp.get_json().get('i_am_going') is True
      and [g['username'] for g in rsvp.get_json()['going_details']]
      == ['biac3'],
      'RSVP: going_count/i_am_going/going_details')
tourney = ana.post(f'/clubs/{club_a}/tournaments',
                   json={'name': 'Interno C', 'days': 7})
check(tourney.get_json().get('tournament', {}).get('name') == 'Interno C'
      and tourney.get_json()['tournament']['standings'] == [],
      'criar torneio: tournament completo')

# --- Gestao -----------------------------------------------------------------
limiter._requests.clear()
settings = ana.post(f'/clubs/{club_a}/settings',
                    json={'announcement': 'Aviso C', 'slogan': 'Vamos'})
check(settings.get_json().get('settings', {}).get('announcement')
      == 'Aviso C'
      and 'password' not in settings.get_json()['settings']
      and 'password_hash' not in settings.get_json()['settings'],
      'settings: eco dos campos salvos, sem senha')
role = ana.post(f'/clubs/{club_a}/members/role',
                json={'username': 'biac3', 'role': 'vice'})
check(role.get_json().get('role') == 'vice'
      and role.get_json().get('username') == 'biac3',
      'promover: role + username')
profile = bia.post(f'/clubs/{club_a}/members/profile',
                   json={'username': 'biac3', 'nickname': 'Bia C'})
check(profile.get_json().get('nickname') == 'Bia C'
      and profile.get_json().get('username') == 'biac3',
      'apelido: nickname final + username')
mute = ana.post(f'/clubs/{club_a}/members/mute',
                json={'username': 'caioc3', 'hours': 24})
check(bool(mute.get_json().get('muted_until'))
      and mute.get_json().get('username') == 'caioc3',
      'silenciar: muted_until + username')
ana.post(f'/clubs/{club_a}/members/mute',
         json={'username': 'caioc3', 'hours': 0})
rotate = ana.post(f'/clubs/{club_a}/invite-code/rotate', json={})
check(bool(rotate.get_json().get('invite_code'))
      and rotate.get_json().get('invite_code_uses_remaining')
      == rotate.get_json().get('invite_code_max_uses'),
      'girar codigo: invite_code + usos restantes')
invite = ana.post(f'/clubs/{club_a}/invite', json={'username': 'dudac3'})
check(invite.status_code == 200
      and bool(invite.get_json().get('invite_id')),
      'convidar: invite_id (tela so mostra toast)')
kick = ana.post(f'/clubs/{club_a}/members/kick',
                json={'username': 'caioc3', 'ban': True})
kick_body = kick.get_json()
check(kick_body.get('banned') is True
      and kick_body.get('username') == 'caioc3'
      and kick_body.get('ban', {}).get('username') == 'caioc3'
      and kick_body.get('member_count') == 2,
      f"expulsar/banir: username/ban/member_count (veio {kick_body})")
unban = ana.post(f'/clubs/{club_a}/members/unban',
                 json={'username': 'caioc3'})
check(unban.get_json().get('username') == 'caioc3',
      'desbanir: username')

# Pedido de entrada aprovado/recusado.
limiter._requests.clear()
club_approval = enzo.post(
    '/clubs/create',
    json={'name': 'Clube Aprovacao C', 'privacy': 'private_approval'}
).get_json()['club_id']
assert gabi.post('/clubs/join',
                 json={'club_id': club_approval}
                 ).get_json().get('pending_approval')
approved = enzo.post(f'/clubs/{club_approval}/join_requests/respond',
                     json={'username': 'gabic3', 'accept': True})
approved_body = approved.get_json()
check(approved.status_code == 200
      and approved_body.get('username') == 'gabic3'
      and approved_body.get('member_count') == 2
      and approved_body.get('member', {}).get('username') == 'gabic3'
      and approved_body.get('member_stats', {}).get('username') == 'gabic3',
      f"aprovar pedido: member/member_stats/member_count "
      f"(veio {approved_body})")
assert caio.post('/clubs/join',
                 json={'club_id': club_approval}
                 ).get_json().get('pending_approval')
declined = enzo.post(f'/clubs/{club_approval}/join_requests/respond',
                     json={'username': 'caioc3', 'accept': False})
check(declined.get_json().get('accepted') is False
      and declined.get_json().get('username') == 'caioc3'
      and declined.get_json().get('member_count') == 2,
      'recusar pedido: username + member_count')

# --- Guerra -------------------------------------------------------------------
limiter._requests.clear()
war = ana.post(f'/clubs/{club_a}/wars',
               json={'opponent_club_id': club_b, 'duration_hours': 24})
war_body = war.get_json()
check(war.status_code == 200
      and war_body.get('current_war', {}).get('status') == 'pending'
      and war_body['current_war']['opponent']['id'] == club_b
      and war_body.get('war_history_entry') is None,
      'declarar guerra: current_war pendente')
war_id = war_body['war_id']
decline_war = enzo.post(f'/clubs/{club_b}/wars/{war_id}/respond',
                        json={'accept': False})
check(decline_war.get_json().get('current_war') is None
      and decline_war.get_json().get('war_history_entry', {})
      .get('status') == 'declined',
      'recusar guerra: current_war None + entrada de historico')
war2 = ana.post(f'/clubs/{club_a}/wars',
                json={'opponent_club_id': club_c, 'duration_hours': 24})
war2_id = war2.get_json()['war_id']
accept_war = fabi.post(f'/clubs/{club_c}/wars/{war2_id}/respond',
                       json={'accept': True})
check(accept_war.get_json().get('current_war', {}).get('status')
      == 'active',
      'aceitar guerra: current_war ativa')
war_msg = ana.post(f'/clubs/{club_a}/wars/{war2_id}/message',
                   json={'content': 'boa guerra'})
check(war_msg.get_json().get('message', {}).get('content') == 'boa guerra'
      and war_msg.get_json()['message']['sender'] == 'anac3',
      'chat da guerra: message completa p/ append local')
surrender = fabi.post(f'/clubs/{club_c}/wars/{war2_id}/surrender', json={})
surrender_body = surrender.get_json()
check(surrender.status_code == 200
      and surrender_body.get('current_war') is None
      and surrender_body.get('war_history_entry', {}).get('id') == war2_id
      and isinstance(surrender_body.get('trophies'), int)
      and isinstance(surrender_body.get('xp'), int),
      'render: historico + trophies/xp, sem current_war')
# Cancelar pendente (par novo p/ nao cair no cooldown).
club_d = duda.post('/clubs/create',
                   json={'name': 'Clube Rival E', 'badge_id': 5}
                   ).get_json()['club_id']
war3 = ana.post(f'/clubs/{club_a}/wars',
                json={'opponent_club_id': club_d, 'duration_hours': 24})
war3_id = war3.get_json()['war_id']
cancel = ana.post(f'/clubs/{club_a}/wars/{war3_id}/cancel', json={})
check(cancel.get_json().get('current_war') is None
      and cancel.get_json().get('war_history_entry', {})
      .get('status') == 'cancelled',
      'cancelar guerra: historico local')

# --- Guia Camargo zh/uk/tr/ar -------------------------------------------------
beta_js = open(os.path.join(ROOT, 'static', 'capybara-beta.js'),
               encoding='utf-8').read()
beta_js = beta_js[beta_js.index('Camargo guia'):]
guide_keys = ['first_mate_given', 'first_win', 'first_mate_taken',
              'mission', 'win', 'draw', 'loss', 'hello']
for lang in ('zh', 'uk', 'tr', 'ar'):
    match = re.search(r'\n    ' + lang + r': \{([^}]*)\}', beta_js)
    keys = re.findall(r'(\w+):', match.group(1)) if match else []
    check(keys == guide_keys,
          f'guia Camargo {lang}: as 8 frases (veio {keys})')

# --- Front: sonda DOM (contagem de GET de detalhe) ----------------------------
html = open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
            encoding='utf-8').read()
check('function applyClubActionPatch(' in html
      and 'function clubPatchOrReload(' in html
      and html.count('clubPatchOrReload(') >= 6,
      'front: patch ligado em clubAction/chat/mural/guerra/desafio/pedido')
check("includes('/members/transfer')" in html,
      'front: transferir lideranca mantem a recarga')

start = html.index('function applyClubActionPatch(')
end = html.index('function clubRoleLabel(')
patch_block = html[start:end]
helpers = '\n'.join(
    re.search(r'function ' + name + r'\([^)]*\) \{[^}]*\}', html).group(0)
    for name in ('safeId', 'safeNum', 'safeArray'))
sonda = helpers + r'''
let activeClubId = 7;
let activeClubPayload = null;
let userData = { username: 'anac3', coins: 1000 };
// Ciclo 4: clubAction captura origem (conta/geracao) no envio;
// stub igual ao real do template (sessionStillCurrent).
let sessionGeneration = 0;
function sessionStillCurrent(username, generation) {
  return userData.username === username && sessionGeneration === generation;
}
let loadCount = 0, renderCount = 0, toastCount = 0, lobbyCount = 0;
let nextResponse = null;
function loadActiveClub() { loadCount += 1; return Promise.resolve(); }
function renderActiveClubDetail() { renderCount += 1; }
function updateLobbyUI() { lobbyCount += 1; }
function uiToast() { toastCount += 1; }
function localizeStaticPhrase(s) { return s; }
function alert() {}
function clubPost() { return Promise.resolve(nextResponse); }
''' + patch_block + r'''
function makePayload() {
  return {
    club: { id: 7, name: 'A', member_count: 3 },
    members_total: 3,
    members: [
      { username: 'anac3', role: 'leader', rating: 900 },
      { username: 'biac3', role: 'member', rating: 800 },
      { username: 'caioc3', role: 'member', rating: 700 }],
    messages: [{ id: 11, sender: 'biac3', content: 'oi', likes: 0 }],
    challenges: [],
    join_requests: [{ username: 'gabic3' }],
    extra: {
      my_role: 'leader', xp: 0, level: 1, trophies: 0, treasury: 0,
      max_members: 50, followers: 0, is_following: false,
      pinned_message: null, invite_code: 'VELHO',
      members_stats: [
        { username: 'anac3', role: 'leader', checkins: 0, donated: 0 },
        { username: 'biac3', role: 'member', checkins: 0, donated: 0 }],
      polls: [{ id: 5, question: 'Q?', options: ['Sim', 'Nao'],
                votes: [0, 0], my_vote: null, status: 'open' }],
      events: [{ id: 6, title: 'E', starts_at: '2027-01-01 19:00:00',
                 going_count: 0, i_am_going: false, going_details: [] }],
      tournaments: [], bans: [], missions: [], weekly_report: {},
      current_war: { id: 9, status: 'active', messages: [] },
      war_history: [] } };
}
const results = {};
async function run(label, path, body, response) {
  activeClubPayload = makePayload();
  userData = { username: 'anac3', coins: 1000 };
  loadCount = 0; renderCount = 0; toastCount = 0;
  nextResponse = response;
  clubAction(path, body);
  await new Promise(resolve => setTimeout(resolve, 10));
  results[label] = { loads: loadCount, renders: renderCount,
                     toasts: toastCount, payload: activeClubPayload,
                     coins: userData.coins };
}
(async () => {
  await run('like', '/clubs/7/messages/11/like', undefined,
    { success: true, likes: 3, liked: true, message_id: 11 });
  await run('message', '/clubs/7/message', { content: 'nova' },
    { success: true, message_id: 12,
      message: { id: 12, sender: 'anac3', content: 'nova', likes: 0 } });
  await run('donate', '/clubs/7/donate', { amount: 600 },
    { success: true, treasury: 600, xp_awarded: 60, coins: 400,
      donated: 600, xp: 60, level: 1, trophies: 0, max_members: 50 });
  await run('vote', '/clubs/7/polls/5/vote', { option_index: 1 },
    { success: true, poll_id: 5, votes: [0, 1], my_vote: 1 });
  await run('rsvp', '/clubs/7/events/6/rsvp', { going: true },
    { success: true, going: true, event_id: 6, going_count: 1,
      i_am_going: true,
      going_details: [{ username: 'anac3', display_name: 'Ana' }] });
  await run('checkin', '/clubs/7/checkin', undefined,
    { success: true, checkins: 1, xp: 2, level: 1, trophies: 0,
      treasury: 0, max_members: 50 });
  await run('follow', '/clubs/7/follow', { follow: true },
    { success: true, following: true, followers: 1 });
  await run('pin', '/clubs/7/pin', { message_id: 11 },
    { success: true, pinned_message_id: 11,
      pinned_message: { id: 11, sender: 'biac3', content: 'oi' } });
  await run('settings', '/clubs/7/settings', { announcement: 'Aviso' },
    { success: true, settings: { announcement: 'Aviso', slogan: 'S',
      description: 'D', badge_id: 2, min_rating: 0, privacy: 'public' } });
  await run('role', '/clubs/7/members/role',
    { username: 'biac3', role: 'vice' },
    { success: true, role: 'vice', username: 'biac3' });
  await run('kick', '/clubs/7/members/kick',
    { username: 'caioc3', ban: true },
    { success: true, banned: true, username: 'caioc3', member_count: 2,
      ban: { username: 'caioc3', display_name: 'Caio' } });
  await run('approve', '/clubs/7/join_requests/respond',
    { username: 'gabic3', accept: true },
    { success: true, accepted: true, username: 'gabic3',
      member_count: 4,
      member: { username: 'gabic3', role: 'member', rating: 750 },
      member_stats: { username: 'gabic3', role: 'member' } });
  await run('war_message', '/clubs/7/wars/9/message',
    { content: 'boa' },
    { success: true, war_id: 9,
      message: { sender: 'anac3', content: 'boa', club_id: 7 } });
  await run('surrender', '/clubs/7/wars/9/surrender', undefined,
    { success: true, war_id: 9, current_war: null,
      war_history_entry: { id: 9, status: 'finished',
        opponent: { id: 8, name: 'B' }, score: 0, opponent_score: 1 },
      trophies: 0, xp: 10, level: 1, treasury: 0, max_members: 50 });
  await run('invite', '/clubs/7/invite', { username: 'dudac3' },
    { success: true, invite_id: 3 });
  await run('mute', '/clubs/7/members/mute',
    { username: 'biac3', hours: 24 },
    { success: true, muted_until: '2027-01-01 00:00:00',
      username: 'biac3' });
  // Back velho (sem patch utilizavel): cai na recarga de sempre.
  await run('old_settings', '/clubs/7/settings',
    { announcement: 'Aviso' }, { success: true });
  await run('old_checkin', '/clubs/7/checkin', undefined,
    { success: true });
  await run('old_war_cancel', '/clubs/7/wars/9/cancel', undefined,
    { success: true });
  await run('old_message', '/clubs/7/message', { content: 'nova' },
    { success: true, message_id: 12 });
  // Transferir lideranca: recarga mantida de proposito.
  await run('transfer', '/clubs/7/members/transfer',
    { username: 'biac3' }, { success: true, leader: 'biac3' });
  console.log(JSON.stringify(results));
})();
'''
proc = subprocess.run(['node', '-e', sonda], capture_output=True, text=True,
                      timeout=60)
check(proc.returncode == 0,
      f'sonda DOM roda (stderr: {proc.stderr.strip()[:300]})')
results = json.loads(proc.stdout) if proc.returncode == 0 else {}


def sonda_check(label, condition, description):
    entry = results.get(label, {})
    check(entry.get('loads') == 0 and condition,
          f'sonda {label}: 0 GET de detalhe e {description} '
          f"(loads={entry.get('loads')}, renders={entry.get('renders')})")


sonda_check('like',
            results['like']['payload']['messages'][0]['likes'] == 3
            and results['like']['renders'] == 1,
            'likes aplicados local')
sonda_check('message',
            len(results['message']['payload']['messages']) == 2,
            'mensagem anexada local')
sonda_check('donate',
            results['donate']['coins'] == 400
            and results['donate']['payload']['extra']['treasury'] == 600,
            'coins do topo + cofre atualizados')
sonda_check('vote',
            results['vote']['payload']['extra']['polls'][0]['votes']
            == [0, 1],
            'votos aplicados local')
sonda_check('rsvp',
            results['rsvp']['payload']['extra']['events'][0]
            ['going_count'] == 1,
            'going_count aplicado local')
sonda_check('checkin',
            results['checkin']['payload']['extra']['xp'] == 2,
            'XP aplicado local')
sonda_check('follow',
            results['follow']['payload']['extra']['followers'] == 1
            and results['follow']['payload']['extra']['is_following'],
            'followers/is_following locais')
sonda_check('pin',
            results['pin']['payload']['extra']['pinned_message']['id']
            == 11,
            'fixada aplicada local')
sonda_check('settings',
            results['settings']['payload']['extra']['announcement']
            == 'Aviso',
            'settings aplicadas local')
sonda_check('role',
            results['role']['payload']['members'][1]['username'] == 'biac3'
            and results['role']['payload']['members'][1]['role'] == 'vice',
            'cargo aplicado e lista reordenada')
sonda_check('kick',
            len(results['kick']['payload']['members']) == 2
            and results['kick']['payload']['extra']['bans'][0]['username']
            == 'caioc3',
            'membro removido e ban listado local')
sonda_check('approve',
            results['approve']['payload']['join_requests'] == []
            and any(m['username'] == 'gabic3'
                    for m in results['approve']['payload']['members']),
            'pedido removido e membro entrou local')
sonda_check('war_message',
            len(results['war_message']['payload']['extra']
                ['current_war']['messages']) == 1,
            'mensagem da guerra anexada local')
sonda_check('surrender',
            results['surrender']['payload']['extra']['current_war'] is None
            and results['surrender']['payload']['extra']['war_history'][0]
            ['id'] == 9,
            'guerra foi ao historico local')
# Ciclo 4: convite/mute sintetizam o feed local (kind do back) e
# renderizam 1x, sem recarga — antes caiam em recarga/toast so.
sonda_check('invite',
            results['invite']['renders'] == 1
            and results['invite']['toasts'] == 1
            and results['invite']['payload']['extra']['feed'][0]['kind']
            == 'invite'
            and results['invite']['payload']['extra']['feed'][0]['actor']
            == 'anac3',
            'convite com feed local e render, sem recarga')
sonda_check('mute',
            results['mute']['renders'] == 1
            and results['mute']['payload']['extra']['feed'][0]['kind']
            == 'mute',
            'silenciar com feed local e render, sem recarga')
for label in ('old_settings', 'old_checkin', 'old_war_cancel',
              'old_message', 'transfer'):
    check(results.get(label, {}).get('loads') == 1,
          f'sonda {label}: recarrega o detalhe (loads='
          f"{results.get(label, {}).get('loads')})")

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Ciclo 3 clubes Fase C + guia: todas as verificacoes passaram.')
