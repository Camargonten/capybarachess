"""Ciclo 2 adendo: recuperacao de senha por codigo de uso unico.

DATABASE_PATH=/tmp/ciclo2-recup.db python3 tests/test_ciclo2_recuperacao.py
"""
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
from core.security import limiter, recovery_throttle  # noqa: E402

app = xadrez.create_app()
install(app)
limiter._requests.clear()
recovery_throttle._failures.clear()
c = app.test_client()
r = c.post('/register', json={'username': 'recupana',
                              'password': 'senha-forte-1'})
check(r.status_code == 200, f'cadastro ({r.status_code})')
me = c.get('/auth/me').get_json() or {}
check(me.get('recovery_code_created_at') is None, 'sem codigo no inicio')
r = c.post('/account/recovery-code',
           json={'current_password': 'errada-1!'})
check(r.status_code == 403, f'senha errada nao gera ({r.status_code})')
r = c.post('/account/recovery-code',
           json={'current_password': 'senha-forte-1'})
data = r.get_json() or {}
code = data.get('recovery_code', '')
check(r.status_code == 200 and code.startswith('CAPY-')
      and len(code) == 24, f'gera codigo ({code[:5]}...)')
with get_db() as conn:
    stored = conn.execute(
        "SELECT recovery_code_hash FROM users WHERE username = 'recupana'"
    ).fetchone()[0]
check(stored and code.replace('-', '') not in stored,
      'banco guarda so hash')
me = c.get('/auth/me').get_json() or {}
check(bool(me.get('recovery_code_created_at')), 'auth/me mostra data')

anon = app.test_client()
r = anon.post('/auth/recovery/reset', json={
    'username': 'recupana', 'recovery_code': 'CAPY-0000-0000-0000-0000',
    'new_password': 'nova-senha-2!'})
check(r.status_code == 401, f'codigo errado 401 generico ({r.status_code})')
r = anon.post('/auth/recovery/reset', json={
    'username': 'naoexiste', 'recovery_code': code,
    'new_password': 'nova-senha-2!'})
check(r.status_code == 401, 'nick inexistente mesmo 401')
# normalizacao: minusculas sem hifens
r = anon.post('/auth/recovery/reset', json={
    'username': 'recupana',
    'recovery_code': code.lower().replace('-', ''),
    'new_password': 'nova-senha-2!'})
check(r.status_code == 200 and (r.get_json() or {}).get('success'),
      f'codigo certo redefine e entra ({r.status_code})')
# reuso nao passa
anon2 = app.test_client()
r = anon2.post('/auth/recovery/reset', json={
    'username': 'recupana', 'recovery_code': code,
    'new_password': 'outra-senha-3!'})
check(r.status_code == 401, f'reuso 401 ({r.status_code})')
# senha nova vale, antiga nao
limiter._requests.clear()
r = app.test_client().post('/login', json={
    'username': 'recupana', 'password': 'nova-senha-2!'})
check(r.status_code == 200, f'login senha nova ({r.status_code})')
r = app.test_client().post('/login', json={
    'username': 'recupana', 'password': 'senha-forte-1'})
check(r.status_code == 401, 'senha antiga morta')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
