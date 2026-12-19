"""Beta 171 (frente frontend): 300#292/#297 + 300#300.

Lote de duplicacao/morto provado e removido, cascata identica
(579 -> 573 regras nas 4 fontes, 10 declaracoes textuais fora):

- beta.css: grade/cartao de Estudos e de gambitos eram 5 pares
  de regras gemeas nao-adjacentes de corpo identico (grade base,
  :active, strong, small e grade >=768px); viraram 5 regras so.
  As regras entre os pares miram outras classes/IDs — o cartao de
  gambito e button.study-gambit-card dentro de #study-gambits-view
  e a lista e div.study-gambit-list, sem ancestral #guide-*,
  #auth-screen ou #shop-items — ou tem especificidade maior e
  vencem em qualquer ordem (.study-gambit-card .gambit-side sobre
  small, .study-gambit-card .study-theme-icon sobre o icone).
  A grade >=768px fundida continua depois da grade base fundida,
  entao repeat(3) segue vencendo repeat(2) a partir de 768px
  (e repeat(5) de .study-themes a partir de 1024px nao alcanca
  a lista de gambitos, que fica em repeat(3)).
- beta.css: a sombra de #board .selected-square era declaracao
  morta: o inline declara o mesmo seletor com !important
  (Beta 140), que vence em qualquer ordem (inclusive o modo
  sem brilho); a regra saiu sem mudar o visual.

Prova de cascata identica (feita na rodada, antes/depois):
mapa vencedor por (contexto, seletor, propriedade) nas 4
fontes na ordem de carga (inline1, custom, inline2, beta) com
1911 entradas, identico; grade efetiva de .study-themes e
.study-gambit-list igual em 320/767/768/1023/1024/1440px.
Aqui os vencedores dos seletores tocados ficam pinnados, cada
fusao e UMA regra so e a ordem base < >=768px e travada.

Auditoria estrutural nova (300#300), trava classes de
regressao ainda sem trava:
- zero declaracao morta por !important anterior de mesmo
  seletor (contexto igual ou anterior incondicional), incl.
  longhand coberto por shorthand !important anterior — era a
  classe da sombra removida acima; as Betas 164/165/168 so
  olhavam declaracao anulada por posterior;
- zero transition: all (fluidez: animar so o necessario);
- zero outline: none/0 (foco de teclado sempre visivel);
- todo z-index via var(--z-*) (escala unica, sem numero solto);
- content so em pseudo-elemento (::before/::after/...).

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue byte
a byte.

python tests/test_beta171_frontend.py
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


# --- 1. Fusoes estudo/gambito: uma regra so, vencedores iguais -----
def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


for sel in ('.study-themes, .study-gambit-list',
            '.choice:active, .bot-card:active, .study-theme-card:active, .study-gambit-card:active',  # Beta 186: fundida (300#292)
            '.study-theme-card strong, .study-gambit-card strong',
            '.bot-card-rating, .study-theme-card small, .study-gambit-card small'):  # Beta 186: fundida (300#292)
    check(len([r for r in regras_com(css, sel) if r[0] == ()]) == 1,
          'fusao numa regra so: %s' % sel)
M768 = ('@media (min-width: 768px)',)
check(len([r for r in regras_com(css, '.study-themes, .study-gambit-list')
           if r[0] == M768]) == 1,
      'fusao >=768px numa regra so: grade estudo/gambito')

# Nenhum gemeo antigo sobrou como regra avulsa.
for sel in ('.study-gambit-list', '.study-gambit-card:active',
            '.study-gambit-card strong', '.study-gambit-card small'):
    check(not regras_com(css, sel), 'gemeo avulso fora: %s' % sel)

# Ordem que importa: grade base antes da >=768px (repeat(3) vence
# repeat(2) no tablet/desktop mesmo com a base incondicional).
regras_beta = parse(css)
pos_base = next(i for i, r in enumerate(regras_beta)
                if r[1] == '.study-themes, .study-gambit-list'
                and r[0] == ())
pos_768 = next(i for i, r in enumerate(regras_beta)
               if r[1] == '.study-themes, .study-gambit-list'
               and r[0] == M768)
check(pos_base < pos_768,
      'grade base antes da >=768px (%d < %d)' % (pos_base, pos_768))

for sel, prop, valor, ctx in (
        ('.study-themes', 'display', 'grid', ()),
        ('.study-gambit-list', 'display', 'grid', ()),
        ('.study-gambit-list', 'grid-template-columns',
         'repeat(2, minmax(0, 1fr))', ()),
        ('.study-gambit-list', 'gap', '8px', ()),
        ('.study-gambit-list', 'margin-top', '12px', ()),
        ('.study-themes', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', M768),
        ('.study-gambit-list', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', M768),
        ('.study-theme-card:active', 'transform', 'scale(.98)', ()),
        ('.study-gambit-card:active', 'transform', 'scale(.98)', ()),
        ('.study-gambits-card:active', 'transform', 'scale(.99)', ()),
        ('.study-theme-card strong', 'font-size', '.9rem', ()),
        ('.study-gambit-card strong', 'font-size', '.9rem', ()),
        ('.study-theme-card small', 'color', '#fcd34d', ()),
        ('.study-gambit-card small', 'color', '#fcd34d', ()),
        ('.study-gambit-card small', 'font-weight', '700', ()),
        # Especificidade maior segue vencendo em qualquer ordem.
        ('.study-gambit-card .gambit-side', 'color', '#94a3b8', ()),
        ('.study-gambit-card .study-theme-icon', 'font-size',
         '1.6rem', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# --- 2. Sombra morta fora, vencedor (inline !important) intacto ----
check(not regras_com(css, '#board .selected-square'),
      'beta.css: #board .selected-square avulso fora (era morto)')
check(vencedor('#board .selected-square', 'box-shadow')
      == 'inset 0 0 0 4px #fbbf24 !important',
      'vencedor #board .selected-square box-shadow = inline '
      '!important')
check(vencedor('#replay-board .selected-square', 'box-shadow')
      == 'inset 0 0 0 4px #fbbf24 !important',
      'vencedor #replay-board .selected-square box-shadow intacto')

# --- 3. Auditoria nova ----------------------------------------------
# Shorthands e os longhands que um !important deles tambem mata.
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
    'transition': ('transition-property', 'transition-duration',
                   'transition-timing-function', 'transition-delay'),
    'animation': ('animation-name', 'animation-duration',
                  'animation-timing-function', 'animation-delay',
                  'animation-iteration-count'),
    'outline': ('outline-width', 'outline-style', 'outline-color'),
}
# Entradas (ctx, seletor, prop, valor) em ordem de carga, sem
# stops de @keyframes.
entradas = []
for _nome, texto in fontes:
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for s in split_sel(sel):
            for p, v in decls(body):
                entradas.append((ctx, s, p, v))

# Declaracao sem !important nunca vence um !important anterior
# de mesmo seletor em contexto igual ou incondicional: morta.
mortas = []
for i, (ctx, sel, p, v) in enumerate(entradas):
    if v.endswith('!important'):
        continue
    for ctx2, sel2, p2, v2 in entradas[:i]:
        if (sel2 == sel and v2.endswith('!important')
                and (ctx2 == ctx or ctx2 == ())
                and (p2 == p or p in COBRE.get(p2, ()))):
            mortas.append((sel, p, p2))
            break
check(not mortas,
      'zero declaracao morta por !important anterior %s' % mortas)

for nome, texto in fontes:
    trans_all, outline_off, z_solto, content_fora = [], [], [], []
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for s in split_sel(sel):
            for p, v in decls(body):
                if p == 'transition' and 'all' in re.split(r'[\s,]+', v):
                    trans_all.append(s)
                if p == 'outline' and v.split()[0] in ('none', '0'):
                    outline_off.append(s)
                if p == 'z-index' and not re.match(r'var\(--z-', v):
                    z_solto.append((s, v))
                if p == 'content' and '::' not in s:
                    content_fora.append(s)
    check(not trans_all,
          '%s: zero transition: all %s' % (nome, trans_all))
    # Ciclo 4 (c): unico outline none aceito e o par acessivel exato
    # #notifications-panel:focus + :focus-visible de 3px (beta.css).
    check(not outline_off or (
        outline_off == ['#notifications-panel:focus']
        and '#notifications-panel:focus { outline: none; }' in texto
        and '#notifications-panel:focus-visible { outline: 3px solid' in texto),
        '%s: outline none so no par :focus/:focus-visible %s'
        % (nome, outline_off))
    check(not z_solto,
          '%s: todo z-index via var(--z-*) %s' % (nome, z_solto))
    check(not content_fora,
          '%s: content so em pseudo-elemento %s' % (nome, content_fora))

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
