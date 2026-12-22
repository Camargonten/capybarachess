"""Torneio online entre pessoas (Beta 352): lógica + banco.

Desenho (decisão dos agentes, explicado na tela):
- Mora em Meu xadrez > Desafios, ao lado do torneio contra bots.
- Criador escolhe formato, vagas, ritmo, ida/volta, se vale rating
  e como é o sorteio (por rating, aleatório ou ordem decidida por
  ele na sala de espera). Tudo visível antes de entrar.
- Convite por link com token de alta entropia; no banco fica só o
  hash. O link aparece na criação e pode ser trocado (o antigo
  morre). Quem abre vê a sala e entra se houver vaga e regra.
- Sala de espera: começa cheio ou, se o criador confirmar, com o
  maior tamanho válido que couber em quem já entrou (nunca bye
  escondido). Criador cancela/remove antes de começar; quem entrou
  pode sair antes de começar.
- Partida da rodada: os dois apertam "Estou pronto" (vale 15 min);
  com os dois prontos a partida PvP nasce na hora, com o rating
  ligado/desligado conforme a escolha da criação (a liquidação é a
  de sempre, com antifarm do par). Prazo de 48h por confronto
  aberto: quem ficou pronto vence por WO de quem não apareceu;
  nenhum dos dois: WO duplo (liga/grupos 0-0; mata-mata os dois
  caem e o próximo adversário avança). WO nunca mexe em rating.
- Ida/volta no mata-mata: agregado das duas pernas (cores
  invertidas); empate no agregado vai ao Armagedom (empate
  classifica as pretas). Grupos/liga com ida/volta: turno e
  returno espelhados. Jogo único empatado: desempate de cores
  invertidas e depois Armagedom.
- Sem prêmio em moedas (anti-farm): o campeão fica no histórico
  com o chaveamento consultável para sempre.
- Abandonar depois de começar: perde os confrontos restantes por
  WO (a partida em andamento desiste pela rota de sempre).
"""
import hashlib
import math
import secrets
import time

from core.bot_tournament import (
    KNOCKOUT_STAGES, berger_rounds, bracket_seed_order,
    exact_tie_at_boundary, knockout_stage, standings_order,
)
from core.daily_missions import add_daily_progress
from core.constants import NAME_EFFECT_ITEMS  # Beta 358
from core.sanitize import as_text as _as_text, safe_int as _safe_int

ONLINE_FORMATS = {
    'knockout': (4, 8, 16),
    'groups': (8, 16),
    'league': (4, 6, 8),
}
DRAW_MODES = ('rating', 'aleatorio', 'decisao')
ACTIVE_STATUSES = ('aguardando', 'ativo')
READY_WINDOW_SECONDS = 15 * 60
ROUND_DEADLINE_SECONDS = 48 * 3600
WAITING_EXPIRY_SECONDS = 7 * 24 * 3600
ACTIVE_EXPIRY_SECONDS = 30 * 24 * 3600
MAX_ABORTS_PER_FIXTURE = 3
FINISHED_GAME_STATUSES = frozenset({
    'checkmate', 'dead_position', 'draw', 'draw_agreed', 'fifty_moves',
    'finished', 'fivefold_repetition', 'insufficient_material',
    'resigned', 'stalemate', 'seventy_five_moves', 'threefold_repetition',
    'timeout',
})

ONLINE_DDL = (
    """CREATE TABLE IF NOT EXISTS online_tournaments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner TEXT NOT NULL,
        name TEXT NOT NULL,
        format TEXT NOT NULL,
        size INTEGER NOT NULL,
        legs INTEGER NOT NULL DEFAULT 1,
        time_control TEXT NOT NULL,
        category TEXT NOT NULL,
        rated INTEGER NOT NULL DEFAULT 0,
        draw_mode TEXT NOT NULL DEFAULT 'rating',
        status TEXT NOT NULL DEFAULT 'aguardando',
        invite_hash TEXT NOT NULL DEFAULT '',
        current_round INTEGER NOT NULL DEFAULT 0,
        champion_username TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        started_at TEXT,
        finished_at TEXT,
        expires_at REAL NOT NULL DEFAULT 0,
        last_activity_at REAL NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS online_tournament_players (
        tournament_id INTEGER NOT NULL,
        username TEXT NOT NULL,
        rating INTEGER NOT NULL DEFAULT 400,
        seed INTEGER NOT NULL DEFAULT 0,
        group_no INTEGER NOT NULL DEFAULT 0,
        placement INTEGER,
        eliminated_stage TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'ativo',
        joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (tournament_id, username)
    )""",
    """CREATE TABLE IF NOT EXISTS online_tournament_fixtures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tournament_id INTEGER NOT NULL,
        fixture_key TEXT NOT NULL,
        stage TEXT NOT NULL,
        round_no INTEGER NOT NULL,
        group_no INTEGER NOT NULL DEFAULT 0,
        bracket_index INTEGER NOT NULL DEFAULT 0,
        leg_no INTEGER NOT NULL DEFAULT 1,
        attempt_no INTEGER NOT NULL DEFAULT 1,
        parent_fixture_id INTEGER,
        white_user TEXT,
        black_user TEXT,
        status TEXT NOT NULL DEFAULT 'aguardando',
        game_id TEXT,
        result TEXT DEFAULT '',
        white_points REAL,
        black_points REAL,
        winner_user TEXT,
        walkover INTEGER NOT NULL DEFAULT 0,
        armagedom INTEGER NOT NULL DEFAULT 0,
        ready_white_at REAL NOT NULL DEFAULT 0,
        ready_black_at REAL NOT NULL DEFAULT 0,
        deadline_at REAL NOT NULL DEFAULT 0,
        aborts INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (tournament_id, fixture_key)
    )""",
    "CREATE INDEX IF NOT EXISTS online_tournaments_owner_idx "
    "ON online_tournaments (CAST(owner AS TEXT), CAST(status AS TEXT))",
    "CREATE INDEX IF NOT EXISTS online_tournament_players_user_idx "
    "ON online_tournament_players (CAST(username AS TEXT))",
    "CREATE INDEX IF NOT EXISTS online_tournament_fixtures_game_idx "
    "ON online_tournament_fixtures (CAST(game_id AS TEXT))",
    "CREATE INDEX IF NOT EXISTS online_tournament_fixtures_t_idx "
    "ON online_tournament_fixtures (tournament_id, round_no, bracket_index)",
)


def invite_token_hash(token):
    return hashlib.sha256(str(token or '').encode()).hexdigest()


def new_invite_token():
    return secrets.token_urlsafe(24)


def _row(row):
    return dict(row) if row is not None else None


def load_tournament(conn, tournament_id):
    return _row(conn.execute(
        "SELECT * FROM online_tournaments WHERE id = ?",
        (tournament_id,)).fetchone())


def load_players(conn, tournament_id):
    rows = conn.execute(
        "SELECT p.*, u.display_name AS display_name, "
        "u.active_name_effect AS active_name_effect "
        "FROM online_tournament_players p "
        "LEFT JOIN users u ON CAST(u.username AS TEXT) = "
        "CAST(p.username AS TEXT) WHERE p.tournament_id = ? "
        "ORDER BY CASE WHEN p.seed > 0 THEN p.seed ELSE 999 END, "
        "p.joined_at, p.username", (tournament_id,)).fetchall()
    return [_row(r) for r in rows]


def load_fixtures(conn, tournament_id):
    rows = conn.execute(
        "SELECT * FROM online_tournament_fixtures "
        "WHERE tournament_id = ? ORDER BY round_no, bracket_index, "
        "leg_no, attempt_no, id", (tournament_id,)).fetchall()
    return [_row(r) for r in rows]


def tournament_for_game(conn, game_id):
    if not game_id:
        return None
    return _row(conn.execute(
        "SELECT t.id AS tournament_id, t.status AS tournament_status, "
        "f.id AS fixture_id, f.status AS fixture_status, f.stage "
        "FROM online_tournament_fixtures f "
        "JOIN online_tournaments t ON t.id = f.tournament_id "
        "WHERE CAST(f.game_id AS TEXT) = ? LIMIT 1",
        (game_id,)).fetchone())


def is_active_online_tournament_game(conn, game_id):
    info = tournament_for_game(conn, game_id)
    return bool(info and _as_text(info['tournament_status']) == 'ativo')


def _legs(tournament):
    return 2 if _safe_int(tournament.get('legs'), 1) == 2 else 1


def _touch(conn, tournament_id, now=None):
    conn.execute(
        "UPDATE online_tournaments SET last_activity_at = ?, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (time.time() if now is None else now, tournament_id))


# ---------------------------------------------------------------------------
# Criação / sala de espera
# ---------------------------------------------------------------------------

def create_tournament(conn, owner, name, fmt, size, legs, time_control,
                      category, rated, draw_mode, owner_rating):
    """Cria a sala; devolve (id, token do convite)."""
    if fmt not in ONLINE_FORMATS or size not in ONLINE_FORMATS[fmt]:
        raise ValueError('formato/tamanho inválido')
    if legs not in (1, 2) or draw_mode not in DRAW_MODES:
        raise ValueError('opção inválida')
    token = new_invite_token()
    now = time.time()
    cursor = conn.execute(
        "INSERT INTO online_tournaments (owner, name, format, size, "
        "legs, time_control, category, rated, draw_mode, status, "
        "invite_hash, expires_at, last_activity_at) VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, 'aguardando', ?, ?, ?)",
        (owner, name, fmt, size, legs, time_control, category,
         1 if rated else 0, draw_mode, invite_token_hash(token),
         now + WAITING_EXPIRY_SECONDS, now))
    tournament_id = cursor.lastrowid
    conn.execute(
        "INSERT INTO online_tournament_players (tournament_id, "
        "username, rating) VALUES (?, ?, ?)",
        (tournament_id, owner,
         max(100, min(3000, _safe_int(owner_rating, 400) or 400))))
    return tournament_id, token


def rotate_invite(conn, tournament_id):
    token = new_invite_token()
    conn.execute(
        "UPDATE online_tournaments SET invite_hash = ?, "
        "expires_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) = 'aguardando'",
        (invite_token_hash(token),
         time.time() + WAITING_EXPIRY_SECONDS, tournament_id))
    return token


def shrink_size(fmt, size, present):
    """Maior tamanho válido <= vagas que cabe em quem entrou."""
    valid = [s for s in ONLINE_FORMATS.get(fmt, ())
             if s <= size and s <= present]
    return max(valid) if valid else None


def assign_seeds(players, draw_mode, manual_order=None):
    """Ordem de seeds (lista de usernames, seed 1 primeiro)."""
    names = [p['username'] for p in players]
    if draw_mode == 'decisao' and manual_order and \
            sorted(manual_order) == sorted(names):
        return list(manual_order)
    if draw_mode == 'aleatorio':
        order = list(names)
        secrets.SystemRandom().shuffle(order)
        return order
    # rating: maior primeiro; empate pela ordem de entrada.
    ranked = sorted(
        players, key=lambda p: (-_safe_int(p['rating'], 400),
                                _as_text(p.get('joined_at')),
                                p['username']))
    return [p['username'] for p in ranked]


def _insert_fixture(conn, tournament, *, stage, round_no, white_user,
                    black_user, group_no=0, bracket_index=0, leg_no=1,
                    attempt_no=1, parent_fixture_id=None, armagedom=0,
                    status='aguardando', deadline_at=0):
    key = (f"{stage}:{round_no}:{group_no}:{bracket_index}:"
           f"{white_user or '-'}x{black_user or '-'}:"
           f"a{attempt_no}:l{leg_no}")
    existing = conn.execute(
        "SELECT id FROM online_tournament_fixtures "
        "WHERE tournament_id = ? AND CAST(fixture_key AS TEXT) = ?",
        (tournament['id'], key)).fetchone()
    if existing:
        return existing['id']
    # Bye (adversário caiu por WO duplo): nasce encerrado, o outro
    # avança; os dois vazios encerram sem vencedor.
    result = ''
    white_points = black_points = None
    winner = None
    walkover = 0
    if not white_user or not black_user:
        status = 'encerrado'
        walkover = 1
        winner = white_user or black_user or ''
        white_points = 1.0 if white_user and not black_user else 0.0
        black_points = 1.0 if black_user and not white_user else 0.0
        result = 'white' if white_points else (
            'black' if black_points else '')
    cursor = conn.execute(
        "INSERT INTO online_tournament_fixtures (tournament_id, "
        "fixture_key, stage, round_no, group_no, bracket_index, "
        "leg_no, attempt_no, parent_fixture_id, white_user, black_user, "
        "status, result, white_points, black_points, winner_user, "
        "walkover, armagedom, deadline_at) VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (tournament['id'], key, stage, round_no, group_no,
         bracket_index, leg_no, attempt_no, parent_fixture_id,
         white_user, black_user, status, result, white_points,
         black_points, winner, walkover, armagedom, deadline_at))
    return cursor.lastrowid


def _color_history(fixtures, username):
    played = [f for f in fixtures
              if f['status'] == 'encerrado'
              and username in (f['white_user'], f['black_user'])]
    played.sort(key=lambda f: (f['round_no'], f['leg_no'],
                               f['attempt_no'], f['id']))
    return ['white' if f['white_user'] == username else 'black'
            for f in played]


def _knockout_colors(fixtures, seeds, user_a, user_b, phase_round):
    """Mesma justiça do torneio contra bots, sem o jogador fixo:
    ninguém faz a 3ª seguida se dá para evitar, alterna a cor
    anterior, menos brancas joga de brancas, seed decide o resto."""
    if not user_a or not user_b:
        return user_a, user_b
    history = {u: _color_history(fixtures, u) for u in (user_a, user_b)}
    whites = {u: history[u].count('white') for u in (user_a, user_b)}
    better = user_a if seeds.get(user_a, 99) < seeds.get(user_b, 99) \
        else user_b
    worse = user_b if better == user_a else user_a
    preferred = better if phase_round % 2 == 1 else worse

    def penalty(white, black):
        thirds = repeats = 0
        for user, color in ((white, 'white'), (black, 'black')):
            hist = history[user]
            if len(hist) >= 2 and hist[-1] == hist[-2] == color:
                thirds += 1
            if hist and hist[-1] == color:
                repeats += 1
        return (thirds, repeats, whites[white] - whites[black],
                0 if white == preferred else 1)

    return min(((user_a, user_b), (user_b, user_a)),
               key=lambda pair: penalty(*pair))


def _insert_tie(conn, tournament, seeds, fixtures, *, stage, round_no,
                user_a, user_b, bracket_index, phase_round):
    white, black = _knockout_colors(
        fixtures, seeds, user_a, user_b, phase_round)
    _insert_fixture(
        conn, tournament, stage=stage, round_no=round_no,
        white_user=white, black_user=black,
        bracket_index=bracket_index, leg_no=1)
    if _legs(tournament) == 2 and white and black:
        _insert_fixture(
            conn, tournament, stage=stage, round_no=round_no,
            white_user=black, black_user=white,
            bracket_index=bracket_index, leg_no=2)


def start_tournament(conn, tournament, manual_order=None):
    """Fecha a sala e monta os confrontos. Quem chamou já validou
    dono/status/quantidade (com shrink aplicado em size)."""
    players = [p for p in load_players(conn, tournament['id'])
               if p['status'] == 'ativo']
    order = assign_seeds(players, tournament['draw_mode'], manual_order)
    seeds = {}
    for seed, username in enumerate(order, start=1):
        seeds[username] = seed
        conn.execute(
            "UPDATE online_tournament_players SET seed = ? "
            "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
            (seed, tournament['id'], username))
    fmt, size, legs = tournament['format'], tournament['size'], \
        _legs(tournament)
    by_seed = {seed: user for user, seed in seeds.items()}
    if fmt == 'groups':
        group_count = size // 4
        # Potes por seed com serpentina transparente: 1A 2B 3B 4A...
        for seed in range(1, size + 1):
            pot = (seed - 1) // group_count
            pos = (seed - 1) % group_count
            group_no = pos + 1 if pot % 2 == 0 else group_count - pos
            conn.execute(
                "UPDATE online_tournament_players SET group_no = ? "
                "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
                (group_no, tournament['id'], by_seed[seed]))
    claimed = conn.execute(
        "UPDATE online_tournaments SET status = 'ativo', "
        "current_round = 1, started_at = CURRENT_TIMESTAMP, "
        "invite_hash = '', last_activity_at = ?, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) = 'aguardando'",
        (time.time(), tournament['id']))
    if claimed.rowcount < 1:
        return False
    tournament = load_tournament(conn, tournament['id'])
    if fmt == 'knockout':
        seed_order = bracket_seed_order(size)
        for index in range(size // 2):
            _insert_tie(
                conn, tournament, seeds, [],
                stage=knockout_stage(size, 1), round_no=1,
                user_a=by_seed[seed_order[2 * index]],
                user_b=by_seed[seed_order[2 * index + 1]],
                bracket_index=index, phase_round=1)
    elif fmt == 'league':
        ordered = [by_seed[s] for s in range(1, size + 1)]
        rounds = berger_rounds(ordered)
        for leg in range(legs):
            for round_no, pairs in enumerate(rounds, start=1):
                for index, (white, black) in enumerate(pairs):
                    if leg:
                        white, black = black, white
                    _insert_fixture(
                        conn, tournament, stage='liga',
                        round_no=leg * len(rounds) + round_no,
                        white_user=white, black_user=black,
                        bracket_index=index, leg_no=leg + 1)
    else:
        players = load_players(conn, tournament['id'])
        for group_no in range(1, size // 4 + 1):
            members = sorted(
                (p for p in players if p['group_no'] == group_no),
                key=lambda p: p['seed'])
            ordered = [p['username'] for p in members]
            rounds = berger_rounds(ordered)
            for leg in range(legs):
                for round_no, pairs in enumerate(rounds, start=1):
                    for index, (white, black) in enumerate(pairs):
                        if leg:
                            white, black = black, white
                        _insert_fixture(
                            conn, tournament, stage='grupo',
                            round_no=leg * len(rounds) + round_no,
                            group_no=group_no, white_user=white,
                            black_user=black,
                            bracket_index=(group_no - 1) * 2 + index,
                            leg_no=leg + 1)
    progress_tournament(conn, tournament['id'])
    return True


# ---------------------------------------------------------------------------
# Progresso: abertura de rodada, WO por prazo, próximos confrontos, fim
# ---------------------------------------------------------------------------

def _tie_fixtures(fixture, fixtures):
    return [f for f in fixtures
            if f['stage'] == fixture['stage']
            and f['round_no'] == fixture['round_no']
            and f['group_no'] == fixture['group_no']
            and f['bracket_index'] == fixture['bracket_index']]


def tie_aggregate(fixture, fixtures):
    legs = [f for f in _tie_fixtures(fixture, fixtures)
            if _safe_int(f.get('leg_no'), 1) in (1, 2)]
    if len(legs) < 2:
        return None
    user_a, user_b = legs[0]['white_user'], legs[0]['black_user']
    points = {user_a: 0.0, user_b: 0.0}
    for f in legs:
        if f['status'] != 'encerrado' or f['white_points'] is None:
            continue
        points[f['white_user']] += float(f['white_points'])
        points[f['black_user']] += float(f['black_points'] or 0)
    return points[user_a], points[user_b], (user_a, user_b)


def _decided_winner(fixture, fixtures):
    """Username que avança, '' se os dois caíram, None se falta."""
    aggregate = tie_aggregate(fixture, fixtures) if any(
        _safe_int(f.get('leg_no'), 1) in (2, 3)
        for f in _tie_fixtures(fixture, fixtures)) else None
    if aggregate is not None:
        legs = [f for f in _tie_fixtures(fixture, fixtures)
                if _safe_int(f.get('leg_no'), 1) in (1, 2)]
        if not all(f['status'] == 'encerrado' for f in legs):
            return None
        points_a, points_b, (user_a, user_b) = aggregate
        if points_a != points_b:
            return user_a if points_a > points_b else user_b
        decider = next(
            (f for f in _tie_fixtures(fixture, fixtures)
             if _safe_int(f.get('leg_no'), 1) == 3), None)
        if decider is not None and decider['status'] == 'encerrado':
            return decider['winner_user'] or ''
        return None
    # Jogo único: segue a cadeia de desempate.
    children = {f['parent_fixture_id']: f for f in fixtures
                if f['parent_fixture_id']}
    current = fixture
    while current is not None:
        if current['status'] != 'encerrado':
            return None
        if current['winner_user'] is not None:
            return current['winner_user']
        current = children.get(current['id'])
    return None


def _close_wo(conn, fixture, winner):
    """WO: winner username, ou '' para WO duplo (0-0)."""
    if winner:
        white_points = 1.0 if winner == fixture['white_user'] else 0.0
        black_points = 1.0 - white_points
        result = 'white' if white_points else 'black'
    else:
        white_points = black_points = 0.0
        result = ''
    conn.execute(
        "UPDATE online_tournament_fixtures SET status = 'encerrado', "
        "result = ?, white_points = ?, black_points = ?, "
        "winner_user = ?, walkover = 1, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) IN ('pendente', 'aguardando')",
        (result, white_points, black_points, winner, fixture['id']))


def _sweep_deadlines(conn, tournament, fixtures, now):
    changed = False
    for f in fixtures:
        if f['status'] != 'pendente' or not f['deadline_at'] or \
                float(f['deadline_at']) > now:
            continue
        white_ready = bool(f['ready_white_at'])
        black_ready = bool(f['ready_black_at'])
        if white_ready and not black_ready:
            winner = f['white_user']
        elif black_ready and not white_ready:
            winner = f['black_user']
        else:
            winner = ''
        _close_wo(conn, f, winner)
        changed = True
    return changed


def _open_due_fixtures(conn, tournament, fixtures, now):
    """Abre a rodada atual (liga/grupos) e a volta/desempate do
    mata-mata quando a perna anterior fecha. Prazo de 48h nasce
    na abertura, nunca antes."""
    changed = False
    deadline = now + ROUND_DEADLINE_SECONDS
    # Liga/grupos: só a menor rodada aberta joga.
    table = [f for f in fixtures if f['stage'] in ('liga', 'grupo')]
    open_rounds = [f['round_no'] for f in table
                   if f['status'] != 'encerrado']
    if open_rounds:
        current = min(open_rounds)
        for f in table:
            if f['round_no'] == current and f['status'] == 'aguardando':
                conn.execute(
                    "UPDATE online_tournament_fixtures SET "
                    "status = 'pendente', deadline_at = ?, "
                    "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
                    "AND CAST(status AS TEXT) = 'aguardando'",
                    (deadline, f['id']))
                changed = True
    # Mata-mata: perna 1 abre na criação; volta abre quando a ida
    # fecha; desempate/Armagedom nasce pendente.
    for f in fixtures:
        if f['stage'] not in KNOCKOUT_STAGES:
            continue
        if f['status'] != 'aguardando':
            continue
        leg = _safe_int(f.get('leg_no'), 1)
        if leg == 1 and f['attempt_no'] == 1:
            due = True
        elif leg == 2:
            first = next(
                (x for x in _tie_fixtures(f, fixtures)
                 if _safe_int(x.get('leg_no'), 1) == 1), None)
            due = bool(first and first['status'] == 'encerrado')
        else:
            due = True
        if due:
            conn.execute(
                "UPDATE online_tournament_fixtures SET "
                "status = 'pendente', deadline_at = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
                "AND CAST(status AS TEXT) = 'aguardando'",
                (deadline, f['id']))
            changed = True
    # Desempates de grupo/liga nascem pendentes com prazo.
    for f in fixtures:
        if f['stage'] in ('desempate_grupo', 'desempate_liga') and \
                f['status'] == 'aguardando':
            conn.execute(
                "UPDATE online_tournament_fixtures SET "
                "status = 'pendente', deadline_at = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
                "AND CAST(status AS TEXT) = 'aguardando'",
                (deadline, f['id']))
            changed = True
    return changed


def _standings(players, fixtures, stage, group_no=0):
    if stage == 'liga':
        members = players
    else:
        members = [p for p in players if p['group_no'] == group_no]
    slots = [p['username'] for p in members]
    seeds = {p['username']: p['seed'] for p in members}
    closed = [{
        'white_slot': f['white_user'], 'black_slot': f['black_user'],
        'white_points': f['white_points'],
        'black_points': f['black_points'],
    } for f in fixtures
        if f['stage'] == stage and f['group_no'] == group_no
        and f['status'] == 'encerrado' and f['white_points'] is not None]
    return standings_order(slots, seeds, closed)


def _group_qualifiers(tournament, players, fixtures):
    qualifiers = []
    for group_no in range(1, tournament['size'] // 4 + 1):
        order, stats = _standings(players, fixtures, 'grupo', group_no)
        tie = exact_tie_at_boundary(order, stats, 1)
        if tie:
            decided = [f for f in fixtures
                       if f['stage'] == 'desempate_grupo'
                       and f['group_no'] == group_no
                       and f['status'] == 'encerrado']
            if not decided:
                return None
            winner = decided[0]['winner_user']
            if winner in tie:
                loser = tie[0] if tie[1] == winner else tie[1]
                order = [u for u in order if u not in (winner, loser)]
                order = order[:1] + [winner, loser] + order[1:]
        qualifiers.extend(order[:2])
    return qualifiers


def _create_tiebreaks(conn, tournament, players, fixtures):
    seeds = {p['username']: p['seed'] for p in players}
    changed = False
    # Mata-mata jogo único empatado / agregado empatado.
    seen = set()
    for f in fixtures:
        if f['stage'] not in KNOCKOUT_STAGES:
            continue
        if _legs(tournament) == 2:
            if _safe_int(f.get('leg_no'), 1) != 1:
                continue
            key = (f['stage'], f['round_no'], f['bracket_index'])
            if key in seen:
                continue
            seen.add(key)
            aggregate = tie_aggregate(f, fixtures)
            if aggregate is None:
                continue
            legs = [x for x in _tie_fixtures(f, fixtures)
                    if _safe_int(x.get('leg_no'), 1) in (1, 2)]
            if not all(x['status'] == 'encerrado' for x in legs):
                continue
            points_a, points_b, (user_a, user_b) = aggregate
            if points_a != points_b or any(
                    _safe_int(x.get('leg_no'), 1) == 3
                    for x in _tie_fixtures(f, fixtures)):
                continue
            better = min((user_a, user_b), key=lambda u: seeds.get(u, 99))
            worse = user_b if better == user_a else user_a
            _insert_fixture(
                conn, tournament, stage=f['stage'],
                round_no=f['round_no'], group_no=f['group_no'],
                bracket_index=f['bracket_index'], white_user=worse,
                black_user=better, leg_no=3, armagedom=1,
                parent_fixture_id=legs[-1]['id'])
            changed = True
        else:
            if f['status'] != 'encerrado' or f['result'] != 'draw' or \
                    f['winner_user'] is not None:
                continue
            if any(x['parent_fixture_id'] == f['id'] for x in fixtures):
                continue
            if f['attempt_no'] >= 3:
                continue
            attempt = f['attempt_no'] + 1
            _insert_fixture(
                conn, tournament, stage=f['stage'],
                round_no=f['round_no'], group_no=f['group_no'],
                bracket_index=f['bracket_index'],
                white_user=f['black_user'], black_user=f['white_user'],
                attempt_no=attempt, parent_fixture_id=f['id'],
                armagedom=1 if attempt == 3 else 0)
            changed = True
    # Vaga do grupo / título da liga em empate exato de dois.
    fmt = tournament['format']
    if fmt == 'groups':
        group_fixtures = [f for f in fixtures if f['stage'] == 'grupo']
        if group_fixtures and all(
                f['status'] == 'encerrado' for f in group_fixtures):
            for group_no in range(1, tournament['size'] // 4 + 1):
                if any(f['stage'] == 'desempate_grupo'
                       and f['group_no'] == group_no for f in fixtures):
                    continue
                order, stats = _standings(
                    players, fixtures, 'grupo', group_no)
                tie = exact_tie_at_boundary(order, stats, 1)
                if not tie:
                    continue
                better = min(tie, key=lambda u: seeds.get(u, 99))
                worse = tie[0] if tie[1] == better else tie[1]
                _insert_fixture(
                    conn, tournament, stage='desempate_grupo',
                    round_no=3 * _legs(tournament) + 1,
                    group_no=group_no, bracket_index=group_no - 1,
                    white_user=worse, black_user=better, armagedom=1)
                changed = True
    if fmt == 'league':
        league = [f for f in fixtures if f['stage'] == 'liga']
        if league and all(f['status'] == 'encerrado' for f in league) \
                and not any(f['stage'] == 'desempate_liga'
                            for f in fixtures):
            order, stats = _standings(players, fixtures, 'liga')
            tie = exact_tie_at_boundary(order, stats, 0)
            if tie:
                better = min(tie, key=lambda u: seeds.get(u, 99))
                worse = tie[0] if tie[1] == better else tie[1]
                _insert_fixture(
                    conn, tournament, stage='desempate_liga',
                    round_no=(tournament['size'] - 1) * _legs(tournament) + 1,
                    white_user=worse, black_user=better, armagedom=1)
                changed = True
    return changed


def _bracket_size(tournament):
    return tournament['size'] if tournament['format'] == 'knockout' \
        else tournament['size'] // 2


def _knockout_start_round(tournament, fixtures):
    if tournament['format'] == 'knockout':
        return 1
    base = 3 * _legs(tournament)
    return base + 2 if any(f['stage'] == 'desempate_grupo'
                           for f in fixtures) else base + 1


def _create_next_knockout(conn, tournament, players, fixtures):
    seeds = {p['username']: p['seed'] for p in players}
    bracket_size = _bracket_size(tournament)
    total_rounds = int(math.log2(bracket_size))
    start_round = _knockout_start_round(tournament, fixtures)
    changed = False
    # Cruzamento dos grupos.
    if tournament['format'] == 'groups' and not any(
            f['stage'] in KNOCKOUT_STAGES for f in fixtures):
        group_fixtures = [f for f in fixtures if f['stage'] == 'grupo']
        if group_fixtures and all(
                f['status'] == 'encerrado' for f in group_fixtures):
            qualifiers = _group_qualifiers(tournament, players, fixtures)
            if qualifiers is not None:
                def q(group_index, position):
                    return qualifiers[group_index * 2 + position]
                if tournament['size'] == 8:
                    pairings = [(q(0, 0), q(1, 1)), (q(1, 0), q(0, 1))]
                    stage = 'semi'
                else:
                    pairings = [(q(0, 0), q(1, 1)), (q(2, 0), q(3, 1)),
                                (q(1, 0), q(0, 1)), (q(3, 0), q(2, 1))]
                    stage = 'quartas'
                for index, (user_a, user_b) in enumerate(pairings):
                    _insert_tie(
                        conn, tournament, seeds, fixtures, stage=stage,
                        round_no=start_round, user_a=user_a,
                        user_b=user_b, bracket_index=index,
                        phase_round=1)
                changed = True
                fixtures = load_fixtures(conn, tournament['id'])
    for phase_round in range(2, total_rounds + 1):
        round_no = start_round + phase_round - 1
        previous = sorted(
            (f for f in fixtures
             if f['stage'] in KNOCKOUT_STAGES and f['stage'] != 'terceiro'
             and f['round_no'] == round_no - 1 and f['attempt_no'] == 1
             and _safe_int(f.get('leg_no'), 1) == 1),
            key=lambda f: f['bracket_index'])
        expected = bracket_size // (2 ** (phase_round - 1))
        if len(previous) != expected:
            continue
        winners = [_decided_winner(f, fixtures) for f in previous]
        if any(w is None for w in winners):
            continue
        if any(f['round_no'] == round_no and f['stage'] != 'terceiro'
               for f in fixtures):
            continue
        for index in range(expected // 2):
            _insert_tie(
                conn, tournament, seeds, fixtures,
                stage=knockout_stage(bracket_size, phase_round),
                round_no=round_no, user_a=winners[2 * index] or None,
                user_b=winners[2 * index + 1] or None,
                bracket_index=index, phase_round=phase_round)
        changed = True
        fixtures = load_fixtures(conn, tournament['id'])
    # Disputa de 3º lugar.
    semi_round = start_round + total_rounds - 2
    final_round = start_round + total_rounds - 1
    semis = sorted(
        (f for f in fixtures if f['stage'] == 'semi'
         and f['round_no'] == semi_round and f['attempt_no'] == 1
         and _safe_int(f.get('leg_no'), 1) == 1),
        key=lambda f: f['bracket_index'])
    if len(semis) == 2 and not any(
            f['stage'] == 'terceiro' for f in fixtures):
        winners = [_decided_winner(f, fixtures) for f in semis]
        if all(w is not None for w in winners):
            losers = []
            for f, winner in zip(semis, winners):
                pair = (f['white_user'], f['black_user'])
                losers.append(
                    pair[1] if winner == pair[0] else
                    pair[0] if winner == pair[1] else None)
            _insert_tie(
                conn, tournament, seeds, fixtures, stage='terceiro',
                round_no=final_round, user_a=losers[0], user_b=losers[1],
                bracket_index=1, phase_round=total_rounds)
            changed = True
    return changed


def _final_placements(tournament, players, fixtures):
    fmt = tournament['format']
    if fmt == 'league':
        league = [f for f in fixtures if f['stage'] == 'liga']
        if not league or not all(
                f['status'] == 'encerrado' for f in league):
            return None
        order, stats = _standings(players, fixtures, 'liga')
        tie = exact_tie_at_boundary(order, stats, 0)
        if tie:
            decided = [f for f in fixtures
                       if f['stage'] == 'desempate_liga'
                       and f['status'] == 'encerrado']
            if not decided:
                return None
            winner = decided[0]['winner_user']
            if winner in tie:
                loser = tie[0] if tie[1] == winner else tie[1]
                order = [winner, loser] + [
                    u for u in order if u not in (winner, loser)]
        placements = {u: i + 1 for i, u in enumerate(order)}
        return order[0], placements, {}
    finals = [f for f in fixtures if f['stage'] == 'final'
              and f['attempt_no'] == 1
              and _safe_int(f.get('leg_no'), 1) == 1]
    thirds = [f for f in fixtures if f['stage'] == 'terceiro'
              and f['attempt_no'] == 1
              and _safe_int(f.get('leg_no'), 1) == 1]
    if len(finals) != 1 or len(thirds) != 1:
        return None
    if not all(f['status'] == 'encerrado' for f in fixtures):
        return None
    champion = _decided_winner(finals[0], fixtures)
    third_winner = _decided_winner(thirds[0], fixtures)
    if champion is None or third_winner is None:
        return None
    placements = {}
    if champion:
        placements[champion] = 1
    if third_winner:
        placements[third_winner] = 3
    for fixture, winner, place in ((finals[0], champion, 2),
                                   (thirds[0], third_winner, 4)):
        pair = (fixture['white_user'], fixture['black_user'])
        loser = pair[1] if winner == pair[0] else \
            pair[0] if winner == pair[1] else None
        if loser:
            placements[loser] = place
    eliminated = {}
    for f in fixtures:
        if f['stage'] in KNOCKOUT_STAGES and f['attempt_no'] == 1 and \
                _safe_int(f.get('leg_no'), 1) == 1:
            winner = _decided_winner(f, fixtures)
            if winner is not None:
                pair = (f['white_user'], f['black_user'])
                loser = pair[1] if winner == pair[0] else \
                    pair[0] if winner == pair[1] else None
                if loser and loser not in placements:
                    eliminated[loser] = f['stage']
                if winner == '':
                    for user in pair:
                        if user and user not in placements:
                            eliminated[user] = f['stage']
    if fmt == 'groups':
        qualifiers = _group_qualifiers(tournament, players, fixtures) or []
        for p in players:
            if p['username'] not in qualifiers and \
                    p['username'] not in placements:
                eliminated[p['username']] = 'grupo'
    return champion or '', placements, eliminated


def _finish(conn, tournament, players, fixtures):
    final = _final_placements(tournament, players, fixtures)
    if final is None:
        return False
    champion, placements, eliminated = final
    claimed = conn.execute(
        "UPDATE online_tournaments SET status = 'encerrado', "
        "champion_username = ?, finished_at = CURRENT_TIMESTAMP, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) = 'ativo'",
        (champion, tournament['id']))
    if claimed.rowcount < 1:
        return False
    for username, place in placements.items():
        conn.execute(
            "UPDATE online_tournament_players SET placement = ? "
            "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
            (place, tournament['id'], username))
    for username, stage in eliminated.items():
        conn.execute(
            "UPDATE online_tournament_players SET eliminated_stage = ? "
            "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
            (stage, tournament['id'], username))
    return True


def progress_tournament(conn, tournament_id, now=None):
    now = time.time() if now is None else now
    for _ in range(60):
        tournament = load_tournament(conn, tournament_id)
        if not tournament or tournament['status'] != 'ativo':
            return tournament
        players = load_players(conn, tournament_id)
        fixtures = load_fixtures(conn, tournament_id)
        changed = False
        changed |= _sweep_deadlines(conn, tournament, fixtures, now)
        fixtures = load_fixtures(conn, tournament_id)
        changed |= _create_tiebreaks(conn, tournament, players, fixtures)
        fixtures = load_fixtures(conn, tournament_id)
        changed |= _create_next_knockout(
            conn, tournament, players, fixtures)
        fixtures = load_fixtures(conn, tournament_id)
        changed |= _open_due_fixtures(conn, tournament, fixtures, now)
        fixtures = load_fixtures(conn, tournament_id)
        if _finish(conn, tournament, players, fixtures):
            return load_tournament(conn, tournament_id)
        # Rodada atual p/ a tela (menor rodada com confronto aberto).
        open_rounds = [f['round_no'] for f in fixtures
                       if f['status'] in ('pendente', 'jogando')]
        current = min(open_rounds) if open_rounds else \
            max([f['round_no'] for f in fixtures], default=1)
        if current != tournament['current_round']:
            conn.execute(
                "UPDATE online_tournaments SET current_round = ? "
                "WHERE id = ?", (current, tournament_id))
            changed = True
        if not changed:
            break
    return load_tournament(conn, tournament_id)


def reconcile_tournament(conn, tournament_id, now=None):
    """Expira sala velha, avança partidas encerradas e prazos."""
    now = time.time() if now is None else now
    tournament = load_tournament(conn, tournament_id)
    if not tournament:
        return None
    if tournament['status'] == 'aguardando' and \
            tournament['expires_at'] and \
            float(tournament['expires_at']) < now:
        conn.execute(
            "UPDATE online_tournaments SET status = 'expirado', "
            "invite_hash = '', finished_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND CAST(status AS TEXT) = 'aguardando'",
            (tournament_id,))
        return load_tournament(conn, tournament_id)
    if tournament['status'] == 'ativo':
        for f in load_fixtures(conn, tournament_id):
            if f['status'] == 'jogando' and f['game_id']:
                advance_for_game(conn, f['game_id'])
        tournament = progress_tournament(conn, tournament_id, now)
        last = float(tournament['last_activity_at'] or 0)
        playing = any(f['status'] == 'jogando'
                      for f in load_fixtures(conn, tournament_id))
        if last and now - last > ACTIVE_EXPIRY_SECONDS and not playing:
            conn.execute(
                "UPDATE online_tournaments SET status = 'expirado', "
                "finished_at = CURRENT_TIMESTAMP WHERE id = ? "
                "AND CAST(status AS TEXT) = 'ativo'", (tournament_id,))
            return load_tournament(conn, tournament_id)
    return tournament


def advance_for_game(conn, game_id):
    """Fecha o confronto da partida encerrada e progride. Idempotente."""
    info = tournament_for_game(conn, game_id)
    if not info:
        return None
    tournament_id = info['tournament_id']
    tournament = load_tournament(conn, tournament_id)
    fixture = _row(conn.execute(
        "SELECT * FROM online_tournament_fixtures WHERE id = ?",
        (info['fixture_id'],)).fetchone())
    summary = {
        'tournament_id': tournament_id,
        'name': tournament['name'] if tournament else '',
        'status': tournament['status'] if tournament else '',
        'stage': fixture['stage'] if fixture else '',
        'online': True,
    }
    if not tournament or tournament['status'] != 'ativo' or \
            not fixture or fixture['status'] == 'encerrado':
        return summary
    game = conn.execute(
        "SELECT status, winner, turn, history FROM games "
        "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    if not game:
        return summary
    status = _as_text(game['status'])
    if status in ('active', 'waiting'):
        return summary
    now = time.time()
    if status == 'aborted':
        aborts = _safe_int(fixture['aborts'], 0) + 1
        if aborts >= MAX_ABORTS_PER_FIXTURE:
            # Quem devia o primeiro lance e não fez perde por WO.
            loser = fixture['white_user'] if _as_text(game['turn']) != 'b' \
                else fixture['black_user']
            winner = fixture['black_user'] if loser == \
                fixture['white_user'] else fixture['white_user']
            claimed = conn.execute(
                "UPDATE online_tournament_fixtures SET "
                "status = 'encerrado', result = ?, white_points = ?, "
                "black_points = ?, winner_user = ?, walkover = 1, "
                "aborts = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
                "AND CAST(game_id AS TEXT) = ?",
                ('white' if winner == fixture['white_user'] else 'black',
                 1.0 if winner == fixture['white_user'] else 0.0,
                 1.0 if winner == fixture['black_user'] else 0.0,
                 winner, aborts, fixture['id'], game_id))
        else:
            deadline = max(float(fixture['deadline_at'] or 0),
                           now + 2 * 3600)
            claimed = conn.execute(
                "UPDATE online_tournament_fixtures SET "
                "status = 'pendente', game_id = NULL, "
                "ready_white_at = 0, ready_black_at = 0, aborts = ?, "
                "deadline_at = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
                "AND CAST(game_id AS TEXT) = ?",
                (aborts, deadline, fixture['id'], game_id))
        if claimed.rowcount >= 1:
            _touch(conn, tournament_id, now)
            progress_tournament(conn, tournament_id, now)
        tournament = load_tournament(conn, tournament_id)
        summary['status'] = tournament['status']
        return summary
    winner = _as_text(game['winner'])
    if status not in FINISHED_GAME_STATUSES or \
            winner not in ('white', 'black', 'draw'):
        return summary
    white_points = {'white': 1.0, 'draw': 0.5, 'black': 0.0}[winner]
    black_points = 1.0 - white_points
    winner_user = None
    if winner == 'white':
        winner_user = fixture['white_user']
    elif winner == 'black':
        winner_user = fixture['black_user']
    elif fixture['armagedom']:
        winner_user = fixture['black_user']
    claimed = conn.execute(
        "UPDATE online_tournament_fixtures SET status = 'encerrado', "
        "result = ?, white_points = ?, black_points = ?, "
        "winner_user = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
        "AND CAST(game_id AS TEXT) = ?",
        (winner, white_points, black_points, winner_user,
         fixture['id'], game_id))
    if claimed.rowcount >= 1:
        _touch(conn, tournament_id, now)
        # Beta 352: missao do dia de torneio p/ os dois (transicao
        # real do confronto, sem duplicar em chamada repetida).
        for _player in (fixture['white_user'], fixture['black_user']):
            if _player:
                add_daily_progress(conn, _player,
                                   {'tournament_games': 1})
        progress_tournament(conn, tournament_id, now)
    tournament = load_tournament(conn, tournament_id)
    summary['status'] = tournament['status']
    summary['champion_username'] = tournament['champion_username'] or ''
    return summary


def abandon_participant(conn, tournament_id, username):
    """Abandono depois de começar: WO nos confrontos restantes."""
    conn.execute(
        "UPDATE online_tournament_players SET status = 'abandonou' "
        "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
        (tournament_id, username))
    for f in load_fixtures(conn, tournament_id):
        if username not in (f['white_user'], f['black_user']):
            continue
        if f['status'] in ('pendente', 'aguardando'):
            opponent = f['black_user'] if username == f['white_user'] \
                else f['white_user']
            _close_wo(conn, f, opponent or '')
    _touch(conn, tournament_id)
    return progress_tournament(conn, tournament_id)


def cancel_tournament(conn, tournament_id, status='cancelado'):
    """Cancela (dono antes de começar ou painel): confrontos abertos
    fecham sem resultado; partida em andamento segue como partida
    comum e não avança mais o torneio."""
    claimed = conn.execute(
        "UPDATE online_tournaments SET status = ?, invite_hash = '', "
        "finished_at = CURRENT_TIMESTAMP, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) IN ('aguardando', 'ativo')",
        (status, tournament_id))
    if claimed.rowcount < 1:
        return False
    conn.execute(
        "UPDATE online_tournament_fixtures SET status = 'encerrado', "
        "updated_at = CURRENT_TIMESTAMP WHERE tournament_id = ? "
        "AND CAST(status AS TEXT) IN ('pendente', 'aguardando')",
        (tournament_id,))
    return True


def purge_user_tournaments(conn, username):
    """Reset/exclusão: sai das salas, abandona os ativos (WO) e o
    histórico próprio some; torneio dos outros não quebra."""
    rows = conn.execute(
        "SELECT t.id, t.status FROM online_tournaments t "
        "JOIN online_tournament_players p ON p.tournament_id = t.id "
        "WHERE CAST(p.username AS TEXT) = ?", (username,)).fetchall()
    for row in rows:
        if row['status'] == 'aguardando':
            conn.execute(
                "DELETE FROM online_tournament_players "
                "WHERE tournament_id = ? AND CAST(username AS TEXT) = ?",
                (row['id'], username))
            owner = conn.execute(
                "SELECT owner FROM online_tournaments WHERE id = ?",
                (row['id'],)).fetchone()
            if owner and _as_text(owner['owner']) == username:
                cancel_tournament(conn, row['id'])
        elif row['status'] == 'ativo':
            abandon_participant(conn, row['id'], username)


# ---------------------------------------------------------------------------
# Payload público (participantes; sem hash do convite, sem dado privado)
# ---------------------------------------------------------------------------

def _stats_payload(stats):
    return {
        'points': stats['points'], 'wins': stats['wins'],
        'draws': stats.get('draws', 0), 'losses': stats.get('losses', 0),
        'black_wins': stats['black_wins'], 'sb': round(stats['sb'], 2),
        'sonneborn': round(stats['sb'], 2), 'played': stats['played'],
    }


def tournament_payload(conn, tournament, viewer):
    players = load_players(conn, tournament['id'])
    fixtures = load_fixtures(conn, tournament['id'])
    names = {p['username']: (_as_text(p.get('display_name')).strip()
                             or p['username']) for p in players}
    now = time.time()

    def player_payload(p):
        return {
            'username': p['username'], 'name': names[p['username']],
            # Beta 358: nome colorido equipado no torneio.
            'name_effect': _as_text(p.get('active_name_effect'))
            if _as_text(p.get('active_name_effect'))
            in NAME_EFFECT_ITEMS else '',
            'rating': p['rating'], 'seed': p['seed'],
            'group': p['group_no'], 'placement': p['placement'],
            'eliminated_stage': p['eliminated_stage'] or '',
            'status': p['status'],
            'is_viewer': p['username'] == viewer,
            'is_owner': p['username'] == tournament['owner'],
            'champion': bool(tournament['champion_username'])
            and p['username'] == tournament['champion_username'],
        }

    def fixture_payload(f):
        closed = f['status'] == 'encerrado'
        mine = viewer in (f['white_user'], f['black_user'])
        return {
            'id': f['id'], 'stage': f['stage'], 'round': f['round_no'],
            'group': f['group_no'], 'bracket_index': f['bracket_index'],
            'leg': _safe_int(f.get('leg_no'), 1),
            'attempt': f['attempt_no'],
            'white_user': f['white_user'], 'black_user': f['black_user'],
            'white_name': names.get(f['white_user'], ''),
            'black_name': names.get(f['black_user'], ''),
            'status': f['status'],
            'result': f['result'] if closed else '',
            'white_points': f['white_points'] if closed else None,
            'black_points': f['black_points'] if closed else None,
            'winner_user': f['winner_user'] if closed else None,
            'walkover': bool(f['walkover']) if closed else False,
            'armagedom': bool(f['armagedom']),
            'is_viewer': mine,
            'game_id': f['game_id'] if f['status'] == 'jogando'
            or closed else None,
            'ready_white': bool(f['ready_white_at'])
            and now - float(f['ready_white_at']) <= READY_WINDOW_SECONDS,
            'ready_black': bool(f['ready_black_at'])
            and now - float(f['ready_black_at']) <= READY_WINDOW_SECONDS,
            'deadline_at': float(f['deadline_at'] or 0) or None,
            'aborts': _safe_int(f['aborts'], 0),
        }

    standings = []
    if tournament['status'] != 'aguardando':
        if tournament['format'] == 'league':
            order, stats = _standings(players, fixtures, 'liga')
            standings = [{'group': 0, 'order': order, 'stats': {
                u: _stats_payload(stats[u]) for u in order}}]
        elif tournament['format'] == 'groups':
            for group_no in range(1, tournament['size'] // 4 + 1):
                order, stats = _standings(
                    players, fixtures, 'grupo', group_no)
                standings.append({'group': group_no, 'order': order,
                                  'stats': {u: _stats_payload(stats[u])
                                            for u in order}})
    next_match = None
    for f in fixtures:
        if viewer in (f['white_user'], f['black_user']) and \
                f['status'] in ('pendente', 'jogando'):
            opponent = f['black_user'] if viewer == f['white_user'] \
                else f['white_user']
            next_match = {
                'fixture_id': f['id'], 'stage': f['stage'],
                'round': f['round_no'], 'group': f['group_no'],
                'leg': _safe_int(f.get('leg_no'), 1),
                'attempt': f['attempt_no'],
                'armagedom': bool(f['armagedom']),
                'status': f['status'], 'game_id': f['game_id'],
                'player_color': 'white' if viewer == f['white_user']
                else 'black',
                'opponent_user': opponent,
                'opponent_name': names.get(opponent, ''),
                'deadline_at': float(f['deadline_at'] or 0) or None,
            }
            break
    active_players = [p for p in players if p['status'] == 'ativo']
    return {
        'id': tournament['id'], 'name': tournament['name'],
        'format': tournament['format'], 'size': tournament['size'],
        'legs': _legs(tournament),
        'time_control': tournament['time_control'],
        'category': tournament['category'],
        'rated': bool(tournament['rated']),
        'draw_mode': tournament['draw_mode'],
        'status': tournament['status'],
        'current_round': tournament['current_round'],
        'owner': tournament['owner'],
        'owner_name': names.get(tournament['owner'],
                                tournament['owner']),
        'is_owner': viewer == tournament['owner'],
        'is_participant': any(p['username'] == viewer for p in players),
        'player_count': len(active_players),
        'champion_username': tournament['champion_username'] or '',
        'champion_name': names.get(tournament['champion_username'], ''),
        'created_at': tournament['created_at'],
        'finished_at': tournament['finished_at'],
        'expires_at': float(tournament['expires_at'] or 0) or None,
        'players': [player_payload(p) for p in players],
        'fixtures': [fixture_payload(f) for f in fixtures],
        'standings': standings,
        'next_match': next_match,
        'online': True,
    }
