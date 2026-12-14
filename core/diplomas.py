"""Diplomas (Beta 294, pedido do Gabriel 19:01).

30 diplomas de formação/marcos — diferentes das missões (não são
tarefa repetitiva): ABC, Kids, temas de estudo, gambitos,
análise, clube, amizades, selos, rating. Só condições que o jogo
mede de verdade no banco; progresso calculado no servidor,
resgate uma vez, recompensa proporcional à economia reajustada
(comum 40-60, raro 120-180, épico 300-400, lendário 800-1000).
"""

# (chave, métrica, meta, raridade, recompensa)
DIPLOMAS = [
    ('abc_start', 'abc', 1, 'comum', 40),
    ('abc_half', 'abc', 10, 'raro', 120),
    ('abc_full', 'abc', 20, 'epico', 300),
    ('kids_start', 'kids', 1, 'comum', 40),
    ('kids_full', 'kids', 9, 'epico', 300),
    ('kids_stars', 'kids_stars', 20, 'raro', 150),
    ('study_50', 'study', 50, 'comum', 60),
    ('study_250', 'study', 250, 'raro', 150),
    ('study_1000', 'study', 1000, 'epico', 400),
    ('study_all', 'study', 2500, 'lendario', 1000),
    ('mate_100', 'study_mate', 100, 'raro', 180),
    ('themes_each', 'study_each', 10, 'raro', 180),
    ('gambit_50', 'gambit', 50, 'raro', 120),
    ('gambit_250', 'gambit', 250, 'epico', 350),
    ('gambit_each', 'gambit_each', 10, 'epico', 300),
    ('games_50', 'games', 50, 'comum', 60),
    ('games_200', 'games', 200, 'raro', 180),
    ('wins_50', 'wins', 50, 'raro', 180),
    ('mates_25', 'checkmates', 25, 'epico', 300),
    ('friends_5', 'friends', 5, 'comum', 50),
    ('friends_20', 'friends', 20, 'raro', 150),
    ('club_member', 'club', 1, 'comum', 50),
    ('club_voice', 'club_messages', 20, 'raro', 120),
    ('analyst_10', 'analyses', 10, 'raro', 120),
    ('analyst_50', 'analyses', 50, 'epico', 300),
    ('seals_6', 'seals', 6, 'epico', 300),
    ('seals_all', 'seals', 13, 'lendario', 800),
    ('rating_1500', 'rating', 1500, 'epico', 350),
    ('bermuda_1500', 'classic_rating', 1500, 'epico', 350),
    ('daily_20', 'daily_claimed', 20, 'raro', 180),
]

_STUDY_THEMES = ('attack', 'defense', 'mate1', 'mate2', 'mate3',
                 'pawn', 'knight', 'bishop', 'queen', 'king')


def _as_count(value):
    """Beta 302: inteiro de contagem vinda de agregado (NULL vira 0;
    texto podre tambem — mesma postura de _count)."""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _count(conn, sql, params):
    row = conn.execute(sql, params).fetchone()
    if not row:
        return 0
    try:
        return int(row[0] or 0)
    except (TypeError, ValueError, IndexError):
        return 0


def diploma_metrics(conn, username):
    """Métricas reais da conta (uma passada, consultas agregadas).

    Beta 302 (latência): study_solved era lido 4x (abc, kids,
    kids_stars e o GROUP BY de temas) e games 3x (jogos, vitórias,
    mates) — 15 consultas por chamada, e esta função roda em
    GET /achievements, claim de diploma e salvar vitrine. Agora:
    1 leitura de study_solved (DISTINCT por puzzle via conjunto em
    Python — gêmea TEXT+BLOB não conta duas vezes, como no
    COUNT(DISTINCT) SQL; puzzle NULL fora, como no COUNT) e 1
    agregado de games com SUM(CASE). Estrelas seguem somadas por
    LINHA (duplicata inclusa), como antes. Total: 15 -> 10.
    O prefixo abc:/kids: usa lower() espelhando o LIKE do SQLite
    (case-insensitive) das consultas antigas.
    Beta 303: as 6 contagens por tabela do fim viraram 1 UNION ALL
    (amizades/clube/mensagens/análises/selos/diárias) — total
    10 -> 5 consultas por chamada, métricas idênticas."""
    u = (username,)
    metrics = {}
    stars = 0
    theme_counts = {t: 0 for t in _STUDY_THEMES}
    gambit_counts = {}
    # Beta 332: agregacao direta no SQL (em vez de puxar 3000+ linhas para Python).
    for row in conn.execute(
            "SELECT COALESCE(CAST(theme AS TEXT), '') AS theme, "
            "COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS cnt, "
            "SUM(CASE WHEN LOWER(CAST(puzzle_id AS TEXT)) LIKE 'kids:%' THEN 1 ELSE 0 END) AS kids_rows "
            "FROM study_solved "
            "WHERE CAST(username AS TEXT) = ? AND puzzle_id IS NOT NULL "
            "GROUP BY COALESCE(CAST(theme AS TEXT), '')", u):
        theme = row[0] or ''
        cnt = _as_count(row[1])
        kids_rows = _as_count(row[2])
        if theme.startswith('kids:') and kids_rows > 0:
            try:
                stars += max(0, min(3, int(theme[5:]))) * kids_rows
            except ValueError:
                pass
        if theme in theme_counts:
            theme_counts[theme] = cnt
        elif theme.startswith('gambit_'):
            gambit_counts[theme] = cnt
    _ak_row = conn.execute(
        "SELECT "
        "COUNT(DISTINCT CASE WHEN LOWER(CAST(puzzle_id AS TEXT)) LIKE 'abc:%' THEN CAST(puzzle_id AS TEXT) END), "
        "COUNT(DISTINCT CASE WHEN LOWER(CAST(puzzle_id AS TEXT)) LIKE 'kids:%' THEN CAST(puzzle_id AS TEXT) END) "
        "FROM study_solved "
        "WHERE CAST(username AS TEXT) = ? AND puzzle_id IS NOT NULL "
        "AND (LOWER(CAST(puzzle_id AS TEXT)) LIKE 'abc:%' OR LOWER(CAST(puzzle_id AS TEXT)) LIKE 'kids:%')",
        u).fetchone()
    metrics['abc'] = _as_count(_ak_row[0]) if _ak_row else 0
    metrics['kids'] = _as_count(_ak_row[1]) if _ak_row else 0
    metrics['kids_stars'] = stars
    metrics['study'] = sum(theme_counts.values())
    metrics['study_mate'] = (theme_counts['mate1'] + theme_counts['mate2']
                             + theme_counts['mate3'])
    metrics['study_each'] = min(theme_counts.values()) if theme_counts else 0
    metrics['gambit'] = sum(gambit_counts.values())
    metrics['gambit_each'] = (min(gambit_counts.values())
                              if len(gambit_counts) >= 10 else 0)
    # Beta 302: jogos/vitorias/mates num agregado so. O filtro
    # winner IN (...) da contagem de jogos nao muda wins/mates:
    # as duas condicoes ja exigem winner = 'white'/'black'.
    _win = ("(CAST(white_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'white') "
            "OR (CAST(black_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'black')")
    _grow = conn.execute(
        "SELECT COUNT(*) AS games, "
        f"SUM(CASE WHEN {_win} THEN 1 ELSE 0 END) AS wins, "
        "SUM(CASE WHEN CAST(termination_reason AS TEXT) LIKE '%mate%' "
        f"AND ({_win}) THEN 1 ELSE 0 END) AS mates "
        "FROM games WHERE (CAST(white_user AS TEXT) = ? "
        "OR CAST(black_user AS TEXT) = ?) "
        "AND CAST(winner AS TEXT) IN ('white','black','draw')",
        (username,) * 6).fetchone()
    metrics['games'] = _as_count(_grow[0]) if _grow else 0
    metrics['wins'] = _as_count(_grow[1]) if _grow else 0
    metrics['checkmates'] = _as_count(_grow[2]) if _grow else 0
    # Beta 303 (latencia): as 6 contagens restantes por tabela
    # (amizades, clube, mensagens de clube, analises, selos e
    # diarias) viraram 1 UNION ALL com rotulo por ramo — mesma
    # semantica de cada _count antigo, 1 ida ao banco em vez de 6.
    # UNION ALL (nao subconsulta escalar) nao tem o risco da Beta
    # 302: nenhum ramo le users, entao gemea legada nao quebra.
    # rating/classic_rating seguem separados de proposito (gemea
    # em users devolveria 2 linhas p/ o ramo e o fetchone tolera).
    for _key in ('friends', 'club', 'club_messages', 'analyses',
                 'seals', 'daily_claimed'):
        metrics[_key] = 0
    for _row in conn.execute(
            "SELECT 'friends' AS k, COUNT(*) AS n FROM friend_requests "
            "WHERE CAST(status AS TEXT) = 'accepted' "
            "AND (CAST(sender AS TEXT) = ? OR CAST(recipient AS TEXT) = ?) "
            "UNION ALL "
            "SELECT 'club', COUNT(*) FROM club_members "
            "WHERE CAST(username AS TEXT) = ? "
            "UNION ALL "
            "SELECT 'club_messages', COUNT(*) FROM club_messages "
            "WHERE CAST(sender AS TEXT) = ? "
            "UNION ALL "
            "SELECT 'analyses', COUNT(*) FROM game_analysis a "
            "JOIN games g ON g.id = a.game_id "
            "WHERE CAST(g.white_user AS TEXT) = ? "
            "OR CAST(g.black_user AS TEXT) = ? "
            "UNION ALL "
            "SELECT 'seals', COUNT(DISTINCT CAST(seal AS TEXT)) "
            "FROM achievements WHERE CAST(username AS TEXT) = ? "
            "UNION ALL "
            "SELECT 'daily_claimed', COUNT(*) FROM daily_missions "
            "WHERE CAST(username AS TEXT) = ? "
            "AND COALESCE(CAST(claimed AS INTEGER), 0) >= 1",
            (username, username, username, username,
             username, username, username, username)):
        if _row[0] in metrics:
            metrics[_row[0]] = _as_count(_row[1])
    metrics['rating'] = _count(conn,
        "SELECT rating FROM users WHERE CAST(username AS TEXT) = ?", u)
    metrics['classic_rating'] = _count(conn,
        "SELECT MAX(CAST(rating AS INTEGER)) FROM classic_profiles "
        "WHERE CAST(username AS TEXT) = ?", u)
    return metrics


def diplomas_payload(conn, username):
    metrics = diploma_metrics(conn, username)
    claimed = {r[0] for r in conn.execute(
        "SELECT CAST(diploma_key AS TEXT) FROM diploma_claims "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()}
    result = []
    for key, metric, target, rarity, reward in DIPLOMAS:
        progress = int(metrics.get(metric, 0))
        result.append({
            'key': key, 'metric': metric, 'target': target,
            'rarity': rarity, 'reward': reward,
            'progress': min(progress, target),
            'completed': 1 if progress >= target else 0,
            'claimed': 1 if key in claimed else 0,
        })
    return result
