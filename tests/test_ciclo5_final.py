"""Ciclo 5 integracao final: fiacao entre arte/front/back/i18n.

- Adesivos proprios no mapa STICKERS (static/stickers/<id>.svg).
- Capas novas banner_caramelo (720), banner_oceano (540),
  banner_estacoes (810 camarcoins) sincronizadas back+front:
  catalogo, compra, equipar, presente, nomes nos 10 idiomas,
  bannerArtFiles (incl. colecao brasileira que faltava), precache
  SW e ?v=beta346 nos assets alterados (incl. i18n).
- 5 chamadas de re-traducao ao abrir subarvores .hidden
  (recuperacao/clube/notificacoes/Bermuda/nota online) + placeholder
  recovery-username; frases zh/ar presentes (sem bloco em PT).
- Fila: front usa o contrato do back (409
  active_pvp_confirmation_required, reenvio com
  confirm_resign_active_pvp: true).

DATABASE_PATH=/tmp/ciclo5final.db /tmp/capybara-qa-venv/bin/python \
    tests/test_ciclo5_final.py
(banco descartavel; compra real desligada, sem producao/segredos)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo5final.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


TPL = read('templates', 'index.html', 'index.html')
SW = read('static', 'sw.js')

NEW_BANNERS = {'banner_caramelo': ('Capa Cachorro Caramelo', 720),
               'banner_oceano': ('Capa Oceano', 540),
               'banner_estacoes': ('Capa Quatro Estações', 810)}

# --- 1. Adesivos proprios ------------------------------------------
for sid in ('capivara', 'camargo', 'cavalo', 'dama', 'peao',
            'torre', 'penta'):
    check(f"{sid}: ['/static/stickers/{sid}.svg?v=beta346'," in TPL
          and os.path.exists(os.path.join(
              ROOT, 'static', 'stickers', f'{sid}.svg')),
          f'adesivo {sid} aponta p/ static/stickers/{sid}.svg')
    check(f"`/static/stickers/${{id}}.svg?v=beta346`" in SW,
          'precache SW dos adesivos versionado')
# Ciclo 9: adesivo rei refeito subiu p/ c9 (demais seguem c5)
check("rei: ['/static/stickers/rei.svg?v=beta346'," in TPL
      and os.path.exists(os.path.join(
          ROOT, 'static', 'stickers', 'rei.svg')),
      'adesivo rei aponta p/ static/stickers/rei.svg (c9)')
check("...['rei'].map(id => `/static/stickers/${id}.svg?v=beta346`)" in SW,
      'precache SW do adesivo rei versionado c9')

# --- 2. Capas novas: front estatico --------------------------------
catalog_ids = re.findall(r"\['([a-z0-9_]+)',",
                         re.search(r'const shopCatalog = \[(.*?)\n        \];',
                                   TPL, re.S).group(1))
check(len(catalog_ids) == 95 and len(set(catalog_ids)) == 95,
      f'shopCatalog com 95 itens sem duplicar ({len(catalog_ids)})')  # Ciclo 9: +3 Sakura; Ciclo 8: +3 Junina
for item_id, (name, price) in NEW_BANNERS.items():
    check(f"['{item_id}', '{name}', {price}]" in TPL,
          f'loja front: {item_id} {price} camarcoins')
    check(os.path.exists(os.path.join(
        ROOT, 'static', 'banners', f'{item_id}.svg')),
        f'arte existe: banners/{item_id}.svg')
for item_id in list(NEW_BANNERS) + ['banner_rio', 'banner_pantanal',
                                    'banner_cafe', 'banner_carnaval']:
    check(f"{item_id}: 'banners/{item_id}.svg'" in TPL,
          f'bannerArtFiles conhece {item_id} (previa/equipar)')
check('?v=beta346' in TPL and 'beta345' in SW
      and "/static/i18n/en.js?v=beta346" in TPL
      and "'/static/i18n/en.js?v=beta346'" in SW,
      'cache beta345 coerente (assets + i18n + precache; Ciclo 9)')
check('`/static/banners/${id}.svg?v=beta346`' in SW
      and '/static/skins/${skin}/wN.svg?v=beta346' in SW,
      'precache SW: capas c13 + previa de skins c10 (Ciclo 13)')
check("${folder}/${safePiece}.svg?v=beta346" in TPL
      and "assetPath.slice('banners/'.length)}?v=beta346" in TPL,
      'URL de capa c13, skin c10 (Ciclo 13; CSS segue c12, i18n/rei c9)')

# Nomes nos 10 idiomas (additional), sem cair no PT.
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    data = json.loads(re.search(
        r'window\.__capybaraI18n\.\w+=(.*);\s*$',
        read('static', 'i18n', f'{lang}.js'), re.S).group(1))
    for _item_id, (name, _price) in NEW_BANNERS.items():
        value = data['additional'].get(name)
        check(bool(value) and value != name,
              f'nome {name} traduzido em {lang} ({value})')

# --- 3. Re-traducao das subarvores .hidden --------------------------
for root_id in ('recovery-panel', 'club-view-detail',
                'notifications-panel', 'panel-ranking-bots',
                'online-color-note'):
    check(f"translateStaticPage('{root_id}')" in TPL,
          f're-traduz ao abrir: {root_id}')
check("['recovery-username', 'Nome de usuário único']" in TPL,
      'placeholder recovery-username na lista extra')
# zh/ar: as frases dos blocos ocultos existem traduzidas (a chamada
# acima e quem as aplica ao revelar; dicionario travado no
# test_ciclo5_i18n_qa).
for lang in ('zh', 'ar'):
    data = json.loads(re.search(
        r'window\.__capybaraI18n\.\w+=(.*);\s*$',
        read('static', 'i18n', f'{lang}.js'), re.S).group(1))
    union = {}
    for section in data.values():
        union.update(section)
    for phrase in ('Notificações', 'Rápidas', 'Sair do Clube',
                   'Redefinir senha',
                   'Online as cores são sorteadas automaticamente. '
                   'Ninguém escolhe.'):
        check(bool(union.get(phrase)) and union[phrase] != phrase,
              f'{lang} sem bloco em PT: {phrase[:40]}')

# --- 4. Fila: contrato do back no front -----------------------------
check('confirm_resign_active_pvp: confirmResignActive === true' in TPL
      and "data.error_code === 'active_pvp_confirmation_required'" in TPL
      and 'confirm_resign_active:' not in TPL,
      'fila: 409 active_pvp_confirmation_required + reenvio com '
      'confirm_resign_active_pvp')

# --- 5. Back: catalogo/compra/equipar/presente ----------------------
from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
from core.constants import SHOP_ITEMS  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402

check(len(SHOP_ITEMS) == 49, f'SHOP_ITEMS com 49 itens ({len(SHOP_ITEMS)})')  # Ciclo 9: +3 Sakura; Ciclo 8: +3 Junina
for item_id, (_name, price) in NEW_BANNERS.items():
    check(SHOP_ITEMS.get(item_id) == price
          and item_id not in PENTACOIN_ITEMS,
          f'back: {item_id} so camarcoins ({price})')

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo5'


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def register(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    sql("UPDATE users SET coins = 100000, pentacoins = 100, "
        "google_sub = 'g-' || username WHERE username = ?", (name,))
    return c


sql("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")
ana = register('finala5')
bia = register('finalb5')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('finala5', 'finalb5', 'accepted')")

catalog = ana.get('/shop/catalog').get_json()
items = {i['id']: i for i in catalog['items']}
for item_id, (_name, price) in NEW_BANNERS.items():
    check(items.get(item_id, {}).get('prices')
          == {'camarcoins': price, 'pentacoins': None},
          f'catalogo API: {item_id} precos ({items.get(item_id)})')

# Compra + equipar cada capa nova (camarcoins; penta recusado).
for item_id, (_name, price) in NEW_BANNERS.items():
    before = one("SELECT coins, pentacoins FROM users "
                 "WHERE username = 'finala5'")
    r = ana.post('/purchase', json={'item': item_id,
                                    'currency': 'pentacoins'})
    check(r.status_code == 400,
          f'compra {item_id} com pentacoins recusada ({r.status_code})')
    r = ana.post('/purchase', json={'item': item_id,
                                    'currency': 'camarcoins'})
    after = one("SELECT coins, pentacoins, inventory FROM users "
                "WHERE username = 'finala5'")
    check(r.status_code == 200
          and before['coins'] - after['coins'] == price
          and after['pentacoins'] == before['pentacoins']
          and item_id in json.loads(after['inventory']),
          f'compra {item_id} cobra {price} camarcoins e entra no '
          f'inventario ({r.status_code})')
    r = ana.post('/profile/equip', json={'item': item_id})
    check(r.status_code == 200
          and (r.get_json() or {}).get('active_banner') == item_id,
          f'equipar {item_id} vira capa ativa ({r.get_json()})')

# Presente de capa nova: camarcoins + taxa, pentacoins recusado.
before = one("SELECT coins FROM users WHERE username = 'finala5'")
r = ana.post('/gifts', json={'recipient': 'finalb5',
                             'item_id': 'banner_oceano',
                             'currency': 'pentacoins'})
check(r.status_code == 400,
      f'presente banner_oceano com pentacoins recusado ({r.status_code})')
r = ana.post('/gifts', json={'recipient': 'finalb5',
                             'item_id': 'banner_oceano',
                             'currency': 'camarcoins'})
gift = r.get_json() or {}
after = one("SELECT coins FROM users WHERE username = 'finala5'")
check(r.status_code == 200 and gift.get('currency') == 'camarcoins'
      and gift.get('total_charged') == 590 and gift.get('fee') == 50
      and gift.get('item_price') == 540
      and before['coins'] - after['coins'] == 590,
      f'presente banner_oceano cobra 540+50 camarcoins ({gift})')

# Compra real segue desligada.
r = ana.post('/shop/packs/penta_110/checkout', json={})
check(r.status_code == 503, f'checkout real desligado ({r.status_code})')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
