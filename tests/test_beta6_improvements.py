"""Beta.6: 67 melhorias — verificações dos fluxos novos.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta6.db python3 tests/test_beta6_improvements.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.engine import check_fide_end_conditions  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-forte-1!'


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


alice = register('b6_alice')
bob = register('b6_bob')

# Catálogo da loja e compra idempotente.
catalog = alice.get('/shop/catalog').get_json()
check(bool(catalog.get('items')), 'catálogo da loja responde')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 100000 WHERE username = 'b6_alice'")
item = catalog['items'][0]['id']
first = alice.post('/purchase', json={'item': item})
second = alice.post('/purchase', json={'item': item})
check(first.status_code == 200, 'compra funciona')
check(second.status_code == 200 and second.get_json().get('already_owned') is True,
      'compra repetida é idempotente')

# Missões: sem login 401; claim_all vazio é sucesso com count 0.
check(app.test_client().get('/missions').status_code == 401, 'missões sem login retorna 401')
claim = alice.post('/missions/claim_all', json={}).get_json()
check(claim.get('success') is True and claim.get('count') == 0, 'claim_all vazio count 0')

# Busca por prefixo.
found = alice.get('/users/search?query=b6_b').get_json()['users']
check(any(u['username'] == 'b6_bob' for u in found), 'busca por prefixo encontra')

# Ranking com total real.
ranking = alice.get('/ranking/online').get_json()
check(ranking['total_players'] >= 2, 'ranking total real')
check(ranking['current_user_rank'] is not None, 'ranking posição do usuário')

# Remover foto.
removed = alice.post('/profile/avatar', json={'avatar': ''})
check(removed.status_code == 200, 'remover foto funciona')

# Posição morta bispo x bispo mesma cor (c1 e f4 são casas claras? c1 escura, f4 escura).
board = chess.Board('8/8/8/8/5b2/8/8/2B1K2k w - - 0 1')
over, status, winner, _ = check_fide_end_conditions(board)
check(over and winner == 'draw', 'posição morta KB x KB mesma cor')

# Partidas ativas lista.
active = alice.get('/game/active').get_json()
check('games' in active, 'lista de partidas ativas')

# Trocar senha revoga sessão; senha nova entra.
changed = bob.post('/account/password', json={'current_password': PASSWORD, 'new_password': 'outra-senha-2!'})
check(changed.status_code == 200, 'trocar senha funciona')
check(bob.get('/auth/me').status_code in (401, 403) or
      not bob.get('/auth/me').get_json().get('authenticated', True), 'sessão revogada após troca')
limiter._requests.clear()
relogin = app.test_client().post('/login', json={'username': 'b6_bob', 'password': 'outra-senha-2!'})
check(relogin.status_code == 200, 'login com senha nova')

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
