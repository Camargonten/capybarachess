"""Beta 39: traduções das telas, conquistas e navegação nos 7 idiomas."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


html = read('templates', 'index.html', 'index.html')
html = __import__('i18n_fonte').com_dicionarios(html)  # Beta 293 (item 6)
check('loadI18nLanguage' in html, 'dicionário de traduções da Beta 39 presente')
for phrase in ['Selos de Bots', 'Estudos de gambitos', 'Revisar partida', 'Bloqueada']:
    check(phrase in html, f'texto traduzido: {phrase}')
check('localizeMissionTitle' in html, 'missões traduzidas por padrão')
check('localizeSealDescription' in html, 'selos de bots traduzidos')
check('beta' in html, 'assets versionados')
check('clubBadgeSvg' in html, 'brasões dos clubes em SVG')

beta_js = read('static', 'capybara-beta.js')
check('NAV_LABELS' in beta_js, 'navegação com rótulos por língua')
for lang in ['pt', 'en', 'es', 'fr', 'ru', 'de', 'hi']:
    check(f"{lang}: {{ play:" in beta_js, f'rótulos de navegação em {lang}')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta39 ok')
