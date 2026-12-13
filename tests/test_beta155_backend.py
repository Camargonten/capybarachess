"""Beta 155 (backend): calibracao 1 morta removida (MELHORIAS_300 #44).

Antes: a calibracao 1 contra bots oficiais vivia atras da flag
desligada -- funcao de liquidacao, tabela de offsets, wrapper e 14
chamadas nos fins de partida contra bot, tudo retornando sempre
(0, None) sem tocar o banco. Gabriel excluiu a calibracao (rating
inicial 400, calibra jogando na calibracao 2/FIDE), entao o codigo
morto saiu de vez: sem flag para religar e sem referencia restante
no backend. Comportamento identico: fim contra bot nao mexe no
rating online (rating_change=0, new_rating=None), conta nova nasce
400 e a calibracao 2 segue liquidando mesmo com legado corrompido
(calibrated=0, calibration_games em texto, calib1_results podre).
DATABASE_PATH=/tmp/b155back.db python3 tests/test_beta155_backend.py
"""
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b155back.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


# --- estatico: zero referencia aos simbolos removidos no backend ----
REMOVED = ('CALIBRATION_ENABLED', 'settle_bot_calibration',
           'update_initial_calibration_result', 'calibration1_rating',
           'validate_calibration_table', 'CALIB1_GAMES', 'CALIB1_OFFSETS',
           '_safe_calib_score', 'OFFICIAL_BOT_NUMBERS')
prod_files = ['app.py', 'xadrez.py']
for _dir in ('core', 'blueprints'):
    prod_files += [os.path.join(_dir, n) for n in sorted(
        os.listdir(os.path.join(ROOT, _dir))) if n.endswith('.py')]
for rel in prod_files:
    src = open(os.path.join(ROOT, rel), encoding='utf-8').read()
    found = [symbol for symbol in REMOVED if symbol in src]
    check(not found, f'{rel} sem simbolos da calibracao 1 {found} (300#44)')
game_src = open(os.path.join(ROOT, 'blueprints', 'game.py'),
                encoding='utf-8').read()
# Os fins contra bot atribuem o mesmo (0, None) de antes da remocao
# (Beta 162: helper unico de timeout reduziu as copias de 14 para 8).
check(len(re.findall(r'= 0, None\n', game_src)) == 8,
      '8 fins contra bot com rating_change=0/new_rating=None (300#44)')
check("'bot_calibration'" not in game_src,
      'sem claim de liquidacao da calibracao 1 (300#44)')

from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
import core.constants as constants  # noqa: E402
import core.rating as rating  # noqa: E402
import blueprints.game as game_mod  # noqa: E402
from core.security import limiter  # noqa: E402

check(not hasattr(constants, 'CALIBRATION_ENABLED')
      and not hasattr(rating, 'settle_bot_calibration')
      and not hasattr(game_mod, 'update_initial_calibration_result'),
      'simbolos removidos nao existem nos modulos (300#44)')
check(constants.NEW_ACCOUNT_RATING == 400,
      'rating inicial segue 400 (300#44)')

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-155'
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    limiter._requests.clear()
    return client


# --- conta nova: 400, sem bloqueio de calibracao ---------------------
alice = register('alice155')
payload = alice.get('/auth/me').get_json() or {}
row = db.execute('SELECT rating, calibrated FROM users WHERE username = ?',
                 ('alice155',)).fetchone()
check(row['rating'] == 400 and payload.get('calibrated') is True
      and payload.get('calibration_allowed') is False,
      'conta nova nasce 400 e nada bloqueado por calibracao (300#44)')

# --- legado corrompido nao ressuscita calibracao 1 -------------------
# calibrated=0 + calibration_games em texto + score gigante no JSON:
# antes da Beta 84/85 isso derrubava a liquidacao morta; agora o fim
# contra bot nem le essas colunas.
db.execute("UPDATE users SET calibrated = 0, calibration_games = 'abc', "
           "calib1_results = ? WHERE username = 'alice155'",
           ('[{"bot_rating": 400, "score": %d}]' % (10 ** 400),))
db.commit()
r = alice.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                     'time_control': '180,2',
                                     'bot_number': 1, 'bot_rating': 500,
                                     'rated': False})
gid = (r.get_json() or {}).get('game_id')
check(r.status_code == 200 and gid, 'cria partida contra bot oficial 1')

# Permissao: terceiro nao encerra a partida alheia nem mexe no rating.
mallory = register('mallory155')
r = mallory.post(f'/game/{gid}/resign', json={})
check(r.status_code in (403, 404),
      f'terceiro nao desiste pela dona ({r.status_code}) (300#44)')

r = alice.post(f'/game/{gid}/resign', json={})
body = r.get_json() or {}
row = db.execute('SELECT rating, calibration_games FROM users '
                 'WHERE username = ?', ('alice155',)).fetchone()
claims = db.execute("SELECT COUNT(*) AS n FROM game_result_settlements "
                    "WHERE game_id = ? AND kind = 'bot_calibration'",
                    (gid,)).fetchone()['n']
records = db.execute("SELECT COUNT(*) AS n FROM game_rating_results "
                     "WHERE game_id = ? AND phase = 'calib1'",
                     (gid,)).fetchone()['n']
check(r.status_code == 200 and body.get('rating_change') == 0
      and body.get('new_rating') is None,
      f"fim contra bot: rating_change=0, new_rating=None ({body.get('rating_change')}, {body.get('new_rating')}) (300#44)")
check(row['rating'] == 400 and row['calibration_games'] == 'abc'
      and claims == 0 and records == 0,
      'legado corrompido intocado, sem claim/registro calib1 (300#44)')

# --- calibracao 2 viva: liquida a partir dos 400 mesmo com legado ----
bob = register('bob155')
db.execute("INSERT INTO games (id, white_user, black_user, creator_user, "
           "game_type, status, winner) VALUES "
           "('g155pvp', 'alice155', 'bob155', 'alice155', 'pvp', "
           "'finished', 'white')")
db.commit()
from core.db import get_db  # noqa: E402
with get_db() as conn:
    rating.settle_pvp_ratings(conn, 'g155pvp', 'alice155', 'bob155', 'white')
rows = {r['username']: r for r in db.execute(
    'SELECT username, rating, calib2_games FROM users '
    "WHERE username IN ('alice155', 'bob155')")}
check(rows['alice155']['rating'] > 400
      and rows['alice155']['calib2_games'] == 1
      and rows['bob155']['rating'] < 400
      and rows['bob155']['calib2_games'] == 1,
      f"calibracao 2 liquida dos 400 ({rows['alice155']['rating']}/"
      f"{rows['bob155']['rating']}) (300#44)")
# Repetir a liquidacao nao duplica (claim/historico intactos).
with get_db() as conn:
    rating.settle_pvp_ratings(conn, 'g155pvp', 'alice155', 'bob155', 'white')
again = db.execute('SELECT rating FROM users WHERE username = ?',
                   ('alice155',)).fetchone()['rating']
check(again == rows['alice155']['rating'],
      'liquidacao repetida nao duplica rating (300#44)')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
