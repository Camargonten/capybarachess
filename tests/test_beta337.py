"""Beta 337 (sobre o ZIP da Beta 336 enviado pelo Gabriel).

1. Diplomas em pergaminho igual ao print de 14/12: card grande,
   gradiente por raridade (comum creme, raro azul, epico roxo,
   lendario dourado com coroa + selo de cera), raridade em
   maiusculas no canto superior direito, descricao, progresso/
   recompensa no canto inferior direito, botoes legiveis 44px.
   Bloqueado cinzento legivel. Sem aba Pentacoin.
2. Resgatar/fixar: claim credita 1x (duplo e concorrente nao
   duplicam), incompleto e ja-resgatado recusados com motivos
   separados, fixar/desfixar respeita showcase_limit 3 e 4,
   persiste, item nao conquistado recusado; cliente com trava
   anti-clique-duplo que sempre reseta (vitrine cheia inclusive),
   erro do servidor com motivo, rede com mensagem propria, load
   com trava/cache/erro visivel, render so da sub-aba ativa e
   sem grayscale no card de selo.
3. Import que faltava na 336 (resolve_user_ban_status): login
   volta a funcionar.

DATABASE_PATH=/tmp/b337.db python3 tests/test_beta337.py
"""
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b337.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.config import APP_VERSION  # noqa: E402
from _versao import APP_VERSION as _APP_VERSION_ESPERADA, SW_V  # re-travado ciclo 3: gate literal fica no test_beta345_gate
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!337xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:200])
    return c


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


check(APP_VERSION == _APP_VERSION_ESPERADA, 'APP_VERSION consistente com core/config.py')
check(f'capybara-beta-shell-{SW_V}' in read('static', 'sw.js'),
      'service worker na beta corrente')

# --- login (import que faltava na 336) ---
c_login = client('login337')
c_login2 = app.test_client()
r = c_login2.post('/login', json={'username': 'login337', 'password': PW})
check(r.status_code == 200, f'login funciona (veio {r.status_code})')

# --- resgatar: 1x, duplo, incompleto, inexistente ---
c = client('diploma337')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 100 WHERE username = 'diploma337'")
    conn.execute(
        "INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('diploma337', 'abc:1', 'abc')")
    conn.commit()
r = c.post('/achievements/diplomas/claim', json={'key': 'abc_half'})
check(r.status_code == 409
      and r.get_json().get('error') == 'Diploma ainda nao concluido.',
      'claim incompleto recusado com motivo proprio')
r = c.post('/achievements/diplomas/claim', json={'key': 'abc_start'})
check(r.status_code == 200 and r.get_json().get('coins') == 140,
      'claim credita +40 uma vez')
r = c.post('/achievements/diplomas/claim', json={'key': 'abc_start'})
check(r.status_code == 409
      and r.get_json().get('error') == 'Diploma ja resgatado.',
      'claim duplo recusado com motivo proprio')
r = c.post('/achievements/diplomas/claim', json={'key': 'nao_existe'})
check(r.status_code == 404, 'claim de diploma inexistente recusado')
with get_db() as conn:
    coins = conn.execute(
        "SELECT coins FROM users WHERE username = 'diploma337'"
    ).fetchone()[0]
check(coins == 140, f'saldo sem duplicar (veio {coins})')

# --- resgatar concorrente: 8 requisicoes, 1 credito ---
client('conc337')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 0 WHERE username = 'conc337'")
    conn.execute(
        "INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('conc337', 'abc:1', 'abc')")
    conn.commit()
results = []


# Logins antes (sequenciais): o alvo da corrida e o claim, nao o
# login — logar dentro da thread esbarrava no rate limit de login.
conc_clients = []
for _ in range(8):
    limiter._requests.clear()
    cc = app.test_client()
    rr = cc.post('/login', json={'username': 'conc337', 'password': PW})
    assert rr.status_code == 200, rr.status_code
    conc_clients.append(cc)
limiter._requests.clear()


def worker(cc):
    rr = cc.post('/achievements/diplomas/claim', json={'key': 'abc_start'})
    results.append(rr.status_code)


threads = [threading.Thread(target=worker, args=(cc,))
           for cc in conc_clients]
for t in threads:
    t.start()
for t in threads:
    t.join()
check(results.count(200) == 1 and results.count(409) == 7,
      f'claim concorrente: 1 sucesso, 7 recusas (veio {sorted(results)})')
with get_db() as conn:
    coins = conn.execute(
        "SELECT coins FROM users WHERE username = 'conc337'").fetchone()[0]
    claims = conn.execute(
        "SELECT COUNT(*) FROM diploma_claims WHERE username = 'conc337'"
    ).fetchone()[0]
check(coins == 40 and claims == 1,
      f'concorrente creditou 1x (coins={coins}, claims={claims})')

# --- fixar/desfixar com limite 3 e 4 ---
c3 = client('vitrine337')
with get_db() as conn:
    for i in range(21):  # Ciclo 4 (c): abc_full exige 21 capitulos (Ciclo 2)
        conn.execute(
            "INSERT INTO study_solved (username, puzzle_id, theme) "
            "VALUES (?, ?, 'abc')", ('vitrine337', f'abc:{i}'))
    conn.execute(
        "INSERT INTO achievements (username, seal, earned_at) "
        "VALUES ('vitrine337', 'C', '2026-12-15')")
    conn.commit()
r = c3.get('/achievements')
check(r.get_json().get('showcase_limit') == 3, 'limite padrao 3')
quatro = ['seal:C', 'diploma:abc_start', 'diploma:abc_half',
          'diploma:abc_full']
r = c3.post('/achievements/showcase', json={'items': quatro})
check(r.status_code == 400
      and r.get_json().get('error') == 'Escolha ate 3 itens.',
      '4 itens sem slot premium recusados dizendo o teto')
r = c3.post('/achievements/showcase', json={'items': quatro[:3]})
check(r.status_code == 200, 'fixar 3 funciona')
r = c3.get('/achievements')
check(r.get_json().get('showcase') == quatro[:3],
      'vitrine persiste apos recarregar')
r = c3.post('/achievements/showcase',
            json={'items': ['diploma:study_all']})
check(r.status_code == 409, 'fixar nao conquistado recusado')
r = c3.post('/achievements/showcase', json={'items': []})
check(r.status_code == 200 and r.get_json().get('showcase') == [],
      'desfixar tudo funciona')
with get_db() as conn:
    conn.execute(
        "UPDATE users SET inventory = '[\"showcase_slot_penta\"]' "
        "WHERE username = 'vitrine337'")
    conn.commit()
r = c3.get('/achievements')
check(r.get_json().get('showcase_limit') == 4,
      'showcase_limit 4 com slot premium')
r = c3.post('/achievements/showcase', json={'items': quatro})
check(r.status_code == 200, 'fixar 4 com slot premium funciona')
r = c3.post('/achievements/showcase',
            json={'items': quatro + ['diploma:kids_start']})
check(r.status_code == 400, '5 itens recusados mesmo com premium')

# --- cliente: pergaminho, travas, render, erros ---
html = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')
for rarity in ('comum', 'raro', 'epico', 'lendario'):
    check(f'.diploma-scroll--{rarity}' in css
          or rarity == 'comum',
          f'pergaminho {rarity} com gradiente proprio')
check('.diploma-scroll {' in css and '.diploma-scroll::before' in css
      and '.diploma-scroll::after' in css,
      'card pergaminho com rolos topo/base')
check('.diploma-scroll.is-locked' in css, 'bloqueado cinzento')
check('text-transform: uppercase' in css.split('.diploma-scroll__rarity')[1][:300],
      'raridade em maiusculas via CSS (texto i18n)')
check('min-height: 44px' in css.split('.diploma-btn {')[1][:200],
      'botoes do diploma com minimo 44px')
check('#451a03' in css.split('.diploma-btn--pin {')[1][:300],
      'botao Fixar com contraste legivel (sem amarelo palido)')
check('diploma-scroll--${escapeHtml(rarity)}' in html,
      'card usa classe por raridade')
check('diplomaIconHtml' in html and '#b91c1c' in html,
      'icone SVG por raridade com selo de cera no lendario')
check('achievements-tab-pentacoin' not in html,
      'sem aba Pentacoin separada')
toggle_fn = html.split('function toggleShowcaseItem')[1].split(
    'function claimDiploma')[0]
check('showcaseBusy' in toggle_fn and 'release();' in toggle_fn
      and '.finally(release)' in toggle_fn,
      'fixar: trava que reseta na vitrine cheia e no finally')
check("toggleShowcaseItem('diploma:${diploma.key}', this)" in html
      and "toggleShowcaseItem('seal:${seal}', this)" in html,
      'fixar passa o botao (desabilita durante o POST)')
claim_fn = html.split('function claimDiploma')[1].split(
    'function renderAchievementsArea')[0]
check('claimBusyKey' in claim_fn and '.finally(' in claim_fn,
      'resgatar: trava anti-clique-duplo que reseta')
check('Falha na conexão com o servidor.' in toggle_fn
      and 'Falha na conexão com o servidor.' in claim_fn,
      'falha de rede com mensagem propria nos dois')
render_fn = html.split('function renderAchievementsArea')[1].split(
    'function setMenuBadge')[0]
check("achievementsTab === 'titles'" in render_fn
      and "achievementsTab === 'diplomas'" in render_fn,
      'render so da sub-aba ativa')
check('grayscale' not in html.split('function achievementCardHtml')[1]
      .split('DIPLOMA_KEYS')[0],
      'sem grayscale no card de selo (rolagem leve)')
load_fn = html.split('function loadAchievementsArea')[1].split(
    'function openMissions')[0]
check('achievementsFetchInFlight' in load_fn
      and 'texts.loading' in load_fn and 'texts.retry' in load_fn,
      'load com trava, loading e tentar de novo')
for lang in ('pt', 'en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk',
             'tr', 'ar'):
    check(f"{lang}:{{loading:" in html,
          f'DIPLOMA_TEXTS {lang} com loading/erro/retry')
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    i18n = read('static', 'i18n', f'{lang}.js')
    check('Diploma ainda nao concluido.' in i18n
          and 'Diploma ja resgatado.' in i18n
          and 'Escolha ate 4 itens.' in i18n,
          f'i18n {lang} traduz motivos novos')

print()
if errors:
    print(f'test_beta337: {len(errors)} FALHA(S)')
    sys.exit(1)
print('test_beta337: OK')
