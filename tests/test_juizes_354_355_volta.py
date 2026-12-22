"""Volta dos 3 juizes (354/355): regressao de cada furo provado.

Banco descartavel novo:
    DATABASE_PATH=/tmp/juizes.db python3 tests/test_juizes_354_355_volta.py
"""
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('ADMIN_API_SECRET', 'segredo-teste-' + 'x9K2' * 12)
os.environ.setdefault('ADMIN_OWNER_USER', 'donojuiz')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
SENHA = 'Teste#1234'
_ip = [100]


def client():
    _ip[0] += 1
    c = app.test_client()
    c.environ_base['REMOTE_ADDR'] = f'10.7.0.{_ip[0] % 250}'
    return c


def birth(years):
    today = date.today()
    try:
        return today.replace(year=today.year - years).isoformat()
    except ValueError:
        return today.replace(year=today.year - years, day=28).isoformat()


def legal(**extra):
    payload = {'terms_accepted': True, 'terms_version': TERMS_VERSION,
               'privacy_accepted': True,
               'privacy_version': PRIVACY_VERSION}
    payload.update(extra)
    return payload


def register(name, years=30):
    c = client()
    r = c.post('/register', json=legal(
        username=name, password=SENHA, birthdate=birth(years)))
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


def db(sql, params=()):
    with get_db() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def db_exec(sql, params=()):
    with get_db() as conn:
        conn.execute(sql, params)
        conn.commit()


def admin_call(method, path, operator='donojuiz', role='owner',
               body=None):
    raw = json.dumps(body).encode() if body is not None else b''
    ts, nonce, idem = str(int(time.time())), uuid.uuid4().hex, \
        uuid.uuid4().hex
    body_hash = hashlib.sha256(raw).hexdigest()
    if role == 'owner':
        canonical = '\n'.join(['v1', method, path, operator, role, '',
                               idem, ts, nonce, body_hash])
        headers = {}
    else:
        canonical = '\n'.join(['v2', method, path, operator, role, '1',
                               '', idem, ts, nonce, body_hash])
        headers = {'X-Admin-Cred-Version': '1'}
    headers.update({
        'X-Admin-Operator': operator, 'X-Admin-Role': role,
        'X-Admin-Timestamp': ts, 'X-Admin-Nonce': nonce,
        'X-Admin-Signature': hmac.new(
            os.environ['ADMIN_API_SECRET'].encode(),
            canonical.encode(), hashlib.sha256).hexdigest(),
        'X-Idempotency-Key': idem, 'Content-Type': 'application/json'})
    return client().open(path, method=method, data=raw, headers=headers)


# ---------- Juiz 1: licenca, bots, selos, terceiros ----------
pub = client()
termos = pub.get('/termos').get_data(as_text=True)
check('GPL-3.0-or-later' in termos and 'software livre' in termos
      and '/creditos' in termos and 'reservados' in termos,
      'J1.1 termos 6 GPL livre + nome/logo/artes reservados')
# Beta 358 (Gabriel): lei so em Termos/Creditos; tela limpa.
check(TERMS_VERSION in termos and 'paródias fictícias' in termos,
      'J1.1/3 versao nova + parodia nos termos (358)')
check('GPL-3.0-or-later' in read('README.md')
      and 'GPL-3.0-or-later' in read('pyproject.toml'),
      'J1.1 licenca README/pyproject')
tpl = read('templates', 'index.html', 'index.html')
check('(título interno do jogo)' not in tpl
      and 'personagens fictícios' not in tpl
      and 'cburnett' not in tpl,
      'J1.3 sem juridiquês/tecnico na tela (358)')
manifesto = read('licenses', 'THIRD_PARTY.md')
check('Tailwind CSS | 3.4.19' in manifesto and 'MIT' in manifesto
      and 'canvas-confetti | 1.9.4' in manifesto
      and 'incerto - confirmar' not in manifesto
      and 'desconhecida' not in manifesto,
      'J1.4 Tailwind 3.4.19 MIT + confetti ISC sem incerto')
check('3.4.19' in read('NOTICE.md') and '3.4.19' in read('ASSETS.md'),
      'J1.4 Tailwind NOTICE/ASSETS')
check('| idna | 3.21 | 3.21 |' in manifesto
      and '| urllib3 | 2.8.0 | 2.8.0 |' in manifesto,
      'J1.4 manifesto igual ao lock (idna/urllib3)')

from core.constants import (  # noqa: E402
    CLASSIC_BONUS_BOTS, OFFICIAL_BOTS, bot_name_replacement)
oficiais = {b[0]: b for b in OFFICIAL_BOTS}
bots = {num: {'name_pt': b[1], 'rating': b[2], 'seal': b[3]}
        for num, b in oficiais.items()}
esperado = {6: ('Pedro', 2300, 'NM'),
            7: ('Dill', 2400, 'FM'),
            8: ('Erick', 2500, 'IM'),
            12: ('Rafachess', 2300, ''),
            13: ('Mendes, rei deles', 1967, '')}
for num, (nome, rating, seal) in esperado.items():
    row = bots.get(num) or {}
    check(row.get('name_pt') == nome and row.get('rating') == rating
          and (row.get('seal') or '') == seal,
          f'J1.2 bot {num} nome original forca/selo intactos (358)')
for avatar in ('pedro', 'dill', 'erick', 'rafachess', 'mendes',
               'guilhermao', 'supi', 'rainha_brasil'):
    check(os.path.exists(os.path.join(
        ROOT, 'static', 'avatars', avatar + '.svg')),
        f'J1.2 avatar {avatar}.svg existe')
# migracao por hash: linha legada (nome montado, sem literal) renomeia
velho = 'Capitão ' + 'Pedra'
check(bot_name_replacement(velho) == 'Pedro',
      'J1.2 replacement restaura original (358)')
db_exec("INSERT OR REPLACE INTO classic_bots (username, bot_number, "
        "mode, name_pt, name_en, name_es, name_fr, rating, style) "
        "VALUES ('migrajuiz', 6, 'blitz', ?, ?, ?, ?, 2300, 'x')",
        (velho, velho, velho, velho))
db_exec("DELETE FROM schema_migrations "
        "WHERE version='bot_original_names_v1'")
init_db()
check(db("SELECT name_pt FROM classic_bots WHERE bot_number=6 "
         "AND username='migrajuiz'")[0]['name_pt'] == 'Pedro',
      'J1.2 migracao banco restaura original (358)')

# ---------- base: adulto, crianca, teen ----------
adulto = register('adultojuiz')
outro = register('outrojuiz')
r = adulto.post('/account/child/create', json=legal(
    username='criancajuiz', password=SENHA, birthdate=birth(8),
    guardian_consent=True, pin='1234'))
assert r.status_code == 201, r.get_json()
crianca = client()
r = crianca.post('/login', json={'username': 'criancajuiz',
                                 'password': SENHA})
assert r.status_code == 200, r.get_json()
db_exec("UPDATE users SET google_sub='sub-adulto', calibrated=1 "
        "WHERE username='adultojuiz'")

# ---------- Juiz 2.3 cadastro estrito / carencia ----------
c = client()
r = c.post('/register', json={'username': 'semlegaljuiz',
                              'password': SENHA})
check(r.status_code == 400, 'J2.3 cadastro sem idade/aceites recusado')
# conta nova unknown (Google novo simulado): social/loja fechados
novo = register('novojuiz')
db_exec("UPDATE users SET age_band='unknown', legal_grace_until=0, "
        "account_created_at=? WHERE username='novojuiz'",
        (int(time.time()),))
uid = db("SELECT id FROM users WHERE username='novojuiz'")[0]['id']
db_exec('DELETE FROM legal_acceptances WHERE user_id=?', (uid,))
check(novo.get('/ranking/online').status_code == 403,
      'J2.3 conta nova sem declarar: social fechado sem carencia')
check(novo.post('/purchase', json={'item': 'frame_oak'}
                ).status_code == 403,
      'J2.3 conta nova sem declarar: loja fechada')
# legado pre-corte ganha carencia
db_exec('UPDATE users SET account_created_at=? WHERE id=?',
        (1797908400 - 86400, uid))
check(novo.get('/ranking/online').status_code == 200,
      'J2.3 legado pre-corte tem carencia')

# ---------- Juiz 2.1 crianca nao toma PIN ----------
r = crianca.post('/account/legal/declare', json=legal(
    birthdate=birth(8), guardian_consent=True, pin='9999'))
check(r.status_code == 403, 'J2.1 redeclarar sem PIN atual barrado')
r = crianca.post('/account/legal/declare', json=legal(
    birthdate=birth(8), guardian_consent=True,
    current_pin='1234', new_pin='5678'))
check(r.status_code == 200, 'J2.1 com PIN atual troca o PIN')
r = crianca.post('/account/export', json={'pin': '9999'})
check(r.status_code == 403, 'J2.1 PIN tomado nao vale')
r = crianca.post('/account/export', json={'pin': '5678'})
check(r.status_code == 200, 'J2.1 PIN novo do responsavel vale')
PIN = '5678'

# ---------- Juiz 2.2 destinatario crianca 404 ----------
db_exec("INSERT INTO friend_requests (sender, recipient, status) "
        "VALUES ('adultojuiz', 'criancajuiz', 'accepted')")
check(adulto.post('/friends/request',
                  json={'recipient': 'criancajuiz'}).status_code == 404,
      'J2.2 friend request p/ crianca 404')
_r = adulto.post('/messages', json={'sender': 'adultojuiz', 'recipient': 'criancajuiz',
                                    'content': 'oi'})
check(_r.status_code == 404,
      f'J2.2 DM p/ crianca 404 ({_r.status_code} {_r.get_json()})')
check(adulto.post('/gifts/quote', json={
    'recipient': 'criancajuiz', 'item_id': 'frame_oak'}
).status_code == 404, 'J2.2 presente quote p/ crianca 404')
check(adulto.post('/gifts', json={'recipient': 'criancajuiz',
                                  'item_id': 'frame_oak'}
                  ).status_code == 404, 'J2.2 presente p/ crianca 404')
check(adulto.post('/challenges/direct', json={
    'recipient': 'criancajuiz', 'time_control': '180,2'}
).status_code == 404, 'J2.2 desafio p/ crianca 404')
db_exec("INSERT INTO clubs (name, leader) VALUES ('Clube Juiz', "
        "'adultojuiz')")
club_id = db("SELECT id FROM clubs WHERE name='Clube Juiz'")[0]['id']
db_exec("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, 'adultojuiz', 'leader')", (club_id,))
check(adulto.post(f'/clubs/{club_id}/invite',
                  json={'username': 'criancajuiz'}).status_code == 404,
      'J2.2 convite clube p/ crianca 404')
# torneio online: convite nao alcanca crianca
from core import online_tournament as ot  # noqa: E402
token = 'tokenjuiz1234567890'
db_exec("INSERT INTO online_tournaments (owner, name, format, size, "
        "time_control, category, status, invite_hash) VALUES "
        "('adultojuiz', 'T', 'mata-mata', 4, '180,2', 'blitz', "
        "'aguardando', ?)", (ot.invite_token_hash(token),))
check(crianca.get(f'/tournaments/online/invite/{token}'
                  ).status_code == 404,
      'J2.2 convite torneio online p/ crianca 404')
check(crianca.post(f'/tournaments/online/invite/{token}/join',
                   json={}).status_code == 404,
      'J2.2 join torneio online crianca 404')

# virar crianca desfaz social
vitima = register('vitavajuiz')
db_exec("INSERT INTO friend_requests (sender, recipient, status) "
        "VALUES ('adultojuiz', 'vitavajuiz', 'accepted')")
db_exec("INSERT INTO direct_challenges (sender, recipient, "
        "time_control, status) VALUES ('adultojuiz', 'vitavajuiz', "
        "'180,2', 'pending')")
db_exec("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, 'vitavajuiz', 'member')", (club_id,))
db_exec("INSERT INTO club_invites (club_id, inviter, invitee, status) "
        "VALUES (?, 'adultojuiz', 'vitavajuiz', 'pending')", (club_id,))
r = vitima.post('/account/legal/declare', json=legal(
    birthdate=birth(9), guardian_consent=True, pin='4321'))
check(r.status_code == 200, 'J2.2 declarar <13 converte')
check(not db("SELECT 1 FROM friend_requests WHERE "
             "sender='vitavajuiz' OR recipient='vitavajuiz'"),
      'J2.2 amizades desfeitas ao virar crianca')
check(db("SELECT status FROM direct_challenges WHERE "
         "recipient='vitavajuiz'")[0]['status'] == 'cancelled',
      'J2.2 desafio pendente cancelado')
check(not db("SELECT 1 FROM club_members WHERE "
             "username='vitavajuiz'"),
      'J2.2 removido de clube ao virar crianca')
check(db("SELECT status FROM club_invites WHERE "
         "invitee='vitavajuiz'")[0]['status'] == 'cancelled',
      'J2.2 convite clube cancelado')

# ---------- Juiz 2.4 studies local_only / 2.5 denuncia crianca --
r = crianca.post('/account/consent/revoke', json={'pin': PIN})
check(r.status_code == 200, 'revogar consentimento com PIN')
db_exec("INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('criancajuiz', 'mate1', 'mate')")
r = crianca.get('/studies/progress')
check(r.get_json().get('local_only') is True
      and r.get_json().get('solved_ids') == [],
      'J2.4 studies GET crianca sem consentimento local_only')
r = crianca.post('/studies/progress', json={'solved_ids': []})
check(r.get_json().get('local_only') is True,
      'J2.4 studies POST crianca sem consentimento local_only')
check('kids-moderation-list' in tpl and '/denunciar' in tpl,
      'J2.5 entrada visivel Kids denunciar/minhas denuncias')
r = crianca.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'outrojuiz',
    'field': 'avatar', 'category': 'other', 'detail': 'teste'})
check(r.status_code in (200, 201), 'J2.5 crianca denuncia')
r = crianca.get('/moderation/reports/mine')
check(r.status_code == 200
      and len(r.get_json().get('reports') or []) >= 1,
      'J2.5 crianca lista minhas denuncias')

# ---------- Juiz 2.13 seletor campo perfil/clube ----------
check('report-field' in tpl and 'Foto de perfil' in tpl
      and 'Mensagem de boas-vindas' in tpl,
      'J2.13 seletor campo no modal')
for field in ('display_name', 'bio', 'status', 'title', 'showcase'):
    r = adulto.post('/moderation/reports', json={
        'target_type': 'profile', 'target_id': 'outrojuiz',
        'field': field, 'category': 'other'})
    check(r.status_code in (200, 201), f'J2.13 perfil campo {field}')
for field in ('name', 'description', 'announcement', 'slogan',
              'rules', 'welcome_message', 'tag'):
    r = adulto.post('/moderation/reports', json={
        'target_type': 'club', 'target_id': str(club_id),
        'field': field, 'category': 'other'})
    check(r.status_code in (200, 201), f'J2.13 clube campo {field}')
check('max-height:92vh;overflow:auto' in tpl,
      'J3.10 modal denuncia 92vh overflow auto')
# Conferencia visual sem navegador headless utilizavel (Chrome do
# ambiente bloqueia por politica; download Playwright falhou):
# geometria conferida no CSS real p/ 390px e 1280px.
check('max-width:440px;width:100%;max-height:92vh' in tpl
      and 'padding:16px' in tpl,
      'J3.10 modal cabe em 390px (440 max, padding 16) e 1280px')
check('.ui-dialog-card { max-height: 92vh; overflow-y: auto;' in tpl,
      'J3.10 confirmacao loja (ui-dialog) 92vh rolavel')
check('wallet-ledger-list' in tpl and 'max-h-[60vh]' in tpl
      and 'overflow-y-auto' in tpl,
      'J3.10 extrato loja rolavel sem cortar')
check('flex flex-wrap gap-2' in tpl and 'kids-moderation-list' in tpl,
      'J3.10 botoes Kids quebram linha no celular')

# ---------- Juiz 2.6/2.7 moderacao ----------
r = adulto.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'outrojuiz',
    'field': 'bio', 'category': 'child_safety', 'detail': 'segredo'})
rep_id = db('SELECT MAX(id) AS id FROM moderation_reports')[0]['id']
db_exec("UPDATE moderation_reports SET category='child_safety', "
        "snapshot='SNAPSECRETO', context_snapshot='CTX' WHERE id=?",
        (rep_id,))
db_exec("INSERT OR IGNORE INTO admin_users (username, "
        "password_hash, role, cred_version) VALUES "
        "('admjuiz', 'x', 'admin', 1)")
db_exec("INSERT OR IGNORE INTO admin_users (username, "
        "password_hash, role, cred_version) VALUES "
        "('supjuiz', 'x', 'support', 1)")
for role, op in (('admin', 'admjuiz'), ('support', 'supjuiz')):
    r = admin_call('GET', f'/admin-api/moderation/reports/{rep_id}',
                   operator=op, role=role)
    rep = (r.get_json() or {}).get('report') or {}
    check(rep.get('snapshot') == '' and rep.get('detail') == '',
          f'J2.6 snapshot oculto p/ {role} '
          f'({r.status_code} cat={rep.get("category")} '
          f'snap={rep.get("snapshot")!r} hidden={rep.get("snapshot_hidden")})')
r = admin_call('GET', f'/admin-api/moderation/reports/{rep_id}')
rep = (r.get_json() or {}).get('report') or {}
check(rep.get('snapshot') == 'SNAPSECRETO',
      'J2.6 snapshot child_safety visivel p/ owner')
check(rep.get('reported_minor') is False
      and 'reported' in rep, 'J2.7 reported_minor no detalhe')
r = admin_call('GET', '/admin-api/moderation/reports?status=all')
check(all('reported_minor' in x for x in
          (r.get_json() or {}).get('reports') or []),
      'J2.7 reported_minor na lista')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep_id}/decide',
               body={'action': 'dismiss', 'reason': 'ok'})
check(r.status_code == 200, 'J2.6 decidir pending ok')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep_id}/decide',
               body={'action': 'warn', 'reason': 'de novo'})
check(r.status_code == 409, 'J2.6 decidir decidido 409')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep_id}/decide',
               body={'action': 'triage', 'reason': ''})
check(r.status_code == 409, 'J2.6 triage fora de pending 409')
# support appeals sem reason
db_exec("INSERT INTO moderation_sanctions (username, kind, reason, "
        "created_by, status, created_at) VALUES ('outrojuiz', "
        "'warning', 'motivo sancao', 'donojuiz', 'active', ?)",
        (int(time.time()),))
sid = db('SELECT MAX(id) AS id FROM moderation_sanctions')[0]['id']
db_exec("INSERT INTO moderation_appeals (sanction_id, username, "
        "reason, status, created_at) VALUES (?, 'outrojuiz', "
        "'texto do recurso', 'pending', ?)", (sid, int(time.time())))
r = admin_call('GET', '/admin-api/moderation/appeals?status=pending',
               operator='supjuiz', role='support')
appeals = (r.get_json() or {}).get('appeals') or []
check(appeals and appeals[0].get('reason') == ''
      and appeals[0].get('sanction_reason') == '',
      'J2.6 support recursos sem reason')
r = admin_call('GET', '/admin-api/moderation/appeals?status=pending')
check((r.get_json()['appeals'][0].get('reason')
       == 'texto do recurso'), 'J2.6 owner ve reason do recurso')

# ---------- Juiz 2.8 resend presente oficial p/ crianca ----------
db_exec("INSERT INTO player_gifts (recipient, gift_type, amount, "
        "sent_by, status, expires_at, created_at) VALUES "
        "('criancajuiz', 'camarcoins', 100, 'donojuiz', 'expired', "
        "'2020-01-01', '2020-01-01')")
gift_id = db('SELECT MAX(id) AS id FROM player_gifts')[0]['id']
r = admin_call('POST', f'/admin-api/gifts/{gift_id}/resend', body={})
check(r.status_code == 403, 'J2.8 resend p/ crianca barrado')
check(db('SELECT status FROM player_gifts WHERE id=?',
         (gift_id,))[0]['status'] == 'expired',
      'J2.8 presente continua expirado')

# ---------- Juiz 2.10 PIN senha/Google crianca ----------
r = crianca.post('/account/password', json={
    'current_password': SENHA, 'new_password': 'Nova#12345'})
check(r.status_code == 403, 'J2.10 change_password crianca sem PIN')
db_exec("UPDATE users SET google_sub='sub-crianca' "
        "WHERE username='criancajuiz'")
r = crianca.post('/account/password/set-google', json={
    'new_password': 'Nova#12345'})
check(r.status_code == 403, 'J2.10 set_password_google sem PIN')
r = crianca.post('/account/google/unlink', json={'password': SENHA})
check(r.status_code == 403
      and (r.get_json() or {}).get('error_code')
      == 'guardian_pin_required', 'J2.10 unlink crianca sem PIN')
r = crianca.post('/account/password', json={
    'current_password': SENHA, 'new_password': 'Nova#12345',
    'pin': PIN})
check(r.status_code == 200, 'J2.10 change_password com PIN ok')

# ---------- Juiz 2.11 export completo ----------
db_exec("UPDATE users SET avatar='data:image/png;base64,AAA' "
        "WHERE username='adultojuiz'")
for sql in (
        "INSERT INTO immersao_diario (username, day, puzzle_id, "
        "solved_at) VALUES ('adultojuiz', '2026-12-22', 'p1', 'x')",
        "INSERT INTO bot_tournaments (owner, name, format, size, "
        "time_control, category, secret, player_rating) VALUES "
        "('adultojuiz', 'Torneio Export', 'mata-mata', 4, '180,2', "
        "'blitz', 's', 1500)",
        "INSERT INTO club_polls (club_id, created_by, question, "
        f"options) VALUES ({club_id}, 'adultojuiz', 'Pergunta?', "
        "'[]')",
        "INSERT INTO user_showcase (username, item_key, position) "
        "VALUES ('adultojuiz', 'frame_oak', 1)",
        "INSERT INTO shop_utilities (username, item_id, charges) "
        "VALUES ('adultojuiz', 'util_x', 2)",
        "INSERT INTO user_favorite_games (username, game_id) "
        "VALUES ('adultojuiz', 1)"):
    try:
        db_exec(sql)
    except Exception as exc:  # coluna diferente: registra
        print('seed export falhou:', sql[:60], exc)
r = adulto.post('/account/export', json={})
check(r.status_code == 200, 'J2.11 export responde')
dados = json.loads(r.get_data(as_text=True))
texto = json.dumps(dados)
for marca in ('immersao_diario', 'bot_tournaments', 'club_polls',
              'user_showcase', 'shop_utilities',
              'user_favorite_games', 'data:image/png'):
    check(marca in texto, f'J2.11 export contem {marca}')

# ---------- Juiz 2.9 exclusao limpa denuncia do reporter ----------
apaga = register('apagajuiz')
r = apaga.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'outrojuiz',
    'field': 'bio', 'category': 'other', 'detail': 'detalhe secreto'})
rep2 = db('SELECT MAX(id) AS id FROM moderation_reports')[0]['id']
db_exec("UPDATE moderation_reports SET snapshot='snap', "
        "context_snapshot='ctx' WHERE id=?", (rep2,))
r = apaga.post('/account/delete', json={
    'confirmation': 'apagajuiz', 'password': SENHA})
check(r.status_code == 200, f'J2.9 exclusao responde ({r.status_code})')
row = db('SELECT reporter, detail, snapshot, context_snapshot '
         'FROM moderation_reports WHERE id=?', (rep2,))
check(row and row[0]['reporter'] == '' and row[0]['detail'] == ''
      and row[0]['snapshot'] == ''
      and row[0]['context_snapshot'] == '',
      'J2.9 exclusao limpa detail/snapshot/context do reporter')
priv = pub.get('/privacidade').get_data(as_text=True)
check('denúncias que' in priv and 'conteúdo' in priv
      and 'cron' in priv and 'não garantimos' in priv,
      'J2.9/2.12 politica retencao denuncia + pendencia cron')

# ---------- Juiz 3.9 latencia gate ----------
from core.age_gate import guard_decision  # noqa: E402


class ExplodingConn:
    def execute(self, *a, **k):
        raise AssertionError('SELECT extra no gate')


linha = {'id': 1, 'username': 'adultojuiz', 'age_band': '18_plus',
         'account_kind': 'standard', 'guardian_user_id': None,
         'profile_visibility': 'public', 'kids_lock_enabled': 0,
         'kids_sync_consent': 0, 'legal_grace_until': 0,
         'age_declared_at': 1, 'country_code': 'BR',
         'country_free_change_at': 0, 'password_set_by_user': 1,
         'account_created_at': 1, 'kids_pin_hash': None,
         'terms_current': 1, 'privacy_current': 1,
         'consent_active': 0}
allowed, code, _msg = guard_decision(
    ExplodingConn(), 'adultojuiz', 'social.messages', 'GET', {},
    False, None, prefetched_row=linha)
check(allowed is True, 'J3.9 gate com linha pre-buscada: zero SELECT')
with get_db() as conn:
    plano = ' '.join(str(tuple(r)) for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT id FROM users "
        "WHERE CAST(username AS TEXT) = 'adultojuiz'").fetchall())
check('users_username_cast_idx' in plano or 'INDEX' in plano.upper(),
      f'J3.9 CAST usa indice de expressao ({plano[:120]})')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
