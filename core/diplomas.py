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
    ('abc_full', 'abc', 21, 'epico', 300),  # Ciclo 2: 21 capitulos reais
    ('kids_start', 'kids', 1, 'comum', 40),
    ('kids_full', 'kids', 8, 'epico', 300),  # Ciclo 2: 8 fases (memoria e extra)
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
    ('seals_all', 'seals', 11, 'lendario', 800),  # Beta 346: MD/RF fora, 11 selos
    ('rating_1500', 'rating', 1500, 'epico', 350),
    ('bermuda_1500', 'classic_rating', 1500, 'epico', 350),
    ('daily_20', 'daily_claimed', 20, 'raro', 180),
    # Beta 352: torneios e Meu xadrez (metricas em feature_missions)
    ('bot_tourney_1', 'bot_tournament_finished', 1, 'comum', 50),
    ('bot_tourney_title', 'bot_tournament_title', 1, 'raro', 150),
    ('bot_tourney_10', 'bot_tournament_finished', 10, 'epico', 300),
    ('online_tourney_1', 'online_tournament_finished', 1, 'raro', 120),
    ('online_tourney_title', 'online_tournament_title', 1, 'epico', 350),
    ('daily_puzzle_7', 'daily_puzzle_solved', 7, 'raro', 120),
    ('daily_puzzle_30', 'daily_puzzle_solved', 30, 'epico', 300),
    ('race_10', 'race_record', 10, 'raro', 150),
    ('finals_all', 'finals_done', 7, 'epico', 300),
    ('series_3', 'series_won', 3, 'raro', 150),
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


def diploma_metrics(conn, username, known_rating=None):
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
    10 -> 5 consultas por chamada, métricas idênticas.
    Ciclo 4: 6 -> 3 consultas sem mudar metrica nenhuma — abc/kids
    viram subqueries escalares na leitura de temas (COUNT DISTINCT
    global exato, inclusive mesmo puzzle sob dois temas) e
    rating/classic_rating viram subqueries escalares no agregado
    de games (gemea em users: LIMIT 1, o fetchone de sempre).
    known_rating: quem ja leu o rating nesta requisicao (badge de
    missoes) passa o valor e a subquery de rating nem roda.
    Ciclo 15 (latencia): games/wins/checkmates/analyses/
    club_messages contam com teto na maior meta do diploma
    (200/50/25/50/20) — o payload so mostra min(progresso, meta)
    e completed = progresso >= meta, entao min(contagem, meta)
    e exatamente o que ele exibe, sem varrer a historia inteira
    no poll do badge (12 s). Nenhum chamador usa a metrica crua
    acima da meta (todos passam por diplomas_payload).
    Ciclo 16 (latencia): a leitura de estudos materializa os
    distintos (theme, puzzle_id) uma vez e deriva tema/kids_rows/
    abc/kids dela — antes study_solved era lido 3x na mesma
    consulta (GROUP BY + 2 subqueries escalares). Medido com
    5.000 linhas do usuario: SQLite ~10,9 -> ~9,8 ms e PG
    isolado (auditoria) 10,85 -> 8,62 ms, resultado identico
    em fixture suja. MATERIALIZED: SQLite >= 3.35, PG >= 12
    (mesmo precedente de blueprints/social.py)."""
    u = (username,)
    metrics = {}
    stars = 0
    theme_counts = {t: 0 for t in _STUDY_THEMES}
    gambit_counts = {}
    # Beta 332: agregacao direta no SQL (em vez de puxar 3000+ linhas para Python).
    # Ciclo 4: abc/kids como subqueries escalares NESTA leitura
    # (antes era uma 2a leitura de study_solved); ciclo 16: as
    # subqueries leem a CTE de distintos, nao a tabela de novo.
    # O COUNT DISTINCT global segue exato — somar distinct por
    # tema contaria 2x o mesmo puzzle gravado sob dois temas
    # (linha legada). Sem nenhuma linha de estudo nao ha grupo e
    # abc/kids ficam 0, como no COUNT da leitura antiga.
    metrics['abc'] = 0
    metrics['kids'] = 0
    for row in conn.execute(
            # Ciclo 16: distintos (theme, puzzle) materializados
            # 1x, com a contagem de linhas de cada um — kids_rows
            # segue somando por LINHA (n_rows, gemea inclusa) e
            # abc/kids seguem distintos globais sobre a CTE.
            "WITH d AS MATERIALIZED ("
            "SELECT COALESCE(CAST(theme AS TEXT), '') AS theme, "
            "CAST(puzzle_id AS TEXT) AS pid, COUNT(*) AS n_rows "
            "FROM study_solved "
            "WHERE CAST(username AS TEXT) = ? "
            "AND puzzle_id IS NOT NULL "
            "GROUP BY 1, 2) "
            "SELECT theme, COUNT(*) AS cnt, "
            # Ciclo 3 (caça nova 2): Jogo da Memoria e extra, nao
            # fase: fora das estrelas (kids:memory tema kids:3 = +3).
            "SUM(CASE WHEN LOWER(pid) LIKE 'kids:%' "
            "AND LOWER(pid) != 'kids:memory' "
            "THEN n_rows ELSE 0 END) AS kids_rows, "
            "(SELECT COUNT(DISTINCT CASE WHEN "
            "LOWER(pid) LIKE 'abc:%' THEN pid END) FROM d) AS abc_n, "
            "(SELECT COUNT(DISTINCT CASE WHEN "
            "LOWER(pid) LIKE 'kids:%' "
            "AND LOWER(pid) != 'kids:memory' "
            "THEN pid END) FROM d) AS kids_n "
            "FROM d GROUP BY theme",
            (username,)):
        theme = row[0] or ''
        cnt = _as_count(row[1])
        kids_rows = _as_count(row[2])
        metrics['abc'] = _as_count(row[3])
        metrics['kids'] = _as_count(row[4])
        if theme.startswith('kids:') and kids_rows > 0:
            try:
                stars += max(0, min(3, int(theme[5:]))) * kids_rows
            except ValueError:
                pass
        if theme in theme_counts:
            theme_counts[theme] = cnt
        elif theme.startswith('gambit_'):
            gambit_counts[theme] = cnt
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
    # Ciclo 4: rating/classic_rating como subqueries escalares
    # neste agregado (antes 2 _count separados no fim). A de
    # rating tem LIMIT 1: gemea em users devolve a mesma 1a linha
    # que o fetchone antigo pegava. Com known_rating, o valor ja
    # lido pelo chamador entra como parametro e users nao e relido.
    if known_rating is None:
        _rating_sql = ("(SELECT rating FROM users "
                       "WHERE CAST(username AS TEXT) = ? LIMIT 1)")
        _rating_params = (username,)
    else:
        _rating_sql = "CAST(? AS INTEGER)"
        _rating_params = (known_rating,)
    # Ciclo 15: cada contagem para na meta (LIMIT dentro da
    # subquery, COUNT por fora = min(exata, meta)). Os predicados
    # sao os do agregado antigo: wins/mates ja exigiam winner
    # 'white'/'black' pela condicao de vitoria, entao o filtro
    # winner IN (...) do total nao muda os dois. Alias na
    # subquery de FROM: o PostgreSQL exige, o SQLite aceita.
    _played = ("(CAST(white_user AS TEXT) = ? "
               "OR CAST(black_user AS TEXT) = ?) "
               "AND CAST(winner AS TEXT) IN ('white','black','draw')")
    _grow = conn.execute(
        "SELECT "
        "(SELECT COUNT(*) FROM (SELECT 1 FROM games "
        f"WHERE {_played} LIMIT 200) AS capped_games) AS games, "
        "(SELECT COUNT(*) FROM (SELECT 1 FROM games "
        f"WHERE {_win} LIMIT 50) AS capped_wins) AS wins, "
        "(SELECT COUNT(*) FROM (SELECT 1 FROM games "
        "WHERE LOWER(CAST(termination_reason AS TEXT)) LIKE '%mate%' "  # Ciclo 9 P3: LIKE do PG e case-sensitive; LOWER iguala ao SQLite ('CHECKMATE' conta nos dois)
        f"AND ({_win}) LIMIT 25) AS capped_mates) AS mates, "
        f"{_rating_sql} AS rating_v, "
        "(SELECT MAX(CAST(rating AS INTEGER)) FROM classic_profiles "
        "WHERE CAST(username AS TEXT) = ?) AS classic_v",
        (username, username) + (username,) * 2 + (username,) * 2
        + _rating_params + (username,)).fetchone()
    metrics['games'] = _as_count(_grow[0]) if _grow else 0
    metrics['wins'] = _as_count(_grow[1]) if _grow else 0
    metrics['checkmates'] = _as_count(_grow[2]) if _grow else 0
    metrics['rating'] = _as_count(_grow[3]) if _grow else 0
    metrics['classic_rating'] = _as_count(_grow[4]) if _grow else 0
    # Beta 303 (latencia): as 6 contagens restantes por tabela
    # (amizades, clube, mensagens de clube, analises, selos e
    # diarias) viraram 1 UNION ALL com rotulo por ramo — mesma
    # semantica de cada _count antigo, 1 ida ao banco em vez de 6.
    # UNION ALL: nenhum ramo le users, entao gemea legada nao
    # quebra (rating/classic foram p/ o agregado de games acima).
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
            # Ciclo 15: club_voice (meta 20) e analyst (meta 50)
            # com teto, mesmo molde das partidas acima.
            "SELECT 'club_messages', COUNT(*) FROM ("
            "SELECT 1 FROM club_messages "
            "WHERE CAST(sender AS TEXT) = ? LIMIT 20) AS capped_cm "
            "UNION ALL "
            "SELECT 'analyses', COUNT(*) FROM ("
            "SELECT 1 FROM game_analysis a "
            "JOIN games g ON g.id = a.game_id "
            "WHERE CAST(g.white_user AS TEXT) = ? "
            "OR CAST(g.black_user AS TEXT) = ? LIMIT 50) AS capped_an "
            "UNION ALL "
            # Beta 346 (juiz): whitelist dos 11 — MD/RF e selo
            # estranho (ex. XX) nao contam no diploma.
            "SELECT 'seals', COUNT(DISTINCT CAST(seal AS TEXT)) "
            "FROM achievements WHERE CAST(username AS TEXT) = ? "
            "AND CAST(seal AS TEXT) IN "
            "('C','FM','G','GM','I','IM','M','NM','P','SP','ST') "
            "UNION ALL "
            "SELECT 'daily_claimed', COUNT(*) FROM daily_missions "
            "WHERE CAST(username AS TEXT) = ? "
            "AND COALESCE(CAST(claimed AS INTEGER), 0) >= 1",
            (username, username, username, username,
             username, username, username, username)):
        if _row[0] in metrics:
            metrics[_row[0]] = _as_count(_row[1])
    # Beta 352: metricas das funcoes novas (torneios/Meu xadrez),
    # contadas das tabelas reais com teto nas metas.
    from core.feature_missions import feature_metrics
    metrics.update(feature_metrics(conn, username))
    return metrics


def diplomas_payload(conn, username, known_rating=None,
                     claimed_keys=None):
    # Ciclo 4: known_rating/claimed_keys opcionais p/ quem ja leu
    # os dois nesta requisicao (badge de missoes funde rating +
    # claims no UNION dele) nao reler nada. Sem eles, o de sempre.
    metrics = diploma_metrics(conn, username, known_rating=known_rating)
    claimed = (set(claimed_keys) if claimed_keys is not None else
               {r[0] for r in conn.execute(
                   "SELECT CAST(diploma_key AS TEXT) FROM diploma_claims "
                   "WHERE CAST(username AS TEXT) = ?",
                   (username,)).fetchall()})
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
