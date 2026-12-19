"""Beta 150 (frente frontend, 500#263 + 500#29): botoes que faltavam
das rotas da Beta 149 — interruptor "Presenca invisivel" em
Configuracoes > Perfil (GET/POST /presence/invisible) e secao
"Aparelhos conectados" em Configuracoes > Suporte & Conta
(GET /account/sessions, POST /account/sessions/revoke). Alvos 44px,
textos nos 7 idiomas, sem polling novo, sem innerHTML com dado do
servidor, anti duplo toque, resposta velha descartada e erro do
servidor traduzido pelo error_code (padrao 148/149).

Estrutural + node --check + harness Node que executa as funcoes
extraidas do template com DOM/fetch falsos.

python tests/test_beta150_frontend.py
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

# --- Rotas da Beta 149, payload exato ---------------------------------
check("fetch('/presence/invisible', { cache: 'no-store' })" in tpl
      and "fetch('/presence/invisible', {" in tpl
      and 'body: JSON.stringify({ invisible: desired })' in tpl,
      'GET/POST /presence/invisible com {invisible: bool}')
check("typeof (data && data.invisible) !== 'boolean'" in tpl,
      'presenca corrompida (sem bool) nao vira preferencia')
check("fetch('/account/sessions', { cache: 'no-store' })" in tpl
      and "fetch('/account/sessions/revoke', {" in tpl
      and 'body: JSON.stringify({ id })' in tpl,
      'GET /account/sessions + POST revoke com {id}')
check('sanitizeAccountSessions(data && data.sessions)' in tpl
      and r'/^[0-9a-f]{24}$/' in tpl,
      'lista de aparelhos saneada (id opaco, sem duplicado)')
check('data.revoked_current === true' in tpl
      and 'clearUserLocalData(ownerAtStart)' in tpl,
      'revogar o proprio aparelho limpa dados locais e recarrega')

# --- Onde os controles moram -------------------------------------------
check('id="toggle-presence-invisible"' in tpl
      and 'onchange="togglePresenceInvisible(this)"' in tpl
      and 'id="presence-invisible-status"' in tpl,
      'interruptor + estado da presenca em Configuracoes > Perfil')
# Perto do opt-out da Beta 149 (mesma secao, logo depois).
check(tpl.index('id="toggle-direct-challenges-opt-out"')
      < tpl.index('id="toggle-presence-invisible"')
      < tpl.index('id="cfg-sec-audio"'),
      'presenca invisivel ao lado do opt-out, ainda na secao Perfil')
check('id="account-sessions-list"' in tpl
      and 'id="account-sessions-status"' in tpl
      and 'id="account-sessions-refresh"' in tpl
      and "onclick=\"loadAccountSessions().catch(() => {})\"" in tpl,
      'secao Aparelhos conectados + atualizar lista em Suporte & Conta')
check(tpl.index('id="cfg-sec-support"')
      < tpl.index('id="account-sessions-list"')
      < tpl.index('id="reset-account-button"'),
      'aparelhos dentro de Suporte & Conta, antes das zonas de perigo')
tag = re.search(r'<button id="account-sessions-refresh"[^\n]*', tpl)
check(tag is not None and 'min-h-[44px]' in tag.group(0),
      'alvo 44px: account-sessions-refresh')
check(tpl.count('class="flex min-h-[44px] cursor-pointer items-center '
                'gap-2 text-xs font-bold text-slate-200"') >= 2,
      'rotulos dos interruptores (opt-out + presenca) em 44px')

# --- Bloco JS Beta 150: guardas e higiene ------------------------------
m = re.search(r'// --- Beta 150 \(500#263 \+ 500#29\): presenca invisivel e\n'
              r'(.*?)\n        function openPlayerProfile', tpl, re.S)
check(m is not None, 'bloco JS Beta 150 presente')
block = m.group(1) if m else ''
check('setInterval' not in block, 'sem polling novo')
check('.innerHTML' not in block,
      'sem innerHTML (rotulo/IP so via textContent)')
check('title.textContent = sessionItem.device' in block
      and 'button.addEventListener' in block,
      'lista montada com textContent + addEventListener')
check('presenceInvisibleBusy' in block
      and 'accountSessionBusyIds.has(id)' in block,
      'trava anti duplo toque nos dois controles')
check('seq !== presenceInvisibleLoadSeq' in block
      and 'seq !== accountSessionsLoadSeq' in block
      and 'mutationAtStart !== presenceInvisibleMutationSeq' in block
      and 'mutationAtStart !== accountSessionsMutationSeq' in block,
      'resposta velha/fora de ordem nao desfaz o espelho')
check('sessionStillCurrent(ownerAtStart, generationAtStart)' in block
      and 'ensurePresenceInvisibleOwner' in block
      and 'ensureAccountSessionsOwner' in block,
      'troca de conta nao herda espelho nem aplica resposta velha')
check('toggle.disabled = !presenceInvisibleKnown' in block,
      'interruptor travado ate o servidor confirmar o estado')
check('beta150ErrorPhrase' in block
      and "session_not_found: 'Sessão não encontrada.'" in block
      and "not_authenticated: 'Não autenticado.'" in block
      and 'status === 429' in block,
      'erro do servidor traduzido pelo error_code (429 sem codigo idem)')
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]', block),
      'sem emoji no bloco novo')
check('loadPresenceInvisible().catch'
      in tpl.split('function openConfig(')[1][:1500]
      and 'loadAccountSessions().catch'
      in tpl.split('function switchConfigSection(')[1][:1500],
      'busca ao abrir Configuracoes / secao Suporte (sem polling)')
check('renderPresenceInvisible()' in tpl.split('function setLanguage')[1][:7000]
      and 'renderAccountSessions()' in tpl.split('function setLanguage')[1][:7000],
      'estado acompanha troca de idioma')

# IDs: novos unicos e nenhum duplicado no HTML inteiro.
ids = re.findall(r'id="([^"]+)"', tpl)
for new_id in ('toggle-presence-invisible', 'presence-invisible-status',
               'account-sessions-list', 'account-sessions-status',
               'account-sessions-refresh'):
    check(ids.count(new_id) == 1, f'id unico: {new_id}')
dup = sorted({i for i in ids if ids.count(i) > 1})
check(not dup, f'IDs duplicados no HTML = 0 ({len(ids)} ids)'
      + ('' if not dup else ' :: ' + ', '.join(dup)))

# --- Textos nos 7 idiomas (pt fonte + 6 traducoes) --------------------
check('loadI18nLanguage' in tpl, 'loader i18n presente (Beta 293)')
phrases_block = tpl
new_phrases = (
    'Presença invisível',
    'Ligado: você aparece offline para todo mundo, mas continua '
    'jogando e usando o app normalmente. Convites de desafio '
    'pendentes são recusados.',
    'Você está aparecendo offline (presença invisível ligada).',
    'Você aparece online normalmente.',
    'Aparelhos conectados',
    'Veja onde sua conta está conectada e desconecte um aparelho '
    'que você não reconhece.',
    'Este aparelho', 'Aparelho desconhecido', 'Desconectar',
    'Desconectar {device}? A sessão desse aparelho será encerrada '
    'e será preciso entrar de novo nele.',
    'Desconectar este aparelho? Você será desconectado agora e '
    'precisará entrar de novo.',
    'Aparelho desconectado.',
    'Não foi possível desconectar esse aparelho.',
    'Não foi possível carregar os aparelhos conectados.',
    'Nenhum aparelho conectado encontrado.',
    'Carregando aparelhos…', 'Atualizar lista',
    'Último uso em {date}', 'Conectado desde {date}',
    'IP mascarado: {ip}',
)
for phrase in new_phrases:
    check(phrases_block.count(f"'{phrase}':") >= 6,  # Beta 293
          f'frase nos 7 idiomas: {phrase[:48]}')
check('applyI18nData' in tpl, 'i18n aplicado (Beta 293)')

# --- Harness Node: executa as funcoes extraidas ------------------------
harness = r'''
'use strict';
// DOM falso minimo: so o que o bloco Beta 150 usa.
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.textContent = '';
    this.className = ''; this.title = '';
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
for (const id of ['toggle-presence-invisible', 'presence-invisible-status',
    'account-sessions-list', 'account-sessions-status',
    'account-sessions-refresh'])
  els[id] = new El('div');
const document = { getElementById: id => els[id] || null,
                   createElement: tag => new El(tag) };
// Globais do app (versoes fieis as do template).
let userData = { username: 'alice' };
let sessionGeneration = 0;
function sessionStillCurrent(u, g) { return userData.username === u && sessionGeneration === g; }
function localizeStaticPhrase(s) { return s; }
function translateFeaturePhrase(s, v = {}) {
  for (const [k, val] of Object.entries(v)) s = s.replaceAll(`{${k}}`, String(val));
  return s;
}
function setLocalizedText(el, pt) { el.textContent = pt; }
function formatDateIntl(d) { return d.toISOString().slice(0, 10); }
const toasts = [];
function uiToast(msg, kind) { toasts.push([String(msg), kind]); }
let confirmImpl = async () => true;
const confirmCalls = [];
function uiConfirm(msg, opts) { confirmCalls.push([msg, opts]); return confirmImpl(msg, opts); }
const cleared = [];
function clearUserLocalData(u) { cleared.push(u); }
function clearAccountCaches() {}  // Ciclo 7: DM/cache entre contas
function publishAuthPing() {}  // Ciclo 7: ping entre abas
function resetLearningModules() {}  // Ciclo 7: reset Estudos/Kids/ABC
let reloads = 0;
const location = { reload() { reloads++; } };
let fetchImpl = async () => { throw new Error('fetch nao programado'); };
const fetchCalls = [];
function fetch(url, opts) { fetchCalls.push([url, opts]); return fetchImpl(url, opts); }
const okJson = data => ({ ok: true, status: 200, json: async () => data });
const errJson = (status, data) => ({ ok: false, status, json: async () => data });
const tick = () => new Promise(r => setImmediate(r));

let passed = 0;
function assert(cond, label) {
  if (!cond) { console.error('FALHA JS:', label); process.exit(1); }
  passed++; console.log('ok JS', label);
}
'''

tests_js = r'''
(async () => {
  const toggle = els['toggle-presence-invisible'];
  const status = els['presence-invisible-status'];
  const list = els['account-sessions-list'];
  const listStatus = els['account-sessions-status'];
  const ID_CUR = 'a'.repeat(24), ID_OTHER = 'b'.repeat(24),
        ID_THIRD = 'c'.repeat(24);

  // 1) Presenca: erro com error_code vira frase traduzida, travado.
  fetchImpl = async url => {
    assert(url === '/presence/invisible', 'GET /presence/invisible');
    return errJson(401, { error: 'raw', error_code: 'not_authenticated' });
  };
  await loadPresenceInvisible().catch(() => {});
  assert(!presenceInvisibleKnown && toggle.disabled
         && status.textContent === 'Não autenticado.',
         'error_code mapeado na carga, interruptor travado');

  // 2) Payload corrompido (sem bool): nao vira preferencia.
  fetchImpl = async () => okJson({ invisible: 'sim' });
  await loadPresenceInvisible().catch(() => {});
  assert(!presenceInvisibleKnown && toggle.disabled
         && status.textContent === 'Não foi possível carregar essa preferência.',
         'presenca corrompida mantem travado + aviso generico');

  // 3) Carga boa ligada: interruptor marcado, estado visivel.
  fetchImpl = async () => okJson({ invisible: true });
  await loadPresenceInvisible();
  assert(presenceInvisibleKnown && toggle.checked && !toggle.disabled
         && status.textContent.startsWith('Você está aparecendo offline'),
         'presenca invisivel ligada refletida no interruptor');

  // 4) Desligar: POST {invisible:false} e estado novo.
  fetchCalls.length = 0;
  fetchImpl = async () => okJson({ success: true, invisible: false });
  toggle.checked = false;
  await togglePresenceInvisible(toggle);
  assert(fetchCalls[0][1].method === 'POST'
         && JSON.parse(fetchCalls[0][1].body).invisible === false,
         'POST presenca {invisible:false}');
  assert(!presenceInvisible && !toggle.checked
         && status.textContent === 'Você aparece online normalmente.',
         'presenca desligada refletida');

  // 5) Duplo toque durante o POST: um POST so.
  fetchCalls.length = 0;
  let releasePost;
  fetchImpl = () => new Promise(r => { releasePost = r; });
  toggle.checked = true;
  const p1 = togglePresenceInvisible(toggle);
  toggle.checked = false;  // segundo toque tenta desfazer no meio
  const p2 = togglePresenceInvisible(toggle);
  assert(fetchCalls.length === 1 && toggle.disabled,
         'duplo toque gera 1 POST de presenca');
  releasePost(okJson({ success: true, invisible: true }));
  await Promise.all([p1, p2]);
  assert(presenceInvisible && toggle.checked && !toggle.disabled,
         'presenca final e a confirmada pelo servidor');

  // 6) Erro do servidor: volta ao estado bom + toast pelo error_code.
  fetchImpl = async () => errJson(400,
    { error: 'raw server text', error_code: 'invalid_data' });
  toggle.checked = false;
  await togglePresenceInvisible(toggle);
  assert(presenceInvisible && toggle.checked
         && status.textContent === 'Não foi possível salvar essa preferência.'
         && toasts.at(-1)[0] === 'Dados inválidos.',
         'erro ao salvar desfaz o toque e avisa traduzido');

  // 7) Carga velha em voo + salvamento no meio: velha nao desfaz.
  let releaseLoad; let gets = 0;
  fetchImpl = (url, opts) => {
    if (!opts || opts.method !== 'POST') {
      gets++;
      if (gets === 1) return new Promise(r => { releaseLoad = r; });
      return Promise.resolve(okJson({ invisible: false }));
    }
    return Promise.resolve(okJson({ success: true, invisible: false }));
  };
  const staleLoad = loadPresenceInvisible();
  toggle.checked = false;
  await togglePresenceInvisible(toggle);  // mutacao durante a carga
  releaseLoad(okJson({ invisible: true }));  // carga velha chega depois
  await staleLoad;
  assert(!presenceInvisible && !toggle.checked,
         'carga velha de presenca nao desfaz salvamento recente');

  // 8) Aparelhos: payload corrompido nao vira lista; 429 sem codigo
  //    cai na frase de limite conhecida.
  fetchImpl = async url => {
    assert(url === '/account/sessions', 'GET /account/sessions');
    return okJson({ sessions: 'nao-e-lista' });
  };
  await loadAccountSessions().catch(() => {});
  assert(!accountSessionsKnown && list.children.length === 0
         && listStatus.textContent === 'Não foi possível carregar os aparelhos conectados.',
         'lista corrompida nao vira estado, aviso generico');
  fetchImpl = async () => errJson(429, { error: 'raw' });
  await loadAccountSessions().catch(() => {});
  assert(listStatus.textContent.startsWith('Muitas requisições'),
         '429 sem error_code vira frase de limite traduzida');

  // 9) Lista boa saneada: duplicado/id torto fora, IP cru fora,
  //    rotulo malicioso como texto, atual marcado, botao 44px.
  const goodList = { sessions: [
    { id: ID_CUR, device: 'Android · Chrome', ip_hint: '187.44.10.x',
      created_at: '2026-12-01 10:00:00', last_used_at: '2026-12-11 20:00:00',
      expires_at: '2027-01-01 10:00:00', current: true },
    { id: ID_OTHER, device: '<img src=x onerror=alert(1)>',
      ip_hint: '187.44.10.99', created_at: 'lixo',
      last_used_at: '2026-12-10 09:00:00', current: false },
    { id: ID_OTHER, device: 'duplicado', current: false },
    { id: 'nao-e-id', device: 'torto', current: false },
    null, 'texto',
    { id: ID_THIRD, device: '', ip_hint: '2804:14d:1:x',
      created_at: '', last_used_at: '', current: 'sim' },
  ]};
  fetchImpl = async () => okJson(goodList);
  await loadAccountSessions();
  assert(accountSessionsKnown && accountSessions.length === 3,
         'lista de aparelhos limpa (dup/id torto/lixo fora)');
  assert(list.children.length === 3, 'tres linhas na tela');
  const curInfo = list.children[0].children[0];
  assert(curInfo.children[0].textContent === 'Android · Chrome'
         && curInfo.children[1].textContent === 'Este aparelho'
         && curInfo.children[2].textContent.includes('Último uso em 2026-12-11')
         && curInfo.children[2].textContent.includes('Conectado desde 2026-12-01')
         && curInfo.children[2].textContent.includes('IP mascarado: 187.44.10.x'),
         'atual marcado com datas e IP mascarado');
  const otherInfo = list.children[1].children[0];
  assert(otherInfo.children[0].textContent === '<img src=x onerror=alert(1)>'
         && !otherInfo.children[1].textContent.includes('187.44.10.99'),
         'rotulo malicioso e texto; IP cru corrompido nao aparece');
  const thirdInfo = list.children[2].children[0];
  assert(thirdInfo.children[0].textContent === 'Aparelho desconhecido'
         && thirdInfo.children[1].textContent.includes('2804:14d:1:x'),
         'sem rotulo vira Aparelho desconhecido; IPv6 mascarado ok');
  const otherBtn = list.children[1].children[1];
  assert(otherBtn.className.includes('min-h-[44px]')
         && otherBtn.textContent === 'Desconectar'
         && otherBtn.attrs['aria-label'].startsWith('Desconectar <img'),
         'botao desconectar 44px com aria-label');

  // 10) Cancelar a confirmacao: nenhum POST, botao volta.
  fetchCalls.length = 0; confirmCalls.length = 0;
  confirmImpl = async () => false;
  await revokeAccountSession(ID_OTHER);
  assert(confirmCalls.length === 1 && fetchCalls.length === 0
         && accountSessions.length === 3
         && !list.children[1].children[1].disabled,
         'cancelar confirmacao nao desconecta nada');

  // 11) Duplo toque no desconectar: um dialogo e um POST so; some da
  //     lista, toast de sucesso e releitura reconcilia.
  fetchCalls.length = 0; confirmCalls.length = 0;
  let releaseConfirm;
  confirmImpl = () => new Promise(r => { releaseConfirm = r; });
  fetchImpl = (url, opts) => {
    if (url === '/account/sessions/revoke')
      return Promise.resolve(okJson({ success: true, revoked_current: false }));
    return Promise.resolve(okJson({ sessions: goodList.sessions
      .filter(s => s && s.id !== ID_OTHER) }));
  };
  const r1 = revokeAccountSession(ID_OTHER);
  const r2 = revokeAccountSession(ID_OTHER);
  assert(confirmCalls.length === 1, 'duplo toque abre um dialogo so');
  releaseConfirm(true);
  await Promise.all([r1, r2]); await tick();
  const revokePosts = fetchCalls.filter(([u]) => u === '/account/sessions/revoke');
  assert(revokePosts.length === 1
         && JSON.parse(revokePosts[0][1].body).id === ID_OTHER,
         'um POST revoke com {id} do aparelho');
  assert(!accountSessions.some(s => s.id === ID_OTHER)
         && toasts.at(-1)[0] === 'Aparelho desconectado.',
         'aparelho desconectado some da lista com aviso');

  // 12) Sessao ja inexistente: frase mapeada + releitura (sem fantasma).
  fetchCalls.length = 0;
  confirmImpl = async () => true;
  fetchImpl = url => url === '/account/sessions/revoke'
    ? Promise.resolve(errJson(404,
        { error: 'raw', error_code: 'session_not_found' }))
    : Promise.resolve(okJson({ sessions: [
        { id: ID_CUR, device: 'Android · Chrome', current: true }] }));
  await revokeAccountSession(ID_THIRD); await tick();
  assert(toasts.at(-1)[0] === 'Sessão não encontrada.'
         && fetchCalls.some(([u, o]) => u === '/account/sessions' && !o?.method)
         && accountSessions.length === 1,
         'session_not_found avisa traduzido e rele a lista');

  // 13) Lista vazia conhecida: frase de vazio, sem erro.
  fetchImpl = async () => okJson({ sessions: [] });
  await loadAccountSessions();
  assert(accountSessionsKnown && list.children.length === 1
         && list.children[0].textContent === 'Nenhum aparelho conectado encontrado.',
         'lista vazia mostra frase propria');

  // 14) Desconectar o proprio aparelho: limpa dados locais + reload.
  fetchImpl = async url => url === '/account/sessions'
    ? okJson({ sessions: [
        { id: ID_CUR, device: 'Android · Chrome', current: true }] })
    : okJson({ success: true, revoked_current: true });
  await loadAccountSessions();
  confirmImpl = async msg => {
    assert(msg.startsWith('Desconectar este aparelho?'),
           'confirmacao do proprio aparelho avisa a saida imediata');
    return true;
  };
  await revokeAccountSession(ID_CUR);
  assert(cleared.at(-1) === 'alice' && reloads === 1,
         'revogar o atual limpa dados da conta e recarrega');

  // 15) Troca de conta limpa os dois espelhos.
  userData = { username: 'outra' };
  renderPresenceInvisible();
  renderAccountSessions();
  assert(!presenceInvisibleKnown && toggle.disabled && !toggle.checked
         && !accountSessionsKnown && accountSessions.length === 0
         && list.children.length === 0,
         'troca de conta limpa presenca e aparelhos');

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
          'harness Node das funcoes de presenca/aparelhos'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:600]))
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
