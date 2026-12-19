"""Beta 162 (frente frontend): 300#295 alvos de toque de 44px.

Auditoria dos controles fora da partida: a altura ja era global
(button/.choice/select/summary/inputs/links legais em
capybara-custom.css), mas a LARGURA so valia para
button[aria-label] — botao de rotulo curto sem aria-label (ex.:
"Fixar" no chat do clube) podia ficar abaixo de 44px de largura, e
div clicavel com role="button" (perfil no cabecalho, card da loja)
e textarea escapavam do piso de altura. Agora:

1. button/.choice/select ganham min-width: 44px (a classe Tailwind
   .min-w-0, de especificidade maior, continua vencendo onde
   truncar nome longo e intencional);
2. [role="button"] e textarea ganham min-height: 44px;
3. auditoria estrutural: todo <a href> do template esta na lista
   coberta pela regra de links, todo <input> e de tipo coberto ou
   isento com motivo (checkbox pelo rotulo de 44px, file sr-only
   acionado por botao, hidden nao e alvo), nenhum <button> usa
   classe de largura fixa menor que 44px (w-0..w-10) e a barra
   inferior de 6 colunas cabe em 320px com celula >= 44px.

Sem texto novo visivel (sem i18n novo), sem emoji, sem polling;
escapeHtml/innerHTML intactos (nenhum JS alterado).

python tests/test_beta162_frontend.py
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
css = read('static', 'capybara-beta.css')
custom = read('static', 'capybara-custom.css')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- 1/2. Pisos novos ---------------------------------------------------
regras = re.findall(r'button, \.choice, select \{([^}]*)\}', custom)
check(any('min-height: 44px;' in r for r in regras)
      and any('min-width: 44px;' in r for r in regras),
      'button/.choice/select com min-height e min-width de 44px')
check('Beta 162 (300#295)' in custom, 'comentario Beta 162 no CSS')
# O escudo antigo continua: button[aria-label] (especificidade maior
# que .min-w-0) garante largura de botao so-icone mesmo com min-w-0.
check('button[aria-label] { min-width: 44px; }' in custom,
      'button[aria-label] min-width 44px mantido')
m = re.search(r'\[role="button"\], textarea \{([^}]*)\}', custom)
check(m is not None and 'min-height: 44px;' in m.group(1),
      '[role="button"] e textarea com min-height de 44px')
# Pisos anteriores que a auditoria pressupoe.
check('summary { min-height: 44px; }' in custom,
      'summary com min-height de 44px (Beta 153)')
check('label:has(> input[type="checkbox"]) {' in custom
      and 'min-height: 44px' in custom,
      'rotulo do checkbox com 44px (checkbox de 20px isento)')

# --- 3. Auditoria estrutural -------------------------------------------
# Todo link clicavel do template esta coberto pela regra de 44px
# (os demais href sao <link> de CSS/icone/manifest, nao alvo).
hrefs = set(re.findall(r'<a [^>]*href="([^"]*)"', tpl))
# Ciclo 5: /admin entra em cobertos, mas NAO na regra CSS de links:
# a regra declara display:inline-flex/padding com especificidade
# (0,1,1) > .hidden (0,1,0) e o botao Painel ADM apareceria para
# nao-admin. O alvo de 44px dele e provado no proprio anchor abaixo.
cobertos = {'/privacidade', '/termos', '/excluir-conta', '/admin'}
check(all(h in cobertos or h.endswith('/export.csv') for h in hrefs),
      'todo <a href> do template coberto pela regra de links 44px: '
      + repr(sorted(hrefs)))
for sel in ('a[href="/privacidade"]', 'a[href="/termos"]',
            'a[href="/excluir-conta"]', 'a[href$="/export.csv"]'):
    check(sel in custom, 'regra de link 44px cobre ' + sel)
check(re.search(r'<a id="btn-open-admin-panel" href="/admin"[^>]*'
                r'class="[^"]*min-h-\[44px\] inline-flex', tpl) is not None,
      'link /admin com min-h-[44px] inline-flex no anchor (sem regra CSS)')
check('a[href="/admin"]' not in custom,
      'sem a[href="/admin"] na regra CSS (quebraria o .hidden do Painel ADM)')

# Todo <input> do template: tipo coberto pela regra de inputs ou
# isento documentado (checkbox/file/hidden).
tipos = set(re.findall(r'<input[^>]*type="([^"]*)"', tpl))
cobertos_input = {'text', 'password', 'search', 'number', 'range'}
isentos = {'checkbox', 'file', 'hidden'}
# O unico tipo dinamico e o field() das configuracoes do clube:
# padrao 'text' e chamadas explicitas so com 'number' (cobertos).
dinamico = "${type || 'text'}"
check(tipos <= cobertos_input | isentos | {dinamico},
      'tipos de input cobertos/isentos: ' + repr(sorted(tipos)))
check(set(re.findall(r"field\('club-set-[^']*', [^)]*?, '(\w+)'\)",
                     tpl)) <= {'number'},
      'field() do clube so gera text (padrao) ou number')
check('class="sr-only"' in tpl and "getElementById('avatar-file').click()"
      in tpl,
      'input file sr-only acionado por botao (alvo e o botao)')

# Nenhum <button> com largura fixa abaixo de 44px (w-0..w-10 do
# Tailwind = 0..40px) no template nem no JS que gera botoes.
fontes = tpl + read('static', 'capybara-beta.js') \
    + read('static', 'capybara-puzzles.js') \
    + read('static', 'capybara-gambits.js') \
    + read('static', 'capybara-studies.js')
# (?<![\w-]) exclui min-w-0/max-w-*, que sao teto/piso de truncamento,
# nao largura fixa.
estreitos = [b for b in re.findall(r'<button\b[^>]*>', fontes)
             if re.search(r'class="[^"]*(?<![\w-])w-(?:[0-9]|10)\b', b)]
check(not estreitos,
      'nenhum <button> com classe w-0..w-10 (<44px): %d' % len(estreitos))

# role="button" existentes (perfil e card da loja) agora cobertos.
check(tpl.count('role="button"') >= 2,
      'divs role="button" presentes e cobertas pela regra nova')

# 320px: barra inferior de 6 colunas — padding 8px de cada lado e
# 5 gaps de 4px; celula = (320-16-20)/6 = 47,3px >= 44px, entao o
# min-width novo nao estoura a barra no menor aparelho.
check('#beta-bottom-nav .beta-nav-row { grid-template-columns: '
      'repeat(6, minmax(0, 1fr)); gap: 4px; }' in css,
      'barra inferior 6 colunas gap 4px (celula 47px em 320px)')
check((320 - 16 - 20) / 6 >= 44, 'conta da celula em 320px >= 44px')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
