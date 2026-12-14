"""Beta 193 (frente frontend) — versoes alinhadas + auditoria XIII.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XIII, diferente das Betas 175-192: todo token #id em
seletor literal de querySelector/querySelectorAll no markup
inline ou nos JS estaticos resolve para id do markup ou criado
pelo JS (id="..." em string, .id = ou setAttribute('id', ...))
— seletor sem destino devolve null/vazio em silencio.
Seletores montados em variavel ficam fora (dinamicos).

python tests/test_beta199_frontend.py
"""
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
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as handle:
        return handle.read()


check(re.search(r"APP_VERSION = '0\.9\.0-beta.295'",
                read('core', 'config.py')) is not None,
      'APP_VERSION beta.204')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v295' in sw, 'SW cache v193')
tpl = read('templates', 'index.html', 'index.html')
check(set(re.findall(r'\?v=(beta\d+)', sw)) == {'beta295'},
      'precache do SW todo em beta199')
check(set(re.findall(r'\?v=(beta\d+)', tpl)) == {'beta295'},
      'assets do template todos em beta199')

regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

ids = re.findall(r'\bid="([^"]+)"', tpl)
check(len(ids) == 550, f'550 ids (Beta 295: coordenadas/stockfish/replay) estaticos no template ({len(ids)})')
check(len(ids) == len(set(ids)), 'nenhum id duplicado no template')

# --- auditoria XIII: #id de querySelector literal resolve ---------------
fontes = tpl + ''.join(read('static', nome)
                       for nome in sorted(os.listdir(
                           os.path.join(ROOT, 'static')))
                       if nome.endswith('.js'))
criados = set(re.findall(r'id="([^"]+)"', fontes))
criados |= set(re.findall(r"\.id\s*=\s*['\"]([^'\"]+)['\"]", fontes))
criados |= set(re.findall(
    r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]", fontes))
seletores = re.findall(
    r"querySelector(?:All)?\(\s*['\"]([^'\"]+)['\"]", fontes)
tokens = set()
for seletor in seletores:
    tokens.update(re.findall(r'#([A-Za-z0-9_-]+)', seletor))
mortos = sorted(token for token in tokens
                if token not in ids and token not in criados)
check(not mortos,
      f'todo #id de querySelector literal resolve (mortos: {mortos})')
check(len(tokens) >= 15,
      f'#ids literais de querySelector auditados ({len(tokens)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 193 (frontend) verde.')
