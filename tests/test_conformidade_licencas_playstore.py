"""Conformidade 354/355 (implementador A): licencas, Play Store, hashes.

Rodar direto: python tests/test_conformidade_licencas_playstore.py
Sem banco e sem rede.
"""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMIN = os.path.join(os.path.dirname(os.path.dirname(ROOT)),
                     'admin', 'capybara-admin')
if not os.path.isdir(ADMIN):  # copia de trabalho da rodada
    ADMIN = os.path.join(os.path.dirname(ROOT), 'work-admin')
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


lic = read('LICENSE')
check('GNU GENERAL PUBLIC LICENSE' in lic and 'Version 3, 29 June 2007' in lic,
      'LICENSE e a GPL-3 integral')
check(lic == read('licenses', 'GPL-3.0.txt'), 'licenses/GPL-3.0.txt identica')
check('CC0 1.0' in read('licenses', 'CC0-1.0.txt'), 'CC0 integral presente')
bsd = read('licenses', 'BSD-3-Clause-cburnett.txt')
check('Colin M.L. Burnett' in bsd and 'Neither the name' in bsd,
      'BSD-3 cburnett com titular')
notice = read('NOTICE.md')
for termo in ('GPL-3.0-or-later', 'github.com/Camargonten/capybarachess',
              'cburnett', 'BSD-3-Clause', 'Stockfish', '15.1-4',
              'direitos reservados', 'desligada'):
    check(termo in notice, f'NOTICE cita {termo}')
check('INCERTO' in read('ASSETS.md'), 'ASSETS marca incertezas')
third = read('licenses', 'THIRD_PARTY.md')
check('chess' in third and 'GPL-3.0' in third and 'jQuery' in third,
      'manifesto de terceiros gerado')
json.loads(read('licenses', 'third-party.json'))

manifest = json.loads(read('static', 'manifest.webmanifest'))
check('Beta' not in manifest['name'] + manifest['short_name'],
      'manifest sem Beta')
check(manifest['orientation'] == 'portrait'
      and manifest['categories'] == ['games'], 'manifest portrait/games')

twa = json.loads(read('playstore', 'twa-manifest.json'))
check(twa['packageId'] == 'br.com.capybarachess.app'
      and twa['host'] == 'capybarachess.onrender.com'
      and twa['targetSdkVersion'] >= 36, 'TWA dominio/pacote/target 36')
for loc in ('pt-BR', 'en-US'):
    base = ('playstore', 'store-listing', loc)
    check(len(read(*base, 'title.txt').strip()) <= 30, f'{loc} titulo <=30')
    check(len(read(*base, 'short-description.txt').strip()) <= 80,
          f'{loc} curta <=80')
    full = read(*base, 'full-description.txt')
    check(len(full) <= 4000 and 'kids' not in full.lower(),
          f'{loc} completa <=4000 sem Kids')
for form in ('data-safety', 'content-rating', 'target-audience',
             'app-access', 'closed-test'):
    check(os.path.exists(os.path.join(ROOT, 'playstore', 'forms',
                                      form + '.md')), f'form {form}')
check('12 testadores' in read('PLAYSTORE.md')
      and 'US$ 25' in read('PLAYSTORE.md'), 'PLAYSTORE pendencias Gabriel')

docker = read('Dockerfile')
check('stockfish=15.1-4' in docker and 'COPY licenses' in docker
      and 'stockfish-copyright' in docker
      and 'STOCKFISH_VERSION' in docker, 'Dockerfile pin+licencas+versao')
ignore = read('.dockerignore')
check('!NOTICE.md' in ignore and '!licenses/**' in ignore,
      '.dockerignore libera licencas')
check('ANDROID_PACKAGE_NAME' in read('render.yaml'), 'render.yaml Android')

from core import constants  # noqa: E402
check(not hasattr(constants, 'OLD_CLASSIC_LEGENDS'),
      'sem literais OLD_CLASSIC_LEGENDS')
hashes = constants.OLD_CLASSIC_LEGEND_HASHES
check(len(hashes) == len(constants.CLASSIC_LEGENDS) == 30
      and len(set(hashes)) == 30
      and all(re.fullmatch(r'[0-9a-f]{64}', h) for h in hashes),
      '30 hashes SHA-256 unicos')
check(constants.classic_legend_replacement('nome qualquer') is None
      and constants.classic_legend_replacement(None) is None,
      'replacement ignora desconhecido')
# Prova do mecanismo sem reintroduzir nome real: hash sintetico.
fake = hashlib.sha256('legado-sintetico'.encode()).hexdigest()
orig = constants.OLD_CLASSIC_LEGEND_HASHES
try:
    constants.OLD_CLASSIC_LEGEND_HASHES = (fake,) + orig[1:]
    check(constants.classic_legend_replacement('legado-sintetico')
          == constants.CLASSIC_LEGENDS[0], 'replacement casa pelo hash')
finally:
    constants.OLD_CLASSIC_LEGEND_HASHES = orig

sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import package_beta  # noqa: E402
names = {arc for _, arc in package_beta.iter_package_files(ROOT)}
for needed in ('LICENSE', 'NOTICE.md', 'ASSETS.md',
               'licenses/GPL-3.0.txt', 'playstore/twa-manifest.json'):
    check(any(n.endswith('/' + needed) for n in names),
          f'ZIP inclui {needed}')
check(not any(n.endswith('.keystore') for n in names), 'ZIP sem keystore')

with open(os.path.join(ADMIN, 'LICENSE'), encoding='utf-8') as fh:
    check('proprietario' in fh.read(), 'painel proprietario')
with open(os.path.join(ADMIN, 'Dockerfile'), encoding='utf-8') as fh:
    check('LICENSE NOTICE.md' in fh.read(), 'painel Dockerfile copia licenca')

print('FALHAS:', errors) if errors else print('TODOS OK')
raise SystemExit(1 if errors else 0)
