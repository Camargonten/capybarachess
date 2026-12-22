"""Beta 163 (frente backend) — 500#67, contrato atualizado na
rodada 354/355 (Kids/LGPD).

Contrato antigo (Beta 163): login/cadastro Google gravava aceite
em server_state por uso continuado, sobrescrevendo o registro.
Contrato novo: aceite e clique real nos Termos E na Privacidade,
append-only em legal_acceptances por user_id; login e Google
NUNCA gravam aceite em silencio. Conta Google nova e cliente
antigo nascem age_band=unknown com carencia de 30 dias registrada
e modal de declaracao; declarar/reaceitar cria linhas novas sem
apagar as antigas. Nick recriado nao herda aceite (outro user_id)
nem a marca obsoleta em server_state. Excluir a conta apaga os
aceites.

DATABASE_PATH=/tmp/beta163_backend.db python3 tests/test_beta163_backend.py
"""
import itertools
import json
import os
import secrets
import sys
import time
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta163_backend.db')

import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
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
    cli = app.test_client()
    cli.environ_base['REMOTE_ADDR'] = '10.163.0.%d' % next(_ips)
    return cli


def fake_token(profile):
    google.authorize_access_token = lambda: {'userinfo': profile}


def callback(cli):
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


def user_row(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT id, age_band, legal_grace_until, "
            "password_set_by_user FROM users WHERE username = ?",
            (username,)).fetchone()


def acceptances(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT a.document, a.version, a.via "
            "FROM legal_acceptances a JOIN users u ON u.id = a.user_id "
            "WHERE u.username = ? ORDER BY a.id",
            (username,)).fetchall()


def legacy_mark(username):
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM server_state WHERE key = ?",
            ('terms_accepted:' + username.casefold(),)).fetchone()
    return row[0] if row else None


def seed_mark(username, value):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ('terms_accepted:' + username.casefold(), value))


def legal_payload(**extra):
    payload = {'terms_accepted': True, 'terms_version': TERMS_VERSION,
               'privacy_accepted': True,
               'privacy_version': PRIVACY_VERSION}
    payload.update(extra)
    return payload


def birthdate_years_ago(years):
    today = date.today()
    try:
        return today.replace(year=today.year - years).isoformat()
    except ValueError:
        return today.replace(year=today.year - years,
                             day=28).isoformat()


# --- 1) conta Google nova: unknown + carencia, sem aceite inventado ---
sub_new = 'g163-new-' + suffix
fake_token({'sub': sub_new, 'email': 'novo163@example.com',
            'email_verified': True, 'name': 'Novo163' + suffix})
gcli = client()
r = callback(gcli)
check(r.status_code == 302 and r.headers['Location'].endswith('/'),
      'callback Google novo redireciona p/ o jogo')
with get_db() as conn:
    row = conn.execute("SELECT username FROM users WHERE google_sub = ?",
                       (sub_new,)).fetchone()
google_user = row[0] if row else ''
check(bool(google_user), 'conta Google nova criada')
urow = user_row(google_user)
check(urow[1] == 'unknown' and urow[2] > int(time.time()),
      'conta Google nova unknown com carencia registrada')
check(urow[3] == 0, 'conta Google nova sem senha definida pelo dono')
check(acceptances(google_user) == []
      and legacy_mark(google_user) is None,
      'cadastro Google nao inventa aceite')

# --- 2) login Google repetido nao grava nem prorroga carencia ---
grace_before = urow[2]
callback(client())
check(acceptances(google_user) == []
      and user_row(google_user)[2] == grace_before,
      'login Google nao grava aceite nem prorroga carencia')

# --- 3) declarar idade + aceitar cria as duas linhas ---
r = gcli.post('/account/legal/declare', json=legal_payload(
    birthdate=birthdate_years_ago(30)))
check(r.status_code == 200, 'declaracao do Google aceita')
rows = acceptances(google_user)
check(len(rows) == 2
      and {row[0] for row in rows} == {'terms', 'privacy'}
      and all(row[2] == 'declare_age' for row in rows),
      'declaracao grava Termos+Privacidade append-only')

# --- 4) versao velha: login nao atualiza; reaceite soma linhas ---
with get_db() as conn:
    conn.execute(
        "INSERT INTO legal_acceptances (user_id, username, document,"
        " version, via, accepted_at) VALUES (?, ?, 'terms',"
        " '2000-01-01', 'password_register', 1700000000)",
        (urow[0], google_user))
callback(client())
check(len(acceptances(google_user)) == 3,
      'login nao atualiza versao velha em silencio')
r = gcli.post('/account/legal/accept', json=legal_payload())
rows = acceptances(google_user)
check(r.status_code == 200 and len(rows) == 5
      and any(row[1] == '2000-01-01' for row in rows),
      'reaceite soma linhas novas e mantem as antigas')

# --- 5) recusa do Google nao cria conta nem aceite ---
with get_db() as conn:
    before = conn.execute(
        "SELECT COUNT(*) FROM legal_acceptances").fetchone()[0]
fake_token({'sub': 'g163-bad-' + suffix, 'email': 'x@example.com',
            'email_verified': False, 'name': 'Recusado163' + suffix})
r = callback(client())
with get_db() as conn:
    after = conn.execute(
        "SELECT COUNT(*) FROM legal_acceptances").fetchone()[0]
    bad_user = conn.execute(
        "SELECT 1 FROM users WHERE google_sub = ?",
        ('g163-bad-' + suffix,)).fetchone()
check('google_error=email_not_verified' in r.headers.get('Location', '')
      and after == before and bad_user is None,
      'recusa do Google nao cria conta nem aceite')

# --- 6) cadastro por senha completo: via explicita, login preserva ---
alice = 'b163a' + suffix
c = client()
r = c.post('/register', json=legal_payload(
    username=alice, password='senha-forte-163',
    birthdate=birthdate_years_ago(25)))
check(r.status_code == 200, 'cadastro completo (%s)' % r.status_code)
rows = acceptances(alice)
check(len(rows) == 2
      and all(row[2] == 'password_register' for row in rows),
      'cadastro por senha grava via password_register')
r = client().post('/login', json={'username': alice,
                                  'password': 'senha-forte-163'})
check(r.status_code == 200 and len(acceptances(alice)) == 2,
      'login por senha nao regrava aceite')

# --- 7) marca corrompida antiga nao vira aceite no login ---
seed_mark(alice, 'lixo{{{')
r = client().post('/login', json={'username': alice,
                                  'password': 'senha-forte-163'})
check(r.status_code == 200 and len(acceptances(alice)) == 2,
      'marca corrompida ignorada, sem aceite inventado')

# --- 8) cliente antigo: unknown+carencia; login nao completa ---
bob = 'b163b' + suffix
bcli = client()
r = bcli.post('/register', json={'username': bob,
                                 'password': 'senha-forte-163'})
check(r.status_code == 200 and acceptances(bob) == []
      and user_row(bob)[1] == 'unknown',
      'cliente antigo cadastra unknown sem registro inventado')
r = client().post('/login', json={'username': bob,
                                  'password': 'senha-errada-163'})
check(r.status_code == 401 and acceptances(bob) == [],
      'login recusado nao grava aceite')
r = bcli.post('/login', json={'username': bob,
                              'password': 'senha-forte-163'})
check(r.status_code == 200 and acceptances(bob) == []
      and r.get_json().get('needs_legal_action') is True,
      'login certo nao completa aceite: modal deve aparecer')

# --- 9) nick recriado nao herda aceite nem marca obsoleta ---
carol = 'b163c' + suffix
seed_mark(carol, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'password_register'}))
r = client().post('/register', json={'username': carol,
                                     'password': 'senha-forte-163'})
check(r.status_code == 200 and acceptances(carol) == []
      and legacy_mark(carol) is None,
      'cadastro em nick com marca obsoleta apaga a heranca')
dave = 'b163d' + suffix
seed_mark(dave, json.dumps(
    {'version': TERMS_VERSION, 'accepted_at': 1700000000,
     'via': 'google_signup'}))
r = client().post('/register', json=legal_payload(
    username=dave, password='senha-forte-163',
    birthdate=birthdate_years_ago(25)))
rows = acceptances(dave)
check(r.status_code == 200 and len(rows) == 2
      and legacy_mark(dave) is None,
      'cadastro completo grava aceite proprio e limpa a marca')

# --- 10) vincular Google nao completa aceite ---
erin = 'b163e' + suffix
c = client()
r = c.post('/register', json={'username': erin,
                              'password': 'senha-forte-163'})
check(r.status_code == 200 and acceptances(erin) == [],
      'conta p/ vinculo nasce sem registro (cliente antigo)')
fake_token({'sub': 'g163-link-' + suffix, 'email': 'link163@example.com',
            'email_verified': True, 'name': 'Link163'})
r = callback(c)
check(r.status_code == 302 and acceptances(erin) == [],
      'vinculo Google nao inventa aceite')

# --- 11) excluir a conta apaga os aceites ---
frank = 'b163f' + suffix
c = client()
r = c.post('/register', json=legal_payload(
    username=frank, password='senha-forte-163',
    birthdate=birthdate_years_ago(25)))
uid_frank = user_row(frank)[0]
check(r.status_code == 200 and len(acceptances(frank)) == 2,
      'conta p/ exclusao tem aceites')
r = c.post('/account/delete', json={'confirmation': frank,
                                    'password': 'senha-forte-163'})
with get_db() as conn:
    left = conn.execute(
        "SELECT COUNT(*) FROM legal_acceptances WHERE user_id = ?",
        (uid_frank,)).fetchone()[0]
check(r.status_code == 200 and left == 0,
      'excluir a conta apaga os aceites (%s)' % r.status_code)

print()
sys.exit(1 if errors else 0)
