"""Gate literal da beta corrente: subir a beta exige editar este
arquivo junto de config/SW/assets/docs (Ciclo 2 QA).

Beta 359 (jogo) + Admin Beta 360 (painel): Meu xadrez (ex-
central de imersao) com entrada no celular, notacao algebrica
por idioma, loja ordenada por preco e previsao/
variacao de rating ranqueado e Bermuda. Catalogo final
153 IDs/171 entradas no painel, inalterado. O gate da 350 foi
substituido por este (padrao: um gate literal, o da corrente).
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


# --- renumeracao 359/360 (checklist ARQUITETURA secao 7) ---
check(APP_VERSION == '0.9.0-beta.359', f'APP_VERSION literal {APP_VERSION}')
check(ASSET_V == 'beta359' and SW_V == 'v359', 'ASSET_V/SW_V derivados 358')
sw = read('static', 'sw.js')
check(f'capybara-beta-shell-{SW_V}' in sw, 'SW CACHE_NAME na mesma beta')
tpl = read('templates', 'index.html', 'index.html')
asset_betas = set(re.findall(r'\?v=beta(\d+)', tpl))
check(asset_betas == {"359"}, f'assets todos beta359 ({asset_betas})')
for asset in ('capybara-studies.js', 'capybara-gambits.js',
              'capybara-puzzles.js', 'capybara-beta.css',
              'capybara-beta.js', 'js/tournament.js', 'js/immersao.js',
              'css/tournament.css', 'css/immersao.css'):
    check(f'/static/{asset}?v=beta359' in tpl, f'{asset} ?v=beta359')
for rel in [('static', 'capybara-beta.css'), ('static', 'capybara-beta.js'),
            ('static', 'capybara-kids.js'), ('static', 'sw.js'),
            ('templates', 'index.html', 'admin.html'),
            ('templates', 'index.html', 'legal', 'base.html')]:
    src = read(*rel)
    check('?v=beta350' not in src and '?v=beta349' not in src,
          f'sem beta350/349 residual em {"/".join(rel)}')
changelog = read('BETA_CHANGELOG.md')
check('beta.359' in changelog.splitlines()[0]
      and 'Admin Beta 360' in changelog.splitlines()[0],
      'changelog no topo 359/360')
topo = changelog.split('\n# Capybara Chess Beta 0.9.0-beta.358')[0]
for termo in ('adesivo premium', 'nome colorido', 'trilha',
              '153 IDs / 171 entradas', '6 a 99 anos'):
    check(termo in topo, f'changelog 359 anuncia: {termo}')
arq = read('ARQUITETURA.txt')
check('Admin Beta 360 + Chess Beta 359' in arq
      and 'Beta 359 (jogo) + Admin Beta 360' in arq
      and '?v=360 no painel' in arq and '?v=beta359' in arq,
      'ARQUITETURA deploy/secao10/cache 359/360')
check('171 entradas' in arq and '153 IDs' in arq
      and 'Meu xadrez' in arq and 'barato ao mais caro' in arq,
      'ARQUITETURA catalogo/Meu xadrez/loja 351')
check('Beta 359' in read('README.md') and '360' in read('README.md'),
      'README jogo 359/360')
check('Beta 359' in read('render.yaml')
      and 'painel Beta 360' in read('render.yaml'),
      'render.yaml 359/360')
check('beta.359' in read('.env.example')
      and 'Admin Beta 360' in read('.env.example'),
      '.env.example jogo 359/360')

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

# --- i18n: uniao 2398 igual nos 10 idiomas, sem faltar ---
# Beta 359: +2 frases do aniversario, -1 chave "Audio & BGM" (jargao fora da tela).
LANGS = ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar')
unioes = {}
for lang in LANGS:
    texto = read('static', 'i18n', lang + '.js')
    dados = json.loads(
        texto.split('window.__capybaraI18n.' + lang + '=', 1)[1]
        .rstrip().rstrip(';'))
    unioes[lang] = set().union(*[set(s) for s in dados.values()])
check(all(len(u) == 2398 for u in unioes.values()),
      'i18n uniao 2398 nos 10 idiomas '
      f'({sorted({len(u) for u in unioes.values()})})')
check(all(u == unioes['en'] for u in unioes.values()),
      'i18n sem frase faltando em nenhum idioma')

# --- regressoes travadas pelo gate anterior ---
check('value="2300" data-name="Rafachess"' in tpl, 'Rafachess 2300 (nome original, Beta 358)')
check(tpl.index('id="replay-board-wrap"') < tpl.index('id="replay-nav"')
      < tpl.index('id="replay-analysis-summary"'),
      'navegacao da analise entre tabuleiro e resumo (347)')
check('/admin-api/bugs' in read('blueprints', 'admin_api.py'),
      'rota de bugs na API interna (347)')

# --- Beta 351: Meu xadrez, sem nome antigo visivel ---
imr_js = read('static', 'js', 'immersao.js')
beta_js = read('static', 'capybara-beta.js')
check('Central de imersão' not in tpl and 'Central de imersão' not in imr_js,
      'sem "Central de imersão" visivel (template/overlay)')
check('id="menu-imersao-label">Meu xadrez</span>' in tpl,
      'menu desktop diz Meu xadrez')
check(tpl.index('id="menu-play"') < tpl.index('id="menu-imersao"')
      < tpl.index('id="menu-ranks"'),
      'Meu xadrez no bloco jogar do menu desktop')
check("L('Meu xadrez')" in imr_js
      and 'O desafio de hoje, seus desafios e o seu progresso' in imr_js,
      'titulo/subtitulo do overlay Meu xadrez')
for aba in ('Hoje', 'Desafios', 'Treinar', 'Meu progresso'):
    check(f"'{aba}'" in imr_js, f'aba {aba} no overlay')
    check(all(aba in u for u in unioes.values()),
          f'aba {aba} traduzida nos 10 idiomas')
check(all('Meu xadrez' in u for u in unioes.values())
      and all('Central de imersão' not in u for u in unioes.values()),
      'i18n: Meu xadrez presente, nome antigo fora')
check("navButton('more', 'mychess', navLabels().mychess)" in beta_js
      and "target === 'mychess'" in beta_js
      and 'CapybaraImersao.open()' in beta_js,
      'Meu xadrez na folha Mais abre a area')
check(beta_js.count("navButton('nav',") == 5
      and 'data-beta-nav="more"' in beta_js,
      'barra inferior segue com 6 itens (5 + Mais)')
check('beta-more-badge' in beta_js and 'beta-more-missions-badge' in beta_js,
      'bolinha do Mais/Missoes intacta')
for titulo in ('Problema do dia', 'Meta da semana', 'Sua constância',
               'Resumo do Super GM Camargo', 'Torneio contra bots',
               'Série melhor de 3 ou de 5', 'Partida sem relógio',
               'Dois jogadores, um aparelho', 'Cartão da posição',
               'Corrida de problemas: 3 minutos', 'Onde eu errei?',
               'Finais essenciais', 'Comece ganhando', 'Suas aberturas',
               'Que abertura é essa?', 'Jogar esta posição',
               'Rever partida de fora', 'Evolução do rating',
               'Seus números', 'Suas rivalidades', 'Partidas recentes'):
    check(f"card('{titulo}'" in imr_js, f'funcao acessivel: {titulo}')
check('CapybaraTorneio.open()' in imr_js, 'card torneio abre o torneio')
check('btn-imersao-quiz' in tpl and 'CapybaraImersao.quiz' in tpl
      and 'btn-imersao-cartao' in tpl,
      'atalhos pos-partida intactos')
check("'/imersao/hoje'" in imr_js and 'capybara-imersao-' in imr_js,
      'rotas/localStorage internos nao renomeados')

# --- Beta 351: notacao por idioma (funcao central, via node) ---
notation_js = r"""
global.window = global;
global.document = { querySelector: () => null, addEventListener: () => {} };
global.localStorage = { getItem: () => 'pt' };
global.navigator = {};
require(process.argv[1]);
const N = window.CapybaraNotation;
const eq = (a, b) => { if (a !== b) { console.error(a, '!=', b); process.exit(1); } };
eq(N.san('Rdd8', 'pt'), 'Tdd8');
eq(N.san('Qxf7#', 'pt'), 'Dxf7#');
eq(N.san('Nf3', 'pt'), 'Cf3');
eq(N.san('Ke2', 'pt'), 'Re2');
eq(N.san('Bb5+', 'pt'), 'Bb5+');
eq(N.san('e8=Q+', 'pt'), 'e8=D+');
eq(N.san('exd8=N', 'pt'), 'exd8=C');
eq(N.san('O-O', 'pt'), 'O-O');
eq(N.san('O-O-O#', 'de'), 'O-O-O#');
eq(N.san('Nf3', 'es'), 'Cf3');
eq(N.san('Bb5', 'es'), 'Ab5');
eq(N.san('Bb5', 'fr'), 'Fb5');
eq(N.san('Nf3', 'de'), 'Sf3');
eq(N.san('Bb5', 'de'), 'Lb5');
eq(N.san('Ke2', 'ru'), 'Крe2');
eq(N.san('Qd1', 'ru'), 'Фd1');
eq(N.san('Ra1', 'ru'), 'Лa1');
eq(N.san('Bb5', 'ru'), 'Сb5');
eq(N.san('Nf3', 'ru'), 'Кf3');
eq(N.san('Ra1', 'uk'), 'Тa1');
eq(N.san('Ke2', 'tr'), 'Şe2');
eq(N.san('Qd1', 'tr'), 'Vd1');
eq(N.san('Ra1', 'tr'), 'Ka1');
eq(N.san('Nf3', 'tr'), 'Af3');
eq(N.san('Nf3', 'ar'), 'Nf3');
eq(N.san('Nf3', 'hi'), 'Nf3');
eq(N.san('Nf3', 'zh'), 'Nf3');
eq(N.san('e4', 'pt'), 'e4');
eq(N.text('Contra Qc7, h3 impede Ng4; promova e8=Q.', 'pt'),
   'Contra Dc7, h3 impede Cg4; promova e8=D.');
eq(N.text('FEN rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -', 'pt'),
   'FEN rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -');
eq(N.text('palavra comum sem lance', 'pt'), 'palavra comum sem lance');
console.log('notation ok');
"""
r = subprocess.run(['node', '-e', notation_js,
                    os.path.join(ROOT, 'static', 'capybara-beta.js')],
                   capture_output=True, text=True)
check(r.returncode == 0 and 'notation ok' in r.stdout,
      f'notacao por idioma (node) {r.stderr.strip()[:120]}')
check('sanDisplay(replayData.moves' in tpl
      and 'sanDisplay(history[i].san' in tpl
      and 'sanLoc(moment.melhor_san)' in imr_js,
      'notacao aplicada: replay/historico/quiz')
studies_js = read('static', 'capybara-studies.js')
check('CapybaraNotation.san(san, appState().language)' in studies_js
      and 'CapybaraNotation.text(value, appState().language)' in studies_js,
      'notacao aplicada: Estudos/gambitos')
pgn_block = tpl.split('function buildStandardPgn()', 1)[1].split(
    'function copyPGN()', 1)[0]
check('entry.san' in pgn_block and 'sanDisplay' not in pgn_block,
      'PGN copiado/baixado continua em ingles')
check('build_pgn_export' in read('blueprints', 'immersao.py'),
      'export PGN do servidor inalterado')

# --- Beta 351: loja do mais barato ao mais caro por aba/moeda ---
check('function shopPriceCompare' in tpl
      and '.slice().sort(shopPriceCompare)' in tpl,
      'loja ordena com comparador de preco')
catalogo = re.findall(r"\['([a-z0-9_]+)', '[^']*', (\d+)\]",
                      tpl.split('const shopCatalog = [', 1)[1]
                      .split('\n        ];', 1)[0])
precos = {i: int(p) for i, p in catalogo}
penta_block = tpl.split('const PENTA_CATALOG = [', 1)[1].split('];', 1)[0]
penta_ids = set(re.findall(r"\['([a-z0-9_]+)',\d+\]", penta_block))
dual = set(re.findall(r"'([a-z0-9_]+)'",
                      tpl.split('const DUAL_PRICE_ITEMS = new Set([', 1)[1]
                      .split(']);', 1)[0]))
mission_block = tpl.split('const missionShopItems = {', 1)[1].split('};', 1)[0]
mission_ids = set(re.findall(r"^\s+([a-z0-9_]+):", mission_block, re.M))
penta_utils = ['name_effect_penta', 'aura_penta',
               'showcase_slot_penta', 'stickers_penta']
name_colors = ['name_color_mata', 'name_color_atlantico', 'name_color_ipe']


def grupo(item_id):
    if item_id in mission_ids or precos[item_id] <= 0:
        return 2
    if item_id in penta_ids and item_id not in dual:
        return 1
    return 0


def chave(item_id):
    return (grupo(item_id), precos[item_id], item_id)


categorias = {
    'frames': [i for i in precos if i.startswith('frame_')
               or i in penta_utils or i in name_colors],
    'banners': [i for i in precos if i.startswith('banner_')],
    'pieces': [i for i in precos if i.startswith('skin_')],
    'utilities': [i for i in precos if i.startswith('util_')
                  or i in penta_utils or i in name_colors],
}
for cat, ids in categorias.items():
    ordenados = sorted(ids, key=chave)
    for g in (0, 1):
        precos_grupo = [precos[i] for i in ordenados if grupo(i) == g]
        check(precos_grupo == sorted(precos_grupo),
              f'loja {cat} grupo {g} preco crescente '
              f'({precos_grupo[:3]}...{precos_grupo[-3:]})')
    check([grupo(i) for i in ordenados]
          == sorted(grupo(i) for i in ordenados),
          f'loja {cat}: camarcoins, pentacoins, missao no fim')
check(all(grupo(i) == 0 for i in dual),
      'preco duplo ordena pelo camarcoin exibido')
check(all(grupo(i) == 1 for i in precos
          if i.startswith('util_') and i in penta_ids),
      'utilidades pentacoin no grupo pentacoin')
check('Do mais barato ao mais caro' not in tpl
      and 'cburnett' not in tpl,
      'loja limpa sem nota tecnica (358, Gabriel)')


# --- painel ao lado (quando presente): 352 + catalogo 153/171 ---
# --- Beta 351: previsao de rating == liquidacao real ---
import sqlite3 as _sqlite3
from core.rating import (describe_ratings, settle_pvp_ratings,
                         settle_bermuda_rating, settle_bermuda_pvp_rating,
                         get_rating_summary)

def _rating_db():
    conn = _sqlite3.connect(':memory:')
    conn.row_factory = _sqlite3.Row
    conn.executescript("""
        CREATE TABLE users (username TEXT, rating INT,
            calib_base_rating INT, calib2_games INT, calibrated INT);
        CREATE TABLE online_profiles (username TEXT, mode TEXT,
            rating INT, calib_base_rating INT, calib2_games INT,
            games_played INT);
        CREATE TABLE classic_profiles (username TEXT, mode TEXT,
            rating INT, calib_base_rating INT, calib2_games INT,
            games_played INT);
        CREATE TABLE classic_bots (username TEXT, mode TEXT,
            bot_number INT, rating INT);
        CREATE TABLE games (id TEXT, white_user TEXT, black_user TEXT);
        CREATE TABLE game_rating_results (game_id TEXT, username TEXT,
            kind TEXT, mode TEXT, old_rating INT, new_rating INT,
            delta INT, phase TEXT, step INT, total INT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    return conn

def _seed_online(conn, ana_rating, ana_calib, bob_rating, prior=0):
    conn.execute("INSERT INTO users VALUES ('ana',?,?,?,1)",
                 (ana_rating, 0, ana_calib))
    conn.execute("INSERT INTO users VALUES ('bob',?,?,10,1)",
                 (bob_rating, 0))
    conn.execute("INSERT INTO online_profiles VALUES "
                 "('ana','blitz',?,0,?,0)", (ana_rating, ana_calib))
    conn.execute("INSERT INTO online_profiles VALUES "
                 "('bob','blitz',?,0,10,0)", (bob_rating,))
    conn.execute("INSERT INTO games VALUES ('g1','ana','bob')")
    for i in range(prior):
        conn.execute("INSERT INTO games VALUES (?,?,?)",
                     (f'old{i}', 'ana', 'bob'))
        conn.execute("INSERT INTO game_rating_results "
                     "(game_id,username,kind,mode,old_rating,new_rating,"
                     "delta,phase,step,total) VALUES "
                     "(?,'ana','online','blitz',1500,1510,10,'fide',0,0)",
                     (f'old{i}',))

for label, ana_r, ana_c, bob_r, prior in (
        ('online FIDE', 1500, 10, 1600, 0),
        ('online calibracao', 400, 0, 400, 0),
        ('online antifarm par', 1500, 10, 1500, 4),
        ('online piso 100', 105, 10, 2000, 0)):
    conn = _rating_db(); _seed_online(conn, ana_r, ana_c, bob_r, prior)
    prev = describe_ratings(conn, 'pvp', '', 0, None, 'ana', 'bob',
                            'ana', online_mode='blitz', rated=True,
                            game_id='g1')['preview']
    conn.close()
    check(prev is not None, f'previsao {label} existe {prev}')
    for outcome, winner in (('win', 'white'), ('draw', 'draw'),
                            ('loss', 'black')):
        conn = _rating_db(); _seed_online(conn, ana_r, ana_c, bob_r, prior)
        settle_pvp_ratings(conn, 'g1', 'ana', 'bob', winner, 'blitz')
        real = get_rating_summary(conn, 'g1', 'ana', 'online')['delta']
        conn.close()
        check(prev[outcome] == real,
              f'previsao {label} {outcome} {prev[outcome]} == real {real}')

# Bermuda contra bot e PvP: previsao == liquidacao
for label, winner, outcome in (('bermuda bot win', 'white', 'win'),
                               ('bermuda bot draw', 'draw', 'draw'),
                               ('bermuda bot loss', 'black', 'loss')):
    conn = _rating_db()
    conn.execute("INSERT INTO users VALUES ('ana',1200,0,10,1)")
    conn.execute("INSERT INTO classic_profiles VALUES "
                 "('ana','blitz',1200,0,1,0)")
    conn.execute("INSERT INTO classic_bots VALUES ('ana','blitz',5,1400)")
    conn.execute("INSERT INTO games VALUES ('g1','ana','Bot: X')")
    prev = describe_ratings(conn, 'bot', 'blitz', 5, 1400, 'ana',
                            'Bot: X', 'ana', classic_bot_number=5)['preview']
    real = settle_bermuda_rating(conn, 'g1', 'bot', 'blitz', 5, 1400,
                                 'ana', 'Bot: X', winner,
                                 ('bullet', 'blitz', 'rapid'))
    conn.close()
    check(prev and prev[outcome] == real,
          f'previsao {label} {prev and prev[outcome]} == real {real}')

conn = _rating_db()
conn.execute("INSERT INTO users VALUES ('ana',1300,0,10,1)")
conn.execute("INSERT INTO users VALUES ('bob',1500,0,10,1)")
conn.execute("INSERT INTO classic_profiles VALUES ('ana','rapid',1300,0,10,0)")
conn.execute("INSERT INTO classic_profiles VALUES ('bob','rapid',1500,0,10,0)")
conn.execute("INSERT INTO games VALUES ('g1','ana','bob')")
prev = describe_ratings(conn, 'pvp', 'rapid', 0, None, 'ana', 'bob',
                        'ana')['preview']
real = settle_bermuda_pvp_rating(conn, 'g1', 'rapid', 'ana', 'bob',
                                 'white', ('bullet', 'blitz', 'rapid'))
conn.close()
check(prev and prev['win'] == real,
      f"previsao bermuda pvp win {prev and prev['win']} == real {real}")

# Casual/bot treino/assistida: sem previsao inventada
conn = _rating_db(); _seed_online(conn, 1500, 10, 1500)
check(describe_ratings(conn, 'pvp', '', 0, None, 'ana', 'bob', 'ana',
                       online_mode='blitz', rated=False,
                       game_id='g1')['preview'] is None,
      'casual sem previsao de rating')
check(describe_ratings(conn, 'bot', '', 1, 500, 'ana', 'Bot: X',
                       'ana')['preview'] is None,
      'bot treino sem previsao de rating')
conn.execute("INSERT INTO classic_profiles VALUES ('ana','blitz',1500,0,10,0)")
check(describe_ratings(conn, 'bot', 'blitz', 5, 1400, 'ana', 'Bot: X',
                       'ana', classic_bot_number=5,
                       rating_blocked=True)['preview'] is None,
      'bermuda assistida sem previsao de rating')
conn.close()

# Front: previsao na partida, variacao colorida e update na hora
tpl = read('templates', 'index.html', 'index.html')
check('id="match-rating-preview"' in tpl
      and 'renderRatingPreview(state)' in tpl
      and "localizeStaticPhrase('Rating nesta partida')" in tpl,
      'front previsao de rating na partida')
check('applyRatingSummaryNow(summary)' in tpl
      and "summary.kind === 'online'" in tpl
      and 'updateLobbyUI()' in tpl,
      'front rating atualizado na hora (barra + lobby)')
check("delta > 0 ? 'text-emerald-400'" in tpl
      and "delta < 0 ? 'text-red-400'" in tpl
      and 'text-2xl font-extrabold' in tpl,
      'pos-partida variacao verde/vermelha destacada')


# --- Beta 351 volta 1: juizes UX (3) + design (4), lista fechada ---
# J1.1 previsao de rating nao reanuncia a cada poll
preview_tag = re.search(r'<p id="match-rating-preview"[^>]*>', tpl).group(0)
check('aria-live' not in preview_tag and 'role="status"' not in preview_tag,
      'volta1 J1.1 previsao sem aria-live/role=status')
check('lastRatingPreviewSig' in tpl
      and "sig === lastRatingPreviewSig" in tpl
      and '[currentLanguage, preview.win, preview.draw,' in tpl,
      'volta1 J1.1 assinatura valores+idioma guarda a reescrita')
# J1.2 atalho pos-partida aguarda pintura e rola ao alvo
check('}, 600);' not in imr_js and '}, 400);' not in imr_js,
      'volta1 J1.2 sem timer fixo de atalho (600/400ms)')
check('return showTab(tab || currentTab' in imr_js
      and "return open('treinar').then" in imr_js
      and "return open('jogar').then" in imr_js,
      'volta1 J1.2 open/showTab devolvem promise da pintura')
check('scrollToEl(area)' in imr_js
      and "getElementById('imr-quiz-card')" in imr_js
      and "getElementById('imr-cartao-card')" in imr_js
      and "getElementById('imr-retry')" in imr_js,
      'volta1 J1.2 rola a area/card/estado vazio ou erro visivel')
for render in ('renderHoje', 'renderMeuJogo', 'renderTreinar',
               'renderJogar'):
    trecho = imr_js.split(f'function {render}(force)', 1)[1][:700]
    check('return Promise.resolve(true)' in trecho
          and 'return apiCached(' in trecho,
          f'volta1 J1.2 {render} retorna promise (cache e fetch)')
# J1/J2 abas em 320px com idioma longo (de/ru/uk/tr)
imr_css = read('static', 'css', 'immersao.css')
check('grid-template-columns:repeat(4,minmax(0,1fr))' in imr_css
      and 'repeat(4,1fr)' not in imr_css,
      'volta1 abas minmax(0,1fr)')
tab_block = imr_css.split('.imr-tab{', 1)[1].split('}', 1)[0]
span_block = imr_css.split('.imr-tab span{', 1)[1].split('}', 1)[0]
check('min-width:0' in tab_block and 'overflow-wrap:anywhere' in tab_block
      and 'hyphens:auto' in tab_block,
      'volta1 aba min-width:0 + quebra/hifenizacao')
check('min-width:0' in span_block and 'max-width:100%' in span_block
      and 'overflow-wrap:anywhere' in span_block,
      'volta1 rotulo da aba quebra dentro da trilha')
for lang, rotulo in (('de', 'Herausforderungen'), ('ru', 'Тренировка'),
                     ('uk', 'Тренування'), ('tr', 'Meydan okumalar')):
    texto = read('static', 'i18n', lang + '.js')
    check(rotulo in texto, f'volta1 rotulo longo {lang} conferido')
# J2.1 cabecalho/abas alinhados ao corpo de 760px no PC
for sel in ('.imr-head{', '.imr-tabs{'):
    bloco_css = imr_css.split(sel, 1)[1].split('}', 1)[0]
    check('width:100%' in bloco_css and 'max-width:760px' in bloco_css
          and 'margin:0 auto' in bloco_css
          and 'box-sizing:border-box' in bloco_css,
          f'volta1 J2.1 {sel} na coluna de 760px centrada')
# J2.3 um primario dourado por secao (heroi), demais secundarios
primarios = re.findall(r'class="imr-btn" id="([a-z0-9-]+)"', imr_js)
check(primarios == ['imr-diario-start', 'imr-corrida-start',
                    'imr-torneio-abrir', 'imr-torneio-online-abrir'],
      f'volta1 J2.3 primarios so nos herois ({primarios})')
check(imr_js.count("'imr-hero')") == 4,
      'volta1 J2.3 herois (Hoje/Treinar/Desafios + torneio online 352)')
for bid in ('imr-meta-save', 'imr-quiz-start', 'imr-pos-bot',
            'imr-vant-bot', 'imr-abertura-btn', 'imr-pgn-importar',
            'imr-serie-criar', 'imr-corr-criar', 'imr-dois-comecar',
            'imr-cartao-gerar', 'imr-cartao-compartilhar'):
    check(f'class="imr-btn secondary" id="{bid}"' in imr_js,
          f'volta1 J2.3 {bid} secundario creme')
check('class="imr-btn secondary" data-serie-aceitar' in imr_js
      and 'class="imr-btn secondary" data-serie-jogar' in imr_js,
      'volta1 J2.3 acoes de serie secundarias')
torneio_trecho = imr_js.split("card('Torneio contra bots'", 1)[1][:900]
check('<div class="imr-row">' in torneio_trecho
      and 'imr-torneio-abrir' in torneio_trecho,
      'volta1 J2.3 CTA torneio largura toda (igual Problema do dia)')
h2_px = float(re.search(r'\.imr-head h2\{font-size:([0-9.]+)rem',
                        imr_css).group(1))
hero_px = float(re.search(r'\.imr-card\.imr-hero h3\{font-size:([0-9.]+)rem',
                          imr_css).group(1))
card_px = float(re.search(r'\.imr-card h3\{[^}]*font-size:([0-9.]+)rem',
                          imr_css).group(1))
check(h2_px > hero_px > card_px,
      f'volta1 J2.3 hierarquia h2 {h2_px} > heroi {hero_px} > card {card_px}')
# J2.4 notas no piso de 12px + nota da loja completa nos 10 idiomas
check('text-[11px]' not in tpl, 'volta1 J2.4 sem nota de 11px no template')
check('text-xs text-slate-400">Pronto para copiar e colar' in tpl,
      'volta1 J2.4 nota PGN curta em 12px (358)')
frase_loja = ('Do mais barato ao mais caro em cada aba: camarcoins '
              'primeiro, depois pentacoins; exclusivos de missão no fim.')
check(frase_loja not in tpl,
      'volta1 J2.4 nota loja fora da tela (358)')
check(not any(frase_loja in u for u in unioes.values()),
      'volta1 J2.4 frase loja fora dos 10 idiomas (358)')
check(not any(k.endswith('depois pentacoins.')
              for u in unioes.values() for k in u),
      'volta1 J2.4 frase loja antiga fora dos 10 idiomas')


def _painel_dir():
    env = os.environ.get('CAPYBARA_ADMIN_DIR')
    candidatos = [env] if env else [
        os.path.join(os.path.dirname(os.path.dirname(ROOT)),
                     'painel', 'capybara-admin'),
        os.path.join(os.path.dirname(ROOT), 'capybara-admin'),
        os.path.join(ROOT, '..', '..', 'admin', 'capybara-admin')]
    for cand in candidatos:
        if cand and os.path.isfile(os.path.join(cand, 'app.py')):
            return cand
    return None


admin = _painel_dir()
if admin:
    def aread(*parts):
        with open(os.path.join(admin, *parts), encoding='utf-8') as fh:
            return fh.read()
    check("APP_VERSION = 'Beta 360'" in aread('app.py'),
          'painel APP_VERSION Beta 360')
    portal = aread('templates', 'admin_portal.html')
    check(set(re.findall(r'\?v=(\d+)', portal)) == {'360'},
          'painel assets todos ?v=360')
    check(aread('ARQUITETURA.txt') == arq, 'ARQUITETURA identico nos dois')
    check('Beta 360' in aread('README.md').splitlines()[0],
          'README painel 360')
    readme_painel = aread('README.md')
    check('171 entradas/153 IDs' in readme_painel
          and 'Meu xadrez' in readme_painel
          and 'mais barato' in readme_painel,
          'README painel 352 anuncia catalogo/Meu xadrez/loja')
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
