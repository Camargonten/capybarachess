// Beta 139 (300#300 parcial): service worker testado sem dependencia,
// carregando static/sw.js num vm com mocks de self/caches/fetch.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let failures = 0;
function check(cond, label) {
  console.log((cond ? 'ok   ' : 'FALHA'), label);
  if (!cond) failures += 1;
}

const handlers = {};
const store = new Map(); // url -> Response
let cacheNames = [];
let fetchImpl = async () => { throw new Error('offline'); };

let failAddFor = null;  // Beta 140: simula asset faltando no install
const cacheObj = {
  add: async (url) => {
    if (failAddFor && String(url).includes(failAddFor)) throw new Error('404 ' + url);
    store.set(String(url), new Response('x'));
  },
  put: async (req, res) => { store.set(typeof req === 'string' ? req : req.url, res); },
  match: async (req) => store.get(typeof req === 'string' ? req : req.url),
  // Beta 140: poda do cache de runtime usa keys/delete.
  keys: async () => [...store.keys()].map(url => ({
    url: url.startsWith('http') ? url : 'https://capy.example' + url })),
  delete: async (req) => store.delete(
    typeof req === 'string' ? req : req.url.replace('https://capy.example', '')),
};
const sandbox = {
  URL, Headers, Response, Promise, console, setTimeout, clearTimeout,
  fetch: (req) => fetchImpl(req),
  caches: {
    open: async () => cacheObj,
    keys: async () => cacheNames,
    delete: async (k) => { cacheNames = cacheNames.filter(x => x !== k); return true; },
    match: async (req) => store.get(typeof req === 'string' ? req : req.url),
  },
};
sandbox.self = sandbox;
sandbox.location = { origin: 'https://capy.example' };
sandbox.skipWaiting = () => {};
let claimCalls = 0;  // Beta 141: claim dentro do waitUntil
let claimGate = null;
sandbox.clients = { claim: () => { claimCalls += 1; return claimGate || Promise.resolve(); } };
sandbox.addEventListener = (name, fn) => { handlers[name] = fn; };

const code = fs.readFileSync(path.join(__dirname, '..', 'static', 'sw.js'), 'utf8');
vm.createContext(sandbox);
vm.runInContext(code, sandbox);

function fetchEvent(url, opts = {}) {
  const event = {
    request: { url, method: opts.method || 'GET', mode: opts.mode || 'cors' },
    responded: null,
    respondWith(p) { this.responded = p; },
    waitUntil(p) { this.waited = p; },
  };
  handlers.fetch(event);
  return event;
}
const tick = () => new Promise(r => setImmediate(r));

(async () => {
  check(typeof handlers.install === 'function'
    && typeof handlers.activate === 'function'
    && typeof handlers.fetch === 'function', 'handlers install/activate/fetch');

  // POST, cross-origin e API nao sao interceptados
  check(fetchEvent('https://capy.example/game/move', { method: 'POST' }).responded === null,
    'POST nao interceptado');
  check(fetchEvent('https://outro.example/x.js').responded === null,
    'cross-origin nao interceptado');
  check(fetchEvent('https://capy.example/api/state').responded === null,
    'API nao interceptada');

  // Navegacao raiz OK guarda shell com CSRF zerado
  store.clear();
  fetchImpl = async () => new Response(
    '<meta name="csrf-token" content="segredo123"><html>oi</html>',
    { status: 200, headers: { 'content-type': 'text/html' } });
  let ev = fetchEvent('https://capy.example/', { mode: 'navigate' });
  const resp = await ev.responded;
  check(resp.status === 200, 'navegacao raiz responde 200');
  await tick(); await tick();
  const shell = store.get('/');
  check(!!shell, 'shell guardado em /');
  const shellText = shell ? await shell.text() : '';
  check(shellText.includes('content=""') && !shellText.includes('segredo123'),
    'CSRF zerado no shell guardado');

  // Navegacao nao-raiz nao sobrescreve o shell
  store.clear();
  ev = fetchEvent('https://capy.example/desafio/abc', { mode: 'navigate' });
  await ev.responded; await tick(); await tick();
  check(!store.has('/'), 'link de desafio nao sobrescreve shell');

  // Offline cai para o shell guardado
  const cachedShell = new Response('<html>offline</html>', { status: 200 });
  store.set('/', cachedShell);
  fetchImpl = async () => { throw new Error('offline'); };
  ev = fetchEvent('https://capy.example/', { mode: 'navigate' });
  const offlineResp = await ev.responded;
  check(offlineResp === cachedShell, 'offline serve shell guardado');

  // Activate apaga cache de beta antiga, mantem a atual
  const current = code.match(/capybara-beta-shell-v\d+/)[0];
  cacheNames = [current, 'capybara-beta-shell-v1', 'outro'];
  const act = { waitUntil(p) { this.waited = p; } };
  handlers.activate(act);
  await act.waited;
  check(cacheNames.length === 1 && cacheNames[0] === current,
    'activate apaga caches antigos');

  // Beta 140: offline fora da raiz nao serve o shell da home
  fetchImpl = async () => { throw new Error('offline'); };
  ev = fetchEvent('https://capy.example/desafio/abc', { mode: 'navigate' });
  const nonRootOffline = await ev.responded;
  check(nonRootOffline && nonRootOffline.type === 'error',
    'offline fora da raiz nao serve shell');

  // Beta 140: install exige manifest + assets versionados;
  // skin opcional faltando nao derruba a instalacao.
  store.clear(); failAddFor = 'skins/emerald';
  let inst = { waitUntil(p) { this.waited = p; } };
  handlers.install(inst);
  await inst.waited;
  // Beta 289: +3 assets de ensino (learning/kids/abc) no precache
  // opcional -- total de versionados no install sobe de 3 para 6.
  // Beta 293 (item 5): + capybara-tailwind.css obrigatorio = 8.
  // Beta 293 (item 6): + 11 arquivos i18n no precache opcional = 19.
  // Beta 295 (item 4): precache de i18n so o en = 9; os outros
  // idiomas entram por mensagem (ativo) ou runtime (usados).
  // Ciclo 5: previa de skins versionada (27x2, emerald falhou = 52)
  // + 8 adesivos + 3 capas novas = 72 versionados no install.
  // Ciclo 6: +13 capas refeitas +24 molduras +11 minerais +5 vazios
  // +2 icones versionados = 127.
  // Ciclo 7: +busto Camargo +11 avatares +3 capas = 142
  // (delta auditado, contagem exata).
  // Ciclo 8 (arte): +capa junina +moldura junina +par de previa
  // da skin junina (wN/bQ) = 146; teto de runtime segue 220.
  // Ciclo 9 (arte): +capa sakura +moldura sakura +par de previa
  // da skin sakura (wN/bQ) = 150; Beta 345: +4 avatares de
  // medalha (dill/anonimus/fish/rei_da_lagoa) = 154; rodada 350: +60
  // (15 molduras + 15 capas + 15 pares wN/bQ dos conjuntos novos) = 214.
  // Beta 350 (integracao): +4 torneio/imersao (css+js) = 218
  // guardados (220 versionados no shell, par emerald falhando);
  // teto de runtime 220 -> 270 (shell preservado = 237).
  check([...store.keys()].some(k => k.includes('manifest.webmanifest'))
    && [...store.keys()].filter(k => k.includes('?v=beta')).length === 218
    && [...store.keys()].some(k => k.includes('capybara-kids.js'))
    && [...store.keys()].some(k => k.includes('capybara-abc.js'))
    && [...store.keys()].some(k => k.includes('capybara-tailwind.css'))
    && [...store.keys()].some(k => k.includes('capybara-learning.css')),
    'install guarda manifest + 218 assets versionados (ensino, guia, Tailwind, i18n/en, skins, adesivos, capas, molduras, minerais, vazios)');
  failAddFor = 'capybara-beta.js';
  inst = { waitUntil(p) { this.waited = p; } };
  handlers.install(inst);
  let installFailed = false;
  try { await inst.waited; } catch (e) { installFailed = true; }
  check(installFailed, 'install falha sem asset versionado obrigatorio');
  failAddFor = null;

  // Beta 140: teto do cache de runtime poda antigos, preserva shell/raiz
  store.clear();
  store.set('/', new Response('shell'));
  store.set(`/static/capybara-beta.js?v=beta${current.match(/v(\d+)$/)[1]}`, new Response('js'));  // shell da beta corrente
  for (let i = 0; i < 280; i++) store.set(`/static/skins/x/${i}.svg`, new Response('s'));
  fetchImpl = async () => new Response('novo', { status: 200 });
  ev = fetchEvent('https://capy.example/static/skins/x/novo.svg');
  await ev.responded;
  await tick(); await tick(); await tick();
  check(store.size <= 270, `cache de runtime podado p/ <=270 (ficou ${store.size})`);
  check(store.has('/') && store.has(`/static/capybara-beta.js?v=beta${current.match(/v(\d+)$/)[1]}`),
    'poda preserva raiz e shell versionado');
  check(!store.has('/static/skins/x/0.svg'), 'poda apaga os mais antigos');

  // Beta 141 (500#500): activate so termina depois do clients.claim
  let releaseClaim;
  claimGate = new Promise(resolve => { releaseClaim = resolve; });
  claimCalls = 0;
  const act2 = { waitUntil(p) { this.waited = p; } };
  handlers.activate(act2);
  let activateSettled = false;
  act2.waited.then(() => { activateSettled = true; });
  await tick(); await tick(); await tick();
  check(claimCalls === 1 && !activateSettled,
    'activate aguarda clients.claim no waitUntil');
  releaseClaim();
  await act2.waited;
  check(activateSettled, 'activate termina apos o claim');
  claimGate = null;

  // Beta 141 (500#500): hit versionado da versao atual nao toca a rede
  const betaAtual = current.match(/v(\d+)$/)[1];
  store.clear();
  const versionedUrl = `https://capy.example/static/capybara-beta.js?v=beta${betaAtual}`;
  const versionedCached = new Response('atual', { status: 200 });
  store.set(versionedUrl, versionedCached);
  let fetchCalls = 0;
  fetchImpl = async () => { fetchCalls += 1; return new Response('rede', { status: 200 }); };
  ev = fetchEvent(versionedUrl);
  check(await ev.responded === versionedCached && fetchCalls === 0,
    'hit versionado atual responde sem fetch');
  // Versao velha em cache: responde do cache mas revalida na rede
  const oldUrl = 'https://capy.example/static/capybara-beta.js?v=beta1';
  const oldCached = new Response('velho', { status: 200 });
  store.set(oldUrl, oldCached);
  ev = fetchEvent(oldUrl);
  check(await ev.responded === oldCached && fetchCalls === 1,
    'hit de versao velha revalida na rede');
  await tick(); await tick(); await tick();
  const revalidated = store.get(oldUrl);
  check(revalidated && (await revalidated.text()) === 'rede',
    'revalidacao atualiza o cache da versao velha');

  // Beta 295 (item 4): mensagem cache-i18n guarda so o idioma ativo;
  // idioma fora da lista fechada nao baixa nada.
  store.clear();
  const msg = { data: { type: 'cache-i18n', lang: 'es' }, waitUntil(p) { this.waited = p; } };
  handlers.message(msg);
  await msg.waited;
  check([...store.keys()].filter(k => k.includes('/i18n/')).length === 1
    && [...store.keys()].some(k => k.includes('/i18n/es.js')),
    'cache-i18n guarda so o idioma ativo');
  const msgBad = { data: { type: 'cache-i18n', lang: '../../etc' }, waitUntil(p) { this.waited = p; } };
  handlers.message(msgBad);
  check(!msgBad.waited, 'cache-i18n recusa idioma fora da lista');

  // Ciclo 2: raiz com rede pendurada responde o shell apos 3 s
  // (timer real encurtado via espera de 3,2 s neste unico caso).
  store.clear();
  const shellResp = new Response('shell', { status: 200 });
  store.set('/', shellResp);
  fetchImpl = () => new Promise(() => {});  // nunca resolve
  ev = fetchEvent('https://capy.example/', { mode: 'navigate' });
  const timedResp = await ev.responded;
  check(timedResp === shellResp, 'raiz pendurada cai no shell apos timeout');

  console.log(failures ? `\n${failures} falhas` : '\nTODOS OK');
  process.exit(failures ? 1 : 0);
})().catch(err => { console.error(err); process.exit(1); });
