"""Beta 127 (revisao continua 15 min): auditoria paralela + fila.

- Ritmo com zeros a esquerda casa na fila ranqueada (500#177).
- client_elapsed_ms forjado nao concede 0,25 s/lance (500#105 parcial).
- Empate nao e reivindicavel em posicao terminal/mate (500#346).
- Chat de amigos mostra as ultimas 50 mensagens (500#257).
- Limpeza preserva chat de partida ativa/esperando (500#209).
- Handler de excecao sem description cru, com Allow e request_id
  (500#78); OPTIONS sem CORS (500#44); headers contrato (500#53);
  vetores de senha (500#12); SW zera CSRF em qualquer ordem (500#59).
- Funcoes mortas removidas (300#230 parcial, 500#454).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta128.db python3 tests/test_beta128_audit.py
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(c, l):
    print(('ok   ' if c else 'FALHA'), l)
    if not c: errors.append(l)
def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()

tpl = read('templates', 'index.html', 'index.html')
check("'0.9.0-beta.330'" in read('core', 'config.py'), 'APP_VERSION beta.204')
check('shell-v330' in read('static', 'sw.js') and '?v=beta330' in tpl,
      'SW/assets beta128')
check('body.beta-focus #connection-toast' in tpl,
      'regra CSS do Gabriel preservada')
for dead in ('getHistoryFromGame', 'peekPreviousMove', 'sfxNotify',
             'generateShareLink'):
    check(f'function {dead}' not in tpl, f'funcao morta {dead} removida')
beta_js = read('static', 'capybara-beta.js')
for dead in ('reducedMotion', 'function tick(', 'function contextOf',
             'function reduced('):
    check(dead not in beta_js, f'morto {dead} removido do beta.js')

# 1. Unidades: ritmo canonico, lag, claim terminal, senha.
from core.constants import canonical_time_control, parse_time_control
check(canonical_time_control('060,00') == '60,0'
      and canonical_time_control('60,0') == '60,0'
      and canonical_time_control('180,2') == '180,2'
      and canonical_time_control('lixo') is None
      and canonical_time_control(None) is None
      and parse_time_control('060,00') == (60, 0),
      'ritmo canonico 060,00 -> 60,0 (500#177)')

from blueprints.game import apply_lag_compensation
check(apply_lag_compensation(10.0, 0) == 10.0
      and apply_lag_compensation(10.0, 1) == 10.0
      and apply_lag_compensation(10.0, None) == 10.0
      and abs(apply_lag_compensation(1.2, 1000) - 1.0) < 1e-9
      and abs(apply_lag_compensation(0.3, 0) - 0.05) < 1e-9,
      'lag forjado ignorado, compensacao honesta preservada (500#105)')

import chess
from core.engine import claimable_draw_reason
mate = chess.Board(
    'rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 100 3')
check(mate.is_checkmate() and claimable_draw_reason(mate) is None,
      'mate com halfmove 100 nao vira empate (500#346)')
stale = chess.Board('7k/5Q2/6K1/8/8/8/8/8 b - - 100 60')
check(stale.is_stalemate() and claimable_draw_reason(stale) is None,
      'afogamento nao e claim (500#346)')
alive = chess.Board(
    'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 100 51')
check(claimable_draw_reason(alive) is not None
      and claimable_draw_reason(alive)[0] == 'fifty_moves',
      'posicao viva halfmove 100 segue reivindicavel (controle)')

from core.security import password_meets_policy as pw
vectors = [
    ('Abcdef!', True), ('Abcde!', False), ('A' * 127 + '!', True),
    ('A' * 128 + '!', False), ('!!!!!!!', False), ('abcdefg', False),
    ('123456!', False), ('Senha123!', False), ('Trilha!987', True),
    ('\U0001F600' * 6 + 'a', True), ('e\u0301e\u0301e\u0301a', True),
    ('\uFF21\uFF22\uFF23\uFF24\uFF25\uFF26!', True),
    ('\u00e1\u00e9\u00ed\u00f3\u00fa1!', True),
    ('Abcde!\ud800', False), (None, False), (1234567, False),
]
check(all(pw(p) == expected for p, expected in vectors),
      'vetores de senha emoji/combinantes/limites (500#12)')

# 2. SW: stripCsrfToken em qualquer ordem/aspas (Node).
sw = read('static', 'sw.js')
fn = sw[sw.index('function stripCsrfToken'):sw.index("self.addEventListener('install'")]
node_code = fn + """
const cases = [
  '<meta name="csrf-token" content="abc123">',
  "<meta content='abc123' name='csrf-token'>",
  '<meta  content = "abc123"   name = "csrf-token" >',
  '<META NAME="csrf-token" CONTENT="abc123">',
  '<meta name="viewport" content="width=device-width">',
];
for (const c of cases) console.log(stripCsrfToken(c));
"""
out = subprocess.run(['node', '-e', node_code], capture_output=True,
                     text=True, timeout=30)
lines = out.stdout.strip().split('\n')
check(out.returncode == 0 and len(lines) == 5
      and all('abc123' not in line for line in lines[:4])
      and 'width=device-width' in lines[4],
      f'SW zera CSRF em qualquer ordem/aspas (500#59) {lines}')

# 3. HTTP + banco.
import xadrez
from _csrf_client import install
from core.db import cleanup_ephemeral_sessions, get_db
from core.security import limiter
app = install(xadrez.app); app.testing = True

def client(u, google=False):
    c = app.test_client(); c.get('/auth/config'); limiter._requests.clear()
    r = c.post('/register', json={'username': u, 'password': 'Trilha!987'})
    assert r.status_code == 200, (u, r.status_code, r.get_json())
    if google:
        with get_db() as conn:
            conn.execute("UPDATE users SET google_sub = ? WHERE username = ?",
                         (f'sub-{u}', u))
    limiter._requests.clear(); return c

ana = client('b127_ana', google=True)
bia = client('b127_bia', google=True)

# Fila: bia entra com zeros a esquerda, ana na forma normal -> pareia.
limiter._requests.clear()
r = bia.post('/matchmaking/ranked/join',
             json={'time_control': '060,00', 'min_offset': -100000,
                   'max_offset': 100000})
check(r.status_code == 200 and (r.get_json() or {}).get('status') == 'queued',
      f'bia entra na fila com 060,00 ({r.status_code} {r.get_json()})')
with get_db() as conn:
    row = conn.execute("SELECT time_control FROM ranked_queue "
                       "WHERE username = 'b127_bia'").fetchone()
check(row and row['time_control'] == '60,0',
      'vaga gravada canonica 60,0 (500#177)')
limiter._requests.clear()
r = ana.post('/matchmaking/ranked/join',
             json={'time_control': '60,0', 'min_offset': -100000,
                   'max_offset': 100000})
check((r.get_json() or {}).get('status') == 'matched',
      f'ana pareia com bia no mesmo ritmo ({r.get_json()})')

# Chat de amigos: 55 mensagens -> ultimas 50; after pagina o resto.
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) "
                 "VALUES ('b127_ana', 'b127_bia', 'accepted')")
    for i in range(1, 56):
        conn.execute("INSERT INTO messages (sender, recipient, content) "
                     "VALUES ('b127_ana', 'b127_bia', ?)", (f'msg{i}',))
limiter._requests.clear()
r = ana.get('/messages?user=b127_ana&friend=b127_bia')
msgs = (r.get_json() or {}).get('messages', [])
check(r.status_code == 200 and len(msgs) == 50
      and msgs[0]['content'] == 'msg6' and msgs[-1]['content'] == 'msg55',
      f'chat mostra ultimas 50 msg6..msg55 ({len(msgs)}) (500#257)')
limiter._requests.clear()
r = ana.get(f"/messages?user=b127_ana&friend=b127_bia&after={msgs[44]['id']}")
tail = (r.get_json() or {}).get('messages', [])
check([m['content'] for m in tail] ==
      ['msg51', 'msg52', 'msg53', 'msg54', 'msg55'],
      'after pagina crescente a partir do id (controle)')

# Limpeza: chat antigo de partida ativa/esperando fica; encerrada sai.
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
with get_db() as conn:
    for gid, status in (('b127ativa', 'active'), ('b127espera', 'waiting'),
                        ('b127fim', 'resigned')):
        conn.execute(
            "INSERT INTO games (id,white_user,black_user,creator_user,"
            "game_type,status,fen,history,turn,created_at) VALUES "
            "(?,'b127_ana','b127_bia','b127_ana','pvp',?,?,'[]','w',"
            "'2026-12-01 10:00:00')", (gid, status, START))
        conn.execute(
            "INSERT INTO game_chat (game_id, sender, message, created_at) "
            "VALUES (?, 'b127_ana', 'oi', datetime('now', '-8 days'))",
            (gid,))
    import core.db as dbmod
    dbmod._last_chat_purge = 0.0
    cleanup_ephemeral_sessions(conn)
    kept = {r['game_id'] for r in conn.execute(
        "SELECT game_id FROM game_chat WHERE game_id LIKE 'b127%'")}
check(kept == {'b127ativa', 'b127espera'},
      f'limpeza preserva chat ativo/esperando, apaga encerrado {kept} (500#209)')

# Handler/OPTIONS/headers.
limiter._requests.clear()
r = ana.post('/health', json={})
body = r.get_json() or {}
check(r.status_code == 405 and 'method is not allowed' not in
      body.get('error', '').lower() and 'GET' in (r.headers.get('Allow') or ''),
      f"405 em pt com Allow preservado ({r.status_code} {body} "
      f"{r.headers.get('Allow')}) (500#78)")
r = ana.open('/auth/config', method='OPTIONS', headers={
    'Origin': 'https://evil.example',
    'Access-Control-Request-Method': 'POST'})
check('Access-Control-Allow-Origin' not in r.headers,
      'OPTIONS nao reflete Origin/CORS aberto (500#44)')
r = ana.get('/health')
h = r.headers
check("default-src 'self'" in h.get('Content-Security-Policy', '')
      and h.get('X-Frame-Options') == 'DENY'
      and h.get('X-Content-Type-Options') == 'nosniff'
      and h.get('Server') == 'Capybara'
      and h.get('Cache-Control') == 'no-store'
      and 'Strict-Transport-Security' not in h,
      'headers de seguranca contrato http (500#53)')
r = ana.get('/health', base_url='https://capybara.example')
check('max-age=31536000' in r.headers.get('Strict-Transport-Security', ''),
      'HSTS so em https (500#53)')
check(ana.get('/static/sw.js').headers.get('Cache-Control')
      == 'public, max-age=3600'
      and 'immutable' in ana.get('/static/sw.js?v=beta330')
      .headers.get('Cache-Control', ''),
      'cache static sem/com ?v= (500#53)')
r = ana.get('/.well-known/assetlinks.json')
check(r.status_code in (200, 404)
      and (r.status_code == 404 or
           r.headers.get('Cache-Control') == 'public, max-age=3600'),
      'cache proprio da rota nao e sobrescrito (500#53)')

limiter._requests.clear()
r = ana.get('/health')
check(r.status_code == 200 and '0.9.0-beta.330' in r.get_data(as_text=True),
      'health beta128')
check(ana.get('/').status_code == 200, 'home 200')

print()
if errors:
    print(f'{len(errors)} FALHA(S)'); sys.exit(1)
print('beta128 ok')
