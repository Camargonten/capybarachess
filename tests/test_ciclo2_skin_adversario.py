"""Ciclo 2 adendo: skin de pecas do adversario (IDs no /state).

DATABASE_PATH=/tmp/ciclo2-skin.db python3 tests/test_ciclo2_skin_adversario.py
"""
import os
import sys
import time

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

app = xadrez.create_app()
install(app)
limiter._requests.clear()
ana = app.test_client()
bob = app.test_client()
for client, name in ((ana, 'skinana'), (bob, 'skinbob')):
    r = client.post('/register', json={'username': name,
                                       'password': 'senha-forte-1'})
    check(r.status_code == 200, f'cadastro {name} ({r.status_code})')

me = ana.get('/auth/me').get_json() or {}
check(me.get('show_opponent_piece_skin') is True,
      'preferencia ligada por padrao')
r = ana.post('/profile/settings', json={'show_opponent_piece_skin': False})
check(r.status_code == 200
      and (r.get_json() or {}).get('show_opponent_piece_skin') is False,
      'desligar grava')
me = ana.get('/auth/me').get_json() or {}
check(me.get('show_opponent_piece_skin') is False, 'desligado persiste')
ana.post('/profile/settings', json={'show_opponent_piece_skin': True})

with get_db() as conn:
    conn.execute("UPDATE users SET active_piece_skin = 'skin_rio' "
                 "WHERE username = 'skinana'")
    conn.execute("UPDATE users SET active_piece_skin = 'skin_carnaval' "
                 "WHERE username = 'skinbob'")
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, last_move_time) VALUES "
        "('skin-game-1', 'skinana', 'skinbob', 'skinana', 'pvp', 'active', ?)",
        (time.time(),))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, bot_number, last_move_time) VALUES "
        "('skin-bot-1', 'skinana', 'Bot: Capivarao', 'skinana', 'bot', "
        "'active', 1, ?)", (time.time(),))

state = ana.get('/game/skin-game-1/state').get_json() or {}
check(state.get('white_piece_skin') == 'skin_rio'
      and state.get('black_piece_skin') == 'skin_carnaval',
      f"state PvP traz skins dos donos ({state.get('white_piece_skin')}, "
      f"{state.get('black_piece_skin')})")
state = ana.get('/game/skin-bot-1/state').get_json() or {}
check(state.get('white_piece_skin') == ''
      and state.get('black_piece_skin') == '',
      'contra bot sem skin do adversario')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
