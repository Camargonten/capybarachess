"""Beta 79: auditoria profunda (inventário presente/compra × promo, meta
semanal na virada do ano, hierarquia de apelido, chat de clube público,
rating corrompido na fila ranqueada, tradutor PG, frontend).

Bugs reproduzidos antes da correção:
- aceitar presente (e comprar na loja) gravava o inventário absoluto da
  leitura inicial: no PostgreSQL, a trava user:{username} não serializa
  contra a trava global do promo unlock_all, e os itens do código sumiam;
- chave '%Y-%W' da meta semanal trocava no meio da semana na virada do
  ano (2026-W52 → 2027-W00) e a meta era resgatável 2x;
- colíder/vice trocavam o apelido do líder (hierarquia só valia p/ título);
- chat de clube público legível por não-membro e por anônimo;
- fila ranqueada: rating NULL/texto quebrava o join com 500;
- /auth/google/callback sem rate_limit;
- tradutor PG: julianday('now') e coluna qualificada em (now-col)*N,
  MIN/MAX escalares com ?/coluna dos dois lados vazavam;
- frontend: bandeira emoji, ▶ decorativo, ping sem guarda de aba
  escondida, badges sem trava em voo, fetch sem encode, diálogos sem
  tradução.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta79.db python3 tests/test_beta79_audit.py
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
import blueprints.social as social_mod  # noqa: E402
from core.constants import PROMO_CODES, SHOP_ITEMS  # noqa: E402
from core.db import get_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.security import limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-beta79-teste'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


def make_user(name):
    limiter._requests.clear()
    client = app.test_client()
    assert client.post('/register', json={'username': name, 'password': PASSWORD}).status_code == 200, name
    return client


def sql(sql_text, params=()):
    with get_db() as conn:
        return conn.execute(sql_text, params).fetchall()


def inventory_of(username):
    row = sql("SELECT inventory FROM users WHERE username = ?", (username,))[0]
    return set(json.loads(row[0] or '[]'))


PROMO_CODES['testebeta79'] = {
    'type': 'unlock_all', 'max_global_uses': None, 'set_coins': 2000,
    'description': 'teste beta79',
}

# --- 1. Sequência antiga (SQL puro): escrita absoluta apaga o promo -------
promo_user = make_user('Promo79')
with get_db() as conn:
    conn.execute("INSERT INTO users (username, password, coins, inventory) VALUES ('Scratch79', 'x', 0, '[]')")
# leitura inicial do aceite de presente (padrão antigo)
stale = sql("SELECT inventory FROM users WHERE username = 'Scratch79'")[0][0]
# promo unlock_all comita no meio (escrita guardada dele casa: nada gravado ainda)
all_items = json.dumps(sorted(SHOP_ITEMS.keys()))
with get_db() as conn:
    upd = conn.execute(
        "UPDATE users SET inventory = ? WHERE username = 'Scratch79' AND COALESCE(inventory, '') = COALESCE(?, '')",
        (all_items, stale))
    check(upd.rowcount == 1, 'promo comita entre leitura e escrita do presente')
# escrita ANTIGA do presente: absoluta, a partir da leitura inicial
with get_db() as conn:
    conn.execute("UPDATE users SET inventory = ? WHERE username = 'Scratch79'",
                 (json.dumps(sorted(set(json.loads(stale)) | {'frame_bronze'})),))
check(inventory_of('Scratch79') == {'frame_bronze'},
      'sequência antiga reproduzida: itens do promo somem (só sobra o do presente)')

# --- 2. Fluxos HTTP: presente aceito, promo depois, compra ----------------
alice = make_user('Presente79A')
bob = make_user('Presente79B')
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Presente79A', 'Presente79B', 'accepted')")
    conn.execute("UPDATE users SET coins = 5000 WHERE username = 'Presente79A'")
limiter._requests.clear()
r = alice.post('/gifts', json={'recipient': 'Presente79B', 'item_id': 'frame_bronze', 'message': 'oi'})
check(r.status_code == 200, f'enviar presente (veio {r.status_code})')
gift_id = sql("SELECT id FROM gift_requests WHERE recipient = 'Presente79B' ORDER BY id DESC LIMIT 1")[0][0]
limiter._requests.clear()
r = bob.post('/gifts/respond', json={'gift_id': gift_id, 'accept': True})
check(r.status_code == 200, f'aceitar presente (veio {r.status_code})')
check('frame_bronze' in inventory_of('Presente79B'), 'item do presente no inventário')
limiter._requests.clear()
r = bob.post('/redeem_promo', json={'code': 'testebeta79'})
check(r.status_code == 200, f'redeem unlock_all (veio {r.status_code})')
inv_bob = inventory_of('Presente79B')
check(set(SHOP_ITEMS.keys()) <= inv_bob and 'frame_bronze' in inv_bob,
      'inventário completo do promo preserva o item do presente')
# compra normal continua debitando e somando
carol = make_user('Compra79')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 1000 WHERE username = 'Compra79'")
buy_item = next(i for i, price in SHOP_ITEMS.items() if price <= 900)
limiter._requests.clear()
r = carol.post('/purchase', json={'item': buy_item})
check(r.status_code == 200, f'comprar item {buy_item} (veio {r.status_code} {r.get_json()})')
check(buy_item in inventory_of('Compra79'), 'item comprado no inventário')
# guardas estruturais das escritas
social_src = read('blueprints', 'social.py')
user_src = read('blueprints', 'user.py')
check("SET inventory = ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')" in social_src,  # Beta 116 (S2)
      'aceite de presente grava inventário guardado')
purchase_seg = user_src[user_src.index("@user_bp.route('/purchase'"):]
purchase_seg = purchase_seg[:4000]  # Beta 92: handler cresceu (CAST/_as_text)
check("AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')" in purchase_seg,
      'compra grava inventário guardado')

# --- 3. Meta semanal: chave pela segunda-feira -----------------------------
check(social_mod._club_week_key(datetime.datetime(2026, 12, 28)) ==
      social_mod._club_week_key(datetime.datetime(2027, 1, 1)),
      'segunda 28/12/2026 e sexta 01/01/2027 têm a mesma chave de semana')
check(social_mod._club_week_key(datetime.datetime(2027, 1, 1)) !=
      social_mod._club_week_key(datetime.datetime(2027, 1, 4)),
      'segunda seguinte (04/01/2027) tem chave nova')
check("strftime('%Y-%W')" not in social_src, 'chave %Y-%W removida do social.py')

# --- 4. Apelido respeita a hierarquia --------------------------------------
ana = make_user('Dona79')
duda = make_user('Colider79')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 9000 WHERE username IN ('Dona79', 'Colider79')")
limiter._requests.clear()
club_id = ana.post('/clubs/create', json={'name': 'Clube Apelido 79', 'badge_id': 2}).get_json()['club_id']
with get_db() as conn:
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, 'Colider79', 'coleader')", (club_id,))
    conn.execute("UPDATE clubs SET member_count = 2 WHERE id = ?", (club_id,))
limiter._requests.clear()
r = duda.post(f'/clubs/{club_id}/members/profile', json={'username': 'Dona79', 'nickname': 'invasor'})
check(r.status_code == 403, f'colíder não troca apelido da líder (veio {r.status_code})')
limiter._requests.clear()
r = duda.post(f'/clubs/{club_id}/members/profile', json={'username': 'Colider79', 'nickname': 'eu mesmo'})
check(r.status_code == 200, f'colíder troca o próprio apelido (veio {r.status_code})')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/members/profile', json={'username': 'Colider79', 'nickname': 'apelido dado'})
check(r.status_code == 200, f'líder troca apelido de colíder (veio {r.status_code})')

# --- 5. Chat de clube público: só membro lê ---------------------------------
with get_db() as conn:
    conn.execute("INSERT INTO club_messages (club_id, sender, content) VALUES (?, 'Dona79', 'segredo interno 79')", (club_id,))
fora = make_user('Fora79')
limiter._requests.clear()
r = fora.get(f'/clubs/{club_id}')
check(r.status_code == 200 and r.get_json()['messages'] == [],
      'não-membro vê preview do clube público sem o chat')
limiter._requests.clear()
r = app.test_client().get(f'/clubs/{club_id}')
check(r.status_code == 401 and 'segredo interno 79' not in r.get_data(as_text=True),
      'anônimo não lê o chat (401 do before_request, sem vazamento)')
limiter._requests.clear()
r = duda.get(f'/clubs/{club_id}')
msgs = r.get_json()['messages']
check(any(m['content'] == 'segredo interno 79' for m in msgs), 'membro lê o chat do clube')

# --- 6. Fila ranqueada com rating corrompido --------------------------------
ranked_user = make_user('Fila79')
with get_db() as conn:
    conn.execute("UPDATE users SET rating = NULL, google_sub = 'sub79' WHERE username = 'Fila79'")
limiter._requests.clear()
r = ranked_user.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200 and r.get_json().get('rating') == 400,
      f'join com rating NULL entra na fila com 400 (veio {r.status_code} {r.get_json()})')
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 'abc', google_sub = 'sub79' WHERE username = 'Fila79'")
    conn.execute("DELETE FROM ranked_queue WHERE username = 'Fila79'")
limiter._requests.clear()
r = ranked_user.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200 and r.get_json().get('rating') == 400,
      f'join com rating texto entra na fila com 400 (veio {r.status_code})')
db_src = read('core', 'db.py')
check("UPDATE users SET rating = 400 WHERE rating IS NULL" in db_src, 'boot cura rating NULL')

# --- 7. Tradutor PostgreSQL --------------------------------------------------
cases = [
    ("SELECT * FROM t WHERE (julianday('now') - julianday(q.queued_at)) * 1440 > 5",
     ['julianday'], ['EXTRACT(EPOCH']),
    ("SELECT julianday('now') * 86400 FROM t", ['julianday'], ['EXTRACT(EPOCH']),
    ("SELECT julianday('now') FROM t", ['julianday'], ['EXTRACT(EPOCH']),
    ("SELECT MIN(?, rating) FROM t", ['MIN('], ['LEAST(%s, rating)']),
    ("SELECT MAX(score, bonus) FROM t", ['MAX('], ['GREATEST(score, bonus)']),
    ("SELECT MAX(rating) FROM t", [], ['MAX(rating)']),
    ("SELECT julianday(ts) * 2 FROM t", ['julianday'], ['EXTRACT(EPOCH']),
]
for sql_text, forbidden, required in cases:
    out = translate_sql(sql_text).sql
    check(all(f not in out for f in forbidden) and all(r in out for r in required),
          f'tradutor PG: {sql_text[:60]} → {out[:60]}')

# --- 8. Estruturais: callback Google, empate PvP -----------------------------
xadrez_src = read('xadrez.py')
cb = xadrez_src.index('def google_callback():')
check('@rate_limit' in xadrez_src[max(0, cb - 400):cb], 'callback do Google com rate_limit')
game_src = read('blueprints', 'game.py')
check('offered.rowcount' in game_src and 'cancelled.rowcount' in game_src and 'declined.rowcount' in game_src,
      'draw_offer PvP confere rowcount nos três ramos')

# --- 9. Frontend --------------------------------------------------------------
html = read('templates', 'index.html', 'index.html')
html = __import__('i18n_fonte').com_dicionarios(html)  # Beta 293 (item 6): dicionarios em static/i18n/
check('▶' not in html, 'sem ▶ decorativo no template')
check('countryFlagEmoji' not in html, 'bandeira emoji removida')
check('flagHtml(userData.country_code)' in html, 'perfil usa bandeira SVG')
ping_seg = html[html.index('function pingPresence()'):html.index('function pingPresence()') + 300]
check('document.hidden' in ping_seg, 'ping de presença pausa com aba escondida')
check('missionsFetchInFlight' in html and 'function fetchMissionsData()' in html, 'badges com trava em voo')  # Beta 83: trava compartilhada das três buscas ao /missions
check('encodeURIComponent(data.game_id)' in html, 'state pós-clube com encodeURIComponent')
for phrase in ('Apelido', 'Sair do clube', 'Atualizado.', 'Carregando missões...'):
    check(html.count(f"'{phrase}':") >= 6, f'frase nos 6 idiomas de featurePhrases: {phrase}')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('tudo ok')
