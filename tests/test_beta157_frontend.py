"""Beta 157 (frente frontend): 500#499 texto pequeno, lote fora da partida.

18 textos estaticos de 11px sobem para 12px (text-xs), todos fora da
tela de partida e em bloco que quebra linha sem estourar o painel:
rodapes da tela de entrada (versao e privacidade/termos), faixa de
Elo do matchmaking (text-right, valor curto pode quebrar sem empurrar
o rotulo), tier do bot, nota do rating ranqueado, estado vazio de
desafios do clube, replay (subtitulo com truncate no pai min-w-0,
lances em flex-wrap com rolagem e PGN em textarea com rolagem
propria) e notas de perfil/configuracoes/suporte/conta (bandeira,
custo do nome, opt-outs, suporte, aparelhos conectados, avisos de
reiniciar/excluir conta e rodapé legal). Restam 55 text-[11px]
(73 antes), a maioria gerada por JS em clubes/botoes densos, para
lotes futuros com auditoria visual; item 499 segue parcial.

Sem texto novo visivel (sem i18n novo), sem emoji, sem polling;
valores seguem via innerText/textContent (sem HTML novo).

python tests/test_beta157_frontend.py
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

# --- 18 textos de 11px -> 12px fora da partida -------------------------
esperados = [
    '<p class="text-center text-xs text-slate-400">'
    '<a href="/privacidade"',
    '<span id="lbl-matchmake-range" class="text-right text-xs '
    'font-mono text-amber-300">',
    '<p id="ranked-rating-note" class="hidden text-xs text-slate-400">',
    # Ciclo 6: vazio ilustrado .beta-empty (font-size .8rem = 12,8px)
    '<span class="beta-empty beta-empty--inline">'
    '<img src="/static/empty/empty_tabuleiro.svg?v=beta346" alt="" '
    'loading="lazy"><span>Nenhum desafio aberto no momento.</span></span>',
    '<p id="replay-subtitle" class="truncate text-xs text-slate-400">',
    '<div id="replay-moves" class="flex max-h-28 flex-wrap gap-1 '
    'overflow-y-auto text-xs">',
    'class="w-full resize-none rounded-lg border border-slate-700 '
    'bg-slate-950 p-2 font-mono text-xs text-slate-300"',
    '<p id="profile-country-note" class="mt-1 text-xs text-slate-400">',
    '<p id="profile-name-cost-note" class="text-xs text-slate-400">',
    '<p class="mt-1 text-xs text-slate-400">'
    'Ligado: ninguém pode te desafiar',
    '<p class="mt-1 text-xs text-slate-400">'
    'Ligado: você aparece offline',
    '<p class="text-xs text-slate-300">Dúvidas, sugestões',
    '<p class="text-xs text-slate-400">'
    'Veja onde sua conta está conectada',
    '<p id="reset-warning" class="mt-1 text-xs text-red-200">',
    '<p class="mt-1 text-xs text-red-200">Apaga a conta',
    '<p class="mt-2 text-xs text-slate-400">'
    '<a href="/privacidade"',
]
for trecho in esperados:
    check(tpl.count(trecho) == 1, f'12px aplicado: {trecho[:52]}')
check('Beta 157 (500#499)' in tpl, 'comentario PT da Beta 157 no HTML')
# Antes 73, depois 55: lote de 18 sem criar 11px novo.
check(tpl.count('text-[11px]') == 0,  # Beta 161: zerado
      f"text-[11px] restantes = 0 (Beta 161) ({tpl.count('text-[11px]')})")
check(tpl.count('text-[10px]') == 0,
      f"text-[10px] segue zerado ({tpl.count('text-[10px]')})")

# Valores continuam texto puro (sem injecao via classe nova).
check("document.getElementById('replay-subtitle').textContent" in tpl
      and "document.getElementById('lbl-matchmake-range').innerText"
      in tpl
      and "document.getElementById('ranked-rating-note').innerText"
      in tpl,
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

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
