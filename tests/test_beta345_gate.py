"""Gate literal da beta corrente: subir a beta exige editar este
arquivo junto de config/SW/assets (Ciclo 2 QA)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
from _versao import APP_VERSION, ASSET_V, SW_V  # noqa: E402

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


check(APP_VERSION == '0.9.0-beta.345', f'APP_VERSION literal {APP_VERSION}')
sw = read('static', 'sw.js')
check(f'capybara-beta-shell-{SW_V}' in sw, 'SW na mesma beta')
tpl = read('templates', 'index.html', 'index.html')
import re  # noqa: E402
asset_betas = set(re.findall(r'\?v=beta(\d+)', tpl))
check(asset_betas == {'345'}, f'assets todos beta345 ({asset_betas})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
