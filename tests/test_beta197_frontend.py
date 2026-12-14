"""Beta 197 (frente frontend) — versoes alinhadas + auditoria XV.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XVII, diferente das Betas 175-196: toda referencia
for= de label no template aponta para id estatico do markup
ou criado pelo proprio JS (.id = 'x', setAttribute('id', 'x')
ou id="..." em string montada) — clique no rotulo sem campo
destino nao foca nem alterna o controle e falha em silencio
para quem depende do rotulo.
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
check('capybara-beta-shell-v295' in sw, 'SW cache v196')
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

# --- auditoria XVII: referencias for= de label resolvem --------------
fontes_js = tpl + ''.join(read('static', nome)
                          for nome in sorted(os.listdir(
                              os.path.join(ROOT, 'static')))
                          if nome.endswith('.js'))
ids_estaticos = set(re.findall(r'\bid="([^"]+)"', tpl))
criados = set(re.findall(r"\.id\s*=\s*['\"]([^'\"]+)['\"]",
                         fontes_js))
criados |= set(re.findall(
    r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]",
    fontes_js))
criados |= set(re.findall(r'\bid="([^"]+)"', fontes_js))
refs_for = set(re.findall(r'\bfor="([^"]+)"', tpl))
mortos = sorted(r for r in refs_for
                if r not in ids_estaticos and r not in criados)
check(not mortos,
      f'toda referencia for= de label resolve (mortas: {mortos})')
check(len(refs_for) >= 10,
      f'referencias for= auditadas ({len(refs_for)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 197 (frontend) verde.')
