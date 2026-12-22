"""Ciclo 1 (relato do Gabriel, 2026-12-18): sair/trocar de conta.

- Sair nao pede senha (front nem back).
- Falha do POST /logout nao finge que saiu (front confere res.ok).
- Apos sair, tela limpa no modo LOGIN (Beta 357: termos/data so
  ao criar outra conta); botao "Entrar com outra conta" visivel.
- Trocar conta Google so com Google configurado; navegacao p/
  /auth/google sem config volta p/ home com erro legivel, sem JSON cru.

DATABASE_PATH=/tmp/ciclo1.db python3 tests/test_ciclo1_conta.py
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


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
xz = read('xadrez.py')

# --- Front: sair sem senha, bloco proprio, outra conta ---------------
check('Sair / trocar de conta' in tpl and 'Sair não pede senha' in tpl,
      'bloco proprio de sair/trocar conta, longe dos campos de senha')
check('>Entrar com outra conta</button>' in tpl,
      'botao Entrar com outra conta visivel')
check('id="btn-switch-google-account"' in tpl
      and "classList.toggle('hidden', !(googleAuthEnabled && userData.google_linked))" in tpl,
      'trocar conta Google so aparece se Google configurado e vinculado (Ciclo 5)')
logout_src = tpl.split('async function logout(')[1].split(
    'async function switchGoogleAccount')[0]
check('uiPrompt' not in logout_src and 'prompt(' not in logout_src,
      'logout() nao le nem pede senha')
check("if (!_logoutRes || !_logoutRes.ok)" in logout_src
      and 'Não foi possível sair' in logout_src,
      'logout() confere res.ok e avisa se falhar (nao finge que saiu)')
check('logoutInFlight' in logout_src, 'logout() tem guarda de duplo toque')
check('authIsLogin = true;' in logout_src
      and 'updateAuthCopy();' in logout_src
      and "_terms.checked = false" in logout_src,
      'apos sair, tela limpa no modo login (termos desmarcados, sem termos de novo)')
switch_src = tpl.split('async function switchGoogleAccount')[1][:900]
check("fetch('/auth/config'" in switch_src
      and 'if (!googleAuthEnabled)' in switch_src,
      'trocar Google confirma config antes de deslogar')
check('redirect("/?google_error=not_configured")' in xz,
      '/auth/google sem config redireciona, sem JSON cru')
check('not_configured:' in tpl and 'email_not_verified:' in tpl,
      'erros do Google com mensagem certa por codigo')

check("cfg-sec-${target}`)?.scrollIntoView" not in tpl,
      'abrir Configuracoes nao rola a tela sozinha')
check("contains('capybara-no-animations')" in tpl
      and "contains('reduce-animations')" not in tpl,
      'interruptor de animacoes alcanca as pecas')
check('auth-mascot' in tpl and 'capy-screen-in' in tpl,
      'auth com mascote SVG e transicao de tela leve')
studies = read('static', 'capybara-studies.js')
check('gambitQueue.splice(0, 50)' in studies
      and 'gambit_ids: batches.length ? [] : gambitIds' not in studies,
      'sync de Estudos loteia gambitos (nao trava com >300)')

# --- Back: sair sem senha e criar outra conta no mesmo cliente -------
from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PASSWORD = 'ciclo1!senha'  # ficticia, so teste local descartavel


def client():
    limiter._requests.clear()
    return app.test_client()


c = client()
r = c.post('/register', json={'username': 'ciclo1a', 'password': PASSWORD})
check(r.status_code == 200, f'cadastro A ({r.status_code})')
check(c.get('/auth/me').status_code == 200, 'A logado')
r = c.post('/logout')  # sem corpo, sem senha
check(r.status_code == 200, f'sair sem senha = 200 ({r.status_code})')
check(c.get('/auth/me').status_code == 401, 'apos sair, auth/me = 401')
r = c.post('/register', json={'username': 'ciclo1b', 'password': 'outra!senha9'})
check(r.status_code == 200, f'criar conta B no mesmo cliente ({r.status_code})')
me = c.get('/auth/me').get_json() or {}
check(me.get('username') == 'ciclo1b',
      f'cai na conta nova B, nao na antiga ({me.get("username")})')
r = c.post('/logout')
check(r.status_code == 200 and c.get('/auth/me').status_code == 401,
      'sair de B tambem sem senha')
r = client().post('/logout')
check(r.status_code == 200, 'logout anonimo idempotente')
r = client().get('/auth/google')
check(r.status_code in (302, 303)
      and 'google_error=not_configured' in (r.headers.get('Location') or ''),
      f'/auth/google sem config volta p/ home ({r.status_code})')

# --- Ranking online por modo + purge + server_time ------------------
from core.db import get_db  # noqa: E402
user_py = read('blueprints', 'user.py')
check(all(t in user_py for t in
          ('daily_missions', 'diploma_claims', 'user_showcase',
           'pentacoin_grants')),
      'excluir conta apaga diaria/diplomas/vitrine/grant pentacoin')
check('"server_time": time.time()' in read('blueprints', 'game.py'),
      '/state manda server_time (guarda anti-estado-velho viva)')
c2 = client()
c2.post('/register', json={'username': 'ciclo1rank', 'password': PASSWORD})
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 500 WHERE username = 'ciclo1rank'")
    conn.execute("INSERT INTO online_profiles (username, mode, rating) "
                 "VALUES ('ciclo1rank', 'bullet', 2500) "
                 "ON CONFLICT(username, mode) DO UPDATE SET rating = 2500")
    for i in range(105):
        conn.execute("INSERT OR IGNORE INTO users (username, password, rating) "
                     "VALUES (?, 'x', 1000)", (f'ciclo1fill{i}',))
limiter._requests.clear()
data = c2.get('/ranking/online?mode=bullet').get_json() or {}
check(data.get('current_user_rating') == 2500,
      f"banner usa rating do modo bullet ({data.get('current_user_rating')})")
check((data.get('current_user_rank') or 999) <= 10,
      f"posicao pelo bullet, nao pelo global ({data.get('current_user_rank')})")
limiter._requests.clear()
res = (c2.get('/ranking/search?kind=online&mode=bullet&q=ciclo1rank')
       .get_json() or {}).get('results') or []
check(bool(res) and res[0].get('rating') == 2500,
      f"busca online usa rating do modo ({res[:1]})")

print()
sys.exit(1 if errors else 0)
