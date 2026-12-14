"""Beta 296: busca de amigos, boot resiliente, musica premium.

1. Busca acha por username e display, caixa diferente, espacos,
   trecho do meio; bloqueador nao aparece; inexistente vazio.
2. Boot: segundo init_db com coluna ja existente e statement
   quebrado isolado nao derrubam (503 da 295/rollback 294).
3. Itens music_match_penta (6P) e playlist_penta (10P): compra
   no servidor, saldo insuficiente recusa, player local sem upload.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db, init_db, _BootCursor  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!296xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    assert c.post('/register', json={'username': name, 'password': PW}).status_code == 200
    return c


a = client('buscador296')
client('gui_conta296')
with get_db() as conn:
    conn.execute("UPDATE users SET display_name = 'Guiunico2027' WHERE username = 'gui_conta296'")

for q in ('Guiunico2027', 'guiunico2027', ' GUIUNICO2027 ', 'unico2027',
          'gui_conta296', 'GUI_CONTA296'):
    limiter._requests.clear()
    r = a.get('/users/search', query_string={'username': 'buscador296', 'query': q})
    names = [u['username'] for u in r.get_json().get('users', [])]
    check('gui_conta296' in names, f'busca amigos acha {q!r}')
    limiter._requests.clear()
    r = a.get('/ranking/search', query_string={'q': q, 'kind': 'online', 'mode': 'rapid'})
    names = [u['username'] for u in r.get_json().get('results', [])]
    if q.strip().lower() not in ('gui_conta296',):
        check('gui_conta296' in names, f'busca rank acha {q!r}')

limiter._requests.clear()
r = a.get('/users/search', query_string={'username': 'buscador296', 'query': 'naoexiste296'})
check(r.get_json().get('users') == [], 'inexistente: lista vazia (UI mostra nao encontrado)')

with get_db() as conn:
    conn.execute("INSERT OR IGNORE INTO user_blocks (blocker, blocked) VALUES ('gui_conta296', 'buscador296')")
limiter._requests.clear()
r = a.get('/users/search', query_string={'username': 'buscador296', 'query': 'Guiunico2027'})
check(all(u['username'] != 'gui_conta296' for u in r.get_json().get('users', [])),
      'quem bloqueou o buscador nao aparece')
with get_db() as conn:
    conn.execute("DELETE FROM user_blocks WHERE blocker = 'gui_conta296'")

# Boot resiliente: init de novo (colunas ja existem) nao levanta.
init_db()
init_db()
check(True, 'init_db 2x com schema ja migrado nao derruba')
with get_db() as conn:
    cur = _BootCursor(conn.cursor())
    cur.execute("ALTER TABLE users ADD COLUMN pentacoins INTEGER DEFAULT 0")
    cur.execute("SELECT 1 FROM tabela_que_nao_existe296")
    check(cur.fetchone() is None, 'statement quebrado isolado, fetch vazio')
    cur.execute("SELECT username FROM users WHERE username = 'buscador296'")
    check(cur.fetchone() is not None, 'statement seguinte funciona apos erro')

# Musica premium.
check(PENTACOIN_ITEMS.get('music_match_penta') == 14, 'music_match_penta = 14P')
check(PENTACOIN_ITEMS.get('playlist_penta') == 22, 'playlist_penta = 22P')
limiter._requests.clear()
r = a.post('/purchase', json={'item': 'playlist_penta'})
check(r.status_code == 400, 'sem pentacoin: compra recusada')
with get_db() as conn:
    conn.execute("UPDATE users SET pentacoins = 20 WHERE username = 'buscador296'")
for item in ('music_match_penta', 'playlist_penta'):
    limiter._requests.clear()
    r = a.post('/purchase', json={'item': item})
    check(r.status_code == 200, f'compra {item} ok')
with get_db() as conn:
    row = conn.execute("SELECT pentacoins, inventory FROM users WHERE username = 'buscador296'").fetchone()
check(row['pentacoins'] == 4, 'saldo 20-6-10=4')
check('music_match_penta' in row['inventory'] and 'playlist_penta' in row['inventory'],
      'inventario com os dois itens')

html = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         'templates', 'index.html', 'index.html'), encoding='utf-8').read()
check('accept="audio/*"' in html and 'URL.createObjectURL' in html,
      'playlist: seletor de audio local via object URL')
check('musicAllowedNow()' in html and "ownsPremium('music_match_penta')" in html,
      'trilha na partida so com desbloqueio')
check('mediaSession' in html, 'Media Session API quando disponivel')

print(f'\n{len(errors)} FALHA(S)' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
