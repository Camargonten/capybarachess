"""Beta 170 (frente frontend): 300#292/#297 + 300#300.

Lote de regras gemeas nao-adjacentes de corpo identico fundidas,
cascata identica (588 -> 579 regras nas 4 fontes, 9 regras e
22 declaracoes duplicadas fora; nenhum seletor, valor ou
contexto muda):

- inline2: bloqueados/silenciados, 4 pares gemeos (list-style,
  marcador, setinha ::after, setinha aberta) viraram 4 regras.
  As regras entre os pares so miram o outro summary (IDs
  distintos, nenhum elemento casa os dois). Os 2 @media
  reduced-motion gemeos seguem separados e nao-adjacentes: a
  contagem (7 no inline2) e a trava de adjacencia sao pinadas
  pelo teste da Beta 169 (o dos silenciados desceu para depois
  do .menu-badge, que nao mira o summary).
- inline2: fita dourada .gift-body::before/.gift-lid::before
  virou uma regra; a regra entre elas (.gift-lid) mira o
  elemento, nao o pseudo-elemento.
- beta.css: #study-board/#gambit-board e .study-selected dos
  dois viraram 2 regras (as setas #study-arrow/#gambit-arrow
  seguem gemeas separadas: fundir tiraria um z-index e a
  contagem dele e pinada pelo teste da Beta 165).
  Nenhuma regra entre os pares mira os IDs de gambito nem
  descendente dos ancestrais deles (#lobby-screen >
  #studies-area > #study-gambit-view > #gambit-board-wrap) com
  essas propriedades; ID vence classe/elemento em qualquer
  ordem, entao mover o seletor para a posicao do gemeo nao
  vira nenhum vencedor.
- beta.css: contorno :focus-visible e cursor de teclado dos
  tres tabuleiros viraram uma regra de cada. As regras entre
  elas miram descendentes (box-shadow) ou tem especificidade
  maior (casa selecionada sob o cursor, (1,3,0) > (1,2,0)),
  que continua vencendo em qualquer ordem.

Prova de cascata identica (feita na rodada, antes/depois):
mapa vencedor por (contexto, seletor, propriedade) nas 4
fontes na ordem de carga (inline1, custom, inline2, beta) com
1911 entradas, identico; aqui os vencedores dos seletores
fundidos ficam pinnados e cada fusao e UMA regra so.

Auditoria estrutural nova (300#300), trava classes de
regressao ainda sem trava:
- zero seletor duplicado dentro da mesma lista de seletores;
- zero regra vazia (corpo sem declaracao);
- zero declaracao duplicada exata dentro da mesma regra
  (fallback de mesmo nome com valor diferente, ex.:
  min-height 100vh/-webkit-fill-available/100svh, segue ok);
- zero longhand anulado por shorthand posterior que o cobre,
  na mesma regra ou em regra posterior de mesmo seletor e
  contexto (ex.: margin-top antes de margin no mesmo seletor
  seria declaracao morta silenciosa).

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue byte
a byte.

python tests/test_beta170_frontend.py
"""
import collections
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


# --- 1. Fusoes: uma regra so, vencedores iguais aos de antes --------
def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


for texto, sel in (
        (inlines[1], '#blocked-users-summary, #muted-users-summary'),
        (inlines[1], '#blocked-users-summary::-webkit-details-marker, '
                     '#muted-users-summary::-webkit-details-marker'),
        (inlines[1], '#blocked-users-summary::after, '
                     '#muted-users-summary::after'),
        (inlines[1], '#blocked-users-box[open] '
                     '#blocked-users-summary::after, '
                     '#muted-users-box[open] '
                     '#muted-users-summary::after'),
        (inlines[1], '.gift-body::before, .gift-lid::before'),
        (css, '#study-board, #gambit-board'),
        (css, '#study-board .study-selected, '
              '#gambit-board .study-selected'),
        (css, '#board:focus-visible, #study-board:focus-visible, '
              '#gambit-board:focus-visible'),
        (css, '#board:focus-visible .board-kb-cursor, '
              '#study-board:focus-visible .study-kb-cursor, '
              '#gambit-board:focus-visible .study-kb-cursor')):
    check(len(regras_com(texto, sel)) == 1,
          'fusao numa regra so: %s' % sel)

# Nenhum gemeo antigo sobrou como regra avulsa.
for texto, sel in (
        (inlines[1], '#muted-users-summary'),
        (inlines[1], '#muted-users-summary::after'),
        (inlines[1], '.gift-lid::before'),
        (css, '#gambit-board'),
        (css, '#gambit-board .study-selected'),
        (css, '#study-board:focus-visible, #gambit-board:focus-visible')):
    # So contexto vazio: o ::after avulso em reduced-motion fica.
    check(not [r for r in regras_com(texto, sel) if r[0] == ()],
          'gemeo avulso fora: %s' % sel)

for sel, prop, valor in (
        ('#blocked-users-summary', 'list-style', 'none'),
        ('#muted-users-summary', 'list-style', 'none'),
        ('#blocked-users-summary::-webkit-details-marker',
         'display', 'none'),
        ('#muted-users-summary::-webkit-details-marker',
         'display', 'none'),
        ('#blocked-users-summary::after', 'content', "'▾'"),
        ('#muted-users-summary::after', 'margin-left', 'auto'),
        ('#muted-users-summary::after', 'transition', 'transform .2s'),
        ('#blocked-users-box[open] #blocked-users-summary::after',
         'transform', 'rotate(180deg)'),
        ('#muted-users-box[open] #muted-users-summary::after',
         'transform', 'rotate(180deg)'),
        ('.gift-body::before', 'width', '26px'),
        ('.gift-lid::before', 'margin-left', '-13px'),
        ('.gift-lid::before', 'background',
         'linear-gradient(180deg, #fde68a, #f59e0b)'),
        ('#study-board', 'touch-action', 'manipulation'),
        ('#gambit-board', 'width', '100%'),
        ('#gambit-board', 'height', '100%'),
        ('#study-arrow', 'pointer-events', 'none'),
        ('#gambit-arrow', 'z-index', 'var(--z-analysis-arrows)'),
        ('#study-board .study-selected', 'box-shadow',
         'inset 0 0 0 4px rgba(34,197,94,.95), '
         'inset 0 0 22px rgba(34,197,94,.55)'),
        ('#gambit-board .study-selected', 'box-shadow',
         'inset 0 0 0 4px rgba(34,197,94,.95), '
         'inset 0 0 22px rgba(34,197,94,.55)'),
        ('#board:focus-visible', 'outline',
         '3px solid rgba(245,158,11,.9)'),
        ('#study-board:focus-visible', 'outline-offset', '-3px'),
        ('#gambit-board:focus-visible', 'outline',
         '3px solid rgba(245,158,11,.9)'),
        ('#board:focus-visible .board-kb-cursor', 'box-shadow',
         'inset 0 0 0 4px rgba(245,158,11,.95), '
         'inset 0 0 22px rgba(245,158,11,.45)'),
        ('#study-board:focus-visible .study-kb-cursor', 'box-shadow',
         'inset 0 0 0 4px rgba(245,158,11,.95), '
         'inset 0 0 22px rgba(245,158,11,.45)'),
        ('#gambit-board:focus-visible .study-kb-cursor', 'box-shadow',
         'inset 0 0 0 4px rgba(245,158,11,.95), '
         'inset 0 0 22px rgba(245,158,11,.45)')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Reduced-motion gemeo segue separado (contagem pinada, Beta 169).
check(inlines[1].count('@media (prefers-reduced-motion: reduce)') == 6,  # Ciclo 4: tutorial fora
      'inline2: 6 blocos reduced-motion (gemeo pinado mantido)')
RM = ('@media (prefers-reduced-motion: reduce)',)
check(vencedor('#blocked-users-summary::after', 'transition', RM)
      == 'none'
      and vencedor('#muted-users-summary::after', 'transition', RM)
      == 'none',
      'reduced-motion: setinhas sem transicao')

# --- 2. Auditoria nova: duplicacoes dentro da regra ------------------
# Shorthands e os longhands que eles resetam ao declarar.
COBRE = {
    'margin': ('margin-top', 'margin-right', 'margin-bottom',
               'margin-left'),
    'padding': ('padding-top', 'padding-right', 'padding-bottom',
                'padding-left'),
    'border': ('border-width', 'border-style', 'border-color',
               'border-top', 'border-right', 'border-bottom',
               'border-left'),
    'background': ('background-color', 'background-image',
                   'background-position', 'background-size',
                   'background-repeat'),
    'font': ('font-style', 'font-weight', 'font-size',
             'line-height', 'font-family'),
    'flex': ('flex-grow', 'flex-shrink', 'flex-basis'),
    'overflow': ('overflow-x', 'overflow-y'),
    'inset': ('top', 'right', 'bottom', 'left'),
    'gap': ('row-gap', 'column-gap'),
    'border-radius': ('border-top-left-radius',
                      'border-top-right-radius',
                      'border-bottom-right-radius',
                      'border-bottom-left-radius'),
    'transition': ('transition-property', 'transition-duration',
                   'transition-timing-function', 'transition-delay'),
    'animation': ('animation-name', 'animation-duration',
                  'animation-timing-function', 'animation-delay',
                  'animation-iteration-count', 'animation-direction',
                  'animation-fill-mode', 'animation-play-state'),
    'outline': ('outline-width', 'outline-style', 'outline-color'),
    'list-style': ('list-style-type', 'list-style-position',
                   'list-style-image'),
    'text-decoration': ('text-decoration-line',
                        'text-decoration-style',
                        'text-decoration-color'),
}
# Entradas (ctx, seletor, prop, valor) em ordem de carga, sem
# stops de @keyframes (la shorthand/longhand e outro assunto).
entradas = []
for nome, texto in fontes:
    sel_dup, vazias, decl_dup, longhand_morto = [], [], [], []
    for ctx, sel, body in parse(texto):
        ss = split_sel(sel)
        if len(ss) != len(set(ss)):
            sel_dup.append(sel)
        ds = decls(body)
        if not ds:
            vazias.append(sel)
        for d, n in collections.Counter(ds).items():
            if n > 1:
                decl_dup.append((sel, d))
        # Longhand antes do shorthand que o cobre, na mesma regra:
        # o shorthand reseta o longhand, declaracao morta.
        for i, (p, v) in enumerate(ds):
            for p2, v2 in ds[i + 1:]:
                if (p in COBRE.get(p2, ())
                        and not v.endswith('!important')):
                    longhand_morto.append((sel, p, p2))
        if not any(c.startswith('@keyframes') for c in ctx):
            for s in ss:
                for p, v in ds:
                    entradas.append((ctx, s, p, v))
    check(not sel_dup,
          '%s: zero seletor duplicado na lista %s' % (nome, sel_dup))
    check(not vazias,
          '%s: zero regra vazia %s' % (nome, vazias))
    check(not decl_dup,
          '%s: zero declaracao duplicada exata na regra %s'
          % (nome, decl_dup))
    check(not longhand_morto,
          '%s: zero longhand anulado por shorthand na regra %s'
          % (nome, longhand_morto))

# Longhand anulado por shorthand posterior de mesmo seletor/ctx
# (a ordem de carga entre fontes tambem conta: beta vence inline).
mortos = []
for i, (ctx, sel, p, v) in enumerate(entradas):
    if v.endswith('!important'):
        continue
    for ctx2, sel2, p2, _v2 in entradas[i + 1:]:
        if ctx2 == ctx and sel2 == sel and p in COBRE.get(p2, ()):
            mortos.append((sel, p, p2))
            break
check(not mortos,
      'zero longhand anulado por shorthand posterior %s' % mortos)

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
