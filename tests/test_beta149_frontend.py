"""Beta 149 (frente frontend, 500#244 + 500#147): botoes que faltavam
das rotas da Beta 148 — interruptor "Nao receber desafios diretos" em
Configuracoes > Perfil (GET/POST /challenges/direct/opt-out) e
silenciar/dessilenciar o chat do adversario no cabecalho do chat da
partida + lista recolhida de chats silenciados na tela Amigos
(POST /users/mute, POST /users/unmute, GET /users/muted). Alvos 44px,
textos nos 7 idiomas, sem polling novo, sem innerHTML com dado do
usuario, anti duplo toque e resposta velha descartada (padrao 148).

Estrutural + node --check + harness Node que executa as funcoes
extraidas do template com DOM/fetch falsos.

python tests/test_beta149_frontend.py
"""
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
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta, byte a byte.
check('body.beta-focus #connection-toast { bottom: calc(150px + '
      'env(safe-area-inset-bottom, 0px)); }' in tpl,
      'regra CSS do toast em modo foco preservada')

# --- Rotas da Beta 148, payload exato ---------------------------------
check("fetch('/challenges/direct/opt-out', { cache: 'no-store' })" in tpl
      and "fetch('/challenges/direct/opt-out', {" in tpl
      and 'body: JSON.stringify({ opt_out: desired })' in tpl,
      'GET/POST /challenges/direct/opt-out com {opt_out: bool}')
check("fetch(muting ? '/users/mute' : '/users/unmute'" in tpl
      and 'body: JSON.stringify({ username: target })' in tpl,
      'POST /users/mute|unmute com {username}')
check("fetch('/users/muted', { cache: 'no-store' })" in tpl
      and 'safeStringArray(data && data.muted)' in tpl,
      'GET /users/muted sem cache, lista corrompida vira lista limpa')
check("typeof (data && data.opt_out) !== 'boolean'" in tpl,
      'opt-out corrompido (sem bool) nao vira preferencia')

# --- Onde os botoes moram ----------------------------------------------
check('id="toggle-direct-challenges-opt-out"' in tpl
      and 'onchange="toggleDirectChallengesOptOut(this)"' in tpl
      and 'id="direct-challenges-opt-out-status"' in tpl,
      'interruptor + estado do opt-out em Configuracoes > Perfil')
check('id="game-chat-mute-toggle"' in tpl
      and 'onclick="toggleMuteUser(inlineArg(currentOpponentUsername))"' in tpl
      and 'id="game-chat-mute-status"' in tpl,
      'botao + aviso de estado no cabecalho do chat da partida')
check('id="muted-users-box"' in tpl and 'id="muted-users-list"' in tpl
      and 'data-no-translate' in tpl.split('id="muted-users-box"')[1][:120],
      'lista de chats silenciados recolhida (details) na tela Amigos')
tag = re.search(r'<button id="game-chat-mute-toggle"[^>]*>', tpl)
check(tag is not None and 'min-h-[44px]' in tag.group(0)
      and 'aria-pressed="false"' in tag.group(0),
      'alvo 44px + aria-pressed: game-chat-mute-toggle')
check('class="flex min-h-[44px] cursor-pointer items-center gap-2 '
      'text-xs font-bold text-slate-200"' in tpl,
      'rotulo do interruptor de opt-out em 44px')
check("currentOpponentUsername = (currentGameIsPvp && !spectatorMode)"
      in tpl,
      'adversario humano da partida alimenta o botao de mute')

# --- Bloco JS Beta 149: guardas e higiene ------------------------------
m = re.search(r'// --- Beta 149 \(500#244 \+ 500#147\): opt-out[^\n]*\n'
              r'(.*?)\n        function openPlayerProfile', tpl, re.S)
check(m is not None, 'bloco JS Beta 149 presente')
block = m.group(1) if m else ''
check('setInterval' not in block, 'sem polling novo')
check('.innerHTML' not in block, 'sem innerHTML (nome so via textContent)')
check('label.textContent = detail.display_name || name' in block
      and 'button.addEventListener' in block,
      'lista montada com textContent + addEventListener')
check('directChallengesOptOutBusy' in block
      and 'muteBusyUsers.has(target)' in block,
      'trava anti duplo toque nos dois botoes')
check('seq !== directChallengesOptOutLoadSeq' in block
      and 'seq !== mutedLoadSeq' in block
      and 'mutationAtStart !== directChallengesOptOutMutationSeq' in block
      and 'mutationAtStart !== mutedMutationSeq' in block,
      'resposta velha/fora de ordem nao desfaz o espelho')
check('sessionStillCurrent(ownerAtStart, generationAtStart)' in block
      and 'ensureDirectChallengesOptOutOwner' in block
      and 'ensureMutedOwner' in block,
      'troca de conta nao herda espelho nem aplica resposta velha')
check('target === userData.username' in block, 'nao silencia a si mesmo')
check('aria-pressed' in block
      and "'Dessilenciar o chat de {name}'" in block
      and "'Silenciar o chat de {name}'" in block,
      'estado acessivel (aria-pressed + aria-label com nome)')
check('toggle.disabled = !directChallengesOptOutKnown' in block,
      'interruptor travado ate o servidor confirmar o estado')
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]', block),
      'sem emoji no bloco novo')
check('loadDirectChallengesOptOut().catch'
      in tpl.split('function openConfig')[1][:1200]
      and 'loadMutedUsers().catch' in tpl.split('function openFriends')[1][:500]
      and 'loadMutedUsers().catch' in tpl.split('function openGameChat')[1][:500],
      'busca ao abrir Configuracoes/Amigos/chat (sem polling)')
check('updateGameChatMuteButton(); // Beta 149'
      in tpl.split('function updateChatBar')[1][:400]
      and 'renderDirectChallengesOptOut()' in tpl.split('function setLanguage')[1][:9000]
      and 'renderMutedUsers()' in tpl.split('function setLanguage')[1][:9000],
      'estado acompanha barra do chat e troca de idioma')

# IDs novos sem duplicar.
ids = re.findall(r'id="([^"]+)"', tpl)
for new_id in ('toggle-direct-challenges-opt-out',
               'direct-challenges-opt-out-status',
               'game-chat-mute-toggle', 'game-chat-mute-status',
               'muted-users-box', 'muted-users-summary',
               'muted-users-list'):
    check(ids.count(new_id) == 1, f'id unico: {new_id}')

# --- Textos nos 7 idiomas (pt fonte + 6 traducoes) ---------------------
check('loadI18nLanguage' in tpl, 'loader i18n presente (Beta 293)')
phrases_block = tpl
for phrase in ('Não receber desafios diretos',
               'Ligado: ninguém pode te desafiar direto e convites '
               'pendentes são recusados. Desafios por link e partidas '
               'online continuam normais.',
               'Você não está recebendo desafios diretos.',
               'Você pode receber desafios diretos.',
               'Não foi possível salvar essa preferência.',
               'Não foi possível carregar essa preferência.',
               'Salvando…',
               'Silenciar chat', 'Dessilenciar chat',
               'Silenciar o chat de {name}',
               'Dessilenciar o chat de {name}',
               'Chats silenciados', 'Ninguém silenciado.',
               'Chat silenciado: novas mensagens do adversário não '
               'aparecem para você.',
               'Não foi possível silenciar o chat.',
               'Não foi possível dessilenciar o chat.',
               'Não foi possível carregar os chats silenciados.'):
    check(phrases_block.count(f"'{phrase}':") >= 6,  # Beta 293
          f'frase nos 7 idiomas: {phrase[:48]}')
check('applyI18nData' in tpl, 'i18n aplicado (Beta 293)')

# --- Harness Node: executa as funcoes extraidas ------------------------
harness = r'''
'use strict';
// Beta 294: helpers de identidade fora do bloco extraido.
const safeArray = v => Array.isArray(v) ? v : [];
const validBannerId = id => !!id;
const shopItemImageUrl = id => '/static/' + id + '.svg';
// DOM falso minimo: so o que o bloco Beta 149 usa.
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.textContent = '';
    this.innerText = ''; this.className = ''; this.title = '';
    this.disabled = false; this.checked = false; this.attrs = {};
    this.listeners = {}; this.dataset = {};
    const set = new Set();
    this.classList = {
      add: (...c) => c.forEach(x => set.add(x)),
      remove: (...c) => c.forEach(x => set.delete(x)),
      contains: c => set.has(c),
      toggle: (c, force) => { const on = force === undefined ? !set.has(c) : !!force;
        if (on) set.add(c); else set.delete(c); return on; }
    };
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  appendChild(el) { this.children.push(el); return el; }
  append(...els) { els.forEach(el => this.children.push(el)); }
  replaceChildren() { this.children = []; }
  addEventListener(type, fn) { this.listeners[type] = fn; }
}
// Ciclo 6: vazio ilustrado fora do bloco extraido (helper do template).
function emptyStateNode(icon, text, rawText) {
  const el = new El('div');
  el.textContent = rawText ? text : localizeStaticPhrase(text);
  return el;
}
const els = {};
for (const id of ['toggle-direct-challenges-opt-out',
    'direct-challenges-opt-out-status', 'muted-users-summary',
    'muted-users-list', 'game-chat-mute-toggle', 'game-chat-mute-status'])
  els[id] = new El('div');
const document = { getElementById: id => els[id] || null,
                   createElement: tag => new El(tag) };
// Globais do app (versoes fieis as do template).
let userData = { username: 'alice' };
let sessionGeneration = 0;
let currentLanguage = 'pt';
function sessionStillCurrent(u, g) { return userData.username === u && sessionGeneration === g; }
function safeStringArray(v) { return Array.isArray(v) ? v.filter(i => typeof i === 'string' && i) : []; }
function localizeStaticPhrase(s) { return s; }
function translateFeaturePhrase(s, v = {}) {
  for (const [k, val] of Object.entries(v)) s = s.replaceAll(`{${k}}`, String(val));
  return s;
}
function setLocalizedText(el, pt) { el.textContent = pt; }
function inlineArg(v) { return encodeURIComponent(String(v ?? '')).replace(/'/g, '%27'); }
function safeDecode(v) { try { return decodeURIComponent(v || ''); } catch (e) { return String(v || ''); } }
const toasts = [];
function uiToast(msg, kind) { toasts.push([String(msg), kind]); }
let chatAvail = true;
function chatAvailable() { return chatAvail; }
let chatPolls = 0;
function pollGameChat() { chatPolls++; }
let fetchImpl = async () => { throw new Error('fetch nao programado'); };
const fetchCalls = [];
function fetch(url, opts) { fetchCalls.push([url, opts]); return fetchImpl(url, opts); }
const okJson = data => ({ ok: true, json: async () => data });
const errJson = (status, data) => ({ ok: false, status, json: async () => data });

let passed = 0;
function assert(cond, label) {
  if (!cond) { console.error('FALHA JS:', label); process.exit(1); }
  passed++; console.log('ok JS', label);
}
'''

tests_js = r'''
(async () => {
  const toggle = els['toggle-direct-challenges-opt-out'];
  const optStatus = els['direct-challenges-opt-out-status'];
  const muteBtn = els['game-chat-mute-toggle'];
  const muteStatus = els['game-chat-mute-status'];

  // 1) Opt-out corrompido: nao vira preferencia, interruptor travado.
  fetchImpl = async url => {
    assert(url === '/challenges/direct/opt-out', 'GET opt-out');
    return okJson({ opt_out: 'sim' });
  };
  await loadDirectChallengesOptOut().catch(() => {});
  assert(!directChallengesOptOutKnown && toggle.disabled
         && optStatus.textContent === 'Não foi possível carregar essa preferência.',
         'opt-out corrompido mantem travado + aviso');

  // 2) Carga boa ligada: interruptor marcado e liberado, estado visivel.
  fetchImpl = async () => okJson({ opt_out: true });
  await loadDirectChallengesOptOut();
  assert(directChallengesOptOutKnown && toggle.checked && !toggle.disabled
         && optStatus.textContent === 'Você não está recebendo desafios diretos.',
         'opt-out ligado refletido no interruptor');

  // 3) Desligar: POST {opt_out:false} e estado novo.
  fetchCalls.length = 0;
  fetchImpl = async () => okJson({ success: true, opt_out: false });
  toggle.checked = false;
  await toggleDirectChallengesOptOut(toggle);
  assert(fetchCalls[0][1].method === 'POST'
         && JSON.parse(fetchCalls[0][1].body).opt_out === false,
         'POST opt-out {opt_out:false}');
  assert(!directChallengesOptOut && !toggle.checked
         && optStatus.textContent === 'Você pode receber desafios diretos.',
         'opt-out desligado refletido');

  // 4) Duplo toque durante o POST: um POST so.
  fetchCalls.length = 0;
  let releasePost;
  fetchImpl = () => new Promise(r => { releasePost = r; });
  toggle.checked = true;
  const p1 = toggleDirectChallengesOptOut(toggle);
  toggle.checked = false;  // segundo toque tenta desfazer no meio
  const p2 = toggleDirectChallengesOptOut(toggle);
  assert(fetchCalls.length === 1, 'duplo toque gera 1 POST de opt-out');
  releasePost(okJson({ success: true, opt_out: true }));
  await Promise.all([p1, p2]);
  assert(directChallengesOptOut && toggle.checked,
         'opt-out final e o confirmado pelo servidor');

  // 5) Erro do servidor: volta ao estado bom + aviso.
  fetchImpl = async () => errJson(400, { error: 'Dados inválidos.' });
  toggle.checked = false;
  await toggleDirectChallengesOptOut(toggle);
  assert(directChallengesOptOut && toggle.checked
         && optStatus.textContent === 'Não foi possível salvar essa preferência.'
         && toasts.at(-1)[0] === 'Dados inválidos.',
         'erro ao salvar desfaz o toque e avisa');

  // 6) Carga velha em voo + salvamento no meio: velha nao desfaz.
  let releaseLoad; let optGets = 0;
  fetchImpl = (url, opts) => {
    if (!opts || opts.method !== 'POST') {
      optGets++;
      if (optGets === 1) return new Promise(r => { releaseLoad = r; });
      return Promise.resolve(okJson({ opt_out: false }));
    }
    return Promise.resolve(okJson({ success: true, opt_out: false }));
  };
  const staleLoad = loadDirectChallengesOptOut();
  toggle.checked = false;
  await toggleDirectChallengesOptOut(toggle);  // mutacao durante a carga
  releaseLoad(okJson({ opt_out: true }));       // carga velha chega depois
  await staleLoad;
  assert(!directChallengesOptOut && !toggle.checked,
         'carga velha de opt-out nao desfaz salvamento recente');

  // 7) Mute sem lista conhecida + erro de carga: botao oculto, aviso.
  currentOpponentUsername = 'bob';
  fetchImpl = async url => {
    assert(url === '/users/muted', 'GET /users/muted');
    return errJson(500, { error: 'Erro interno no servidor. Tente novamente mais tarde.' });
  };
  await loadMutedUsers().catch(() => {});
  assert(!mutedKnown && muteBtn.classList.contains('hidden')
         && !muteStatus.classList.contains('hidden')
         && muteStatus.textContent === 'Não foi possível carregar os chats silenciados.',
         'erro ao carregar silenciados: botao oculto + aviso, sem chutar estado');

  // 8) Lista boa: corrompidos fora, duplicado some, contador certo.
  fetchImpl = async () => okJson({ muted: ['carol', 'carol', 42, null, '', '<img src=x>'] });
  await loadMutedUsers();
  assert(mutedKnown && mutedUsers.size === 2, 'lista de silenciados limpa');
  assert(els['muted-users-summary'].textContent === 'Chats silenciados (2)',
         'contador no summary de silenciados');
  const rows = els['muted-users-list'].children;
  assert(rows.length === 2 && rows[1].children[0].textContent === '<img src=x>',
         'nome malicioso entra como textContent, nao HTML');
  assert(rows[0].children[1].attrs['aria-label'] === 'Dessilenciar o chat de carol',
         'aria-label do dessilenciar com nome');

  // 9) Botao da partida: adversario nao silenciado -> Silenciar chat.
  renderMutedUsers();
  assert(!muteBtn.classList.contains('hidden')
         && muteBtn.textContent === 'Silenciar chat'
         && muteBtn.attrs['aria-pressed'] === 'false'
         && muteBtn.attrs['aria-label'] === 'Silenciar o chat de bob'
         && muteStatus.classList.contains('hidden'),
         'botao silenciar visivel no chat da partida');
  // Assinatura: sem mudanca nao reescreve; force reescreve.
  muteBtn.textContent = 'x';
  updateGameChatMuteButton();
  assert(muteBtn.textContent === 'x', 'assinatura evita reescrita no poll');
  updateGameChatMuteButton(true);
  assert(muteBtn.textContent === 'Silenciar chat', 'force remonta o botao');

  // 10) Silenciar o adversario: POST certo, estado visivel.
  fetchCalls.length = 0;
  fetchImpl = async url => url === '/users/mute'
    ? okJson({ success: true, muted: true })
    : okJson({ muted: ['carol', '<img src=x>', 'bob'] });
  await toggleMuteUser(inlineArg('bob'));
  assert(fetchCalls[0][0] === '/users/mute'
         && JSON.parse(fetchCalls[0][1].body).username === 'bob',
         'POST /users/mute {username: bob}');
  assert(mutedUsers.has('bob') && muteBtn.textContent === 'Dessilenciar chat'
         && muteBtn.attrs['aria-pressed'] === 'true'
         && !muteStatus.classList.contains('hidden')
         && muteStatus.textContent.startsWith('Chat silenciado:'),
         'silenciado refletido no botao + aviso de estado');

  // 11) Dessilenciar: POST unmute + busca mensagens retidas ja.
  fetchCalls.length = 0;
  const pollsBefore = chatPolls;
  fetchImpl = async url => url === '/users/unmute'
    ? okJson({ success: true, muted: false })
    : okJson({ muted: ['carol', '<img src=x>'] });
  await toggleMuteUser(inlineArg('bob'));
  assert(fetchCalls[0][0] === '/users/unmute' && !mutedUsers.has('bob')
         && muteBtn.textContent === 'Silenciar chat'
         && muteStatus.classList.contains('hidden'),
         'dessilenciado refletido no botao, aviso some');
  assert(chatPolls === pollsBefore + 1,
         'dessilenciar busca mensagens retidas sem esperar o poll');

  // 12) Duplo toque no mute: um POST so.
  fetchCalls.length = 0;
  let releaseMute;
  fetchImpl = url => url === '/users/mute'
    ? new Promise(r => { releaseMute = r; })
    : Promise.resolve(okJson({ muted: ['carol', '<img src=x>', 'bob'] }));
  const m1 = toggleMuteUser(inlineArg('bob'));
  const m2 = toggleMuteUser(inlineArg('bob'));
  assert(fetchCalls.filter(([u]) => u === '/users/mute').length === 1,
         'duplo toque gera 1 POST de mute');
  releaseMute(okJson({ success: true, muted: true }));
  await Promise.all([m1, m2]);
  assert(mutedUsers.has('bob'), 'mute aplicado uma vez');

  // 13) Erro do servidor no mute: espelho nao muda, aviso aparece.
  fetchImpl = async () => errJson(404, { error: 'Usuário não encontrado.' });
  await toggleMuteUser(inlineArg('ninguem'));
  assert(!mutedUsers.has('ninguem')
         && toasts.at(-1)[0] === 'Usuário não encontrado.',
         'erro de mute nao altera espelho');

  // 14) Si mesmo / vazio: no-op sem chamar o servidor.
  fetchCalls.length = 0;
  await toggleMuteUser(inlineArg('alice'));
  await toggleMuteUser('');
  assert(fetchCalls.length === 0, 'silenciar a si mesmo/vazio e no-op');

  // 15) Fora de partida PvP o botao some mesmo com lista conhecida.
  chatAvail = false;
  renderMutedUsers();
  assert(muteBtn.classList.contains('hidden')
         && muteStatus.classList.contains('hidden'),
         'sem chat de partida, sem botao de mute');
  chatAvail = true;

  // 16) Lista velha em voo + mute no meio: velha nao desfaz.
  let releaseList; let listCalls = 0;
  fetchImpl = url => {
    if (url === '/users/muted') {
      listCalls++;
      if (listCalls === 1) return new Promise(r => { releaseList = r; });
      return Promise.resolve(okJson({ muted: ['carol', '<img src=x>', 'bob', 'dave'] }));
    }
    return Promise.resolve(okJson({ success: true, muted: true }));
  };
  const staleList = loadMutedUsers();
  await toggleMuteUser(inlineArg('dave'));  // mutacao durante a lista em voo
  releaseList(okJson({ muted: [] }));        // lista velha chega depois
  await staleList;
  assert(mutedUsers.has('dave') && mutedUsers.has('bob'),
         'lista velha nao desfaz mute recente');

  // 17) Troca de conta limpa os dois espelhos.
  userData = { username: 'outra' };
  renderDirectChallengesOptOut();
  renderMutedUsers();
  assert(!directChallengesOptOutKnown && toggle.disabled && !toggle.checked
         && !mutedKnown && mutedUsers.size === 0
         && muteBtn.classList.contains('hidden'),
         'troca de conta limpa opt-out e silenciados');

  console.log('JS OK', passed, 'asserts');
})().catch(e => { console.error('ERRO JS', e); process.exit(1); });
'''

with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(harness + block + tests_js)
    harness_path = f.name
try:
    proc = subprocess.run(['node', harness_path], capture_output=True,
                          text=True, timeout=60)
    print(proc.stdout, end='')
    check(proc.returncode == 0 and 'JS OK' in proc.stdout,
          'harness Node das funcoes de opt-out/mute'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:400]))
finally:
    os.unlink(harness_path)

# --- node --check do script inline principal ---------------------------
scripts = re.findall(r'<script>(.*?)</script>', tpl, re.S)
big = max(scripts, key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(big)
    path = f.name
try:
    proc = subprocess.run(['node', '--check', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0, 'node --check script inline'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
