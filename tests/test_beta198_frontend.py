"""Beta 198 (frente frontend) — versoes alinhadas + auditoria XVIII.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XVIII, diferente das Betas 175-197: toda consulta
literal getElementById('x') no template e nos JS estaticos
aponta para id estatico do markup ou criado pelo proprio JS
(.id = 'x', setAttribute('id', 'x') ou id="..." em string
montada) — consulta a id inexistente devolve null e o codigo
que a usa quebra ou some em silencio. Diferente da auditoria
XIII (querySelector('#id')): outra API, outros pontos de
chamada.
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


check(re.search(r"APP_VERSION = '0\.9\.0-beta.297'",
                read('core', 'config.py')) is not None,
      'APP_VERSION beta.204')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v298' in sw, 'SW cache v198')
tpl = read('templates', 'index.html', 'index.html')
check(set(re.findall(r'\?v=(beta\d+)', sw)) == {'beta297'},
      'precache do SW todo em beta199')
check(set(re.findall(r'\?v=(beta\d+)', tpl)) == {'beta297'},
      'assets do template todos em beta199')

regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

ids = re.findall(r'\bid="([^"]+)"', tpl)
check(len(ids) == 560, f'560 ids (Beta 297: tempo personalizado min/s) estaticos no template ({len(ids)})')
check(len(ids) == len(set(ids)), 'nenhum id duplicado no template')

# --- auditoria XVIII: consultas getElementById literais resolvem -------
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
refs_gebi = set(re.findall(
    r"getElementById\(\s*['\"]([^'\"]+)['\"]", fontes_js))
mortos = sorted(r for r in refs_gebi
                if r not in ids_estaticos and r not in criados
                # Beta 296: prefixos de aba montados dinamicamente
                # (achievements-tab-<aba>, gift-tab-<categoria>).
                and not (r.endswith('-') and any(
                    i.startswith(r) for i in ids_estaticos | criados)))
check(not mortos,
      f'toda consulta getElementById literal resolve (mortas: {mortos})')
check(len(refs_gebi) >= 100,
      f'consultas getElementById auditadas ({len(refs_gebi)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 198 (frontend) verde.')
