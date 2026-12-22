"""Gate literal da beta corrente: subir a beta exige editar este
arquivo junto de config/SW/assets/docs (Ciclo 2 QA).

Beta 350 (jogo) + Admin Beta 351 (painel): torneio contra bots,
central de imersao, 48 itens so camarcoins, 12 utilidades, cla
unico e playlist/musica removidas com reembolso. Catalogo final
153 IDs/171 entradas no painel. O gate da 349 foi substituido
por este (padrao: um gate literal, o da beta corrente).
"""
import ast
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
from _versao import APP_VERSION, ASSET_V, SW_V  # noqa: E402
from core.constants import MISSION_ITEMS, SHOP_ITEMS  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


# --- renumeracao 350/351 (checklist ARQUITETURA secao 7) ---
check(APP_VERSION == '0.9.0-beta.350', f'APP_VERSION literal {APP_VERSION}')
check(ASSET_V == 'beta350' and SW_V == 'v350', 'ASSET_V/SW_V derivados 350')
sw = read('static', 'sw.js')
check(f'capybara-beta-shell-{SW_V}' in sw, 'SW CACHE_NAME na mesma beta')
tpl = read('templates', 'index.html', 'index.html')
asset_betas = set(re.findall(r'\?v=beta(\d+)', tpl))
check(asset_betas == {"350"}, f'assets todos beta350 ({asset_betas})')
for asset in ('capybara-studies.js', 'capybara-gambits.js',
              'capybara-puzzles.js', 'capybara-beta.css',
              'capybara-beta.js', 'js/tournament.js', 'js/immersao.js',
              'css/tournament.css', 'css/immersao.css'):
    check(f'/static/{asset}?v=beta350' in tpl, f'{asset} ?v=beta350')
for rel in [('static', 'capybara-beta.css'), ('static', 'capybara-beta.js'),
            ('static', 'capybara-kids.js'), ('static', 'sw.js'),
            ('templates', 'index.html', 'admin.html'),
            ('templates', 'index.html', 'legal', 'base.html')]:
    src = read(*rel)
    check('?v=beta349' not in src and '?v=beta348' not in src,
          f'sem beta349/348 residual em {"/".join(rel)}')
changelog = read('BETA_CHANGELOG.md')
check('beta.350' in changelog.splitlines()[0]
      and 'Admin Beta 351' in changelog.splitlines()[0],
      'changelog no topo 350/351')
topo = changelog.split('\n# Capybara Chess Beta 0.9.0-beta.349')[0]
for termo in ('reembolso', '12 utilidades', 'Clã único',
              '153 IDs / 171 entradas', 'Torneio contra bots'):
    check(termo in topo, f'changelog 350 anuncia: {termo}')
arq = read('ARQUITETURA.txt')
check('Admin Beta 351 + Chess Beta 350' in arq
      and 'Beta 350 (jogo) + Admin Beta 351' in arq
      and '?v=351 no painel' in arq and '?v=beta350' in arq,
      'ARQUITETURA deploy/secao10/cache 350/351')
check('171 entradas' in arq and '153 IDs' in arq
      and '12 utilidades' in arq and 'Cla unico' in arq
      and 'reembolso' in arq,
      'ARQUITETURA catalogo/utilidades/cla/reembolso 350')
check('Beta 350' in read('README.md') and '351' in read('README.md'),
      'README jogo 350/351')
check('Beta 350' in read('render.yaml')
      and 'painel Beta 351' in read('render.yaml'),
      'render.yaml 350/351')
check('beta.350' in read('.env.example')
      and 'Admin Beta 351' in read('.env.example'),
      '.env.example jogo 350/351')

# --- catalogo final 153 IDs / 171 entradas ---
check(len(SHOP_ITEMS) == 104, f'SHOP_ITEMS 104 ({len(SHOP_ITEMS)})')
check(len(PENTACOIN_ITEMS) == 57,
      f'PENTACOIN_ITEMS 57 ({len(PENTACOIN_ITEMS)})')
check(len(MISSION_ITEMS) == 10, f'MISSION_ITEMS 10 ({len(MISSION_ITEMS)})')
ids_loja = set(SHOP_ITEMS) | set(PENTACOIN_ITEMS)
check(len(ids_loja) == 143, f'ids loja+premium 143 ({len(ids_loja)})')
check(len(ids_loja | set(MISSION_ITEMS)) == 153, 'total 153 IDs')
check(len(SHOP_ITEMS) + len(PENTACOIN_ITEMS) + len(MISSION_ITEMS) == 171,
      '171 entradas (104+57+10)')
bloco = tpl.split('shopCatalog = [', 1)[1].split('\n        ];', 1)[0]
front_ids = re.findall(r"\['([a-z0-9_]+)',", bloco)
check(len(front_ids) == 153 and len(set(front_ids)) == 153,
      f'shopCatalog front 153 ids ({len(front_ids)})')
check(set(front_ids) == ids_loja | set(MISSION_ITEMS),
      'shopCatalog front == catalogo servidor')

# --- playlist/musica fora, reembolso presente ---
MUSICA = ('music_match_penta', 'playlist_penta')
for item in MUSICA:
    check(item not in SHOP_ITEMS and item not in PENTACOIN_ITEMS
          and item not in front_ids and item not in tpl,
          f'{item} fora de catalogo/front')
db = read('core', 'db.py')
check('beta350_removed_music_refund_v1' in db
      and "'music_match_penta': 6" in db
      and "'playlist_penta': 10" in db,
      'migracao de reembolso integral 6/10P presente')

# --- 48 itens novos so camarcoins (puros) ---
TEMAS = ('jardim', 'biblioteca', 'farol', 'varzea', 'cerrado',
         'serra', 'sertao', 'capoeira', 'maria_fumaca', 'lencois',
         'frevo', 'boi_bumba', 'egito', 'estrelada', 'amazonia')
novos48 = ([f'{p}_{t}' for t in TEMAS
            for p in ('frame', 'banner', 'skin')]
           + ['name_color_mata', 'name_color_atlantico',
              'name_color_ipe'])
check(len(novos48) == 48, 'lista dos 48 completa')
check(all(i in SHOP_ITEMS and i not in PENTACOIN_ITEMS
          for i in novos48),
      '48 novos so camarcoins (nenhum em pentacoin)')

# --- 12 utilidades (7 camarcoin + 5 pentacoin) ---
UTIL_CAMA = ('util_name_voucher', 'util_gift_fee_voucher',
             'util_bio_long', 'util_status_30d', 'util_notebook',
             'util_favorite_games', 'util_vault')
UTIL_PENTA = ('util_title_custom', 'util_showcase_slot2',
              'util_country_change', 'util_club_highlight_30d',
              'util_profile_bg')
check(all(i in SHOP_ITEMS and i not in PENTACOIN_ITEMS
          for i in UTIL_CAMA), '7 utilidades camarcoin')
check(all(i in PENTACOIN_ITEMS and i not in SHOP_ITEMS
          for i in UTIL_PENTA), '5 utilidades pentacoin')
check(os.path.isfile(os.path.join(ROOT, 'core', 'utilities.py')),
      'core/utilities.py presente')
user_bp = read('blueprints', 'user.py')
check('/utilities/state' in user_bp, 'rotas /utilities presentes')

# --- cla unico ---
social = read('blueprints', 'social.py')
check('CLUB_MAX_PARTICIPATIONS = 1' in social
      and '"error_code": "club_single"' in social,
      'cla unico: teto 1 + error_code club_single')
check('beta350_club_single_transition_v1' in db,
      'transicao do legado multi-cla registrada')

# --- torneio + imersao presentes ---
for rel in [('core', 'bot_tournament.py'), ('core', 'immersao.py'),
            ('blueprints', 'tournament.py'),
            ('static', 'js', 'tournament.js'),
            ('static', 'js', 'immersao.js')]:
    check(os.path.isfile(os.path.join(ROOT, *rel)),
          f'presente {"/".join(rel)}')
check('/tournaments/bots' in read('blueprints', 'tournament.py'),
      'rotas do torneio contra bots')
check('btn-back-tournament' in tpl and 'applyTournamentPayload' in tpl,
      'ganchos do torneio no template')
check('tournament.js' in sw and 'immersao.js' in sw,
      'torneio/imersao no shell offline (SW)')

# --- i18n: uniao 2065 igual nos 10 idiomas, sem faltar ---
LANGS = ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar')
unioes = {}
for lang in LANGS:
    texto = read('static', 'i18n', lang + '.js')
    dados = json.loads(
        texto.split('window.__capybaraI18n.' + lang + '=', 1)[1]
        .rstrip().rstrip(';'))
    unioes[lang] = set().union(*[set(s) for s in dados.values()])
check(all(len(u) == 2065 for u in unioes.values()),
      'i18n uniao 2065 nos 10 idiomas '
      f'({sorted({len(u) for u in unioes.values()})})')
check(all(u == unioes['en'] for u in unioes.values()),
      'i18n sem frase faltando em nenhum idioma')

# --- regressoes travadas pelo gate anterior ---
check('value="2300" data-name="Rafachess"' in tpl, 'Rafachess 2300 (347)')
check(tpl.index('id="replay-board-wrap"') < tpl.index('id="replay-nav"')
      < tpl.index('id="replay-analysis-summary"'),
      'navegacao da analise entre tabuleiro e resumo (347)')
check('/admin-api/bugs' in read('blueprints', 'admin_api.py'),
      'rota de bugs na API interna (347)')

# --- painel ao lado (quando presente): 351 + catalogo 153/171 ---
def _painel_dir():
    env = os.environ.get('CAPYBARA_ADMIN_DIR')
    candidatos = [env] if env else [
        os.path.join(os.path.dirname(os.path.dirname(ROOT)),
                     'painel', 'capybara-admin'),
        os.path.join(os.path.dirname(ROOT), 'capybara-admin')]
    for cand in candidatos:
        if cand and os.path.isfile(os.path.join(cand, 'app.py')):
            return cand
    return None


admin = _painel_dir()
if admin:
    def aread(*parts):
        with open(os.path.join(admin, *parts), encoding='utf-8') as fh:
            return fh.read()
    check("APP_VERSION = 'Beta 351'" in aread('app.py'),
          'painel APP_VERSION Beta 351')
    portal = aread('templates', 'admin_portal.html')
    check(set(re.findall(r'\?v=(\d+)', portal)) == {'351'},
          'painel assets todos ?v=351')
    check(aread('ARQUITETURA.txt') == arq, 'ARQUITETURA identico nos dois')
    check('Beta 351' in aread('README.md').splitlines()[0],
          'README painel 351')
    readme_painel = aread('README.md').split('## Beta 350')[0]
    check('171 entradas/153 IDs' in readme_painel
          and '12 utilidades' in readme_painel
          and 'clã único' in readme_painel
          and 'reembolso' in readme_painel,
          'README painel 351 anuncia catalogo/utilidades/cla/reembolso')
    tree = ast.parse(aread('app.py'))
    catalog = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(
                node.targets[0], 'id', '') == 'CATALOG_ITEMS':
            catalog = ast.literal_eval(node.value)
    check(catalog is not None and len(catalog) == 171
          and len({i[0] for i in catalog}) == 153,
          'painel catalogo 171 entradas/153 IDs')
    if catalog:
        painel_ids = {i[0] for i in catalog}
        check(painel_ids == ids_loja | set(MISSION_ITEMS),
              'painel ids == jogo ids')
        check(not any(i in painel_ids for i in MUSICA),
              'musica/playlist fora do painel')
        check(all(i in painel_ids for i in novos48 + list(UTIL_CAMA)
                  + list(UTIL_PENTA)),
              '48 novos + 12 utilidades no painel')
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
