"""Ciclo 3 back conta/social: regressões dos relatórios
ciclo3-adversarial (P1,P2,P3,P10,P11,P14,P15), ciclo3-caca-nova
(itens 1 lado back, 2 diploma Kids, badge/Coletar tudo) e
ciclo3-clubes (Fase A + Fase B sem risco).

DATABASE_PATH=/tmp/ciclo3back.db python3 tests/test_ciclo3_back.py
(banco descartável; compra real desligada, sem produção/segredos)
"""
import os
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
from core.daily_missions import daily_definitions, server_today  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo3'


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, password=PW):
    c = client()
    r = c.post('/register', json={'username': name, 'password': password})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


# --- P1: ranking lista ordena pelo modo; empate/NULL lista x busca ---
for name in ('ordlow3', 'ordhigh3', 'tiea3', 'tieb3', 'nullrank3'):
    register(name)
sql("UPDATE users SET rating = 3000 WHERE username = 'ordlow3'")
sql("UPDATE users SET rating = 400 WHERE username = 'ordhigh3'")
sql("UPDATE users SET rating = NULL WHERE username = 'nullrank3'")
for name, rating in (('ordlow3', 500), ('ordhigh3', 2900),
                     ('tiea3', 2000), ('tieb3', 2000),
                     ('nullrank3', 2500)):
    sql("INSERT INTO online_profiles (username, mode, rating) "
        "VALUES (?, 'rapid', ?)", (name, rating))
anon = client()
ranking = anon.get('/ranking/online?mode=rapid').get_json()['ranking']
names = [r['username'] for r in ranking]
check(names.index('ordhigh3') < names.index('nullrank3')
      < names.index('tiea3') < names.index('tieb3')
      < names.index('ordlow3'),
      f'P1 lista ordena pelo modo, NULL global entra ({names[:6]})')
by_name = {r['username']: r for r in ranking}
check(by_name['ordhigh3']['rating'] == 2900
      and by_name['ordlow3']['rating'] == 500,
      'P1 rating exibido e o do modo')
for q, name in (('ordhigh', 'ordhigh3'), ('tiea', 'tiea3'),
                ('tieb', 'tieb3'), ('nullrank', 'nullrank3')):
    res = anon.get(f'/ranking/search?q={q}&mode=rapid').get_json()['results']
    hit = next((r for r in res if r['username'] == name), None)
    check(hit is not None and hit['rank'] == by_name[name]['rank']
          and hit['rating'] == by_name[name]['rating'],
          f'P1 busca {name} rank/rating = lista ({hit})')

# --- Caça nova 1 (lado back): settings com username salva ---
c = register('set3')
r = c.post('/profile/settings',
           json={'username': 'set3', 'colorblind_mode': True,
                 'confirm_moves': True, 'bgm_choice': 2})
check(r.status_code == 200 and r.get_json()['colorblind_mode'] is True,
      f'config com username salva ({r.status_code})')
r = c.post('/profile/settings',
           json={'username': 'outro', 'skip_animation': True})
me = c.get('/auth/me').get_json()
check(r.status_code == 403 and me['username'] == 'set3'
      and not me['skip_animation'],
      'username alheio recusado pela guarda global, nada muda')
r = c.post('/profile/settings', json={'colorblind_mode': True, 'typo': 1})
check(r.status_code == 400, 'campo desconhecido segue 400')

# --- Caça nova 2: diploma Kids sem memória no lugar de fase ---
c = register('kids3')
phases7 = ['pawn', 'knight', 'rook', 'bishop', 'queen', 'king', 'check']
r = c.post('/studies/learning-progress', json={
    'kids': {'done': phases7 + ['memory'],
             'stars': {'pawn': 3, 'memory': 3}}, 'abc': {'done': []}})
payload = r.get_json()
check('memory' in payload['kids']['done']
      and 'memory' not in payload['kids']['stars'],
      f'memoria sincroniza done sem estrela ({payload["kids"]})')
dips = {d['key']: d for d in c.get('/achievements').get_json()['diplomas']}
check(dips['kids_full']['progress'] == 7
      and dips['kids_full']['completed'] == 0,
      f'7 fases + memoria nao completa kids_full ({dips["kids_full"]})')
check(dips['kids_stars']['progress'] == 3,
      f'estrelas so das fases ({dips["kids_stars"]})')
c.post('/studies/learning-progress', json={
    'kids': {'done': phases7 + ['mate'], 'stars': {}}, 'abc': {'done': []}})
dips = {d['key']: d for d in c.get('/achievements').get_json()['diplomas']}
check(dips['kids_full']['completed'] == 1, '8 fases completam kids_full')

# --- P10 + conhecido: badge e Coletar tudo (clássica+diária+diploma) ---
c = register('badge3')
key, _event, target, daily_reward = daily_definitions()[0]
sql("INSERT INTO missions (username, mission_id, progress, completed, claimed) "
    "VALUES ('badge3', 1, 1, 1, 0)")
sql("INSERT INTO daily_missions (username, day, mission_key, progress, claimed) "
    "VALUES ('badge3', ?, ?, ?, 0)",
    (server_today().isoformat(), key, target))
sql("INSERT INTO study_solved (username, puzzle_id, theme) "
    "VALUES ('badge3', 'abc:board', 'abc')")  # diploma abc_start
badge = c.get('/missions?badge=1').get_json()['claimable']
check(badge == 3, f'badge conta classica+diaria+diploma ({badge})')
coins_before = one("SELECT coins FROM users WHERE username='badge3'")['coins']
r = c.post('/missions/claim_all', json={})
body = r.get_json()
check(r.status_code == 200 and body['count'] == 3
      and body['daily_count'] == 1 and body['diploma_count'] == 1
      and body['reward'] == 10 + daily_reward + 40,
      f'coletar tudo coleta os 3 ({body})')
check(body['coins'] == coins_before + body['reward'], 'saldo creditado 1x')
check(c.get('/missions?badge=1').get_json()['claimable'] == 0,
      'badge zera apos coletar tudo')
r = c.post('/missions/claim_all', json={})
check(r.get_json()['count'] == 0 and r.get_json()['reward'] == 0,
      'coletar tudo de novo nao paga 2x')

# --- P11: presente preço-duplo respeita moeda; estorno na mesma ---
sender = register('giftfrom3')
register('giftto3')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('giftfrom3', 'giftto3', 'accepted')")
sql("UPDATE users SET coins = 5000, pentacoins = 100 "
    "WHERE username = 'giftfrom3'")
sql("DELETE FROM server_state WHERE key LIKE 'welcome_coins:giftfrom3'")
r = sender.post('/gifts', json={'recipient': 'giftto3',
                                'item_id': 'skin_rio',
                                'currency': 'camarcoins'})
body = r.get_json()
row = one("SELECT coins, pentacoins FROM users WHERE username='giftfrom3'")
check(r.status_code == 200 and body.get('currency') == 'camarcoins'
      and row['coins'] == 5000 - 590 and row['pentacoins'] == 100,
      f'presente camarcoins debita camarcoins ({body}, {dict(row)})')
r = sender.post('/gifts/cancel', json={'gift_id': body['gift_id']})
row = one("SELECT coins, pentacoins FROM users WHERE username='giftfrom3'")
check(r.status_code == 200 and row['coins'] == 5000
      and row['pentacoins'] == 100,
      f'estorno volta em camarcoins, sem farm penta ({dict(row)})')
r = sender.post('/gifts', json={'recipient': 'giftto3',
                                'item_id': 'skin_rio',
                                'currency': 'pentacoins'})
row = one("SELECT coins, pentacoins FROM users WHERE username='giftfrom3'")
check(r.status_code == 200 and row['pentacoins'] == 93
      and row['coins'] == 5000,
      f'presente pentacoins debita penta+1 ({dict(row)})')
for bad in ({'recipient': 'giftto3', 'item_id': 'skin_penta_aurora',
             'currency': 'camarcoins'},
            {'recipient': 'giftto3', 'item_id': 'skin_rio',
             'currency': 'reais'}):
    r = sender.post('/gifts', json=bad)
    check(r.status_code == 400, f'moeda invalida recusada ({bad})')
row = one("SELECT coins, pentacoins FROM users WHERE username='giftfrom3'")
check(row['coins'] == 5000 and row['pentacoins'] == 93,
      'recusa nao debitou nada')

# --- P14/P15: recuperação ---
c = register('rec3')
r = c.post('/account/recovery-code', json={'current_password': PW})
code = r.get_json()['recovery_code']
anon = client()
r = anon.post('/auth/recovery/reset', json={
    'username': 'rec3', 'recovery_code': code, 'new_password': code})
check(r.status_code == 400, f'nova senha = codigo completo recusada ({r.status_code})')
r = anon.post('/auth/recovery/reset', json={
    'username': 'rec3', 'recovery_code': code,
    'new_password': code.lower()})
check(r.status_code == 400, 'nova senha = codigo minusculo recusada')
r = client().post('/auth/recovery/reset', json={
    'username': 'REC3', 'recovery_code': code,
    'new_password': 'nova!senha3'})
check(r.status_code == 200, f'reset com nick em outra caixa ({r.status_code})')
r = client().post('/auth/recovery/reset', json={
    'username': 'ninguem3xyz', 'recovery_code': code,
    'new_password': 'nova!senha3'})
check(r.status_code == 401, 'nick inexistente = erro generico')
c = register('josé99c3')
code = c.post('/account/recovery-code',
              json={'current_password': PW}).get_json()['recovery_code']
r = client().post('/auth/recovery/reset', json={
    'username': 'JOSÉ99C3', 'recovery_code': code,
    'new_password': 'nova!senha3'})
check(r.status_code == 200,
      f'reset nick acentuado em caixa alta sem varredura ({r.status_code})')
auth_src = open(os.path.join(ROOT, 'blueprints', 'auth.py'),
                encoding='utf-8').read()
recovery_src = auth_src.split('def recovery_reset')[1].split('\ndef ')[0]
check("username_fold = ?" in recovery_src and '"FROM users")' not in recovery_src,
      'P15 recuperacao filtra candidatos no SQL (Ciclo 10: fold, nao LIKE)')

# --- P2/P3: excluir e reset apagam resíduo ---
def seed_residue(name):
    sql("INSERT INTO online_profiles (username, mode, rating) "
        "VALUES (?, 'bullet', 2500)", (name,))
    sql("INSERT INTO player_gifts (recipient, amount, sent_by, status) "
        "VALUES (?, 777, 'admin', 'pending')", (name,))
    sql("INSERT INTO player_gifts (recipient, amount, sent_by, status) "
        "VALUES (?, 5, 'admin', 'claimed')", (name,))
    for prefix in ('password_changed', 'google_email_changed'):
        sql("INSERT INTO server_state (key, value) VALUES (?, '1') "
            "ON CONFLICT(key) DO UPDATE SET value = '1'",
            (f'{prefix}:{name}',))


def residue(name):
    return (
        one("SELECT COUNT(*) AS n FROM online_profiles "
            "WHERE username = ?", (name,))['n'],
        one("SELECT COUNT(*) AS n FROM player_gifts "
            "WHERE recipient = ? AND status = 'pending'", (name,))['n'],
        one("SELECT COUNT(*) AS n FROM server_state WHERE key IN (?, ?)",
            (f'password_changed:{name}',
             f'google_email_changed:{name}'))['n'],
        one("SELECT COUNT(*) AS n FROM player_gifts "
            "WHERE recipient = ? AND status = 'claimed'", (name,))['n'],
    )


c = register('del3')
seed_residue('del3')
r = c.post('/account/delete',
           json={'confirmation': 'del3', 'password': PW})
check(r.status_code == 200 and residue('del3') == (0, 0, 0, 1),
      f'excluir apaga perfis/presente pendente/marcas ({residue("del3")})')
c = register('del3')
notif = c.get('/notifications').get_json()
check(notif.get('admin_gifts') == [],
      'conta nova com mesmo nick nao herda presente ADM')

c = register('rst3')
seed_residue('rst3')
r = c.post('/account/reset',
           json={'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(r.status_code == 200 and residue('rst3') == (0, 0, 0, 1),
      f'reset apaga perfis/presente pendente/marcas ({residue("rst3")})')
ranking = client().get('/ranking/online?mode=bullet').get_json()['ranking']
hit = next((x for x in ranking if x['username'] == 'rst3'), None)
check(hit is None or hit['rating'] == 400,
      f'reset nao mantem rating bullet ({hit})')

# --- Clubes Fase A/B ---
leader = register('clublead3')
sql("UPDATE users SET coins = 5000 WHERE username = 'clublead3'")
r = leader.post('/clubs/create', json={'name': 'Clube Ciclo3',
                                       'description': 'teste'})
check(r.status_code in (200, 201), f'cria clube ({r.status_code})')
club_id = one("SELECT id FROM clubs WHERE name = 'Clube Ciclo3'")['id']
for i in range(55):
    name = f'clubm{i:02d}'
    sql("INSERT INTO users (username, password, coins, rating) "
        "VALUES (?, 'x', 100, ?)", (name, 2000 - i))
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')", (club_id, name))
sql("INSERT INTO clubs (name, leader) VALUES ('Clube Rival3', 'clubm00')")
rival_id = one("SELECT id FROM clubs WHERE name = 'Clube Rival3'")['id']
sql("INSERT INTO club_wars (club_a, club_b, status, created_by, "
    "winner_club_id) VALUES (?, ?, 'finished', 'clublead3', ?)",
    (club_id, rival_id, club_id))
war_id = one("SELECT MAX(id) AS id FROM club_wars")['id']
sql("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, "
    "white_user, black_user, winner) VALUES (?, 'g1', 2, 1, "
    "'clublead3', 'clubm00', 'white')", (war_id,))
sql("INSERT INTO club_polls (club_id, question, options, created_by, status) "
    "VALUES (?, 'Q?', '[\"a\", \"b\"]', 'clublead3', 'open')", (club_id,))
poll_id = one("SELECT MAX(id) AS id FROM club_polls")['id']
sql("INSERT INTO club_poll_votes (poll_id, username, option_index) "
    "VALUES (?, 'clublead3', 1)", (poll_id,))
sql("INSERT INTO club_poll_votes (poll_id, username, option_index) "
    "VALUES (?, 'clubm00', 1)", (poll_id,))
import datetime  # noqa: E402
future = (datetime.datetime.now(datetime.timezone.utc)
          + datetime.timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S')
sql("INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) "
    "VALUES (?, 'Evento', ?, 'clublead3')", (club_id, future))
event_id = one("SELECT MAX(id) AS id FROM club_calendar_events")['id']
for name in ('clublead3', 'clubm00', 'clubm01'):
    sql("INSERT INTO club_event_rsvps (event_id, username, status) "
        "VALUES (?, ?, 'going')", (event_id, name))
for i in range(15):
    sql("INSERT INTO club_events (club_id, actor, kind) "
        "VALUES (?, 'clublead3', 'checkin')", (club_id,))

slim = leader.get(f'/clubs/{club_id}?members_limit=50&messages_limit=30')
slim = slim.get_json()
old = leader.get(f'/clubs/{club_id}').get_json()
check(len(slim['members']) == 50
      and [m['username'] for m in slim['extra']['members_stats']]
      == [m['username'] for m in slim['members']],
      'Fase A members_stats = janela exibida')
check(len(old['extra']['members_stats']) == 56,
      f'aba antiga sem parametros: stats de todos '
      f'({len(old["extra"]["members_stats"])})')
check(set(slim['extra']['internal_ranking'][0])
      == {'username', 'display_name', 'active_banner', 'rating'}
      and 'games' in old['extra']['internal_ranking'][0],
      'Fase A ranking interno projetado so no slim')
check(len(slim['extra']['feed']) == 10
      and len(old['extra']['feed']) >= 15,
      'Fase A feed 10 no slim, 20 na aba antiga')
sev, oev = slim['extra']['events'][0], old['extra']['events'][0]
# Ciclo 13: going morto fora do slim (chave ausente).
check('going' not in sev and len(sev['going_details']) == 3
      and sev['going_count'] == 3 and sev['i_am_going'] is True
      and len(oev['going']) == 3,
      'Fase A/B evento sem duplicacao, contagem igual')
check(slim['extra']['polls'][0]['votes'] == [0, 2]
      and slim['extra']['polls'][0]['my_vote'] == 1
      and old['extra']['polls'][0]['votes'] == [0, 2],
      'Fase B enquete em lote, votos iguais')
swar = slim['extra']['war_history'][0]
# Ciclo 12: slim projeta war_history p/ {id, opponent, score,
# opponent_score} (messages/member_stats/mvp mortos removidos).
check(swar['opponent']['name'] == 'Clube Rival3'
      and swar['score'] == 2 and swar['opponent_score'] == 1
      and set(swar) == {'id', 'opponent', 'score',
                        'opponent_score'},
      f'Fase B historico de guerra leve ({swar["opponent"]})')
check('mvp' in old['extra']['war_history'][0]
      and old['extra']['war_history'][0]['score'] == 2,
      'aba antiga: historico completo como antes')
page2 = leader.get(
    f'/clubs/{club_id}?members_limit=50&members_offset=50').get_json()
check([m['username'] for m in page2['extra']['members_stats']]
      == [m['username'] for m in page2['members']]
      and len(page2['members']) == 6,
      'Fase A janela acompanha offset (mostrar mais)')

visitor = register('clubvisit3')
vslim = visitor.get(f'/clubs/{club_id}?members_limit=50').get_json()
vold = visitor.get(f'/clubs/{club_id}').get_json()
check(vslim['extra']['members_stats'] == [],
      'Fase A nao-membro slim sem stats')
check(len(vold['extra']['members_stats']) == 56
      and vold['extra']['members_stats'][0]['games'] == 0,
      'aba antiga nao-membro: stats zeradas como antes')
check(vslim['extra']['current_war'] is None
      and vslim['extra']['war_history'] == []
      and vslim['extra']['polls'] == [],
      'nao-membro segue sem interno')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n - ')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
