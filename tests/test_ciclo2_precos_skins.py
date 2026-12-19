"""Ciclo 2 adendo: pacotes R$ desligados + colecao brasileira dual.

DATABASE_PATH=/tmp/ciclo2-precos.db python3 tests/test_ciclo2_precos_skins.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from core.constants import SHOP_ITEMS, MISSION_ITEMS  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.packs import PACKS, PAYMENTS_ENABLED  # noqa: E402

check(PAYMENTS_ENABLED is False, 'pagamento desligado por padrao')
# Equilibrio: 15P > 1350 camar em R$ em toda faixa comparavel
for pack_id, currency, amount, cents in PACKS:
    unit = cents / amount
    if currency == 'pentacoins':
        check(15 * unit > 1350 * (cents / (amount * 100)),
              f'{pack_id}: topo penta > topo camar')
dual = [i for i in SHOP_ITEMS if i in PENTACOIN_ITEMS]
check(len(dual) == 18, f'18 itens preco duplo ({len(dual)})')  # Ciclo 9: +3 Sakura; Ciclo 8: +3 Junina
check(all(SHOP_ITEMS[i] == 90 * PENTACOIN_ITEMS[i] for i in dual),
      'razao dual 90:1')
# Assets
for theme in ('rio', 'pantanal', 'cafe', 'carnaval'):
    folder = os.path.join(ROOT, 'static', 'skins', theme)
    check(len(os.listdir(folder)) == 12, f'skin {theme} 12 SVGs')
    check(os.path.exists(os.path.join(
        ROOT, 'static', 'banners', f'banner_{theme}.svg')),
        f'capa {theme} existe')
# Sincronia front x back
html = open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
            encoding='utf-8').read()
catalog = dict(re.findall(r"\['([a-z0-9_]+)', '[^']*', (\d+)\]",
                          html.split('const shopCatalog = [')[1]
                          .split('];')[0]))
catalog = {k: int(v) for k, v in catalog.items()}
for item, price in SHOP_ITEMS.items():
    check(catalog.get(item) == price, f'front camar {item}')
for item in MISSION_ITEMS:
    check(catalog.get(item) == 0, f'front missao {item}')
penta_front = dict(re.findall(r"\['([a-z0-9_]+)',(\d+)\]",
                              html.split('const PENTA_CATALOG = [')[1]
                              .split('];')[0]))
penta_front = {k: int(v) for k, v in penta_front.items()}
check(penta_front == PENTACOIN_ITEMS, 'PENTA_CATALOG == PENTACOIN_ITEMS')

from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = xadrez.create_app()
install(app)
limiter._requests.clear()
c = app.test_client()
r = c.post('/register', json={'username': 'precoana',
                              'password': 'senha-forte-1'})
check(r.status_code == 200, f'cadastro ({r.status_code})')
r = c.get('/shop/catalog')
data = r.get_json() or {}
check(data.get('packs', {}).get('enabled') is False
      and len(data.get('packs', {}).get('items', [])) == 9,
      'catalogo traz 9 pacotes desligados')
check(len(data.get('penta_items', [])) == len(PENTACOIN_ITEMS),
      'catalogo traz penta_items')
r = c.post('/shop/packs/penta_5/checkout', json={})
check(r.status_code == 503, f'checkout desligado 503 ({r.status_code})')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 1000, pentacoins = 10 "
                 "WHERE username = 'precoana'")
r = c.post('/purchase', json={'username': 'precoana', 'item': 'frame_rio',
                              'currency': 'pentacoins'})
check(r.status_code == 200 and (r.get_json() or {}).get('pentacoins') == 6,
      f'compra dual com penta ({r.status_code})')
r = c.post('/purchase', json={'username': 'precoana', 'item': 'banner_rio',
                              'currency': 'camarcoins'})
check(r.status_code == 200 and (r.get_json() or {}).get('coins') == 550,
      f'compra dual com camar ({r.status_code})')
r = c.post('/purchase', json={'username': 'precoana', 'item': 'frame_oak',
                              'currency': 'pentacoins'})
check(r.status_code == 400, f'moeda errada 400 ({r.status_code})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
