"""Beta 190 (frente frontend) — versoes alinhadas + auditoria X.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio X, diferente das Betas 175-189: seletor de atributo
[data-...] consultado no markup, nos JS estaticos ou nos CSS
cujo atributo nunca existe no markup estatico nem e criado
pelo JS (dataset.<camel>, setAttribute('data-...') ou markup
montado em string com data-...=) — consulta/seletor morto em
silencio, analogo ao id morto da Beta 183, a classe morta da
Beta 186, a referencia ARIA sem destino da Beta 187 e o asset
404 da Beta 189. A familia dinamica ' data-beta-' + kind do
capybara-beta.js satisfaz os data-beta-* montados em string.

python tests/test_beta191_frontend.py
"""
import glob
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
check('capybara-beta-shell-v295' in sw, 'SW cache v191')
tpl = read('templates', 'index.html', 'index.html')
check(set(re.findall(r'\?v=(beta\d+)', sw)) == {'beta295'},
      'precache do SW todo em beta191')
check(set(re.findall(r'\?v=(beta\d+)', tpl)) == {'beta295'},
      'assets do template todos em beta191')

regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

ids = re.findall(r'\bid="([^"]+)"', tpl)
check(len(ids) == 550, f'550 ids (Beta 295: coordenadas/stockfish/replay) estaticos no template ({len(ids)})')
check(len(ids) == len(set(ids)), 'nenhum id duplicado no template')

# --- auditoria X: seletor [data-...] com atributo real ------------------
fontes = tpl + ''.join(read('static', nome)
                       for nome in sorted(os.listdir(
                           os.path.join(ROOT, 'static')))
                       if nome.endswith(('.js', '.css')))
seletores = set(re.findall(r'\[(data-[\w-]+)', fontes))


def _camel_para_kebab(nome):
    return re.sub(r'(?<!^)(?=[A-Z])', '-', nome).lower()


criados = set()
criados.update(re.findall(r"setAttribute\(\s*['\"](data-[\w-]+)['\"]", fontes))
criados.update('data-' + _camel_para_kebab(prop)
               for prop in re.findall(r'\bdataset\.(\w+)', fontes))
criados.update(re.findall(r'\b(data-[\w-]+)=', fontes))
# Familia montada por concatenacao (' data-beta-' + kind): o
# prefixo data-beta- cria qualquer data-beta-* da familia.
prefixos_dinamicos = set(re.findall(r"['\"] (data-[\w-]+-)['\"]\s*\+",
                                    fontes))
check('data-beta-' in prefixos_dinamicos,
      'familia dinamica data-beta- montada no JS')


def _atributo_existe(attr):
    if re.search(rf'\b{re.escape(attr)}(?=[\s=>])', tpl):
        return True
    if attr in criados:
        return True
    return any(attr.startswith(prefixo) for prefixo in prefixos_dinamicos)


mortos = sorted(attr for attr in seletores if not _atributo_existe(attr))
check(not mortos,
      f'todo seletor [data-...] tem atributo real (mortos: {mortos})')
check(len(seletores) >= 6,
      f'seletores [data-...] auditados ({len(seletores)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 190 (frontend) verde.')
