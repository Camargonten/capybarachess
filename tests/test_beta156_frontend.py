"""Beta 156 (frente frontend): 500#499 texto pequeno, continuacao.

Os ultimos 6 text-[10px] sobem para 12px (text-xs), cada um com
guarda de layout para nao estourar nem poluir a tela da partida:
contador do sino (badge absoluto, min-w-5, sem deslocar layout),
replay-eval topo/base (coluna da barrinha w-6 -> w-7 para caber
rotulo "12.3"/"M12" em 12px; tabuleiro flex-1 encolhe 4px),
selos C dos dois jogadores (max. 2 letras nos bots oficiais,
shrink-0 e o nome ao lado ja trunca) e badge do modo (min-w-0 +
text-right: texto longo de espectador quebra linha no painel em
vez de estourar). Com isso text-[10px] zera no template; restam
textos de 11px e a auditoria visual final no aparelho, por isso
o item 499 segue parcial.

Sem texto novo visivel (sem i18n novo), sem emoji, sem polling;
valores seguem via innerText/textContent (sem HTML novo).

python tests/test_beta156_frontend.py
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

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')
# Guia Camargo (Beta 152) no #guide-tour; tela morta do tutorial
# removida no Ciclo 4 (sem #tutorial-screen/.tutorial-camargo).
check('id="guide-tour"' in tpl and 'class="camargo-guide-svg"' in tpl
      and 'id="tutorial-screen"' not in tpl
      and 'tutorial-camargo' not in tpl,
      'guia Camargo do tutorial presente')

# --- 6 ultimos 10px -> 12px, com guardas -------------------------------
esperados = [
    # sino: absoluto (nao desloca layout), min-w-5 p/ 2 digitos
    'id="notifications-count" class="hidden absolute -right-1 -top-1 '
    'min-w-5 max-w-12 truncate rounded-full bg-red-600 px-1 '
    'text-center text-xs '
    'leading-4 font-bold text-white"',
    # replay: coluna 28px + rotulos sem quebra
    'id="replay-eval-wrap" class="hidden w-7 shrink-0 flex-col '
    'items-center gap-1"',
    'id="replay-eval-top" class="max-w-full truncate text-xs '
    'leading-none font-bold text-slate-300"',
    'id="replay-eval-bottom" class="max-w-full truncate text-xs '
    'leading-none font-bold text-slate-100"',
    # selos: shrink-0, nome vizinho trunca
    'id="match-opp-seal" class="shrink-0 max-w-10 truncate text-xs '
    'leading-tight '
    'px-1.5 rounded bg-red-600 font-bold text-white hidden"',  # Ciclo 4: contraste
    'id="match-player-seal" class="shrink-0 max-w-10 truncate text-xs '
    'leading-tight '
    'px-1.5 rounded bg-red-600 font-bold text-white hidden"',  # Ciclo 4: contraste
    # badge do modo: quebra linha a direita, nao estoura o painel
    'id="game-mode-badge" class="min-w-0 text-right text-xs '
    'leading-tight font-bold px-2 py-0.5 rounded bg-slate-800 '
    'text-amber-300 border border-slate-700"',
]
for trecho in esperados:
    check(tpl.count(trecho) == 1, f'12px aplicado: {trecho[:52]}')
check('Beta 156 (500#499)' in tpl, 'comentario PT da Beta 156 no HTML')
check(tpl.count('text-[10px]') == 0,
      f"text-[10px] restantes = 0 ({tpl.count('text-[10px]')})")
# Item segue parcial: ainda ha textos de 11px p/ auditoria visual.
check(tpl.count('text-[11px]') == 0,  # Beta 161: zerado
      f"text-[11px] restantes p/ auditoria ({tpl.count('text-[11px]')})")

# Valores continuam texto puro (sem injecao via classe nova).
check("document.getElementById('replay-eval-top').textContent" in tpl
      and "oppSealEl.innerText = state.bot_seal" in tpl
      and "document.getElementById('game-mode-badge').innerText" in tpl
      and 'count.innerText = notifications' in tpl,
      'valores via innerText/textContent intactos')

# Sem emoji nos trechos alterados.
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]',
                    ' '.join(esperados)),
      'sem emoji nos trechos alterados')

# IDs: nenhum duplicado no HTML inteiro (trecho tocado nao cria id).
ids = re.findall(r'id="([^"]+)"', tpl)
dup = sorted({i for i in ids if ids.count(i) > 1})
check(not dup, f'IDs duplicados no HTML = 0 ({len(ids)} ids)'
      + ('' if not dup else ' :: ' + ', '.join(dup)))

# node --check do script inline principal.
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
          + ('' if proc.returncode == 0
             else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)


# --- Beta 156 (300#149): cliente adota avatar_hash no /auth/me -------
for trecho in [
        'let profileAvatarHash = \'\';',
        'function authMeUrl()',
        'function applyAuthAvatar(data)',
        'if (data.avatar_unchanged) return;',
        "fetch(authMeUrl(), { cache: 'no-store' })",
        'applyAuthAvatar(data);',
        'applyAuthAvatar(d);',
        "profileAvatar = ''; profileAvatarHash = '';",
]:
    check(trecho in tpl, f'avatar_hash cliente: {trecho[:48]}')
check(tpl.count("fetch('/auth/me'") == 1,
      'so restaurar sessao busca /auth/me sem hash (sem copia local)')
# Ciclo 5: claimAdminGift tambem confirma saldo via authMeUrl()
# (antes fetch('/auth/me') sem hash baixava o avatar inteiro).
check(tpl.count('authMeUrl()') == 4,
      'authMeUrl definido e usado nos 3 /auth/me repetidos')

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
