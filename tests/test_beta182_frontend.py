"""Beta 182 (frente frontend): 300#292/#297 + 300#300.

Quatro fatoracoes de subconjunto comum no beta.css, cascata
identica (575 -> 578 regras nas 4 fontes, as 3 a mais sao os
restos; 1546 -> 1536 declaracoes textuais, 10 a menos):

- grades de Estudos e da loja: .study-themes/.study-gambit-list
  e #shop-items dividiam display grid + 2 colunas; o comum
  virou uma regra so na posicao das grades de Estudos e
  gap/margem ficaram so nelas (a loja mantem o gap das
  classes dela e o da media de celular). Entre as posicoes
  nenhuma regra mira #shop-items e as medias de tablet/
  desktop que mudam as colunas seguem depois das duas.
- termos e guia: #auth-screen #terms-label, .guide-panel-head
  e .guide-actions dividiam display flex + align-items
  center; o comum virou uma regra so na posicao do rotulo e
  o resto de cada um ficou em regra propria, na ordem de
  sempre. Os blocos do guia sao div de classe unica, sem
  classe utilitaria, e nenhuma regra entre as posicoes mira
  neles; o rotulo segue vencendo as classes dele pelo ID.
- camada e peca do tabuleiro: #board-piece-layer/.board-piece
  dividiam position absolute + pointer-events none; o comum
  virou uma regra so e z-index da camada e tamanho/selecao da
  peca ficaram em regra propria, na ordem de sempre (a peca
  em arrasto segue com z-index !important proprio).
- passo do guia e chip de variante: #guide-step/
  .gambit-variant-chip dividiam fonte/peso; o comum virou
  uma regra so na posicao do passo e a cor de cada um e o
  resto do chip ficaram em regra propria, na ordem de
  sempre. O chip e button de classe unica (classe vence
  regra generica de button em qualquer ordem) e nenhuma
  regra entre as posicoes mira nele.

Prova de cascata (feita na rodada, antes/depois com copias
em /tmp): mapa vencedor por (contexto, seletor, propriedade)
nas 4 fontes na ordem de carga, 1914 entradas identicas:
zero adicionada, zero removida, zero alterada. Aqui os
vencedores tocados e os concorrentes ficam pinnados, cada
fatoracao e UMA regra comum so e o conjunto de gemeas
restantes e exatamente o pinado (o mesmo da Beta 181).

Auditoria estrutural nova (300#300): referencia/valor que
falha em silencio III, diferente das Betas 175 (IDs de
getElementById), 177 (var/animation), 180 (refs ARIA) e
181 (HTML descartado):
- handler inline on*="funcao(...)" (template e HTML gerado
  nos static/*.js) sempre resolve para funcao definida
  (typo vira ReferenceError so no clique, sem erro antes);
- addEventListener com nome literal so de evento conhecido
  (typo registra ouvinte que nunca dispara, em silencio),
  incluindo os eventos do service worker;
- arquivo local referenciado existe no disco: src/href
  /static/... do template e das paginas legais, icones do
  manifest.webmanifest e precache do sw.js (404 silencioso
  quebra icone/offline sem erro na tela);
- cor hexadecimal so com 3/4/6/8 digitos e unidade de
  dimensao so do vocabulario CSS (valor invalido descarta
  a declaracao inteira em silencio);
- shorthand depois do proprio longhand na mesma regra e
  longhand morto silencioso (o shorthand sobrescreve);
- style="" inline: propriedade conhecida, sem repetir a
  mesma propriedade e sem shorthand apos longhand.

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta182_frontend.py
"""
import glob
import json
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
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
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
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
total_decls = sum(len(decls(r[2])) for _nome, texto in fontes
                  for r in parse(texto))
check(total_decls == 2384,  # Ciclo 9: +2 declaracoes moldura Sakura; Ciclo 8: +2 Junina
        # Beta 298: game-screen/pos-jogo  # Beta 297: rolagem rank  # Beta 290: idioma mobile + pos-jogo tablet + queda + Ouvir
      '2384 declaracoes (Beta 345: +550 redesign; antes 1834 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token faixa; Ciclo 6: -14 c/ max-h-40 borda/outline molduras fora +overlay; Ciclo 5: +z-ban/grade/botoes/selects/disabled -clip) textuais (Beta 298) (achou %d)' % total_decls)
for sel, n in (
        ('.study-themes, .study-gambit-list, #shop-items', 2),
        ('#auth-screen #terms-label, .guide-panel-head, '
         '.guide-actions', 2),
        ('#board-piece-layer, .board-piece', 2),
        ('#guide-step, .gambit-variant-chip', 2)):
    regras = regras_com(css, sel, ())
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao.
for sel, corpo in (
        ('.study-themes, .study-gambit-list',
         [('gap', '8px'), ('margin-top', '12px')]),
        ('#auth-screen #terms-label',
         [('gap', '8px'), ('width', '100%')]),
        ('.guide-panel-head',
         [('justify-content', 'space-between'), ('gap', '12px')]),
        ('.guide-actions',
         [('gap', '8px'), ('margin-top', '14px')]),
        ('#guide-step', [('color', '#fcd34d')]),
        ('.gambit-variant-chip',
         [('min-height', '44px'), ('padding', '6px 10px'),
          ('border-radius', '999px'), ('cursor', 'pointer'),
          ('border', '1px solid rgba(245,158,11,.5)'),
          ('background', 'rgba(120,53,15,.45)'),
          ('color', '#fde68a')])):
    check([decls(r[2]) for r in regras_com(css, sel, ())]
          == [corpo],
          'resto exato de %s na raiz' % sel)
# A loja nao tem mais regra raiz propria (so o comum e medias).
check(regras_com(css, '#shop-items', ()) == [],
      '#shop-items sem regra raiz propria (so comum/medias)')
# Camada/peca tem segunda regra raiz antiga: resto + ela, exatos.
check([decls(r[2]) for r in regras_com(css, '#board-piece-layer', ())]
      == [[('z-index', 'var(--z-board-pieces)')],
          [('inset', 'auto')]],
      'resto da camada + inset auto antigo, exatos')
check([decls(r[2]) for r in regras_com(css, '.board-piece', ())]
      == [[('width', '12.5%'), ('height', '12.5%'),
           ('-webkit-user-select', 'none'),
           ('user-select', 'none'),
           ('-webkit-user-drag', 'none'),
           ('will-change', 'transform')],
          [('display', 'block'), ('margin', '0'),
           ('padding', '0'), ('object-fit', 'contain'),
           ('object-position', 'center center'),
           ('transform-origin', 'center center')]],
      'resto da peca + regra antiga de centro, exatos')

M767 = ('@media (max-width: 767px)',)
M768 = ('@media (min-width: 768px)',)
TABLET = ('@media (min-width: 768px) and (max-width: 1023px)',)
DESKTOP = ('@media (min-width: 1024px)',)
for sel, prop, valor, ctx in (
        # Grades: comum, resto e medias concorrentes.
        ('.study-themes', 'display', 'grid', ()),
        ('.study-gambit-list', 'display', 'grid', ()),
        ('#shop-items', 'display', 'grid', ()),
        ('.study-themes', 'grid-template-columns',
         'repeat(2, minmax(0, 1fr))', ()),
        ('#shop-items', 'grid-template-columns',
         'repeat(2, minmax(0, 1fr))', ()),
        ('.study-themes', 'gap', '8px', ()),
        ('.study-gambit-list', 'margin-top', '12px', ()),
        ('#shop-items', 'gap', None, ()),
        ('#shop-items', 'margin-top', None, ()),
        ('#shop-items', 'gap', '.65rem', M767),
        ('.study-themes', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', M768),
        ('.study-gambit-list', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', M768),
        ('.study-themes', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', TABLET),
        ('#shop-items', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', TABLET),
        ('.study-themes', 'grid-template-columns',
         'repeat(5, minmax(0, 1fr))', DESKTOP),
        ('#shop-items', 'grid-template-columns',
         'repeat(4, minmax(0, 1fr))', DESKTOP),
        ('#shop-items > *', 'border-radius', '16px', ()),
        # Termos/guia: comum, resto e concorrentes.
        ('#auth-screen #terms-label', 'display', 'flex', ()),
        ('.guide-panel-head', 'display', 'flex', ()),
        ('.guide-actions', 'display', 'flex', ()),
        ('#auth-screen #terms-label', 'align-items', 'center', ()),
        ('.guide-panel-head', 'align-items', 'center', ()),
        ('.guide-actions', 'align-items', 'center', ()),
        ('#auth-screen #terms-label', 'gap', '8px', ()),
        ('#auth-screen #terms-label', 'width', '100%', ()),
        ('.guide-panel-head', 'justify-content',
         'space-between', ()),
        ('.guide-panel-head', 'gap', '12px', ()),
        ('.guide-actions', 'gap', '8px', ()),
        ('.guide-actions', 'margin-top', '14px', ()),
        ('.guide-actions button', 'min-height', '48px', ()),
        ('#auth-screen #terms-label span', 'min-width', '0', ()),
        ('#guide-panel', 'bottom', '24px', M768),
        # Camada/peca: comum, resto e concorrentes.
        ('#board-piece-layer', 'position', 'absolute', ()),
        ('.board-piece', 'position', 'absolute', ()),
        ('#board-piece-layer', 'pointer-events', 'none', ()),
        ('.board-piece', 'pointer-events', 'none', ()),
        ('#board-piece-layer', 'z-index',
         'var(--z-board-pieces)', ()),
        ('#board-piece-layer', 'inset', 'auto', ()),
        ('.board-piece', 'width', '12.5%', ()),
        ('.board-piece', 'display', 'block', ()),
        ('.board-piece-dragging', 'z-index',
         'var(--z-board-dragging) !important', ()),
        ('#board .legal-move-square::after', 'position',
         'absolute', ()),
        # Passo/chip: comum, resto e concorrentes.
        ('#guide-step', 'font-size', '.78rem', ()),
        ('.gambit-variant-chip', 'font-size', '.78rem', ()),
        ('#guide-step', 'font-weight', '800', ()),
        ('.gambit-variant-chip', 'font-weight', '800', ()),
        ('#guide-step', 'color', '#fcd34d', ()),
        ('.gambit-variant-chip', 'color', '#fde68a', ()),
        ('.gambit-variant-chip', 'min-height', '44px', ()),
        ('.gambit-variant-chip:active', 'transform',
         'scale(.97)', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: exatamente as pinadas pela Beta 181.
RM = ('@media (prefers-reduced-motion: reduce)',)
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

# --- 2. Auditoria nova: referencia/valor silencioso III ----------
js_textos = []
for caminho in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    with open(caminho, encoding='utf-8') as f:
        js_textos.append(f.read())
legais = []
for caminho in sorted(glob.glob(os.path.join(
        ROOT, 'templates', 'index.html', 'legal', '*.html'))):
    with open(caminho, encoding='utf-8') as f:
        legais.append(f.read())
codigo = tpl + '\n' + '\n'.join(js_textos)

# Handler inline sempre resolve para funcao definida.
definidas = set(re.findall(r'function\s+([A-Za-z_$][\w$]*)\s*\(',
                           codigo))
definidas |= set(re.findall(
    r'(?:window\.|var |let |const )([A-Za-z_$][\w$]*)\s*=\s*'
    r'(?:function|async|\(|[A-Za-z_$][\w$]*\s*=>)', codigo))
PALAVRAS = {'if', 'for', 'while', 'return', 'typeof', 'new',
            'switch', 'catch'}
handlers = [h for h in re.findall(
    r'on\w+=\\?["\']([A-Za-z_$][\w$]*)\s*\(', codigo)
    if h not in PALAVRAS]
orfaos = sorted(set(handlers) - definidas)
check(len(handlers) >= 290 and len(set(handlers)) >= 140
      and not orfaos,
      'handler inline sempre resolve (%d usos, %d funcoes, '
      'orfaos: %s)' % (len(handlers), len(set(handlers)), orfaos))

# addEventListener so com evento conhecido.
EVENTOS = {
    'click', 'dblclick', 'mousedown', 'mouseup', 'mousemove',
    'mouseover', 'mouseout', 'mouseenter', 'mouseleave',
    'pointerdown', 'pointerup', 'pointermove', 'pointercancel',
    'touchstart', 'touchmove', 'touchend', 'touchcancel',
    'keydown', 'keyup', 'keypress', 'input', 'change', 'submit',
    'focus', 'blur', 'focusin', 'focusout', 'scroll', 'resize',
    'load', 'error', 'DOMContentLoaded', 'beforeunload',
    'pagehide', 'pageshow', 'popstate', 'hashchange', 'online', 'controllerchange',  # Beta 295 SW (playlist removida na rodada 350)
    'offline', 'visibilitychange', 'orientationchange',
    'contextmenu', 'dragstart', 'dragover', 'drop', 'paste',
    'copy', 'cut', 'animationend', 'transitionend', 'message',
    'storage', 'install', 'activate', 'fetch', 'push', 'toggle',  # Ciclo 13: paineis adiados do clube
    'notificationclick', 'sync', 'periodicsync'}
eventos = re.findall(r"addEventListener\(\s*'([^']+)'", codigo)
check(len(eventos) >= 70 and set(eventos) <= EVENTOS,
      'addEventListener so evento conhecido (%d usos, ruins: %s)'
      % (len(eventos), sorted(set(eventos) - EVENTOS)))

# Arquivo local referenciado existe no disco.
refs = re.findall(r'(?:src|href)="(/static/[^"]+)"',
                  tpl + '\n'.join(legais))
manifest = json.loads(read('static', 'manifest.webmanifest'))
refs += [ic['src'] for ic in manifest.get('icons', [])]
refs += re.findall(r"['\"](/static/[^'\"]+)['\"]",
                   read('static', 'sw.js'))
refs = [r for r in refs if "'" not in r and '${' not in r]  # Beta 293: loader i18n dinamico; Ciclo 5: fallback /static/pieces/${piece}.svg
faltando = sorted({r for r in refs if not os.path.exists(
    os.path.join(ROOT, r.lstrip('/').split('?')[0]))})
check(len(refs) >= 30 and not faltando,
      'arquivo local referenciado existe (%d refs, faltando: %s)'
      % (len(refs), faltando))

# Hex e unidade so do vocabulario (nos valores, nao seletor).
valores = [v for _nome, texto in fontes
           for _ctx, _sel, body in parse(texto)
           for _p, v in decls(body)]
hexes = [h for v in valores
         for h in re.findall(r'#([0-9a-fA-F]+)\b', v)]
check(len(hexes) >= 150
      and all(len(h) in (3, 4, 6, 8) for h in hexes),
      'hex so com 3/4/6/8 digitos (%d cores, ruins: %s)'
      % (len(hexes),
         [h for h in hexes if len(h) not in (3, 4, 6, 8)]))
UNIDADES = {'px', '%', 'rem', 'em', 'vw', 'vh', 'svw', 'svh',
            'dvw', 'dvh', 'lvw', 'lvh', 'vmin', 'vmax', 'fr',
            'deg', 'rad', 'grad', 'turn', 's', 'ms', 'ch', 'ex',
            'cap', 'ic', 'lh', 'rlh', 'pt', 'pc', 'cm', 'mm',
            'in', 'q', 'dpi', 'dpcm', 'dppx', 'x'}
unidades = Counter()
for v in valores:
    limpo = re.sub(r'#[0-9a-fA-F]+', '', v)
    limpo = re.sub(r'var\(--[\w-]+\)', '', limpo)
    limpo = re.sub(r"'[^']*'|\"[^\"]*\"", '', limpo)
    unidades.update(re.findall(
        r'(?<![\w.-])-?\d+(?:\.\d+)?([a-zA-Z%]+)', limpo))
check(sum(unidades.values()) >= 850
      and set(unidades) <= UNIDADES,
      'unidade so do vocabulario CSS (%s)'
      % sorted(set(unidades) - UNIDADES))

# Shorthand apos o proprio longhand = longhand morto.
SHORTHAND = {
    'margin': {'margin-top', 'margin-right', 'margin-bottom',
               'margin-left', 'margin-inline', 'margin-block',
               'margin-inline-start', 'margin-inline-end'},
    'padding': {'padding-top', 'padding-right', 'padding-bottom',
                'padding-left', 'padding-inline',
                'padding-block'},
    'background': {'background-color', 'background-image',
                   'background-position', 'background-size',
                   'background-repeat', 'background-attachment'},
    'border': {'border-width', 'border-style', 'border-color',
               'border-top', 'border-right', 'border-bottom',
               'border-left'},
    'font': {'font-size', 'font-family', 'font-weight',
             'font-style', 'line-height'},
    'flex': {'flex-grow', 'flex-shrink', 'flex-basis'},
    'overflow': {'overflow-x', 'overflow-y'},
    'gap': {'row-gap', 'column-gap'},
    'inset': {'top', 'right', 'bottom', 'left'},
    'transition': {'transition-property', 'transition-duration',
                   'transition-timing-function',
                   'transition-delay'},
    'animation': {'animation-name', 'animation-duration',
                  'animation-timing-function',
                  'animation-delay'},
    'outline': {'outline-width', 'outline-style',
                'outline-color'},
}


def mortos(props):
    return [(p, q) for i, p in enumerate(props) if p in SHORTHAND
            for q in props[:i] if q in SHORTHAND[p]]


mortos_css = [(sel, m) for _nome, texto in fontes
              for _ctx, sel, body in parse(texto)
              for m in mortos([p for p, _v in decls(body)])]
check(not mortos_css,
      'nenhum shorthand apos longhand na regra (%s)'
      % mortos_css[:5])

# style="" inline: conhecida, sem repetir, sem longhand morto.
PROPS_INLINE = {
    'width', 'height', 'min-width', 'min-height', 'max-width',
    'max-height', 'padding', 'padding-bottom', 'padding-top',
    'margin', 'margin-top', 'margin-right', 'margin-bottom',
    'margin-left', 'position', 'inset', 'top', 'right', 'bottom',
    'left', 'z-index', 'pointer-events', 'display', 'flex',
    'flex-shrink', 'flex-grow', 'aspect-ratio', 'border',
    'border-radius', 'background', 'background-color', 'background-image',
    'background-size', 'background-position', 'color',  # Beta 294: capa
    'vertical-align', 'filter', 'transform', 'opacity',
    'overflow', 'text-align', 'font-size', 'font-weight',
    'box-shadow', 'line-height', 'cursor', 'unicode-bidi'}  # ciclo 3: banimento; Ciclo 5: preco duplo isolado em RTL
estilos = re.findall(r' style="([^"]*)"', tpl + '\n'.join(legais))
problemas = []
for estilo in estilos:
    props = [p for p, _v in decls(estilo)]
    if set(props) - PROPS_INLINE:
        problemas.append(('desconhecida', estilo))
    if len(props) != len(set(props)):
        problemas.append(('repetida', estilo))
    if mortos(props):
        problemas.append(('longhand morto', estilo))
check(len(estilos) >= 10 and not problemas,
      'style inline conhecido/sem repetir (%d usos, %s)'
      % (len(estilos), problemas[:3]))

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
