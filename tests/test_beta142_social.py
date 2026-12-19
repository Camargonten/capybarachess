"""Beta 142 frente B (social/auth/DB).

Fecha: 500#23 (copia do cookie de sessao morre no logout), 500#24
(teto absoluto/ocioso da sessao), 500#65 (desvincular Google com
auth fresca + senha), 500#306 (feed sem detail + retencao 180d);
300#94 (estorno de presente unico), 300#102 (placeholders unicos).
Parcial backend: 500#270/#469 (paginacao do detalhe do clube).
DATABASE_PATH=/tmp/beta143.db python3 tests/test_beta143_social.py
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(c, l):
    print(('ok   ' if c else 'FALHA'), l)
    if not c: errors.append(l)
def read(*p):
    with open(os.path.join(ROOT, *p), encoding='utf-8') as f: return f.read()

# --- estrutural ---
from core.db import sql_placeholders
check(sql_placeholders(0) == '' and sql_placeholders(1) == '?'
      and sql_placeholders(3) == '?,?,?', 'placeholders unicos (300#102)')
social_src = read('blueprints', 'social.py')
# Ciclo 4 (c): o padrao contado 2x e estorno (helper) + credito de
# presente aceito (respond_gift) — estreitar p/ dentro do helper e
# nomear o aceite a parte; estorno segue fonte unica.
# Ciclo 10: estorno e aceite com clamp int4 (forma CASE ... END);
# a forma sem clamp sumiu do social (0) e a forma clampada conta 5
# (estorno + aceite + xp/cofre/doado do clube).
_refund_ini = social_src.index('def _refund_gift_to_sender')
_refund_fim = social_src.index('\ndef ', _refund_ini)
_refund_src = social_src[_refund_ini:_refund_fim]
check(_refund_src.count('AS INTEGER), 0) + ? END ') == 1
      and social_src.count('AS INTEGER), 0) + ? END ') == 5
      and social_src.count(
          'AS INTEGER), 0) + ? WHERE CAST(username AS TEXT)') == 0
      and 'UPDATE users SET {col_name} = CASE WHEN COALESCE(CAST({col_name} AS INTEGER), 0) > 2147483647 - ?' in social_src
      and social_src.count('_refund_gift_to_sender(conn') >= 6,
      'estorno de presente numa fonte so (300#94); aceite nomeado a parte')
check("join(['?']" not in social_src and "join(['?']" not in read('blueprints', 'user.py'),
      'sem placeholders montados a mao (300#102)')

os.environ.setdefault('DATABASE_PATH', '/tmp/beta143.db')
from xadrez import create_app
sys.path.insert(0, os.path.join(ROOT, 'tests'))
from _csrf_client import install as _install_csrf
app = _install_csrf(create_app()); app.config['TESTING'] = True
from core.db import get_db

a = app.test_client()   # aparelho 1
b = app.test_client()   # aparelho 2
r = a.post('/register', json={'username': 'beta143alice', 'password': 'senha-forte-142'})
check(r.status_code == 200, f'register {r.status_code}')
check(b.post('/login', json={'username': 'beta143alice',
                             'password': 'senha-forte-142'}).status_code == 200,
      'login aparelho 2')
copia_sessao = a.get_cookie('session').value
copia_remember = a.get_cookie('capybara_remember').value
check(a.post('/logout', json={}).status_code == 200, 'logout aparelho 1')
c = app.test_client(); c.set_cookie('session', copia_sessao)
check(c.get('/auth/me').status_code == 401,
      'copia do cookie de sessao morre no logout (500#23)')
c = app.test_client(); c.set_cookie('capybara_remember', copia_remember)
check(c.get('/auth/me').status_code == 401,
      'copia do remember morre no logout (500#23)')
check(b.get('/auth/me').status_code == 200,
      'outro aparelho segue logado apos logout (500#23)')

# --- sessao legada (sem familia) migra e a copia legada morre ---
with get_db() as conn:
    uid, ver = conn.execute(
        "SELECT id, auth_version FROM users WHERE username='beta143alice'").fetchone()
legado = app.test_client()
with legado.session_transaction() as sess:
    sess['username'] = 'beta143alice'; sess['user_id'] = uid
    sess['auth_version'] = ver or 1
copia_legada = legado.get_cookie('session').value
check(legado.get('/auth/me').status_code == 200,
      'sessao legada migra sem deslogar (500#23)')
c = app.test_client(); c.set_cookie('session', copia_legada)
check(c.get('/auth/me').status_code == 401,
      'copia legada pre-migracao morre (500#23)')

# --- teto ocioso/absoluto: restaura pelo remember, sem frescor ---
check(a.post('/login', json={'username': 'beta143alice',
                             'password': 'senha-forte-142'}).status_code == 200,
      'login de novo')
with a.session_transaction() as sess:
    sess['session_last_seen_at'] = time.time() - 31 * 24 * 3600
check(a.get('/auth/me').status_code == 200,
      'ocioso >30d restaura pelo remember (500#24)')
with a.session_transaction() as sess:
    check('auth_time' not in sess and 'auth_method' not in sess,
          'restauracao ociosa perde autenticacao fresca (500#24)')
so_sessao = a.get_cookie('session').value
with a.session_transaction() as sess:
    sess['session_last_seen_at'] = time.time() - 31 * 24 * 3600
    so_sessao = None
c = app.test_client()
# copia ociosa sem remember nao autentica
with legado.session_transaction() as sess:
    sess['session_last_seen_at'] = time.time() - 31 * 24 * 3600
c.set_cookie('session', legado.get_cookie('session').value)
check(c.get('/auth/me').status_code == 401,
      'ocioso >30d sem remember exige login (500#24)')

# --- 500#65: desvincular Google ---
with get_db() as conn:
    conn.execute("UPDATE users SET google_sub='sub142', "
                 "google_email='alice142@example.com' WHERE username='beta143alice'")
check(a.post('/login', json={'username': 'beta143alice',
                             'password': 'senha-forte-142'}).status_code == 200,
      'login fresco p/ desvincular')
r = a.post('/account/google/unlink', json={'password': 'errada-142!'})
check(r.status_code == 403, f'desvincular com senha errada barra ({r.status_code})')
with a.session_transaction() as sess:
    sess.pop('auth_time', None)
r = a.post('/account/google/unlink', json={'password': 'senha-forte-142'})
check(r.status_code == 403, f'desvincular sem frescor barra ({r.status_code})')
check(a.post('/login', json={'username': 'beta143alice',
                             'password': 'senha-forte-142'}).status_code == 200,
      'login fresco de novo')
r = a.post('/account/google/unlink', json={'password': 'senha-forte-142'})
check(r.status_code == 200, f'desvincular com frescor+senha ({r.status_code})')
with get_db() as conn:
    sub = conn.execute("SELECT google_sub FROM users WHERE username='beta143alice'").fetchone()[0]
check(not sub, 'google_sub limpo apos desvincular (500#65)')
check(a.get('/auth/me').status_code == 401,
      'desvincular revoga a sessao atual (500#65)')
check(a.post('/login', json={'username': 'beta143alice',
                             'password': 'senha-forte-142'}).status_code == 200,
      'senha segue entrando apos desvincular (500#65)')
r = a.post('/account/google/unlink', json={'password': 'senha-forte-142'})
check(r.status_code == 409, f'desvincular sem vinculo e 409 ({r.status_code})')

# --- clube: paginacao + feed sem detail + retencao ---
with get_db() as conn:
    conn.execute("INSERT INTO clubs (name, leader, privacy) VALUES ('Clube142', 'beta143alice', 'public')")
    cid = conn.execute("SELECT id FROM clubs WHERE name='Clube142'").fetchone()[0]
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, 'beta143alice', 'leader')", (cid,))
    for i in range(5):
        conn.execute("INSERT INTO club_messages (club_id, sender, content) VALUES (?, 'beta143alice', ?)",
                     (cid, f'msg{i}'))
    conn.execute("INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, 'beta143alice', 'kick', 'alvo|nickname=segredo')", (cid,))
    conn.execute("INSERT INTO club_events (club_id, actor, kind, detail, created_at) VALUES (?, 'beta143alice', 'settings', 'x', datetime('now', '-400 days'))", (cid,))
    conn.execute("INSERT INTO club_events (club_id, actor, kind, detail, created_at) VALUES (?, 'beta143alice', 'join', '', datetime('now', '-400 days'))", (cid,))
d = a.get(f'/clubs/{cid}').get_json() or {}
check(len(d.get('messages', [])) == 5 and d.get('members_total') == 1,
      'detalhe sem parametros mantem o padrao (500#270)')
d = a.get(f'/clubs/{cid}?messages_limit=2').get_json() or {}
check([m['content'] for m in d['messages']] == ['msg3', 'msg4']
      and d['messages_has_more'] is True and d['messages_next_before_id'],
      'chat paginado: ultimas 2 + cursor (500#270)')
d2 = a.get(f"/clubs/{cid}?messages_limit=2&messages_before_id={d['messages_next_before_id']}").get_json() or {}
check([m['content'] for m in d2['messages']] == ['msg1', 'msg2'],
      'chat paginado: pagina anterior pelo cursor (500#270)')
d = a.get(f'/clubs/{cid}?members_limit=0&messages_limit=lixo').get_json() or {}
# Ciclo 13: eco members_limit fora do slim; padrao segue (500).
check('members_limit' not in d and len(d.get('messages', [])) == 5,
      'paginacao invalida cai no padrao (500#270)')
feed = (d.get('extra') or {}).get('feed') or []
check(feed and all('detail' not in f for f in feed),
      'feed sem detail no payload (500#306)')
from blueprints.social import _club_event
with get_db() as conn:
    _club_event(conn, cid, 'beta143alice', 'settings', 'y')
    kinds = [r[0] for r in conn.execute(
        "SELECT kind FROM club_events WHERE club_id=? ORDER BY id", (cid,))]
check('join' in kinds and kinds.count('settings') == 1,
      f'retencao 180d apaga velho mas preserva join anti-farm (500#306) {kinds}')

# --- estorno de presente: helper credita uma vez, clampado ---
from blueprints.social import _refund_gift_to_sender
with get_db() as conn:
    antes = conn.execute("SELECT coins FROM users WHERE username='beta143alice'").fetchone()[0]
    valor = _refund_gift_to_sender(conn, {'item_id': 'inexistente142',
                                          'item_price': 50, 'fee': 5,
                                          'sender': 'beta143alice'})
    depois = conn.execute("SELECT coins FROM users WHERE username='beta143alice'").fetchone()[0]
check(depois - antes == valor == 55, f'estorno unico credita preco+taxa (300#94) {valor}')

print('ERROS:', errors) if errors else print('TODOS OK')
sys.exit(1 if errors else 0)
