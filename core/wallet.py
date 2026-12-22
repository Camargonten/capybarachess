"""Carteira: extrato (wallet_ledger) e confirmacao de compra.

Toda movimentacao nova grava uma linha no extrato na MESMA
transacao do debito/credito. Conta antiga ganha uma linha
'opening' (saldo de abertura) na primeira leitura do extrato,
sem inventar historico: o passado nao e reconstruido.

Quote: confirmacao obrigatoria de 2 minutos emitida pelo
servidor (preco, moeda, taxa, saldo antes/depois). O token vai
ao cliente; no banco fica so o hash. Usar o quote uma vez.
"""
import hashlib
import secrets
import time

QUOTE_TTL_SECONDS = 120
UNDO_WINDOW_SECONDS = 600
CURRENCIES = ('camarcoins', 'pentacoins')
_COLUMN = {'camarcoins': 'coins', 'pentacoins': 'pentacoins'}


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def balances(conn, username):
    row = conn.execute(
        "SELECT coins, pentacoins FROM users "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    if not row:
        return None
    return {'camarcoins': _int(row['coins']),
            'pentacoins': _int(row['pentacoins'])}


def record_ledger(conn, username, currency, delta, balance_after,
                  kind, ref_type='', ref_id='', idempotency_key=None,
                  detail=''):
    conn.execute(
        "INSERT INTO wallet_ledger (username, currency, delta, "
        "balance_after, kind, ref_type, ref_id, idempotency_key, "
        "detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (username, currency, int(delta), int(balance_after), kind,
         ref_type, str(ref_id or ''), idempotency_key or None,
         str(detail or '')[:200], int(time.time())))


def ensure_opening(conn, username):
    """Saldo de abertura 1x por moeda (backfill honesto)."""
    current = balances(conn, username)
    if current is None:
        return None
    for currency in CURRENCIES:
        exists = conn.execute(
            "SELECT 1 FROM wallet_ledger WHERE "
            "CAST(username AS TEXT) = ? AND CAST(currency AS TEXT) = ? "
            "LIMIT 1", (username, currency)).fetchone()
        if not exists:
            record_ledger(conn, username, currency, 0,
                          current[currency], 'opening',
                          detail='Saldo de abertura do extrato')
    return current


def create_quote(conn, username, kind, item_id, currency, price,
                 fee=0, recipient='', nature='permanent',
                 charges=0, days=0, cap=0):
    current = balances(conn, username)
    if current is None:
        return None
    total = int(price) + int(fee)
    token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = int(time.time())
    conn.execute(
        "INSERT INTO shop_quotes (token_hash, username, kind, "
        "item_id, currency, price, fee, total, recipient, nature, "
        "balance_before, balance_after, expires_at, used_at, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
        "?, 0, ?)",
        (token_hash, username, kind, item_id, currency, int(price),
         int(fee), total, recipient or '', nature,
         current[currency], current[currency] - total,
         now + QUOTE_TTL_SECONDS, now))
    return {
        'quote_token': token, 'kind': kind, 'item_id': item_id,
        'currency': currency, 'price': int(price), 'fee': int(fee),
        'total': total, 'recipient': recipient or '',
        'nature': nature, 'charges': int(charges), 'days': int(days),
        'cap': int(cap), 'balance_before': current[currency],
        'balance_after': current[currency] - total,
        'expires_in_seconds': QUOTE_TTL_SECONDS,
    }


def claim_quote(conn, username, token, kind, item_id, currency,
                recipient=''):
    """Valida e consome o quote. None = invalido/expirado/usado."""
    if not isinstance(token, str) or not token:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = int(time.time())
    row = conn.execute(
        "SELECT * FROM shop_quotes WHERE token_hash = ? "
        "AND CAST(username AS TEXT) = ? AND CAST(kind AS TEXT) = ? "
        "AND CAST(item_id AS TEXT) = ? "
        "AND CAST(currency AS TEXT) = ? "
        "AND COALESCE(CAST(recipient AS TEXT), '') = ? "
        "AND used_at = 0 AND expires_at >= ?",
        (token_hash, username, kind, item_id, currency,
         recipient or '', now)).fetchone()
    if not row:
        return None
    claimed = conn.execute(
        "UPDATE shop_quotes SET used_at = ? WHERE token_hash = ? "
        "AND used_at = 0", (now, token_hash))
    if claimed.rowcount != 1:
        return None
    return row
