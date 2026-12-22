"""Gate literal da beta corrente: subir a beta exige editar este
arquivo junto de config/SW/assets/docs (Ciclo 2 QA).

Beta 349 (jogo) + Admin Beta 350 (painel): trilha sequencial
completa dos gambitos. O gate da 348 foi
substituido por este (padrao: um gate literal, o da beta corrente).
"""
import ast
import os
import re
import subprocess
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


# --- renumeracao 349/350 (checklist ARQUITETURA secao 7) ---
check(APP_VERSION == '0.9.0-beta.349', f'APP_VERSION literal {APP_VERSION}')
check(ASSET_V == 'beta349' and SW_V == 'v349', 'ASSET_V/SW_V derivados 349')
sw = read('static', 'sw.js')
check(f'capybara-beta-shell-{SW_V}' in sw, 'SW CACHE_NAME na mesma beta')
tpl = read('templates', 'index.html', 'index.html')
asset_betas = set(re.findall(r'\?v=beta(\d+)', tpl))
check(asset_betas == {"349"}, f'assets todos beta349 ({asset_betas})')
for asset in ('capybara-studies.js', 'capybara-gambits.js',
              'capybara-puzzles.js', 'capybara-beta.css',
              'capybara-beta.js'):
    check(f'/static/{asset}?v=beta349' in tpl, f'{asset} ?v=beta349')
for rel in [('static', 'capybara-beta.css'), ('static', 'capybara-beta.js'),
            ('static', 'capybara-kids.js'), ('static', 'sw.js'),
            ('templates', 'index.html', 'admin.html'),
            ('templates', 'index.html', 'legal', 'base.html')]:
    src = read(*rel)
    check('?v=beta348' not in src and '?v=beta347' not in src,
          f'sem beta348/347 residual em {"/".join(rel)}')
check('beta.349' in read('BETA_CHANGELOG.md').splitlines()[0]
      and 'Admin Beta 350' in read('BETA_CHANGELOG.md').splitlines()[0],
      'changelog no topo 349/350')
arq = read('ARQUITETURA.txt')
check('Admin Beta 350 + Chess Beta 349' in arq
      and 'Beta 349 (jogo) + Admin Beta 350' in arq
      and '?v=350 no painel' in arq and '?v=beta349' in arq,
      'ARQUITETURA deploy/secao10/cache 349/350')
check('Beta 349' in read('README.md') and '350' in read('README.md'),
      'README jogo 349/350')
check('Beta 349' in read('render.yaml') and 'painel Beta 350' in read('render.yaml'),
      'render.yaml 349/350')
check('beta.349' in read('.env.example') and 'Admin Beta 350' in read('.env.example'),
      '.env.example jogo 349/350')

# --- escopo 349: trilha de gambitos (+ regressoes 348/347) ---
beta_js = read('static', 'capybara-beta.js')
check('function materialSummary(fen)' in beta_js
      and 'captured-strip' in tpl and 'captured-replay-top' in tpl,
      'material nas barras + replay')
studies = read('static', 'capybara-studies.js')
check('teach_until' in studies and 'gambitVariantRepeated' in studies
      and 'nextLesson' in studies and 'gambitStageById' in studies,
      'trilha sequencial + retomada dos gambitos')
gambits = read('static', 'capybara-gambits.js')
check('teach_until' in gambits and 'trap_avoid' in gambits
      and 'reply_notes' in gambits and 'recognition' in gambits,
      'dados: teach_until/trap_avoid/notas/reconhecimento')
check('function cancelReplayAnalysis' not in tpl
      and "route('/game/<int:game_id>/analysis/cancel'" not in read('blueprints', 'game.py'),
      'QA-A3 mortos removidos (cancelamento de analise)')
check('preview_outcomes' not in read('core', 'rating.py')
      and 'user_opted_out_direct_challenges' not in read('core', 'db.py'),
      'QA-A3 mortos removidos (back)')
api = read('blueprints', 'admin_api.py')
check('/admin-api/bugs' in api, 'rota de bugs na API interna (347)')
check('TRIM' in api.split('/admin-api/bugs')[1][:4000],
      'QA-B2 filtro de bugs com TRIM')
# regressoes da 347 que o gate anterior travava
check(tpl.index('id="replay-board-wrap"') < tpl.index('id="replay-nav"')
      < tpl.index('id="replay-analysis-summary"'),
      'navegacao da analise entre tabuleiro e resumo (347)')
check('value="2300" data-name="Rafachess"' in tpl, 'Rafachess 2300 (347)')

# --- painel ao lado (quando presente): 350 + catalogo 95/113 ---
admin = os.path.join(os.path.dirname(ROOT), 'capybara-admin')
if os.path.isfile(os.path.join(admin, 'app.py')):
    def aread(*parts):
        with open(os.path.join(admin, *parts), encoding='utf-8') as fh:
            return fh.read()
    check("APP_VERSION = 'Beta 350'" in aread('app.py'),
          'painel APP_VERSION Beta 350')
    portal = aread('templates', 'admin_portal.html')
    check(set(re.findall(r'\?v=(\d+)', portal)) == {'350'},
          'painel assets todos ?v=350')
    check(aread('ARQUITETURA.txt') == arq, 'ARQUITETURA identico nos dois')
    check('Beta 350' in aread('README.md').splitlines()[0],
          'README painel 350')
    tree = ast.parse(aread('app.py'))
    catalog = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(
                node.targets[0], 'id', '') == 'CATALOG_ITEMS':
            catalog = ast.literal_eval(node.value)
    check(catalog is not None and len(catalog) == 113
          and len({i[0] for i in catalog}) == 95,
          'painel catalogo 113 entradas/95 IDs')
    check('DUAL_CATALOG_IDS' in aread('app.py'),
          'QA-B1 itens duplos derivados do catalogo')
else:
    print('ok    painel ao lado ausente (gate do jogo so)')

for js in ('i18n_coverage_test.js', 'sw_test.js'):
    r = subprocess.run(['node', os.path.join(ROOT, 'tests', js)],
                       capture_output=True)
    check(r.returncode == 0, f'node {js} verde')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
