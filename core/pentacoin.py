"""Pentacoin (Beta 294, pedido do Gabriel 19:06): moeda rara.

Catálogo premium comprável SÓ com pentacoin: 10 capas, 10
conjuntos de peças e 10 molduras animados + utilidades sem
pay-to-win (efeito de nome, aura de perfil, slot extra da
Vitrine, adesivos de chat). Nada de vantagem em rating/força/
relógio.

Obtenção: pacotes com dinheiro real ficam PRONTOS mas
DESLIGADOS (monetização é última prioridade; ativa quando o
Gabriel pedir, com servidor/domínio). Proposta documentada:
R$4,90=5, R$9,90=12, R$19,90=28, R$39,90=65, R$79,90=150.
Fontes gratuitas raras, uma vez só, servidor autoridade:
diploma lendário +2, primeiro selo Stockfish +3, primeiro
selo Super Grande Mestre +2. Sem conversão de moeda comum
(senão perde a raridade).
"""

PENTACOIN_PACKS_ENABLED = False  # desligado até o Gabriel pedir
PENTACOIN_PACKS_BRL = {490: 5, 990: 12, 1990: 28, 3990: 65, 7990: 150}

# item -> preço em pentacoin
PENTACOIN_ITEMS = {
    # 10 capas animadas
    'banner_penta_aurora': 8, 'banner_penta_nebula': 10,
    'banner_penta_solar': 8, 'banner_penta_ocean': 6,
    'banner_penta_ember': 6, 'banner_penta_frost': 6,
    'banner_penta_prism': 12, 'banner_penta_void': 12,
    'banner_penta_bloom': 5, 'banner_penta_storm': 9,
    # 10 conjuntos de peças animados
    'skin_penta_aurora': 10, 'skin_penta_nebula': 12,
    'skin_penta_solar': 10, 'skin_penta_ocean': 8,
    'skin_penta_ember': 8, 'skin_penta_frost': 8,
    'skin_penta_prism': 15, 'skin_penta_void': 15,
    'skin_penta_bloom': 7, 'skin_penta_storm': 11,
    # 10 molduras animadas
    'frame_penta_aurora': 6, 'frame_penta_nebula': 8,
    'frame_penta_solar': 6, 'frame_penta_ocean': 5,
    'frame_penta_ember': 5, 'frame_penta_frost': 5,
    'frame_penta_prism': 10, 'frame_penta_void': 10,
    'frame_penta_bloom': 4, 'frame_penta_storm': 7,
    # utilidades (sem pay-to-win)
    'name_effect_penta': 5,     # nome com brilho correndo
    'aura_penta': 5,            # aura animada no perfil
    'showcase_slot_penta': 8,   # 4º slot da Vitrine
    'stickers_penta': 4,        # adesivos SVG no chat
    # Beta 296: musica premium (precos na faixa 4-15P)
    'music_match_penta': 6,     # trilha do jogo durante a partida
    'playlist_penta': 10,       # playlist de arquivos do aparelho
}

# concessões gratuitas raras (uma vez por conta)
PENTACOIN_GRANTS = {
    'diploma_lendario': 2,
    'seal_stockfish': 3,
    'seal_super_gm': 2,
}


def grant_pentacoins(conn, username, grant_key):
    """Concede pentacoin uma única vez (anti-farm por PK)."""
    amount = PENTACOIN_GRANTS.get(grant_key)
    if not amount or not username:
        return 0
    cursor = conn.execute(
        "INSERT INTO pentacoin_grants (username, grant_key, amount) "
        "SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM pentacoin_grants "
        "WHERE CAST(username AS TEXT) = ? AND CAST(grant_key AS TEXT) = ?)",
        (username, grant_key, amount, username, grant_key))
    if cursor.rowcount < 1:
        return 0
    conn.execute(
        "UPDATE users SET pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) + ? "
        "WHERE CAST(username AS TEXT) = ?", (amount, username))
    return amount


def grant_admin_premium(conn, username, inventory):
    """Beta 294 (19:07): conta ADM recebe todo o catalogo premium
    automaticamente (idempotente, sem duplicar; itens futuros
    entram na proxima chamada). Retorna inventario atualizado."""
    import json as _json
    current = set(inventory or [])
    missing = set(PENTACOIN_ITEMS) - current
    if not missing:
        return sorted(current)
    current |= missing
    conn.execute(
        "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ?",
        (_json.dumps(sorted(current)), username))
    return sorted(current)
