"""Beta 180 (frente frontend): 300#292/#297 + 300#300.

Gemeas de corpo identico restantes seguem pinadas (mesma lista
da Beta 179); o lote desta rodada e fatoracao do subconjunto
comum de tres pares, cascata identica (569 -> 572 regras nas 4
fontes, as 3 a mais sao os restos; 1572 -> 1560 declaracoes
textuais, 12 a menos):

- botoes da barra inferior e da grade Mais (beta.css):
  #beta-bottom-nav button/.beta-more-grid button dividiam o
  miolo flex/peso (display/flex-direction/align-items/
  justify-content/font-weight); o comum virou uma regra so na
  posicao da barra e tamanho/cor/gap de cada um ficaram em
  regra propria, na ordem de sempre. Entre os pares nenhuma
  regra declara essas cinco propriedades para o botao da grade
  (icone e .beta-active miram filho/estado; folha e cartao sao
  os pais) e o .beta-more-wide com important segue vencendo.
  Os botoes nascem no capybara-beta.js sem classe Tailwind.
  Pinos de texto das Betas 161/166 atualizados para a forma
  agrupada.
- selo do menu e pilha de avisos (inline2): .menu-badge/
  #ui-toast-stack dividiam display/align-items/pointer-events;
  o comum virou uma regra so na posicao do selo e o resto de
  cada um ficou em regra propria, na ordem de sempre. O
  display:none do selo oculto (duas classes) e o important do
  inline1 vencem em qualquer ordem e nenhuma regra entre os
  pares mira a pilha (o z-index dela segue na regra propria,
  contagem da Beta 167 intacta).
- aviso e cartao do dialogo (inline2): .ui-toast/
  .ui-dialog-card dividiam largura/fundo/borda; o comum virou
  uma regra so na posicao do aviso e o resto de cada um ficou
  em regra propria, na ordem de sempre (border-left e
  ok/warn/error seguem depois da borda comum; entre os pares
  nada mira o cartao; os dois nascem no JS so com essa classe,
  o aviso com o tipo junto).

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1914 entradas identicas: zero adicionada,
zero removida, zero alterada. Aqui os vencedores tocados e
os concorrentes ficam pinnados, cada fatoracao e UMA regra
comum so e o conjunto de gemeas restantes e exatamente o
pinado.

Auditoria estrutural nova (300#300): ARIA/HTML que falha em
silencio (o navegador/leitor de tela ignora, sem erro nenhum),
no template, nos static/*.js e nas paginas legais:
- nome de atributo aria-* fora do vocabulario ARIA (typo em
  aria-label vira atributo desconhecido e o rotulo some),
  inclusive via setAttribute;
- role fora do vocabulario de papeis ARIA;
- valor fora do vocabulario de aria enumerado/booleano
  (hidden/pressed/expanded/selected/modal/atomic/busy,
  live, haspopup, current) e aria-value* nao numerico,
  progressbar com min >= max;
- referencia que nao resolve: aria-labelledby/-describedby/
  -controls/-owns/-activedescendant e label for= sempre
  apontam para id existente (HTML ou criado no JS); a unica
  referencia dinamica (tab-shop-${categoria}) tem o prefixo
  conferido contra os ids reais;
- tabindex positivo (quebra a ordem natural do Tab em
  silencio), em atributo, setAttribute ou .tabIndex =;
- svg inline decorativo sem aria-hidden (leitor de tela
  anuncia um grafico sem nome) ou role=img sem rotulo: os 2
  ultimos sem aria-hidden (mineral da avaliacao, cujo badge
  ja tem title com a categoria, e icone de gambitos dentro de
  span aria-hidden) ganharam o atributo nesta rodada, sem
  mudar o visual;
- img sem alt, link com esquema fora de relativo/http/https/
  mailto (javascript:/data:) e target=_blank sem rel=noopener.

Sem texto novo visivel, sem emoji, sem JS alterado alem dos
dois aria-hidden acima. A regra do toast de conexao em modo
foco segue byte a byte.

python tests/test_beta180_frontend.py
"""
import glob
import os
import re
from collections import defaultdict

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
legal = read('templates', 'index.html', 'legal', 'base.html')
inlines = re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S)
# Ordem de carga real no <head>: inline1, custom, (Tailwind/
# chessboardjs externos), inline2, beta.css por ultimo. A folha
# legal e pagina separada: so entra na auditoria, nao na cascata.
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
        (css, '#beta-bottom-nav button, .beta-more-grid button', 5),
        (inlines[1], '.menu-badge, #ui-toast-stack', 3),
        (inlines[1], '.ui-toast, .ui-dialog-card', 4)):
    regras = regras_com(texto, sel, ())
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao.
for texto, sel, corpo in (
        # A segunda regra raiz e a de font-size/padding pinada
        # pelas Betas 161/164 (declaracao anulada consciente).
        (css, '#beta-bottom-nav button',
         [[('min-height', '56px'), ('border-radius', '14px'),
           ('border', '1px solid transparent'), ('gap', '2px'),
           ('color', '#cbd5e1'), ('font-size', '.75rem'),
           ('background', 'transparent'), ('min-width', '0'),
           ('overflow-wrap', 'anywhere'), ('line-height', '1.05')],
          [('font-size', '.75rem'), ('padding', '2px')]]),
        (css, '.beta-more-grid button',
         [('min-height', '72px'), ('border-radius', '16px'),
          ('border', '1px solid rgba(246,240,223,.16)'),
          ('background', 'rgba(246,240,223,.05)'),
          ('color', '#e2e8f0'), ('font-size', '.78rem'),
          ('gap', '4px')]),
        (inlines[1], '.menu-badge',
         [('position', 'absolute'), ('top', '4px'),
          ('right', '4px'), ('min-width', '20px'),
          ('height', '20px'), ('padding', '0 5px'),
          ('border-radius', '999px'), ('background', '#dc2626'),
          ('color', '#fff'), ('font-size', '12px'),
          ('font-weight', '800'), ('line-height', '1'),
          ('justify-content', 'center'),
          ('box-shadow',
           '0 0 0 2px #0f172a, 0 0 10px rgba(220,38,38,.55)')]),
        (inlines[1], '#ui-toast-stack',
         [('position', 'fixed'), ('left', '0'), ('right', '0'),
          ('top', 'calc(env(safe-area-inset-top, 0px) + 10px)'),
          ('z-index', 'var(--z-ui-toasts)'),
          ('flex-direction', 'column'), ('gap', '8px'),
          ('padding', '0 12px')]),
        (inlines[1], '.ui-toast',
         [('pointer-events', 'auto'), ('display', 'flex'),
          ('align-items', 'flex-start'), ('gap', '10px'),
          ('padding', '12px 14px'), ('border-radius', '14px'),
          ('border-left', '4px solid #38bdf8'),
          ('color', '#e2e8f0'), ('font-size', '14px'),
          ('line-height', '1.4'),
          ('box-shadow', '0 12px 30px rgba(0,0,0,.45)'),
          ('animation', 'ui-toast-in .22s ease-out')]),
        (inlines[1], '.ui-dialog-card',
         [('max-height', '90vh'), ('overflow-y', 'auto'),
          ('border-radius', '18px'), ('padding', '18px'),
          ('box-shadow', '0 20px 50px rgba(0,0,0,.55)'),
          ('animation', 'ui-sheet-in .2s ease-out')])):
    esperado = corpo if corpo and isinstance(corpo[0], list) \
        else [corpo]
    check([decls(r[2]) for r in regras_com(texto, sel, ())]
          == esperado,
          'resto exato de %s na raiz' % sel)

RM = ('@media (prefers-reduced-motion: reduce)',)
for sel, prop, valor, ctx in (
        # Botoes: comum, resto e concorrentes.
        ('#beta-bottom-nav button', 'display', 'flex', ()),
        ('.beta-more-grid button', 'display', 'flex', ()),
        ('#beta-bottom-nav button', 'flex-direction', 'column', ()),
        ('.beta-more-grid button', 'flex-direction', 'column', ()),
        ('#beta-bottom-nav button', 'align-items', 'center', ()),
        ('.beta-more-grid button', 'align-items', 'center', ()),
        ('#beta-bottom-nav button', 'justify-content', 'center', ()),
        ('.beta-more-grid button', 'justify-content', 'center', ()),
        ('#beta-bottom-nav button', 'font-weight', '700', ()),
        ('.beta-more-grid button', 'font-weight', '700', ()),
        ('#beta-bottom-nav button', 'min-height', '56px', ()),
        ('.beta-more-grid button', 'min-height', '72px', ()),
        ('#beta-bottom-nav button', 'gap', '2px', ()),
        ('.beta-more-grid button', 'gap', '4px', ()),
        ('#beta-bottom-nav button', 'font-size', '.75rem', ()),
        ('.beta-more-grid button', 'font-size', '.78rem', ()),
        ('#beta-bottom-nav button', 'padding', '2px', ()),
        ('#beta-bottom-nav button', 'font-size', '.75rem',
         ('@media (max-width: 380px)',)),
        ('.beta-more-wide', 'flex-direction', 'row !important', ()),
        ('.beta-more-wide', 'min-height', '56px !important', ()),
        ('#beta-bottom-nav button.beta-active', 'background',
         'rgba(232, 174, 62, .16)', ()),
        # Selo/pilha: comum, resto e concorrente oculto.
        ('.menu-badge', 'display', 'flex', ()),
        ('#ui-toast-stack', 'display', 'flex', ()),
        ('.menu-badge', 'align-items', 'center', ()),
        ('#ui-toast-stack', 'align-items', 'center', ()),
        ('.menu-badge', 'pointer-events', 'none', ()),
        ('#ui-toast-stack', 'pointer-events', 'none', ()),
        ('.menu-badge', 'justify-content', 'center', ()),
        ('#ui-toast-stack', 'justify-content', None, ()),
        ('.menu-badge', 'position', 'absolute', ()),
        ('#ui-toast-stack', 'position', 'fixed', ()),
        ('#ui-toast-stack', 'flex-direction', 'column', ()),
        ('#ui-toast-stack', 'z-index', 'var(--z-ui-toasts)', ()),
        ('.menu-badge.hidden', 'display', 'none', ()),
        # Aviso/cartao: comum, resto e concorrentes.
        ('.ui-toast', 'width', '100%', ()),
        ('.ui-dialog-card', 'width', '100%', ()),
        ('.ui-toast', 'max-width', '420px', ()),
        ('.ui-dialog-card', 'max-width', '420px', ()),
        ('.ui-toast', 'background', '#0f172a', ()),
        ('.ui-dialog-card', 'background', '#0f172a', ()),
        ('.ui-toast', 'border', '1px solid #334155', ()),
        ('.ui-dialog-card', 'border', '1px solid #334155', ()),
        ('.ui-toast', 'border-left', '4px solid #38bdf8', ()),
        ('.ui-toast.ok', 'border-left-color', '#10b981', ()),
        ('.ui-toast', 'pointer-events', 'auto', ()),
        ('.ui-dialog-card', 'max-height', '90vh', ()),
        ('.ui-toast', 'animation', 'none', RM),
        ('.ui-dialog-card', 'animation', 'none', RM)):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: exatamente as pinadas pela Beta 179.
# Gemea nova fora desta lista = regressao.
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
        '#blocked-users-summary::-webkit-details-marker, '
        '#muted-users-summary::-webkit-details-marker',
        '.menu-badge.hidden, .ui-dialog.hidden, '
        '.ui-dialog-choices.hidden',
        # position/z-index: contagem de z-index Beta 167.
        '.skin-mini-board img', '.gift-stage',
        # Beta 181: resto position:relative das celulas.
        '.skin-mini-board > div, .skin-pair > div'],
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

# --- 2. Auditoria nova: ARIA/HTML que falha em silencio ----------
fontes_html = [tpl]
for caminho in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    with open(caminho, encoding='utf-8') as f:
        fontes_html.append(f.read())
for caminho in sorted(glob.glob(os.path.join(
        ROOT, 'templates', 'index.html', 'legal', '*.html'))):
    with open(caminho, encoding='utf-8') as f:
        fontes_html.append(f.read())
html = '\n'.join(fontes_html)

# Vocabulario ARIA: nome fora dele e atributo ignorado.
ARIA_CONHECIDOS = {
    'aria-activedescendant', 'aria-atomic', 'aria-autocomplete',
    'aria-busy', 'aria-checked', 'aria-colcount', 'aria-colindex',
    'aria-colspan', 'aria-controls', 'aria-current',
    'aria-describedby', 'aria-details', 'aria-disabled',
    'aria-dropeffect', 'aria-errormessage', 'aria-expanded',
    'aria-flowto', 'aria-grabbed', 'aria-haspopup', 'aria-hidden',
    'aria-invalid', 'aria-keyshortcuts', 'aria-label',
    'aria-labelledby', 'aria-level', 'aria-live', 'aria-modal',
    'aria-multiline', 'aria-multiselectable', 'aria-orientation',
    'aria-owns', 'aria-placeholder', 'aria-posinset',
    'aria-pressed', 'aria-readonly', 'aria-relevant',
    'aria-required', 'aria-roledescription', 'aria-rowcount',
    'aria-rowindex', 'aria-rowspan', 'aria-selected',
    'aria-setsize', 'aria-sort', 'aria-valuemax', 'aria-valuemin',
    'aria-valuenow', 'aria-valuetext'}
nomes_aria = re.findall(r'(?<![-\w])(aria-[a-z-]+)\s*=', html)
nomes_aria += re.findall(r"setAttribute\('(aria-[a-z-]+)'", html)
check(len(nomes_aria) >= 250
      and set(nomes_aria) <= ARIA_CONHECIDOS,
      'aria-* so do vocabulario (%d usos, fora: %s)'
      % (len(nomes_aria),
         sorted(set(nomes_aria) - ARIA_CONHECIDOS)))

PAPEIS = {
    'alert', 'alertdialog', 'application', 'article', 'banner',
    'button', 'cell', 'checkbox', 'columnheader', 'combobox',
    'complementary', 'contentinfo', 'definition', 'dialog',
    'directory', 'document', 'feed', 'figure', 'form', 'grid',
    'gridcell', 'group', 'heading', 'img', 'link', 'list',
    'listbox', 'listitem', 'log', 'main', 'marquee', 'math',
    'menu', 'menubar', 'menuitem', 'menuitemcheckbox',
    'menuitemradio', 'navigation', 'none', 'note', 'option',
    'presentation', 'progressbar', 'radio', 'radiogroup',
    'region', 'row', 'rowgroup', 'rowheader', 'scrollbar',
    'search', 'searchbox', 'separator', 'slider', 'spinbutton',
    'status', 'switch', 'tab', 'table', 'tablist', 'tabpanel',
    'term', 'textbox', 'timer', 'toolbar', 'tooltip', 'tree',
    'treegrid', 'treeitem'}
papeis = [t for v in re.findall(r'(?<![-\w])role="([^"]+)"', html)
          for t in v.split() if '${' not in t]
check(len(papeis) >= 90 and set(papeis) <= PAPEIS,
      'role so do vocabulario ARIA (%d usos, fora: %s)'
      % (len(papeis), sorted(set(papeis) - PAPEIS)))

# Valores enumerados/booleanos (literal; ${...} e dinamico do JS).
ENUM = {
    'aria-hidden': {'true', 'false'},
    'aria-pressed': {'true', 'false', 'mixed'},
    'aria-expanded': {'true', 'false'},
    'aria-selected': {'true', 'false'},
    'aria-modal': {'true', 'false'},
    'aria-atomic': {'true', 'false'},
    'aria-busy': {'true', 'false'},
    'aria-checked': {'true', 'false', 'mixed'},
    'aria-disabled': {'true', 'false'},
    'aria-live': {'polite', 'assertive', 'off'},
    'aria-haspopup': {'true', 'false', 'menu', 'listbox', 'tree',
                      'grid', 'dialog'},
    'aria-current': {'true', 'false', 'page', 'step', 'location',
                     'date', 'time'},
    'aria-orientation': {'horizontal', 'vertical'},
    'aria-sort': {'ascending', 'descending', 'none', 'other'},
    'aria-invalid': {'true', 'false', 'grammar', 'spelling'},
    'aria-autocomplete': {'inline', 'list', 'both', 'none'},
}
for attr, validos in sorted(ENUM.items()):
    valores = [v for v in re.findall(
        r'(?<![-\w])%s="([^"]+)"' % attr, html)
        # Ciclo 4: aria-pressed dinamico do Kids (bool -> true/false)
        if '${' not in v
        and v != "' + (state.freePiece === code) + '"]
    valores += re.findall(
        r"setAttribute\('%s',\s*'([^']+)'\)" % attr, html)
    check(set(valores) <= validos,
          '%s so valores validos (%s)'
          % (attr, sorted(set(valores) - validos)))
for attr in ('aria-valuemin', 'aria-valuemax', 'aria-valuenow'):
    valores = re.findall(r'(?<![-\w])%s="([^"]+)"' % attr, html)
    check(all(re.fullmatch(r'-?\d+(\.\d+)?', v) or v in ('${Math.round(barFrac * 100)}', '${pct}') for v in valores),  # Beta 345: pct=Math.round(...) na barra rd; ciclo 3: barra de missoes
          '%s sempre numerico (%s)' % (attr, valores))
barras = re.findall(r'<[^>]*role="progressbar"[^>]*>', html)
check(len(barras) >= 2 and all(
    float(re.search(r'aria-valuemin="([\d.-]+)"', b).group(1))
    < float(re.search(r'aria-valuemax="([\d.-]+)"', b).group(1))
    for b in barras),
    'progressbar com valuemin < valuemax (%d barras)' % len(barras))

# Referencias resolvem: id no HTML ou criado no JS.
ids_conhecidos = set(re.findall(r' id="([^"$]+)"', html))
ids_conhecidos |= set(re.findall(r"\.id = '([^']+)'", html))
ids_conhecidos |= set(re.findall(r'id=\\"([^"\\]+)\\"', html))
refs = []
for attr in ('aria-labelledby', 'aria-describedby', 'aria-controls',
             'aria-owns', 'aria-activedescendant'):
    for v in re.findall(r'(?<![-\w])%s="([^"]+)"' % attr, html):
        if '${' not in v:
            refs += v.split()
check(len(refs) >= 30 and set(refs) <= ids_conhecidos,
      'referencia aria-* sempre resolve (%d refs, orfas: %s)'
      % (len(refs), sorted(set(refs) - ids_conhecidos)))
# Referencia dinamica unica: prefixo casa ids reais (tab-shop-*).
dinamicas = re.findall(
    r"setAttribute\('aria-(?:labelledby|describedby|controls)',"
    r"\s*`([^`$]*)\$\{", html)
check(dinamicas == ['tab-shop-'] and sum(
    1 for i in ids_conhecidos if i.startswith('tab-shop-')) == 3,  # Beta 295: sem aba premium
    'referencia aria dinamica so tab-shop-${categoria} (%s)'
    % dinamicas)
fors = re.findall(r'<label\b[^>]*\bfor="([^"]+)"', html)
check(len(fors) >= 10 and set(fors) <= ids_conhecidos,
      'label for= sempre resolve (%d, orfos: %s)'
      % (len(fors), sorted(set(fors) - ids_conhecidos)))

# Tabindex positivo quebra a ordem natural do Tab.
tab_attr = re.findall(r'(?<![-\w])tabindex="([^"]+)"', html)
tab_set = re.findall(r"setAttribute\('tabindex',\s*'([^']+)'\)", html)
tab_prop = [n for rhs in re.findall(r'\.tabIndex = ([^;]+);', html)
            for n in re.findall(r'-?\d+', rhs)]
check(len(tab_attr) >= 10
      and set(tab_attr) | set(tab_set) | set(tab_prop)
      <= {'-1', '0'},
      'tabindex so -1/0 (atributo %s, setAttribute %s, '
      '.tabIndex %s)' % (sorted(set(tab_attr)), tab_set, tab_prop))

# Grafico: svg decorativo escondido ou img com rotulo; img com alt.
svgs = re.findall(r'<svg\b[^>]*>', html)
svg_ruins = [s for s in svgs
             if 'aria-hidden="true"' not in s
             and not ('role="img"' in s
                      and ('aria-label' in s
                           or 'aria-labelledby' in s))]
check(len(svgs) >= 35 and not svg_ruins,
      'svg inline sempre aria-hidden ou role=img rotulado '
      '(%d svgs, ruins: %s)' % (len(svgs), svg_ruins))
imgs = re.findall(r'<img\s[^>]*>', html)
check(len(imgs) >= 30
      and all('alt=' in i for i in imgs),
      'img sempre com alt (%d imgs, sem: %s)'
      % (len(imgs), [i[:80] for i in imgs if 'alt=' not in i]))
img_role = re.findall(r'<[^>]*role="img"[^>]*>', html)
check(img_role and all('aria-label' in t or 'aria-labelledby' in t
                       for t in img_role),
      'role=img sempre rotulado (%d)' % len(img_role))

# Links: esquema seguro e _blank sem acesso ao opener.
links = re.findall(r'<a\b[^>]*>', html)
hrefs = [re.search(r'href="([^"]*)"', l).group(1)
         for l in links if 'href="' in l]
check(len(links) >= 15 and all(
    h.startswith(('/', '#', 'http://', 'https://', 'mailto:',
                  'tel:')) or '${' in h for h in hrefs),
    'href so relativo/http/https/mailto/tel (%s)' % hrefs)
blank = [l for l in links if 'target="_blank"' in l]
check(len(blank) >= 5 and all(
    'rel="' in l and 'noopener' in
    re.search(r'rel="([^"]*)"', l).group(1).split()
    for l in blank),
    'target=_blank sempre rel=noopener (%d links)' % len(blank))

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
