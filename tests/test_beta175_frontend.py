"""Beta 175 (frente frontend): 300#292/#297 + 300#300.

Gemeas restantes sao todas pinadas por testes antigos (lista
travada abaixo); o lote desta rodada e fatoracao/redundancia
provada, cascata identica (561 -> 560 regras nas 4 fontes):

- beta.css: regra de margin-right dos icones de Conquistas/
  Missoes fora — repetia os 4px da regra geral .menu-icon
  logo acima e nenhuma outra regra declara margin-right para
  esses icones; o valor calculado segue 4px.
- beta.css: #replay-sheet e #replay-moves dividiam
  touch-action/overscroll; o comum virou uma regra so e o
  resto da folha ficou na regra seguinte (a lista de lances
  avulsa, depois do #replay-header, saiu).
- inline2: .skin-mini-board img (100%/100%/block) era gemeo
  do guia do tutorial; viraram uma regra so. O position/
  z-index das imagens de skin e do palco do presente segue
  em regras separadas: a contagem de usos de z-index e
  pinada pelo teste da Beta 167.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1918 -> 1916 entradas: zero adicionada,
zero alterada e as 2 removidas sao so as do margin-right
acima, cujo valor a regra geral .menu-icon garante. Aqui os
vencedores tocados ficam pinnados, cada fusao e UMA regra
so e o conjunto de gemeas restantes e exatamente o pinado.

Auditoria estrutural nova (300#300), classes ainda sem trava:
- pseudo-classe/elemento desconhecido (um pseudo invalido
  derruba a lista de seletores inteira em silencio), pseudo
  funcional sem parenteses (e vice-versa), pseudo-elemento
  fora do fim do seletor ou repetido;
- valor fora do vocabulario de propriedade enumerada
  (display/position/overflow/cursor/...: palavra errada e
  declaracao descartada em silencio);
- seletor de atributo malformado (tambem derruba a regra);
- getElementById/querySelector('#id') literal do JS inline
  e dos static/*.js sempre resolve: ID existe no HTML ou
  nasce no JS (.id = / id="..." em string);
- a folha das paginas legais (legal/base.html) entra na
  auditoria CSS como quinta fonte (nunca era auditada).

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta175_frontend.py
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


def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


# --- 1. Fusoes: uma regra so, gemeo avulso fora ---------------------
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40; Ciclo 4: CSS morto do tutorial/setas fora, animate-fade-in dentro; era 686) nas 4 fontes (achou %d)' % total)
for texto, sel in (
        (css, '#replay-sheet, #replay-moves'),):  # Ciclo 4: fusao do tutorial saiu com a tela morta
    check(len([r for r in regras_com(texto, sel) if r[0] == ()]) == 1,
          'fusao numa regra so: %s' % sel[:60])
# Avulsos que sairam (o resto de cada um segue na sua regra).
check(not regras_com(css, '#menu-achievements .menu-icon, '
                          '#menu-missions .menu-icon'),
      'regra redundante do margin-right fora')
check(not [r for r in regras_com(css, '#replay-moves')
           if decls(r[2]) == [('touch-action', 'pan-y'),
                               ('overscroll-behavior', 'contain')]],
      '#replay-moves avulso fora (comum na regra da folha)')
check(len(regras_com(inlines[1], '.gift-stage')) == 1,
      '.gift-stage segue separado (z-index pinado Beta 167)')
check([decls(r[2]) for r in regras_com(inlines[1],
                                        '.skin-mini-board img')]
      == [[('width', '100%'), ('height', '100%'),
           ('display', 'block')],
          [('position', 'relative'),
           ('z-index', 'var(--z-local)')]],
      '.skin-mini-board img: tamanho + position/z-index (sem tutorial)')
check([decls(r[2]) for r in regras_com(css, '#replay-sheet')
       if ('scroll-padding-top', '76px') in decls(r[2])] == [[
          ('-webkit-overflow-scrolling', 'touch'),
          ('scroll-padding-top', '76px'),
          ('scroll-padding-bottom', '84px')]],
      'resto do #replay-sheet intacto')
check(len(regras_com(inlines[1], '.skin-pair img')) == 1
      and decls(regras_com(inlines[1], '.skin-pair img')[0][2]) == [
          ('position', 'relative'), ('z-index', 'var(--z-local)'),
          ('height', '92%'), ('width', '92%'),
          ('object-fit', 'contain')],
      '.skin-pair img intacto')

for sel, prop, valor in (
        # O margin-right dos icones vem da regra geral.
        ('.menu-icon', 'margin-right', '4px'),
        ('#menu-achievements .menu-icon', 'margin-right', None),
        ('#replay-sheet', 'touch-action', 'pan-y'),
        ('#replay-sheet', 'overscroll-behavior', 'contain'),
        ('#replay-sheet', 'scroll-padding-top', '76px'),
        ('#replay-moves', 'touch-action', 'pan-y'),
        ('#replay-moves', 'overscroll-behavior', 'contain'),
        ('#replay-moves', 'position', 'relative'),
        ('.skin-mini-board img', 'position', 'relative'),
        ('.skin-mini-board img', 'z-index', 'var(--z-local)'),
        ('.skin-mini-board img', 'width', '100%'),
        ('.skin-mini-board img', 'height', '100%'),
        ('.skin-mini-board img', 'display', 'block'),
        ('.skin-pair img', 'position', 'relative'),
        ('.skin-pair img', 'z-index', 'var(--z-local)'),
        ('.skin-pair img', 'width', '92%'),
        ('.gift-stage', 'position', 'relative'),
        ('.gift-stage', 'z-index', 'var(--z-local)'),
        ('.tutorial-camargo .camargo-guide-svg', 'width', None),
        ('.tutorial-camargo .camargo-guide-svg', 'display',
         None),  # Ciclo 4: seletor morto fora
        # Concorrente posterior de mesmo valor segue intacto.
        ('.camargo-guide-svg', 'overflow', 'visible')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: so as pinadas por testes antigos. Fundir
# qualquer uma quebraria texto/contagem pinnados (custom
# summary/[role=button] Betas 153/162; reduced-motion contagem
# Beta 161 e textos Betas 152/170; .board-wrap e marcadores
# Beta 170; display/padding textos Betas 165/166; :active de
# Estudos Beta 171; setas contagem de z-index Beta 165;
# tablet Beta 163). Gemea nova fora desta lista = regressao.
RM = ('@media (prefers-reduced-motion: reduce)',)
M767 = ('@media (max-width: 767px)',)
TABLET = ('@media (min-width: 768px) and (max-width: 1023px)',)
PINADAS = {
    # Beta 321: folha pos-partida e botao com o mesmo corpo
    # sticky no desktop (mesma regra visual, de proposito).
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
                                # Beta 186: setas/amarelo/scale fundidos no beta.css (300#292).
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

# --- 2. Auditoria nova: pseudo, enumeradas, atributo ---------------
PSEUDO_CLASSE = {
    'root', 'empty', 'first-child', 'last-child', 'only-child',
    'first-of-type', 'last-of-type', 'only-of-type', 'hover',
    'focus', 'focus-visible', 'focus-within', 'active',
    'visited', 'link', 'any-link', 'target', 'enabled',
    'disabled', 'checked', 'required', 'optional', 'read-only',
    'read-write', 'placeholder-shown', 'valid', 'invalid',
    'user-valid', 'user-invalid', 'in-range', 'out-of-range',
    'default', 'indeterminate', 'autofill', 'fullscreen',
    'modal', 'open', 'defined', 'scope'}
PSEUDO_FUNCIONAL = {
    'nth-child', 'nth-last-child', 'nth-of-type',
    'nth-last-of-type', 'not', 'is', 'where', 'has', 'dir',
    'lang', 'host', 'host-context', 'slotted'}
PSEUDO_ELEMENTO = {
    'before', 'after', 'first-line', 'first-letter',
    'selection', 'marker', 'placeholder', 'backdrop',
    'file-selector-button', '-webkit-scrollbar',
    '-webkit-details-marker', '-webkit-slider-thumb',
    '-webkit-slider-runnable-track', '-moz-range-thumb'}
LEGADO = {'before', 'after', 'first-line', 'first-letter'}
GLOBAIS = {'inherit', 'initial', 'unset', 'revert', 'revert-layer'}
# Vocabulario das propriedades enumeradas (palavra fora dele e
# declaracao que o navegador descarta em silencio).
ENUM = {
    'display': {'none', 'block', 'inline', 'inline-block',
                'flex', 'inline-flex', 'grid', 'inline-grid',
                'contents', 'flow-root', 'table', 'table-row',
                '-webkit-box',  # Beta 345: line-clamp dos titulos
                'table-cell', 'list-item'},
    'position': {'static', 'relative', 'absolute', 'fixed',
                 'sticky'},
    'visibility': {'visible', 'hidden', 'collapse'},
    'overflow': {'visible', 'hidden', 'clip', 'scroll', 'auto'},
    'overflow-x': {'visible', 'hidden', 'clip', 'scroll',
                   'auto'},
    'overflow-y': {'visible', 'hidden', 'clip', 'scroll',
                   'auto'},
    'cursor': {'auto', 'default', 'pointer', 'move', 'text',
               'wait', 'help', 'not-allowed', 'grab', 'grabbing',
               'crosshair', 'none', 'zoom-in', 'zoom-out',
               'ew-resize', 'ns-resize', 'nesw-resize',
               'nwse-resize'},
    'text-align': {'left', 'right', 'center', 'justify',
                   'start', 'end'},
    'white-space': {'normal', 'nowrap', 'pre', 'pre-wrap',
                    'pre-line', 'break-spaces'},
    'flex-direction': {'row', 'row-reverse', 'column',
                       'column-reverse'},
    'flex-wrap': {'nowrap', 'wrap', 'wrap-reverse'},
    'justify-content': {'normal', 'center', 'start', 'end',
                        'flex-start', 'flex-end', 'left',
                        'right', 'space-between', 'space-around',
                        'space-evenly', 'stretch', 'safe',
                        'unsafe'},
    'align-items': {'normal', 'stretch', 'center', 'start',
                    'end', 'flex-start', 'flex-end',
                    'self-start', 'self-end', 'baseline',
                    'safe', 'unsafe'},
    'box-sizing': {'content-box', 'border-box'},
    'object-fit': {'fill', 'contain', 'cover', 'none',
                   'scale-down'},
    'pointer-events': {'auto', 'none'},
    'user-select': {'none', 'auto', 'text', 'all'},
    '-webkit-user-select': {'none', 'auto', 'text', 'all'},
    'touch-action': {'auto', 'none', 'pan-x', 'pan-y',
                     'pan-left', 'pan-right', 'pan-up',
                     'pan-down', 'pinch-zoom', 'manipulation'},
    'overscroll-behavior': {'auto', 'contain', 'none'},
    'scroll-behavior': {'auto', 'smooth'},
    'text-transform': {'none', 'capitalize', 'uppercase',
                       'lowercase', 'full-width'},
    'font-variant-numeric': {'normal', 'ordinal',
                             'slashed-zero', 'lining-nums',
                             'oldstyle-nums',
                             'proportional-nums', 'tabular-nums',
                             'diagonal-fractions',
                             'stacked-fractions'},
    'content-visibility': {'visible', 'auto', 'hidden'},
    'overflow-wrap': {'normal', 'anywhere', 'break-word'},
    'overflow-anchor': {'auto', 'none'},
    'scrollbar-width': {'auto', 'thin', 'none'},
    'transform-box': {'view-box', 'border-box', 'fill-box',
                      'stroke-box', 'content-box'},
    '-webkit-overflow-scrolling': {'auto', 'touch'},
    '-webkit-user-drag': {'auto', 'none', 'element'},
    'list-style': {'none', 'disc', 'circle', 'square',
                   'decimal', 'inside', 'outside'},
    'float': {'none', 'left', 'right'},
    'clear': {'none', 'left', 'right', 'both'},
}
ATRIBUTO = re.compile(
    r'\[\s*[a-zA-Z_][\w-]*\s*'
    r'(?:[~|^$*]?=\s*(?:"[^"]*"|\'[^\']*\'|[a-zA-Z_][\w-]*)'
    r'\s*[isIS]?\s*)?\]')

for nome, texto in fontes_audit:
    pseudo_ruim, enum_ruim, atributo_ruim = [], [], []
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for s in split_sel(sel):
            # Atributo: todo [...] precisa casar a gramatica.
            for trecho in re.findall(r'\[[^\]]*\]?', s):
                if not ATRIBUTO.fullmatch(trecho):
                    atributo_ruim.append((s, trecho))
            # Pseudo: fora de atributo/string.
            limpo = re.sub(r'\[[^\]]*\]', '', s)
            limpo = re.sub(r'"[^"]*"|\'[^\']*\'', '', limpo)
            limpo = re.sub(r'\\.', '', limpo)  # re-travado ciclo 3: escape CSS (hover\:bg-...) nao e pseudo
            achados = list(re.finditer(r'(::?)([a-zA-Z-][\w-]*)',
                                       limpo))
            elementos = [m for m in achados
                         if m.group(2) in PSEUDO_ELEMENTO]
            for m in achados:
                pontos, pseudo = m.group(1), m.group(2)
                depois = limpo[m.end():m.end() + 1]
                if pseudo in PSEUDO_ELEMENTO:
                    if pontos == ':' and pseudo not in LEGADO:
                        pseudo_ruim.append((s, pseudo))
                    # Pseudo-elemento fecha o seletor.
                    if limpo[m.end():].strip():
                        pseudo_ruim.append((s, pseudo + ' nao fecha'))
                elif pseudo in PSEUDO_FUNCIONAL:
                    if pontos != ':' or depois != '(':
                        pseudo_ruim.append((s, pseudo))
                elif pseudo in PSEUDO_CLASSE:
                    if pontos != ':' or depois == '(':
                        pseudo_ruim.append((s, pseudo))
                else:
                    pseudo_ruim.append((s, pseudo))
            if len(elementos) > 1:
                pseudo_ruim.append((s, 'dois pseudo-elementos'))
        for p, v in decls(body):
            if p not in ENUM:
                continue
            valor = v.replace('!important', '').strip()
            if 'var(' in valor or valor in GLOBAIS:
                continue
            if any(tok not in ENUM[p] for tok in valor.split()):
                enum_ruim.append((sel, p, v))
    check(not pseudo_ruim,
          '%s: pseudo conhecido, funcional com (), elemento '
          'no fim %s' % (nome, pseudo_ruim))
    check(not enum_ruim,
          '%s: valor enumerado no vocabulario %s'
          % (nome, enum_ruim))
    check(not atributo_ruim,
          '%s: seletor de atributo bem formado %s'
          % (nome, atributo_ruim))

# --- 3. Auditoria nova: ID do JS sempre resolve --------------------
ids_html = set(re.findall(r' id="([^"]+)"', tpl))
js_fontes = [('inline', '\n'.join(re.findall(
    r'<script(?![^>]*src)[^>]*>(.*?)</script>', tpl, re.S)))]
for arq in ('capybara-beta.js', 'capybara-studies.js',
            'capybara-gambits.js', 'capybara-puzzles.js'):
    js_fontes.append((arq, read('static', arq)))
js_todo = '\n'.join(texto for _nome, texto in js_fontes)
# IDs que nascem no JS: atribuicao direta ou string de HTML.
criados = set(re.findall(r"\.id\s*=\s*['\"]([\w-]+)", js_todo))
criados |= set(re.findall(r'id=\\?["\']([\w-]+)', js_todo))
total_refs = 0
for nome, texto in js_fontes:
    refs = set(re.findall(r"getElementById\(['\"]([\w-]+)['\"]\)",
                          texto))
    refs |= set(re.findall(
        r"querySelector(?:All)?\(['\"]#([\w-]+)", texto))
    total_refs += len(refs)
    check(not (refs - ids_html - criados),
          '%s: getElementById/querySelector resolve (%d refs, '
          'sem destino %s)'
          % (nome, len(refs), sorted(refs - ids_html - criados)))
check(total_refs > 300,
      'auditoria de ID cobre o JS (%d refs distintas somadas)'
      % total_refs)
check('beta-more-sheet' in criados,
      'sheet Mais nasce no JS (falso positivo vivo mantido)')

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
