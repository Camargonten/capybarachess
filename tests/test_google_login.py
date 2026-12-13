"""Teste do login com Google sem acessar o Google: simula o retorno do OAuth (callback) e confere as regras.

    DATABASE_PATH=/tmp/google.db python3 tests/test_google_login.py

Não prova que as credenciais do Google Cloud estão corretas (isso só se testa clicando em
"Continuar com Google" com GOOGLE_CLIENT_ID/SECRET reais), mas garante a lógica do servidor.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402

from _csrf_client import install as _install_csrf_client

app = _install_csrf_client(xadrez.app)
google = xadrez.oauth.google
errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def fake_token(profile):
    google.authorize_access_token = lambda: {"userinfo": profile}


def callback(client, **kwargs):
    # Beta 137 (500#66/#71): o callback exige a intencao gravada no
    # inicio do fluxo (/auth/google) e, p/ vincular Google novo,
    # sessao com auth_method password/google recente. A fixture
    # semeia os dois como o fluxo real faria (login por senha +
    # clique em "Continuar com Google"), mantendo as assercoes.
    with client.session_transaction() as sess:
        current = sess.get('username')
        if current:
            sess['auth_method'] = 'password'
            sess['auth_time'] = time.time()
        sess['google_intent'] = {
            'intent': 'link' if current else 'login',
            'username': current or None,
            'issued_at': time.time(),
        }
    return client.get('/auth/google/callback', **kwargs)


def row(sql, params=()):
    with get_db() as conn:
        return conn.execute(sql, params).fetchone()


# 1) primeiro login Google cria conta nova, com bandeira vinda do idioma da conta Google
fake_token({"sub": "g-111", "email": "ana@example.com", "email_verified": True, "name": "Ana Souza", "locale": "pt-BR"})
client = app.test_client()
response = callback(client)
check(response.status_code == 302 and response.headers['Location'].endswith('/'), 'callback redireciona para o jogo')
user = row("SELECT username, country_code, country_locked, google_email FROM users WHERE google_sub = ?", ('g-111',))
check(user is not None and user['google_email'] == 'ana@example.com', 'conta criada com o e-mail do Google')
check(user is not None and user['country_code'] == 'BR' and user['country_locked'] == 1, 'bandeira BR fixada a partir do Google')
me = client.get('/auth/me').get_json()
check(me.get('username') == (user['username'] if user else None), 'sessão aberta depois do login Google')

# 2) mesmo Google de novo não duplica a conta
other = app.test_client()
callback(other)
check(row("SELECT COUNT(*) AS n FROM users WHERE google_sub = ?", ('g-111',))['n'] == 1, 'segundo login Google reaproveita a conta')

# 3) e-mail não verificado é recusado
fake_token({"sub": "g-222", "email": "x@example.com", "email_verified": False})
r = callback(app.test_client())
check(r.status_code == 302 and 'google_error=email_not_verified' in r.headers.get('Location', ''), 'e-mail não verificado é recusado')

# 4) conta de senha vincula o Google (mantém nick) e a bandeira fica fixa
legacy = app.test_client()
legacy.post('/register', json={'username': 'conta senha', 'password': 'Teste#1234'})
fake_token({"sub": "g-333", "email": "senha@example.com", "email_verified": True, "name": "Senha", "locale": "en-US"})
callback(legacy)
linked = row("SELECT google_sub, country_code, country_locked FROM users WHERE username = ?", ('conta senha',))
check(linked['google_sub'] == 'g-333' and linked['country_code'] == 'US' and linked['country_locked'] == 1, 'conta com senha vinculou o Google e fixou a bandeira')

# 5) o mesmo Google não pode ser vinculado a outra conta
second = app.test_client()
second.post('/register', json={'username': 'outra conta', 'password': 'Teste#1234'})
response = callback(second)
check('google_already_linked' in response.headers.get('Location', ''), 'Google já vinculado não é reutilizado em outra conta')

# 6) falha do OAuth devolve erro e não abre sessão
def broken():
    raise RuntimeError('token inválido')
google.authorize_access_token = broken
r = callback(app.test_client())
check(r.status_code == 302 and 'google_error=validation_failed' in r.headers.get('Location', ''), 'falha na validação do Google volta para a tela inicial')

# 7) Google sem região: a bandeira vem do idioma do aparelho (uma única vez); sem região em nenhum lugar, fica sem bandeira
from core.security import country_from_accept_language  # noqa: E402
check(country_from_accept_language('pt-BR,pt;q=0.9,en-US;q=0.8') == 'BR', 'Accept-Language pt-BR vira BR')
check(country_from_accept_language('en;q=0.9,pt-BR;q=0.8') == 'BR', 'usa o primeiro idioma que traz região')
check(country_from_accept_language('pt,en;q=0.5') == '' and country_from_accept_language('') == '', 'sem região não inventa bandeira')
check(country_from_accept_language('es-419,es;q=0.9') == '', 'região numérica (América Latina) não vira bandeira')
fake_token({"sub": "g-444", "email": "sem-regiao@example.com", "email_verified": True, "name": "Sem Regiao", "locale": "pt"})
no_region = app.test_client()
callback(no_region, headers={'Accept-Language': 'pt-BR,pt;q=0.9'})
check(row("SELECT country_code FROM users WHERE google_sub = ?", ('g-444',))['country_code'] == 'BR', 'callback sem região do Google usa a região do idioma do aparelho')
fake_token({"sub": "g-555", "email": "vazio@example.com", "email_verified": True, "name": "Vazio"})
empty = app.test_client()
callback(empty, headers={'Accept-Language': 'en'})
check(row("SELECT country_code FROM users WHERE google_sub = ?", ('g-555',))['country_code'] == '', 'sem região em lugar nenhum a conta fica sem bandeira')
data = empty.post('/auth/country/detect', headers={'Accept-Language': 'pt-BR'}).get_json()
check(data.get('country_code') == 'BR' and data.get('detected') is True, 'botão "Detectar bandeira" define o país quando está vazio')
data = empty.post('/auth/country/detect', headers={'Accept-Language': 'en-US'}).get_json()
check(data.get('country_code') == 'BR' and data.get('detected') is False, 'depois de definida a bandeira não muda mais')
password_only = app.test_client()
password_only.post('/register', json={'username': 'so senha', 'password': 'Teste#1234'})
check(password_only.post('/auth/country/detect', headers={'Accept-Language': 'pt-BR'}).status_code == 403, 'conta sem Google não recebe bandeira')
check(app.test_client().post('/auth/country/detect').status_code == 401, 'detectar bandeira exige login')

print()
sys.exit(1 if errors else 0)
