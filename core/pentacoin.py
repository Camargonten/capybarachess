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
selo Super Grande Mestre +2, e marcos extremos de longo
prazo (Beta 302) para incentivar o jogador a continuar
jogando sem conversão barata de Camacoins.
"""

from core.constants import SEAL_ELIGIBLE_SEALS

PENTACOIN_PACKS_ENABLED = False  # desligado até o Gabriel pedir
PENTACOIN_PACKS_BRL = {490: 5, 990: 12, 1990: 28, 3990: 65, 7990: 150}

# Beta 303: conversão proporcional equilibrada (anti-inflação com spread de 20%).
# 500 Camarcoins -> 1 Pentacoin (preserva o prestígio dos itens de 4P..15P = 2.000..7.500 Camarcoins)
# 1 Pentacoin -> 400 Camarcoins (impede arbitragem infinita e atua como dreno saudável)
CAMARCOIN_PER_PENTACOIN_BUY = 500
CAMARCOIN_PER_PENTACOIN_SELL = 400
PENTACOIN_CONVERT_MAX_PER_TX = 50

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

# Concessões gratuitas raras (uma vez por conta, servidor autoridade)
PENTACOIN_GRANTS = {
    'diploma_lendario': 2,
    'seal_stockfish': 3,
    'seal_super_gm': 2,
    # Beta 302: marcos extremos (difíceis, mas possíveis com dedicação)
    'wins_100': 3,          # 100 vitórias válidas (PvP ou bot)
    'wins_500': 8,          # 500 vitórias válidas (veterano)
    'pvp_wins_50': 4,       # 50 vitórias PvP online
    'pvp_wins_200': 10,     # 200 vitórias PvP online
    'elo_1800': 5,          # 1800+ Elo (Online calibrado ou Bermuda)
    'elo_2100': 12,         # 2100+ Elo (Online calibrado ou Bermuda)
    'seals_all_11': 8,      # todos os 11 selos oficiais
    'study_all_2500': 6,    # todos os 2.500 problemas de Estudos
    # Beta 297: conta que resgatou o codigo ADM (unlock_all)
    # recebe 100 pentacoins uma unica vez.
    'adm_unlock_100': 100,
}

# Temas de Estudo contabilizados para o marco de 2.500 problemas
_STUDY_MILESTONE_THEMES = (
    'attack', 'defense', 'mate1', 'mate2', 'mate3',
    'pawn', 'knight', 'bishop', 'queen', 'king',
)

# Catálogo de marcos públicos de Pentacoin exibido na aba Conquistas
# (chave, métrica, meta, recompensa)
PENTACOIN_MILESTONES = (
    ('diploma_lendario', 'legendary_diploma', 1, 2),
    ('seal_stockfish', 'seal_st', 1, 3),
    ('seal_super_gm', 'seal_sp', 1, 2),
    ('wins_100', 'total_wins', 100, 3),
    ('wins_500', 'total_wins', 500, 8),
    ('pvp_wins_50', 'pvp_wins', 50, 4),
    ('pvp_wins_200', 'pvp_wins', 200, 10),
    ('elo_1800', 'best_elo', 1800, 5),
    ('elo_2100', 'best_elo', 2100, 12),
    ('seals_all_11', 'seals_count', 11, 8),
    ('study_all_2500', 'study_count', 2500, 6),
)

_AUTO_MILESTONE_KEYS = {
    'wins_100', 'wins_500', 'pvp_wins_50', 'pvp_wins_200',
    'elo_1800', 'elo_2100', 'seals_all_11', 'study_all_2500',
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


def _safe_metric_int(val, default=0):
    try:
        return int(val or 0)
    except (TypeError, ValueError):
        return default


def pentacoin_milestone_metrics(conn, username):
    """Calcula no servidor as métricas reais dos marcos de Pentacoin.

    Considera apenas partidas legítimas (não restauradas, não assistidas
    e com histórico real >= 180 caracteres para evitar farm de desistência
    no lance 1) e Elo calibrado (Online com calibração >= 2 ou Bermuda).
    """
    if not username:
        return {}
    metrics = {
        'total_wins': 0,
        'pvp_wins': 0,
        'best_elo': 0,
        'seals_count': 0,
        'study_count': 0,
        'seal_st': 0,
        'seal_sp': 0,
        'legendary_diploma': 0,
    }
    # Vitórias válidas totais e PvP online (partidas reais, sem assistência/restauração)
    g_row = conn.execute(
        "SELECT "
        "SUM(CASE WHEN (CAST(white_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'white') "
        "OR (CAST(black_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'black') THEN 1 ELSE 0 END) AS total_wins, "
        "SUM(CASE WHEN CAST(game_type AS TEXT) = 'pvp' AND ("
        "(CAST(white_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'white') "
        "OR (CAST(black_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'black')) THEN 1 ELSE 0 END) AS pvp_wins "
        "FROM games WHERE (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?) "
        "AND COALESCE(CAST(restored AS INTEGER), 0) = 0 "
        "AND COALESCE(CAST(assisted AS INTEGER), 0) = 0 "
        "AND LENGTH(COALESCE(CAST(history AS TEXT), '')) >= 180",
        (username, username, username, username, username, username),
    ).fetchone()
    if g_row is not None:
        metrics['total_wins'] = _safe_metric_int(g_row[0])
        metrics['pvp_wins'] = _safe_metric_int(g_row[1])

    # Maior rating real entre Online (calibrado) e Bermuda
    u_row = conn.execute(
        "SELECT COALESCE(CAST(rating AS INTEGER), 0), "
        "COALESCE(CAST(calibration_games AS INTEGER), 0) "
        "FROM users WHERE CAST(username AS TEXT) = ?",
        (username,),
    ).fetchone()
    c_row = conn.execute(
        "SELECT MAX(COALESCE(CAST(rating AS INTEGER), 0)) "
        "FROM classic_profiles WHERE CAST(username AS TEXT) = ?",
        (username,),
    ).fetchone()
    online_elo = _safe_metric_int(u_row[0]) if u_row and _safe_metric_int(u_row[1]) >= 2 else 0
    bermuda_elo = _safe_metric_int(c_row[0]) if c_row else 0
    metrics['best_elo'] = max(online_elo, bermuda_elo)

    # Selos conquistados (total e específicos ST/SP)
    seals = {
        str(r[0]) for r in conn.execute(
            "SELECT DISTINCT CAST(seal AS TEXT) FROM achievements "
            "WHERE CAST(username AS TEXT) = ?", (username,)
        ).fetchall() if r and r[0]
    }
    # Beta 303: conta apenas os 11 selos elegíveis (bots 1 a 11)
    metrics['seals_count'] = len(seals.intersection(SEAL_ELIGIBLE_SEALS))
    metrics['seal_st'] = 1 if 'ST' in seals else 0
    metrics['seal_sp'] = 1 if 'SP' in seals else 0

    # Estudos resolvidos nos 10 temas principais
    placeholders = ','.join('?' for _ in _STUDY_MILESTONE_THEMES)
    s_row = conn.execute(
        "SELECT COUNT(DISTINCT CAST(puzzle_id AS TEXT)) FROM study_solved "
        f"WHERE CAST(username AS TEXT) = ? AND CAST(theme AS TEXT) IN ({placeholders})",
        (username, *_STUDY_MILESTONE_THEMES),
    ).fetchone()
    metrics['study_count'] = _safe_metric_int(s_row[0]) if s_row else 0

    # Diploma lendário já resgatado
    d_row = conn.execute(
        "SELECT COUNT(*) FROM diploma_claims WHERE CAST(username AS TEXT) = ? "
        "AND CAST(diploma_key AS TEXT) IN ('study_all', 'seals_all')",
        (username,),
    ).fetchone()
    metrics['legendary_diploma'] = 1 if (d_row and _safe_metric_int(d_row[0]) > 0) else 0
    return metrics


def check_pentacoin_milestones(conn, username):
    """Verifica e concede automaticamente marcos extremos de Pentacoin.

    Idempotente: só consulta métricas se ainda houver algum marco
    automático pendente para a conta, e cada marco é pago no máximo
    uma vez via pentacoin_grants. Retorna (total_concedido, chaves).
    """
    if not username or username.startswith('Bot:') or username.startswith('Convidado_'):
        return 0, []
    granted_rows = conn.execute(
        "SELECT CAST(grant_key AS TEXT) FROM pentacoin_grants "
        "WHERE CAST(username AS TEXT) = ?", (username,)
    ).fetchall()
    existing = {str(r[0]) for r in granted_rows if r and r[0]}
    if _AUTO_MILESTONE_KEYS.issubset(existing):
        return 0, []

    metrics = pentacoin_milestone_metrics(conn, username)
    checks = (
        ('wins_100', metrics.get('total_wins', 0) >= 100),
        ('wins_500', metrics.get('total_wins', 0) >= 500),
        ('pvp_wins_50', metrics.get('pvp_wins', 0) >= 50),
        ('pvp_wins_200', metrics.get('pvp_wins', 0) >= 200),
        ('elo_1800', metrics.get('best_elo', 0) >= 1800),
        ('elo_2100', metrics.get('best_elo', 0) >= 2100),
        ('seals_all_11', metrics.get('seals_count', 0) >= 11),
        ('study_all_2500', metrics.get('study_count', 0) >= 2500),
    )
    total_granted = 0
    newly_granted = []
    for key, reached in checks:
        if reached and key not in existing:
            amt = grant_pentacoins(conn, username, key)
            if amt > 0:
                total_granted += amt
                newly_granted.append(key)
    return total_granted, newly_granted


def pentacoin_milestones_payload(conn, username):
    """Retorna a lista de marcos de Pentacoin com progresso real da conta."""
    if not username:
        return []
    granted = {
        str(r[0]) for r in conn.execute(
            "SELECT CAST(grant_key AS TEXT) FROM pentacoin_grants "
            "WHERE CAST(username AS TEXT) = ?", (username,)
        ).fetchall() if r and r[0]
    }
    metrics = pentacoin_milestone_metrics(conn, username)
    items = []
    for key, metric, target, reward in PENTACOIN_MILESTONES:
        progress = min(target, _safe_metric_int(metrics.get(metric, 0)))
        items.append({
            'key': key,
            'metric': metric,
            'target': target,
            'reward': reward,
            'progress': progress,
            'completed': 1 if (key in granted or progress >= target) else 0,
            'granted': 1 if key in granted else 0,
        })
    return items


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


def has_adm_unlock(conn, username):
    """Beta 297: a conta resgatou o codigo ADM (unlock_all)?

    Detecta pela linha em promo_redemptions: as promos publicas
    escassas tem chaves de armazenamento conhecidas; qualquer
    outra linha e o unlock_all (hash atual, hash de codigo
    rotacionado ou linha legada em texto puro). Sem isso, quem
    resgatou o codigo ADM antes desta beta nunca recebia o
    catalogo premium nem os 100P — grant_admin_premium so rodava
    para is_admin='1' e o promo nao concede privilegio admin
    (nem deve). Conta comum e promo publico nao casam.
    """
    if not username:
        return False
    from core.constants import scarce_promo_storage_keys
    public_keys = set(scarce_promo_storage_keys())
    rows = conn.execute(
        "SELECT CAST(code AS TEXT) AS code FROM promo_redemptions "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()
    return any(str(row['code']) not in public_keys for row in rows)


def grant_adm_unlock_benefits(conn, username, inventory):
    """Beta 297: beneficios do unlock_all, idempotentes.

    Todo o catalogo PENTACOIN_ITEMS (itens futuros entram na
    proxima chamada, como grant_admin_premium) + 100 pentacoins
    uma unica vez via pentacoin_grants (grant_key propria, PK
    anti-duplicacao; relogin/redeploy nao duplica e saldo
    existente nunca reduz). Devolve (inventario, pentacoins
    concedidos agora)."""
    updated = grant_admin_premium(conn, username, inventory)
    granted = grant_pentacoins(conn, username, 'adm_unlock_100')
    return updated, granted


def convert_currency(conn, username, direction, pentacoin_amount):
    """Beta 303: conversão atômica e proporcional entre Camarcoin e Pentacoin.

    direction:
      - 'to_pentacoin': gasta 500 * N Camarcoins e credita N Pentacoins.
      - 'to_camarcoin': gasta N Pentacoins e credita 400 * N Camarcoins.
    Retorna (ok, coins_or_error, pentacoins).
    """
    if not username or username.startswith('Bot:') or username.startswith('Convidado_'):
        return False, 'Nao autenticado.', 0
    try:
        amount = int(pentacoin_amount)
    except (TypeError, ValueError):
        return False, 'Quantidade inválida.', 0
    if amount < 1 or amount > PENTACOIN_CONVERT_MAX_PER_TX:
        return False, 'Quantidade inválida.', 0

    if direction == 'to_pentacoin':
        cost = amount * CAMARCOIN_PER_PENTACOIN_BUY
        cur = conn.execute(
            "UPDATE users SET "
            "coins = COALESCE(CAST(coins AS INTEGER), 0) - ?, "
            "pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) + ? "
            "WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS INTEGER), 0) >= ?",
            (cost, amount, username, cost),
        )
        if cur.rowcount < 1:
            return False, 'Camarcoins insuficientes.', 0
    elif direction == 'to_camarcoin':
        gain = amount * CAMARCOIN_PER_PENTACOIN_SELL
        cur = conn.execute(
            "UPDATE users SET "
            "pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) - ?, "
            "coins = COALESCE(CAST(coins AS INTEGER), 0) + ? "
            "WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(pentacoins AS INTEGER), 0) >= ?",
            (amount, gain, username, amount),
        )
        if cur.rowcount < 1:
            return False, 'Pentacoins insuficientes.', 0
    else:
        return False, 'Ação inválida.', 0

    row = conn.execute(
        "SELECT COALESCE(CAST(coins AS INTEGER), 0), COALESCE(CAST(pentacoins AS INTEGER), 0) "
        "FROM users WHERE CAST(username AS TEXT) = ?",
        (username,),
    ).fetchone()
    if not row:
        return False, 'Conta não encontrada.', 0
    return True, _safe_metric_int(row[0]), _safe_metric_int(row[1])
