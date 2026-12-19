"""Beta 138 frente A (auth/core/infra).

Fecha 500#75/#100/#383; 300#57/#144/#145/#146/#169/#173/#179.
Parcial: 500#92/#388/#414/#420.
DATABASE_PATH=/tmp/beta138a.db python3 tests/test_beta138_auth_infra.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(c, l):
    print(('ok   ' if c else 'FALHA'), l)
    if not c: errors.append(l)
def read(*p):
    with open(os.path.join(ROOT, *p), encoding='utf-8') as f: return f.read()

# --- estrutural ---
from core.constants import MISSION_DEFINITIONS, MissionDefinition
check(all(isinstance(m, MissionDefinition) for m in MISSION_DEFINITIONS)
      and MISSION_DEFINITIONS[0].id == 1
      and MISSION_DEFINITIONS[0].reward == MISSION_DEFINITIONS[0][3]
      and len(MISSION_DEFINITIONS) == 101,
      'missoes com campos nomeados, tupla compativel (300#179)')
user_src = read('blueprints', 'user.py')
check("'/profile/country'" not in user_src and "'/calibrate'" not in user_src
      and "'/classic/result'" not in user_src,
      'endpoints mortos removidos (300#144)')
check('_ACCOUNT_PURGE_COMMON' in user_src and '_purge_account_pairs' in user_src,
      'listas de tabelas unificadas (300#145)')
from blueprints.user import LANGUAGE_COLUMN_WHITELIST
check(set(LANGUAGE_COLUMN_WHITELIST) == {'pt', 'en', 'es', 'fr', 'ru', 'de', 'hi'},
      'whitelist de idioma 7/7 (300#146)')
check('import core' not in read('core', '__init__.py')
      and '__getattr__' in read('core', '__init__.py'),
      'core/__init__ preguicoso (300#173)')
db_src = read('core', 'db.py')
check('    import time\n' not in db_src and '    import atexit\n' not in db_src
      and '_run_sqlite_integrity_check' in db_src,
      'heartbeat sem imports internos + quick_check (300#57/500#383)')
ci = read('.github', 'workflows', 'deploy.yml')
check('pip-audit' in ci and 'sbom.cdx.json' in ci, 'CI pip-audit + SBOM (500#92/#414 parcial)')
check(os.path.exists(os.path.join(ROOT, 'pyproject.toml')), 'pyproject cobertura (500#420 parcial)')

os.environ.setdefault('DATABASE_PATH', '/tmp/beta138a.db')
from xadrez import create_app
sys.path.insert(0, os.path.join(ROOT, 'tests'))
from _csrf_client import install as _install_csrf
app = _install_csrf(create_app()); app.config['TESTING'] = True
a = app.test_client()
b = app.test_client()  # segundo aparelho/sessao

# --- matriz de seguranca (500#100): headers ---
r = a.get('/health')
h = r.headers
check(r.status_code == 200 and "default-src 'self'" in h.get('Content-Security-Policy', '')
      and h.get('X-Frame-Options') == 'DENY'
      and h.get('X-Content-Type-Options') == 'nosniff',
      'matriz: headers de seguranca no /health')
payload = r.get_json() or {}
check(set(payload) == {'online', 'app_name', 'version'},
      f'health minimo sem persistencia/hardcoded (300#169) {sorted(payload)}')

# --- matriz: cadastro/login/cookies ---
r = a.post('/register', json={'username': 'beta138alice', 'password': 'senha-forte-138'})
check(r.status_code in (200, 201), f'register {r.status_code}')
cookies = ' '.join(r.headers.getlist('Set-Cookie'))
check('HttpOnly' in cookies and 'SameSite=Lax' in cookies,
      'matriz: cookie de sessao HttpOnly + SameSite=Lax')
check(bool(r.headers.get('X-CSRF-Token')), 'matriz: X-CSRF-Token emitido no cadastro')

# --- matriz: CSRF barra escrita sem token (cliente cru, sem wrapper) ---
raw = app.test_client()
raw.post('/login', json={'username': 'beta138alice', 'password': 'senha-forte-138'})
r = raw.post('/profile/avatar', json={'avatar': ''},
             headers={'X-CSRF-Token': 'token-errado'})
check(r.status_code == 403, f'matriz: CSRF errado barra escrita ({r.status_code})')

# --- matriz: login errado generico + throttle nao vaza existencia ---
r1 = b.post('/login', json={'username': 'beta138alice', 'password': 'errada-138!'})
r2 = b.post('/login', json={'username': 'ninguem138', 'password': 'errada-138!'})
check(r1.status_code == r2.status_code == 401
      and (r1.get_json() or {}).get('error') == (r2.get_json() or {}).get('error'),
      'matriz: login errado identico p/ conta existente/inexistente')

# --- 500#75: google_email mascarado no /auth/me ---
from core.db import get_db, _run_sqlite_integrity_check
with get_db() as conn:
    conn.execute("UPDATE users SET google_sub='sub138', google_email='alice138@example.com' "
                 "WHERE username='beta138alice'")
me = a.get('/auth/me').get_json() or {}
check(me.get('google_email') == 'a***@example.com' and me.get('google_linked') is True,
      f"google_email mascarado (500#75) {me.get('google_email')}")
check(_run_sqlite_integrity_check() is True, 'quick_check integro (500#383)')

# --- endpoints mortos: 404/redirect, nao 410/403 de fachada ---
for path in ('/profile/country', '/calibrate', '/classic/result'):
    r = a.post(path, json={})
    check(r.status_code in (404, 302), f'{path} removido ({r.status_code})')

# --- 300#145: exclusao apaga convite de clube recebido ---
r = b.post('/register', json={'username': 'beta138bob', 'password': 'senha-forte-138'})
check(r.status_code in (200, 201), 'register bob')
with get_db() as conn:
    conn.execute("INSERT INTO clubs (name, leader) VALUES ('Clube138', 'beta138alice')")
    club_id = conn.execute("SELECT id FROM clubs WHERE name='Clube138'").fetchone()[0]
    conn.execute("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'beta138alice', 'beta138bob')",
                 (club_id,))
r = b.post('/account/delete', json={'confirmation': 'beta138bob', 'password': 'senha-forte-138'})
check(r.status_code == 200, f'delete bob {r.status_code}')
with get_db() as conn:
    n = conn.execute("SELECT COUNT(*) FROM club_invites WHERE invitee='beta138bob'").fetchone()[0]
check(n == 0, 'convite de clube nao sobrevive a exclusao (300#145)')

# --- matriz: logout invalida sessao e remember ---
r = a.post('/logout', json={})
check(r.status_code == 200, 'logout 200')
me = a.get('/auth/me')
check(me.status_code in (401, 403) or not (me.get_json() or {}).get('success'),
      f'matriz: /auth/me apos logout sem sessao ({me.status_code})')
r = a.post('/profile/avatar', json={'avatar': ''})
check(r.status_code in (400, 401, 403), f'matriz: escrita apos logout barrada ({r.status_code})')

# --- matriz: OAuth sem configuracao nao vaza nem redireciona p/ fora ---
r = a.get('/auth/google')
check(r.status_code in (302, 503), f'matriz: /auth/google controlado ({r.status_code})')
if r.status_code == 302:
    # Ciclo 4 (c): sem config, /auth/google volta p/ a home com erro
    # legivel (Ciclo 1); com config, so p/ o Google. Externo proibido.
    _loc = r.headers.get('Location', '')
    check(_loc == '/?google_error=not_configured'
          or _loc.startswith('https://accounts.google.com/'),
          f'matriz: redirect OAuth interno exato ou so p/ Google ({_loc})')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
