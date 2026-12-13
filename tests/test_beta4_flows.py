"""Fluxos completos da beta 4: conta, loja, social, clube e partida.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta4.db python3 tests/test_beta4_flows.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-beta4-123'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    response = client.post('/register', json={'username': name, 'password': PASSWORD})
    check(response.status_code == 200, f'registra {name}')
    return client


alice = register('b4_alice')
bob = register('b4_bob')

# Login errado e certo, logout e sessão.
guest = app.test_client()
check(guest.post('/login', json={'username': 'b4_alice', 'password': 'errada123'}).status_code in (400, 401),
      'login com senha errada é recusado')
check(alice.get('/auth/me').status_code == 200, 'sessão reconhece a conta')

# Conta só com nome e senha: sem Google, sai e entra de novo com os dados salvos.
dave = register('b4_dave')
check(dave.post('/profile/bio', json={'bio': 'sem Google'}).status_code == 200, 'salva dado sem Google')
check(dave.post('/logout').status_code == 200, 'sai da conta sem Google')
limiter._requests.clear()
dave_again = app.test_client()
relogin = dave_again.post('/login', json={'username': 'B4_DAVE', 'password': PASSWORD})
relogin_data = relogin.get_json() or {}
check(relogin.status_code == 200 and relogin_data.get('google_linked') is False
      and relogin_data.get('bio') == 'sem Google' and relogin_data.get('rating') == 400,
      'nome e senha recuperam a conta e os dados sem Google')
check(dave_again.get('/auth/me').status_code == 200, 'sessão nova reconhece a conta sem Google')

# Configurações persistem (inclui exibir selo) sem apagar as outras.
check(alice.post('/profile/settings', json={'show_seal': True}).status_code == 200, 'salva exibir selo')
check(alice.post('/profile/settings', json={'colorblind_mode': True}).status_code == 200, 'salva daltonismo')
me = alice.get('/auth/me').get_json()
check(me.get('show_seal') is True and me.get('colorblind_mode') is True,
      'configurações parciais não apagam as outras')

# Perfil: nome, bio.
check(alice.post('/profile/name', json={'display_name': 'Alice Beta'}).status_code == 200, 'troca nome de exibição')
check(alice.post('/profile/bio', json={'bio': 'Jogo xadrez'}).status_code == 200, 'salva bio')

# Loja: compra, compra duplicada, equipar e desequipar só um slot.
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 100000, calibrated = 1 WHERE username = 'b4_alice'")
    conn.execute("UPDATE users SET calibrated = 1 WHERE username = 'b4_bob'")
limiter._requests.clear()
bought = alice.post('/purchase', json={'item': 'banner_pawn'})
check(bought.status_code == 200, 'compra capa')
check(alice.post('/purchase', json={'item': 'banner_pawn'}).status_code in (200, 400),
      'compra duplicada não quebra')
alice.post('/purchase', json={'item': 'frame_oak'})
check(alice.post('/profile/equip', json={'item': 'banner_pawn'}).status_code == 200, 'equipa capa')
check(alice.post('/profile/equip', json={'item': 'frame_oak'}).status_code == 200, 'equipa moldura')
unequipped = alice.post('/profile/equip', json={'item': '', 'slot': 'banner'}).get_json()
check(unequipped.get('active_banner') == '' and unequipped.get('active_frame') == 'frame_oak',
      'desequipar capa mantém a moldura')
check(alice.post('/profile/equip', json={'item': ''}).status_code == 400,
      'desequipar sem slot é recusado')

# Amigos, chat e presente.
limiter._requests.clear()
check(alice.post('/friends/request', json={'recipient': 'b4_bob'}).status_code == 200, 'envia pedido de amizade')
check(bob.post('/friends/respond', json={'sender': 'b4_alice', 'accept': True}).status_code == 200, 'aceita amizade')
msg_response = alice.post('/messages', json={'sender': 'b4_alice', 'recipient': 'b4_bob', 'content': 'oi'})
check(msg_response.status_code == 200, f"envia mensagem ({msg_response.status_code} {msg_response.get_json()})")
messages = bob.get('/messages?user=b4_bob&friend=b4_alice').get_json().get('messages', [])
check(any(m.get('content') == 'oi' for m in messages), 'amigo lê a mensagem')

# Força customizada não finge ser bot oficial com selo.
limiter._requests.clear()
custom = alice.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 11, 'bot_rating': 500,
}).get_json()
check(custom.get('success') and not custom.get('bot_seal') and custom.get('bot_number') == 0,
      'slider alterado vira bot personalizado sem selo')
if custom.get('game_id'):
    alice.post(f"/game/{custom['game_id']}/abort", json={})

# Takeback contra bot marca partida assistida.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, history, fen, turn, time_initial, time_increment, white_time, black_time, last_move_time) "
        "VALUES ('b4-takeback', 'b4_alice', 'Bot: Teste', 'b4_alice', 'bot', 'active', "
        "'[{\"uci\":\"e2e4\",\"san\":\"e4\",\"turn\":\"w\"},{\"uci\":\"e7e5\",\"san\":\"e5\",\"turn\":\"b\"}]', "
        "'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2', 'w', 180, 2, 180, 180, strftime('%s','now'))"
    )
limiter._requests.clear()
taken = alice.post('/game/b4-takeback/takeback', json={}).get_json()
check(taken.get('success') and taken.get('assisted') is True, 'voltar lance marca assistida')
with get_db() as conn:
    assisted = conn.execute("SELECT assisted FROM games WHERE id = 'b4-takeback'").fetchone()['assisted']
check(assisted == 1, 'assistida persiste no banco (sem recompensas)')

# Desafio de clube aceito aparece nas notificações do criador.
with get_db() as conn:
    conn.execute("INSERT INTO clubs (name, leader) VALUES ('Clube B4', 'b4_alice')")
    club_id = conn.execute("SELECT id FROM clubs WHERE name = 'Clube B4'").fetchone()['id']
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, 'b4_alice', 'leader')", (club_id,))
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, 'b4_bob', 'member')", (club_id,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type, status, history) "
        "VALUES ('b4-club-game', 'b4_alice', 'b4_bob', 'b4_alice', 'pvp', 'active', '[]')"
    )
    conn.execute(
        "INSERT INTO club_challenges (club_id, creator, time_control, mode, status, game_id) "
        "VALUES (?, 'b4_alice', '180,2', 'ranked', 'accepted', 'b4-club-game')", (club_id,)
    )
limiter._requests.clear()
notes = alice.get('/notifications').get_json()
check(any(entry.get('game_id') == 'b4-club-game' for entry in notes.get('club_games', [])),
      'criador é avisado do desafio de clube aceito')
check(notes.get('club_games') is not None and alice.get('/notifications').headers.get('Cache-Control') == 'no-store',
      'API responde sem cache')

# Reset e exclusão de conta.
carol = register('b4_carol')
limiter._requests.clear()
reset = carol.post('/account/reset', json={'password': PASSWORD, 'confirmation': 'RESET_ACCOUNT'})
check(reset.status_code in (200, 400), 'reset responde sem quebrar')
limiter._requests.clear()
carol.post('/login', json={'username': 'b4_carol', 'password': PASSWORD})
limiter._requests.clear()
deleted = carol.post('/account/delete', json={'password': PASSWORD, 'confirmation': 'b4_carol'})
check(deleted.status_code == 200, f"exclui a conta ({deleted.status_code} {deleted.get_json()})")
check(app.test_client().post('/login', json={'username': 'b4_carol', 'password': PASSWORD}).status_code in (400, 401),
      'conta excluída não loga mais')

# Foto de perfil (PNG pequeno válido) e código ADM uma única vez.
import base64 as _b64
_png = _b64.b64encode(bytes.fromhex(
    # Beta 136: PNG 1x1 RGBA valido de verdade (CRC/zlib; a fixture
    # antiga tinha CRC do IDAT errado e so passava sem decodificar).
    '89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489'
    '0000000b49444154789c6360000200000500017a5eab3f0000000049454e44ae426082')).decode()
limiter._requests.clear()
_avatar = f'data:image/png;base64,{_png}'
check(alice.post('/profile/avatar', json={'avatar': _avatar}).status_code == 200,
      'foto de perfil é aceita')
# Beta 228: o servidor decodifica e regrava a miniatura reencodada —
# o data URL volta equivalente (PNG 1x1), nao byte-identico ao envio.
_salvo4 = alice.get('/auth/me').get_json().get('avatar') or ''
check(_salvo4.startswith('data:image/png;base64,')
      and _b64.b64decode(_salvo4.split(',', 1)[1]).startswith(b'\x89PNG'),
      'foto de perfil fica salva (miniatura reencodada) e volta no login')
limiter._requests.clear()
adm = alice.post('/redeem_promo', json={'code': 'ADM'})
check(adm.status_code == 400, 'código ADM não existe no código-fonte (só vale com ADM_PROMO_CODE no servidor)')
limiter._requests.clear()
check(bob.post('/redeem_promo', json={'code': 'adm'}).status_code == 400,
      'código adm é recusado quando não está configurado')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('Todos os fluxos beta 4 passaram.')
