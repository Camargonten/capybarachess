"""Beta 155 (frente frontend): 500#499 texto pequeno, continuacao.

Dos 17 text-[10px] restantes apos a Beta 154, 11 metadados fora da
partida sobem para 12px (text-xs): online/offline da busca, selo
"Este aparelho" das sessoes, estilo no ranking de bots, nota de
ganho da missao, "Equipado" da loja, remetente da DM, "Seu desafio"
do clube, status + metadados + chips de membros da guerra e chips
de conquistas do clube. Todos em linha flex-wrap/flex-col/bloco sem
altura fixa; onde o vizinho trunca, shrink-0/min-w-0 evitam estouro.

Mantidos em 10px (6), com motivo: contador do sino (badge absoluto
min-w-4 sobre o icone), replay-eval topo/base (rotulo compacto da
barra de avaliacao do replay), selos C dos dois jogadores e badge
do modo (selos compactos da tela da partida, sem espaco sobrando).
Auditoria visual final segue com o teste do Gabriel no aparelho.

Sem texto novo visivel (sem i18n novo), sem emoji, sem polling;
escapes (escapeHtml/localizeStaticPhrase) intactos.

python tests/test_beta155_frontend.py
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
# Guia Camargo (Beta 152) no #guide-tour; tela morta removida Ciclo 4.
check('id="guide-tour"' in tpl and 'class="camargo-guide-svg"' in tpl
      and 'id="tutorial-screen"' not in tpl
      and 'tutorial-camargo' not in tpl,
      'guia Camargo do tutorial presente')

# --- 11 metadados 10px -> 12px -----------------------------------------
esperados = [
    '<span class="text-xs shrink-0 ${user.online',
    "badge.className = 'mt-0.5 inline-block rounded bg-emerald-900 "
    "px-1.5 py-0.5 text-xs font-bold text-emerald-200';",
    '<span class="text-xs text-slate-400 truncate">'
    '${escapeHtml(entry.style)}</span>',
    '<span class="mt-0.5 block text-xs text-slate-400">',
    '<strong class="text-xs text-slate-100 truncate min-w-0">',
    '<span class="text-xs px-1.5 py-0.5 rounded bg-emerald-900 '
    'text-emerald-300 font-bold shrink-0">',
    "name.className = 'text-xs text-slate-400';",
    "'<span class=\"text-slate-400 text-xs shrink-0\">' + "
    "escapeHtml(localizeStaticPhrase('Seu desafio'))",
    '<span class="text-xs text-slate-400 shrink-0">'
    '${escapeHtml(war.status)}',
    'html += `<span class="text-xs text-slate-400">'
    '${escapeHtml(String(war.ends_at)',
    'class="min-h-[44px] text-xs px-1.5 py-0.5 rounded bg-slate-800 '
    'text-slate-200 hover:text-amber-300">${escapeHtml(m.display_name || m.username)}',
    '`<span class="text-xs px-1.5 py-0.5 rounded ${a.unlocked',
]
for trecho in esperados:
    check(tpl.count(trecho) == 1, f'12px aplicado: {trecho[:52]}')
check('Beta 155 (500#499)' in tpl, 'comentario PT da Beta 155 no JS')

# --- 6 restantes subiram p/ 12px na Beta 156 (500#499) -------------
mantidos = [
    'id="notifications-count" class="hidden absolute -right-1 -top-1 '
    'min-w-5 max-w-12 truncate rounded-full bg-red-600 px-1 '
    'text-center text-xs',
    'id="replay-eval-top" class="max-w-full truncate text-xs',
    'id="replay-eval-bottom" class="max-w-full truncate text-xs',
    'id="match-opp-seal" class="shrink-0 max-w-10 truncate text-xs',
    'id="match-player-seal" class="shrink-0 max-w-10 truncate text-xs',
    'id="game-mode-badge" class="min-w-0 text-right text-xs',
]
for trecho in mantidos:
    check(tpl.count(trecho) == 1, f'12px Beta 156: {trecho[:52]}')
check(tpl.count('text-[10px]') == 0,
      f"text-[10px] restantes = 0 (Beta 156 zerou) "
      f"({tpl.count('text-[10px]')})")

# Sem emoji nos trechos alterados.
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]',
                    ' '.join(esperados + mantidos)),
      'sem emoji nos trechos alterados')

# IDs: nenhum duplicado no HTML inteiro (trecho tocado nao cria id).
ids = re.findall(r'id="([^"]+)"', tpl)
dup = sorted({i for i in ids if ids.count(i) > 1})
check(not dup, f'IDs duplicados no HTML = 0 ({len(ids)} ids)'
      + ('' if not dup else ' :: ' + ', '.join(dup)))

# node --check do script inline principal (template literals tocados).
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

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
