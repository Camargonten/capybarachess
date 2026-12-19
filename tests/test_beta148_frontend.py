"""Beta 148 (frente frontend, 500#265): botoes bloquear/desbloquear
na tela usando as rotas da Beta 147 (POST /users/block,
POST /users/unblock, GET /users/blocked): perfil, conversa, pedido
recebido e lista recolhida de bloqueados na tela Amigos. Alvos 44px,
textos nos 7 idiomas, sem polling novo, sem innerHTML com dado do
usuario. Extra parcial 500#499: acoes do perfil/Amigos em 44px.

Estrutural + node --check + harness Node que executa as funcoes de
bloqueio extraidas do template com DOM/fetch falsos.

python tests/test_beta148_frontend.py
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

# --- Rotas da Beta 147, payload exato ---------------------------------
check("fetch(blocking ? '/users/block' : '/users/unblock'" in tpl
      and 'body: JSON.stringify({ username: target })' in tpl,
      'POST /users/block|unblock com {username}')
check("fetch('/users/blocked', { cache: 'no-store' })" in tpl,
      'GET /users/blocked sem cache')
check('safeStringArray(data && data.blocked)' in tpl,
      'lista bloqueada corrompida vira lista limpa')

# --- Onde os botoes moram ----------------------------------------------
check('id="player-profile-block-toggle"' in tpl
      and 'onclick="toggleBlockUser(inlineArg(viewedPlayerName))"' in tpl,
      'botao bloquear no perfil')
check('id="chat-block-toggle"' in tpl
      and 'onclick="toggleBlockUser(inlineArg(selectedFriend))"' in tpl
      and 'id="chat-block-status"' in tpl,
      'botao + aviso de estado na conversa')
check("onclick=\"toggleBlockUser('${inlineArg(sender)}')\"" in tpl,
      'bloquear direto do pedido de amizade recebido')
check('id="blocked-users-box"' in tpl and 'id="blocked-users-list"' in tpl
      and 'data-no-translate' in tpl.split('id="blocked-users-box"')[1][:120],
      'lista de bloqueados recolhida (details) na tela Amigos')
for btn in ('player-profile-block-toggle', 'chat-block-toggle',
            'player-profile-add-friend', 'player-profile-send-gift',
            'player-profile-challenge'):
    tag = re.search(r'<button id="%s"[^>]*>' % btn, tpl)
    check(tag is not None and 'min-h-[44px]' in tag.group(0),
          f'alvo 44px: {btn}')
check('class="min-h-[44px] px-2 text-emerald-300"' in tpl
      and 'class="min-h-[44px] break-all text-left' in tpl,
      'aceitar/recusar/bloquear e linha do amigo em 44px (500#499 parcial)')

# --- Bloco JS do bloqueio: guardas e higiene ---------------------------
m = re.search(r'// --- Beta 148 \(500#265\): bloquear/desbloquear na tela[^\n]*\n'
              r'(.*?)\n        function openPlayerProfile', tpl, re.S)
check(m is not None, 'bloco JS Beta 148 presente')
block = m.group(1) if m else ''
check('setInterval' not in block, 'sem polling novo')
check('.innerHTML' not in block, 'sem innerHTML (nome so via textContent)')
check('label.textContent = detail.display_name || name' in block
      and 'button.addEventListener' in block,
      'lista montada com textContent + addEventListener')
check('blockBusyUsers.has(target)' in block
      and 'blockBusyUsers.add(target)' in block,
      'trava anti duplo toque ja na confirmacao')
check('seq !== blockedLoadSeq' in block
      and 'mutationAtStart !== blockedMutationSeq' in block,
      'resposta velha/fora de ordem nao desfaz o espelho')
check('sessionStillCurrent(ownerAtStart, generationAtStart)' in block
      and 'ensureBlockedOwner' in block,
      'troca de conta nao herda bloqueios nem aplica resposta velha')
check('target === userData.username' in block, 'nao bloqueia a si mesmo')
check("aria-pressed" in block and "translateFeaturePhrase(\n"
      "                        blocked ? 'Desbloquear {name}'" in block
      or "'Desbloquear {name}'" in block,
      'estado acessivel (aria-pressed + aria-label com nome)')
check('input.disabled = blocked' in block,
      'conversa com bloqueado vira somente leitura')
check('profileBaseActions' in block and 'blocked || !profileBaseActions.add' in block,
      'perfil bloqueado esconde adicionar/presente/desafio e restaura')
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]', block),
      'sem emoji no bloco novo')
check('loadBlockedUsers().catch' in tpl.split('function openFriends')[1][:400]
      and 'loadBlockedUsers().catch' in tpl.split('function openChat(')[1][:2600],  # Beta 294: cabecalho DM maior
      'busca ao abrir Amigos/conversa (sem polling)')

# IDs novos sem duplicar.
ids = re.findall(r'id="([^"]+)"', tpl)
for new_id in ('blocked-users-box', 'blocked-users-summary',
               'blocked-users-list', 'chat-block-toggle',
               'chat-block-status', 'player-profile-block-toggle'):
    check(ids.count(new_id) == 1, f'id unico: {new_id}')

# --- Textos nos 7 idiomas (pt fonte + 6 traducoes) ---------------------
check('loadI18nLanguage' in tpl, 'loader i18n presente (Beta 293)')
phrases_block = tpl
for phrase in ('Bloquear', 'Desbloquear', 'Bloquear {name}',
               'Desbloquear {name}', 'Bloquear {name}?',
               'Desbloquear {name}?',
               'A pessoa não poderá enviar mensagens, pedidos de amizade '
               'nem desafios para você. A amizade, se houver, será '
               'desfeita. Você pode desbloquear depois na tela Amigos.',
               'A pessoa poderá voltar a enviar mensagens, pedidos de '
               'amizade e desafios para você.',
               '{name}: bloqueio ativado.', '{name}: bloqueio removido.',
               'Usuários bloqueados', 'Ninguém bloqueado.',
               'Você bloqueou esta pessoa.',
               'Não foi possível bloquear.',
               'Não foi possível desbloquear.',
               'Não foi possível carregar os usuários bloqueados.',
               'Dados inválidos.'):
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
// DOM falso minimo: so o que o bloco Beta 148 usa.
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.textContent = '';
    this.innerText = ''; this.className = ''; this.title = '';
    this.disabled = false; this.attrs = {}; this.listeners = {};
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
for (const id of ['blocked-users-summary', 'blocked-users-list',
    'player-profile-block-toggle', 'player-profile-friend-status',
    'player-profile-add-friend', 'player-profile-send-gift',
    'player-profile-challenge', 'chat-block-toggle', 'chat-block-status',
    'chat-input', 'send-message']) els[id] = new El('div');
const document = { getElementById: id => els[id] || null,
                   createElement: tag => new El(tag) };
// Globais do app (versoes fieis as do template).
let userData = { username: 'alice' };
let viewedPlayerName = null;
let selectedFriend = null;
let sessionGeneration = 0;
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
let friendsReloads = 0;
function loadFriends() { friendsReloads++; return Promise.resolve(); }
const alerts = [];
function alert(msg) { alerts.push(String(msg)); }
let confirmImpl = async () => true;
const confirmCalls = [];
function uiConfirm(msg, opts) { confirmCalls.push([msg, opts]); return confirmImpl(msg, opts); }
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
  // 1) Lista inicial: corrompidos fora, duplicado some, contador certo.
  fetchImpl = async url => {
    assert(url === '/users/blocked', 'GET /users/blocked');
    return okJson({ blocked: ['bob', 'bob', 42, null, '', '<img src=x>'] });
  };
  await loadBlockedUsers();
  assert(blockedKnown && blockedUsers.size === 2, 'lista limpa sem duplicado');
  assert(els['blocked-users-summary'].textContent === 'Usuários bloqueados (2)',
         'contador no summary');
  const rows = els['blocked-users-list'].children;
  assert(rows.length === 2 && rows[1].children[0].textContent === '<img src=x>',
         'nome malicioso entra como textContent, nao HTML');
  assert(rows[0].children[1].attrs['aria-label'] === 'Desbloquear bob',
         'aria-label do desbloquear com nome');

  // 2) Perfil de bloqueado: botao Desbloquear, acoes escondidas, estado.
  viewedPlayerName = 'bob';
  profileBaseFriendStatus = 'Vocês já são amigos.';
  profileBaseActions = { add: false, gift: true, challenge: true };
  updateBlockButtons();
  assert(els['player-profile-block-toggle'].textContent === 'Desbloquear'
         && els['player-profile-block-toggle'].attrs['aria-pressed'] === 'true',
         'perfil bloqueado mostra Desbloquear + aria-pressed');
  assert(els['player-profile-send-gift'].classList.contains('hidden')
         && els['player-profile-challenge'].classList.contains('hidden'),
         'presente/desafio escondidos p/ bloqueado');
  assert(els['player-profile-friend-status'].innerText === 'Você bloqueou esta pessoa.',
         'estado bloqueado visivel no perfil');

  // 3) Conversa com bloqueado: somente leitura + aviso.
  selectedFriend = 'bob';
  els['chat-input'].disabled = false; els['send-message'].disabled = false;
  updateBlockButtons();
  assert(els['chat-input'].disabled && els['send-message'].disabled
         && !els['chat-block-status'].classList.contains('hidden'),
         'conversa bloqueada somente leitura com aviso');

  // 4) Desbloquear pelo botao da lista (clique real no listener).
  fetchCalls.length = 0; confirmCalls.length = 0;
  fetchImpl = async url => url === '/users/unblock'
    ? okJson({ success: true, blocked: false })
    : okJson({ blocked: ['<img src=x>'] });
  await rows[0].children[1].listeners.click();
  assert(fetchCalls[0][0] === '/users/unblock'
         && JSON.parse(fetchCalls[0][1].body).username === 'bob',
         'POST /users/unblock {username: bob}');
  assert(confirmCalls[0][0].startsWith('Desbloquear bob?')
         && confirmCalls[0][1].okText === 'Desbloquear',
         'confirmacao clara de desbloquear');
  assert(!blockedUsers.has('bob') && alerts.at(-1) === 'bob: bloqueio removido.',
         'espelho + aviso de desbloqueio');
  assert(!els['chat-input'].disabled, 'conversa volta a aceitar mensagem');
  assert(els['player-profile-block-toggle'].textContent === 'Bloquear'
         && !els['player-profile-send-gift'].classList.contains('hidden'),
         'perfil restaura acoes apos desbloquear');

  // 5) Cancelar confirmacao nao chama o servidor.
  fetchCalls.length = 0;
  confirmImpl = async () => false;
  await toggleBlockUser(inlineArg('bob'));
  assert(fetchCalls.length === 0 && !blockedUsers.has('bob'),
         'cancelar nao bloqueia nem chama servidor');
  confirmImpl = async () => true;

  // 6) Bloquear: confirmacao explica efeitos, POST certo, listas recarregam.
  fetchImpl = async url => url === '/users/block'
    ? okJson({ success: true, blocked: true })
    : okJson({ blocked: ['<img src=x>', 'bob'] });
  const reloadsBefore = friendsReloads;
  await toggleBlockUser(inlineArg('bob'));
  assert(confirmCalls.at(-1)[0].includes('não poderá enviar mensagens')
         && confirmCalls.at(-1)[1].danger === true,
         'confirmacao de bloquear explica efeitos (danger)');
  assert(blockedUsers.has('bob') && alerts.at(-1) === 'bob: bloqueio ativado.',
         'bloqueio aplicado + aviso');
  assert(friendsReloads === reloadsBefore + 1, 'amigos/pedidos recarregam ao bloquear');

  // 7) Duplo toque durante a confirmacao: uma confirmacao so.
  confirmCalls.length = 0; fetchCalls.length = 0;
  let releaseConfirm;
  confirmImpl = () => new Promise(r => { releaseConfirm = r; });
  const p1 = toggleBlockUser(inlineArg('carol'));
  const p2 = toggleBlockUser(inlineArg('carol'));
  assert(confirmCalls.length === 1, 'duplo toque abre 1 confirmacao');
  fetchImpl = async url => url === '/users/block'
    ? okJson({ success: true, blocked: true })
    : okJson({ blocked: ['<img src=x>', 'bob', 'carol'] });
  releaseConfirm(true);
  await Promise.all([p1, p2]);
  assert(fetchCalls.filter(([u]) => u === '/users/block').length === 1,
         'duplo toque gera 1 POST');
  confirmImpl = async () => true;

  // 8) Erro do servidor: espelho nao muda, erro localizado aparece.
  fetchImpl = async () => errJson(404, { error: 'Usuário não encontrado.' });
  await toggleBlockUser(inlineArg('ninguem'));
  assert(!blockedUsers.has('ninguem')
         && alerts.at(-1) === 'Usuário não encontrado.',
         'erro do servidor nao altera espelho');

  // 9) Si mesmo / vazio: no-op sem confirmacao.
  confirmCalls.length = 0;
  await toggleBlockUser(inlineArg('alice'));
  await toggleBlockUser('');
  assert(confirmCalls.length === 0, 'bloquear a si mesmo/vazio e no-op');

  // 10) Lista em voo + bloqueio no meio: resposta velha descartada.
  let releaseList;
  let listCalls = 0;
  fetchImpl = url => {
    if (url === '/users/blocked') {
      listCalls++;
      if (listCalls === 1) return new Promise(r => { releaseList = r; });
      return Promise.resolve(okJson({ blocked: ['<img src=x>', 'bob', 'carol', 'dave'] }));
    }
    return Promise.resolve(okJson({ success: true, blocked: true }));
  };
  const staleLoad = loadBlockedUsers();
  await toggleBlockUser(inlineArg('dave'));  // mutacao durante a lista em voo
  releaseList(okJson({ blocked: [] }));      // lista velha chega depois
  await staleLoad;
  assert(blockedUsers.has('dave') && blockedUsers.has('bob'),
         'lista velha nao desfaz bloqueio recente');

  // 11) Troca de conta limpa o espelho.
  userData = { username: 'outra' };
  renderBlockedUsers();
  assert(!blockedKnown && blockedUsers.size === 0
         && els['player-profile-block-toggle'].classList.contains('hidden'),
         'troca de conta limpa bloqueios e esconde botao');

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
          'harness Node das funcoes de bloqueio'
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
