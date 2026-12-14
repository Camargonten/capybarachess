"""Beta 294: pentacoin premium + ADM recebe tudo."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/test294-penta.db')
if os.path.exists(os.environ['DATABASE_PATH']):
    os.unlink(os.environ['DATABASE_PATH'])
from core.pentacoin import PENTACOIN_ITEMS, PENTACOIN_PACKS_ENABLED, grant_pentacoins
erros = []
def check(c, m):
    if not c: erros.append(m)
check(sum(1 for k in PENTACOIN_ITEMS if k.startswith('banner_penta_')) >= 10, '10 capas')
check(sum(1 for k in PENTACOIN_ITEMS if k.startswith('skin_penta_')) >= 10, '10 pecas')
check(sum(1 for k in PENTACOIN_ITEMS if k.startswith('frame_penta_')) >= 10, '10 molduras')
check(PENTACOIN_PACKS_ENABLED is False, 'pacotes desligados')
from xadrez import create_app
from tests._csrf_client import install
from core.db import get_db
app = install(create_app()); app.config['TESTING'] = True
c = app.test_client()
c.post('/register', json={'username':'penta294','password':'Capy!294xyz'})
check(c.get('/auth/me').get_json()['pentacoins'] == 0, 'saldo inicial 0')
check(c.post('/purchase', json={'item':'banner_penta_aurora'}).status_code == 400,
      'sem saldo recusa')
with get_db() as conn:
    check(grant_pentacoins(conn, 'penta294', 'seal_stockfish') == 3, 'grant raro +3')
    check(grant_pentacoins(conn, 'penta294', 'seal_stockfish') == 0, 'grant 1x so')
    grant_pentacoins(conn, 'penta294', 'diploma_lendario')
    conn.commit()
r = c.post('/purchase', json={'item':'stickers_penta'})
check(r.status_code == 200 and r.get_json()['pentacoins'] == 1, 'compra atomica debita')
check('stickers_penta' in r.get_json()['inventory'], 'item no inventario')
# ADM recebe catalogo completo; comum nao
with get_db() as conn:
    conn.execute("UPDATE users SET is_admin = 1 WHERE username = 'penta294'")
    conn.commit()
me = c.get('/auth/me').get_json()
check(set(PENTACOIN_ITEMS) <= set(me['inventory']), 'ADM com catalogo premium')
me2 = c.get('/auth/me').get_json()
check(len(me2['inventory']) == len(set(me2['inventory'])), 'sem duplicar')
c2 = app.test_client()
c2.post('/register', json={'username':'comum294','password':'Capy!294xyz'})
inv = c2.get('/auth/me').get_json()['inventory']
check(not (set(PENTACOIN_ITEMS) & set(inv)), 'comum nao recebe premium')
tpl = open('templates/index.html/index.html', encoding='utf-8').read()
# Beta 295: aba separada removida por pedido do Gabriel; premium
# mora nas abas normais (Capas/Pecas/Molduras) com selo e previa real.
check('pentacoin.svg' in tpl and 'renderPentacoinShop' not in tpl
      and 'tab-shop-premium' not in tpl and 'isPentaItem' in tpl
      and 'pentaBadgeHtml' in tpl, 'cliente pentacoin sem aba separada')
css = open('static/capybara-beta.css', encoding='utf-8').read()
check('penta-shine' in css and 'prefers-reduced-motion' in css, 'animacao + reduced')
print('ERROS:', erros or 'nenhum')
sys.exit(1 if erros else 0)
