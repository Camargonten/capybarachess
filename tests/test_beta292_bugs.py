"""Beta 292: relatos do Gabriel no celular (2026-12-13).

1) ABC: bolinhas somem ao concluir; exercicio so conclui apos TODOS
   os movimentos da demonstracao (torre/cavalo/dama/rei em 2 passos).
2) Tempo personalizado SO em convite direto e link de desafio;
   bot/Bermuda/fila/clube/restore recusam no servidor.
3) Menu de ritmo nao corta no celular (flip-up + overflow clip).
4) Forca dos bots: mapeamento monotonico, clamp pela faixa real do
   binario (SF 15.1 max 2850 quebrava o Fish), Fish forca total,
   selecao sincronizada com payload, slider vale p/ bot bonus.
5) GRAVE: sair/trocar conta Google visiveis; prompt=select_account
   sempre; logout invalida sessao; duas contas Google (mock)
   isoladas, sem auto-login apos logout manual.

DATABASE_PATH=/tmp/beta294.db python3 tests/test_beta294_bugs.py
"""
import os
import subprocess
import sys
import time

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
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
abc = read('static', 'capybara-abc.js')
css = read('static', 'capybara-beta.css')
check("'0.9.0-beta.300'" in read('core', 'config.py'), 'versao beta.296')

# --- 1) ABC estrutural + cliques reais no Node -------------------------
check(abc.count('continueStep:') == 11, 'ABC continueStep nos 11 idiomas')
check('view.selected = false' in abc and '!view.done' in abc,
      'ABC limpa selecao ao concluir e nao desenha alvo quando done')
harness = r'''
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
let clickHandler = null;
const statusEl = {textContent: '', setAttribute: () => {},
  classList: {toggle: () => {}, add: () => {}, remove: () => {}}};
const root = {_html: '', set innerHTML(v) { this._html = v; },
  get innerHTML() { return this._html; }, hasAttribute: () => false,
  setAttribute: () => {}, addEventListener: (t, f) => { clickHandler = f; },
  contains: () => true, querySelector: () => statusEl};
global.window = {__capybaraStudyState: () => ({language: 'pt', username: 'guest'}),
  localStorage: {getItem: () => null, setItem: () => {}}};
global.document = {getElementById: id => id === 'abc-root' ? root : null};
eval(src);
function click(attrs) {
  const b = {hasAttribute: k => k in attrs, getAttribute: k => attrs[k]};
  clickHandler({target: {closest: () => b}});
}
const dots = () => (root.innerHTML.match(/abc-dot/g) || []).length;
const doneShown = () => root.innerHTML.includes('Capítulo concluído')
  || statusEl.textContent.includes('concluído');
window.CapybaraAbc.open();
const cases = [
  ['rook', ['d1', 'd5', 'h5']], ['knight', ['g1', 'f3', 'e5']],
  ['queen', ['d1', 'h5', 'h8']], ['king', ['e1', 'e2', 'f2']],
  ['pawn', ['e2', 'e4']], ['bishop', ['f1', 'c4']],
  ['clock', ['e2', 'e4']], ['mate', ['b6', 'b7']],
  ['castling', ['e1', 'g1']], ['enpassant', ['e5', 'd6']],
  ['promotion', ['e7', 'e8']], ['board', ['e5']]];
let fail = 0;
for (const [id, seq] of cases) {
  click({'data-chapter': id});
  click({'data-action': 'exercise'});
  click({'data-sq': 'a3'});  // erro nao avanca nem conclui
  if (doneShown()) { console.log('FAIL', id, 'concluiu no erro'); fail++; }
  seq.forEach((sq, i) => {
    click({'data-sq': sq});
    if (i < seq.length - 1 && doneShown()) {
      console.log('FAIL', id, 'concluiu cedo no passo', i + 1); fail++;
    }
  });
  if (!doneShown()) { console.log('FAIL', id, 'nao concluiu'); fail++; }
  if (dots() !== 0) { console.log('FAIL', id, 'bolinhas apos concluir'); fail++; }
  click({'data-action': 'back'});
}
console.log(fail ? 'FALHAS ' + fail : 'ABC TODOS OK');
process.exit(fail ? 1 : 0);
'''
probe = os.path.join(ROOT, 'tests', '_probe_beta294_abc.js')
try:
    with open(probe, 'w', encoding='utf-8') as fh:
        fh.write(harness)
    out = subprocess.run(['node', probe, os.path.join(ROOT, 'static', 'capybara-abc.js')],
                         capture_output=True, text=True, timeout=60)
    check(out.returncode == 0 and 'ABC TODOS OK' in out.stdout,
          f'ABC cliques: multi-passo sem concluir cedo, 0 bolinhas no fim ({out.stdout.strip()[-120:]})')
finally:
    if os.path.exists(probe):
        os.remove(probe)

# --- 3) Menu de ritmo ---------------------------------------------------
check('positionPickerMenu' in tpl and 'picker-menu-up' in tpl,
      'menu abre para cima quando nao cabe abaixo')
check('.picker-menu-up' in css and 'overscroll-behavior: contain' in css,
      'CSS do menu para cima + rolagem contida')
check('overflow-x: clip' in css, 'ancestrais nao clipam o menu na vertical')

# --- 2/5) Cliente: personalizado, convite, sair/trocar ------------------
check('id="custom-time-row"' in tpl and "preMatchPlayType !== 'pvp'" in tpl,
      'linha personalizada so no link de desafio')
check('id="direct-challenge-send-modal"' in tpl
      and 'confirmDirectChallenge' in tpl,
      'convite direto escolhe ritmo (incl. personalizado) antes de enviar')
check("localizeStaticPhrase('Ritmo:')" in tpl and 'formatTimeControlName(Number(tcParts[0])' in tpl,
      'convidado ve o ritmo no convite direto')
check('onclick="logout()"' in tpl and '>Sair da conta</button>' in tpl,
      'botao Sair da conta visivel em Configuracoes')
check('onclick="switchGoogleAccount()"' in tpl
      and '>Trocar de conta do Google</button>' in tpl,
      'botao Trocar de conta do Google visivel em Configuracoes')
check(tpl.count("'Trocar de conta do Google':") >= 5,
      'Trocar de conta traduzido (array 6 + zh/uk/tr/ar)')
check('preMatchBotNumber = optionBotNumber' in tpl,
      'selecao do bot sincroniza com o payload')

# --- 4) Mapeamento de forca ---------------------------------------------
from core.engine import _configure_bot_strength, bot_strength_parameters  # noqa: E402

ratings = [300, 500, 700, 900, 1100, 1250, 1320, 1500, 1900, 2200,
           2500, 2700, 2850, 2999, 3000]
params = [bot_strength_parameters(r) for r in ratings]
weak = [p for p in params if p['mode'] == 'weak']
check(all(a['temperature_cp'] > b['temperature_cp']
          for a, b in zip(weak, weak[1:])),
      'temperatura do bot fraco cai monotonicamente')
check(all(a['blunder_chance'] > b['blunder_chance']
          for a, b in zip(weak, weak[1:])),
      'blunder do bot fraco cai monotonicamente')
uci = [p['uci_elo'] for p in params if p['mode'] == 'uci_elo']
check(uci == sorted(uci) and uci[0] == 1320 and uci[-1] == 2999,
      f'UCI_Elo monotonico 1320..2999 ({uci})')
check(params[-1]['mode'] == 'full', 'Fish 3000 = forca total (teto real)')


class _Opt:
    def __init__(self, mn, mx, default):
        self.min, self.max, self.default = mn, mx, default


class _FakeEngine:
    """Motor falso com a faixa real do Stockfish 15.1 de producao."""
    def __init__(self, elo_min=1350, elo_max=2850):
        self.options = {'UCI_Elo': _Opt(elo_min, elo_max, 1350),
                        'Skill Level': _Opt(0, 20, 20)}
        self.configured = []

    def configure(self, options):
        for key, value in options.items():
            if key == 'UCI_Elo' and not (self.options[key].min <= value
                                         <= self.options[key].max):
                raise RuntimeError('UCI_Elo fora da faixa do binario')
        self.configured.append(dict(options))


for rating, label in [(1320, '1320 abaixo do minimo 1350 vira clamp'),
                      (2500, '2500 dentro da faixa'),
                      (2900, '2900 acima do maximo 2850 vira forca total'),
                      (3000, 'Fish 3000 forca total sem EngineError')]:
    fake = _FakeEngine()
    try:
        got = _configure_bot_strength(fake, rating)
        ok = True
    except Exception as exc:  # noqa: BLE001
        got, ok = {}, False
        print('  excecao:', exc)
    check(ok, label)
    if rating == 1320:
        check(got.get('uci_elo') == 1350, 'clamp 1320 -> 1350 no SF 15.1')
    if rating in (2900, 3000):
        check(got.get('mode') == 'full'
              and fake.configured[-1].get('UCI_LimitStrength') is False,
              f'{rating} sem LimitStrength no SF 15.1')
fake = _FakeEngine(1320, 3190)  # binario moderno
got = _configure_bot_strength(fake, 2850)
check(got.get('uci_elo') == 2850, 'binario moderno mantem UCI_Elo exato')

# --- Backend: personalizado so direto/link ------------------------------
from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PASSWORD = 'Teste#292abc'


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, google=True):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    if google:
        with get_db() as conn:
            conn.execute('UPDATE users SET google_sub = ? WHERE username = ?',
                         (f'sub-{name}', name))
            conn.execute('INSERT INTO user_presence (username) VALUES (?) '
                         'ON CONFLICT(username) DO UPDATE SET '
                         'last_seen_at = CURRENT_TIMESTAMP', (name,))
    limiter._requests.clear()
    return c


def sql(statement, params=()):
    with get_db() as conn:
        return conn.execute(statement, params).fetchall()


ana = register('ana292')
bia = register('bia292')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana292', 'bia292', 'accepted')")

r = ana.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                   'time_control': '240,3',
                                   'bot_number': 1, 'bot_rating': 500})
check(r.status_code == 400, f'bot recusa personalizado ({r.status_code})')
r = ana.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                   'time_control': '240,3',
                                   'bot_number': 31, 'bot_rating': 1500,
                                   'classic_mode': 'blitz'})
check(r.status_code == 400, f'Bermuda recusa personalizado ({r.status_code})')
r = ana.post('/matchmaking/ranked/join', json={'time_control': '240,3'})
check(r.status_code == 400, f'fila recusa personalizado ({r.status_code})')
r = ana.post('/game/restore', json={'history': [], 'bot_number': 1,
                                    'color': 'white',
                                    'time_control': '240,3'})
check(r.status_code == 400, f'restore recusa personalizado ({r.status_code})')

# Link de desafio aceita e nasce com o ritmo.
r = ana.post('/game/create', json={'mode': 'pvp', 'color': 'random',
                                   'time_control': '240,3', 'rated': False})
check(r.status_code == 200, f'link aceita personalizado ({r.status_code})')
if r.status_code == 200:
    gid = r.get_json().get('game_id') or r.get_json().get('id')
    row = sql('SELECT time_initial, time_increment, status FROM games '
              'WHERE id = ?', (gid,))[0]
    check((row['time_initial'], row['time_increment']) == (240, 3),
          'partida do link nasce 240+3')
    sql("UPDATE games SET status = 'resigned', winner = 'white' WHERE id = ?",
        (gid,))

# Convite direto aceita, convidado ve o ritmo, partida nasce com ele.
r = ana.post('/challenges/direct',
             json={'recipient': 'bia292', 'time_control': '240,3'})
check(r.status_code == 200, f'direto aceita personalizado ({r.status_code})')
cid = r.get_json().get('challenge_id') if r.status_code == 200 else None
incoming = bia.get('/challenges/direct').get_json().get('incoming') or []
check(any(c.get('time_control') == '240,3' for c in incoming),
      f'convidado ve time_control 240,3 no convite ({incoming})')
r = bia.post('/challenges/direct/respond',
             json={'challenge_id': cid, 'accept': True})
check(r.status_code == 200, f'aceite do direto cria partida ({r.status_code})')
if r.status_code == 200:
    gid = r.get_json().get('game_id')
    row = sql('SELECT time_initial, time_increment, rated FROM games '
              'WHERE id = ?', (gid,))[0]
    check((row['time_initial'], row['time_increment'], row['rated'])
          == (240, 3, 0), 'partida do direto nasce 240+3 amistosa')
    sql("UPDATE games SET status = 'resigned', winner = 'white' WHERE id = ?",
        (gid,))

# Clube: criar e aceitar legado personalizado recusam.
sql("INSERT INTO clubs (id, name, leader) VALUES (29201, 'Clube292', 'ana292')")
sql("INSERT INTO club_members (club_id, username, role) VALUES "
    "(29201, 'ana292', 'leader'), (29201, 'bia292', 'member')")
r = ana.post('/clubs/29201/challenge',
             json={'time_control': '173,7', 'mode': 'blitz'})
check(r.status_code == 400, f'clube recusa criar personalizado ({r.status_code})')
with get_db() as conn:
    cur = conn.execute(
        "INSERT INTO club_challenges (club_id, creator, time_control, mode, "
        "status) VALUES (29201, 'ana292', '173,7', 'blitz', 'open')")
    legacy_cid = cur.lastrowid
r = bia.post('/clubs/29201/accept_challenge',
             json={'challenge_id': legacy_cid})
check(r.status_code == 400,
      f'clube recusa aceitar legado personalizado ({r.status_code})')

# Slider vale para bot bonus (701 = 1750; slider 700 -> personalizado).
# Sem Stockfish local a criacao pode responder 503; o que nao pode e
# nascer partida com rating do catalogo ignorando o slider.
r = ana.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                   'time_control': '180,2',
                                   'bot_number': 701, 'bot_rating': 700})
if r.status_code == 200:
    check(r.get_json().get('bot_rating') == 700,
          'bonus com slider joga no rating do slider')
    gid = r.get_json().get('game_id') or r.get_json().get('id')
    sql("UPDATE games SET status = 'resigned', winner = 'white' WHERE id = ?",
        (gid,))
else:
    check(r.status_code in (400, 409, 503),
          f'bonus+slider sem motor responde tratavel ({r.status_code})')

# --- 5) Logout / trocar conta (mock Google, sem credencial real) --------
google = xadrez.oauth.google
captured = {}


def fake_redirect(url, **kwargs):
    captured.update(kwargs)
    from flask import redirect
    return redirect('https://accounts.google.com/o/oauth2/auth?mock=1')


real_redirect = google.authorize_redirect
real_fn = google.authorize_access_token
real_id, real_cfg_b = xadrez.GOOGLE_CLIENT_ID, xadrez.GOOGLE_CLIENT_SECRET
try:
    google.authorize_redirect = fake_redirect
    xadrez.GOOGLE_CLIENT_ID = 'mock-id'
    xadrez.GOOGLE_CLIENT_SECRET = 'mock'
    anon = client()
    r = anon.get('/auth/google')
    check(r.status_code == 302
          and captured.get('prompt') == 'select_account',
          'login Google forca prompt=select_account')
    captured.clear()
    r = ana.get('/auth/google')  # logado = vinculo
    check(captured.get('prompt') == 'select_account',
          'vinculo Google tambem forca select_account')
finally:
    google.authorize_redirect = real_redirect
    xadrez.GOOGLE_CLIENT_ID, xadrez.GOOGLE_CLIENT_SECRET = real_id, real_cfg_b


def fake_token(profile):
    google.authorize_access_token = lambda: {'userinfo': profile}


def callback(c):
    with c.session_transaction() as sess:
        current = sess.get('username')
        sess['google_intent'] = {
            'intent': 'link' if current else 'login',
            'username': current or None,
            'issued_at': time.time(),
        }
    return c.get('/auth/google/callback')


try:
    # Conta A entra, ganha dados proprios, desloga de verdade.
    fake_token({'sub': 'g-292-a', 'email': 'a292@example.com',
                'email_verified': True, 'name': 'Conta A', 'locale': 'pt-BR'})
    conta_a = client()
    callback(conta_a)
    me_a = conta_a.get('/auth/me').get_json()
    user_a = me_a.get('username')
    check(bool(user_a), f'conta Google A entrou ({user_a})')
    sql('UPDATE users SET coins = 777 WHERE username = ?', (user_a,))
    r = conta_a.post('/logout', json={})
    check(r.status_code == 200, f'logout responde 200 ({r.status_code})')
    check(conta_a.get('/auth/me').status_code == 401,
          'apos logout manual, auth/me = 401 (sem auto-login)')
    # Conta B (outro sub/e-mail) no mesmo navegador: cai na conta B.
    fake_token({'sub': 'g-292-b', 'email': 'b292@example.com',
                'email_verified': True, 'name': 'Conta B', 'locale': 'pt-BR'})
    callback(conta_a)
    me_b = conta_a.get('/auth/me').get_json()
    user_b = me_b.get('username')
    check(bool(user_b) and user_b != user_a,
          f'outro e-mail cai na conta dele, nao na anterior ({user_a} -> {user_b})')
    coins_b = sql('SELECT coins FROM users WHERE username = ?',
                  (user_b,))[0]['coins']
    coins_a = sql('SELECT coins FROM users WHERE username = ?',
                  (user_a,))[0]['coins']
    check(coins_a == 777 and coins_b != 777,
          f'dados isolados entre contas (A={coins_a}, B={coins_b})')
    # Voltar para A reaproveita A (mesmo sub), sem duplicar.
    conta_a.post('/logout', json={})
    fake_token({'sub': 'g-292-a', 'email': 'a292@example.com',
                'email_verified': True, 'name': 'Conta A', 'locale': 'pt-BR'})
    callback(conta_a)
    check(conta_a.get('/auth/me').get_json().get('username') == user_a,
          'voltar ao e-mail A reaproveita a conta A')
    check(sql('SELECT COUNT(*) AS n FROM users WHERE google_sub = ?',
              ('g-292-a',))[0]['n'] == 1, 'sem conta duplicada para o sub A')
finally:
    google.authorize_access_token = real_fn

print()
sys.exit(1 if errors else 0)
