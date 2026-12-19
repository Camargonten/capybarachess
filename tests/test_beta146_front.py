"""Beta 146 (frente frontend/infra): alvos 44px na barra da partida
(500#499/300#295 parcial), CSS morto provado fora (300#292/#297
parcial), translateStaticPage sem reescrever DOM igual (500#470
parcial), relogio sem repintar mostrador igual (300#252 parcial),
SW com gravacao/revalidacao no waitUntil (500#500 parcial) e
CodeQL tambem no JavaScript (500#92 parcial).

DATABASE_PATH=/tmp/b146front.db python tests/test_beta147_front.py
"""
import collections
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


tpl = read('templates', 'index.html', 'index.html')
beta_css = read('static', 'capybara-beta.css')
custom_css = read('static', 'capybara-custom.css')
sw = read('static', 'sw.js')
codeql = read('.github', 'workflows', 'codeql.yml')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta, byte a byte.
check('body.beta-focus #connection-toast { bottom: calc(150px + '
      'env(safe-area-inset-bottom, 0px)); }' in tpl,
      'regra CSS do toast em modo foco preservada')

# --- 500#499/300#295: barra de controles da partida 40 -> 44px -----
check('#in-game-controls button { min-height: 44px;'
      in beta_css, 'controles da partida no celular com alvo 44px')
check('#in-game-controls button { min-height: 40px' not in beta_css,
      'regra antiga de 40px fora')

# --- 300#292/#297: seletores mortos provados -----------------------
# Morto = nome nao aparece no HTML nem em nenhum JS de static/
# (nem montado por concatenacao conhecida: piece-skin-/guide- sim,
# estes nao). Os comentarios citam os nomes; o seletor nao pode voltar.
js_corpus = tpl + ''.join(
    read('static', name) for name in os.listdir(os.path.join(ROOT, 'static'))
    if name.endswith('.js'))
for name in ('text-slate-500', 'button-like', 'icon-btn',
             'overflow-x-auto', 'flag-img'):
    check(name not in js_corpus, f'{name} nao existe no HTML/JS')
css_sem_comentario = re.sub(r'/\*.*?\*/', '', beta_css + custom_css,
                            flags=re.S)
for selector in ('.text-slate-500', 'a.button-like', 'button.icon-btn',
                 '.overflow-x-auto', '.flag-img'):
    check(selector not in css_sem_comentario,
          f'seletor morto {selector} fora do CSS')
check('.bot-card-name img {' in beta_css,
      'regra viva da bandeira do bot mantida via img')
check('button[aria-label] { min-width: 44px; }' in custom_css,
      'alvo 44px de botao com aria-label mantido')

# --- 500#92: CodeQL varre Python e JavaScript ----------------------
check('languages: python, javascript-typescript' in codeql,
      'CodeQL com python + javascript-typescript')

# --- IDs duplicados no HTML -----------------------------------------
ids = [i for i in re.findall(r'\bid="([^"]+)"', tpl) if '${' not in i]
dups = [k for k, v in collections.Counter(ids).items() if v > 1]
check(not dups, f'sem IDs duplicados no HTML ({len(ids)} ids)')

# --- 500#470: translateStaticPage nao reescreve DOM igual ----------
for needle, label in (
        ('if (!trimmedNow) continue;', 'no de espacos pulado sem cache'),
        ('if (node.nodeValue !== nextValue) node.nodeValue = nextValue;',
         'texto so escreve se mudar'),
        ('input.placeholder !== localizedPlaceholders[index]',
         'placeholder so escreve se mudar'),
        ('if (current !== localizedAttr)', 'atributo so escreve se mudar'),
        ("el.getAttribute('aria-label') !== localized",
         'aria-label fixo so escreve se mudar')):
    check(needle in tpl, label)

# --- 300#252: paintClock nao repinta mostrador igual (node) --------
start = tpl.index('function formatClock(seconds)')
end = tpl.index('let cachedClockEls', start)
clock_js = tpl[start:end]
node_clock = clock_js + r"""
let writes = 0;
function span() {
  let value = '';
  const el = {};
  Object.defineProperty(el, 'textContent', {
    get: () => value,
    set: (v) => { writes += 1; value = v; },
  });
  return el;
}
const clock = { children: [span(), span()] };
const seen = () => clock.children.map(c => c.textContent).join('');
paintClock(clock, 180.4);
if (seen() !== '03:00.00') throw new Error('180.4 -> ' + seen());  // Beta 295: centesimos
const w1 = writes;
paintClock(clock, 180.1);  // mesmo segundo exibido, acima de 20 s
paintClock(clock, 180.9);
if (writes !== w1) throw new Error('repintou mostrador igual >20s');
paintClock(clock, 179.9);
if (seen() !== '02:59.00') throw new Error('179.9 -> ' + seen());  // Beta 295: >=60s sem fracao
paintClock(clock, 20.5);
if (seen() !== '00:20.50') throw new Error('20.5 -> ' + seen());  // Beta 295: centesimos <60s
const w2 = writes;
paintClock(clock, 20.504);  // ainda 00:20.50 na tela (Beta 295)
if (writes !== w2) throw new Error('repintou 00:20.50 igual');
paintClock(clock, 19.999);
if (seen() !== '00:19.99') throw new Error('19.999 -> ' + seen());  // Beta 295: duas casas
paintClock(clock, NaN);
if (seen() !== '00:00.00') throw new Error('NaN -> ' + seen());
paintClock(clock, -5);
if (seen() !== '00:00.00') throw new Error('-5 -> ' + seen());
// Salto entre partidas: 0,180 s e 180 s nao compartilham a chave.
paintClock(clock, 0.180);
if (seen() !== '00:00.18') throw new Error('0.180 -> ' + seen());  // Beta 295
paintClock(clock, 180.4);
if (seen() !== '03:00.00') throw new Error('salto 180.4 -> ' + seen());
console.log('CLOCK_OK');
"""

# --- 500#500: SW waitUntil na gravacao e na revalidacao (node) -----
node_sw = r"""
'use strict';
const fs = require('fs');
const vm = require('vm');
const handlers = {};
const store = new Map();
let fetchImpl = async () => { throw new Error('offline'); };
let putGate = null;
let matchThrows = false;
const cacheObj = {
  add: async (url) => { store.set(String(url), new Response('x')); },
  put: async (req, res) => {
    if (putGate) await putGate;
    store.set(typeof req === 'string' ? req : req.url, res);
  },
  match: async (req) => store.get(typeof req === 'string' ? req : req.url),
  keys: async () => [...store.keys()].map(url => ({
    url: url.startsWith('http') ? url : 'https://capy.example' + url })),
  delete: async (req) => store.delete(
    typeof req === 'string' ? req : req.url.replace('https://capy.example', '')),
};
const timers = [];
const sandbox = {
  URL, Headers, Response, Promise, console,
  // Ciclo 4 (c): SW real tem timeout de 3 s na navegacao (Ciclo 2).
  setTimeout: (fn, ms) => { timers.push({ fn, ms }); return timers.length; },
  clearTimeout: () => {},
  fetch: (req) => fetchImpl(req),
  caches: {
    open: async () => cacheObj,
    keys: async () => [],
    delete: async () => true,
    match: async (req) => {
      if (matchThrows) throw new Error('cache indisponivel');
      return store.get(typeof req === 'string' ? req : req.url);
    },
  },
};
sandbox.self = sandbox;
sandbox.location = { origin: 'https://capy.example' };
sandbox.skipWaiting = () => {};
sandbox.clients = { claim: () => Promise.resolve() };
sandbox.addEventListener = (name, fn) => { handlers[name] = fn; };
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), sandbox);
function fetchEvent(url, opts = {}) {
  const event = {
    request: { url, method: opts.method || 'GET', mode: opts.mode || 'cors' },
    responded: null, waited: null,
    respondWith(p) { this.responded = p; },
    waitUntil(p) { this.waited = p; },
  };
  handlers.fetch(event);
  return event;
}
const tick = () => new Promise(r => setImmediate(r));
(async () => {
  // Navegacao raiz: waitUntil so resolve depois do put do shell.
  let releasePut;
  putGate = new Promise(r => { releasePut = r; });
  fetchImpl = async () => new Response(
    '<meta name="csrf-token" content="segredo"><html>oi</html>',
    { status: 200, headers: { 'content-type': 'text/html' } });
  let ev = fetchEvent('https://capy.example/', { mode: 'navigate' });
  if (!ev.waited) throw new Error('navegacao sem waitUntil');
  const resp = await ev.responded;
  if (resp.status !== 200) throw new Error('navegacao nao respondeu 200');
  let waitedDone = false;
  ev.waited.then(() => { waitedDone = true; });
  await tick(); await tick(); await tick();
  if (waitedDone) throw new Error('waitUntil resolveu antes do put');
  if (store.has('/')) throw new Error('shell gravado antes do gate');
  releasePut();
  await ev.waited;
  const shell = store.get('/');
  if (!shell || (await shell.text()).includes('segredo')) {
    throw new Error('shell nao gravado com CSRF zerado');
  }
  putGate = null;

  // Estatico velho em cache: responde do cache na hora, mas o
  // waitUntil segura o SW ate a revalidacao gravar.
  const oldUrl = 'https://capy.example/static/capybara-beta.js?v=beta207';  // Beta 208: versao anterior (atual e imutavel desde a Beta 141)
  const oldCached = new Response('velho', { status: 200 });
  store.set(oldUrl, oldCached);
  let releasePut2;
  putGate = new Promise(r => { releasePut2 = r; });
  fetchImpl = async () => new Response('novo', { status: 200 });
  ev = fetchEvent(oldUrl);
  if (!ev.waited) throw new Error('estatico sem waitUntil');
  if (await ev.responded !== oldCached) throw new Error('nao serviu cache');
  let waited2Done = false;
  ev.waited.then(() => { waited2Done = true; });
  await tick(); await tick(); await tick();
  if (waited2Done) throw new Error('waitUntil estatico resolveu antes do put');
  releasePut2();
  await ev.waited;
  if ((await store.get(oldUrl).text()) !== 'novo') {
    throw new Error('revalidacao nao gravou');
  }
  putGate = null;

  // Sem cache e sem rede: Response de erro, nunca undefined.
  fetchImpl = async () => { throw new Error('offline'); };
  ev = fetchEvent('https://capy.example/static/inexistente.svg');
  const offline = await ev.responded;
  if (!offline || offline.type !== 'error') {
    throw new Error('offline sem cache nao virou Response.error');
  }
  await ev.waited;

  // caches.match falhando: cai para a rede em vez de derrubar.
  matchThrows = true;
  fetchImpl = async () => new Response('da-rede', { status: 200 });
  ev = fetchEvent('https://capy.example/static/capybara-icon.svg');
  const fallback = await ev.responded;
  if ((await fallback.text()) !== 'da-rede') {
    throw new Error('fallback de rede nao funcionou');
  }
  await ev.waited;

  // Timeout da navegacao: rede pendurada + shell em cache -> apos
  // 3 s responde o shell (fetch segue atras, sem abortar).
  matchThrows = false;
  store.set('/', new Response('shell-cache', { status: 200 }));
  fetchImpl = () => new Promise(() => {});
  const timersAntes = timers.length;
  ev = fetchEvent('https://capy.example/', { mode: 'navigate' });
  const timerNav = timers.slice(timersAntes).find(t => t.ms === 3000);
  if (!timerNav) throw new Error('timeout de 3 s da navegacao nao armado');
  await timerNav.fn();
  const respTimeout = await ev.responded;
  if ((await respTimeout.text()) !== 'shell-cache') {
    throw new Error('timeout nao respondeu o shell em cache');
  }
  console.log('SW_OK');
})().catch(err => { console.error(err); process.exit(1); });
"""

for label, script, marker, args in (
        ('paintClock (node)', node_clock, 'CLOCK_OK', []),
        ('service worker (node)', node_sw, 'SW_OK',
         [os.path.join(ROOT, 'static', 'sw.js')])):
    with tempfile.NamedTemporaryFile(
            'w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(script)
        path = f.name
    try:
        proc = subprocess.run(['node', path] + args, capture_output=True,
                              text=True, timeout=60)
        check(proc.returncode == 0 and marker in proc.stdout,
              f'{label}: {marker}' + ('' if proc.returncode == 0
                                      else ' :: ' + proc.stderr.strip()[:300]))
    finally:
        os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
