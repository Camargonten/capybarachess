"""Beta 154 (frente frontend): 500#499 texto pequeno + 300#292/#297
CSS duplicado identico.

1. Metadados de lista fora da partida em 10px -> 12px (text-xs):
   historico do perfil (1), ranking (selos Voce/selo, id+online,
   Elo FIDE = 4), lista de clubes (Senha, descricao, lider = 3),
   remetente do chat do clube (1) e membros do clube (cargo, titulo,
   V/E/D = 3). Linhas flex/block sem altura fixa; selos ganham
   shrink-0 para nao espremer ao lado do nome truncado. Restam 17
   text-[10px] (partida/replay/loja/badges apertados: auditoria
   visual segue). Sem texto novo visivel (sem i18n novo), sem emoji,
   sem polling; escapes (escapeHtml/localizeStaticPhrase) intactos.
2. capybara-beta.css: redeclaracoes identicas a regra base fora —
   .bot-card-name/.bot-card-rating nas medias max-767/max-380,
   .bot-grid repeat(4) avulsa e em 768-1023, .study-themes
   repeat(2) avulsa. A cascata final e a mesma em toda largura
   (provado abaixo calculando o vencedor por largura).

python tests/test_beta154_frontend.py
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
css = read('static', 'capybara-beta.css')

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

# --- 1. Metadados 10px -> 12px ------------------------------------------
esperados = [
    '<span class="text-xs text-slate-400">'
    '${escapeHtml(details || gameRecord.status)}</span>',
    'bg-amber-600/60 text-amber-200 font-bold shrink-0">'
    "${escapeHtml(localizeStaticPhrase('Você'))}",
    'bg-red-600 font-bold text-white shrink-0">${escapeHtml(player.seal)}',  # Ciclo 4: contraste
    '<span class="text-xs text-slate-400">'
    '${escapeHtml(player.formatted_id)}',
    '<span class="block text-xs text-slate-400">Elo FIDE</span>',
    "bg-slate-800 text-slate-400 shrink-0\">' + "
    "escapeHtml(localizeStaticPhrase('Senha'))",
    '<span class="text-xs text-slate-400 truncate">'
    '${escapeHtml(c.description',
    'class="min-h-[44px] min-w-0 truncate text-left text-slate-200 '
    'hover:text-amber-300">${escapeHtml(translateFeaturePhrase(',
    'class="min-h-[44px] text-xs text-slate-300 font-bold '
    'hover:text-amber-300">${escapeHtml(m.sender_display_name || m.sender)}: </button>',
    'bg-amber-600 text-white font-bold shrink-0">'
    '${escapeHtml(clubRoleLabel(m.role))}',
    'bg-slate-700 text-slate-200 shrink-0">'
    '${escapeHtml(m.title)}',
    '<span class="text-xs text-slate-400">'
    '${Math.floor(safeNum(st.wins))}',
]
for trecho in esperados:
    # Beta 297: o selo "Voce" tambem aparece na busca de amigos.
    esperado = 2 if "localizeStaticPhrase('Você')" in trecho else 1
    check(tpl.count(trecho) == esperado, f'12px aplicado: {trecho[:52]}')
check(tpl.count('text-[10px]') == 0,
      f"text-[10px] restantes = 0 (Beta 156 zerou) "
      f"({tpl.count('text-[10px]')})")
check('Beta 154 (500#499)' in tpl, 'comentario PT da Beta 154 no JS')

# --- 2. CSS duplicado identico fora; cascata final igual ----------------
check('.bot-card-name { font-size: 11px; }' not in css
      and '.bot-card-rating { font-size: 10px; }' not in css,
      'redeclaracoes bot-card nas medias fora')
check('.bot-grid { grid-template-columns: repeat(4' not in css,
      'redeclaracoes .bot-grid repeat(4) fora (base ja e 4)')
check('.study-themes { grid-template-columns: repeat(2' not in css,
      'redeclaracao .study-themes repeat(2) avulsa fora')
check('Beta 154 (300#292/#297)' in css, 'comentario PT da Beta 154 no CSS')


def vencedor(seletor, prop, largura):
    """Ultima declaracao vencedora (mesma especificidade = ordem),
    respeitando @media min/max-width simples do arquivo."""
    texto = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    valor = None
    pilha = []  # condicoes @media ativas (min, max)
    i = 0
    for m in re.finditer(r'([^{}]+)\{|\}', texto):
        cab = (m.group(1) or '').strip()
        if m.group(0) == '}':
            if pilha:
                pilha.pop()
            continue
        if cab.startswith('@media'):
            mn = re.search(r'min-width:\s*(\d+)px', cab)
            mx = re.search(r'max-width:\s*(\d+)px', cab)
            pilha.append((int(mn.group(1)) if mn else 0,
                          int(mx.group(1)) if mx else 10 ** 9))
            continue
        if cab.startswith('@'):
            pilha.append((1, 0))  # @keyframes etc: nunca casa
            continue
        fim = texto.find('}', m.end())
        corpo = texto[m.end():fim]
        # bloco de declaracoes: consome o '}' no proximo passo via pilha
        pilha.append((0, 10 ** 9))
        if seletor not in [s.strip() for s in cab.split(',')]:
            continue
        if not all(a <= largura <= b for a, b in pilha[:-1]):
            continue
        for decl in corpo.split(';'):
            if ':' in decl:
                p, v = [x.strip() for x in decl.split(':', 1)]
                if p == prop:
                    valor = v
    return valor


for largura in (320, 380, 767, 768, 1023, 1024, 1280):
    check(vencedor('.bot-card-name', 'font-size', largura) == '12px'
          and vencedor('.bot-card-rating', 'font-size', largura) == '12px',
          f'bot-card fonte 12px em {largura}px (Beta 161)')
    esperado_grid = 'repeat(6, minmax(0, 1fr))' if largura >= 1024 \
        else 'repeat(4, minmax(0, 1fr))'
    check(vencedor('.bot-grid', 'grid-template-columns', largura)
          == esperado_grid,
          f'.bot-grid colunas iguais em {largura}px')
    esperado_temas = ('repeat(5, minmax(0, 1fr))' if largura >= 1024 else
                      'repeat(3, minmax(0, 1fr))' if largura >= 768 else
                      'repeat(2, minmax(0, 1fr))')
    check(vencedor('.study-themes', 'grid-template-columns', largura)
          == esperado_temas,
          f'.study-themes colunas iguais em {largura}px')

# Sem emoji nos trechos alterados.
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]',
                    ' '.join(esperados)),
      'sem emoji nos trechos alterados')

# IDs: nenhum duplicado no HTML inteiro.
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
