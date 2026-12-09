"""Beta 38: sem emojis no jogo, ícones SVG e fila sem empilhar consultas."""
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


emoji = re.compile(r'[\U0001F000-\U0001FAFF\uFE0F]')
for parts in [
    ('templates', 'index.html', 'index.html'),
    ('static', 'capybara-beta.js'),
    ('static', 'capybara-studies.js'),
    ('static', 'capybara-gambits.js'),
    ('core', 'constants.py'),
    ('core', 'analysis.py'),
]:
    check(not emoji.search(read(*parts)), 'sem emoji em ' + '/'.join(parts))

beta_js = read('static', 'capybara-beta.js')
check('NAV_ICONS' in beta_js and '<svg class="beta-svg-icon"' in beta_js,
      'navegação usa ícones SVG desenhados')
check('.beta-svg-icon' in read('static', 'capybara-beta.css'),
      'ícone SVG tem tamanho fixo no CSS')

html = read('templates', 'index.html', 'index.html')
check('rankedQueuePollInFlight' in html, 'fila ranqueada não empilha consultas')
check('beta38' in html, 'assets na versão beta38')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta38 ok')
