"""Beta 163 (frente backend) — 500#67: aceite dos termos tambem no
cadastro/login Google e no cliente antigo.

Decisao de UX provada aqui: ninguem e bloqueado nem ve tela nova; a
tela de autenticacao ja exibe os links de Privacidade/Termos (e o
checkbox no modo cadastro). O registro guarda versao vigente +
instante + "via": checkbox explicito ("password_register") nao se
confunde com uso continuado ("google_signup"/"google_login"/
"google_link"/"password_login"). Registro valido da versao vigente
nunca e reescrito no login; ausente/corrompido/versao velha e
completado no proximo login (senha ou Google). Cliente antigo sem o
campo cadastra sem registro (e sem herdar o de dono anterior do
nick); o dele nasce no proximo login. Excluir a conta apaga o
registro.

DATABASE_PATH=/tmp/beta163_backend.db python3 tests/test_beta163_backend.py
"""
import itertools
import json
import os
import secrets
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta163_backend.db')

import xadrez  # noqa: E402
from core.config import TERMS_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402

from _csrf_client import install as _install_csrf_client  # noqa: E402

app = _install_csrf_client(xadrez.app)
google = xadrez.oauth.google
errors = []
suffix = secrets.token_hex(3)
_ips = itertools.count(1)


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    # IP distinto por cliente: cadastro/login tem teto por IP
    # (Beta 121) e o teste cadastra varias contas no mesmo minuto.
    cli = app.test_client()
    cli.environ_base['REMOTE_ADDR'] = '10.163.0.%d' % next(_ips)
    return cli


def fake_token(profile):
    google.authorize_access_token = lambda: {'userinfo': profile}


def callback(cli):
    # Mesma fixture de tests/test_google_login.py: intencao do fluxo
    # (Beta 137) e frescor p/ vinculo, como o clique real faria.
    with cli.session_transaction() as sess:
        current = sess.get('username')
        if current:
            sess['auth_method'] = 'password'
            sess['auth_time'] = time.time()
        sess['google_intent'] = {
            'intent': 'link' if current else 'login',
            'username': current or None,
            'issued_at': time.time(),
        }
    return cli.get('/auth/google/callback')


def record(username):
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM server_state WHERE key = ?",
            ('terms_accepted:' + username.casefold(),)).fetchone()
    if row is None:
        return None
    try:
        return json.loads(row[0])
    except ValueError:
        return {'_raw': row[0]}


def seed_record(username, value):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ('terms_accepted:' + username.casefold(), value))


def drop_record(username):
    with get_db() as conn:
        conn.execute("DELETE FROM server_state WHERE key = ?",
                     ('terms_accepted:' + username.casefold(),))


def fresh(record_dict, via):
    return bool(record_dict) \
        and record_dict.get('version') == TERMS_VERSION \
        and abs(int(record_dict.get('accepted_at', 0)) - time.time()) < 120 \
        and record_dict.get('via') == via


# --- 1) conta Google nova nasce com versao+instante+via ---
sub_new = 'g163-new-' + suffix
fake_token({'sub': sub_new, 'email': 'novo163@example.com',
            'email_verified': True, 'name': 'Novo163' + suffix})
r = callback(client())
check(r.status_code == 302 and r.headers['Location'].endswith('/'),
      'callback Google novo redireciona p/ o jogo')
with get_db() as conn:
    row = conn.execute("SELECT username FROM users WHERE google_sub = ?",
                       (sub_new,)).fetchone()
google_user = row[0] if row else ''
check(bool(google_user), 'conta Google nova criada')
check(fresh(record(google_user), 'google_signup'),
      'cadastro Google grava aceite (versao+instante, via google_signup)')

# --- 2) login Google repetido nao reescreve registro valido ---
seed_record(google_user, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'password_register'}))
callback(client())
rec = record(google_user)
check(rec.get('accepted_at') == 1700000000
      and rec.get('via') == 'password_register',
      'login Google preserva aceite valido (instante e via originais)')

# --- 3) existente sem registro completa no login Google ---
drop_record(google_user)
callback(client())
check(fresh(record(google_user), 'google_login'),
      'existente sem registro ganha aceite no login Google')

# --- 4) versao velha e atualizada no login Google ---
seed_record(google_user, json.dumps(
    {'version': '2000-01-01', 'accepted_at': 1700000000,
     'via': 'google_signup'}))
callback(client())
check(fresh(record(google_user), 'google_login'),
      'versao velha dos termos e atualizada no login Google')

# --- 5) recusa do Google nao grava aceite nem conta ---
with get_db() as conn:
    before = conn.execute(
        "SELECT COUNT(*) FROM server_state WHERE key LIKE 'terms_accepted:%'"
    ).fetchone()[0]
fake_token({'sub': 'g163-bad-' + suffix, 'email': 'x@example.com',
            'email_verified': False, 'name': 'Recusado163' + suffix})
r = callback(client())
with get_db() as conn:
    after = conn.execute(
        "SELECT COUNT(*) FROM server_state WHERE key LIKE 'terms_accepted:%'"
    ).fetchone()[0]
    bad_user = conn.execute(
        "SELECT 1 FROM users WHERE google_sub = ?",
        ('g163-bad-' + suffix,)).fetchone()
check('google_error=email_not_verified' in r.headers.get('Location', '')
      and after == before and bad_user is None,
      'recusa do Google nao cria conta nem aceite')

# --- 6) cadastro por senha com checkbox: via explicita, login preserva ---
alice = 'b163a' + suffix
c = client()
r = c.post('/register', json={'username': alice,
                              'password': 'senha-forte-163',
                              'terms_accepted': True,
                              'terms_version': TERMS_VERSION})
check(r.status_code == 200, 'cadastro com aceite (%s)' % r.status_code)
check(fresh(record(alice), 'password_register'),
      'cadastro por senha grava via password_register')
seed_record(alice, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'password_register'}))
r = client().post('/login', json={'username': alice,
                                  'password': 'senha-forte-163'})
check(r.status_code == 200
      and record(alice).get('accepted_at') == 1700000000,
      'login por senha preserva aceite valido')

# --- 7) registro corrompido e refeito no login por senha ---
seed_record(alice, 'lixo{{{')
r = client().post('/login', json={'username': alice,
                                  'password': 'senha-forte-163'})
check(r.status_code == 200 and fresh(record(alice), 'password_login'),
      'registro corrompido e refeito no login (via password_login)')

# --- 8) cliente antigo: cadastra sem registro; login recusado nao
#        grava; login certo completa ---
bob = 'b163b' + suffix
r = client().post('/register', json={'username': bob,
                                     'password': 'senha-forte-163'})
check(r.status_code == 200 and record(bob) is None,
      'cliente antigo cadastra sem registro inventado')
r = client().post('/login', json={'username': bob,
                                  'password': 'senha-errada-163'})
check(r.status_code == 401 and record(bob) is None,
      'login recusado nao grava aceite')
r = client().post('/login', json={'username': bob,
                                  'password': 'senha-forte-163'})
check(r.status_code == 200 and fresh(record(bob), 'password_login'),
      'cliente antigo ganha aceite no proximo login')

# --- 9) nick recriado nao herda aceite do dono anterior ---
carol = 'b163c' + suffix
seed_record(carol, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'password_register'}))
r = client().post('/register', json={'username': carol,
                                     'password': 'senha-forte-163'})
check(r.status_code == 200 and record(carol) is None,
      'cadastro antigo em nick com aceite obsoleto apaga a heranca')
dave = 'b163d' + suffix
seed_record(dave, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'google_signup'}))
r = client().post('/register', json={'username': dave,
                                     'password': 'senha-forte-163',
                                     'terms_accepted': True,
                                     'terms_version': TERMS_VERSION})
check(r.status_code == 200 and fresh(record(dave), 'password_register'),
      'cadastro com checkbox sobrescreve aceite obsoleto do nick')

# --- 10) vincular Google em conta sem registro completa (google_link) ---
erin = 'b163e' + suffix
c = client()
r = c.post('/register', json={'username': erin,
                              'password': 'senha-forte-163'})
check(r.status_code == 200 and record(erin) is None,
      'conta p/ vinculo nasce sem registro (cliente antigo)')
fake_token({'sub': 'g163-link-' + suffix, 'email': 'link163@example.com',
            'email_verified': True, 'name': 'Link163'})
r = callback(c)
check(r.status_code == 302 and fresh(record(erin), 'google_link'),
      'vinculo Google completa o aceite (via google_link)')

# --- 11) excluir a conta apaga o registro ---
frank = 'b163f' + suffix
c = client()
r = c.post('/register', json={'username': frank,
                              'password': 'senha-forte-163',
                              'terms_accepted': True,
                              'terms_version': TERMS_VERSION})
check(r.status_code == 200 and record(frank) is not None,
      'conta p/ exclusao tem registro')
r = c.post('/account/delete', json={'confirmation': frank,
                                    'password': 'senha-forte-163'})
check(r.status_code == 200 and record(frank) is None,
      'excluir a conta apaga o registro de aceite (%s)' % r.status_code)

print()
sys.exit(1 if errors else 0)
