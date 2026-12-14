"""Beta 187 (frente frontend): 300#292/#297 + 300#300.

Uma fatoracao no beta.css, cascata identica (572 -> 571 regras
nas 4 fontes, 1525 -> 1524 declaracoes textuais):

- padding das areas no mobile: `#ranks-area, #clubs-area,
  #missions-area, #achievements-area` e `#friends-screen` tinham
  o mesmo `padding: 1rem` no mesmo @media (max-width: 767px);
  viraram uma regra so.

Prova de cascata (feita na rodada, antes/depois): mapa vencedor
por (contexto, seletor, propriedade) nas 4 fontes na ordem de
carga, 1914 entradas identicas (hash 8ddbe33f... nas duas).
Aqui os vencedores tocados ficam pinados e os totais
571/1524 travados.

Auditoria estrutural nova (300#300): interacao que falha em
silencio VIII, diferente das Betas 175-186: referencia ARIA
(aria-labelledby, aria-describedby, aria-controls, aria-owns,
aria-activedescendant) apontando para id que nao existe no
markup estatico nem e criado pelo JS (id= em template,
setAttribute('id', ...)) — rotulo/controle silenciosamente
perdido para tecnologia assistiva, analogo ao #id literal da
Beta 183 e a classe morta da Beta 186.

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta187_frontend.py
"""
import glob
import hashlib
import json
import os
import re
import sys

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
fontes = [('inline1', inlines[0]), ('custom', custom),
          ('inline2', inlines[1]), ('beta', css)]

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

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
        elif ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


winners = {}
total_regras = 0
total_decls = 0
for _name, text in fontes:
    for ctx, sel, body in parse(text):
        total_regras += 1
        decls = {}
        for d in body.split(';'):
            if ':' in d:
                k, v = d.split(':', 1)
                decls[k.strip()] = re.sub(r'\s+', ' ', v.strip())
                total_decls += 1
        for one in split_sel(sel):
            for k, v in decls.items():
                winners[(ctx, one, k)] = v

check(len(winners) == 2119, 'mapa de vencedores com 2119 entradas (Beta 321: regras pos-partida/timeout) (Beta 297: rolagem rank) (Beta 294: pos-jogo sticky)')
hash_map = hashlib.sha256(json.dumps(
    {str(k): v for k, v in sorted(winners.items())},
    sort_keys=True).encode()).hexdigest()
check(hash_map.startswith('fe5844fb'),  # Beta 297: rolagem rank  # Beta 321: regras pos-partida/timeout
      'mapa de vencedores re-travado na Beta 298 (pos-jogo/game-screen)')
check(total_regras == 620, '620 regras (Beta 321: folha/timeout) (Beta 298) (Beta 297: lista rola com a pagina no celular) nas 4 fontes (Beta 294)')
check(total_decls == 1669, '1669 declaracoes (Beta 321) (Beta 298) nas 4 fontes')

ctx_mobile = ('@media (max-width: 767px)',)
for seletor in ('#ranks-area', '#clubs-area', '#missions-area',
                '#achievements-area', '#friends-screen'):
    check(winners.get((ctx_mobile, seletor, 'padding')) == '1rem',
          'vencedor padding 1rem de %s no mobile' % seletor)
check(css.count('#ranks-area, #clubs-area, #missions-area, '
                '#achievements-area,\n  #friends-screen '
                '{ padding: 1rem; }') == 1,
      'regra combinada do padding uma vez')
check(css.count('#friends-screen { padding: 1rem; }') == 1,
      'corpo do padding uma vez so no beta.css (gemea removida)')

# --- auditoria estrutural VIII: referencia ARIA sem destino ------------
js_texts = re.findall(r'<script[^>]*>(.*?)</script>', tpl, re.S)
for path in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    with open(path, encoding='utf-8') as f:
        js_texts.append(f.read())
js = '\n'.join(js_texts)

referenciados = set()
for attr in ('aria-labelledby', 'aria-describedby', 'aria-controls',
             'aria-owns', 'aria-activedescendant'):
    for m in re.findall(attr + r'="([^"]+)"', tpl):
        referenciados.update(m.split())
    for m in re.findall(attr + r"='([^']+)'", tpl):
        referenciados.update(m.split())

existentes = set(re.findall(r'id="([^"]+)"', tpl))
existentes.update(re.findall(r"id='([^']+)'", tpl))
existentes.update(re.findall(r'id\s*=\s*\\"([A-Za-z][\w-]*)', js))
existentes.update(re.findall(r"id\s*=\s*'([A-Za-z][\w-]*)", js))
existentes.update(re.findall(r"id\s*=\s*\"([A-Za-z][\w-]*)", js))
existentes.update(re.findall(
    r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]", js))

sem_destino = sorted(referenciados - existentes)
check(not sem_destino,
      'nenhuma referencia ARIA sem destino (%s)' % sem_destino)
check(referenciados, 'auditoria encontrou referencias ARIA no markup')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 187 (frontend) verde.')
