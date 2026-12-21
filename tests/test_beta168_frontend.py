"""Beta 168 (frente frontend): 300#292/#297 + 300#300.

Lote de CSS morto/duplicado provado e removido, cascata identica:

1. 10 variaveis CSS sem nenhum var() em lugar nenhum (folhas,
   style= e JS; JS nem usa setProperty/getPropertyValue):
   --ink/--paper/--forest/--coral do :root inline e
   --beta-ink/-panel/-green/-cream/-surface/-surface-2 do
   capybara-beta.css. Ficam as usadas (--gold, --beta-gold,
   --beta-nav-height, --beta-border, --beta-muted, --z-*).
2. width/height 30% do grupo legal-move/legal-capture::after
   inline: para o capture eram anulados pelo 82% da regra
   seguinte na MESMA folha (sem argumento de fallback); agora
   so o legal-move declara 30% e o capture segue com 82%.
3. As duas regras adjacentes incondicionais de #bots-area no
   beta.css viraram uma so, na mesma posicao da cascata.

Prova de cascata identica: mapa vencedor por (contexto, seletor,
propriedade) nas 4 fontes na ordem de carga (inline1, custom,
inline2, beta) antes/depois difere SO nas 10 variaveis mortas;
aqui os vencedores dos seletores tocados ficam pinnados e a
auditoria estrutural (300#300) trava a regressao:
- toda variavel definida e usada e toda usada e definida;
- zero declaracoes anuladas dentro de cada fonte (criterio
  agrupado das Betas 164/165), exceto a pinada da Beta 161;
- zero declaracoes do custom.css anuladas por fonte posterior
  de mesmo seletor (300#297: ele carrega antes, mas nada dele
  e anulado hoje);
- nenhuma regra adjacente repete seletor+contexto;
- classes dos <style> inline sem uso literal so as dinamicas
  provadas (frame-/effect- por template, casas do chessboardjs).

Sem texto novo visivel, sem emoji, sem JS alterado nesta frente.
A regra do toast de conexao em modo foco segue byte a byte.

python tests/test_beta168_frontend.py
"""
import glob
import os
import re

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
custom = read('static', 'capybara-custom.css')
inlines = re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S)
# Ordem de carga real no <head>: inline1, custom, (Tailwind/
# chessboardjs externos), inline2, beta.css por ultimo.
fontes = [('inline1', inlines[0]), ('custom', custom),
          ('inline2', inlines[1]), ('beta', css)]
sem_comentarios = {nome: re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
                   for nome, texto in fontes}
fontes_js = tpl + ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

SHORTHAND = {
    'padding': ('padding-top', 'padding-right', 'padding-bottom',
                'padding-left', 'padding-inline', 'padding-block'),
    'margin': ('margin-top', 'margin-right', 'margin-bottom',
               'margin-left', 'margin-inline', 'margin-block'),
    'overflow': ('overflow-x', 'overflow-y'),
    'background': ('background-color', 'background-image'),
    'inset': ('top', 'right', 'bottom', 'left'),
    'gap': ('row-gap', 'column-gap'),
    'flex': ('flex-grow', 'flex-shrink', 'flex-basis'),
}


def parse(css_text):
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.S)
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(re.sub(r'\s+', ' ', buf.strip()))
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if body and not pre.startswith('@'):
                rules.append((tuple(stack), pre, body))
        else:
            buf += ch
    return rules


def split_sel(sel):
    parts, depth, cur = [], 0, ''
    for ch in sel:
        if ch in '([':
            depth += 1
        if ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def decls(body):
    out = []
    for d in body.split(';'):
        if ':' in d:
            p, v = d.split(':', 1)
            out.append((p.strip(), re.sub(r'\s+', ' ', v.strip())))
    return out


def flat(nome_textos):
    """(indice global, fonte, ctx, seletor, prop, valor)."""
    out = []
    for nome, texto in nome_textos:
        for ctx, sel, body in parse(texto):
            for s in split_sel(sel):
                for prop, val in decls(body):
                    out.append((len(out), nome, ctx, s, prop, val))
    return out


TODAS = flat(fontes)


def vencedor(seletor, prop, ctx=()):
    """Mesmo seletor = mesma especificidade: important, depois ordem."""
    melhor = None
    for idx, nome, c, s, p, v in TODAS:
        if s != seletor or c != ctx or p != prop:
            continue
        chave = (v.endswith('!important'), idx)
        if melhor is None or chave >= melhor[0]:
            melhor = (chave, v)
    return melhor[1] if melhor else None


# --- 1. Variaveis mortas fora, usadas ficam -------------------------
MORTAS = ['--ink', '--paper', '--forest', '--coral', '--beta-ink',
          '--beta-panel', '--beta-green', '--beta-cream',
          '--beta-surface', '--beta-surface-2']
tudo_css = ''.join(sem_comentarios.values())
for var in MORTAS:
    check(not re.search(re.escape(var) + r'\s*:', tudo_css)
          and 'var(%s)' % var not in tpl + tudo_css,
          'variavel morta fora e sem var(): ' + var)
check('setProperty' not in fontes_js
      and 'getPropertyValue' not in fontes_js,
      'JS nao le/escreve variavel CSS (remocao nao quebra nada)')
definidas = set(re.findall(r'(?<![\w-])(--[\w-]+)\s*:(?!:)', tudo_css))  # re-travado ciclo 3: sufixo de classe nao define var
usadas = set(re.findall(r'var\((--[\w-]+)', tpl + tudo_css))
check(definidas == usadas - {'--beta-accent'} and 'var(--beta-accent, #f59e0b)' in tudo_css,  # fallback provado
      'toda variavel definida e usada e vice-versa (%d) %s'
      % (len(definidas), sorted(definidas ^ usadas)))
for var, valor in (('--gold', '#d69629'), ('--beta-gold', '#e8ae3e'),
                   ('--beta-nav-height', '68px'),
                   ('--beta-border', 'rgba(246, 240, 223, .13)'),
                   ('--beta-muted', '#9db3a8')):
    check(vencedor(':root', var) == valor,
          'variavel viva fica: %s = %s' % (var, valor))

# --- 2. legal-move/capture: vencedores iguais aos de antes ----------
for sel, prop, valor in (
        ('#board .legal-move-square::after', 'width', '30%'),
        ('#board .legal-move-square::after', 'height', '30%'),
        ('#board .legal-move-square::after', 'inset', '35%'),
        ('#board .legal-move-square::after', 'background',
         'rgba(20, 83, 45, .42)'),
        ('#board .legal-capture-square::after', 'width', '82%'),
        ('#board .legal-capture-square::after', 'height', '82%'),
        ('#board .legal-capture-square::after', 'inset', '3%'),
        ('#board .legal-capture-square::after', 'border',
         '5px solid rgba(204, 81, 69, .55)')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))
grupo = [body for ctx, sel, body in parse(inlines[1])
         if sel == '#board .legal-move-square::after, '
                   '#board .legal-capture-square::after']
check(len(grupo) == 1 and 'width' not in grupo[0]
      and 'height' not in grupo[0],
      'grupo legal-* sem width/height (30% so no legal-move)')

# --- 3. #bots-area fundido, vencedores iguais -----------------------
bots = [body for ctx, sel, body in parse(css)
        if sel == '#bots-area' and ctx == ()]
check(len(bots) == 1, '#bots-area incondicional: 1 regra (era 2)')
for prop, valor in (('max-width', '100%'),
                    ('overflow-x', 'clip'),  # Beta 292: menu nao clipa
                    ('box-sizing', 'border-box')):
    check(vencedor('#bots-area', prop) == valor,
          'vencedor #bots-area %s = %s' % (prop, valor))
for nome, texto in fontes:
    regras = parse(texto)
    adjacentes = [(a[1], a[0]) for a, b in zip(regras, regras[1:])
                  if a[0] == b[0] and a[1] == b[1]]
    check(not adjacentes,
          '%s: nenhuma regra adjacente repete seletor %s'
          % (nome, adjacentes[:3]))


# --- 4. Auditoria estrutural (300#300) ------------------------------
def anuladas(decl_list):
    """Declaracao anulada por posterior de mesmo seletor, em
    contexto igual ou incondicional (criterio Betas 164/165)."""
    out = []
    for idx, nome, ctx, sel, prop, val in decl_list:
        for idx2, nome2, ctx2, sel2, prop2, val2 in decl_list:
            if idx2 <= idx or sel2 != sel:
                continue
            if not (ctx2 == ctx or ctx2 == ()):
                continue
            if prop2 != prop and prop not in SHORTHAND.get(prop2, ()):
                continue
            if val.endswith('!important') \
                    and not val2.endswith('!important'):
                continue
            out.append((nome, sel, prop))
            break
    return out


# Dentro de cada fonte: zero, exceto a font-size pinada (Beta 161)
# e os fallbacks progressivos de min-height de body na mesma regra
# (100vh -> -webkit-fill-available -> 100svh, de proposito).
ESPERADO_ANULADAS = {
    'inline1': [('inline1', 'body', 'min-height')],
    'beta': [('beta', '#beta-bottom-nav button', 'font-size'),
             ('beta', '#guide-capy', 'transition'),  # Beta 186: fundida (300#292)
             # Ciclo 5: regra incondicional de botoes da partida
             # (44px) anula a mesma declaracao da regra mobile;
             # mesmo valor, alvo garantido nos dois contextos.
             ('beta', '#in-game-controls button', 'min-height'),
             ('beta', 'body', 'min-height'),
             ('beta', 'body', 'min-height')],
}
for nome, texto in fontes:
    esperado = ESPERADO_ANULADAS.get(nome, [])
    obtido = anuladas(flat([(nome, texto)]))
    check(obtido == esperado,
          '%s: anuladas internas so a pinada %s' % (nome, obtido[:3]))

# 300#297: nada do custom.css (carrega antes) e anulado por fonte
# posterior de mesmo seletor — a duplicacao restante nao existe
# por este criterio; ordem de carga fica como esta de proposito
# (mexer nela mudaria empates com o Tailwind).
do_custom = [d for d in anuladas(TODAS) if d[0] == 'custom']
check(do_custom == [],
      'custom.css: nenhuma declaracao anulada por fonte posterior')

# Classes dos inline sem uso literal: so dinamicas provadas.
sem_style = re.sub(r'<style.*?</style>', '', tpl, flags=re.S)
fontes_uso = sem_style + ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))
dinamicas = {'white-1e1d7', 'black-3c85d',
             'effect-purchase', 'effect-achievement', 'effect-menu'}
dinamicas.update('frame-frame_' + nome for nome in (
    'oak', 'bronze', 'steel', 'marble', 'royal', 'ruby', 'emerald',
    'sapphire', 'obsidian', 'crown',
    'cafe', 'carnaval', 'pantanal', 'rio'))  # re-travado ciclo 3: colecao brasileira dinamica
for nome in ('inline1', 'inline2'):
    classes = set()
    for ctx, sel, body in parse(dict(fontes)[nome]):
        classes.update(re.findall(r'\.([A-Za-z_][\w-]*)', sel))
    mortas = {c for c in classes if c not in fontes_uso}
    check(mortas <= dinamicas,
          '%s: classes sem uso so as dinamicas provadas %s'
          % (nome, sorted(mortas)))
check('`frame-wrap frame-${frameId}`' in tpl,
      'prefixos dinamicos frame-/effect- provam as vivas')

# Seguranca intacta: nenhum JS alterado nesta frente.
check(tpl.count('escapeHtml(') == 353, 'escapeHtml intacto (353, Beta 347: +2 desfazer amizade; antes 351 Beta 346 re-travado; antes 341/325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346 re-travado; antes 101/99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')
ids = re.findall(r' id="([^"]+)"', tpl)
check(len(ids) == len(set(ids)), 'sem IDs duplicados no index.html')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
