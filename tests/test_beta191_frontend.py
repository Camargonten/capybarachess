"""Beta 191 (frente frontend) — versoes alinhadas + auditoria XI.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XI, diferente das Betas 175-190: todo
getElementById('...') literal no markup inline ou nos JS
estaticos aponta para id que existe no markup estatico ou e
criado pelo proprio JS (markup montado com id="...", atribuicao
.id = '...' ou setAttribute('id', ...)) — consulta morta em
silencio, analoga ao seletor #id da Beta 183 (querySelector/$),
a classe morta da Beta 186 e ao seletor [data-...] da Beta 190.
Chamadas com variavel/concatenacao ficam fora (dinamicas).

python tests/test_beta191_frontend.py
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

# --- auditoria XI: getElementById literal com destino real -------------
fontes = tpl + ''.join(read('static', nome)
                       for nome in sorted(os.listdir(
                           os.path.join(ROOT, 'static')))
                       if nome.endswith('.js'))
refs = set(re.findall(r"""getElementById\(\s*['"]([^'"]+)['"]\s*\)""",
                      fontes))
criados = set(re.findall(r"""\bid\s*=\s*["']([^"']+)["']""", fontes))
criados.update(re.findall(r"""\.id\s*=\s*["']([^"']+)["']""", fontes))
criados.update(re.findall(
    r"""setAttribute\(\s*['"]id['"]\s*,\s*['"]([^'"]+)['"]""", fontes))
existentes = set(ids) | criados
mortos = sorted(ref for ref in refs if ref not in existentes)
check(not mortos,
      f'todo getElementById literal resolve (mortos: {mortos})')
check(len(refs) >= 300,
      f'getElementById literais auditados ({len(refs)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 191 (frontend) verde.')
