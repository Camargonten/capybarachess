"""Ciclo 2: guarda de inventario pentacoin/ADM + estorno na moeda certa."""
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo2-loja.db')
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from core.pentacoin import grant_admin_premium, PENTACOIN_ITEMS
from core.sanitize import gift_refund_amount

conn = sqlite3.connect(':memory:')
conn.row_factory = sqlite3.Row
conn.executescript("""
CREATE TABLE users (username TEXT, coins INTEGER, pentacoins INTEGER,
                    inventory TEXT);
CREATE TABLE gift_requests (id INTEGER PRIMARY KEY, sender TEXT,
    recipient TEXT, status TEXT, item_id TEXT, item_price INTEGER,
    fee INTEGER, responded_at TEXT);
INSERT INTO users VALUES ('ana', 1000, 0, '["frame_oak"]'),
                         ('bob', 1000, 10, '[]');
""")

# Grant ADM com leitura velha preserva item concorrente
inv = grant_admin_premium(conn, 'ana', [])
stored = set(json.loads(conn.execute(
    "SELECT inventory FROM users WHERE username='ana'").fetchone()[0]))
check('frame_oak' in stored and set(PENTACOIN_ITEMS) <= stored,
      'grant ADM preserva frame_oak e completa premium')
inv2 = grant_admin_premium(conn, 'ana', inv)
check(inv2 == inv, 'grant ADM idempotente')

# Taxa de estorno pentacoin capada em 1 (corrompida nao cunha)
check(gift_refund_amount('stickers_penta', 4, 999, PENTACOIN_ITEMS,
                         fee_cap=1) == 5,
      'estorno penta: preco 4 + taxa capada 1 = 5')
check(gift_refund_amount('frame_oak', 99999, 999, {'frame_oak': 90}) == 140,
      'estorno camarcoins segue clampado (90+50)')

# Helpers de reset/excluir: presente pentacoin pendente estorna em P
from blueprints.user import (_refund_pending_gifts_to_recipient,
                             _cancel_pending_gifts_sent_by)
conn.execute("INSERT INTO gift_requests VALUES "
             "(1,'bob','ana','pending','stickers_penta',4,1,NULL)")
_refund_pending_gifts_to_recipient(conn, 'ana')
row = conn.execute("SELECT coins, pentacoins FROM users "
                   "WHERE username='bob'").fetchone()
check(row['pentacoins'] == 15 and row['coins'] == 1000,
      f"destinatario sai: remetente +5P, coins intactos ({tuple(row)})")

conn.execute("INSERT INTO gift_requests VALUES "
             "(2,'bob','ana','pending','stickers_penta',4,1,NULL)")
conn.execute("INSERT INTO gift_requests VALUES "
             "(3,'bob','ana','pending','frame_oak',90,10,NULL)")
total, total_penta = _cancel_pending_gifts_sent_by(conn, 'bob')
check(total_penta == 5 and total == 100,
      f'remetente reseta: 5P e 100 camarcoins separados ({total}, {total_penta})')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
