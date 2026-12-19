"""Ciclo 2 performance: home gzip cacheada sem CSRF no corpo, badge leve
de missoes, banimento+identidade numa leitura so.

DATABASE_PATH=/tmp/ciclo2-perf.db python3 tests/test_ciclo2_performance.py
"""
import gzip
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
c = app.test_client()

# Home: meta CSRF vazia, gzip identico entre visitas, token so no header
r1 = c.get('/', headers={'Accept-Encoding': 'gzip'})
r2 = c.get('/', headers={'Accept-Encoding': 'gzip'})
check(r1.status_code == 200 and r1.headers.get('Content-Encoding') == 'gzip',
      'home gzip')
check(r1.data == r2.data and len(r1.data) < 400_000,
      f'home gzip cacheada identica ({len(r1.data)} bytes)')
html = gzip.decompress(r1.data).decode('utf-8')
check('name="csrf-token" content=""' in html, 'meta CSRF vazia no corpo cacheado')
check(r1.headers.get('X-CSRF-Token', '') == '', 'anonimo sem token no header')
r3 = c.get('/')
check(r3.status_code == 200 and b'csrf-token' in r3.data, 'home sem gzip ok')

# Conta + badge leve + fusao banimento/identidade
r = c.post('/register', json={
    'username': 'perfana', 'password': 'senha-forte-1',
    'terms_accepted': True, 'country': 'BR'})
check(r.status_code in (200, 201), f'cadastro ({r.status_code})')
r = c.get('/missions?badge=1&username=perfana')
data = r.get_json() or {}
check(r.status_code == 200 and isinstance(data.get('claimable'), int)
      and len(r.data) < 100, f"badge leve ({len(r.data)} bytes)")
full = c.get('/missions?username=perfana').get_json()
expected = sum(1 for m in full['missions'] if m['completed'] and not m['claimed'])
check(data.get('claimable') == expected,
      f"badge bate com lista ({data.get('claimable')} == {expected})")
r = c.get('/auth/me')
check(r.status_code == 200 and r.headers.get('X-CSRF-Token'),
      'logado recebe CSRF no header apos home cacheada')

# Banido: proxima requisicao barra com banned=true (fusao preserva ordem)
with get_db() as conn:
    conn.execute("UPDATE users SET is_banned = 1, ban_reason = 'teste' "
                 "WHERE username = 'perfana'")
r = c.get('/auth/me')
check(r.status_code == 403 and (r.get_json() or {}).get('banned') is True,
      'banimento barra na requisicao seguinte')
with get_db() as conn:
    conn.execute("UPDATE users SET is_banned = 0, ban_reason = '' "
                 "WHERE username = 'perfana'")

# Logout continua so identidade (banido consegue sair)
limiter._requests.clear()
c2 = app.test_client()
r = c2.post('/login', json={'username': 'perfana',
                                 'password': 'senha-forte-1'})
check(r.status_code == 200, f'login ({r.status_code})')
with get_db() as conn:
    conn.execute("UPDATE users SET is_banned = 1 WHERE username = 'perfana'")
r = c2.post('/logout', json={})
check(r.status_code == 200, f'logout de banido ok ({r.status_code})')
with get_db() as conn:
    conn.execute("UPDATE users SET is_banned = 0 WHERE username = 'perfana'")

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
