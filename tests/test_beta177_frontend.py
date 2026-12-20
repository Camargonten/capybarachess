"""Beta 177 (frente frontend): 300#292/#297 + 300#300.

Gemeas de corpo identico restantes seguem pinadas (mesma lista
da Beta 176); o lote desta rodada e fatoracao do subconjunto
comum de tres pares adjacentes do beta.css, cascata identica
(563 -> 566 regras nas 4 fontes, 16 declaracoes textuais a
menos; as 3 regras a mais sao os restos de cada par, com o
z-index de cada seletor em regra propria para a contagem e o
mapa da Beta 167 nao mudarem, como nas setas da Beta 176):

- barras de controles no celular (@media max-width 767px):
  #in-game-controls/#post-game-controls dividiam 10
  declaracoes (fixo embaixo, fundo, borda, raio, sombra e
  desfoque pareado -webkit-); o comum virou uma regra so na
  posicao da barra de partida, o z-index da partida ficou em
  regra propria e o resto do pos-jogo (z-index, padding,
  altura maxima com rolagem interna) na regra dele, logo
  depois. IDs distintos, nenhum elemento casa os dois; as
  regras posteriores de #in-game-controls (flex-wrap e
  padding/gap no @media estreito) nao foram tocadas.
- dicas de lance legal: #board .legal-move-square::after e
  .legal-capture-square::after dividiam conteudo, posicao,
  forma redonda e pointer-events; o comum virou uma regra so
  e inset/cor/borda/z-index de cada uma ficaram em regra
  propria na ordem de sempre, com o box-shadow:none do
  elemento de captura entre elas. O grupo do inline2 (inset
  0, margin auto, largura/altura) continua antes e perdendo
  onde a folha beta declara, como antes.
- barras do replay: #replay-header/#replay-exit-bar dividiam
  position sticky, fundo e desfoque pareado; o comum virou
  uma regra so e lado/margem/respiro/borda/z-index de cada
  uma ficaram em regra propria, na ordem de sempre. Nenhuma
  outra regra mira esses IDs.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1916 entradas identicas: zero
adicionada, zero removida, zero alterada. Aqui os
vencedores tocados e os concorrentes ficam pinnados, cada
fatoracao e UMA regra comum so e o conjunto de gemeas
restantes e exatamente o pinado.

Auditoria estrutural nova (300#300), classes ainda sem
trava (referencia que nao resolve e falha em silencio):
- var(--*) sem fallback sempre aponta para variavel
  definida em alguma folha (typo em var() invalida a
  declaracao no valor computado, sem erro nenhum);
- nome de animation/animation-name sempre tem @keyframes
  com esse nome, todo @keyframes e usado e nenhum nome de
  @keyframes se repete (animacao orfa ou morta silenciosa);
- offset de @keyframes valido (from/to ou 0%..100%) e sem
  offset repetido no mesmo @keyframes;
- cubic-bezier() com 4 numeros e x1/x2 em 0..1 (fora disso
  a funcao de tempo inteira e invalida e descartada);
- ID em seletor CSS sempre existe como elemento (id= no
  HTML ou criado no JS): seletor de ID orfao e regra morta
  silenciosa. Quatro orfaos conhecidos ficam pinados como
  excecao exata, sem remover: #beta-tip/#beta-highlights
  (o JS le com guarda, mas o elemento nao existe no HTML),
  #install-app-btn (so citado na traducao de titulo, com
  guarda) e #bot-picker (elemento virou #official-bot-
  picker). Orfao novo, ou um destes sumir, quebra o teste
  para a decisao ser consciente.

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta177_frontend.py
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


# --- 1. Fatoracoes: comum numa regra so, resto na sua ---------------
M767 = ('@media (max-width: 767px)',)
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 337: pergaminho dos diplomas) (Beta 321: folha visivel/fixa pos-partida + timeout fixo) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
for sel, ctx, n in (
        ('#in-game-controls, #post-game-controls', M767, 10),
        ('#board .legal-move-square::after, '
         '#board .legal-capture-square::after', (), 4),
        ('#replay-header, #replay-exit-bar', (), 4)):
    regras = regras_com(css, sel, ctx)
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao (no contexto dela).
for sel, ctx, corpo in (
        # z-index do resto + flex-wrap e padding/gap
        # posteriores, todos no mesmo contexto @media.
        ('#in-game-controls', M767,
         [[('z-index', 'var(--z-game-controls)')],
          [('flex-wrap', 'wrap')],
          [('padding', '4px'), ('gap', '4px')]]),
        ('#post-game-controls', M767,
         [('z-index', 'var(--z-game-controls)'),
          ('padding', '8px'), ('max-height', '38dvh'),  # Beta 298
          ('overflow-y', 'auto'),
          ('overscroll-behavior', 'contain')]),
        ('#board .legal-move-square::after', (),
         [('inset', '35%'),
          ('background', 'rgba(20, 83, 45, .42)'),
          ('box-shadow', '0 0 0 2px rgba(255,255,255,.18) inset'),
          ('z-index', 'var(--z-board-hint)')]),
        ('#board .legal-capture-square::after', (),
         [('inset', '3%'),
          ('border', '5px solid rgba(204, 81, 69, .55)'),
          ('z-index', 'var(--z-board-hint)')]),
        ('#replay-header', (),
         [('top', '-1rem'), ('z-index', 'var(--z-replay-bars)'),
          ('margin', '-1rem -1rem 0'),
          ('padding', '1rem 1rem .65rem'),
          ('border-bottom', '1px solid rgba(51, 65, 85, .9)')]),
        ('#replay-exit-bar', (),
         [('bottom', 'calc(-1rem - env(safe-area-inset-bottom, 0px))'),
          ('z-index', 'var(--z-replay-bars)'),
          ('margin', '0 -1rem calc(-1rem - env(safe-area-inset-bottom, 0px))'),
          ('padding', '.75rem 1rem calc(.75rem + env(safe-area-inset-bottom, 0px))'),
          ('border-top', '1px solid rgba(51, 65, 85, .9)')])):
    esperado = [corpo] if corpo and isinstance(corpo[0], tuple) \
        else corpo
    check([decls(r[2]) for r in regras_com(css, sel, ctx)]
          == esperado,
          'resto exato de %s em %s' % (sel, ctx or 'raiz'))

for sel, prop, valor, ctx in (
        # Barras de controles: comum, resto e concorrentes.
        ('#in-game-controls', 'position', 'fixed', M767),
        ('#post-game-controls', 'position', 'fixed', M767),
        ('#in-game-controls', 'bottom',
         'calc(8px + env(safe-area-inset-bottom, 0px))', M767),
        ('#post-game-controls', 'bottom',
         'calc(8px + env(safe-area-inset-bottom, 0px))', M767),
        ('#in-game-controls', 'z-index',
         'var(--z-game-controls)', M767),
        ('#post-game-controls', 'z-index',
         'var(--z-game-controls)', M767),
        ('#in-game-controls', 'backdrop-filter', 'blur(10px)', M767),
        ('#post-game-controls', '-webkit-backdrop-filter',
         'blur(10px)', M767),
        ('#post-game-controls', 'padding', '8px', M767),
        ('#post-game-controls', 'max-height', '38dvh', M767),
        ('#post-game-controls', 'overflow-y', 'auto', M767),
        ('#in-game-controls', 'max-height', None, M767),
        ('#in-game-controls', 'flex-wrap', 'wrap', M767),
        # Dicas legais: comum, resto e o grupo do inline2.
        ('#board .legal-move-square::after', 'content', "''", ()),
        ('#board .legal-capture-square::after', 'content', "''", ()),
        ('#board .legal-move-square::after', 'inset', '35%', ()),
        ('#board .legal-capture-square::after', 'inset', '3%', ()),
        ('#board .legal-move-square::after', 'width', '30%', ()),
        ('#board .legal-capture-square::after', 'width', '82%', ()),
        ('#board .legal-move-square::after', 'margin', 'auto', ()),
        ('#board .legal-move-square::after', 'border-radius',
         '50%', ()),
        ('#board .legal-capture-square::after', 'pointer-events',
         'none', ()),
        ('#board .legal-move-square::after', 'z-index',
         'var(--z-board-hint)', ()),
        ('#board .legal-capture-square::after', 'z-index',
         'var(--z-board-hint)', ()),
        ('#board .legal-capture-square', 'box-shadow', 'none', ()),
        # Barras do replay: comum e lado de cada uma.
        ('#replay-header', 'position', 'sticky', ()),
        ('#replay-exit-bar', 'position', 'sticky', ()),
        ('#replay-header', 'background',
         'rgba(15, 23, 42, .97)', ()),
        ('#replay-exit-bar', 'backdrop-filter', 'blur(10px)', ()),
        ('#replay-header', 'top', '-1rem', ()),
        ('#replay-header', 'bottom', None, ()),
        ('#replay-exit-bar', 'top', None, ()),
        ('#replay-header', 'z-index', 'var(--z-replay-bars)', ()),
        ('#replay-exit-bar', 'z-index', 'var(--z-replay-bars)', ()),
        ('#replay-header', 'border-bottom',
         '1px solid rgba(51, 65, 85, .9)', ()),
        ('#replay-exit-bar', 'border-top',
         '1px solid rgba(51, 65, 85, .9)', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: exatamente as pinadas pela Beta 176.
# Gemea nova fora desta lista = regressao.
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

# --- 2. Auditoria nova: var(), animation/@keyframes, bezier ------
definidas = set()
for _nome, texto in fontes_audit:
    for _ctx, _sel, body in parse(texto):
        for p, _v in decls(body):
            if p.startswith('--'):
                definidas.add(p)
check(len(definidas) >= 30,
      'variaveis definidas nas folhas (%d)' % len(definidas))

# var(--x) sem fallback: --x precisa estar definida. Com
# fallback o navegador usa o reserva, entao nao e erro.
var_ruim, total_var = [], 0
for nome, texto in fontes_audit:
    for ctx, sel, body in parse(texto):
        for p, v in decls(body):
            for m in re.finditer(r'var\(\s*(--[\w-]+)\s*(,|\))', v):
                total_var += 1
                if m.group(2) == ')' and m.group(1) not in definidas:
                    var_ruim.append((nome, sel, p, m.group(1)))
# style="" do HTML tambem referencia variavel (z-index do replay).
for attr in re.findall(r' style="([^"]*)"', tpl):
    for m in re.finditer(r'var\(\s*(--[\w-]+)\s*(,|\))', attr):
        total_var += 1
        if m.group(2) == ')' and m.group(1) not in definidas:
            var_ruim.append(('style-attr', attr, m.group(1)))
check(not var_ruim,
      'var(--*) sem fallback sempre definida %s' % var_ruim)
check(total_var >= 40,
      'auditoria de var() cobre as fontes (%d usos)' % total_var)

# @keyframes: nome unico, offset valido e sem repetir.
keyframes = {}
offset_ruim = []
for nome, texto in fontes_audit:
    limpo = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    for kf in re.findall(r'@keyframes\s+([\w-]+)', limpo):
        keyframes.setdefault(kf, []).append(nome)
    vistos = set()
    for ctx, sel, _body in parse(texto):
        nomes_kf = [c.split()[1] for c in ctx
                    if c.startswith('@keyframes')]
        if not nomes_kf:
            continue
        for offset in sel.split(','):
            offset = offset.strip()
            normal = {'from': '0%', 'to': '100%'}.get(offset, offset)
            if not re.fullmatch(r'\d*\.?\d+%', normal) \
                    or not 0 <= float(normal[:-1]) <= 100:
                offset_ruim.append((nome, nomes_kf[0], offset))
            elif (nomes_kf[0], normal) in vistos:
                offset_ruim.append(
                    (nome, nomes_kf[0], offset, 'repetido'))
            vistos.add((nomes_kf[0], normal))
check(all(len(v) == 1 for v in keyframes.values()),
      'nome de @keyframes sem repetir (%d nomes)' % len(keyframes))
check(not offset_ruim,
      'offset de @keyframes valido e sem repetir %s' % offset_ruim)

# Nome de animacao usado sempre tem @keyframes; e vice-versa.
PALAVRAS_ANIM = {
    'ease', 'linear', 'ease-in', 'ease-out', 'ease-in-out',
    'infinite', 'alternate', 'alternate-reverse', 'reverse',
    'normal', 'forwards', 'backwards', 'both', 'none',
    'running', 'paused', 'step-start', 'step-end'}


def nomes_animacao(valor):
    """Nomes do shorthand animation (sem tempo/palavra/funcao)."""
    partes, profundidade, atual = [], 0, ''
    for ch in valor:
        if ch == '(':
            profundidade += 1
        elif ch == ')':
            profundidade -= 1
        if ch == ',' and profundidade == 0:
            partes.append(atual)
            atual = ''
        else:
            atual += ch
    partes.append(atual)
    nomes = []
    for parte in partes:
        parte = re.sub(r'[a-zA-Z-]+\([^)]*\)', '', parte)
        for token in parte.split():
            if token in PALAVRAS_ANIM \
                    or re.fullmatch(r'-?\d*\.?\d+(ms|s)?', token):
                continue
            nomes.append(token)
    return nomes


usadas = set()
for nome, texto in fontes_audit:
    for ctx, _sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for p, v in decls(body):
            if p == 'animation':
                usadas.update(nomes_animacao(v))
            elif p == 'animation-name':
                usadas.update(x.strip() for x in v.split(',')
                              if x.strip() and x.strip() != 'none')
check(usadas <= set(keyframes),
      'animation sempre com @keyframes (orfas %s)'
      % sorted(usadas - set(keyframes)))
check(set(keyframes) <= usadas,
      'todo @keyframes e usado (mortos %s)'
      % sorted(set(keyframes) - usadas))
check(len(usadas) >= 30,
      'auditoria de animacao cobre as fontes (%d nomes)'
      % len(usadas))

# cubic-bezier(x1, y1, x2, y2): x fora de 0..1 invalida tudo.
bezier_ruim, total_bezier = [], 0
for nome, texto in fontes_audit:
    limpo = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    for args in re.findall(r'cubic-bezier\(([^)]*)\)', limpo):
        total_bezier += 1
        numeros = [a.strip() for a in args.split(',')]
        try:
            valores = [float(a) for a in numeros]
        except ValueError:
            valores = []
        if len(valores) != 4 \
                or not 0 <= valores[0] <= 1 \
                or not 0 <= valores[2] <= 1:
            bezier_ruim.append((nome, args))
check(not bezier_ruim,
      'cubic-bezier com x1/x2 em 0..1 %s' % bezier_ruim)
check(total_bezier >= 5,
      'auditoria de cubic-bezier cobre as fontes (%d usos)'
      % total_bezier)

# --- 3. Auditoria nova: ID de seletor CSS existe como elemento ---
js_fontes = [tpl]
for arq in sorted(os.listdir(os.path.join(ROOT, 'static'))):
    if arq.endswith('.js'):
        js_fontes.append(read('static', arq))
js_tudo = '\n'.join(js_fontes)
# Elemento existe: id= no HTML, .id =/setAttribute('id', ...) ou
# id="..." em string de innerHTML no JS. So citar o ID numa
# busca com guarda nao cria elemento.
ids_existem = set(re.findall(r' id="([\w-]+)"', tpl))
ids_existem |= set(re.findall(r"\.id\s*=\s*['\"]([\w-]+)['\"]",
                              js_tudo))
ids_existem |= set(re.findall(
    r"setAttribute\(['\"]id['\"],\s*['\"]([\w-]+)", js_tudo))
ids_existem |= set(re.findall(r'id=["\']([\w-]+)["\']', js_tudo))
# Orfaos conhecidos, pinados como excecao exata (ver docstring):
# remover a regra ou criar o elemento exige atualizar aqui.
ORFAOS_CONHECIDOS = {'beta-highlights', 'beta-tip',
                     'install-app-btn'}  # Ciclo 4: #bot-picker morto removido
for nome, texto in fontes:
    ids_css = set()
    for ctx, sel, _body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        ids_css |= set(re.findall(
            r'#([\w-]+)', re.sub(r'\[[^\]]*\]|\([^)]*\)', '', sel)))
    orfaos = ids_css - ids_existem
    esperado = ORFAOS_CONHECIDOS if nome == 'beta' else set()
    check(orfaos == esperado,
          '%s: ID de seletor existe (%d ids, orfaos %s)'
          % (nome, len(ids_css), sorted(orfaos)))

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
