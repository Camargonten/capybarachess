"""Beta 179 (frente frontend): 300#292/#297 + 300#300.

Gemeas de corpo identico restantes seguem pinadas (mesma lista
da Beta 178); o lote desta rodada e fatoracao do subconjunto
comum de tres grupos do beta.css, cascata identica (566 -> 569
regras nas 4 fontes, as 3 a mais sao os restos; 1581 -> 1572
declaracoes textuais, 9 a menos):

- icones do menu/cabecalho: .menu-icon/.header-icon dividiam
  width/height/display (18px/inline-block); o comum virou uma
  regra so na posicao do menu e flex/alinhamento/margem (menu)
  e alinhamento (cabecalho) ficaram em regra propria, na ordem
  de sempre. Nenhuma outra regra mira essas classes e os SVG
  so carregam essa classe (sem Tailwind concorrente).
- guia Camargo: as quatro partes animadas (.camargo-upper/
  -eyes/-arm-point/-spark) dividiam transform-box: fill-box;
  o comum virou uma regra so e origem/animacao de cada parte
  ficaram em regra propria, na ordem de sempre. O grupo de
  reduced-motion (animation: none) nao foi tocado.
- promocao dos Estudos: .study-promotion-piece/-cancel
  dividiam color/font-weight/cursor; o comum virou uma regra
  so na posicao da peca e o resto de cada botao ficou em regra
  propria, na ordem de sempre (img e hover/focus-visible da
  peca entre elas nao declaram essas tres propriedades; os
  botoes nascem no studies.js so com essa classe).

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1914 entradas identicas: zero adicionada,
zero removida, zero alterada. Aqui os vencedores tocados e
os concorrentes ficam pinnados, cada fatoracao e UMA regra
comum so e o conjunto de gemeas restantes e exatamente o
pinado.

Auditoria estrutural nova (300#300): propriedade "orfa", que
so funciona com uma companheira no mesmo seletor e falha em
silencio sem ela (o navegador ignora, sem erro nenhum):
- position: sticky sem top/bottom/left/right/inset nunca
  gruda; offset/inset e z-index sem position != static sao
  ignorados (excecoes exatas pinadas: menus/painel com
  absolute/fixed do Tailwind, .board-piece-dragging sobre a
  peca ja absolute, toast em foco sobre o #connection-toast
  fixed e os botoes de iniciar, static de proposito desde a
  Beta 165 com bottom/z-index mantidos conscientemente);
- gap/align/justify/flex-direction/flex-wrap/grid-template
  sem display flex/grid no mesmo seletor nao fazem nada
  (excecoes exatas: display vem do Tailwind no elemento, da
  classe .grid ou de outro seletor que casa o mesmo no);
- transform-origin/transform-box sem transform/animation
  no mesmo seletor (excecoes exatas: transform vem do JS ou
  a animacao vem de seletor irmao de estado);
- animation-*/transition-* sem o shorthand no mesmo seletor
  (excecoes exatas: o mata-animacao universal de
  reduced-motion/sem-animacoes, que e intencional).
Excecao nova, ou uma pinada sumir, quebra o teste para a
decisao ser consciente. As justificativas das excecoes de
Tailwind/posicao sao conferidas no HTML/regra base abaixo.

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta179_frontend.py
"""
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
fontes_audit = fontes + [('legal',
                          re.findall(r'<style[^>]*>(.*?)</style>',
                                     legal, re.S)[0])]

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
for sel, n in (
        ('.menu-icon, .header-icon', 3),
        ('.camargo-guide-svg .camargo-upper, '
         '.camargo-guide-svg .camargo-eyes, '
         '.camargo-guide-svg .camargo-arm-point, '
         '.camargo-guide-svg .camargo-spark', 1),
        ('.study-promotion-piece, .study-promotion-cancel', 3)):
    regras = regras_com(css, sel, ())
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao.
for sel, corpo in (
        ('.menu-icon',
         [('flex', '0 0 auto'), ('vertical-align', '-4px'),
          ('margin-right', '4px')]),
        ('.header-icon', [('vertical-align', 'middle')]),
        ('.camargo-guide-svg .camargo-upper',
         [('transform-origin', '50% 100%'),
          ('animation', 'camargo-bob 2.4s ease-in-out infinite')]),
        ('.camargo-guide-svg .camargo-eyes',
         [('transform-origin', '50% 50%'),
          ('animation', 'camargo-blink 4.6s ease-in-out infinite')]),
        ('.camargo-guide-svg .camargo-arm-point',
         [('transform-origin', '8% 88%'),
          ('animation',
           'camargo-point 1.8s ease-in-out infinite alternate')]),
        ('.camargo-guide-svg .camargo-spark',
         [('transform-origin', '50% 50%'),
          ('animation',
           'camargo-spark 1.8s ease-in-out infinite alternate')]),
        ('.study-promotion-piece',
         [('min-height', '64px'), ('display', 'flex'),
          ('flex-direction', 'column'), ('align-items', 'center'),
          ('justify-content', 'center'), ('gap', '2px'),
          ('border-radius', '14px'),
          ('border', '1px solid rgba(148, 163, 184, .35)'),
          ('background', 'rgba(15, 23, 42, .85)'),
          ('font-size', '.78rem'),
          ('text-transform', 'capitalize')]),
        ('.study-promotion-cancel',
         [('width', '100%'), ('min-height', '44px'),
          ('margin-top', '12px'), ('border-radius', '12px'),
          ('border', '1px solid rgba(148, 163, 184, .4)'),
          ('background', 'rgba(30, 41, 59, .9)')])):
    check([decls(r[2]) for r in regras_com(css, sel, ())]
          == [corpo],
          'resto exato de %s na raiz' % sel)

RM = ('@media (prefers-reduced-motion: reduce)',)
for sel, prop, valor, ctx in (
        # Icones: comum e resto.
        ('.menu-icon', 'width', '18px', ()),
        ('.header-icon', 'width', '18px', ()),
        ('.menu-icon', 'height', '18px', ()),
        ('.header-icon', 'height', '18px', ()),
        ('.menu-icon', 'display', 'inline-block', ()),
        ('.header-icon', 'display', 'inline-block', ()),
        ('.menu-icon', 'vertical-align', '-4px', ()),
        ('.header-icon', 'vertical-align', 'middle', ()),
        ('.menu-icon', 'margin-right', '4px', ()),
        ('.header-icon', 'margin-right', None, ()),
        # Camargo: comum, origem/animacao e reduced-motion.
        ('.camargo-guide-svg .camargo-upper', 'transform-box',
         'fill-box', ()),
        ('.camargo-guide-svg .camargo-eyes', 'transform-box',
         'fill-box', ()),
        ('.camargo-guide-svg .camargo-arm-point', 'transform-box',
         'fill-box', ()),
        ('.camargo-guide-svg .camargo-spark', 'transform-box',
         'fill-box', ()),
        ('.camargo-guide-svg .camargo-upper', 'transform-origin',
         '50% 100%', ()),
        ('.camargo-guide-svg .camargo-eyes', 'animation',
         'camargo-blink 4.6s ease-in-out infinite', ()),
        ('.camargo-guide-svg .camargo-spark', 'animation',
         'none', RM),
        # Promocao: comum, resto e concorrentes.
        ('.study-promotion-piece', 'color', '#e2e8f0', ()),
        ('.study-promotion-cancel', 'color', '#e2e8f0', ()),
        ('.study-promotion-piece', 'font-weight', '700', ()),
        ('.study-promotion-cancel', 'font-weight', '700', ()),
        ('.study-promotion-piece', 'cursor', 'pointer', ()),
        ('.study-promotion-cancel', 'cursor', 'pointer', ()),
        ('.study-promotion-piece', 'min-height', '64px', ()),
        ('.study-promotion-cancel', 'min-height', '44px', ()),
        ('.study-promotion-piece', 'font-size', '.78rem', ()),
        ('.study-promotion-cancel', 'font-size', None, ()),
        ('.study-promotion-piece:hover', 'border-color',
         '#f59e0b', ()),
        ('.study-promotion-overlay', 'z-index',
         'var(--z-study-promotion)', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: exatamente as pinadas pela Beta 178.
# Gemea nova fora desta lista = regressao.
RM = ('@media (prefers-reduced-motion: reduce)',)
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
        ],  # Beta 294: premium reduced-motion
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

# --- 2. Auditoria nova: propriedade orfa (sem companheira) --------
# Por seletor exato, juntando todas as fontes/contextos: a
# companheira pode morar em outra regra do mesmo seletor.
por_seletor = defaultdict(list)
for nome, texto in fontes_audit:
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for s in split_sel(sel):
            por_seletor[s].extend(decls(body))


def valores(sel, prop):
    return [v for p, v in por_seletor[sel] if p == prop]


def props(sel):
    return {p for p, _v in por_seletor[sel]}


def posicionado(sel):
    return any(v != 'static' for v in valores(sel, 'position'))


# Sticky sem limiar nunca gruda.
sticky = {s for s in por_seletor if 'sticky' in valores(s, 'position')}
sticky_orfao = {s for s in sticky
                if not props(s) & {'top', 'bottom', 'left',
                                   'right', 'inset'}}
check(sticky and not sticky_orfao,
      'sticky sempre com limiar (%d usos, orfaos %s)'
      % (len(sticky), sorted(sticky_orfao)))

# z-index/offset sem position != static sao ignorados.
EXC_Z = {'.z-50',  # Ciclo 7: utilitaria, fixed no mesmo elemento
         '#btn-start-bot', '#btn-start-game-flow', '#color-menu',
         '#lobby-language-menu', '#notifications-panel',
         '#time-menu', '.board-piece-dragging'}
com_z = {s for s in por_seletor if valores(s, 'z-index')}
check({s for s in com_z if not posicionado(s)} == EXC_Z,
      'z-index sem position so nas excecoes pinadas (%s)'
      % sorted({s for s in com_z if not posicionado(s)} ^ EXC_Z))
EXC_OFFSET = {'.top-3',  # Ciclo 7: utilitaria, fixed no mesmo elemento
              '#btn-start-bot', '#btn-start-game-flow',
              'body.beta-focus #connection-toast',
              # Beta 292: picker-menu-up (base absoluta via Tailwind)
              '#auth-language-menu.picker-menu-up',
              '#color-menu.picker-menu-up',
              '#lobby-language-menu.picker-menu-up',
              '#time-menu.picker-menu-up'}
com_offset = {s for s in por_seletor
              if props(s) & {'top', 'right', 'bottom', 'left',
                             'inset'}}
check({s for s in com_offset if not posicionado(s)} == EXC_OFFSET,
      'offset/inset sem position so nas excecoes pinadas (%s)'
      % sorted({s for s in com_offset if not posicionado(s)}
               ^ EXC_OFFSET))
# Justificativas: Tailwind posiciona os menus/painel, a peca
# arrastada e o toast ja sao posicionados pela regra base.
for ident, classe in (('color-menu', 'absolute'),
                      ('time-menu', 'absolute'),
                      ('lobby-language-menu', 'absolute'),
                      ('notifications-panel', 'fixed')):
    m = re.search(r'id="%s"[^>]*class="([^"]*)"' % ident, tpl)
    check(m is not None and classe in m.group(1).split(),
          '#%s posicionado pelo Tailwind (%s)' % (ident, classe))
check(vencedor('.board-piece', 'position') == 'absolute',
      '.board-piece-dragging sobre peca absolute')
check(vencedor('#connection-toast', 'position') == 'fixed',
      'toast em foco sobre #connection-toast fixed')
check(vencedor('#btn-start-bot', 'position') == 'static'
      and vencedor('#btn-start-game-flow', 'position') == 'static',
      'botoes de iniciar static de proposito (Beta 165)')

# Container flex/grid: gap/alinhamento/direcao/template sem
# display flex/grid no mesmo seletor nao fazem nada.
CONTAINER = {'gap', 'row-gap', 'column-gap', 'align-items',
             'align-content', 'justify-content', 'justify-items',
             'flex-direction', 'flex-wrap',
             'grid-template-columns', 'grid-template-rows'}
EXC_CONTAINER = {'#bots-area', '#config-screen',
                 # re-travado ciclo 3: .beta-empty--inline herda display de .beta-empty;
                 # grade de stickers e .grid do Tailwind
                 '.beta-empty--inline', '.grid[id^="sticker-panel-"]',
                 '#friends-screen .grid[id^="sticker-panel-"]',
                 '#friends-screen .grid', '#game-screen',
                 '#lobby-header-card',  # Ciclo 5: #in-game-controls ganhou display:grid, saiu da excecao
                 '#lobby-header-card > div:last-child',
                 '#lobby-screen', '#play-area', '.beta-more-wide',
                 # Beta 345: display da classe base (.rd-medal/.rd-shelf)
                 # ou do Tailwind (.rd-titles-grid.grid no HTML)
                 '.rd-medal--diploma', '.rd-titles-grid',
                 '.rd-shelf:has(.rd-niche:nth-child(4))',
                 'body.p-4'}
com_container = {s for s in por_seletor if props(s) & CONTAINER}
sem_display = {s for s in com_container
               if not set(valores(s, 'display'))
               & {'flex', 'inline-flex', 'grid', 'inline-grid'}}
check(sem_display == EXC_CONTAINER,
      'propriedade de container sem display so nas excecoes '
      'pinadas (%s)' % sorted(sem_display ^ EXC_CONTAINER))
# Justificativas: display flex do Tailwind no proprio elemento.
for ident in ('bots-area', 'config-screen', 'game-screen',
              'in-game-controls', 'lobby-header-card',
              'lobby-screen', 'play-area'):
    m = re.search(r'id="%s"[^>]*class="([^"]*)"' % ident, tpl)
    check(m is not None and 'flex' in m.group(1).split(),
          '#%s e flex pelo Tailwind' % ident)
check('class="bg-slate-900' in tpl and ' p-4 flex ' in tpl,
      'body.p-4 e flex pelo Tailwind')
check(vencedor('.beta-more-grid button', 'display') == 'flex',
      '.beta-more-wide e botao flex da grade Mais')

# Origem de transform sem transform/animation no seletor.
EXC_ORIGEM = {'#guide-capy.guide-walking .camargo-leg',
              '.beta-mission-bar > span',  # re-travado ciclo 3: transform inline scaleX no JS
              '.board-piece', '.gift-lid'}  # Ciclo 4: .board-arrow morta fora
com_origem = {s for s in por_seletor
              if props(s) & {'transform-origin', 'transform-box'}}
sem_transform = {s for s in com_origem
                 if not props(s) & {'transform', 'animation'}}
check(sem_transform == EXC_ORIGEM,
      'transform-origin/box sem transform/animation so nas '
      'excecoes pinadas (%s)' % sorted(sem_transform ^ EXC_ORIGEM))

# Subpropriedade de animation/transition sem o shorthand.
EXC_SUB = {'*', '*::after', '*::before',
           'body.capybara-no-animations *',
           'body.capybara-no-animations *::after',
           'body.capybara-no-animations *::before'}
for prefixo in ('animation', 'transition'):
    com_sub = {s for s in por_seletor
               if any(p.startswith(prefixo + '-')
                      for p in props(s))}
    sem_shorthand = {s for s in com_sub
                     if prefixo not in props(s)}
    check(sem_shorthand == EXC_SUB,
          '%s-* sem %s so no mata-animacao universal (%s)'
          % (prefixo, prefixo, sorted(sem_shorthand ^ EXC_SUB)))
check(len(com_z) >= 30 and len(com_container) >= 40
      and len(com_offset) >= 35,
      'auditoria orfa cobre as fontes (z %d, container %d, '
      'offset %d)' % (len(com_z), len(com_container),
                      len(com_offset)))

# Seguranca intacta: nenhum JS alterado nesta frente.
check(tpl.count('escapeHtml(') > 200,
      'escapeHtml presente (%d usos)' % tpl.count('escapeHtml('))
ids_lista = re.findall(r' id="([^"]+)"', tpl)
check(len(ids_lista) == len(set(ids_lista)),
      'sem IDs duplicados no index.html')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
