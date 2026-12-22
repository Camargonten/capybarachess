"""Beta 181 (frente frontend): 300#292/#297 + 300#300.

Tres fatoracoes de subconjunto comum, cascata identica
(572 -> 575 regras nas 4 fontes, as 3 a mais sao os restos;
1560 -> 1546 declaracoes textuais, 14 a menos):

- cartao de bot e cartoes de estudo (beta.css): .bot-card/
  .study-theme-card/.study-gambit-card dividiam o miolo
  flex/fundo/cor/cursor (8 declaracoes); o comum virou uma
  regra so na posicao do bot e o resto de cada um ficou em
  regra propria, na ordem de sempre. Entre os pares nenhuma
  regra mira o cartao de estudo com essas propriedades
  (filhos do bot, guia, selo de replay, pais e medias de
  outras telas) e os tres nascem button de classe unica,
  sem classe utilitaria. O pino de texto da Beta 176 do
  cartao de estudo passa a valer para o resto (2 declaracoes).
- cartao de gambitos e guia (beta.css): .study-gambits-card/
  .gambit-guide dividiam display/align-items/border-radius;
  o comum virou uma regra so na posicao do cartao e o resto
  de cada um ficou em regra propria, na ordem de sempre.
  Entre os pares so ha filhos do cartao e o cartao singular
  de gambito (altura/padding), sem mirar o guia.
- celulas da skin e fallback (inline2): .skin-mini-board > div/
  .skin-pair > div/.skin-piece-fallback dividiam o centro
  flex; o comum virou uma regra so na posicao das celulas e
  o resto de cada um ficou em regra propria, na ordem de
  sempre. Entre os pares so ha img e o pai .skin-pair, sem
  mirar o fallback (span so com essa classe e a cor). O resto
  das celulas (position: relative) entra no grupo gemeo ja
  pinado de .board-wrap/#tutorial-screen: fundir tao longe
  por 1 declaracao nao vale o risco, fica pinado.

Prova de cascata (feita na rodada, antes/depois com copias
em /tmp): mapa vencedor por (contexto, seletor, propriedade)
nas 4 fontes na ordem de carga, 1914 entradas identicas:
zero adicionada, zero removida, zero alterada. Aqui os
vencedores tocados e os concorrentes ficam pinnados, cada
fatoracao e UMA regra comum so e o conjunto de gemeas
restantes e exatamente o pinado.

Auditoria estrutural nova (300#300): HTML que falha em
silencio II (o navegador descarta/ignora sem erro), no
template, nos static/*.js e nas paginas legais, diferente
da Beta 180 (ARIA):
- atributo duplicado na mesma tag (o navegador fica com o
  primeiro e descarta o resto em silencio), com scanner que
  respeita aspas para nao acusar valor de atributo;
- fechamento de elemento void (</img> e afins) e
  self-closing fora de filho de SVG (em HTML o / e ignorado
  e o elemento fica aberto engolindo os irmaos);
- entidade nomeada fora do vocabulario (&typo; aparece
  literal na tela) e entidade numerica fora da faixa;
- vocabulario enumerado de atributo HTML: type de button/
  input, autocomplete, enterkeyhint, autocapitalize,
  spellcheck, loading, decoding, crossorigin,
  contenteditable, tokens de rel e lang em formato BCP 47;
- submit silencioso: nao ha <form> nem form=, entao button
  sem type nao submete nada; se um form aparecer, esta
  auditoria obriga rever os types. Botao criado no JS
  (createElement) sempre ganha .type = 'button';
- numerico de atributo: maxlength/rows/width/height
  inteiro positivo, min <= max na mesma tag e step > 0
  (valor invalido e ignorado e o limite some em silencio);
- viewport sem travar zoom (user-scalable/maximum-scale
  fora), width=device-width e initial-scale numerico;
  charset UTF-8 como primeiro meta; id/class vazios fora e
  nome data-* sempre minusculo com hifen.

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta182_frontend.py
"""
import glob
import os
import re
from collections import Counter, defaultdict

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


def regras_com(texto, seletor_exato, ctx):
    return [r for r in parse(texto)
            if r[1] == seletor_exato and r[0] == ctx]


# --- 1. Fatoracoes -----------------------------------------------
M767 = ('@media (max-width: 767px)',)
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
total_decls = sum(len(decls(r[2])) for _nome, texto in fontes
                  for r in parse(texto))
check(total_decls == 2384,  # Ciclo 9: +2 declaracoes moldura Sakura; Ciclo 8: +2 Junina
        # Beta 298: game-screen/pos-jogo  # Beta 297: rolagem rank  # Beta 290: idioma mobile + pos-jogo tablet + queda + Ouvir
      '2384 declaracoes (Beta 345: +550 redesign; antes 1834 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token faixa; Ciclo 6: -14 c/ max-h-40 borda/outline molduras fora +overlay; Ciclo 5: +z-ban/grade/botoes/selects/disabled -clip) textuais (Beta 298) (achou %d)' % total_decls)
for texto, sel, n in (
        (css, '.bot-card, .study-theme-card, .study-gambit-card', 8),
        (css, '.study-gambits-card, .gambit-guide', 3),
        (inlines[1], '.skin-mini-board > div, .skin-pair > div, '
                     '.skin-piece-fallback', 3)):
    regras = regras_com(texto, sel, ())
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao.
for texto, sel, corpo in (
        (css, '.bot-card',  # Ciclo 4 (b): resto sem aspect-ratio (ja era assim na base)
         [('min-height', '96px'),
          ('min-width', '0'), ('width', '100%'),
          ('overflow', 'hidden'), ('padding', '6px 2px'),
          ('border-radius', '12px'),
          ('border', '2px solid var(--beta-border)'),
          ('transition',
           'border-color .15s ease, transform .15s ease')]),
        (css, '.study-theme-card, .study-gambit-card',
         [('border-radius', '14px'),
          ('border', '1px solid var(--beta-border)')]),
        (css, '.study-gambits-card',
         [('width', '100%'), ('min-height', '76px'),
          ('margin-top', '12px'), ('gap', '12px'),
          ('padding', '12px 14px'), ('text-align', 'left'),
          ('cursor', 'pointer'), ('color', '#f8fafc'),
          ('border', '2px solid rgba(245,158,11,.75)'),
          ('background',
           'linear-gradient(135deg, rgba(120,53,15,.85), '
           'rgba(2,6,23,.9))'),
          ('box-shadow', '0 14px 34px rgba(0,0,0,.35)')]),
        (css, '.gambit-guide',
         [('gap', '10px'), ('margin-top', '10px'),
          ('padding', '10px 12px'),
          ('border', '1px solid rgba(245,158,11,.55)'),
          ('background', 'rgba(15,23,42,.92)')]),
        (inlines[1], '.skin-mini-board > div, .skin-pair > div',
         [('position', 'relative')]),
        (inlines[1], '.skin-piece-fallback',
         [('position', 'absolute'), ('inset', '0'),
          ('font-family', 'serif'), ('line-height', '1'),
          ('pointer-events', 'none')])):
    check([decls(r[2]) for r in regras_com(texto, sel, ())]
          == [corpo],
          'resto exato de %s na raiz' % sel)

RM = ('@media (prefers-reduced-motion: reduce)',)
for sel, prop, valor, ctx in (
        # Bot/estudo: comum, resto e concorrentes.
        ('.bot-card', 'display', 'flex', ()),
        ('.study-theme-card', 'display', 'flex', ()),
        ('.study-gambit-card', 'display', 'flex', ()),
        ('.bot-card', 'flex-direction', 'column', ()),
        ('.study-theme-card', 'flex-direction', 'column', ()),
        ('.bot-card', 'align-items', 'center', ()),
        ('.study-gambit-card', 'justify-content', 'center', ()),
        ('.bot-card', 'gap', '3px', ()),
        ('.study-theme-card', 'gap', '3px', ()),
        ('.bot-card', 'background', 'rgba(2,6,23,.72)', ()),
        ('.study-gambit-card', 'background', 'rgba(2,6,23,.72)', ()),
        ('.bot-card', 'color', '#f8fafc', ()),
        ('.study-theme-card', 'color', '#f8fafc', ()),
        ('.bot-card', 'cursor', 'pointer', ()),
        ('.study-gambit-card', 'cursor', 'pointer', ()),
        ('.bot-card', 'border-radius', '12px', ()),
        ('.study-theme-card', 'border-radius', '14px', ()),
        ('.study-gambit-card', 'border-radius', '14px', ()),
        ('.bot-card', 'border', '2px solid var(--beta-border)', ()),
        ('.study-theme-card', 'border',
         '1px solid var(--beta-border)', ()),
        ('.bot-card', 'min-height', '96px', ()),
        ('.study-theme-card', 'min-height', '76px', ()),
        ('.study-gambit-card', 'min-height', '92px', ()),
        ('.study-gambit-card', 'padding', '10px 8px', ()),
        ('.bot-card', 'padding', '6px 2px', ()),
        ('.bot-card-selected', 'border-color', '#f59e0b', ()),
        ('.study-theme-card:active', 'transform', 'scale(.98)', ()),
        ('.bot-card-name', 'font-weight', '800', ()),
        # Gambitos/guia: comum, resto e concorrentes.
        ('.study-gambits-card', 'display', 'flex', ()),
        ('.gambit-guide', 'display', 'flex', ()),
        ('.study-gambits-card', 'align-items', 'center', ()),
        ('.gambit-guide', 'align-items', 'center', ()),
        ('.study-gambits-card', 'border-radius', '16px', ()),
        ('.gambit-guide', 'border-radius', '16px', ()),
        ('.study-gambits-card', 'gap', '12px', ()),
        ('.gambit-guide', 'gap', '10px', ()),
        ('.study-gambits-card', 'margin-top', '12px', ()),
        ('.gambit-guide', 'margin-top', '10px', ()),
        ('.study-gambits-card', 'min-height', '76px', ()),
        ('.gambit-guide', 'min-height', None, ()),
        ('.study-gambits-card:active', 'transform', 'scale(.99)', ()),
        ('.study-gambits-copy', 'display', 'flex', ()),
        # Skin/fallback: comum, resto e concorrentes.
        ('.skin-mini-board > div', 'display', 'flex', ()),
        ('.skin-pair > div', 'display', 'flex', ()),
        ('.skin-piece-fallback', 'display', 'flex', ()),
        ('.skin-mini-board > div', 'align-items', 'center', ()),
        ('.skin-piece-fallback', 'justify-content', 'center', ()),
        ('.skin-mini-board > div', 'position', 'relative', ()),
        ('.skin-pair > div', 'position', 'relative', ()),
        ('.skin-piece-fallback', 'position', 'absolute', ()),
        ('.skin-piece-fallback', 'inset', '0', ()),
        ('.skin-piece-fallback', 'pointer-events', 'none', ()),
        ('.skin-mini-board > div', 'aspect-ratio', '1 / 1', ()),
        ('.skin-mini-board .skin-piece-fallback', 'font-size',
         'clamp(22px, 7vw, 38px)', ()),
        ('.skin-pair .skin-piece-fallback', 'font-size', '58px', ()),
        ('.skin-pair', 'display', 'grid', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: as pinadas pela Beta 180 mais o resto das
# celulas da skin no grupo position:relative (justificado no
# cabecalho). Gemea nova fora desta lista = regressao.
TABLET = ('@media (min-width: 768px) and (max-width: 1023px)',)
PINADAS = {
    # re-travado ciclo 3: gemeas desktop >=1024px (fusao e frente CSS, nao teste)
    ('beta', ('@media (min-width: 1024px)',)): [
        '#btn-return-menu', '#post-game-controls'],
    ('custom', ()): [
        '[role="button"], textarea', 'summary',
        'input[type="text"], input[type="password"], '
        'input[type="search"], input[type="number"], '
        'input[type="range"], input:not([type])'],
    ('inline2', RM): [  # Ciclo 4: gemeas do tutorial removidas
        '.ui-toast, .ui-dialog-card',
        '.gift-box.shaking, .gift-box.opening .gift-lid, '
        '.gift-rays.on',
        '#blocked-users-summary::after',
        '#muted-users-summary::after'],
    ('inline2', ()): [
        '.board-wrap',
        '.skin-mini-board > div, .skin-pair > div',
        '#blocked-users-summary::-webkit-details-marker, '
        '#muted-users-summary::-webkit-details-marker',
        '.menu-badge.hidden, .ui-dialog.hidden, '
        '.ui-dialog-choices.hidden',
        # position/z-index: contagem de z-index Beta 167.
        '.skin-mini-board img', '.gift-stage'],
    ('beta', M767): [
        'body.beta-in-game #beta-bottom-nav, '
        'body.beta-no-nav #beta-bottom-nav, nav.main-menu',
        '#menu-accessibility, #menu-support, #menu-settings, '
        '#install-app-btn, #lobby-header-card button[onclick="logout()"]',  # Beta 185: fundido
        '#play-status-pill, #play-pvp-description, '
        '#ranked-rating-note',
        '#config-tabs::-webkit-scrollbar, #beta-tip',
        '#beta-immersion, #illegal-warning',
        ],  # Beta 187: gemea do padding fundida, nao e mais gemea
    ('beta', ()): [
        # Beta 295: frame_penta_solar/promotion nao sao mais gemeas
        '#post-game-controls > *',  # Beta 295: flex:none pos-jogo
        '#online-ranking-list > *, #classic-ranking-list > *, '
        '#club-list-container > *, #missions-done-list > *, '
        '#rank-search-results > *',  # Beta 297: flex:none listas
        '#study-board, #gambit-board', 'button, select, input',  # Beta 183: gemeas touch-action
        'body.beta-hide-coords #board .notation-322f9',
        'body.beta-focus #game-screen > .surface, body.beta-focus #beta-immersion',  # Beta 185: fundido
        '#beta-highlights:empty, #beta-exit-focus, '
        '#replay-move-badge.hidden, #replay-best-arrow.hidden, '
        '#beta-immersion #beta-material:empty',
        '#illegal-warning:empty, #match-result-banner:empty',
        # Beta 345: gemeas do redesign (corpos identicos de proposito)
        '.diploma-btn:disabled', '.gambit-variant-chip:active',
        '.rd-claim-all.hidden', '.rd-claim-btn:active',
        '.rd-claim-btn:disabled', '.rd-coin', '.rd-count:empty',
        '.rd-icon', '.rd-mission-body',
        '.rd-missions-col--done:not(.is-open) .rd-done-list',
        '.rd-niche-icon', '.rd-nothing.hidden',
        '.rd-pin-btn:active', '.rd-rarity--raro',
        '.rd-section-head--daily', '.rd-tab-icon', '.rd-title-body',
        '.rd-title-top .rd-rarity',
                                        ],
    ('beta', RM): [
        '.camargo-guide-svg .camargo-upper, '
        '.camargo-guide-svg .camargo-eyes, '
        '.camargo-guide-svg .camargo-arm-point, '
        '.camargo-guide-svg .camargo-spark, '
        '#guide-capy.guide-walking .camargo-all, '
        '#guide-capy.guide-walking .camargo-leg-left, '
        '#guide-capy.guide-walking .camargo-leg-right',
        '#gambit-guide-capy, #gambit-guide-capy.gambit-walking',
        'body.beta-loser-white .board-piece, '
        'body.beta-loser-black .board-piece',
        '[class*="frame-frame_penta_"], [class*="piece-skin-penta-"] .board-piece, .penta-name-effect, .penta-aura',
        '.animate-fade-in',  # Ciclo 4: regra nova, gemea animation:none
        ],  # Beta 294
}
gemeas = defaultdict(list)
for nome, texto in fontes:
    grupos = defaultdict(list)
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        if decls(body):
            grupos[(ctx, tuple(decls(body)))].append(sel)
    for (ctx, _corpo), sels in grupos.items():
        if len(sels) > 1:
            gemeas[(nome, ctx)].extend(sels)
check({k: sorted(v) for k, v in gemeas.items()}
      == {k: sorted(v) for k, v in PINADAS.items()},
      'gemeas restantes so as pinadas (%s)'
      % {k: sorted(set(v) ^ set(PINADAS.get(k, [])))
         for k, v in gemeas.items()
         if sorted(v) != sorted(PINADAS.get(k, []))})

# --- 2. Auditoria nova: HTML que falha em silencio II ------------
fontes_html = [tpl]
for caminho in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    with open(caminho, encoding='utf-8') as f:
        fontes_html.append(f.read())
legais = []
for caminho in sorted(glob.glob(os.path.join(
        ROOT, 'templates', 'index.html', 'legal', '*.html'))):
    with open(caminho, encoding='utf-8') as f:
        legais.append(f.read())
fontes_html += legais
html = '\n'.join(fontes_html)


def tags(texto):
    """(tag, atributos crus) respeitando aspas simples/duplas/crase."""
    out = []
    for m in re.finditer(r'<([a-zA-Z][\w-]*)(?=[\s/>])', texto):
        j, aspas = m.end(), None
        while j < len(texto):
            c = texto[j]
            if aspas:
                if c == aspas:
                    aspas = None
            elif c in '"\'`':
                aspas = c
            elif c == '>':
                break
            j += 1
        out.append((m.group(1).lower(), texto[m.end():j]))
    return out


todas = [t for texto in fontes_html for t in tags(texto)]
check(len(todas) >= 1700, 'scanner leu as tags (%d)' % len(todas))

# Atributo duplicado: navegador fica com o primeiro, resto some.
duplicados = []
for tag, attrs in todas:
    limpo = re.sub(r'"[^"]*"', '""', attrs)
    limpo = re.sub(r"'[^']*'", "''", limpo)
    nomes = [n.lower() for n in re.findall(
        r'(?<![-\w])([a-zA-Z][\w-]*)(?=\s*=|\s|$|/)', limpo)]
    repetidos = [n for n, c in Counter(nomes).items() if c > 1]
    if repetidos:
        duplicados.append((tag, repetidos))
check(not duplicados,
      'nenhum atributo duplicado na tag (%s)' % duplicados[:5])

# Void nao fecha; self-closing so em filho de SVG.
check(not re.findall(
    r'</(area|base|br|col|embed|hr|img|input|link|meta|source|'
    r'track|wbr)>', html),
    'nenhum fechamento de elemento void')
SVG_FILHOS = {'path', 'circle', 'ellipse', 'polygon', 'polyline',
              'rect', 'line', 'use', 'stop'}
self_closing = Counter(t for t, a in todas
                       if a.rstrip().endswith('/'))
check(sum(self_closing.values()) >= 150
      and set(self_closing) <= SVG_FILHOS,
      'self-closing so em filho de SVG (%s)' % dict(self_closing))

# Entidade desconhecida aparece literal na tela.
ENTIDADES = {'amp', 'lt', 'gt', 'quot', 'apos', 'nbsp', 'copy',
             'reg', 'hellip', 'mdash', 'ndash', 'middot', 'times',
             'divide', 'plusmn', 'deg', 'micro', 'para', 'sect',
             'laquo', 'raquo', 'iexcl', 'iquest', 'szlig'}
entidades = re.findall(r'&([a-zA-Z][a-zA-Z0-9]+);', html)
check(set(entidades) <= ENTIDADES,
      'entidade nomeada so do vocabulario (%s)'
      % sorted(set(entidades) - ENTIDADES))
numericas = [int(n) for n in re.findall(r'&#(\d+);', html)]
check(all(1 <= n <= 0x10FFFF for n in numericas),
      'entidade numerica na faixa valida (%s)' % numericas)

# Vocabulario enumerado por tag/atributo (literal; ${...} dinamico).
def valores(tag, attr):
    return [m.group(1) for t, a in todas if t == tag
            for m in [re.search(r'(?<![-\w])%s="([^"]*)"' % attr, a)]
            if m and '${' not in m.group(1)]


check(len(valores('button', 'type')) >= 40
      and set(valores('button', 'type'))
      <= {'button', 'submit', 'reset'},
      'button type so do vocabulario (%s)'
      % sorted(set(valores('button', 'type'))))
TIPOS_INPUT = {'hidden', 'text', 'search', 'tel', 'url', 'email',
               'password', 'date', 'month', 'week', 'time',
               'datetime-local', 'number', 'range', 'color',
               'checkbox', 'radio', 'file', 'submit', 'image',
               'reset', 'button'}
check(len(valores('input', 'type')) >= 35
      and set(valores('input', 'type')) <= TIPOS_INPUT,
      'input type so do vocabulario (%s)'
      % sorted(set(valores('input', 'type')) - TIPOS_INPUT))
dinamicos = [a for t, a in todas if t == 'input'
             and 'type="${' in a]
check(len(dinamicos) == 1 and "type || 'text'" in dinamicos[0],
      'input type dinamico unico com fallback text')

ENUM_HTML = {
    'autocomplete': {'on', 'off', 'name', 'given-name',
                     'family-name', 'username', 'email', 'tel',
                     'current-password', 'new-password',
                     'one-time-code', 'street-address',
                     'postal-code', 'country', 'bday', 'sex',
                     'language', 'url', 'photo'},
    'enterkeyhint': {'enter', 'done', 'go', 'next', 'previous',
                     'search', 'send'},
    'autocapitalize': {'off', 'none', 'on', 'sentences', 'words',
                       'characters'},
    'spellcheck': {'true', 'false'},
    'loading': {'eager', 'lazy'},
    'decoding': {'sync', 'async', 'auto'},
    'crossorigin': {'anonymous', 'use-credentials'},
    'contenteditable': {'true', 'false', 'plaintext-only'},
}
for attr, validos in sorted(ENUM_HTML.items()):
    vals = [v for v in re.findall(
        r'(?<![-\w])%s="([^"]*)"' % attr, html) if '${' not in v]
    check(set(vals) <= validos,
          '%s so valores validos (%s)'
          % (attr, sorted(set(vals) - validos)))
REL_TOKENS = {'stylesheet', 'icon', 'manifest', 'apple-touch-icon',
              'noopener', 'noreferrer', 'nofollow', 'alternate',
              'canonical', 'preconnect', 'preload', 'dns-prefetch',
              'author', 'help', 'license', 'search', 'tag'}
rel_tokens = [tok for v in re.findall(r'(?<![-\w])rel="([^"]*)"',
                                      html)
              for tok in v.split()]
check(len(rel_tokens) >= 10 and set(rel_tokens) <= REL_TOKENS,
      'rel so tokens conhecidos (%s)'
      % sorted(set(rel_tokens) - REL_TOKENS))
langs = re.findall(r'<html[^>]*\blang="([^"]*)"', html)
check(len(langs) == 2 and all(
    re.fullmatch(r'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*', v)
    for v in langs),
    'lang em formato BCP 47 (%s)' % langs)
accepts = re.findall(r'(?<![-\w])accept="([^"]*)"', html)
check(accepts and all(
    re.fullmatch(r'[\w.+-]+/([\w.+-]+|\*)', parte.strip())
    or parte.strip().startswith('.')
    for v in accepts for parte in v.split(',')),
    'accept so MIME/extensao (%s)' % accepts)

# Submit silencioso: sem form, button sem type nao submete.
check('<form' not in html
      and not re.findall(r'(?<![-\w])form="', html),
      'sem <form> nem form= (button sem type nao submete)')
criados = len(re.findall(r"createElement\('button'\)", html))
tipados = len(re.findall(r"\.type = 'button'", html))
check(criados >= 10 and criados == tipados,
      'botao criado no JS sempre type=button (%d/%d)'
      % (tipados, criados))

# Numerico de atributo: invalido e ignorado em silencio.
for attr in ('maxlength', 'rows'):
    vals = re.findall(r'(?<![-\w])%s="([^"]*)"' % attr, html)
    check(vals and all(v.isdigit() and int(v) > 0 for v in vals),
          '%s inteiro positivo (%s)' % (attr, vals))
for attr in ('width', 'height'):
    vals = [v for v in re.findall(
        r'(?<![-\w])%s="([^"]*)"' % attr, html) if '${' not in v]
    check(len(vals) >= 20  # Beta 345: height=9.5 do icone SVG cadeado (decimal valido em SVG)
          and all(re.fullmatch(r'\d+(\.\d+)?', v) and float(v) > 0
                  for v in vals),
          '%s numerico positivo (%s)' % (attr, vals))
pares_min_max = []
for t, a in todas:
    if t != 'input':
        continue
    mn = re.search(r'(?<![-\w])min="([\d.-]+)"', a)
    mx = re.search(r'(?<![-\w])max="([\d.-]+)"', a)
    if mn and mx:
        pares_min_max.append((float(mn.group(1)),
                              float(mx.group(1))))
check(len(pares_min_max) >= 3
      and all(mn <= mx for mn, mx in pares_min_max),
      'input min <= max na mesma tag (%s)' % pares_min_max)
steps = re.findall(r'(?<![-\w])step="([^"]*)"', html)
check(steps and all(re.fullmatch(r'\d+(\.\d+)?', v)
                    and float(v) > 0 for v in steps),
      'step positivo (%s)' % steps)

# Viewport nao trava zoom; charset primeiro meta.
for nome, texto in (('index', tpl), ('legal', legais[0])):
    metas = re.findall(r'<meta[^>]*>', texto)
    check(metas and 'charset="UTF-8"' in metas[0],
          'charset UTF-8 primeiro meta (%s)' % nome)
    viewport = [m for m in metas if 'name="viewport"' in m]
    conteudo = re.search(r'content="([^"]*)"', viewport[0]).group(1) \
        if viewport else ''
    check(len(viewport) == 1
          and 'width=device-width' in conteudo
          and re.search(r'initial-scale=\d+(\.\d+)?', conteudo)
          and 'user-scalable' not in conteudo
          and 'maximum-scale' not in conteudo,
          'viewport sem travar zoom (%s: %s)' % (nome, conteudo))

# id/class vazios e nome data-* malformado somem em silencio.
check(not re.findall(r' (?:id|class)=""', html),
      'nenhum id/class vazio')
data_nomes = re.findall(r'(?<![-\w])(data-[^\s=>/]+)=', html)
check(len(data_nomes) >= 50 and all(
    re.fullmatch(r'data-[a-z0-9]+(-[a-z0-9]+)*', n)
    for n in data_nomes),
    'data-* minusculo com hifen (%d usos, ruins: %s)'
    % (len(data_nomes),
       [n for n in data_nomes
        if not re.fullmatch(r'data-[a-z0-9]+(-[a-z0-9]+)*', n)]))

# Seguranca intacta: escape e IDs sem duplicar (490 no template).
check(tpl.count('escapeHtml(') > 200,
      'escapeHtml presente (%d usos)' % tpl.count('escapeHtml('))
ids_lista = re.findall(r' id="([^"]+)"', tpl)
check(len(ids_lista) == 611  # Ciclo 13: +club-utilities-wrap  # Beta 298: faixa do link  # Beta 296: +playlist
      and len(ids_lista) == len(set(ids_lista)),
      '611 IDs no index.html (rodada 350: -8 musica/playlist; (Beta 345: +6 redesign; Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google), sem duplicar (achou %d)'
      % len(ids_lista))

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
