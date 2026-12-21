"""Beta 160 (frontend, 500#499): textos pequenos fora da partida.

36 ocorrencias de text-[11px] viram text-xs (12px): clube (guerra,
utilidades, gestao, convites, desafios) e resultado de rating pos-jogo.
Restam 2 intencionais dentro da tela de partida (status de premove e
cabecalho da notacao), para nao poluir a partida. Botoes convertidos
ganham alvo de toque de 44px; texto longo do usuario quebra/trunca sem
estourar 320px. Sem texto novo, sem polling novo.

python tests/test_beta162_frontend.py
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
check(tpl.count('        body.beta-focus #connection-toast { bottom: '
                'calc(150px + env(safe-area-inset-bottom, 0px)); }') == 1,
      'toast de conexao em modo foco intacto (1x)')
ids = re.findall(r'\bid="([^"]+)"', tpl)
dups = [k for k, v in collections.Counter(ids).items() if v > 1]
check(not dups, f'IDs sem duplicar ({len(ids)} ids, dup={dups[:5]})')

# Beta 161: os 2 ultimos de 11px da partida subiram p/ 12px (499 fechado).
check(tpl.count('text-[11px]') == 0,
      f"text-[11px] zerado ({tpl.count('text-[11px]')})")

# Convertidos representativos de cada bloco (clube/pos-jogo).
for trecho in (
        '<div class="text-xs font-bold text-slate-400 break-words">'
        '${escapeHtml(label)}</div>',
        '<span class="beta-empty beta-empty--inline">'
        '<img src="/static/empty/empty_tabuleiro.svg?v=beta346"',  # Ciclo 6 vazio ilustrado
        '<span class="text-slate-400 text-xs">${escapeHtml(ct(\'noWar\'))}</span>',
        '<div class="flex flex-wrap gap-1.5 text-xs">',
        '<span class="text-xs font-bold text-amber-300">'
        '${escapeHtml(ct(\'invites\'))}</span>',
        '<label class="text-xs text-slate-400 flex flex-col gap-1 min-w-0">'):
    check(trecho in tpl, f'12px: {trecho[:52]}')

# Botoes convertidos com alvo de 44px (declarar guerra, acoes do clube,
# nova enquete/evento/torneio, girar convite, convidar).
for rotulo in ("ct('declare')", "ct('donate')", "ct('checkin')",
               "ct('claimGoal')", "ct('newPoll')", "ct('newEvent')",
               "ct('newTournament')", "ct('rotate')", "ct('inviteUser')"):
    idx = tpl.index(rotulo)
    classe = tpl[tpl.rindex('class="', 0, idx):idx]
    check('min-h-[44px]' in classe, f'botao 44px: {rotulo}')

# Texto longo nao estoura: quebra nas linhas rotulo/valor e nos blocos
# de mensagem do usuario; nome banido trunca; campo de gestao com teto.
for trecho in (
        'class="min-h-[44px] min-w-0 break-words text-left font-semibold '
        'text-slate-200 hover:text-amber-300">${escapeHtml(r[0])}</button>',
        '<span class="min-w-0 break-words text-right">',
        '<p class="text-xs break-words text-slate-300">'
        '<b>${escapeHtml(ct(\'pinned\'))}:</b>',
        'min-w-0 truncate text-left font-semibold hover:text-amber-300">${escapeHtml(b.display_name || b.username)}</button>',
        'text-slate-100 w-full min-w-0"></label>',
        'max-w-full break-words">${escapeHtml(ct(\'level\'))}'):
    check(trecho in tpl, f'guarda de largura: {trecho[:52]}')

# Seguranca intacta: nenhum escapeHtml/innerHTML a mais ou a menos
# (contagens da Beta 159), sem texto novo para traduzir.
check(tpl.count('escapeHtml(') == 351, 'escapeHtml intacto (351, Beta 346: +10 botoes/termos/clube; antes 341, Beta 345: +16 redesign Missoes/Titulos/Vitrine, tudo escapado; antes 325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados sem escape duplicado, tudo escapado)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346: +4 loading/menu; antes 101, Beta 345: +2 redesign (abas com icone, coletar tudo heroi); antes 99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')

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

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
