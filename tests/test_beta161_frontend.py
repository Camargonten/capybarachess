"""Beta 161 (frontend, 500#499): fechamento da auditoria de a11y.

Piso de fonte de 12px em TODO o texto: os 2 ultimos text-[11px] da
partida (premove e cabecalho da notacao) e os tamanhos pequenos que
moravam no CSS (barra inferior .62/.68/.72rem, cards de bot 10/11px,
controles da partida, material, conquistas, selo do menu, cadeado da
skin e mostrar-senha em tela estreita). Botoes de padding pequeno
fora da partida ganham alvo de 44px; campo do dialogo generico ganha
nome acessivel da propria mensagem. Sem texto novo, sem polling novo.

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
css = read('static', 'capybara-beta.css')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')
check(tpl.count('        body.beta-focus #connection-toast { bottom: '
                'calc(150px + env(safe-area-inset-bottom, 0px)); }') == 1,
      'toast de conexao em modo foco intacto (1x)')
ids = re.findall(r'\bid="([^"]+)"', tpl)
dups = [k for k, v in collections.Counter(ids).items() if v > 1]
check(not dups, f'IDs sem duplicar ({len(ids)} ids, dup={dups[:5]})')

# Piso de 12px: nenhum text-[<12px] e nenhum font-size absoluto < 12px
# no template nem no CSS externo. Excecoes provadas: font-size:0 do
# #menu-settings (icone com aria-label, sobrescrito p/ .82rem no CSS
# externo) e .clock-ms em em (0.6em do relogio de 1.25rem = 12px).
check(not re.findall(r'text-\[(?:[0-9]|1[01])px\]', tpl),
      'nenhum text-[<12px] no template')
pequenos = []
for nome, fonte in (('template', tpl), ('css', css)):
    for valor, unidade in re.findall(
            r'font-size:\s*([0-9]*\.?[0-9]+)(px|rem)\b', fonte):
        px = float(valor) * (16 if unidade == 'rem' else 1)
        if 0 < px < 12:
            pequenos.append(f'{nome}:{valor}{unidade}')
check(not pequenos, f'nenhum font-size absoluto <12px ({pequenos})')
check('#menu-settings { font-size: .82rem !important;' in css,
      'menu-settings font-size:0 sobrescrito p/ .82rem')
check('.clock-display .clock-ms { font-size: 0.6em;' in tpl
      and 'font-size: 1.25rem;' in tpl,
      'clock-ms 0.6em de 1.25rem = 12px')

# Os 2 da partida em 12px com guarda de largura (320px/texto longo).
for trecho in (
        '<p id="premove-status" class="hidden min-w-0 break-words '
        'text-center text-xs text-slate-400" role="status" '
        'aria-live="polite">',
        'class="hidden min-h-[44px] shrink-0 rounded-lg border px-3 '
        'btn btn-secondary">Cancelar</button>',  # Beta 346: sistema .btn 15px
        'grid grid-cols-12 text-slate-400 font-bold border-b '
        'border-slate-800 pb-1 mb-1 text-xs">',
        '<span class="col-span-5 min-w-0 truncate">Brancas</span>',
        '<span class="col-span-5 min-w-0 truncate">Pretas</span>'):
    check(trecho in tpl, f'partida 12px: {trecho[:52]}')

# CSS externo: barra inferior quebra rotulo longo sem estourar 320px
# (6 colunas de ~47px; 2 linhas cabem no min-height de 56px).
for trecho in (
        # Beta 180: font-weight: 700 foi para a regra comum com a
        # grade Mais; o resto da barra inferior segue pinado aqui.
        'font-size: .75rem; background: transparent; '
        'min-width: 0; overflow-wrap: anywhere; line-height: 1.05;',
        '#beta-bottom-nav button { font-size: .75rem; padding: 2px; }',
        '#beta-bottom-nav button { font-size: .75rem; }',
        '.bot-card-name, .bot-card-rating { font-size: 12px;',
        '.bot-card-rating, .study-theme-card small, .study-gambit-card small { color: #fcd34d; font-weight: 700; }',  # Beta 186: fundida com os small de Estudos/gambitos (300#292)
        '#in-game-controls button { min-height: 44px; '
        'font-size: .75rem;',
        '.captured-adv { margin-left: 6px; font-size: .78rem;',  # Beta 348: material virou faixa na barra
        '#menu-achievements { font-size: .75rem;',
        '#auth-screen #password-visibility-toggle { font-size: 12px;'):
    check(trecho in css, f'css 12px: {trecho[:52]}')
for trecho in ('.menu-badge { position: absolute;',
               'background: #dc2626; color: #fff; font-size: 12px;',
               '.skin-lock { font-size: 12px;'):
    check(trecho in tpl, f'selo 12px: {trecho[:52]}')

# Alvo de toque: nenhum botao de padding pequeno sem min-h de 44px.
botoes = re.findall(r'<button\b[^>]*>', tpl)
sem_alvo = [b for b in botoes
            if re.search(r'\bp[xy]?-(0|0\.5|1|1\.5)\b', b)
            and 'min-h' not in b]
check(not sem_alvo,
      f'botoes pequenos todos com alvo 44px ({len(sem_alvo)} sem)')

# Inputs: senha sempre com autocomplete; campo visivel sem label so
# os ocultos (backing store de UI propria) e o dialogo generico, que
# agora aponta p/ a propria mensagem.
senhas = [i for i in re.findall(r'<input\b[^>]*>', tpl)
          if 'type="password"' in i]
check(len(senhas) == 6  # Ciclo 4 (b): +2 da recuperacao (Ciclo 2)
      and all('autocomplete="' in i and 'aria-label="' in i
              for i in senhas),
      f'senhas com autocomplete+aria-label ({len(senhas)})')
check(tpl.count('aria-labelledby="ui-dialog-message"') == 3,
      'dialogo generico: card+input+textarea nomeados pela mensagem')
fors = set(re.findall(r'<label[^>]*\bfor="([^"]+)"', tpl))
sem_label = []
for m in re.finditer(r'<(input|select|textarea)\b[^>]*\bid="([^"]+)"[^>]*>',
                     tpl):
    tag = m.group(0)
    if m.group(2) in fors or 'aria-label' in tag \
            or 'aria-labelledby' in tag or 'hidden' in tag:
        continue
    antes = tpl[max(0, m.start() - 400):m.start()]
    if antes.rfind('<label') <= antes.rfind('</label>'):
        sem_label.append(m.group(2))
check(not sem_label, f'inputs visiveis todos com label ({sem_label})')

# Contraste do texto pequeno mais apagado (slate-400) nos fundos
# escuros do app: WCAG AA p/ texto normal pede >= 4.5:1.
def luminancia(hexa):
    canais = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    canais = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
              for c in canais]
    return 0.2126 * canais[0] + 0.7152 * canais[1] + 0.0722 * canais[2]


def contraste(a, b):
    maior, menor = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (maior + 0.05) / (menor + 0.05)


for fundo in ('020617', '0f172a', '1e293b'):  # slate-950/900/800
    razao = contraste('94a3b8', fundo)
    check(razao >= 4.5, f'slate-400 sobre #{fundo}: {razao:.2f}:1')
check('text-slate-500' not in tpl and 'text-slate-600' not in tpl,
      'sem texto slate-500/600 (contraste insuficiente)')

# Frentes ja fechadas do item seguem de pe: toasts live, anuncio de
# lance/relogio e reduced-motion.
check('id="connection-toast" class="hidden" role="status" '
      'aria-live="polite" aria-atomic="true"' in tpl,
      'toast de conexao aria-live')
check('id="move-announcer" class="sr-only" aria-live="polite"' in tpl,
      'anunciador de lances aria-live')
check(tpl.count('prefers-reduced-motion') == 8  # Ciclo 4: bloco do tutorial fora
      and css.count('prefers-reduced-motion') == 11,  # animate-fade-in Beta 346: +1 spinner botoes;
      'reduced-motion no template e no CSS')

# Seguranca intacta: nenhum escapeHtml/innerHTML a mais ou a menos
# (contagens da Beta 160), sem texto novo para traduzir.
check(tpl.count('escapeHtml(') == 351, 'escapeHtml intacto (351, Beta 346 re-travado; antes 341/325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados sem escape duplicado, tudo escapado)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346 re-travado; antes 101/99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')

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
