"""Beta 174 (frente frontend): 300#292/#297 + 300#300.

Lote de gemeas provado e fundido, cascata identica
(569 -> 561 regras nas 4 fontes):

- beta.css: #board .square-55d63 e #replay-moves
  (position relative) viraram uma regra. Nenhuma regra
  entre elas declara position para #replay-moves (so
  touch-action/overscroll) e os elementos nao se contem.
- beta.css: display:none de corpo identico
  (#beta-highlights:empty, #beta-exit-focus,
  #replay-move-badge.hidden e #replay-best-arrow.hidden;
  #beta-material saiu na Beta 348) viraram uma
  regra. Os concorrentes entre elas vencem em qualquer
  ordem (body.beta-focus #beta-exit-focus display block,
  especificidade maior; #replay-move-badge display flex,
  so ID contra ID+classe) ou nao miram estes elementos;
  o .hidden !important do inline1 segue por cima do
  selo/seta do replay.
- beta.css (max-width 767px): #config-tabs::
  -webkit-scrollbar e #beta-tip (display none) viraram
  uma regra; entre elas so #friends-screen/.grid e
  #in-game-controls declaram layout, sem mirar a dica
  nem o pseudo-elemento.
- As gemeas animation:none em reduced-motion (guia de
  gambitos e pecas do perdedor) seguem separadas: fundir
  tiraria um bloco @media e a contagem deles e pinada
  pelo teste da Beta 161.
- inline2: .menu-badge.hidden, .ui-dialog.hidden e
  .ui-dialog-choices.hidden (display none) viraram uma
  regra. .ui-dialog/.ui-dialog-choices (display flex,
  uma classe) perdem para a forma com .hidden (duas
  classes) em qualquer ordem.

Prova de cascata identica (feita na rodada, antes/
depois): mapa vencedor por (contexto, seletor,
propriedade) nas 4 fontes na ordem de carga com 1918
entradas identicas, zero removida/adicionada/alterada.
Aqui os vencedores tocados e os concorrentes ficam
pinnados e cada fusao e UMA regra so. As gemeas que
seguem separadas sao as pinadas por testes antigos
(summary/[role=button] do custom, foco/menu do lobby,
tablet, .board-wrap do inline, setas de analise e o
reduced-motion do Camargo).

Auditoria estrutural nova (300#300), trava classes de
regressao ainda sem trava (declaracao invalida que o
navegador descarta em silencio):
- zero valor negativo em propriedade que nao aceita
  negativo (padding/largura/altura/fonte/gap/raio);
- calc(): + e - binarios sempre com espaco dos dois
  lados (sem espaco o calc inteiro e invalido);
- rgb/rgba/hsl/hsla com numero certo de argumentos;
- zero propriedade desconhecida (erro de digitacao
  vira declaracao morta silenciosa); variavel --* e
  prefixo -webkit- conhecido passam;
- font-family sempre termina em familia generica;
- valores nao vazios e parenteses balanceados.

Sem texto novo visivel, sem emoji, sem JS alterado
nesta frente. A regra do toast de conexao em modo
foco segue byte a byte.

python tests/test_beta174_frontend.py
"""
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

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')


def parse(css_text):
    """(contexto, seletor, corpo) de cada regra, incl. vazias."""
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.S)
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(re.sub(r'\s+', ' ', buf.strip()))
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if not pre.startswith('@'):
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


def vencedor(seletor, prop, ctx=()):
    """Mesmo seletor = mesma especificidade: important, depois ordem."""
    melhor = None
    idx = 0
    for _nome, texto in fontes:
        for c, sel, body in parse(texto):
            for s in split_sel(sel):
                for p, v in decls(body):
                    idx += 1
                    if s != seletor or c != ctx or p != prop:
                        continue
                    chave = (v.endswith('!important'), idx)
                    if melhor is None or chave >= melhor[0]:
                        melhor = (chave, v)
    return melhor[1] if melhor else None


def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


# --- 1. Fusoes: uma regra so, gemeo avulso fora ---------------------
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 915, '915 regras (Beta 348: +13 gambitos/back ja na base, +5 liquido material nas barras; Beta 346: +36 botoes/menu/guia; Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 321: folha visivel/fixa pos-partida + timeout fixo) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290: idioma/pos-jogo/queda) nas 4 fontes (achou %d)' % total)
for texto, sel in (
        (css, '#board .square-55d63, #replay-moves'),
        (css, '#beta-highlights:empty, #beta-exit-focus, '
              '#replay-move-badge.hidden, '
              '#replay-best-arrow.hidden'),
        (inlines[1], '.menu-badge.hidden, .ui-dialog.hidden, '
                     '.ui-dialog-choices.hidden')):
    check(len([r for r in regras_com(texto, sel) if r[0] == ()]) == 1,
          'fusao numa regra so: %s' % sel[:60])
M767 = ('@media (max-width: 767px)',)
RM = ('@media (prefers-reduced-motion: reduce)',)
check(len([r for r in regras_com(
        css, '#config-tabs::-webkit-scrollbar, #beta-tip')
        if r[0] == M767]) == 1,
      'fusao mobile numa regra so: scrollbar + #beta-tip')
check(css.count('prefers-reduced-motion') == 11,  # Beta 345: Beta 346: +1 spinner botoes; +1 mencao redesign; Ciclo 4: animate-fade-in
      'beta: 10 mencoes reduced-motion (Beta 345 redesign; Beta 294: premium)')
for texto, sel in (
        (css, '#board .square-55d63'), (css, '#replay-moves'),
        (css, '#beta-highlights:empty'), (css, '#beta-exit-focus'),
        (css, '#replay-move-badge.hidden'),
        (css, '#replay-best-arrow.hidden'),
        (css, '#config-tabs::-webkit-scrollbar'),
        (css, '#beta-tip'),
        (inlines[1], '.menu-badge.hidden'),
        (inlines[1], '.ui-dialog.hidden'),
        (inlines[1], '.ui-dialog-choices.hidden')):
    check(not [r for r in regras_com(texto, sel)
               if decls(r[2]) in ([('position', 'relative')],
                                  [('display', 'none')])],
          'gemeo avulso fora: %s' % sel)

for sel, prop, valor, ctx in (
        ('#board .square-55d63', 'position', 'relative', ()),
        ('#replay-moves', 'position', 'relative', ()),
        ('#replay-moves', 'touch-action', 'pan-y', ()),
        ('#beta-highlights:empty', 'display', 'none', ()),
        ('#beta-exit-focus', 'display', 'none', ()),
        # Concorrente de especificidade maior segue vencendo.
        ('body.beta-focus #beta-exit-focus', 'display', 'block', ()),
        ('#replay-move-badge.hidden', 'display', 'none', ()),
        ('#replay-best-arrow.hidden', 'display', 'none', ()),
        ('#replay-move-badge', 'display', 'flex', ()),
        ('.hidden', 'display', 'none !important', ()),
        ('.captured-strip', 'min-height', '20px', ()),  # Beta 348
        ('#config-tabs::-webkit-scrollbar', 'display', 'none',
         M767),
        ('#beta-tip', 'display', 'none', M767),
        ('#gambit-guide-capy', 'animation', 'none', RM),
        ('#gambit-guide-capy.gambit-walking', 'animation',
         'none', RM),
        ('body.beta-loser-white .board-piece', 'animation',
         'none', RM),
        ('body.beta-loser-black .board-piece', 'animation',
         'none', RM),
        # A queda (especificidade maior) intacta fora do RM.
        ('body.beta-loser-white .board-piece[data-piece="P"]',
         'animation', 'beta-piece-fall 1.9s ease-in forwards', ()),
        ('#gambit-guide-capy', 'animation',
         'gambit-capy-bob 2.2s ease-in-out infinite', ()),
        ('.menu-badge.hidden', 'display', 'none', ()),
        ('.ui-dialog.hidden', 'display', 'none', ()),
        ('.ui-dialog-choices.hidden', 'display', 'none', ()),
        ('.ui-dialog', 'display', 'flex', ()),
        ('.ui-dialog-choices', 'display', 'flex', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# --- 2. Auditoria nova ----------------------------------------------
# Propriedades que o navegador descarta com valor negativo.
SEM_NEGATIVO = {
    'padding', 'padding-top', 'padding-bottom', 'padding-left',
    'padding-right', 'padding-inline', 'width', 'height',
    'min-width', 'min-height', 'max-width', 'max-height',
    'font-size', 'gap', 'border-radius', 'flex-basis',
    'line-height'}
# Propriedades conhecidas das 4 fontes (typo = morta silenciosa).
CONHECIDAS = {  # Beta 345: font/align-self/inset-inline-end/-webkit-line-clamp/-webkit-box-orient (redesign, CSS valido)
    'font', 'align-self', 'inset-inline-end',
    '-webkit-line-clamp', '-webkit-box-orient',  # re-travado ciclo 3: flex-basis/margin-block/margin-inline-start sao CSS valido
    'flex-basis', 'margin-block', 'margin-inline-start',
    'accent-color', 'align-items', 'animation', 'animation-play-state',
    'background-clip', '-webkit-background-clip', 'background-size',
    'background-position',  # Beta 294: pentacoin
    'animation-delay', 'animation-duration', 'backdrop-filter',
    'animation-iteration-count', 'aspect-ratio', 'background',
    'background-color', 'border', 'border-bottom', 'border-bottom-width', 'border-top-color',
    'border-color', 'border-left', 'border-left-color',
    'border-radius', 'border-top', 'bottom', 'box-shadow',
    'box-sizing', 'color', 'contain-intrinsic-size', 'content',
    'content-visibility', 'cursor', 'display', 'filter', 'flex',
    'flex-direction', 'flex-shrink', 'flex-wrap', 'font-family',
    'font-size', 'font-variant-numeric', 'font-weight', 'gap',
    'grid-column', 'grid-template-columns', 'grid-template-rows',  # Beta 348: grade da barra
    'column-gap', 'grid-row', 'height', 'inset',
    'justify-content', 'left', 'letter-spacing', 'line-height',
    'list-style', 'margin', 'margin-bottom', 'margin-inline',
    'margin-left', 'margin-right', 'margin-top', 'mask-image',
    'max-height', 'max-width', 'min-height', 'min-width',
    'object-fit', 'object-position', 'opacity', 'order',  # Beta 295: Voltar ao Menu primeiro
    'clip-path', 'outline',  # Beta 295: moldura premium frost
    'outline-offset', 'overflow', 'overflow-anchor',
    'overflow-wrap', 'overflow-x', 'overflow-y',
    'overscroll-behavior', 'padding', 'padding-bottom',
    'padding-inline', 'padding-left', 'padding-right',
    'padding-top', 'pointer-events', 'position', 'right',
    'rotate', 'scroll-behavior', 'scroll-margin-bottom',
    'scroll-margin-top', 'scroll-padding-bottom',
    'scroll-padding-top', 'scrollbar-width', 'text-align',
    'text-shadow', 'text-size-adjust', 'text-transform', 'top',
    'text-overflow',  # Ciclo 5: selects do filtro de Elo
    'touch-action', 'transform', 'transform-box',
    'transform-origin', 'transition', 'transition-duration',
    'translate', 'user-select', 'vertical-align', 'visibility',
    'white-space', 'width', 'will-change', 'z-index',
    '-webkit-backdrop-filter', '-webkit-mask-image',
    '-webkit-overflow-scrolling', '-webkit-tap-highlight-color',
    '-webkit-text-size-adjust', '-webkit-user-drag',
    '-webkit-user-select'}
GENERICAS = ('sans-serif', 'serif', 'monospace', 'cursive',
             'fantasy', 'system-ui', 'ui-sans-serif', 'ui-serif',
             'ui-monospace', 'ui-rounded', 'math', 'emoji',
             'fangsong')


def calc_sem_espaco(valor):
    """+ e - binarios de calc() sem espaco dos dois lados."""
    achados = []
    for m in re.finditer(r'calc\(', valor):
        prof, i = 1, m.end()
        while i < len(valor) and prof:
            if valor[i] == '(':
                prof += 1
            elif valor[i] == ')':
                prof -= 1
            i += 1
        # Identificadores (env(safe-area-...), var(--x), unidades)
        # viram 'x': hifen de nome nao e operador do calc.
        dentro = re.sub(r'--[\w-]+', 'x', valor[m.end():i - 1])
        dentro = re.sub(r'[a-zA-Z][\w-]*', 'x', dentro)
        for j, ch in enumerate(dentro):
            if ch not in '+-':
                continue
            antes = dentro[j - 1] if j else '('
            depois = dentro[j + 1] if j + 1 < len(dentro) else ')'
            if antes in '(,':
                continue  # sinal unario: calc(-1rem - ...)
            if antes != ' ' or depois != ' ':
                achados.append(valor)
                break
    return achados


for nome, texto in fontes:
    negativo, calc_ruim, cor_ruim = [], [], []
    desconhecida, fonte_ruim, valor_ruim = [], [], []
    for ctx, sel, body in parse(texto):
        for p, v in decls(body):
            if p in SEM_NEGATIVO and re.search(r'(?<![\w-])-\d', v):
                negativo.append((sel, p, v))
            calc_ruim += [(sel, p, c) for c in calc_sem_espaco(v)]
            for fn, args in re.findall(r'(rgba?|hsla?)\(([^)]*)\)',
                                       v):
                if ',' in args:
                    n = len([a for a in args.split(',') if a.strip()])
                    if n != (4 if fn.endswith('a') else 3):
                        cor_ruim.append((sel, p, v))
            if not p.startswith('--') and p not in CONHECIDAS:
                desconhecida.append((sel, p))
            if p == 'font-family':
                ultima = v.split(',')[-1].strip().strip('"\'')
                if ultima not in GENERICAS:
                    fonte_ruim.append((sel, v))
            if not v or v.count('(') != v.count(')'):
                valor_ruim.append((sel, p, v))
    check(not negativo,
          '%s: zero negativo onde nao pode %s' % (nome, negativo))
    check(not calc_ruim,
          '%s: calc com espaco nos + e - %s' % (nome, calc_ruim))
    check(not cor_ruim,
          '%s: rgb/hsl com argumentos certos %s' % (nome, cor_ruim))
    check(not desconhecida,
          '%s: zero propriedade desconhecida %s'
          % (nome, desconhecida))
    check(not fonte_ruim,
          '%s: font-family termina generica %s' % (nome, fonte_ruim))
    check(not valor_ruim,
          '%s: valores nao vazios, parenteses ok %s'
          % (nome, valor_ruim))

# Seguranca intacta: nenhum JS alterado nesta frente.
check(tpl.count('escapeHtml(') > 200,
      'escapeHtml presente (%d usos)' % tpl.count('escapeHtml('))
ids_html = re.findall(r' id="([^"]+)"', tpl)
check(len(ids_html) == len(set(ids_html)),
      'sem IDs duplicados no index.html')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
