"""Beta 169 (frente frontend): 300#292/#297 + 300#300.

Lote de duplicacao estrutural provada e fundida, cascata identica:

3 pares de regras adjacentes com corpo identico do
capybara-beta.css viraram 3 regras so (seletores unidos na mesma
posicao da cascata; 385->382 regras). Saem 3 declaracoes
duplicadas; nenhum seletor, valor ou contexto muda. Outros 4 pares
identicos (modo foco, menu do lobby no celular, filhos tablet e
[role=button]/summary do custom.css) e 1 par de @media
reduced-motion adjacentes do inline ficam separados de proposito:
testes antigos (Betas 153/161/162/163/166) pinnam o texto/contagem
exatos; a auditoria abaixo os lista como excecao pinada.

Prova de cascata identica (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes na ordem
de carga (inline1, custom, inline2, beta) com 1911 entradas,
identico byte a byte no mapa; aqui os vencedores dos seletores
fundidos ficam pinnados.

Auditoria estrutural nova (300#300), trava a classe de regressao:
- zero regras adjacentes (mesmo contexto) com corpo identico,
  exceto os 4 pares pinados por testes antigos;
- zero @media/@supports de topo adjacentes com o mesmo preludio,
  exceto o par reduced-motion pinado da Beta 161;
- @keyframes: sem nome duplicado, todo definido e usado em
  animation/animation-name e todo usado e definido, sem stop
  duplicado/vazio e percentuais dentro de 0-100;
- classes sem uso literal em TODAS as fontes (a Beta 168 so olhava
  os inline) so as dinamicas provadas; IDs de seletor sem uso
  literal: nenhum.

Sem texto novo visivel, sem emoji, sem JS alterado nesta frente.
A regra do toast de conexao em modo foco segue byte a byte.

python tests/test_beta169_frontend.py
"""
import glob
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
    """(contexto, seletor, corpo) de cada regra, incl. stops."""
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.S)
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(re.sub(r'\s+', ' ', buf.strip()))
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if body and not pre.startswith('@'):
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


# --- 1. Fusoes: vencedores iguais aos de antes da Beta 169 ----------
M767 = ('@media (max-width: 767px)',)
TABLET = ('@media (min-width: 768px) and (max-width: 1023px)',)
for sel, prop, valor, ctx in (
        # custom.css: [role=button]/textarea/summary
        ('[role="button"]', 'min-height', '44px', ()),
        ('textarea', 'min-height', '44px', ()),
        ('summary', 'min-height', '44px', ()),
        # beta celular: barra inferior + menu antigo
        ('body.beta-in-game #beta-bottom-nav', 'display', 'none', M767),
        ('body.beta-no-nav #beta-bottom-nav', 'display', 'none', M767),
        ('nav.main-menu', 'display', 'none', M767),
        # beta modo foco
        ('body.beta-focus #game-screen > .surface', 'display', 'none', ()),
        ('body.beta-focus #beta-immersion', 'display', 'none', ()),
        # beta celular lobby
        ('#menu-accessibility', 'display', 'none', M767),
        ('#menu-support', 'display', 'none', M767),
        ('#menu-settings', 'display', 'none', M767),
        ('#install-app-btn', 'display', 'none', M767),
        ('#lobby-header-card button[onclick="logout()"]',
         'display', 'none', M767),
        # beta tablet
        ('.study-themes', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', TABLET),
        ('#shop-items', 'grid-template-columns',
         'repeat(3, minmax(0, 1fr))', TABLET),
        ('#game-screen > div:first-child', 'width',
         'min(92vw, 640px)', TABLET),
        ('#game-screen > div:first-child', 'max-width', '640px', TABLET),
        ('#game-screen > .surface', 'width', 'min(92vw, 640px)', TABLET),
        ('#game-screen > .surface', 'max-width', '640px', TABLET),
        # beta touch-action
        ('#game-screen', 'touch-action', 'pan-y', ()),
        ('body.beta-game-over #board', 'touch-action', 'pan-y', ()),
        ('body.beta-game-over #board-piece-layer',
         'touch-action', 'pan-y', ()),
        ('body.beta-game-over .board-wrap', 'touch-action', 'pan-y', ()),
        ('body.beta-game-over #move-notation-wrap',
         'touch-action', 'pan-y', ())):
    check(vencedor(sel, prop, ctx) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))

# Cada fusao e UMA regra com os seletores unidos (nao duas regras).
def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


check(len(regras_com(css, '.study-themes, #shop-items')) == 1,
      'beta: tablet 3 colunas numa regra so')

# --- 2. reduced-motion do inline segue como estava (pinado) ---------
check(inlines[1].count('@media (prefers-reduced-motion: reduce)') == 6,  # Ciclo 4: tutorial fora
      'inline2: 6 blocos reduced-motion (par adjacente pinado, Beta 161)')
check(vencedor('.ui-toast', 'animation',
               ('@media (prefers-reduced-motion: reduce)',)) == 'none',
      'vencedor .ui-toast animation = none em reduced-motion')

# --- 3. Auditoria: adjacencias duplicadas ----------------------------
# Pares que seguem separados porque testes antigos pinnam o texto
# exato da regra (Beta 166: foco e menu do lobby; Beta 163: tablet;
# Betas 153/162: summary/[role=button] do custom.css).
PINADOS = {
    'custom': [('[role="button"], textarea', 'summary')],
    # Beta 185: os dois pares do beta.css foram fundidos
    # (modo foco e cabecalho mobile); nenhum par adjacente
    # identico resta no beta.css.
    # Beta 321: folha pos-partida e botao compartilham o corpo
    # sticky identico de proposito (mesma regra visual).
    'beta': [('#post-game-controls', '#btn-return-menu')],
}
for nome, texto in fontes:
    regras = [r for r in parse(texto)
              if not any(c.startswith('@keyframes') for c in r[0])]
    pares = [(a[1], b[1]) for a, b in zip(regras, regras[1:])
             if a[0] == b[0] and a[1] != b[1]
             and re.sub(r'\s+', '', a[2]) == re.sub(r'\s+', '', b[2])]
    check(pares == PINADOS.get(nome, []),
          '%s: adjacentes de corpo identico so os pinados %s'
          % (nome, pares))


def blocos_topo(texto):
    """Preludios dos blocos de primeiro nivel, em ordem."""
    texto = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    blocos, buf, i = [], '', 0
    while i < len(texto):
        if texto[i] == '{':
            blocos.append(re.sub(r'\s+', ' ', buf.strip()))
            buf, prof, i = '', 1, i + 1
            while i < len(texto) and prof:
                if texto[i] == '{':
                    prof += 1
                elif texto[i] == '}':
                    prof -= 1
                i += 1
        else:
            buf += texto[i]
            i += 1
    return blocos


# Unico par adjacente: reduced-motion do inline2 (contagem pinada
# pelo teste da Beta 161, tpl.count >= 9).
ADJ_PINADOS = {'inline2': ['@media (prefers-reduced-motion: reduce)']}
for nome, texto in fontes:
    blocos = blocos_topo(texto)
    adj = [a for a, b in zip(blocos, blocos[1:])
           if a == b and a.startswith(('@media', '@supports'))]
    check(adj == ADJ_PINADOS.get(nome, []),
          '%s: @media/@supports adjacentes so o pinado %s' % (nome, adj))

# --- 4. Auditoria: @keyframes definidos/usados/stops -----------------
sem_comentarios = {nome: re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
                   for nome, texto in fontes}
definidos = []
for texto in sem_comentarios.values():
    definidos += re.findall(r'@keyframes\s+([\w-]+)', texto)
check(len(definidos) == len(set(definidos)),
      '@keyframes sem nome duplicado (%d)' % len(definidos))

PALAVRAS = {'ease', 'linear', 'ease-in', 'ease-out', 'ease-in-out',
            'infinite', 'alternate', 'alternate-reverse', 'normal',
            'reverse', 'forwards', 'backwards', 'both', 'none',
            'running', 'paused', 'initial', 'inherit', 'unset',
            '!important'}
usados = set()
for _nome, texto in fontes:
    for _ctx, _sel, body in parse(texto):
        for prop, val in decls(body):
            if prop not in ('animation', 'animation-name'):
                continue
            val = re.sub(r'(cubic-bezier|steps|var)\([^)]*\)', '', val)
            for token in re.split(r'[\s,]+', val):
                if (token and token not in PALAVRAS
                        and not re.match(r'^[\d.]+m?s$', token)
                        and not re.match(r'^[\d.]+$', token)):
                    usados.add(token)
check(usados == set(definidos),
      '@keyframes usados == definidos (%d) dif=%s'
      % (len(definidos), sorted(usados ^ set(definidos))))

for nome, texto in sem_comentarios.items():
    for m in re.finditer(r'@keyframes\s+([\w-]+)\s*\{', texto):
        i, prof = m.end(), 1
        while prof:
            if texto[i] == '{':
                prof += 1
            elif texto[i] == '}':
                prof -= 1
            i += 1
        stops = re.findall(r'([^{}]+)\{([^{}]*)\}', texto[m.end():i - 1])
        seletores = [s.strip() for s, _b in stops]
        check(len(seletores) == len(set(seletores))
              and all(b.strip() for _s, b in stops),
              '%s @keyframes %s: stops sem duplicar/vazio'
              % (nome, m.group(1)))
        for s in seletores:
            for parte in s.split(','):
                parte = parte.strip()
                ok = parte in ('from', 'to') or (
                    re.match(r'^[\d.]+%$', parte)
                    and 0 <= float(parte[:-1]) <= 100)
                check(bool(ok),
                      '%s @keyframes %s: stop valido %s'
                      % (nome, m.group(1), parte))

# --- 5. Auditoria: classes/IDs sem uso literal (todas as fontes) -----
sem_style = re.sub(r'<style.*?</style>', '', tpl, flags=re.S)
fontes_uso = sem_style + ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))
# Dinamicas provadas: frame-/effect- por template, casas e notacao
# geradas pelo chessboardjs, humor do guia ('capybara-guide-' + mood
# em capybara-beta.js) e skin de pecas (`piece-${skinId}`).
dinamicas = {'white-1e1d7', 'black-3c85d', 'notation-322f9',
             'effect-purchase', 'effect-achievement', 'effect-menu',
             'capybara-guide-party', 'capybara-guide-support',
             'piece-skin-capy', 'piece-skin-meme', 'piece-skin-pixel'}
dinamicas.update('frame-frame_' + n for n in (
    'oak', 'bronze', 'steel', 'marble', 'royal', 'ruby', 'emerald',
    'sapphire', 'obsidian', 'crown',
    'cafe', 'carnaval', 'pantanal', 'rio', 'junina', 'sakura'))  # Ciclo 9: moldura Sakura dinamica; Ciclo 8: Junina; ciclo 3: colecao brasileira
dinamicas.update({'penta-aura', 'penta-name-effect'})  # Beta 294
# Beta 337: raridade do pergaminho entra por template
# (`diploma-scroll--${rarity}`), sem literal no HTML/JS.
dinamicas.update('diploma-scroll--' + n for n in
                 ('raro', 'epico', 'lendario'))
dinamicas.update('frame-frame_penta_' + n for n in (
    'aurora', 'nebula', 'solar', 'ocean', 'ember', 'frost',
    'prism', 'void', 'bloom', 'storm'))
for nome, texto in fontes:
    classes, ids = set(), set()
    for _ctx, sel, _body in parse(texto):
        # Sem valores de atributo: [href$="/export.csv"] nao e classe.
        sel_limpo = re.sub(r'\[[^\]]*\]', '', sel)
        classes.update(re.findall(r'\.([A-Za-z_][\w-]*)', sel_limpo))
        ids.update(re.findall(r'#([A-Za-z_][\w-]*)', sel_limpo))
    mortas = {c for c in classes if c not in fontes_uso}
    check(mortas <= dinamicas,
          '%s: classes sem uso so as dinamicas provadas %s'
          % (nome, sorted(mortas)))
    ids_mortos = {i for i in ids if i not in fontes_uso}
    check(not ids_mortos,
          '%s: nenhum ID de seletor sem uso %s' % (nome, sorted(ids_mortos)))
check('`frame-wrap frame-${frameId}`' in tpl
      and '`piece-${' in tpl
      and "capybara-guide-' + (mood" in read('static', 'capybara-beta.js'),
      'prefixos dinamicos frame-/effect-/piece-/guia provam as vivas')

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
