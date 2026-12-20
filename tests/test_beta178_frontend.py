"""Beta 178 (frente frontend): 300#292/#297 + 300#300.

Gemeas de corpo identico restantes seguem pinadas (mesma lista
da Beta 177); o lote desta rodada e fatoracao do subconjunto
comum de dois pares adjacentes do beta.css + duas remocoes
mortas provadas, cascata identica (566 regras nas 4 fontes,
como na Beta 177: +2 regras comuns, -2 regras mortas;
1587 -> 1581 declaracoes textuais, 6 a menos):

- icones de Estudos: .study-theme-icon img e
  .study-gambits-icon img dividiam object-fit/display; o
  comum virou uma regra so e o tamanho de cada um (1.7rem/
  2rem) ficou em regra propria, na ordem de sempre. Nenhuma
  outra regra mira esses img; o font-size do icone segue
  vencendo como antes (.study-gambit-card .study-theme-icon
  depois, especificidade maior).
- guia do tutorial: #guide-tour/#guide-capy dividiam
  position fixed/pointer-events none; o comum virou uma
  regra so e inset/z-index (tour) e posicao/tamanho/z-index/
  transicao/filtro (personagem) ficaram em regra propria,
  na ordem de sempre. Os z-index seguem em regra propria de
  cada ID (contagem/ordem da Beta 167 intactas) e nenhuma
  outra regra declara position/pointer-events para eles
  (as de #guide-capy nas medias so mudam tamanho/transicao).
- regra morta fora: input[type="checkbox"] 20x20 do @media
  max-width 767px do beta.css repetia os mesmos 20x20 que o
  capybara-custom.css ja declara sem @media (mesmo seletor e
  especificidade, vence as classes Tailwind h-5/w-5 em
  qualquer largura); o tamanho calculado nao muda.
- segundo :root do beta.css fundido no :root do topo:
  --beta-border/--beta-muted vieram para o bloco unico
  (definicao unica, mesmo valor; nenhum outro :root/html
  as redefine, entao mover para cima nao vira vencedor).

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1916 -> 1914 entradas: zero adicionada,
zero alterada e as 2 removidas sao so as do checkbox no
@media acima, cujo valor a regra raiz do custom garante.
Aqui os vencedores tocados e os concorrentes ficam
pinnados, cada fatoracao e UMA regra comum so e o conjunto
de gemeas restantes e exatamente o pinado.

Auditoria estrutural nova (300#300), classes ainda sem
trava (falha silenciosa ou de acessibilidade):
- scrollbar escondida pareada: scrollbar-width:none
  (Firefox) sempre tem o gemeo ::-webkit-scrollbar com
  display:none no mesmo contexto, e vice-versa (sem o par,
  a barra some num navegador e aparece no outro);
  -webkit-overflow-scrolling so auto/touch;
- foco sempre visivel: nenhuma declaracao outline:none/0
  nas folhas, toda regra :focus-visible declara indicador
  visivel (outline/box-shadow/border-color/background),
  outline-offset so junto de outline na mesma regra e
  classe Tailwind focus:outline-none so com focus:ring-
  no mesmo elemento (outline removido sem substituto e
  foco invisivel para quem navega por teclado);
- @supports bem formado: preludio (not) (propriedade:
  valor) com propriedade conhecida, exatamente os 2 de
  hoje (fallback de 100svh/100dvh) — condicao malformada
  derruba o bloco inteiro em silencio;
- transition sem 'all' (anima tudo, inclusive layout, e
  pega propriedade nova sem querer), propriedade do
  shorthand conhecida e duracao presente (sem duracao a
  transicao e instantanea e o efeito some em silencio).

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta178_frontend.py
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


# --- 1. Fatoracoes e remocoes mortas ------------------------------
M767 = ('@media (max-width: 767px)',)
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 321: folha visivel/fixa pos-partida + timeout fixo) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
for sel, n in (
        ('.study-theme-icon img, .study-gambits-icon img', 2),
        ('#guide-tour, #guide-capy', 2)):
    regras = regras_com(css, sel, ())
    check(len(regras) == 1 and len(decls(regras[0][2])) == n,
          'comum numa regra so (%d declaracoes): %s' % (n, sel))
# Restos exatos de cada fatoracao.
for sel, corpo in (
        ('.study-theme-icon img',
         [('width', '1.7rem'), ('height', '1.7rem')]),
        ('.study-gambits-icon img',
         [('width', '2rem'), ('height', '2rem')]),
        ('#guide-tour',
         [('inset', '0'), ('z-index', 'var(--z-guide)')]),
        ('#guide-capy',
         [('left', '16px'), ('top', '120px'),
          ('width', '76px'), ('height', '89px'),
          ('z-index', 'var(--z-guide-character)'),
          ('transition',
           'left .78s cubic-bezier(.22,.9,.28,1), '
           'top .78s cubic-bezier(.22,.9,.28,1)'),
          ('filter', 'drop-shadow(0 12px 18px rgba(0,0,0,.5))')])):
    check([decls(r[2]) for r in regras_com(css, sel, ())]
          == [corpo],
          'resto exato de %s na raiz' % sel)
# :root unico no beta.css, com as variaveis fundidas.
check(len(regras_com(css, ':root', ())) == 1,
      'um unico :root no beta.css')
# Checkbox: sem regra no @media do beta, raiz do custom garante.
check(not regras_com(css, 'input[type="checkbox"]', M767),
      'checkbox sem regra morta no @media do beta.css')
check(len(regras_com(custom, 'input[type="checkbox"]', ())) == 1,
      'checkbox 20x20 segue na raiz do custom.css')

for sel, prop, valor, ctx in (
        # Icones de Estudos: comum, resto e concorrentes.
        ('.study-theme-icon img', 'object-fit', 'contain', ()),
        ('.study-gambits-icon img', 'object-fit', 'contain', ()),
        ('.study-theme-icon img', 'display', 'block', ()),
        ('.study-gambits-icon img', 'display', 'block', ()),
        ('.study-theme-icon img', 'width', '1.7rem', ()),
        ('.study-theme-icon img', 'height', '1.7rem', ()),
        ('.study-gambits-icon img', 'width', '2rem', ()),
        ('.study-gambits-icon img', 'height', '2rem', ()),
        ('.study-theme-icon', 'font-size', '1.45rem', ()),
        ('.study-gambit-card .study-theme-icon', 'font-size',
         '1.6rem', ()),
        ('.study-gambits-icon', 'font-size', '2rem', ()),
        # Guia: comum, resto e concorrentes das medias.
        ('#guide-tour', 'position', 'fixed', ()),
        ('#guide-capy', 'position', 'fixed', ()),
        ('#guide-tour', 'pointer-events', 'none', ()),
        ('#guide-capy', 'pointer-events', 'none', ()),
        ('#guide-tour', 'inset', '0', ()),
        ('#guide-capy', 'inset', None, ()),
        ('#guide-tour', 'z-index', 'var(--z-guide)', ()),
        ('#guide-capy', 'z-index', 'var(--z-guide-character)', ()),
        ('#guide-capy', 'left', '16px', ()),
        ('#guide-capy', 'top', '120px', ()),
        # Variaveis fundidas: mesmo vencedor de antes.
        (':root', '--beta-border', 'rgba(246, 240, 223, .13)', ()),
        (':root', '--beta-muted', '#9db3a8', ()),
        (':root', '--beta-gold', '#e8ae3e', ()),
        # Checkbox: raiz garante 20x20, @media nao declara mais.
        ('input[type="checkbox"]', 'width', '20px', ()),
        ('input[type="checkbox"]', 'height', '20px', ()),
        ('input[type="checkbox"]', 'width', None, M767),
        ('input[type="checkbox"]', 'height', None, M767)):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Gemeas restantes: exatamente as pinadas pela Beta 177.
# Gemea nova fora desta lista = regressao.
RM = ('@media (prefers-reduced-motion: reduce)',)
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

# --- 2. Auditoria nova: scrollbar pareada -------------------------
sem_barra, gemeo_webkit, rolagem_ruim = set(), set(), []
for nome, texto in fontes_audit:
    for ctx, sel, body in parse(texto):
        for p, v in decls(body):
            if p == 'scrollbar-width' and v == 'none':
                for s in split_sel(sel):
                    sem_barra.add((nome, ctx, s))
            if p == '-webkit-overflow-scrolling' \
                    and v not in ('auto', 'touch'):
                rolagem_ruim.append((nome, sel, v))
        if ('display', 'none') in decls(body):
            for s in split_sel(sel):
                if s.endswith('::-webkit-scrollbar'):
                    gemeo_webkit.add(
                        (nome, ctx, s[:-len('::-webkit-scrollbar')]))
check(sem_barra == gemeo_webkit and sem_barra,
      'scrollbar-width:none pareado com ::-webkit-scrollbar '
      '(%s x %s)' % (sorted(sem_barra), sorted(gemeo_webkit)))
check(not rolagem_ruim,
      '-webkit-overflow-scrolling so auto/touch %s' % rolagem_ruim)

# --- 3. Auditoria nova: foco sempre visivel -----------------------
outline_ruim, foco_sem_indicador, offset_orfao = [], [], []
INDICADORES = {'outline', 'box-shadow', 'border-color',
                'background', 'background-color'}
for nome, texto in fontes_audit:
    for ctx, sel, body in parse(texto):
        ds = decls(body)
        props = {p for p, _v in ds}
        for p, v in ds:
            if p == 'outline' and v.split('!')[0].strip() \
                    in ('none', '0', '0px'):
                outline_ruim.append((nome, sel, v))
        if ':focus-visible' in sel and not props & INDICADORES:
            foco_sem_indicador.append((nome, sel, sorted(props)))
        if 'outline-offset' in props and 'outline' not in props:
            offset_orfao.append((nome, sel))
# Ciclo 4 (c): unico outline none aceito e o par acessivel exato
# #notifications-panel:focus + :focus-visible de 3px (beta.css).
_beta_css = dict(fontes_audit).get('beta', '')
check(outline_ruim in ([], [('beta', '#notifications-panel:focus', 'none')])
      and '#notifications-panel:focus-visible { outline: 3px solid' in _beta_css,
      'outline:none so no par :focus/:focus-visible %s' % outline_ruim)
check(not foco_sem_indicador,
      ':focus-visible sempre com indicador visivel %s'
      % foco_sem_indicador)
check(not offset_orfao,
      'outline-offset so junto de outline %s' % offset_orfao)
check(vencedor(':focus-visible', 'outline')
      == '3px solid var(--beta-gold)',
      'anel de foco global segue no :focus-visible')
# Tailwind: focus:outline-none exige substituto no mesmo elemento.
sem_substituto = [c for c in re.findall(r' class="([^"]*)"', tpl)
                  if 'focus:outline-none' in c
                  and 'focus:ring-' not in c]
check(not sem_substituto,
      'focus:outline-none so com focus:ring- %s' % sem_substituto)

# --- 4. Auditoria nova: @supports bem formado ---------------------
supports = []
for nome, texto in fontes_audit:
    limpo = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    for pre in re.findall(r'@supports\s+([^{]+)\{', limpo):
        supports.append((nome, re.sub(r'\s+', ' ', pre.strip())))
check(sorted(supports) == [
        ('beta', 'not (height: 100svh)')],  # Ciclo 4: @supports do tutorial fora
      '@supports so o fallback de altura (%s)' % supports)
check(all(re.fullmatch(r'(not )?\([a-z-]+: [^()]+\)', pre)
          for _nome, pre in supports),
      '@supports com preludio (not) (propriedade: valor)')

# --- 5. Auditoria nova: transition sem all, com duracao -----------
ANIMAVEIS = {
    'background', 'background-color', 'border-color', 'bottom',
    'box-shadow', 'color', 'filter', 'height', 'left', 'margin',
    'opacity', 'padding', 'right', 'top', 'transform', 'width'}
trans_ruim, total_trans = [], 0
for nome, texto in fontes_audit:
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        for p, v in decls(body):
            if p != 'transition':
                continue
            total_trans += 1
            if v == 'none':
                continue
            # Partes por virgula fora de parenteses (cubic-bezier).
            partes, profundidade, atual = [], 0, ''
            for ch in v:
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
            for parte in partes:
                tokens = parte.split()
                if not tokens or tokens[0] not in ANIMAVEIS \
                        or not any(re.fullmatch(r'\d*\.?\d+(ms|s)',
                                                t) for t in tokens):
                    trans_ruim.append((nome, sel, parte.strip()))
check(not trans_ruim,
      'transition sem all, propriedade conhecida e com '
      'duracao %s' % trans_ruim)
check(total_trans >= 15,
      'auditoria de transition cobre as fontes (%d usos)'
      % total_trans)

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
