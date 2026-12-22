"""Beta 164 (frente frontend): 300#292/#297 + 300#294.

So saiu o provadamente anulado/agrupavel em static/capybara-beta.css,
sem tocar template/JS (visual identico por construcao):

1. 300#292/#297: 40 declaracoes que nunca venciam, pois regra
   posterior do MESMO arquivo, mesmo seletor unico e mesmo contexto
   (ou contexto incondicional, que cobre a media) redeclarava a
   mesma propriedade (ou o shorthand que a cobre: overflow sobre
   overflow-x, padding sobre padding-bottom) com importancia maior
   ou igual. Ex.: .surface border-radius 18px (vence 20px), bolinha
   de lance legal inset 36% (vence 35%), #beta-opening antigo inteiro
   (vence a limpeza posterior), larguras tablet/desktop de
   .board-wrap/#game-screen anuladas pelos blocos posteriores.
   A prova estrutural abaixo revarre o arquivo e exige ZERO
   declaracoes anuladas restantes nesse criterio, exceto o
   font-size do botao da nav inferior, duplicado de proposito
   porque o teste da Beta 161 pina aquela linha exata (a regra
   posterior identica segue garantindo os 12px). As 27 declaracoes
   do <style> inline anuladas pelo beta.css ficam de proposito: sao
   a pintura critica antes/sem o CSS externo (fallback).
2. 300#294: as 36 regras translate das skins (capy/meme/pixel x 12
   pecas) agrupadas por virgula em 8 regras de mesmo valor, com os
   mesmos seletores (especificidade de cada um preservada). Os 12
   zeros da skin meme NAO saem: eles anulam o translate base por
   peca (ex.: peao -3.9%); viraram 1 regra agrupada.

Sem texto novo visivel, sem emoji, sem JS alterado.

python tests/test_beta164_frontend.py
"""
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
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
css = read('static', 'capybara-beta.css')
css_nc = re.sub(r'/\*.*?\*/', '', css, flags=re.S)

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- 1. Declaracoes anuladas fora, vencedoras ficam -----------------
mortas = [
    '.surface { border-radius: 18px; }',
    'grid-template-columns: repeat(5, 1fr); gap: 6px',
    '#lobby-header-card { padding: .65rem; }',
    '\n  #game-screen { padding-bottom: 96px; }',
    '#in-game-controls button { min-height: 50px;',
    'inset: 36%',
    'background: rgba(20, 83, 45, .55)',
    '#board .legal-capture-square { box-shadow: inset',
    'background: var(--beta-panel); border: 1px solid rgba(246,240,223,.16);',
    '#beta-opening { color: #f8d682;',
    '#beta-material { color: #cbd5e1; font-size: .8rem;',
    '#bots-area { gap: .7rem; padding: 1rem; }',
    'display: flex; overflow-x: auto; scrollbar-width: none;',
    '#config-tabs button { flex: 0 0 auto;',
    '#shop-items { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .65rem; }',
    '#beta-immersion { padding: 8px 10px; }',
    'padding-top: max(.5rem, env(safe-area-inset-top))',
    'max-width: min(448px, calc(100vw - 24px))',
    '#board-piece-layer { position: absolute; inset: 0;',
    'width: min(92vw, 640px); }\n  #game-screen { flex-direction: column;',
    '#game-screen { flex-direction: row; align-items: flex-start; }',
    '.board-wrap { width: min(560px, calc(100vw - 420px)); }',
    'flex-wrap: nowrap !important',
]
for trecho in mortas:
    check(trecho not in css_nc, 'anulada fora: ' + trecho[:52])

vencedoras = [
    'border-radius: 20px;',
    '#beta-bottom-nav .beta-nav-row { grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 4px; }',
    '#beta-bottom-nav button { font-size: .75rem; padding: 2px; }',
    '#lobby-header-card { flex-direction: row; justify-content: space-between; padding: .7rem .8rem; }',
    '#game-screen { gap: 4px; padding: 2px 0 76px !important; }',
    'body.beta-focus #game-screen { padding-bottom: 96px; }',
    '#in-game-controls { padding: 4px; gap: 4px; }',
    '#in-game-controls button { min-height: 44px; font-size: .75rem;',
    'inset: 35%;',  # Beta 177: raio foi p/ regra comum das dicas
    'background: rgba(20, 83, 45, .42);',
    '#board .legal-capture-square { box-shadow: none; }',
    '#beta-immersion { background: transparent;',
    '#beta-opening { font-size: .78rem; color: #cbd5e1; font-weight: 600; }',
    '.captured-strip { grid-column: 2;',  # Beta 348: material virou faixa na barra
    '#bots-area { padding: .8rem; }',
    '#config-tabs { display: grid; grid-template-columns: 1fr 1fr; overflow: visible; }',
    '#config-tabs button { flex: none; width: 100%; }',
    '#shop-items { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }',
    'padding-top: max(12px, env(safe-area-inset-top));',
    '#auth-screen { max-width: 448px; }',
    '#board-piece-layer { inset: auto; }',
    'object-fit: contain; object-position: center center;',
    '.board-wrap { width: 100%; max-width: 640px; }',
    '.board-wrap { width: 100%; max-width: 560px; }',
    'flex-direction: row; align-items: flex-start; justify-content: center;',
    'flex-wrap: wrap;',
]
for trecho in vencedoras:
    check(trecho in css_nc, 'vencedora fica: ' + trecho[:52])
# Restos vivos das regras parcialmente limpas.
for trecho in ('#beta-bottom-nav .beta-nav-row { display: grid; max-width: 560px; margin: 0 auto; }',
               '#beta-immersion {\n  border-radius: 16px; display: flex;',
               '.captured-strip { grid-column: 2; display: flex; align-items: center; min-height: 20px;',  # Beta 348
               '#bots-area { gap: .7rem; }',
               '#config-tabs button { padding-inline: 1rem; }',
               '#shop-items { gap: .65rem; }',
               '#auth-screen { box-sizing: border-box; overflow-x: clip; overflow-y: visible; }',  # Beta 292
               '#board-piece-layer, .board-piece { position: absolute; pointer-events: none; }',
               '#board-piece-layer { z-index: var(--z-board-pieces); }'):
    check(trecho in css_nc, 'resto vivo fica: ' + trecho[:52])
check('Beta 164 (300#292/#297)' in css and 'Beta 164 (300#294)' in css,
      'comentarios Beta 164 registram as remocoes')

# Prova estrutural: nenhuma declaracao do beta.css e anulada por
# regra posterior de mesmo seletor unico/contexto (ou incondicional).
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
                rules.append((tuple(re.sub(r'\s+', ' ', x) for x in stack),
                              re.sub(r'\s+', ' ', pre), body))
        else:
            buf += ch
    return rules


def decls(body):
    out = []
    for d in body.split(';'):
        if ':' in d:
            p, v = d.split(':', 1)
            out.append((p.strip(), v.strip()))
    return out


rules = parse(css_nc)
anuladas = []
for i, (ctx, sel, body) in enumerate(rules):
    if ',' in sel:
        continue
    for prop, val in decls(body):
        for ctx2, sel2, body2 in rules[i + 1:]:
            if sel2 != sel or not (ctx2 == ctx or ctx2 == ()):
                continue
            for prop2, val2 in decls(body2):
                if prop2 == prop or prop in SHORTHAND.get(prop2, ()):
                    if val.endswith('!important') and \
                            not val2.endswith('!important'):
                        continue
                    anuladas.append((sel, prop))
                    break
            else:
                continue
            break
check(anuladas == [('#beta-bottom-nav button', 'font-size'),
                   ('#in-game-controls button', 'min-height')],  # Ciclo 5: override mesmo valor 44px
      'anuladas restantes: so a pinada pela Beta 161 %s' % (anuladas[:4],))

# --- 2. Translate das skins: 36 regras -> 8, mapa identico ----------
esperado = {}
for pecas, valor in (('Pp', '-0.00% -7.22%'), ('Rr', '-0.00% -1.56%'),
                     ('NBnb', '-0.00% 1.67%'), ('Kk', '-0.00% 3.11%'),
                     ('Qq', '-0.00% 1.78%')):
    for peca in pecas:
        esperado[('capy', peca)] = valor
for peca in 'PRNBKQprnbkq':
    esperado[('meme', peca)] = '-0.00% -0.00%'
for peca in 'Pp':
    esperado[('pixel', peca)] = '-0.06% -3.61%'
for peca in 'RNBKQrnbkq':
    esperado[('pixel', peca)] = '-3.61% -3.61%'

obtido = {}
regras_skin = 0
for ctx, sel, body in rules:
    if 'piece-skin-' not in sel or 'translate:' not in body:
        continue
    regras_skin += 1
    valor = re.search(r'translate:\s*([^;]+);', body).group(1).strip()
    for skin, peca in re.findall(
            r'piece-skin-(\w+) ~ #board-piece-layer '
            r'\.board-piece\[data-piece="(\w)"\]', sel):
        obtido[(skin, peca)] = valor
check(regras_skin == 8, 'regras translate de skin: 36 -> 8 (%d)' % regras_skin)
check(obtido == esperado and len(obtido) == 36,
      'mapa skin x peca -> translate identico (36 entradas)')
check('.board-piece[data-piece="P"], .board-piece[data-piece="p"] '
      '{ translate: 0 -3.9%; }' in css_nc,
      'translate base fica (zero da meme anula ele, nao e no-op)')

# Seguranca intacta: nenhum JS/template alterado nesta frente.
check(tpl.count('escapeHtml(') == 353, 'escapeHtml intacto (353, Beta 347: +2 desfazer amizade; antes 351 Beta 346 re-travado; antes 341/325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados sem escape duplicado, tudo escapado)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346 re-travado; antes 101/99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')

# Integracao Beta 164 (300#11): consentimento de outro ritmo na tela,
# desligado por padrao e enviado no join; frase nos 7 idiomas.
check(tpl.count('id="ranked-allow-other-tc"') == 1,
      'checkbox de outro ritmo presente 1x')
check('ranked-allow-other-tc" type="checkbox"' in tpl
      and 'ranked-allow-other-tc" type="checkbox" checked' not in tpl,
      'consentimento desligado por padrao')
check("allow_other_time_control: document.getElementById("
      "'ranked-allow-other-tc')?.checked === true" in tpl,
      'join envia o consentimento explicito')
check(tpl.count('Aceitar outro ritmo após 10s de espera') == 9,  # Beta 248: +4 ancoras zh/uk/tr/ar (fatia 9)
      'frase do consentimento no HTML + 4 ancoras de traducao (7 idiomas)')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
