"""Beta 158 (frente frontend): 300#149 cliente adota ?avatar_hashes=
e 500#499 lote de texto 11px -> 12px fora da partida.

Cliente: copia local de avatar SO em memoria (username -> hash+foto,
teto de entradas/tamanho, descarte do mais antigo), mapa enviado em
ranking/busca/perfil/amigos/membros de clube (detalhe e mensagens
antigas), foto omitida reinjetada antes da renderizacao, foto
trocada atualiza e removida limpa a copia, logout/troca de conta
limpam tudo. Sem polling novo, sem texto novo visivel (sem i18n),
sem localStorage p/ foto.

Texto: 17 ocorrencias text-[11px] -> text-[12px] fora da partida
(assistir amigo, sessoes da conta, rever no perfil, ajuda, selo
'editada' da DM, conquistas com truncate no subtitulo, loja e os 9
botoes de membro do clube em flex-wrap). Restam 38.

python tests/test_beta158_frontend.py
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

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do toast de conexao em modo foco preservada byte a byte.
check('        body.beta-focus #connection-toast { bottom: '
      'calc(150px + env(safe-area-inset-bottom, 0px)); }' in tpl,
      'toast de conexao em modo foco intacto')

# IDs sem duplicar.
ids = re.findall(r'\bid="([^"]+)"', tpl)
dups = [k for k, v in collections.Counter(ids).items() if v > 1]
check(not dups, f'IDs sem duplicar ({len(ids)} ids, dup={dups[:5]})')

# --- 300#149: mapa nas 5 listas (clube em 2 chamadas) ----------------
for trecho in [
        '/users/search?username=${encodeURIComponent(userData.username)}'
        '&query=${encodeURIComponent(query)}&${avatarHashesQuery()}',
        '/friends?username=${encodeURIComponent(userData.username)}'
        '&${avatarHashesQuery()}',
        '/players/${encodeURIComponent(username)}?fields=modal&${avatarHashesQuery()}',  # Ciclo 13: modal projetado
        '/ranking/online?mode=${encodeURIComponent(onlineMode)}&username=${encodeURIComponent(username)}'
        '&t=${Date.now()}&${avatarHashesQuery()}',
        'members_limit=${clubMembersLimit}'
        '&messages_limit=${CLUB_MESSAGES_PAGE}'
        '&defer=utilities,management&${avatarHashesQuery()}',  # Ciclo 13: paineis adiados
        # Ciclo 12: mensagens anteriores pedem so a pagina
        # (section=messages, sem avatar); o mapa de hashes foi
        # p/ a pagina de membros (section=members).
        'section=members&members_limit=${CLUB_MEMBERS_PAGE}'
        '&members_offset=${shown}&${avatarHashesQuery()}',
        'resolveAvatarEntries(safeArray(data && data.users))',
        'resolveAvatarEntries(data && data.friend_details);',
        'data.avatar = resolveAvatarEntry(data);',
        'resolveAvatarEntries(safeArray(data.ranking))',
        'clearAvatarCopyCache();  // Beta 131',
        'forgetAvatarCopy(owner); updateAvatarUI(); '  # Ciclo 16: dono capturado
        "uiToast(localizeStaticPhrase('Foto removida.'), 'success');",
]:
    check(trecho in tpl, f'avatar_hashes cliente: {trecho[:52]}')
check(tpl.count('resolveAvatarEntries(data.members);') == 2,
      'membros do clube resolvidos nas 2 respostas (detalhe + pagina Ciclo 12)')
check(tpl.count('avatarHashesQuery()') == 7,
      'avatarHashesQuery: definicao + 6 chamadas (Ciclo 13: historico do modal sem avatar)')

# Helper sem localStorage e com tetos.
start = tpl.index('const avatarCopyCache = new Map();')
end = tpl.index('let resetConfirmStep', start)
helper = tpl[start:end]
check('localStorage' not in helper, 'copia de avatar so em memoria')
for trecho in ['AVATAR_CACHE_MAX_ENTRIES = 200',
               'AVATAR_CACHE_MAX_CHARS = 8000000',
               'AVATAR_HASHES_MAX_PAIRS = 150',
               'safeAvatarUrl(avatar)']:
    check(trecho in helper, f'teto/guarda: {trecho}')

# --- comportamento do cache em Node (payload -> render) --------------
harness = helper + r"""
const assert = require('assert');
// safeAvatarUrl real e definido depois no template (hoisting);
// aqui, equivalente minimo p/ o harness.
function safeAvatarUrl(v) {
    return (typeof v === 'string'
        && (/^data:image\/(png|jpe?g|webp);base64,[a-z0-9+/=\s]+$/i.test(v)
            || /^\/static\/[a-z0-9_\-\/\.]+$/i.test(v))) ? v : '';
}
const AV1 = 'data:image/jpeg;base64,AAAA';
const AV2 = 'data:image/jpeg;base64,BBBB';
const H1 = '0123456789abcdef', H2 = 'fedcba9876543210';
// 1a chamada: mapa vazio (opt-in), foto integral guarda copia.
assert.strictEqual(avatarHashesQuery(), 'avatar_hashes=');
let lista = [{username: 'bob', avatar: AV1, avatar_hash: H1,
              avatar_unchanged: false},
             {username: 'sem foto', avatar: '', avatar_hash: '',
              avatar_unchanged: false}];
resolveAvatarEntries(lista);
assert.strictEqual(lista[0].avatar, AV1);
assert.ok(decodeURIComponent(avatarHashesQuery())
    .includes('bob:' + H1), 'mapa leva bob:hash');
// 2a chamada: servidor omite, cliente reinjeta a copia.
lista = [{username: 'bob', avatar: '', avatar_hash: H1,
          avatar_unchanged: true}];
resolveAvatarEntries(lista);
assert.strictEqual(lista[0].avatar, AV1, 'omitida reinjetada');
// Foto trocada: integral nova substitui copia e hash.
lista = [{username: 'bob', avatar: AV2, avatar_hash: H2,
          avatar_unchanged: false}];
resolveAvatarEntries(lista);
assert.strictEqual(lista[0].avatar, AV2);
assert.ok(decodeURIComponent(avatarHashesQuery()).includes('bob:' + H2));
// Foto removida: hash vazio limpa, nunca ressuscita a velha.
lista = [{username: 'bob', avatar: '', avatar_hash: '',
          avatar_unchanged: false}];
resolveAvatarEntries(lista);
assert.strictEqual(lista[0].avatar, '');
assert.strictEqual(avatarHashesQuery(), 'avatar_hashes=');
// Hash lixo / inconsistente: limpa e nao quebra.
rememberAvatarCopy('ana', H1, AV1);
assert.strictEqual(resolveAvatarEntry({username: 'ana', avatar: '',
    avatar_hash: 'lixo', avatar_unchanged: false}), '');
assert.strictEqual(avatarCopyCache.has('ana'), false);
rememberAvatarCopy('ana', 'nao-e-hash', AV1);
assert.strictEqual(avatarCopyCache.has('ana'), false);
// Nome malicioso/legado com ':' ou ',': nao entra no mapa.
rememberAvatarCopy('a:b,c', H1, AV1);
assert.strictEqual(avatarCopyCache.has('a:b,c'), false);
// URL externa nao entra na copia (Beta 133).
rememberAvatarCopy('eve', H1, 'https://exemplo.invalid/x.png');
assert.strictEqual(avatarCopyCache.has('eve'), false);
// Sem opt-in (servidor antigo): avatar passa como antes.
assert.strictEqual(resolveAvatarEntry({username: 'bob', avatar: AV1}), AV1);
// Lista vazia/corrompida nao quebra.
assert.deepStrictEqual(resolveAvatarEntries([]), []);
assert.strictEqual(resolveAvatarEntries(null), null);
assert.strictEqual(resolveAvatarEntry(null), '');
// Unchanged sem copia (expulsa da memoria): vazio, sem foto velha.
assert.strictEqual(resolveAvatarEntry({username: 'ghost', avatar: '',
    avatar_hash: H1, avatar_unchanged: true}), '');
// Tetos: entradas e pares na URL.
for (let i = 0; i < 260; i++) {
    rememberAvatarCopy('user' + i, H1, AV1);
}
assert.ok(avatarCopyCache.size <= 200, 'teto de entradas');
const pares = decodeURIComponent(
    avatarHashesQuery().slice('avatar_hashes='.length)).split(',');
assert.ok(pares.length <= 150, 'teto de pares na URL');
assert.ok(avatarHashesQuery().length < 7000, 'URL curta');
clearAvatarCopyCache();
assert.strictEqual(avatarHashesQuery(), 'avatar_hashes=');
console.log('harness avatar ok');
"""
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(harness)
    path = f.name
try:
    proc = subprocess.run(['node', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0 and 'harness avatar ok' in proc.stdout,
          'harness Node do cache de avatar'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:400]))
finally:
    os.unlink(path)

# node --check no script inline inteiro.
scripts = re.findall(r'<script>(.*?)</script>', tpl, re.S)
big = max(scripts, key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(big)
    path = f.name
try:
    proc = subprocess.run(['node', '--check', path],
                          capture_output=True, text=True, timeout=60)
    check(proc.returncode == 0, 'node --check script inline'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

# --- 500#499: lote 11px -> 12px fora da partida ----------------------
for trecho in [
        "watchButton.className = 'min-h-[44px] shrink-0 rounded bg-sky-700 px-3 py-2 "
        "text-[12px] font-bold",
        "detail.className = 'mt-0.5 text-[12px] text-slate-400';",
        'rounded-lg bg-slate-700 px-3 text-[12px] font-semibold',
        '<p class="mt-1 text-[12px] text-slate-300">',
        '` <span class="text-[12px] text-slate-400">'
        "(${escapeHtml(localizeStaticPhrase('editada'))})</span>`",
        '<span class="block truncate text-[12px] ',
        '<span class="shrink-0 text-[12px] font-bold ',
        '<span class="block text-[12px] py-1 px-2 rounded bg-slate-800',
]:
    check(trecho in tpl, f'12px: {trecho[:52]}')
# Os 9 botoes de membro do clube (flex-wrap, min-h-44).
check(tpl.count('min-h-[44px] bg-blue-700 px-2.5 py-1 rounded '
                'text-[12px]') == 0  # Beta 298: Desafiar saiu do clube (so amigo)
      and tpl.count('min-h-[44px] bg-slate-700 px-2.5 py-1 rounded '
                    'text-[12px]') == 5
      and tpl.count('min-h-[44px] bg-red-800 px-2.5 py-1 rounded '
                    'text-[12px]') == 1
      and tpl.count('min-h-[44px] bg-red-900 px-2.5 py-1 rounded '
                    'text-[12px]') == 1
      and tpl.count('min-h-[44px] bg-amber-700 px-2.5 py-1 rounded '
                    'text-[12px]') == 1,
      'botoes de membro do clube em 12px')
# Antes 55, depois 38: lote de 17 sem criar 11px novo. Os da partida
# (premove-status, cabecalho da tabela) seguem 11px neste lote.
check(tpl.count('text-[11px]') == 0,  # Beta 161: zerado
      f"text-[11px] restantes = 0 (Beta 161) ({tpl.count('text-[11px]')})")
check('id="premove-status"' in tpl and 'text-[11px]' not in tpl,
      'premove (partida) subiu p/ 12px na Beta 161')

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
