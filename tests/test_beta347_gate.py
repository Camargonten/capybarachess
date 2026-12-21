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


check(APP_VERSION == '0.9.0-beta.347', f'APP_VERSION literal {APP_VERSION}')
sw = read('static', 'sw.js')
check(f'capybara-beta-shell-{SW_V}' in sw, 'SW na mesma beta')
tpl = read('templates', 'index.html', 'index.html')
import re  # noqa: E402
asset_betas = set(re.findall(r'\?v=beta(\d+)', tpl))
check(asset_betas == {"347"}, f'assets todos beta347 ({asset_betas})')

# Beta 347: navegacao da analise logo abaixo do tabuleiro, antes do resumo
check(tpl.index('id="replay-board-wrap"') < tpl.index('id="replay-nav"') < tpl.index('id="replay-analysis-summary"'),
      'navegacao da analise entre tabuleiro e resumo')
check('section-action-bar' in tpl, 'barra de acao sticky nas secoes')
check('value="2300" data-name="Rafachess"' in tpl, 'Rafachess 2300 na grade')
api = read('blueprints', 'admin_api.py')
check("'/admin-api/bugs'" in api or '"/admin-api/bugs"' in api or '/admin-api/bugs' in api, 'rota de bugs na API interna')
check('admin_api_bugs' in read('xadrez.py'), 'endpoint de bugs registrado')

# Beta 347 volta 1 do juiz: gate cobre o escopo inteiro
for rel in [('static','capybara-beta.css'),('static','capybara-beta.js'),
            ('static','capybara-kids.js'),('templates','index.html','admin.html'),
            ('templates','index.html','legal','base.html')]:
    check('?v=beta346' not in read(*rel), f'sem beta346 residual em {"/".join(rel)}')
for lang in ('zh','uk','tr','ar'):
    src = read('static','i18n',f'{lang}.js')
    check('"Desfazer amizade"' in src.split('"additional"')[-1], f'frases novas em additional ({lang})')
for lang in ('en','es','fr','ru','de','hi','zh','uk','tr','ar'):
    check('Fundar Clube (600 Camarcoins)' in read('static','i18n',f'{lang}.js'), f'fundar clube traduzido ({lang})')
check('beta.347' in read('BETA_CHANGELOG.md').splitlines()[0], 'changelog no topo 347')
arq = read('ARQUITETURA.txt')
check('Admin Beta 348 + Chess Beta 347' in arq and 'Beta 347 (jogo) + Admin Beta 348' in arq, 'ARQUITETURA deploy/secao10 347/348')
check("btn.textContent.startsWith(reviewText().loading)" in tpl, 'pageshow destrava botao com ETA')
const = read('core','constants.py')
check("2300" in const and "'Rafachess'" in const, 'Rafachess 2300 nas constantes')
check('readonly' in api.split('/admin-api/bugs')[1][:2000], 'bugs fora do readonly')

import subprocess  # noqa: E402
for js in ('i18n_coverage_test.js', 'sw_test.js'):
    r = subprocess.run(['node', os.path.join(ROOT, 'tests', js)], capture_output=True)
    check(r.returncode == 0, f'node {js} verde')
check('replayEtaTimer' in tpl, 'timer ETA limpavel no pageshow')

# volta 2: nome nao-definido em admin_api (total na funcao errada)
import ast  # noqa: E402
tree = ast.parse(api)
for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
    assigned = {a.id for a in ast.walk(fn) if isinstance(a, ast.Name) and isinstance(a.ctx, ast.Store)}
    assigned |= {a.arg for a in fn.args.args}
    loaded = {a.id for a in ast.walk(fn) if isinstance(a, ast.Name) and isinstance(a.ctx, ast.Load)}
    check('total' not in loaded or 'total' in assigned, f'total definido em {fn.name}')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
