"""Utilidades da loja (rodada 350, pedido do Gabriel 2026-12-22).

12 itens novos que nao sao cosmetico de moldura/capa/pecas:
7 em camarcoins e 5 em pentacoins, sem pay-to-win (nada de
rating/forca/relogio/vantagem em partida).

Tres naturezas:
- permanente: posse no inventario (como o resto da loja);
- consumivel: cargas em `shop_utilities` (maximo por item,
  comprar/presentear alem do teto e recusado sem debitar);
- temporario: validade em `shop_utilities.expires_at` (renovar
  soma 30 dias a partir do maior entre agora e a validade atual,
  com teto de 90 dias restantes; alem disso a compra e recusada).

Consumivel/temporario NAO entra no inventario: o inventario e um
conjunto (sem quantidade/validade) e marcaria "ja possui" para
sempre. Quem concede (compra, presente entre jogadores, presente
do painel) chama `grant_utility` dentro da propria transacao;
quem usa chama `consume_charge`/`utility_active`, sempre no
servidor. Carga/validade corrompida e fail-closed (vale 0/expirado).
"""
import time

# item -> (natureza, teto de cargas ou dias por concessao)
UTILITY_DEFS = {
    # camarcoins
    'util_name_voucher': ('charge', 3),      # troca de nome gratis
    'util_gift_fee_voucher': ('charge', 3),  # presente sem taxa
    'util_bio_long': ('permanent', 0),       # bio ate 120
    'util_status_30d': ('days', 30),         # status no perfil
    'util_notebook': ('permanent', 0),       # caderno privado
    'util_favorite_games': ('permanent', 0),  # partidas favoritas
    'util_vault': ('permanent', 0),          # cofre de camarcoins
    # pentacoins
    'util_title_custom': ('permanent', 0),   # titulo personalizado
    'util_showcase_slot2': ('permanent', 0),  # +1 slot da vitrine
    'util_country_change': ('charge', 1),    # trocar bandeira 1x
    'util_club_highlight_30d': ('days', 30),  # destaque no clube
    'util_profile_bg': ('permanent', 0),     # fundo do perfil
}
UTILITY_ITEMS = frozenset(UTILITY_DEFS)
CHARGE_ITEMS = frozenset(i for i, (k, _v) in UTILITY_DEFS.items()
                         if k == 'charge')
TEMPORARY_ITEMS = frozenset(i for i, (k, _v) in UTILITY_DEFS.items()
                            if k == 'days')
PERMANENT_UTILITY_ITEMS = frozenset(
    i for i, (k, _v) in UTILITY_DEFS.items() if k == 'permanent')
# Nao-permanente nunca entra no inventario (nem via unlock_all/ADM).
NON_INVENTORY_ITEMS = CHARGE_ITEMS | TEMPORARY_ITEMS

UTILITY_NAMES = {
    'util_name_voucher': 'Vale Troca de Nome',
    'util_gift_fee_voucher': 'Vale Presente sem Taxa',
    'util_bio_long': 'Bio Estendida',
    'util_status_30d': 'Status no Perfil (30 dias)',
    'util_notebook': 'Caderno do Enxadrista',
    'util_favorite_games': 'Partidas Favoritas',
    'util_vault': 'Cofre de Camarcoins',
    'util_title_custom': 'Título Personalizado',
    'util_showcase_slot2': 'Slot Extra da Vitrine II',
    'util_country_change': 'Vale Troca de Bandeira',
    'util_club_highlight_30d': 'Destaque no Clube (30 dias)',
    'util_profile_bg': 'Fundo de Perfil',
}

MAX_REMAINING_DAYS = 90
BIO_LONG_MAX = 120
STATUS_MAX_CHARS = 60
TITLE_MAX_CHARS = 24
NOTEBOOK_MAX_CHARS = 2000
FAVORITE_GAMES_MAX = 50
PROFILE_BG_CHOICES = ('mata', 'atlantico', 'ipe', 'por_do_sol',
                      'cerrado', 'noite')
# Países com bandeira desenhada no jogo (static/flags/<codigo>.svg).
# O Vale Troca de Bandeira só aceita estes (volta 1 da 350): código
# fora da lista é recusado SEM consumir a carga — antes 'ZZ' era
# aceito, queimava o vale e a bandeira nem existia para mostrar.
FLAG_COUNTRY_CODES = frozenset({
    'AR', 'BR', 'CN', 'CU', 'DE', 'EG', 'ES', 'FR', 'GB', 'GE',
    'HU', 'IN', 'IT', 'JP', 'KR', 'LV', 'MX', 'NG', 'NL', 'NO',
    'PL', 'PT', 'RU', 'SE', 'TR', 'US', 'UZ',
})


def _row(conn, username, item_id):
    return conn.execute(
        "SELECT charges, expires_at FROM shop_utilities "
        "WHERE CAST(username AS TEXT) = ? AND CAST(item_id AS TEXT) = ?",
        (username, item_id)).fetchone()


def _safe_charges(raw):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 0
    return value if 0 < value <= 1000 else 0


def _safe_expiry(raw):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    return value if 0 < value < 4102444800 else 0.0  # ate 2100


def utility_state(conn, username):
    """{item: {'charges': n, 'expires_at': epoch, 'active': bool}}.

    So consumivel/temporario; permanente se le do inventario.
    Linha corrompida (carga negativa/gigante, validade ilegivel)
    vale como zerada/expirada, nunca como beneficio.
    """
    now = time.time()
    state = {}
    for item_id in NON_INVENTORY_ITEMS:
        state[item_id] = {'charges': 0, 'expires_at': 0.0,
                          'active': False}
    rows = conn.execute(
        "SELECT item_id, charges, expires_at FROM shop_utilities "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()
    for row in rows:
        item_id = row['item_id']
        if isinstance(item_id, bytes):
            item_id = item_id.decode('utf-8', 'replace')
        if item_id not in state:
            continue
        charges = _safe_charges(row['charges'])
        expires = _safe_expiry(row['expires_at'])
        kind = UTILITY_DEFS[item_id][0]
        state[item_id] = {
            'charges': charges if kind == 'charge' else 0,
            'expires_at': expires if kind == 'days' else 0.0,
            'active': (charges > 0 if kind == 'charge'
                       else expires > now),
        }
    return state


def can_grant(conn, username, item_id):
    """Cabe mais uma concessao sem passar do teto?"""
    kind, cap = UTILITY_DEFS[item_id]
    if kind == 'permanent':
        return True
    row = _row(conn, username, item_id)
    if kind == 'charge':
        return _safe_charges(row['charges'] if row else 0) < cap
    now = time.time()
    current = _safe_expiry(row['expires_at'] if row else 0)
    remaining = max(0.0, current - now)
    return remaining + cap * 86400 <= MAX_REMAINING_DAYS * 86400 + 60


def grant_utility(conn, username, item_id):
    """Concede 1 carga / +30 dias. False = teto (nada gravado).

    Roda na transacao do chamador; incremento atomico com teto
    no WHERE (ver abaixo) fecha corrida entre travas distintas.
    """
    kind, cap = UTILITY_DEFS[item_id]
    if kind == 'permanent':
        return True
    if not can_grant(conn, username, item_id):
        return False
    row = _row(conn, username, item_id)
    if row:
        # Incremento atomico com teto no WHERE: corrida entre
        # compra (trava user:) e resgate do painel (trava propria)
        # nao duplica nem passa do teto; quem perde recebe False
        # e o chamador desfaz debito/resgate.
        if kind == 'charge':
            updated = conn.execute(
                "UPDATE shop_utilities SET charges = "
                "CAST(charges AS INTEGER) + 1, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE CAST(username AS TEXT) = ? "
                "AND CAST(item_id AS TEXT) = ? "
                "AND CAST(charges AS INTEGER) BETWEEN 0 AND ?",
                (username, item_id, cap - 1))
        else:
            now = time.time()
            updated = conn.execute(
                "UPDATE shop_utilities SET expires_at = CASE WHEN "
                "CAST(expires_at AS REAL) > ? "
                "THEN CAST(expires_at AS REAL) + ? ELSE ? END, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE CAST(username AS TEXT) = ? "
                "AND CAST(item_id AS TEXT) = ? "
                "AND COALESCE(CAST(expires_at AS REAL), 0) <= ?",
                (now, cap * 86400, now + cap * 86400, username,
                 item_id,
                 now + (MAX_REMAINING_DAYS - cap) * 86400 + 60))
        if updated.rowcount == 1:
            return True
        # Linha corrompida (texto ilegivel/BLOB) pode nao casar o
        # CAST: se o valor saneado cabe, regrava absoluto uma vez.
        if not can_grant(conn, username, item_id):
            return False
        charges = (_safe_charges(row['charges']) + 1
                   if kind == 'charge' else 0)
        expires = (0.0 if kind == 'charge' else
                   max(time.time(), _safe_expiry(row['expires_at']))
                   + cap * 86400)
        conn.execute(
            "UPDATE shop_utilities SET charges = ?, expires_at = ?, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(item_id AS TEXT) = ?",
            (charges, expires, username, item_id))
        return True
    charges = 1 if kind == 'charge' else 0
    expires = 0.0 if kind == 'charge' else time.time() + cap * 86400
    conn.execute(
        "INSERT INTO shop_utilities (username, item_id, charges, "
        "expires_at) VALUES (?, ?, ?, ?)",
        (username, item_id, charges, expires))
    return True

def consume_charge(conn, username, item_id):
    """Gasta 1 carga se houver. True = gastou (uso liberado)."""
    if item_id not in CHARGE_ITEMS:
        return False
    updated = conn.execute(
        "UPDATE shop_utilities SET charges = "
        "CAST(charges AS INTEGER) - 1, updated_at = CURRENT_TIMESTAMP "
        "WHERE CAST(username AS TEXT) = ? "
        "AND CAST(item_id AS TEXT) = ? "
        "AND CAST(charges AS INTEGER) BETWEEN 1 AND 1000",
        (username, item_id))
    return updated.rowcount == 1


def utility_active(conn, username, item_id):
    """Temporario vigente agora (expirado = desligado, sem apagar)."""
    if item_id not in TEMPORARY_ITEMS:
        return False
    row = _row(conn, username, item_id)
    return bool(row) and _safe_expiry(row['expires_at']) > time.time()


def charges_of(conn, username, item_id):
    row = _row(conn, username, item_id)
    return _safe_charges(row['charges'] if row else 0)


def restore_charge(conn, username, item_id):
    """Devolve 1 carga consumida cujo benefício não se realizou
    (volta 1 da 350: presente sem taxa recusado/cancelado/expirado).

    Não passa pelo teto de compra: quem gastou, repôs o estoque até
    o teto e depois recebe a devolução não perde a carga que pagou.
    Teto duro de sanidade (1000, o mesmo de _safe_charges). Roda na
    transação do chamador, que já reivindicou a transição uma vez.
    """
    if item_id not in CHARGE_ITEMS:
        return False
    row = _row(conn, username, item_id)
    if row:
        updated = conn.execute(
            "UPDATE shop_utilities SET charges = "
            "CAST(charges AS INTEGER) + 1, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(item_id AS TEXT) = ? "
            "AND CAST(charges AS INTEGER) BETWEEN 0 AND 999",
            (username, item_id))
        if updated.rowcount == 1:
            return True
        charges = _safe_charges(row['charges']) + 1
        conn.execute(
            "UPDATE shop_utilities SET charges = ?, "
            "updated_at = CURRENT_TIMESTAMP "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(item_id AS TEXT) = ?",
            (charges, username, item_id))
        return True
    conn.execute(
        "INSERT INTO shop_utilities (username, item_id, charges, "
        "expires_at) VALUES (?, ?, 1, 0)", (username, item_id))
    return True
