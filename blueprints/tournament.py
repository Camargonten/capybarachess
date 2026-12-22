"""Rotas do torneio contra bots (modo competição).

Todas exigem conta logada (o hook global barra convidado: endpoint
não está em PUBLIC_ENDPOINTS) e só enxergam torneio do próprio dono.
O cliente nunca manda rating, cor, ritmo da partida nem resultado:
tudo nasce do catálogo/snapshot e da partida gravada.
"""
import secrets

from flask import Blueprint, jsonify, request, session

from core.bot_identity import classic_bot_country, classic_bot_identity
from core.bot_tournament import (
    DAILY_PRIZE_CAP, RANDOM_UNIVERSES, TOURNAMENT_FORMATS,
    abandon_tournament, active_tournament_for, advance_tournament_for_game,
    armagedom_clocks, classic_snapshot, clean_tournament_name,
    create_tournament, identity_tab, load_fixtures, load_players,
    load_tournament, official_snapshot, parse_identity, prize_paid_today,
    reconcile_tournament, tournament_payload,
)
from core.constants import CLASSIC_MODES, is_preset_time_control, parse_time_control
from core.db import begin_scoped_transaction, get_db, IntegrityError
from core.engine import categorize_time_control
from core.rating import clamp_bot_rating
from core.sanitize import as_text as _as_text, json_dict as _json_dict, safe_int as _safe_int
from core.security import parse_bounded_integer, rate_limit
from blueprints.game import create_bot_game_record, game_resign
from blueprints.user import classic_bot_rating, ensure_classic_profile

tournament_bp = Blueprint('tournament', __name__)

TOURNAMENT_CREATE_RATE_LIMIT = 10
TOURNAMENT_START_RATE_LIMIT = 20
TOURNAMENT_ABANDON_RATE_LIMIT = 10
TOURNAMENT_READ_RATE_LIMIT = 60
TOURNAMENT_CATALOG_RATE_LIMIT = 60
CATALOG_TABS = {
    'oficiais': (31, 41), 'lendas': (1, 30),
    'especiais': (701, 711), 'bermuda': (42, 700),
}


def _username_or_401():
    username = session.get('username')
    if not username:
        return None, (jsonify({
            "error": "Entre na sua conta para jogar o torneio contra bots.",
            "error_code": "login_required"}), 401)
    return username, None


def _category_for(time_control):
    if not isinstance(time_control, str) or \
            not is_preset_time_control(time_control):
        return ''
    parsed = parse_time_control(time_control)
    if not parsed:
        return ''
    category = categorize_time_control(*parsed)
    return category if category in CLASSIC_MODES else ''


def _player_profile(conn, username, category):
    """(nome de exibição, rating Bermuda do ritmo) p/ snapshot."""
    user = conn.execute(
        "SELECT display_name FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    profile = conn.execute(
        "SELECT rating FROM classic_profiles "
        "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
        (username, category)).fetchone()
    name = _as_text(user['display_name']).strip() if user else ''
    rating = _safe_int(profile['rating'], 400) if profile else 400
    return name or username, max(200, min(3000, rating or 400))


def _classic_ratings(conn, username, category, numbers=None):
    """Rating evoluído dos bots clássicos da conta no ritmo."""
    if numbers is not None:
        if not numbers:
            return {}
        marks = ','.join(['?'] * len(numbers))
        rows = conn.execute(
            f"SELECT bot_number, rating FROM classic_bots "
            f"WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? "
            f"AND CAST(bot_number AS INTEGER) IN ({marks})",
            (username, category, *numbers)).fetchall()
    else:
        rows = conn.execute(
            "SELECT bot_number, rating FROM classic_bots "
            "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (username, category)).fetchall()
    ratings = {}
    for row in rows:
        number = _safe_int(row['bot_number'], 0)
        if number:
            ratings[number] = clamp_bot_rating(row['rating'],
                                               classic_bot_rating(number))
    return ratings


def _resolve_snapshot(identity, classic_ratings):
    kind, number = parse_identity(identity)
    if kind == 'official':
        return official_snapshot(number)
    rating = classic_ratings.get(number, classic_bot_rating(number))
    return classic_snapshot(number, rating)


def _random_pool(universe, player_rating, classic_ratings):
    """Identidades sorteáveis do universo, com rating do snapshot."""
    if universe == 'oficiais':
        identities = [f'classic:{n}' for n in range(31, 42)] + \
            ['official:12', 'official:13']
    elif universe == 'lendas':
        identities = [f'classic:{n}' for n in range(1, 31)]
    elif universe == 'especiais':
        identities = [f'classic:{n}' for n in range(701, 712)]
    else:  # qualquer / perto
        identities = [f'classic:{n}' for n in range(1, 712)] + \
            ['official:12', 'official:13']
    pool = []
    for identity in identities:
        snapshot = _resolve_snapshot(identity, classic_ratings)
        if universe == 'perto' and \
                abs(snapshot['rating'] - player_rating) > 300:
            continue
        pool.append(snapshot)
    return pool


@tournament_bp.route('/tournaments/bots/catalog', methods=['GET'])
@rate_limit(max_requests=TOURNAMENT_CATALOG_RATE_LIMIT, window_seconds=60)
def tournament_catalog():
    """Seletor de bots: abas Oficiais/Lendas/Especiais/Bermuda.

    Os clássicos 31-41 não aparecem na aba Bermuda (o mesmo bot não
    entra duas vezes). Busca por nome e faixa de rating, paginado.
    """
    username, error = _username_or_401()
    if error:
        return error
    tab = request.args.get('tab', 'oficiais')
    if tab not in CATALOG_TABS:
        return jsonify({"error": "Aba de bots inválida."}), 400
    category = _category_for(request.args.get('time_control', '180,2'))
    if not category:
        return jsonify({"error": "Ritmo inválido para o torneio."}), 400
    query = (request.args.get('q') or '').strip()[:60]
    min_rating = parse_bounded_integer(
        request.args.get('min_rating', '0'), 0, 3000)
    max_rating = parse_bounded_integer(
        request.args.get('max_rating', '3000'), 0, 3000)
    limit = parse_bounded_integer(request.args.get('limit', '30'), 1, 50)
    offset = parse_bounded_integer(request.args.get('offset', '0'), 0, 10000)
    if None in (min_rating, max_rating, limit, offset) or \
            min_rating > max_rating:
        return jsonify({"error": "Filtro de bots inválido."}), 400
    exclude = set()
    for raw in (request.args.get('exclude') or '').split(','):
        if raw.strip() and parse_identity(raw.strip()):
            exclude.add(raw.strip())

    ensure_classic_profile(username)
    low, high = CATALOG_TABS[tab]
    with get_db() as conn:
        _name, player_rating = _player_profile(conn, username, category)
        like = '%' + query.replace('\\', '\\\\').replace('%', '\\%') \
            .replace('_', '\\_') + '%'
        rows = conn.execute(
            "SELECT bot_number, rating FROM classic_bots "
            "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? "
            "AND CAST(bot_number AS INTEGER) BETWEEN ? AND ? "
            "AND CAST(rating AS INTEGER) BETWEEN ? AND ? "
            "AND CAST(name_pt AS TEXT) LIKE ? ESCAPE '\\' "
            "ORDER BY CAST(rating AS INTEGER) DESC, "
            "CAST(bot_number AS INTEGER) ASC",
            (username, category, low, high, min_rating, max_rating,
             like)).fetchall()
    bots = []
    for row in rows:
        number = _safe_int(row['bot_number'], 0)
        if not number:
            continue
        snapshot = classic_snapshot(
            number, clamp_bot_rating(row['rating'],
                                     classic_bot_rating(number)))
        if snapshot['identity'] in exclude:
            continue
        if query and query.casefold() not in snapshot['name'].casefold():
            continue
        bots.append(snapshot)
    if tab == 'oficiais':
        for number in (12, 13):
            snapshot = official_snapshot(number)
            if snapshot['identity'] in exclude:
                continue
            if not min_rating <= snapshot['rating'] <= max_rating:
                continue
            if query and query.casefold() not in snapshot['name'].casefold():
                continue
            bots.append(snapshot)
        bots.sort(key=lambda b: (-b['rating'], b['identity']))
    total = len(bots)
    page = bots[offset:offset + limit]
    return jsonify({
        "success": True, "tab": tab, "category": category,
        "player_rating": player_rating, "total": total,
        "bots": [{
            'identity': b['identity'], 'name': b['name'],
            'rating': b['rating'], 'country': b['country'],
            'seal': b['seal'], 'amistoso': bool(b.get('amistoso')),
            'tab': identity_tab(b['identity']),
        } for b in page],
    })


@tournament_bp.route('/tournaments/bots', methods=['POST'])
@rate_limit(max_requests=TOURNAMENT_CREATE_RATE_LIMIT, window_seconds=60)
def tournament_create():
    """Cria o torneio (atômico). Um ativo por conta."""
    username, error = _username_or_401()
    if error:
        return error
    data = _json_dict(request.get_json(silent=True))
    fmt = data.get('format')
    size = data.get('size')
    if fmt not in TOURNAMENT_FORMATS or isinstance(size, bool) or \
            size not in TOURNAMENT_FORMATS.get(fmt, ()):
        return jsonify({
            "error": "Formato ou tamanho de torneio inválido."}), 400
    time_control = data.get('time_control', '180,2')
    category = _category_for(time_control)
    if not category:
        return jsonify({
            "error": "Escolha um ritmo pronto de bullet, blitz ou rápidas."}), 400
    name, name_error = clean_tournament_name(
        data.get('name'), fallback_index=secrets.randbelow(6))
    if name_error:
        return jsonify({"error": name_error}), 400
    chosen = data.get('bots', [])
    if not isinstance(chosen, list) or len(chosen) > size - 1 or \
            any(not parse_identity(item) for item in chosen):
        return jsonify({"error": "Lista de bots inválida."}), 400
    if len(set(chosen)) != len(chosen):
        return jsonify({
            "error": "O mesmo bot não pode entrar duas vezes no torneio."}), 400
    fill_universe = data.get('fill_universe')
    missing = size - 1 - len(chosen)
    if missing and fill_universe not in RANDOM_UNIVERSES:
        return jsonify({
            "error": "Preencha todas as vagas ou escolha sortear o resto."}), 400

    ensure_classic_profile(username)
    with get_db() as conn:
        player_name, player_rating = _player_profile(
            conn, username, category)
        classic_ratings = _classic_ratings(conn, username, category)
        bots = [_resolve_snapshot(identity, classic_ratings)
                for identity in chosen]
        if missing:
            pool = [snapshot for snapshot in _random_pool(
                        fill_universe, player_rating, classic_ratings)
                    if snapshot['identity'] not in set(chosen)]
            if len(pool) < missing:
                return jsonify({
                    "error": "Não há bots suficientes nesse sorteio para "
                             "preencher as vagas. Escolha outro sorteio "
                             "ou bots na mão."}), 400
            bots.extend(secrets.SystemRandom().sample(pool, missing))
        begin_scoped_transaction(conn, f"tournament-owner:{username}")
        active = active_tournament_for(conn, username)
        if active:
            reconcile_tournament(conn, active['id'])
            active = active_tournament_for(conn, username)
        if active:
            return jsonify({
                "error": "Você já tem um torneio em andamento. "
                         "Termine ou abandone ele antes de criar outro.",
                "tournament_id": active['id']}), 409
        try:
            tournament_id = create_tournament(
                conn, username, name, fmt, size, time_control, category,
                player_name, player_rating, bots)
        except IntegrityError:
            return jsonify({
                "error": "Você já tem um torneio em andamento."}), 409
        tournament = load_tournament(conn, tournament_id)
        payload = tournament_payload(conn, tournament)
    return jsonify({"success": True, "tournament": payload}), 201


def _owned_tournament_or_404(conn, tournament_id, username):
    tournament = load_tournament(conn, tournament_id)
    if not tournament or _as_text(tournament['owner']) != username:
        return None
    return tournament


@tournament_bp.route('/tournaments/bots/active', methods=['GET'])
@rate_limit(max_requests=TOURNAMENT_READ_RATE_LIMIT, window_seconds=60)
def tournament_active():
    """Torneio ativo da conta (reconciliado) ou null."""
    username, error = _username_or_401()
    if error:
        return error
    with get_db() as conn:
        active = active_tournament_for(conn, username)
        if active:
            begin_scoped_transaction(conn, f"tournament:{active['id']}")
            active = reconcile_tournament(conn, active['id'])
            if active and active['status'] not in (
                    'ativo', 'partida_em_andamento'):
                # Encerrou/expirou na reconciliação: devolve ele uma
                # vez p/ a tela fechar a história, sem virar "ativo".
                payload = tournament_payload(conn, active)
                return jsonify({"success": True, "tournament": payload,
                                "just_finished": True})
        payload = tournament_payload(conn, active) if active else None
        used = prize_paid_today(conn, username)
    return jsonify({
        "success": True, "tournament": payload,
        "prize_today_used": used, "prize_daily_cap": DAILY_PRIZE_CAP,
    })


@tournament_bp.route('/tournaments/bots/<int:tournament_id>', methods=['GET'])
@rate_limit(max_requests=TOURNAMENT_READ_RATE_LIMIT, window_seconds=60)
def tournament_detail(tournament_id):
    """Central do torneio (só o dono; reconcilia ao abrir)."""
    username, error = _username_or_401()
    if error:
        return error
    with get_db() as conn:
        tournament = _owned_tournament_or_404(conn, tournament_id, username)
        if not tournament:
            return jsonify({"error": "Torneio não encontrado."}), 404
        if tournament['status'] in ('ativo', 'partida_em_andamento'):
            begin_scoped_transaction(conn, f"tournament:{tournament_id}")
            tournament = reconcile_tournament(conn, tournament_id)
        payload = tournament_payload(conn, tournament)
    return jsonify({"success": True, "tournament": payload})


@tournament_bp.route('/tournaments/bots/<int:tournament_id>/match/start',
                     methods=['POST'])
@rate_limit(max_requests=TOURNAMENT_START_RATE_LIMIT, window_seconds=60)
def tournament_match_start(tournament_id):
    """Inicia (ou retoma) a próxima partida do jogador. Idempotente:
    dois aparelhos/abas recebem a mesma partida, nunca outra."""
    username, error = _username_or_401()
    if error:
        return error
    import time as _time
    with get_db() as conn:
        tournament = _owned_tournament_or_404(conn, tournament_id, username)
        if not tournament:
            return jsonify({"error": "Torneio não encontrado."}), 404
        begin_scoped_transaction(conn, f"tournament:{tournament_id}")
        tournament = reconcile_tournament(conn, tournament_id)
        if tournament['status'] not in ('ativo', 'partida_em_andamento'):
            return jsonify({
                "error": "Este torneio já terminou.",
                "tournament": tournament_payload(conn, tournament)}), 409
        players = load_players(conn, tournament_id)
        fixtures = load_fixtures(conn, tournament_id)
        player_slot = next(p['slot'] for p in players
                           if p['kind'] == 'player')
        fixture = next(
            (f for f in fixtures
             if player_slot in (f['white_slot'], f['black_slot'])
             and f['status'] in ('pendente', 'jogando')), None)
        if fixture is None:
            return jsonify({
                "error": "Não há partida esperando você neste torneio.",
                "tournament": tournament_payload(conn, tournament)}), 409
        if fixture['status'] == 'jogando' and fixture['game_id']:
            return jsonify({
                "success": True, "already_started": True,
                "game_id": fixture['game_id'],
                "tournament": tournament_payload(conn, tournament)})
        if fixture['status'] == 'jogando':
            return jsonify({
                "error": "A partida está sendo criada. Tente de novo "
                         "em instantes.", "starting": True}), 409
        claimed = conn.execute(
            "UPDATE bot_tournament_fixtures SET status = 'jogando', "
            "claim_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? "
            "AND CAST(status AS TEXT) = 'pendente'",
            (_time.time(), fixture['id']))
        if claimed.rowcount < 1:
            return jsonify({
                "error": "A partida está sendo criada. Tente de novo "
                         "em instantes.", "starting": True}), 409
        fixture_id = fixture['id']
        opponent_slot = fixture['black_slot'] \
            if fixture['white_slot'] == player_slot else fixture['white_slot']
        opponent = next(p for p in players if p['slot'] == opponent_slot)
        player_color = 'white' if fixture['white_slot'] == player_slot \
            else 'black'
        armagedom = bool(fixture['armagedom'])
        category = tournament['category']
        time_initial, time_increment = parse_time_control(
            tournament['time_control'])

    # Criação fora da trava do torneio (o bot pode pensar no 1º lance).
    if opponent['identity'] in ('official:12', 'official:13'):
        # Amistoso: sem selo e sem mexer no rating Bermuda.
        bot_number = opponent['bot_number']
        classic_mode = ''
        classic_bot_number = 0
        seal = ''
    else:
        bot_number = opponent['bot_number']
        classic_mode = category
        classic_bot_number = opponent['bot_number']
        seal = opponent['seal'] or ''
    white_time = black_time = None
    if armagedom:
        white_time, black_time = armagedom_clocks(time_initial)
        time_increment = 0
    created, create_error = create_bot_game_record(
        username, bot_name=f"Bot: {opponent['name']}",
        bot_number=bot_number, bot_rating=opponent['rating'], seal=seal,
        classic_mode=classic_mode, classic_bot_number=classic_bot_number,
        player_color=player_color, creator_color=player_color,
        time_initial=time_initial, time_increment=time_increment,
        rated=1, white_time=white_time, black_time=black_time)
    if create_error:
        # Motor ocupado/teto de partidas: confronto volta a pendente
        # com botão tentar de novo; nunca vira WO por falha do servidor.
        with get_db() as conn:
            conn.execute(
                "UPDATE bot_tournament_fixtures SET status = 'pendente', "
                "claim_at = 0, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
                "AND game_id IS NULL", (fixture_id,))
        return create_error
    with get_db() as conn:
        begin_scoped_transaction(conn, f"tournament:{tournament_id}")
        tournament = load_tournament(conn, tournament_id)
        attached = conn.execute(
            "UPDATE bot_tournament_fixtures SET game_id = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
            "AND CAST(status AS TEXT) = 'jogando' AND game_id IS NULL",
            (created['game_id'], fixture_id)) \
            if tournament and tournament['status'] in (
                'ativo', 'partida_em_andamento') else None
        if attached is None or attached.rowcount < 1:
            # Torneio abandonado/encerrado enquanto criava: a partida
            # órfã aborta em vez de ficar ativa contando no teto.
            conn.execute(
                "UPDATE games SET status = 'aborted', winner = 'aborted', "
                "termination_reason = 'Torneio encerrado.' "
                "WHERE CAST(id AS TEXT) = ? "
                "AND CAST(status AS TEXT) = 'active'",
                (created['game_id'],))
            return jsonify({
                "error": "Este torneio já terminou.",
                "tournament": tournament_payload(conn, tournament)
                if tournament else None}), 409
        conn.execute(
            "UPDATE bot_tournaments SET last_activity_at = ?, "
            "status = 'partida_em_andamento', "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (_time.time(), tournament_id))
        summary = None
        if created['status'] != 'active':
            # Bot de brancas estourou pensando na criação: fecha o
            # confronto e progride na hora.
            summary = advance_tournament_for_game(conn, created['game_id'])
        tournament = load_tournament(conn, tournament_id)
        payload = tournament_payload(conn, tournament)
    return jsonify({
        "success": True, "game_id": created['game_id'],
        "player_color": player_color, "armagedom": armagedom,
        "game_over": created['status'] != 'active',
        "tournament": payload, "advance": summary,
    })


@tournament_bp.route('/tournaments/bots/<int:tournament_id>/abandon',
                     methods=['POST'])
@rate_limit(max_requests=TOURNAMENT_ABANDON_RATE_LIMIT, window_seconds=60)
def tournament_abandon(tournament_id):
    """Abandona o torneio: desiste da partida em andamento primeiro
    (liquida a derrota normalmente), depois encerra sem prêmio e sem
    revelar resultados ocultos."""
    username, error = _username_or_401()
    if error:
        return error
    data = _json_dict(request.get_json(silent=True))
    if data.get('confirm') is not True:
        return jsonify({
            "error": "Confirme o abandono do torneio."}), 400
    with get_db() as conn:
        tournament = _owned_tournament_or_404(conn, tournament_id, username)
        if not tournament:
            return jsonify({"error": "Torneio não encontrado."}), 404
        if tournament['status'] not in ('ativo', 'partida_em_andamento'):
            return jsonify({
                "success": True,
                "tournament": tournament_payload(conn, tournament)})
        fixtures = load_fixtures(conn, tournament_id)
        active_game_id = next(
            (f['game_id'] for f in fixtures
             if f['status'] == 'jogando' and f['game_id']), None)
    if active_game_id:
        # Desistência pela rota de sempre (liquidação idêntica). A
        # chamada direta não dispara o after_request de avanço: quem
        # fecha o torneio é o abandono abaixo, sem prêmio.
        try:
            game_resign(active_game_id)
        except Exception:
            pass
    with get_db() as conn:
        begin_scoped_transaction(conn, f"tournament:{tournament_id}")
        tournament, _changed = abandon_tournament(
            conn, tournament_id, username)
        payload = tournament_payload(conn, tournament)
    return jsonify({"success": True, "tournament": payload})


@tournament_bp.route('/tournaments/bots/history', methods=['GET'])
@rate_limit(max_requests=TOURNAMENT_READ_RATE_LIMIT, window_seconds=60)
def tournament_history():
    """Histórico e contador de títulos do dono."""
    username, error = _username_or_401()
    if error:
        return error
    with get_db() as conn:
        rows = conn.execute(
            "SELECT t.id, t.name, t.format, t.size, t.time_control, "
            "t.status, t.player_placement, t.placement_label, "
            "t.prize_paid, t.created_at, t.finished_at, "
            "(SELECT name FROM bot_tournament_players p "
            " WHERE p.tournament_id = t.id AND p.slot = t.champion_slot) "
            "AS champion_name "
            "FROM bot_tournaments t WHERE CAST(t.owner AS TEXT) = ? "
            "AND CAST(t.status AS TEXT) NOT IN "
            "('ativo', 'partida_em_andamento') "
            "ORDER BY t.id DESC LIMIT 50", (username,)).fetchall()
        titles_row = conn.execute(
            "SELECT COUNT(*) AS total FROM bot_tournaments "
            "WHERE CAST(owner AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'encerrado' "
            "AND player_placement = 1", (username,)).fetchone()
    return jsonify({
        "success": True,
        "titles": _safe_int(titles_row['total'], 0) if titles_row else 0,
        "tournaments": [{
            'id': row['id'], 'name': row['name'], 'format': row['format'],
            'size': row['size'], 'time_control': row['time_control'],
            'status': row['status'],
            'placement': row['player_placement'],
            'placement_label': row['placement_label'] or '',
            'champion_name': _as_text(row['champion_name']),
            'prize_paid': _safe_int(row['prize_paid'], 0),
            'created_at': row['created_at'],
            'finished_at': row['finished_at'],
        } for row in rows],
    })
