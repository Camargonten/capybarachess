"""Beta 176 (frente frontend): 300#292/#297 + 300#300.

Gemeas de corpo identico restantes seguem pinadas (lista
travada abaixo, igual a da Beta 175 mais o par novo do
rating); o lote desta rodada e fatoracao do subconjunto
comum provada, cascata identica (560 -> 563 regras nas 4
fontes, 26 declaracoes textuais a menos):

- beta.css: .bot-card-name/.bot-card-rating dividiam 6
  declaracoes; o comum virou uma regra so e peso/cor de
  cada um ficaram em regra propria logo depois (sem
  declaracao anulada, auditorias 165/168). Pinos de texto
  da Beta 161 atualizados para a forma agrupada (12px).
- beta.css: .study-theme-card/.study-gambit-card dividiam
  10 declaracoes; o comum ficou na posicao do tema e
  altura/padding/alinhamento de cada um em regra propria
  (a do gambito na posicao de sempre). Os dois sao button de
  classe unica (studies.js); nenhuma regra entre os pares
  mira o cartao de gambito com essas propriedades e as
  genericas de button/* tem especificidade menor.
- beta.css: as tres setas SVG (#study-arrow, #gambit-arrow,
  .board-arrow-svg) dividiam position/inset/largura/altura/
  pointer-events; o comum virou uma regra so na posicao da
  seta de Estudos. O z-index de cada seta segue em regra
  propria na posicao de sempre (mapa da Beta 167 intacto,
  as duas seguem gemeas pinadas) e o overflow visible segue
  so na seta do tabuleiro (nas outras o padrao do SVG e
  hidden). ID vence classe/elemento em qualquer ordem e
  .board-arrow-svg so aparece nessas regras.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1916 entradas identicas: zero
adicionada, zero removida, zero alterada. Aqui os
vencedores tocados ficam pinnados, cada fatoracao e UMA
regra comum so e o conjunto de gemeas restantes e
exatamente o pinado (o par novo .bot-card-rating x small
dos cartoes fica: o texto do small e pinado pela Beta 171).

Auditoria estrutural nova (300#300), classes ainda sem
trava (erro de digitacao que o navegador descarta ou que
nunca casa, em silencio):
- @media: feature conhecida, valor de orientation/
  prefers-reduced-motion no vocabulario e feature de
  dimensao sempre com unidade de comprimento;
- unidade de dimensao conhecida em toda declaracao
  (pxx/remm derrubaria a declaracao em silencio);
- funcao de transform/filter/backdrop-filter conhecida;
- env() so com nome safe-area conhecido;
- combinador de seletor bem formado (nada de >>, nem
  combinador no inicio/fim);
- atributo style="" do HTML: propriedade conhecida, sem
  propriedade repetida e valor nao vazio (nunca auditado);
- JS escrevendo el.style.<prop>: propriedade camelCase
  conhecida (typo em style vira no-op silencioso).

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta176_frontend.py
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


# --- 1. Fatoracoes: comum numa regra so, resto na sua ---------------
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 321: folha visivel/fixa pos-partida + timeout fixo) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
for sel in ('.bot-card-name, .bot-card-rating',
            '.study-theme-card, .study-gambit-card',
            '#study-arrow, #gambit-arrow, .board-arrow-svg'):
    check(len([r for r in regras_com(css, sel) if r[0] == ()]) == 1,
          'comum numa regra so: %s' % sel)
# Restos exatos de cada fatoracao.
for sel, corpo in (
        ('.bot-card-name', [('font-weight', '800')]),
        ('.bot-card-rating, .study-theme-card small, '
         '.study-gambit-card small',  # Beta 186: fundida (300#292)
         [('color', '#fcd34d'), ('font-weight', '700')]),
        ('.study-theme-card', [('min-height', '76px')]),
        ('.study-gambit-card',
         [('min-height', '92px'), ('padding', '10px 8px'),
          ('text-align', 'center')]),
        ('#study-arrow, #gambit-arrow',  # Beta 186: fundida (300#292)
         [('z-index', 'var(--z-analysis-arrows)')]),
        ('.board-arrow-svg', [('overflow', 'visible')])):
    check([decls(r[2]) for r in regras_com(css, sel)
           if r[0] == ()] == [corpo],
          'resto exato de %s' % sel)
check(len(decls(regras_com(
    css, '.study-theme-card, .study-gambit-card')[0][2])) == 2
    and len(decls(regras_com(
        css, '.bot-card-name, .bot-card-rating')[0][2])) == 6
    and len(decls(regras_com(
        css, '#study-arrow, #gambit-arrow, .board-arrow-svg')
        [0][2])) == 3,
    'resto dos cartoes 2 (Beta 181), comum do bot 6 e resto das setas 3 (Beta 183: largura/altura no comum dos tabuleiros)')

for sel, prop, valor in (
        # Nome/rating do bot: peso e cor de cada um.
        ('.bot-card-name', 'font-weight', '800'),
        ('.bot-card-name', 'font-size', '12px'),
        ('.bot-card-name', 'color', None),
        ('.bot-card-rating', 'font-weight', '700'),
        ('.bot-card-rating', 'color', '#fcd34d'),
        ('.bot-card-rating', 'font-size', '12px'),
        ('.bot-card-rating', 'line-height', '1.15'),
        # Cartoes: altura de cada um e comum igual.
        ('.study-theme-card', 'min-height', '76px'),
        ('.study-gambit-card', 'min-height', '92px'),
        ('.study-gambit-card', 'padding', '10px 8px'),
        ('.study-gambit-card', 'text-align', 'center'),
        ('.study-theme-card', 'display', 'flex'),
        ('.study-gambit-card', 'display', 'flex'),
        ('.study-gambit-card', 'background', 'rgba(2,6,23,.72)'),
        ('.study-gambit-card', 'cursor', 'pointer'),
        # Concorrentes dos cartoes intactos.
        ('.study-gambit-card .gambit-side', 'color', '#94a3b8'),
        ('.study-theme-card small', 'color', '#fcd34d'),
        # Setas: comum, z-index e overflow de cada uma.
        ('#study-arrow', 'position', 'absolute'),
        ('#gambit-arrow', 'position', 'absolute'),
        ('.board-arrow-svg', 'position', 'absolute'),
        ('#study-arrow', 'z-index', 'var(--z-analysis-arrows)'),
        ('#gambit-arrow', 'z-index', 'var(--z-analysis-arrows)'),
        ('.board-arrow-svg', 'z-index', None),
        ('.board-arrow-svg', 'overflow', 'visible'),
        ('#study-arrow', 'overflow', None),
        ('#gambit-arrow', 'overflow', None),
        ('#gambit-arrow', 'pointer-events', 'none'),
        ('.board-arrow-svg', 'width', '100%')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: as pinadas por testes antigos (mesma lista
# da Beta 175) mais o par novo .bot-card-rating x small dos
# cartoes, cujo texto e pinado pela Beta 171. Gemea nova fora
# desta lista = regressao.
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
                                # Par novo desta rodada: small pinado pela Beta 171.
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

# --- 2. Auditoria nova: media, unidade, funcao, env, combinador ----
FEATURES = {
    'min-width', 'max-width', 'min-height', 'max-height',
    'width', 'height', 'orientation', 'prefers-reduced-motion',
    'prefers-color-scheme', 'hover', 'pointer', 'any-hover',
    'any-pointer', 'aspect-ratio', 'min-aspect-ratio',
    'max-aspect-ratio', 'resolution', 'min-resolution',
    'max-resolution', 'display-mode', 'forced-colors',
    'prefers-contrast', 'update', 'color-gamut'}
DIMENSAO = {'min-width', 'max-width', 'min-height', 'max-height',
            'width', 'height'}
VALORES_FEATURE = {
    'orientation': {'landscape', 'portrait'},
    'prefers-reduced-motion': {'reduce', 'no-preference'},
    'prefers-color-scheme': {'light', 'dark'},
    'hover': {'hover', 'none'}, 'any-hover': {'hover', 'none'},
    'pointer': {'fine', 'coarse', 'none'},
    'any-pointer': {'fine', 'coarse', 'none'}}
UNIDADES = {
    'px', 'rem', 'em', '%', 'vh', 'vw', 'dvh', 'svh', 'lvh',
    'dvw', 'svw', 'lvw', 'vmin', 'vmax', 'dvmin', 'dvmax',
    's', 'ms', 'deg', 'rad', 'grad', 'turn', 'fr', 'ch', 'ex',
    'cap', 'ic', 'lh', 'rlh', 'cm', 'mm', 'in', 'pt', 'pc', 'q',
    'cqw', 'cqh', 'cqi', 'cqb', 'cqmin', 'cqmax', 'dpi', 'dpcm',
    'dppx', 'x', 'hz', 'khz'}
FUNCOES_TRANSFORM = {
    'translate', 'translatex', 'translatey', 'translatez',
    'translate3d', 'scale', 'scalex', 'scaley', 'scalez',
    'scale3d', 'rotate', 'rotatex', 'rotatey', 'rotatez',
    'rotate3d', 'skew', 'skewx', 'skewy', 'matrix', 'matrix3d',
    'perspective'}
FUNCOES_FILTRO = {
    'blur', 'brightness', 'contrast', 'drop-shadow', 'grayscale',
    'hue-rotate', 'invert', 'opacity', 'saturate', 'sepia',
    'url'}
ENV_OK = {'safe-area-inset-top', 'safe-area-inset-right',
          'safe-area-inset-bottom', 'safe-area-inset-left'}

total_media = 0
for nome, texto in fontes_audit:
    limpo = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    media_ruim = []
    for preludio in re.findall(r'@media([^{]+)\{', limpo):
        total_media += 1
        for feature, valor in re.findall(
                r'\(\s*([a-z-]+)\s*(?::\s*([^)]+))?\)', preludio):
            valor = (valor or '').strip()
            if feature not in FEATURES:
                media_ruim.append((preludio.strip(), feature))
            elif feature in DIMENSAO and not re.fullmatch(
                    r'-?\d*\.?\d+(px|em|rem)', valor):
                media_ruim.append((preludio.strip(), feature, valor))
            elif feature in VALORES_FEATURE and valor not in \
                    VALORES_FEATURE[feature]:
                media_ruim.append((preludio.strip(), feature, valor))
    check(not media_ruim,
          '%s: @media com feature/valor conhecidos %s'
          % (nome, media_ruim))

    unidade_ruim, funcao_ruim, env_ruim, combinador_ruim = \
        [], [], [], []
    for ctx, sel, body in parse(texto):
        if not any(c.startswith('@keyframes') for c in ctx):
            for s in split_sel(sel):
                fora = re.sub(r'\[[^\]]*\]|\([^)]*\)', '', s)
                fora = fora.strip()
                if re.search(r'[>+~]\s*[>+~]', fora) \
                        or (fora and fora[0] in '>+~') \
                        or (fora and fora[-1] in '>+~'):
                    combinador_ruim.append(s)
        for p, v in decls(body):
            # Strings e hex fora: unidade so em dimensao de verdade.
            valor = re.sub(r'"[^"]*"|\'[^\']*\'|#[0-9a-fA-F]+',
                           '', v)
            for unidade in re.findall(
                    r'(?<![\w#.-])-?\d*\.?\d+([a-zA-Z%]+)', valor):
                if unidade.lower() not in UNIDADES:
                    unidade_ruim.append((sel, p, v, unidade))
            if p in ('transform', '-webkit-transform'):
                funcoes = FUNCOES_TRANSFORM
            elif p in ('filter', '-webkit-filter',
                       'backdrop-filter', '-webkit-backdrop-filter'):
                funcoes = FUNCOES_FILTRO
            else:
                funcoes = None
            if funcoes is not None and v != 'none' \
                    and 'var(' not in v:
                # So funcao de topo: rgba() dentro de
                # drop-shadow() e argumento, nao filtro.
                profundidade = 0
                for m in re.finditer(r'([a-zA-Z-]+)\(|[()]', v):
                    if m.group(1) is None:
                        profundidade += 1 if m.group(0) == '(' else -1
                    elif profundidade == 0:
                        if m.group(1).lower() not in funcoes:
                            funcao_ruim.append(
                                (sel, p, v, m.group(1)))
                        profundidade += 1
            for env in re.findall(r'env\(([\w-]+)', v):
                if env not in ENV_OK:
                    env_ruim.append((sel, p, env))
    check(not unidade_ruim,
          '%s: unidade de dimensao conhecida %s'
          % (nome, unidade_ruim))
    check(not funcao_ruim,
          '%s: funcao de transform/filter conhecida %s'
          % (nome, funcao_ruim))
    check(not env_ruim,
          '%s: env() safe-area conhecido %s' % (nome, env_ruim))
    check(not combinador_ruim,
          '%s: combinador bem formado %s' % (nome, combinador_ruim))
check(total_media >= 30,
      'auditoria de @media cobre as fontes (%d preludios)'
      % total_media)

# --- 3. Auditoria nova: style="" e el.style.<prop> -----------------
PROPS_STYLE = {
    'width', 'height', 'min-width', 'max-width', 'min-height',
    'max-height', 'padding', 'padding-top', 'padding-bottom',
    'padding-left', 'padding-right', 'margin', 'position',
    'top', 'left', 'right', 'bottom', 'inset', 'z-index',
    'display', 'visibility', 'opacity', 'pointer-events',
    'border', 'border-radius', 'background', 'background-color',
    'color', 'font-size', 'font-weight', 'text-align',
    'vertical-align', 'flex', 'flex-shrink', 'flex-grow',
    'aspect-ratio', 'filter', 'transform', 'overflow',
    'object-fit', 'gap', 'cursor', 'box-shadow', 'line-height',
    'unicode-bidi'}  # ciclo 3: line-height; Ciclo 5: preco duplo RTL
# style="" estatico do HTML; o dinamico de template JS
# (com ${...}) nao e atributo e fica fora desta auditoria.
attrs = [a for a in re.findall(r' style="([^"]*)"', tpl)
         if '${' not in a]
style_ruim = []
for attr in attrs:
    props = []
    for d in attr.split(';'):
        if not d.strip():
            continue
        if ':' not in d:
            style_ruim.append(attr)
            continue
        p, v = d.split(':', 1)
        props.append(p.strip())
        if p.strip() not in PROPS_STYLE or not v.strip() \
                or '{' in v or '}' in v:
            style_ruim.append((attr, d.strip()))
    if len(props) != len(set(props)):
        style_ruim.append((attr, 'propriedade repetida'))
check(not style_ruim,
      'style="" com propriedade conhecida e sem repetir %s'
      % style_ruim)
check(len(attrs) >= 10,
      'auditoria de style="" cobre o HTML (%d atributos)'
      % len(attrs))

# camelCase das propriedades CSS que o JS pode escrever.
PROPS_JS = {
    'top', 'left', 'right', 'bottom', 'width', 'height',
    'minWidth', 'maxWidth', 'minHeight', 'maxHeight',
    'display', 'visibility', 'opacity', 'position', 'zIndex',
    'transform', 'transformOrigin', 'transition', 'animation',
    'background', 'backgroundColor', 'backgroundImage',
    'backgroundSize', 'backgroundPosition', 'border',
    'borderColor', 'borderRadius', 'boxShadow', 'color',
    'fontSize', 'fontWeight', 'padding', 'margin', 'overflow',
    'pointerEvents', 'cursor', 'filter', 'flex', 'gap',
    'textAlign', 'verticalAlign', 'objectFit', 'aspectRatio',
    'cssText', 'direction', 'willChange', 'gridColumn'}  # Ciclo 8: retry Estudos ocupa a linha do grid  # re-travado ciclo 3: willChange e propriedade valida  # Beta 240: tabuleiro LTR no RTL (setLanguage)
js_fontes = [('inline', '\n'.join(re.findall(
    r'<script(?![^>]*src)[^>]*>(.*?)</script>', tpl, re.S)))]
for arq in ('capybara-beta.js', 'capybara-studies.js',
            'capybara-gambits.js', 'capybara-puzzles.js'):
    js_fontes.append((arq, read('static', arq)))
total_style_js = 0
for nome, texto in js_fontes:
    props = re.findall(r'\.style\.([A-Za-z]+)\s*=', texto)
    total_style_js += len(props)
    check(not [p for p in props if p not in PROPS_JS],
          '%s: el.style.<prop> conhecida (%d escritas, ruins %s)'
          % (nome, len(props),
             sorted({p for p in props if p not in PROPS_JS})))
    vars_set = re.findall(
        r"style\.setProperty\(['\"]([^'\"]+)", texto)
    check(all(v.startswith('--') for v in vars_set),
          '%s: setProperty so em variavel --* %s' % (nome, vars_set))
check(total_style_js >= 50,
      'auditoria de el.style cobre o JS (%d escritas)'
      % total_style_js)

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
