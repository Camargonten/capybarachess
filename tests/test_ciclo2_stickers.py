"""Ciclo 2 adendo: stickers_penta ativo (DM + clube + partida).

DATABASE_PATH=/tmp/ciclo2-stickers.db python3 tests/test_ciclo2_stickers.py
"""
import json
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

app = xadrez.create_app()
install(app)
limiter._requests.clear()
ana = app.test_client()
bob = app.test_client()
for client, name in ((ana, 'stickana'), (bob, 'stickbob')):
    r = client.post('/register', json={'username': name,
                                       'password': 'senha-forte-1'})
    check(r.status_code == 200, f'cadastro {name} ({r.status_code})')

with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) "
                 "VALUES ('stickana', 'stickbob', 'accepted')")
    conn.execute("UPDATE users SET inventory = ? WHERE username = 'stickana'",
                 (json.dumps(['stickers_penta']),))

# Sem item: 403 e nada grava
r = bob.post('/messages', json={'sender': 'stickbob', 'recipient': 'stickana', 'sticker': 'rei'})
check(r.status_code == 403, f'sem item 403 ({r.status_code})')
# Com item: grava token exato
r = ana.post('/messages', json={'sender': 'stickana', 'recipient': 'stickbob', 'sticker': 'capivara'})
check(r.status_code == 200, f'com item envia ({r.status_code})')
with get_db() as conn:
    rows = [row[0] for row in conn.execute(
        "SELECT content FROM messages ORDER BY id")]
check(rows == ['[sticker:capivara]'], f'token gravado ({rows})')
# Token digitado como texto: 400 (forja sem item nao passa)
r = bob.post('/messages', json={'sender': 'stickbob', 'recipient': 'stickana',
                                'content': '[sticker:rei]'})
check(r.status_code == 400, f'token digitado 400 ({r.status_code})')
# Sticker invalido / com texto junto: 400
r = ana.post('/messages', json={'sender': 'stickana', 'recipient': 'stickbob', 'sticker': 'xpto'})
check(r.status_code == 400, f'sticker desconhecido 400 ({r.status_code})')
r = ana.post('/messages', json={'sender': 'stickana', 'recipient': 'stickbob', 'sticker': 'rei',
                                'content': 'oi'})
check(r.status_code == 400, f'sticker+texto 400 ({r.status_code})')
# Editar adesivo: 400
with get_db() as conn:
    mid = conn.execute("SELECT id FROM messages").fetchone()[0]
r = ana.post(f'/messages/{mid}/edit', json={'content': 'editado'})
check(r.status_code == 400, f'editar adesivo 400 ({r.status_code})')

# Clube: membro com item envia, sem item 403, nao-membro 403 de sempre
with get_db() as conn:
    cur = conn.execute(
        "INSERT INTO clubs (name, leader) VALUES ('Clube Sticker', 'stickana')")
    club_id = cur.lastrowid
    conn.execute("INSERT INTO club_members (club_id, username, role) "
                 "VALUES (?, 'stickana', 'leader')", (club_id,))
    conn.execute("INSERT INTO club_members (club_id, username, role) "
                 "VALUES (?, 'stickbob', 'member')", (club_id,))
r = ana.post(f'/clubs/{club_id}/message', json={'sticker': 'dama'})
check(r.status_code == 200, f'clube com item ({r.status_code})')
r = bob.post(f'/clubs/{club_id}/message', json={'sticker': 'dama'})
check(r.status_code == 403, f'clube sem item 403 ({r.status_code})')
r = bob.post(f'/clubs/{club_id}/message', json={'content': '[sticker:dama]'})
check(r.status_code == 400, f'clube token digitado 400 ({r.status_code})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
