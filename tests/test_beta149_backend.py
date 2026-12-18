"""Beta 149 (backend): presenca invisivel (500#263) e sessoes por
aparelho listaveis/revogaveis (500#29).

Antes: presenca era so o bool online sem opcao de aparecer offline
(clube ja nao mandava last_seen_at exato desde a Beta 141); e
auth_sessions nao guardava aparelho/IP/UA, entao nao havia como
listar nem revogar so o aparelho perdido (so sair de todos).
DATABASE_PATH=/tmp/b149back.db python3 tests/test_beta149_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


check("'0.9.0-beta.335'" in read('core', 'config.py'),
      'APP_VERSION beta.204 (integrador sobe)')

from core.db import presence_invisible_value  # noqa: E402
from core.auth_sessions import _device_label, _ip_hint  # noqa: E402

check([presence_invisible_value(v) for v in
       (None, False, 0, 0.0, '', b'', '0', b'0', 'false', ' nao ')]
      == [False] * 10
      and all(presence_invisible_value(v) for v in
              (True, 1, -1, 0.5, float('nan'), '1', b'1', 'true',
               'lixo', b'\xff\xfe', object())),
      'leitura do invisivel saneia bool/BLOB/lixo fail-closed (500#263)')
check(_device_label('Mozilla/5.0 (Linux; Android 14) AppleWebKit '
                    'Chrome/120 Mobile Safari/537') == 'Android · Chrome'
      and _device_label('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) '
                        'AppleWebKit Safari/604') == 'iPhone/iPad · Safari'
      and _device_label('Mozilla/5.0 (Windows NT 10.0) Chrome/120 '
                        'Safari/537 Edg/120') == 'Windows · Edge'
      and _device_label('') == '' and _device_label(None) == ''
      and _device_label(b'lixo') == '',
      'rotulo do aparelho grosseiro, sem UA cru (500#29)')
check(_ip_hint('189.10.20.30') == '189.10.20.x'
      and _ip_hint('2801:db8:abcd:1234::1') == '2801:db8:abcd:x'
      and _ip_hint('999.1.1.1') == '' and _ip_hint('lixo') == ''
      and _ip_hint(None) == '' and _ip_hint('') == '',
      'IP mascarado, fora do formato vira vazio (500#29)')

from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
alice = app.test_client()
bob = app.test_client()
carol = app.test_client()
UA_ANDROID = ('Mozilla/5.0 (Linux; Android 14; SM-S918B) '
              'AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36')
for client, name, ua, ip in (
        (alice, 'alice149', UA_ANDROID, '189.10.20.30'),
        (bob, 'bob149', 'Mozilla/5.0 (Windows NT 10.0) Firefox/121',
         '200.5.6.7'),
        (carol, 'carol149', '', '127.0.0.1')):
    check(client.post('/register', json={
        'username': name, 'password': 'senha-forte-149'},
        headers={'User-Agent': ua},
        environ_base={'REMOTE_ADDR': ip}).status_code == 200,
        f'registro {name}')
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def q(sql, params=()):
    return db.execute(sql, params).fetchall()


for name in ('alice149', 'bob149', 'carol149'):
    ex("UPDATE users SET google_sub=? WHERE username=?", (f'sub-{name}', name))
    ex("INSERT INTO user_presence (username) VALUES (?)", (name,))
ex("INSERT INTO friend_requests (sender, recipient, status) "
   "VALUES ('alice149', 'bob149', 'accepted')")
ex("INSERT INTO clubs (name, leader, privacy) "
   "VALUES ('Clube149', 'alice149', 'public')")
club_id = q("SELECT id FROM clubs WHERE name='Clube149'")[0]['id']
for name, role in (('alice149', 'leader'), ('bob149', 'member')):
    ex("INSERT INTO club_members (club_id, username, role) VALUES (?, ?, ?)",
       (club_id, name, role))


def alice_online_everywhere():
    ranking = bob.get('/ranking/online').get_json()['ranking']
    search = bob.get('/users/search?query=alice149').get_json()['users']
    friends = bob.get('/friends').get_json()['friend_details']
    profile = bob.get('/players/alice149').get_json()
    club = bob.get(f'/clubs/{club_id}').get_json()
    members = club['extra']['members_stats']
    return {
        'ranking': [r for r in ranking
                    if r['username'] == 'alice149'][0]['online'],
        'search': [u for u in search
                   if u['username'] == 'alice149'][0]['online'],
        'friends': [f for f in friends
                    if f['username'] == 'alice149'][0]['online'],
        'profile': profile['online'],
        'club': [m for m in members
                 if m['username'] == 'alice149'][0]['online'],
    }


# --- 500#263: presenca invisivel ---------------------------------------
anon = app.test_client()
check(anon.get('/presence/invisible').status_code == 401,
      'invisivel exige autenticacao (hook global responde antes)')
check(alice.get('/presence/invisible').get_json() == {'invisible': False},
      'padrao aparece online (500#263)')
for body in ({'invisible': 1}, {'invisible': 'true'}, {},
             {'invisible': True, 'x': 1}):
    r = alice.post('/presence/invisible', json=body)
    check(r.status_code == 400
          and r.get_json().get('error_code') == 'invalid_data',
          f'corpo invalido recusado sem gravar: {body!r}')
check(all(alice_online_everywhere().values()),
      'visivel: online em ranking/busca/amigos/perfil/clube')

r = bob.post('/challenges/direct', json={'recipient': 'alice149'})
check(r.status_code == 200, 'desafio passa com invisivel desligado')
pending_id = r.get_json()['challenge_id']
r = alice.post('/presence/invisible', json={'invisible': True})
check(r.status_code == 200 and r.get_json().get('invisible') is True
      and alice.get('/presence/invisible').get_json() == {'invisible': True},
      'ligar invisivel persiste (500#263)')
check(q("SELECT status FROM direct_challenges WHERE id=?",
        (pending_id,))[0]['status'] == 'expired',
      'ligar invisivel expira convite pendente recebido (500#263)')
check(not any(alice_online_everywhere().values()),
      'invisivel: offline em ranking/busca/amigos/perfil/clube (500#263)')
r_inv = bob.post('/challenges/direct', json={'recipient': 'alice149'})
r_off = bob.post('/challenges/direct', json={'recipient': 'ninguem149'})
# Beta 298: amigo invisivel RECEBE convite persistente (presenca
# nao e portao); invisibilidade segue sem revelar online em
# ranking/busca/perfil (check acima).
check(r_inv.status_code == 200 and r_off.status_code == 404,
      'invisivel amigo recebe convite persistente (Beta 298)')
check(q("SELECT 1 FROM direct_challenges WHERE recipient='alice149' "
        "AND status='pending'"),
      'convite p/ invisivel criado')
bob.post('/challenges/direct/cancel', json={'challenge_id': r_inv.get_json()['challenge_id']})
# Partida ativa de amigo invisivel some da descoberta de espectador.
ex("INSERT INTO friend_requests (sender, recipient, status) "
   "VALUES ('alice149', 'carol149', 'accepted')")
ex("INSERT INTO games (id, white_user, black_user, creator_user, status, "
   "game_type, fen, turn, created_at, updated_at) VALUES "
   "('game149inv', 'alice149', 'bob149', 'alice149', 'active', 'pvp', "
   "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', 'white', "
   "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)")
active = carol.get('/friends/active_games').get_json()['games']
check(all(g['game_id'] != 'game149inv' for g in active),
      'partida ativa de invisivel fora da descoberta de espectador (500#263)')
for viewer, label in ((alice, 'participante invisivel'),
                      (bob, 'participante adversario')):
    seen = viewer.get('/friends/active_games').get_json()['games']
    check(any(g['game_id'] == 'game149inv' for g in seen),
          f'{label} segue vendo a propria partida')
ex("DELETE FROM games WHERE id='game149inv'")

check(alice.post('/presence/invisible',
                 json={'invisible': False}).status_code == 200,
      'desligar invisivel')
check(all(alice_online_everywhere().values()),
      'desligado: online de volta em todas as superficies')
r = bob.post('/challenges/direct', json={'recipient': 'alice149'})
check(r.status_code == 200, 'desafio volta a passar apos desligar')
bob.post('/challenges/direct/cancel',
         json={'challenge_id': r.get_json()['challenge_id']})

# Valor corrompido (BLOB lixo) nao expoe a presenca; rota regrava limpo.
ex("UPDATE users SET presence_invisible=? WHERE username='alice149'",
   (sqlite3.Binary(b'\xff\xfe'),))
check(alice.get('/presence/invisible').get_json() == {'invisible': True}
      and not any(alice_online_everywhere().values()),
      'BLOB lixo conta como invisivel em tudo (fail-closed, 500#263)')
alice.post('/presence/invisible', json={'invisible': False})
check(q("SELECT presence_invisible FROM users WHERE username='alice149'"
        )[0]['presence_invisible'] == 0,
      'rota regrava 0 limpo sobre o lixo')

# --- 500#29: sessoes por aparelho ---------------------------------------
check(anon.get('/account/sessions').status_code == 401,
      'lista de sessoes exige autenticacao')
sessions = alice.get('/account/sessions').get_json()['sessions']
check(len(sessions) == 1 and sessions[0]['current'] is True
      and sessions[0]['device'] == 'Android · Chrome'
      and sessions[0]['ip_hint'] == '189.10.20.x'
      and sessions[0]['created_at'] and sessions[0]['expires_at'],
      f'sessao do cadastro lista aparelho/IP mascarado/datas: {sessions!r}')
check(all(set(s) == {'id', 'device', 'ip_hint', 'created_at',
                     'last_used_at', 'expires_at', 'current'}
          for s in sessions),
      'payload sem token/hash/family/UA cru (500#29)')
raw = q("SELECT token_hash, family_id, device_label, ip_hint "
        "FROM auth_sessions WHERE username='alice149'")
check(len(raw) == 1 and raw[0]['device_label'] == 'Android · Chrome'
      and raw[0]['ip_hint'] == '189.10.20.x'
      and UA_ANDROID not in str(dict(raw[0])),
      'banco guarda rotulo e IP mascarado, nunca UA/IP crus (500#29)')

# Segundo aparelho da alice (login novo) + sessao legada sem familia.
alice2 = app.test_client()
check(alice2.post('/login', json={'username': 'alice149',
                                  'password': 'senha-forte-149'},
                  headers={'User-Agent': 'Mozilla/5.0 (iPhone; CPU '
                                         'iPhone OS 17_0) Safari/604'},
                  environ_base={'REMOTE_ADDR': '177.1.2.3'}
                  ).status_code == 200, 'login no segundo aparelho')
ex("INSERT INTO auth_sessions (token_hash, username, created_at, "
   "expires_at, last_used_at, family_id) VALUES "
   "('legado149hash', 'alice149', '2026-01-01 00:00:00', "
   "datetime('now', '+10 days'), '2026-01-02 00:00:00', NULL)")
ex("INSERT INTO auth_sessions (token_hash, username, created_at, "
   "expires_at, last_used_at, family_id, device_label) VALUES "
   "('vencido149hash', 'alice149', '2025-01-01 00:00:00', "
   "'2025-02-01 00:00:00', '2025-01-02 00:00:00', 'famvencida149', "
   "'Windows · Chrome')")
sessions = alice.get('/account/sessions').get_json()['sessions']
devices = sorted(s['device'] for s in sessions)
check(len(sessions) == 3
      and devices == ['', 'Android · Chrome', 'iPhone/iPad · Safari']
      and sum(1 for s in sessions if s['current']) == 1,
      f'tres aparelhos (legado incluso, vencido fora): {sessions!r}')
iphone = [s for s in sessions if s['device'] == 'iPhone/iPad · Safari'][0]
legacy = [s for s in sessions if s['device'] == ''][0]

# Revogar aparelho alheio/inexistente: mesmo 404, nada cai.
bob_sessions = bob.get('/account/sessions').get_json()['sessions']
r_alheia = alice.post('/account/sessions/revoke',
                      json={'id': bob_sessions[0]['id']})
r_fake = alice.post('/account/sessions/revoke',
                    json={'id': '0' * 24})
check(r_alheia.status_code == 404 and r_fake.status_code == 404
      and r_alheia.get_json() == r_fake.get_json(),
      'sessao de outra conta = 404 indistinto de inexistente (500#29)')
check(len(bob.get('/account/sessions').get_json()['sessions']) == 1,
      'revogacao alheia nao derrubou nada')
for body in ({}, {'id': 123}, {'id': iphone['id'], 'x': 1}):
    check(alice.post('/account/sessions/revoke',
                     json=body).status_code == 400,
          f'corpo invalido recusado sem revogar: {body!r}')

# Revogar o iPhone: so ele cai, este aparelho segue logado.
r = alice.post('/account/sessions/revoke', json={'id': iphone['id']})
check(r.status_code == 200
      and r.get_json() == {'success': True, 'revoked_current': False},
      'revogar outro aparelho (500#29)')
check(alice2.get('/account/sessions').status_code == 401
      or alice2.get('/auth/me').status_code == 401,
      'aparelho revogado nao autentica mais')
check(alice.get('/account/sessions').status_code == 200,
      'este aparelho segue logado apos revogar o outro')
check(not q("SELECT 1 FROM auth_sessions WHERE username='alice149' "
            "AND device_label='iPhone/iPad · Safari'"),
      'familia revogada saiu do banco (predecessor incluso)')
r = alice.post('/account/sessions/revoke', json={'id': iphone['id']})
check(r.status_code == 404, 'revogar de novo e 404 (idempotente no efeito)')

# Linha corrompida (datas lixo, rotulo BLOB) lista sem derrubar nem
# vazar texto cru, e revoga pelo identificador como as outras.
ex("INSERT INTO auth_sessions (token_hash, username, created_at, "
   "expires_at, last_used_at, family_id, device_label, ip_hint) VALUES "
   "('lixo149hash', 'alice149', 'lixo', datetime('now', '+10 days'), "
   "'tambem-lixo', 'famlixo149', ?, ?)",
   (sqlite3.Binary(b'\xff\xfe'), sqlite3.Binary(b'\x00\x01')))
sessions = alice.get('/account/sessions').get_json()['sessions']
corrupt = [s for s in sessions if s['created_at'] == '']
check(len(corrupt) == 1 and corrupt[0]['last_used_at'] == ''
      and corrupt[0]['device'] == '' and corrupt[0]['ip_hint'] == ''
      and corrupt[0]['expires_at'],
      f'sessao corrompida lista saneada: {corrupt!r}')
check(alice.post('/account/sessions/revoke',
                 json={'id': corrupt[0]['id']}).status_code == 200,
      'sessao corrompida revoga sem 500')

# Revogar a legada e depois a propria: encerra a sessao na hora.
check(alice.post('/account/sessions/revoke',
                 json={'id': legacy['id']}).status_code == 200,
      'sessao legada sem familia revoga individual (500#29)')
mine = alice.get('/account/sessions').get_json()['sessions']
check(len(mine) == 1 and mine[0]['current'] is True,
      'restou so a sessao deste aparelho')
r = alice.post('/account/sessions/revoke', json={'id': mine[0]['id']})
check(r.status_code == 200
      and r.get_json().get('revoked_current') is True,
      'revogar o proprio aparelho avisa revoked_current')
check(alice.get('/account/sessions').status_code == 401,
      'sessao propria encerrada na hora')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
