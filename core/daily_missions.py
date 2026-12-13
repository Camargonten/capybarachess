"""Missões do dia (Beta 294, pedido do Gabriel 18:54).

No máximo 5 por dia, poucas moedas, um conjunto diferente para
cada dia da semana (segunda a domingo). Só objetivos que o jogo
já sabe medir de verdade: eventos de partida do
update_missions_progress e problemas novos de Estudos/gambitos
do sync (delta de ids novos, nunca o total acumulado).

O servidor é a autoridade: o dia é calculado no servidor
(America/Sao_Paulo), o progresso só entra pelos eventos reais e
o resgate é uma vez por dia por missão, com guarda no UPDATE.
Relógio do cliente não gera moeda.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

# (chave, evento medido, meta, recompensa) — 5 por dia da semana
# (0 = segunda ... 6 = domingo, como date.weekday()).
DAILY_MISSION_SETS = {
    0: [('seg_jogar', 'games', 2, 6), ('seg_vencer', 'wins', 1, 8),
        ('seg_roque', 'castling_games', 1, 5),
        ('seg_estudos', 'study_solved', 3, 6),
        ('seg_xeques', 'check_games', 1, 8)],
    1: [('ter_brancas', 'wins_white', 1, 8),
        ('ter_blitz', 'games_blitz', 2, 6),
        ('ter_mate', 'checkmate_wins', 1, 10),
        ('ter_gambitos', 'gambit_solved', 3, 6),
        ('ter_promocao', 'promotion_games', 1, 8)],
    2: [('qua_pretas', 'wins_black', 1, 8), ('qua_jogar', 'games', 3, 8),
        ('qua_capturas', 'capture_rich_games', 1, 8),
        ('qua_estudos', 'study_solved', 5, 8),
        ('qua_rapida', 'quick_wins', 1, 10)],
    3: [('qui_vencer', 'wins', 2, 10),
        ('qui_rapidas', 'games_rapid', 2, 6),
        ('qui_xeques', 'check_games', 1, 8),
        ('qui_gambitos', 'gambit_solved', 5, 8),
        ('qui_roque', 'castling_games', 1, 5)],
    4: [('sex_mate', 'checkmate_wins', 1, 10),
        ('sex_blitz', 'wins_blitz', 1, 8),
        ('sex_estudos', 'study_solved', 3, 6),
        ('sex_promocao', 'promotion_games', 1, 8),
        ('sex_jogar', 'games', 2, 6)],
    5: [('sab_jogar', 'games', 3, 8), ('sab_vencer', 'wins', 2, 10),
        ('sab_gambitos', 'gambit_solved', 5, 8),
        ('sab_estudos', 'study_solved', 5, 8),
        ('sab_capturas', 'capture_rich_games', 1, 8)],
    6: [('dom_vencer', 'wins', 1, 8), ('dom_empate', 'draws', 1, 8),
        ('dom_mate', 'checkmate_wins', 1, 10),
        ('dom_estudos', 'study_solved', 3, 6),
        ('dom_rapida', 'quick_wins', 1, 10)],
}


def server_today():
    """Data do servidor no fuso do Gabriel (reset à meia-noite)."""
    return datetime.now(ZoneInfo('America/Sao_Paulo')).date()


def daily_definitions(day=None):
    day = day or server_today()
    return DAILY_MISSION_SETS[day.weekday()]


def _ensure_rows(conn, username, day):
    for key, _event, _target, _reward in daily_definitions(day):
        conn.execute(
            "INSERT INTO daily_missions (username, day, mission_key) "
            "SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM "
            "daily_missions WHERE CAST(username AS TEXT) = ? "
            "AND CAST(day AS TEXT) = ? "
            "AND CAST(mission_key AS TEXT) = ?)",
            (username, day.isoformat(), key,
             username, day.isoformat(), key))


def add_daily_progress(conn, username, events):
    """Soma eventos reais nas missões de hoje (dentro da transação
    de quem chamou: fim de partida ou sync de Estudos)."""
    if not username or not events:
        return
    day = server_today()
    todays = [(key, target) for key, event, target, _r
              in daily_definitions(day) if events.get(event)]
    if not todays:
        return
    _ensure_rows(conn, username, day)
    for key, target in todays:
        amount = int(events[daily_event_of(key, day)])
        conn.execute(
            "UPDATE daily_missions SET progress = CASE WHEN "
            "COALESCE(CAST(progress AS INTEGER), 0) + ? >= ? THEN ? "
            "ELSE COALESCE(CAST(progress AS INTEGER), 0) + ? END "
            "WHERE CAST(username AS TEXT) = ? AND CAST(day AS TEXT) = ? "
            "AND CAST(mission_key AS TEXT) = ?",
            (amount, target, target, amount, username, day.isoformat(), key))


def daily_event_of(key, day=None):
    for k, event, _t, _r in daily_definitions(day):
        if k == key:
            return event
    return ''


def daily_payload(conn, username):
    """Missões de hoje com progresso/resgate (somente leitura:
    GET não toma trava de escrita; linha ausente = progresso 0,
    as linhas nascem no primeiro evento/resgate)."""
    day = server_today()
    rows = {r['mission_key']: r for r in conn.execute(
        "SELECT mission_key, progress, claimed FROM daily_missions "
        "WHERE CAST(username AS TEXT) = ? AND CAST(day AS TEXT) = ?",
        (username, day.isoformat())).fetchall()}
    missions = []
    for key, event, target, reward in daily_definitions(day):
        row = rows.get(key)
        progress = 0
        claimed = 0
        if row is not None:
            try:
                progress = int(row['progress'] or 0)
            except (TypeError, ValueError):
                progress = 0
            try:
                claimed = 1 if int(row['claimed'] or 0) >= 1 else 0
            except (TypeError, ValueError):
                claimed = 0
        missions.append({
            'key': key, 'event': event, 'target': target,
            'reward': reward, 'progress': min(progress, target),
            'completed': 1 if progress >= target else 0,
            'claimed': claimed,
        })
    return {'day': day.isoformat(), 'missions': missions}
