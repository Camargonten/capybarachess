"""Beta 95: varredura geral (MELHORIAS_300.md) — itens implementados.

Cobre: helpers únicos de saneamento, takeback cancel contra bot, corpo
JSON não-objeto, accept/follow/going não-booleano, privacy inválida,
mensagens em ordem, senha BLOB/surrogate, strip PNG/JPEG-XMP, equip e
item de missão com BLOB, clamp de bot clássico, config booleana,
parse_time_control canônico, identidade de bot, mate K+BB mesma cor,
país por Accept-Language e throttle com None.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta96.db python3 tests/test_beta96_audit.py
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chess  # noqa: E402

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.bot_identity import classic_bot_identity  # noqa: E402
from core.config import _env_bool  # noqa: E402
from core.constants import parse_time_control  # noqa: E402
from core.db import get_db  # noqa: E402
from core.engine import mate_possible  # noqa: E402
from core.sanitize import as_text, json_dict, safe_float, safe_int, text_field  # noqa: E402
from core.security import LoginThrottle, country_from_accept_language, limiter  # noqa: E402
from blueprints.user import _strip_jpeg_exif, _strip_png_metadata, classic_bot_rating  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Capy!9876'  # Beta 99: fora da blocklist
B = sqlite3.Binary


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


def register(c, username):
    r = c.post('/register', json={'username': username, 'password': PASSWORD})
    assert r.status_code == 200, (username, r.status_code, r.get_json())
    limiter._requests.clear()
    return r


# --- helpers únicos ---
check(as_text(b'abc') == 'abc' and as_text(123) == '' and as_text(None) == '', 'as_text BLOB/não-texto')
check(safe_int('1.9') == 1 and safe_int(True, 7) == 7 and safe_int('x', 7) == 7
      and safe_int(10 ** 20, 7) == 7 and safe_int(None, 7) == 7, 'safe_int união das semânticas')
check(safe_float('nan', 2.0) == 2.0 and safe_float('inf', 2.0) == 2.0 and safe_float(True, 2.0) == 2.0, 'safe_float NaN/inf/bool')
check(json_dict([1]) == {} and json_dict('x') == {} and json_dict({'a': 1}) == {'a': 1}, 'json_dict não-objeto')
check(text_field({'a': 1}) == '' and text_field('ok') == 'ok', 'text_field dict')

# --- config/constantes/identidade/engine/security ---
os.environ['BETA95_BOOL'] = 'yes'
check(_env_bool('BETA95_BOOL') is True, '_env_bool aceita yes')
os.environ['BETA95_BOOL'] = '0'
check(_env_bool('BETA95_BOOL', True) is False, '_env_bool 0 é falso')
check(parse_time_control('90,2') == (90, 2) and parse_time_control('1_0,0') is None
      and parse_time_control('+60,0') is None and parse_time_control('60, 0') is None,
      'parse_time_control formato canônico')
check(classic_bot_identity(True) == ('Bot', '') and classic_bot_identity(1.9) == ('Bot', '')
      and classic_bot_identity('5') == ('Bot', ''), 'identidade de bot rejeita bool/float/texto')
check(classic_bot_rating(0) == classic_bot_rating(1) and classic_bot_rating(99999) <= 3000,
      'classic_bot_rating clamp de domínio')
bb_same = chess.Board('8/8/8/8/8/2k5/8/2K1B1B1 w - - 0 1')  # bispos casas claras? e1/f1 cores opostas
bb_same = chess.Board('8/8/8/8/8/2k5/8/2KB1B2 w - - 0 1')  # d1/f1 mesma cor
check(mate_possible(bb_same, chess.WHITE) is False, 'K+BB mesma cor vs rei pelado sem mate')
bb_opp = chess.Board('8/8/8/8/8/2k5/8/2K1BB2 w - - 0 1')
check(mate_possible(bb_opp, chess.WHITE) is True, 'K+BB cores opostas com mate possível')
check(country_from_accept_language('zh-Hans-CN,zh;q=0.9') == 'CN', 'país zh-Hans-CN')
check(country_from_accept_language('en-UK') == 'GB', 'país UK vira GB')
throttle = LoginThrottle()
check(throttle.is_blocked('1.2.3.4', None) is False, 'throttle username None')

# --- strip de avatar ---
png = b'\x89PNG\r\n\x1a\n' + (0).to_bytes(4, 'big') + b'IEND' + b'\xaeB`\x82' + b'SECRET'
check(b'SECRET' not in _strip_png_metadata(png), 'PNG trailing após IEND removido')
xmp = b'http://ns.adobe.com/xap/1.0/\x00<gps/>'
seg = b'\xff\xe1' + (len(xmp) + 2).to_bytes(2, 'big') + xmp
jpeg = b'\xff\xd8' + seg + b'\xff\xda' + b'\x00\x08scan'
check(b'gps' not in _strip_jpeg_exif(jpeg), 'JPEG XMP removido')

# --- HTTP: senha BLOB no reset + surrogate ---
alice = client(); register(alice, 'b95_alice')
with get_db() as conn:
    conn.execute("UPDATE users SET password = CAST(password AS BLOB) WHERE username = 'b95_alice'")
r = alice.post('/account/reset', json={'confirmation': 'RESET_ACCOUNT', 'password': PASSWORD})
check(r.status_code == 200, f'reset com senha BLOB ({r.status_code})')
alice.post('/login', json={'username': 'b95_alice', 'password': PASSWORD})
r = alice.post('/account/password', json={'current_password': '\ud800', 'new_password': 'Outra#123'})
check(r.status_code in (400, 403), f'surrogate na senha atual sem 500 ({r.status_code})')

# --- HTTP: takeback cancel contra bot não desfaz; corpo lista não é 500 ---
bob = client(); register(bob, 'b95_bob')
r = bob.post('/game/create', json={'mode': 'bot', 'color': 'white', 'bot_number': 1,
                                   'time_control': '180,2'})
check(r.status_code == 200, f'criar partida bot ({r.status_code})')
gid = r.get_json()['game_id']
bob.post(f'/game/{gid}/move', json={'move': 'e2e4'})
state = bob.get(f'/game/{gid}/state').get_json()
hist_before = len(state.get('history') or [])
r = bob.post(f'/game/{gid}/takeback', json={'action': 'cancel'})
state = bob.get(f'/game/{gid}/state').get_json()
check(r.status_code == 200 and len(state.get('history') or []) == hist_before,
      'takeback cancel contra bot não desfaz')
r = bob.post(f'/game/{gid}/move', json=['e2e4'])
check(r.status_code != 500, f'corpo JSON lista sem 500 ({r.status_code})')

# --- HTTP: accept/follow/privacy inválidos ---
carol = client(); register(carol, 'b95_carol')
r = carol.post('/clubs/create', json={'name': 'Clube B95', 'privacy': 'privado'})
check(r.status_code == 400, f'privacy inválida 400 ({r.status_code})')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 1000 WHERE username = 'b95_carol'")
r = carol.post('/clubs/create', json={'name': 'Clube B95', 'privacy': 'public'})
check(r.status_code == 200, f'criar clube ({r.status_code})')
club_id = r.get_json()['club_id']
r = carol.post(f'/clubs/{club_id}/follow', json={'follow': 'false'})
check(r.get_json().get('following') is False, 'follow "false" texto não segue')
r = carol.post('/friends/respond', json={'username': 'b95_bob', 'accept': 'true'})
check(r.status_code == 400, f'accept texto 400 ({r.status_code})')

# --- HTTP: mensagens em ordem crescente com after ---
with get_db() as conn:
    for i in range(60):
        conn.execute("INSERT INTO messages (sender, recipient, content) VALUES ('b95_bob', 'b95_carol', ?)",
                     (f'm{i}',))
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('b95_bob', 'b95_carol', 'accepted')")
    conn.commit()
r = carol.get('/messages?user=b95_carol&friend=b95_bob&after=0')
msgs = r.get_json().get('messages') or []
# Beta 127 (500#257): sem after util (0), vem as ULTIMAS 50 em ordem
# crescente — antes a tela ficava presa nas 50 mais antigas.
check(len(msgs) == 50 and msgs[0]['content'] == 'm10' and msgs[-1]['content'] == 'm59',
      f'mensagens ultimas 50 em ordem ({r.status_code}, {len(msgs)}, {msgs[:1]})')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('Beta 95 OK')
