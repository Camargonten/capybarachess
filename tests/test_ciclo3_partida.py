"""Ciclo 3 (P5/P6/P7/P8/P12/P13): lag anti-forja com teto gratis,
lance ilegal nao consome entrega, estudos fast orfao fatiado, ack de
sync com dono, pacotes R$ desligados sem env, home gzip com q.

Banco descartavel proprio (nunca producao):
python3 tests/test_ciclo3_partida.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
# DATABASE_PATH do ambiente (descartavel) ou temp proprio.
if not os.environ.get('DATABASE_PATH'):
    os.environ['DATABASE_PATH'] = os.path.join(
        tempfile.mkdtemp(prefix='ciclo3-partida-'), 'test.db')
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from blueprints import game as game_mod  # noqa: E402
from blueprints.game import (  # noqa: E402
    GAME_LAG_ALLOWANCE_SECONDS, apply_lag_compensation,
    lag_compensation_budget)
from core.db import get_db  # noqa: E402
from core.packs import PAYMENTS_ENABLED, packs_payload  # noqa: E402
from core.security import limiter  # noqa: E402

# ---------------------------------------------------------------- lag P5/P6
def simulate(moves, time_initial, server, served_delay, anim_ms):
    """Contabilidade do chamador: pool cobra credito alem do gratis."""
    budget = lag_compensation_budget(time_initial)
    used = 0.0
    charged = []
    verified = None
    for i in range(moves):
        last = 1000.0 + i * 100
        game_mod._state_served[('sim', 'ana')] = (i, last + served_delay)
        verified = game_mod._verified_delivery(
            'sim', 'ana', i, last, time_initial, anim_ms)
        elapsed = apply_lag_compensation(
            server, 0, budget_remaining=budget + GAME_LAG_ALLOWANCE_SECONDS - used,
            is_premove=True, anim_delay_ms=anim_ms,
            verified_delivery=verified)
        used += max(0.0, (server - elapsed) - (verified or 0.0))
        charged.append(elapsed)
    return used, charged, verified


# Forja bullet: poll 10 s atrasado + animacao declarada 350, servidor
# 0,675 / cliente 0 por 30 lances. Antes: cobrado 0 e pool 0 p/ sempre.
used, charged, verified = simulate(30, 60, 0.675, served_delay=10, anim_ms=350)
check(abs(verified - 0.475) < 1e-9,
      f'gratis bullet capado em 0,475 (veio {verified})')
check(charged[0] == 0.0 and abs(charged[-1] - 0.20) < 1e-9,
      f'forja bullet cobra 0 -> {charged[-1]:.3f}/lance apos o pool')
check(0 < used <= 1.0 + GAME_LAG_ALLOWANCE_SECONDS + 1e-9,
      f'pool cobra o excedente e nao estoura ({used:.3f})')

# Premove honesto (poll 0,2 + animacao 275, servidor 0,675): segue 0.
used, charged, verified = simulate(9, 60, 0.675, served_delay=0.2, anim_ms=275)
check(all(c == 0.0 for c in charged), '9 premoves honestos cobram 0')

# Forja fora do bullet: gratis capado em 0,675, excedente do pool.
used, charged, verified = simulate(30, 180, 1.075, served_delay=10, anim_ms=350)
check(abs(verified - 0.675) < 1e-9 and abs(charged[-1] - 0.40) < 1e-9,
      f'forja blitz capada (gratis {verified}, cobra {charged[-1]:.3f})')

# Peek nao consome; consume consome; restore devolve (P6 unitario).
game_mod._state_served[('peek', 'ana')] = (3, 1010.0)
v1 = game_mod._verified_delivery('peek', 'ana', 3, 1000.0, 60, 350)
v2 = game_mod._verified_delivery('peek', 'ana', 3, 1000.0, 60, 350)
check(v1 == v2 == 0.475, 'peek repetido nao consome a entrega')
entry = game_mod._consume_verified_delivery('peek', 'ana', 3)
check(entry is not None and
      game_mod._verified_delivery('peek', 'ana', 3, 1000.0, 60, 350) is None,
      'consume apos lance legal consome')
game_mod._restore_verified_delivery('peek', 'ana', entry)
check(game_mod._verified_delivery('peek', 'ana', 3, 1000.0, 60, 350) == 0.475,
      'restore devolve a entrega p/ o retry')
# Takeback (historico menor) registra entrega nova, sem ficar preso
# no registro da posicao desfeita.
game_mod._state_served[('peek', 'ana')] = (5, 900.0)
game_mod._record_state_served('peek', 'ana', 3)
check(game_mod._state_served[('peek', 'ana')][0] == 3 and
      game_mod._state_served[('peek', 'ana')][1] > 900.0,
      'takeback registra entrega da posicao rebobinada')
game_mod._state_served.pop(('peek', 'ana'), None)
game_mod._state_served.pop(('sim', 'ana'), None)

# ---------------------------------------------------------------- gzip P13
for header, expected in [
        ('gzip', True), ('GZIP', True), ('br, gzip;q=0.5', True),
        ('*;q=1', True), ('gzip;q=0', False), ('gzip;q=0.0', False),
        ('gzip ; q=0', False), ('xgzip', False), ('identity', False),
        ('gzip;q=0, *;q=1', False), ('*;q=0', False), ('', False),
        (None, False), ('gzip;q=lixo', False)]:
    check(xadrez._accepts_gzip(header) is expected,
          f'Accept-Encoding {header!r} -> gzip={expected}')

app = xadrez.create_app()
install(app)
limiter._requests.clear()
anon = app.test_client()
for header, encoded in [('gzip', True), ('gzip;q=0', False),
                        ('xgzip', False), ('br, gzip;q=0.5', True),
                        ('gzip;q=0, *;q=1', False), ('identity', False)]:
    r = anon.get('/', headers={'Accept-Encoding': header})
    check(r.status_code == 200 and
          (r.headers.get('Content-Encoding') == 'gzip') is encoded and
          'Accept-Encoding' in r.headers.get('Vary', ''),
          f'home {header!r}: gzip={encoded}, Vary ok')
    if not encoded:
        check(b'<html' in r.data[:200].lower() or b'<!doctype' in r.data[:200].lower(),
              f'home {header!r}: corpo identity legivel')

# ---------------------------------------------------------------- pacotes P12
check(PAYMENTS_ENABLED is False and packs_payload()['enabled'] is False,
      'payload de pacotes desligado')
for env_value in ('1', 'true', 'yes'):
    env = dict(os.environ, PAYMENTS_ENABLED=env_value)
    proc = subprocess.run(
        [sys.executable, '-c',
         'from core.packs import PAYMENTS_ENABLED, packs_payload;'
         'assert PAYMENTS_ENABLED is False;'
         'assert packs_payload()["enabled"] is False;print("ok")'],
        cwd=ROOT, env=env, capture_output=True, text=True)
    check(proc.returncode == 0,
          f'PAYMENTS_ENABLED={env_value} nao liga o payload')

ana = app.test_client()
bob = app.test_client()
for client, name in ((ana, 'c3ana'), (bob, 'c3bob')):
    r = client.post('/register', json={
        'username': name, 'password': 'senha-forte-1',
        'terms_accepted': True, 'country': 'BR'})
    check(r.status_code in (200, 201), f'cadastro {name} ({r.status_code})')

catalog = ana.get('/shop/catalog').get_json() or {}
check((catalog.get('packs') or {}).get('enabled') is False,
      'catalogo diz packs.enabled=false')
r = ana.post('/shop/packs/camar_500/checkout', json={})
check(r.status_code == 503 and
      (r.get_json() or {}).get('code') == 'payments_unavailable',
      f'checkout segue 503 sem credito ({r.status_code})')

# ------------------------------------------------------- ilegal nao consome P6
last = time.time() - 0.675
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, time_initial, time_increment, white_time, "
        "black_time, last_move_time, fen, history, turn, rated) VALUES "
        "('c3-game-1', 'c3ana', 'c3bob', 'c3ana', 'pvp', 'active', 60, 0, "
        "60, 60, ?, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
        "'[]', 'w', 0)", (last,))
game_mod._state_served[('c3-game-1', 'c3ana')] = (0, last + 10)
payload = {'username': 'c3ana', 'client_elapsed_ms': 0,
           'is_premove': True, 'anim_delay_ms': 350}
r = ana.post('/game/c3-game-1/move', json=dict(payload, move='e2e5'))
check(r.status_code == 400, f'lance ilegal recusado ({r.status_code})')
check(('c3-game-1', 'c3ana') in game_mod._state_served,
      'ilegal nao consumiu a entrega verificada')
r = ana.post('/game/c3-game-1/move', json=dict(payload, move='e2e4'))
data = r.get_json() or {}
check(r.status_code == 200, f'retry legal aceito ({r.status_code})')
check(('c3-game-1', 'c3ana') not in game_mod._state_served,
      'legal consumiu a entrega')
check(float(data.get('white_time') or 0) >= 59.8,
      f'premove honesto/forjado cobra ~0 no 1o lance ({data.get("white_time")})')
with get_db() as conn:
    row = conn.execute(
        "SELECT lag_credit_white FROM games WHERE id = 'c3-game-1'").fetchone()
lag_used = float(row['lag_credit_white'])
check(0.1 < lag_used <= 0.351,
      f'excedente saiu do pool (lag_credit_white={lag_used:.3f})')

# ---------------------------------------------------------------- estudos P7/P8
node = shutil.which('node')
check(node is not None, 'node disponivel p/ testar estudos')
if node:
    js = r"""
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const segA = src.slice(src.indexOf('var confirmed ='),
                       src.indexOf('function solvedCount('));
const segB = src.slice(src.indexOf('var pulledForUser'),
                       src.indexOf('function open()'));
assert(segA.includes('buildStudyBatches') && segB.includes('pullStudyProgress'));
const queue = [];
const sandbox = {
  console, setTimeout, clearTimeout, Promise, Date, JSON, Number, String,
  AbortController,  // Ciclo 6: timeout nos fetch de sync/pull
  Object, Array,
  currentUser: 'ana',
  sessionMismatchFor: '',  // Ciclo 7: 409 multi-aba
  noteStudyNotice: () => {}, noteStudySynced: () => {},  // Ciclo 8: ponte avisos/badge (fora do segmento)
  state: { solved: {}, gambitSolved: {}, elapsedById: {} },
  appState: () => ({ username: sandbox.currentUser }),
  loadState: () => {}, saveState: () => {}, showMenu: () => {},
  $: () => null, renderThemes: () => {},  // Ciclo 6: pull sem arrancar
  fetch: (url, opts) => new Promise(res => queue.push({ url, opts, res })),
};
vm.createContext(sandbox);
vm.runInContext(segA + '\n' + segB, sandbox);
const build = sandbox.buildStudyBatches;
const sleep = async () => { await new Promise(r => setTimeout(r, 0));
                            await new Promise(r => setTimeout(r, 0)); };
const ids = (n, p) => Array.from({ length: n }, (_, i) => p + i);
function sane(batches, label) {
  for (const b of batches) {
    assert(b.fast_ids.length <= 100, label + ': fast<=100');
    assert(b.solved_ids.length + b.gambit_ids.length + b.fast_ids.length <= 250,
           label + ': total<=250');
  }
}
// P7: 400 orfaos sozinhos fatiam em 4x100
let batches = build([], [], ids(400, 'f'));
assert.strictEqual(batches.length, 4); sane(batches, 'orfao400');
assert.strictEqual(JSON.stringify(batches.map(b => b.fast_ids.length)), '[100,100,100,100]');
// P7: solved nao fica atras da massa orfa
batches = build(['p1'], [], ids(400, 'f'));
assert.strictEqual(JSON.stringify(batches[0].solved_ids), '["p1"]');
assert.strictEqual(batches[0].fast_ids.length, 0);
assert.strictEqual(batches.flatMap(b => b.fast_ids).length, 400);
sane(batches, 'solved+orfao400');
// P7: gambitos tambem vao antes dos orfaos
batches = build([], ids(200, 'g'), ids(400, 'f'));
assert.strictEqual(batches[0].gambit_ids.length, 100);
assert.strictEqual(batches[0].fast_ids.length, 0);
assert.strictEqual(batches.flatMap(b => b.fast_ids).length, 400);
sane(batches, 'gambit+orfao400');
// Orfao pequeno segue de carona (contrato ciclo 2)
batches = build(['p2'], [], ['p1']);
assert.strictEqual(batches.length, 1);
assert.strictEqual(JSON.stringify(batches[0].fast_ids), '["p1"]');
// Fast do solved do delta vai no lote do solved
batches = build(ids(100, 's'), [], ids(100, 's'));
assert.strictEqual(batches.length, 1);
assert.strictEqual(batches[0].fast_ids.length, 100);

(async () => {
  // P8: ack da conta A nao marca confirmed da conta B
  sandbox.currentUser = 'ana';
  sandbox.confirmed = { user: 'ana', solved: {}, gambit: {}, fast: {} };
  sandbox.seededForUser = 'ana';
  sandbox.state = { solved: { p1: true }, gambitSolved: {},
                    elapsedById: { p1: 10 } };
  queue.length = 0;
  sandbox.runStudySync('ana');
  await sleep();
  assert.strictEqual(queue.length, 1, 'POST de A em voo');
  sandbox.currentUser = 'bob';
  sandbox.confirmed = { user: 'bob', solved: {}, gambit: {}, fast: {} };
  sandbox.seededForUser = 'bob';
  queue[0].res({ ok: true, status: 200, headers: { get: () => null },
                 json: async () => ({}) });  // Ciclo 8: Response fiel
  await sleep();
  assert.strictEqual(Object.keys(sandbox.confirmed.solved).length, 0, 'ack A nao marca B');
  assert.strictEqual(Object.keys(sandbox.confirmed.fast).length, 0, 'ack A nao marca fast B');
  assert.strictEqual(sandbox.syncInFlight, false);
  // Ack da mesma conta marca normalmente
  sandbox.currentUser = 'ana';
  sandbox.confirmed = { user: 'ana', solved: {}, gambit: {}, fast: {} };
  sandbox.seededForUser = 'ana';
  sandbox.state = { solved: { p2: true }, gambitSolved: {},
                    elapsedById: { p2: 10 } };
  queue.length = 0;
  sandbox.runStudySync('ana');
  await sleep();
  queue[0].res({ ok: true, status: 200, headers: { get: () => null },
                 json: async () => ({}) });
  await sleep();
  assert.strictEqual(sandbox.confirmed.solved.p2, true, 'ack proprio marca');
  // P8 variante: pull em voo tem dono; B nao recebe a promise de A
  sandbox.currentUser = 'ana';
  sandbox.confirmed = { user: '', solved: {}, gambit: {}, fast: {} };
  sandbox.seededForUser = '';
  sandbox.state = { solved: {}, gambitSolved: {}, elapsedById: {} };
  queue.length = 0;
  const pA = sandbox.pullStudyProgress();
  sandbox.currentUser = 'bob';
  const pB = sandbox.pullStudyProgress();
  assert.notStrictEqual(pA, pB, 'pull de B nao e a promise de A');
  queue[0].res({ ok: true, json: async () =>
    ({ solved_ids: ['a1'], gambit_ids: [], fast_ids: [] }) });
  await sleep();
  assert.strictEqual(queue.length, 2, 'pull de B disparou apos o de A');
  assert.notStrictEqual(sandbox.confirmed.user, 'ana');
  queue[1].res({ ok: true, json: async () =>
    ({ solved_ids: ['b1'], gambit_ids: [], fast_ids: [] }) });
  assert.strictEqual(await pB, true, 'pull de B semeia B');
  assert.strictEqual(await pA, false, 'pull de A descartado na troca');
  assert.strictEqual(sandbox.confirmed.user, 'bob');
  assert.strictEqual(sandbox.confirmed.solved.b1, true);
  assert.strictEqual(sandbox.confirmed.solved.a1, undefined);
  console.log('studies ciclo3: OK');
})().catch(e => { console.error(e); process.exit(1); });
"""
    with tempfile.NamedTemporaryFile(
            'w', suffix='.js', delete=False, encoding='utf-8',
            dir=os.path.dirname(os.path.abspath(os.environ['DATABASE_PATH']))) as fh:
        fh.write(js)
        js_path = fh.name
    proc = subprocess.run(
        [node, js_path, os.path.join(ROOT, 'static', 'capybara-studies.js')],
        capture_output=True, text=True)
    print(proc.stdout.strip())
    if proc.stderr.strip():
        print(proc.stderr.strip())
    check(proc.returncode == 0, 'estudos P7/P8 (node)')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
