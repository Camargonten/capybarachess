"""Beta 143 (frente frontend/auth/seguranca).

Fecha/parcial: 500#270/#469 (tela do clube pagina membros/chat),
500#67 (aceite dos termos com versao+instante no cadastro por senha;
cliente antigo sem o campo segue sem registro), 500#25 (cookies
__Host- com Secure, nome antigo ainda lido e apagado na migracao),
500#499/300#295 parcial (labels visiveis e alvos 44px no auth/clube).
DATABASE_PATH=/tmp/beta143_front.db python3 tests/test_beta143_front.py
"""
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta143_front.db')
failures = []


def check(cond, label):
    print(('ok  ' if cond else 'FAIL') + ' ' + label)
    if not cond:
        failures.append(label)


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding='utf-8')


tpl = read('templates', 'index.html', 'index.html')

# Regra do ZIP corrigido do Gabriel preservada; versao nao muda aqui.
check('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }' in tpl,
      'regra CSS toast modo foco preservada')
check("APP_VERSION = '0.9.0-beta.291'" in read('core', 'config.py'),
      'APP_VERSION beta.204')

# --- 500#270/#469: tela do clube pede paginas e navega nelas ---
check('members_limit=${clubMembersLimit}&messages_limit=${CLUB_MESSAGES_PAGE}' in tpl
      and 'const CLUB_MEMBERS_PAGE = 50;' in tpl
      and 'const CLUB_MESSAGES_PAGE = 30;' in tpl,
      'detalhe do clube pede 50 membros / 30 mensagens')
check('id="club-members-more"' in tpl and 'loadMoreClubMembers(this)' in tpl
      and 'id="club-chat-older"' in tpl and 'loadOlderClubMessages(this)' in tpl,
      'botoes mostrar mais membros / mensagens anteriores existem')
check('messages_before_id=${safeId(cursor)}' in tpl
      and 'messages_next_before_id' in tpl,
      'historico do chat navega pelo cursor do servidor')
check('totalMembers > shownMembers && shownMembers < 500' in tpl
      and '!activeClubPayload) return' in tpl
      and "olderBtn.classList.toggle('hidden', !data.messages_has_more)" in tpl,
      'botao de pagina some quando nao ha pagina seguinte')
for phrase in ('Mostrar mais membros ({shown} de {total})',
               'Mensagens anteriores',
               'Aceite os termos atuais para criar a conta.'):
    line = next((l for l in tpl.splitlines() if phrase in l and 'beta143' not in l
                 and l.strip().startswith("'")), '')
    check(line.count("', '") >= 5, 'frase nos 7 idiomas: ' + phrase[:38])

# --- 500#499/300#295 parcial: labels e alvos de toque ---
check('for="reg-username"' in tpl and 'for="reg-password"' in tpl,
      'auth com label visivel ligado ao campo')
check('id="auth-submit" onclick="submitAuth()" class="min-h-[48px]' in tpl
      and 'id="terms-check" class="h-5 w-5' in tpl,
      'auth: botoes 48px e checkbox maior')
check(tpl.count('min-h-[44px] bg-slate-700 px-2.5') >= 4,
      'acoes de membro do clube com alvo 44px')
check('id="reg-username"' in tpl and 'text-base' in tpl.split('id="reg-username"')[1][:220],
      'campo de nick em 16px (sem zoom forcado no iPhone)')

# --- comportamento: termos + paginacao do clube pelas rotas ---
from xadrez import create_app  # noqa: E402
from core.config import TERMS_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402

app = create_app()
app.config['TESTING'] = True
suffix = secrets.token_hex(3)
alice = 'b143a' + suffix
bob = 'b143b' + suffix
carol = 'b143c' + suffix

c = app.test_client()
cfg = c.get('/auth/config').get_json() or {}
check(cfg.get('terms_version') == TERMS_VERSION,
      '/auth/config expoe a versao vigente dos termos')

r = c.post('/register', json={'username': alice, 'password': 'senha-forte-143',
                              'terms_accepted': True,
                              'terms_version': TERMS_VERSION})
check(r.status_code == 200, 'cadastro com aceite atual (%s)' % r.status_code)
with get_db() as conn:
    row = conn.execute("SELECT value FROM server_state WHERE key = ?",
                       ('terms_accepted:' + alice,)).fetchone()
record = json.loads(row[0]) if row else {}
check(record.get('version') == TERMS_VERSION
      and abs(int(record.get('accepted_at', 0)) - time.time()) < 120,
      'aceite registrado com versao e instante (500#67)')

r = app.test_client().post('/register', json={
    'username': bob, 'password': 'senha-forte-143',
    'terms_accepted': True, 'terms_version': '2000-01-01'})
check(r.status_code == 400, 'versao velha dos termos recusa (%s)' % r.status_code)
r = app.test_client().post('/register', json={
    'username': bob, 'password': 'senha-forte-143', 'terms_accepted': False})
check(r.status_code == 400, 'terms_accepted=false recusa (%s)' % r.status_code)
with get_db() as conn:
    exists = conn.execute("SELECT 1 FROM users WHERE username = ?",
                          (bob,)).fetchone()
check(exists is None, 'recusa de termos nao cria conta')

r = app.test_client().post('/register', json={
    'username': carol, 'password': 'senha-forte-143'})
check(r.status_code == 200, 'cliente antigo sem campo segue cadastrando')
with get_db() as conn:
    row = conn.execute("SELECT value FROM server_state WHERE key = ?",
                       ('terms_accepted:' + carol,)).fetchone()
check(row is None, 'sem campo nao inventa registro de aceite')

# Clube com 56 membros e 35 mensagens: parametros que a tela manda.
with get_db() as conn:
    conn.execute("INSERT INTO clubs (name, leader, privacy) VALUES (?, ?, 'public')",
                 ('Clube143' + suffix, alice))
    cid = conn.execute("SELECT id FROM clubs WHERE name = ?",
                       ('Clube143' + suffix,)).fetchone()[0]
    conn.execute("INSERT INTO club_members (club_id, username, role) "
                 "VALUES (?, ?, 'leader')", (cid, alice))
    for i in range(55):
        name = 'b143m%s_%02d' % (suffix, i)
        conn.execute("INSERT INTO users (username, password) VALUES (?, 'x')",
                     (name,))
        conn.execute("INSERT INTO club_members (club_id, username, role) "
                     "VALUES (?, ?, 'member')", (cid, name))
    for i in range(35):
        conn.execute("INSERT INTO club_messages (club_id, sender, content) "
                     "VALUES (?, ?, ?)", (cid, alice, 'msg%02d' % i))
d = c.get('/clubs/%s?username=%s&members_limit=50&messages_limit=30'
          % (cid, alice)).get_json() or {}
check(len(d.get('members', [])) == 50 and d.get('members_total') == 56,
      'pagina inicial: 50 de 56 membros (500#469)')
check(len(d.get('messages', [])) == 30 and d.get('messages_has_more') is True,
      'pagina inicial: 30 mensagens com historico (500#270)')
d2 = c.get('/clubs/%s?username=%s&members_limit=100&messages_limit=30'
           '&messages_before_id=%s'
           % (cid, alice, d.get('messages_next_before_id'))).get_json() or {}
check(len(d2.get('members', [])) == 56,
      'mostrar mais: pagina maior traz todos os membros')
check([m['content'] for m in d2.get('messages', [])]
      == ['msg%02d' % i for i in range(5)],
      'mensagens anteriores: pagina antiga pelo cursor')

# --- 500#25: __Host- so com Secure (subprocesso com COOKIE_SECURE) ---
script = r'''
import os, sys
sys.path.insert(0, os.getcwd())
from xadrez import create_app
app = create_app(); app.config['TESTING'] = True
c = app.test_client()
r = c.post('/register', json={'username': 'b143host',
                              'password': 'senha-forte-143',
                              'terms_accepted': True})
cookies = r.headers.getlist('Set-Cookie')
print('STATUS', r.status_code)
print('HOST_SESSION', any(x.startswith('__Host-session=') for x in cookies))
print('HOST_REMEMBER', any(x.startswith('__Host-capybara_remember=')
                           and 'Secure' in x and 'Path=/' in x
                           and 'Domain=' not in x for x in cookies))
token = next(x.split('=', 1)[1].split(';')[0] for x in cookies
             if x.startswith('__Host-capybara_remember='))
# Aparelho pre-migracao: so o cookie com o nome antigo.
old = app.test_client(); old.set_cookie('capybara_remember', token)
r2 = old.get('/auth/me')
cookies2 = r2.headers.getlist('Set-Cookie')
print('LEGACY_RESTORES', r2.status_code == 200)
print('LEGACY_CLEARED', any(x.startswith('capybara_remember=')
                            and ('Max-Age=0' in x or 'Expires=Thu, 01 Jan 1970' in x)
                            for x in cookies2))
print('NEW_ISSUED', any(x.startswith('__Host-capybara_remember=')
                        and token not in x for x in cookies2))
r3 = old.post('/logout', json={})
cookies3 = r3.headers.getlist('Set-Cookie')
print('LOGOUT_CLEARS_BOTH',
      any(x.startswith('__Host-capybara_remember=') for x in cookies3)
      and any(x.startswith('capybara_remember=') for x in cookies3))
'''
env = dict(os.environ, APP_ENV='development', COOKIE_SECURE='true',
           DATABASE_PATH='/tmp/beta143_host_%s.db' % suffix,
           SECRET_KEY='beta143-test-secret')
proc = subprocess.run([sys.executable, '-c', script], cwd=str(ROOT), env=env,
                      capture_output=True, text=True, timeout=120)
out = proc.stdout
for marker in ('STATUS 200', 'HOST_SESSION True', 'HOST_REMEMBER True',
               'LEGACY_RESTORES True', 'LEGACY_CLEARED True',
               'NEW_ISSUED True', 'LOGOUT_CLEARS_BOTH True'):
    check(marker in out, 'cookie Secure: ' + marker)
if proc.returncode != 0:
    print(out, proc.stderr[-2000:])

if failures:
    print('\n%d falha(s)' % len(failures))
    sys.exit(1)
print('\ntest_beta143_front: ok')
