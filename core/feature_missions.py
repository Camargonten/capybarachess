"""Missões/diplomas das funções novas (Beta 352).

Progresso calculado das tabelas reais (torneios bots/online,
problema do dia, corrida, finais, séries): quem já fez antes da
missão existir não perde o progresso, e nenhum evento precisa ser
contado duas vezes — a sincronização só sobe o progresso até a
métrica real, com guarda otimista igual ao sync de Estudos.
Nada aqui premia abandonar: só torneio encerrado de verdade,
título, problema resolvido e cenário cumprido contam.
"""
from core.constants import MISSION_DEFINITIONS

FEATURE_EVENTS = frozenset({
    'bot_tournament_finished', 'bot_tournament_title',
    'bot_tournament_legs_finished', 'online_tournament_finished',
    'online_tournament_title', 'online_tournament_rated_finished',
    'online_tournament_legs_finished', 'online_tournament_hosted',
    'daily_puzzle_solved', 'race_record', 'finals_done',
    'series_won',
})


def _count(conn, sql, params):
    row = conn.execute(sql, params).fetchone()
    if not row:
        return 0
    try:
        return int(row[0] or 0)
    except (TypeError, ValueError, IndexError):
        return 0


def feature_metrics(conn, username):
    """Métricas reais das funções novas (contagens com teto na
    maior meta, para o poll do badge não varrer histórico)."""
    u = (username,)
    metrics = {}
    metrics['bot_tournament_finished'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM bot_tournaments "
        "WHERE CAST(owner AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'encerrado' LIMIT 10) AS capped", u)
    metrics['bot_tournament_title'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM bot_tournaments t "
        "JOIN bot_tournament_players p ON p.tournament_id = t.id "
        "WHERE CAST(t.owner AS TEXT) = ? "
        "AND CAST(t.status AS TEXT) = 'encerrado' "
        "AND CAST(p.kind AS TEXT) = 'player' AND p.placement = 1 LIMIT 5) AS capped", u)
    metrics['bot_tournament_legs_finished'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM bot_tournaments "
        "WHERE CAST(owner AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'encerrado' "
        "AND COALESCE(CAST(legs AS INTEGER), 1) = 2 LIMIT 3) AS capped", u)
    metrics['online_tournament_finished'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM online_tournament_players p "
        "JOIN online_tournaments t ON t.id = p.tournament_id "
        "WHERE CAST(p.username AS TEXT) = ? "
        "AND CAST(p.status AS TEXT) = 'ativo' "
        "AND CAST(t.status AS TEXT) = 'encerrado' LIMIT 10) AS capped", u)
    metrics['online_tournament_title'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM online_tournaments "
        "WHERE CAST(champion_username AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'encerrado' LIMIT 5) AS capped", u)
    metrics['online_tournament_rated_finished'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM online_tournament_players p "
        "JOIN online_tournaments t ON t.id = p.tournament_id "
        "WHERE CAST(p.username AS TEXT) = ? "
        "AND CAST(p.status AS TEXT) = 'ativo' "
        "AND CAST(t.status AS TEXT) = 'encerrado' "
        "AND COALESCE(CAST(t.rated AS INTEGER), 0) = 1 "
        "LIMIT 3) AS capped", u)
    metrics['online_tournament_legs_finished'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM online_tournament_players p "
        "JOIN online_tournaments t ON t.id = p.tournament_id "
        "WHERE CAST(p.username AS TEXT) = ? "
        "AND CAST(p.status AS TEXT) = 'ativo' "
        "AND CAST(t.status AS TEXT) = 'encerrado' "
        "AND COALESCE(CAST(t.legs AS INTEGER), 1) = 2 "
        "LIMIT 3) AS capped", u)
    # Criar só conta quando o torneio realmente começou (sala vazia
    # cancelada não vira farm de missão).
    metrics['online_tournament_hosted'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM online_tournaments "
        "WHERE CAST(owner AS TEXT) = ? "
        "AND CAST(status AS TEXT) IN ('ativo', 'encerrado') "
        "LIMIT 3) AS capped", u)
    metrics['daily_puzzle_solved'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM immersao_diario "
        "WHERE CAST(username AS TEXT) = ? LIMIT 30) AS capped", u)
    metrics['race_record'] = _count(conn,
        "SELECT COALESCE(CAST(valor AS INTEGER), 0) "
        "FROM immersao_recordes WHERE CAST(username AS TEXT) = ? "
        "AND CAST(chave AS TEXT) = 'corrida'", u)
    metrics['finals_done'] = _count(conn,
        "SELECT COUNT(*) FROM immersao_recordes "
        "WHERE CAST(username AS TEXT) = ? "
        "AND CAST(chave AS TEXT) LIKE 'final:%' "
        "AND COALESCE(CAST(valor AS INTEGER), 0) >= 1", u)
    metrics['series_won'] = _count(conn,
        "SELECT COUNT(*) FROM (SELECT 1 FROM immersao_serie "
        "WHERE CAST(vencedor AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'finished' LIMIT 5) AS capped", u)
    return metrics


def sync_feature_missions(conn, username):
    """Sobe o progresso das missões novas até a métrica real.

    Retorna ids recém-completados. Só escreve o que mudou, com
    guarda pelos valores lidos (duas sincronizações simultâneas
    não duplicam award). Quem chama garante a trava do usuário
    ou a transação do evento.
    """
    if not username:
        return []
    metrics = feature_metrics(conn, username)
    definitions = [m for m in MISSION_DEFINITIONS
                   if m.event_key in FEATURE_EVENTS]
    if not definitions:
        return []
    # Semeia as linhas que faltam (missão nova em conta antiga).
    values_sql = ', '.join('(?, ?)' for _m in definitions)
    params = []
    for mission in definitions:
        params.extend((username, mission.id))
    conn.execute(
        f"WITH v(username, mission_id) AS (VALUES {values_sql}) "
        "INSERT INTO missions (username, mission_id) "
        "SELECT v.username, v.mission_id FROM v WHERE NOT EXISTS "
        "(SELECT 1 FROM missions "
        "WHERE CAST(missions.username AS TEXT) = CAST(v.username AS TEXT) "
        "AND CAST(missions.mission_id AS TEXT) = "
        "CAST(v.mission_id AS TEXT))",
        tuple(params))
    rows = {}
    for row in conn.execute(
            "SELECT mission_id, progress, completed FROM missions "
            "WHERE CAST(username AS TEXT) = ?", (username,)):
        try:
            rows[int(row[0])] = row
        except (TypeError, ValueError):
            continue
    newly = []
    for mission in definitions:
        row = rows.get(mission.id)
        if row is None:
            continue
        try:
            old_progress = int(row[1] or 0)
        except (TypeError, ValueError):
            old_progress = 0
        try:
            old_completed = int(row[2] or 0)
        except (TypeError, ValueError):
            old_completed = 0
        progress = min(mission.target,
                       max(old_progress, metrics[mission.event_key]))
        completed = 1 if (old_completed or progress >= mission.target) \
            else 0
        if progress == old_progress and completed == old_completed:
            continue
        updated = conn.execute(
            "UPDATE missions SET progress = ?, completed = ? "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT) "
            "AND COALESCE(CAST(progress AS INTEGER), 0) = ? "
            "AND COALESCE(CAST(completed AS INTEGER), 0) = ?",
            (progress, completed, username, mission.id,
             old_progress, old_completed))
        if updated.rowcount == 1 and completed and not old_completed:
            newly.append(mission.id)
            conn.execute(
                "INSERT INTO mission_awards (username, mission_id, "
                "game_id) VALUES (?, ?, NULL)", (username, mission.id))
    return newly
