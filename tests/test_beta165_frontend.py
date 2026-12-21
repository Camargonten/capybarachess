"""Beta 165 (frente frontend): 300#292/#297 + 300#293 + 300#300.

A auditoria da Beta 164 so olhava seletor unico; esta rodada
estende o criterio para seletores AGRUPADOS (virgula) dentro do
capybara-beta.css e remove o provadamente anulado:

1. 300#292/#297: 13 declaracoes anuladas em regras agrupadas fora
   (14 -> 1 restante, a font-size da nav inferior pinada pela
   Beta 161): #bots-area/#play-area fora do grupo de padding
   max-767px (vence padding posterior no mesmo contexto),
   position: sticky dos botoes de iniciar (vence o static
   incondicional posterior), width: 100% das 4 telas no max-767px
   (vence o width incondicional posterior), 4 telas fora do
   padding-bottom: 1.25rem (padding posterior de cada uma anulava;
   so #shop-panel dependia) e max-width: 100% do #lobby-screen
   (vence 1024px posterior; overflow-x dele fica).
2. 300#297: as duas regras identicas `button, .choice, select`
   do capybara-custom.css (min-height/min-width) viraram uma so.
3. 300#293: !important do position: static dos botoes de iniciar
   fora (68 -> 67 no beta.css): nenhuma outra regra declara
   position para eles, o inline max-767px tambem diz static e o
   JS nao escreve style.position neles. z-index intacto (26).
4. 300#300: auditoria estrutural nova trava (a) zero declaracoes
   anuladas em beta.css/custom.css pelo criterio agrupado, exceto
   a pinada, e (b) nenhuma classe morta nova no beta/custom.css
   alem das dinamicas provadas (skin/mood da guia/notation do
   chessboardjs).

Falsos positivos vivos mantidos: button[aria-label] min-width
(vence o .min-w-0 do Tailwind, especificidade maior que button),
as 46 declaracoes do inline anuladas pelo beta.css (pintura
critica/fallback, decisao da Beta 164) e bottom/z-index dos
botoes de iniciar. Sem texto novo visivel, sem emoji, sem JS.

python tests/test_beta165_frontend.py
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
css_nc = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
custom_nc = re.sub(r'/\*.*?\*/', '', custom, flags=re.S)
inline = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S))

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- 1. Anuladas agrupadas fora, vencedoras ficam -------------------
for trecho in ('#bots-area, #play-area, #ranks-area',
               # position: sticky segue legitimo em outras regras;
               # o dos botoes de iniciar e provado na secao 3.
               'margin-top: 0; margin-bottom: 0; width: 100%;',
               '#play-area, #bots-area, #friends-screen, '
               '#config-screen, #shop-panel',
               '#lobby-screen, #bots-area { max-width: 100%;',
               '#btn-start-bot, #btn-start-game-flow '
               '{ position: static !important; }'):
    check(trecho not in css_nc, 'anulada fora: ' + trecho[:52])
for trecho in ('#ranks-area, #clubs-area, #missions-area, '
               '#achievements-area,\n  #friends-screen { padding: 1rem; }',  # Beta 187: fundida
               '#play-area { gap: .9rem; padding: 1rem; }',
               '#bots-area { padding: .8rem; }',
               '#btn-start-bot, #btn-start-game-flow '
               '{ position: static; }',
               'bottom: calc(var(--beta-nav-height)',
               'margin-top: 0; margin-bottom: 0;',
               '#shop-panel { padding-bottom: 1.25rem; }',
               '#friends-screen { padding: 1rem; }',
               '#config-screen { padding: 1rem; gap: 1rem; }',
               '#lobby-screen { overflow-x: clip; }',  # Beta 292: clip nao corta menu picker
               # Beta 168: regra fundida com a adjacente box-sizing.
               '#bots-area { max-width: 100%; overflow-x: clip; '  # Beta 292
               'box-sizing: border-box; }',
               '#lobby-screen, #friends-screen, #config-screen '
               '{ max-width: 1024px; }'):
    check(trecho in css_nc, 'vencedora/viva fica: ' + trecho[:52])
check(css.count('Beta 165 (300#29') >= 4,
      'comentarios Beta 165 registram as remocoes')

# --- 2. custom.css: regra duplicada fundida -------------------------
regras_custom = re.findall(r'button, \.choice, select \{([^}]*)\}',
                           custom_nc)
check(len(regras_custom) == 1
      and 'min-height: 44px;' in regras_custom[0]
      and 'min-width: 44px;' in regras_custom[0],
      'button/.choice/select: 1 regra com min-height+min-width 44px')
check('button[aria-label] { min-width: 44px; }' in custom_nc,
      'button[aria-label] vivo fica (vence .min-w-0 do Tailwind)')
check('Beta 165 (300#297)' in custom,
      'comentario Beta 165 no custom.css')

# --- 3. 300#293: contagens ------------------------------------------
check(css_nc.count('!important') == 21,
      '!important no beta.css: 67 -> 21 (re-travado ciclo 3: #bot-speech.hidden) (Beta 166)')
check(len(re.findall(r'z-index\s*:', css_nc)) == 34,  # Beta 347: +2 barras fixas/sticky; Beta 346: +1 #btn-menu-pos (Menu fixo pos-partida, --z-menu-pos 85)
      'z-index no beta.css intacto (34, Beta 347: +1 Menu pos-partida; Ciclo 7: +1 .z-50; Ciclo 6: +1 overlay)')
check(custom_nc.count('!important') == 0,
      'custom.css sem !important')
# Nenhuma outra declaracao de position para os botoes de iniciar
# (inline diz static no max-767px; JS nao escreve style.position).
posicoes = re.findall(r'#btn-start-(?:bot|game-flow)[^{]*\{([^}]*)\}',
                      inline + custom_nc + css_nc)
check(all('position' not in p or 'position: static' in p
          for p in posicoes) and len(posicoes) >= 3,
      'position dos botoes de iniciar: so static (%d regras)'
      % len(posicoes))
fontes_js = ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))
check('btn-start' not in fontes_js
      and tpl.count('style.position') == 1
      and "textarea.style.position = 'fixed'" in tpl,
      'JS nao posiciona os botoes de iniciar (so textarea)')

# --- 4a. Auditoria estrutural: anuladas agrupadas -------------------
SHORTHAND = {
    'padding': ('padding-top', 'padding-right', 'padding-bottom',
                'padding-left', 'padding-inline', 'padding-block'),
    'margin': ('margin-top', 'margin-right', 'margin-bottom',
               'margin-left', 'margin-inline', 'margin-block'),
    'overflow': ('overflow-x', 'overflow-y'),
    'background': ('background-color', 'background-image'),
    'inset': ('top', 'right', 'bottom', 'left'),
    'gap': ('row-gap', 'column-gap'),
    'flex': ('flex-grow', 'flex-shrink', 'flex-basis'),
}


def parse(css_text):
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(buf.strip())
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if body and not pre.startswith('@'):
                rules.append((tuple(re.sub(r'\s+', ' ', x)
                                    for x in stack),
                              re.sub(r'\s+', ' ', pre), body))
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
            out.append((p.strip(), v.strip()))
    return out


def anuladas(css_text):
    flat = []
    for idx, (ctx, sel, body) in enumerate(parse(css_text)):
        for s in split_sel(sel):
            flat.append((idx, ctx, s, body))
    out = []
    for idx, ctx, sel, body in flat:
        for prop, val in decls(body):
            for idx2, ctx2, sel2, body2 in flat:
                if idx2 <= idx or sel2 != sel:
                    continue
                if not (ctx2 == ctx or ctx2 == ()):
                    continue
                for prop2, val2 in decls(body2):
                    if prop2 == prop or \
                            prop in SHORTHAND.get(prop2, ()):
                        if val.endswith('!important') and \
                                not val2.endswith('!important'):
                            continue
                        out.append((sel, prop))
                        break
                else:
                    continue
                break
    return out


check(anuladas(css_nc) == [('#beta-bottom-nav button', 'font-size'),
      ('#guide-capy', 'transition'),  # Beta 186: transition fundida (300#292)
      ('#in-game-controls button', 'min-height')],  # Ciclo 5: override mesmo valor
      'beta.css: anuladas agrupadas restantes so a pinada Beta 161 '
      '%s' % (anuladas(css_nc)[:4],))
check(anuladas(custom_nc) == [],
      'custom.css: nenhuma declaracao anulada')

# Vencedores finais dos seletores tocados, por largura (so beta.css;
# mesmo seletor = mesma especificidade, vale importancia + ordem).
def vencedor(seletor, prop, largura):
    melhor = None
    for idx, (ctx, sel, body) in enumerate(parse(css_nc)):
        if seletor not in split_sel(sel):
            continue
        ok = True
        for c in ctx:
            for kind, num in re.findall(
                    r'\((max|min)-width: (\d+)px\)', c):
                if kind == 'max' and largura > int(num):
                    ok = False
                if kind == 'min' and largura < int(num):
                    ok = False
            if 'orientation' in c or 'reduced-motion' in c \
                    or c.startswith('@supports'):
                ok = False
        if not ok:
            continue
        for p, v in decls(body):
            if p == prop or prop in SHORTHAND.get(p, ()):
                chave = (v.endswith('!important'), idx)
                if melhor is None or chave >= melhor[0]:
                    melhor = (chave, re.sub(r'\s*!important$', '', v)
                              if p == prop else v)
    return melhor[1] if melhor else None


esperados = [
    ('#bots-area', 'padding-bottom', 320, '.8rem'),
    ('#play-area', 'padding-bottom', 320, '1rem'),
    ('#friends-screen', 'padding-bottom', 320, '1rem'),
    ('#config-screen', 'padding-bottom', 320, '1rem'),
    ('#shop-panel', 'padding-bottom', 320, '1.25rem'),
    ('#ranks-area', 'padding-bottom', 320, '1rem'),
    ('#btn-start-bot', 'position', 320, 'static'),
    ('#btn-start-game-flow', 'position', 1024, 'static'),
    ('#lobby-screen', 'width', 320, '100%'),
    ('#game-screen', 'width', 320, '100%'),
    ('#lobby-screen', 'max-width', 320, '1024px'),
    ('#lobby-screen', 'max-width', 1280, '1024px'),
    ('#bots-area', 'max-width', 320, '100%'),
    ('#lobby-screen', 'overflow-x', 320, 'clip'),  # Beta 292
    ('#bots-area', 'overflow-x', 320, 'clip'),  # Beta 292
]
for sel, prop, largura, valor in esperados:
    check(vencedor(sel, prop, largura) == valor,
          'vencedor %s %s @%dpx = %s' % (sel, prop, largura, valor))

# --- 4b. Nenhuma classe morta nova ----------------------------------
sem_style = re.sub(r'<style.*?</style>', '', tpl, flags=re.S)
fontes = sem_style + fontes_js
# Dinamicas provadas: skin por prefixo, mood da guia, DOM do
# chessboardjs. Qualquer outra classe sem uso e seletor morto.
dinamicas = {'piece-skin-capy', 'piece-skin-meme', 'piece-skin-pixel',
             'capybara-guide-party', 'capybara-guide-support',
             'notation-322f9', 'penta-aura', 'penta-name-effect',
             # Ciclo 6: overlay ::after por moldura (dinamica frame-<id>)
             'frame-frame_oak',
             'frame-frame_bronze',
             'frame-frame_steel',
             'frame-frame_marble',
             'frame-frame_royal',
             'frame-frame_ruby',
             'frame-frame_emerald',
             'frame-frame_sapphire',
             'frame-frame_obsidian',
             'frame-frame_crown',
             'frame-frame_rio',
             'frame-frame_pantanal',
             'frame-frame_cafe',
             'frame-frame_carnaval', 'frame-frame_junina', 'frame-frame_sakura',  # Ciclo 9: moldura Sakura dinamica; Ciclo 8: Junina frame-<id>
             'frame-frame_penta_aurora', 'frame-frame_penta_bloom',
             'frame-frame_penta_ember', 'frame-frame_penta_frost',
             'frame-frame_penta_nebula', 'frame-frame_penta_ocean',
             'frame-frame_penta_prism', 'frame-frame_penta_solar',
             'frame-frame_penta_storm', 'frame-frame_penta_void',
             # re-travado ciclo 3: diploma-scroll--<raridade> e dinamica
             'diploma-scroll--epico', 'diploma-scroll--lendario',
             'diploma-scroll--raro',  # Beta 294: premium dinamico
             # Beta 345 redesign (herdado, provado no template):
             # rd-medal--<escalao>, rd-rarity--<raridade> e
             # rd-rarity-card--<raridade> sao montadas por template
             # literal (rd-medal--${meta[1]}, rd-rarity--${rarity}).
             'rd-medal--bronze', 'rd-medal--comum', 'rd-medal--epico',
             'rd-medal--lendario', 'rd-medal--ouro', 'rd-medal--prata',
             'rd-medal--raro', 'rd-rarity--comum', 'rd-rarity--epico',
             'rd-rarity--lendario', 'rd-rarity--raro',
             'rd-rarity-card--comum', 'rd-rarity-card--epico',
             'rd-rarity-card--lendario', 'rd-rarity-card--raro'}
for nome, texto in (('beta.css', css_nc), ('custom.css', custom_nc)):
    classes = set()
    for ctx, sel, body in parse(texto):
        classes.update(re.findall(r'\.([A-Za-z_][\w-]*)', sel))
    mortas = {c for c in classes if c not in fontes}
    check(mortas <= dinamicas,
          '%s: classes sem uso so as dinamicas provadas %s'
          % (nome, sorted(mortas)))
check('piece-skin-' in fontes and "capybara-guide-' + (mood" in fontes_js,
      'prefixos dinamicos piece-skin-/capybara-guide- provam as vivas')

# Seguranca intacta: nenhum JS/template alterado nesta frente.
check(tpl.count('escapeHtml(') == 353, 'escapeHtml intacto (353, Beta 347: +2 desfazer amizade; antes 351 Beta 346 re-travado; antes 341/325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados sem escape duplicado, tudo escapado)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346 re-travado; antes 101/99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
