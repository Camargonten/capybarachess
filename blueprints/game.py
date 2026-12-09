import time
import json
import hashlib
import random
import re
import secrets
import chess
import chess.pgn
from flask import Blueprint, jsonify, request, session
from core.db import begin_scoped_transaction, get_db, cleanup_ephemeral_sessions
from core.constants import CALIBRATION_ENABLED
from core.security import validate_fen
from core.security import (
    rate_limit, validate_uci_move, validate_fen, parse_bounded_integer,
    google_account_is_linked,
)
from core.engine import (
    check_fide_end_conditions, check_timeout_fide, claimable_draw_reason, mate_possible,
    get_bot_move_fide, BOT_MIN_THINK_SECONDS,
    categorize_time_control, apply_fide_rating_update, get_bot_strength_profile
)
from core.bot_identity import OFFICIAL_BOT_COUNTRIES, classic_bot_country
from core.constants import (
    BOT_SEALS, CLASSIC_BONUS_BOTS, CLASSIC_BOT_NUMBER_MAX, CLASSIC_MODES, MISSION_DEFINITIONS,
    TIME_CONTROLS, DEFAULT_TIME_CONTROL, SEAL_WINS_REQUIRED,
)
from core.rating import (
    settle_pvp_ratings, settle_bot_calibration, settle_bermuda_rating, settle_bermuda_pvp_rating,
    ensure_bermuda_profiles, describe_ratings, get_rating_summary
)

game_bp = Blueprint('game', __name__)

@game_bp.before_request
def validate_game_path_id():
    view_args = request.view_args or {}
    game_id = view_args.get('game_id')
    if game_id is not None and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', game_id) is None:
        return jsonify({"error": "ID de partida inválido."}), 400

def _guest_username() -> str:
    """Identidade de convidado presa ao cookie assinado, não a um nome digitado."""
    guest = session.get('guest_username')
    if not isinstance(guest, str) or not re.fullmatch(r'Convidado_[A-Za-z0-9_-]{12,32}', guest):
        guest = f"Convidado_{secrets.token_urlsafe(9)}"
        session['guest_username'] = guest
        session.permanent = True
    return guest


def resolve_game_actor(conn, supplied_username: str = '') -> str | None:
    authenticated_username = session.get('username')
    if authenticated_username:
        return authenticated_username
    guest = session.get('guest_username')
    if isinstance(guest, str) and re.fullmatch(r'Convidado_[A-Za-z0-9_-]{12,32}', guest):
        # O nome enviado pelo cliente é ignorado: só o cookie prova o convidado.
        return guest
    return None


def award_game_coins(conn, game_id: str, username: str, amount: int) -> int:
    """Paga moedas uma única vez por partida/jogador, em qualquer tipo de fim."""
    if not username or username.startswith(('Bot:', 'Convidado_')) or amount <= 0:
        return 0
    if _current_game_is_restored(conn):
        return 0
    inserted = conn.execute(
        "INSERT OR IGNORE INTO game_coin_awards (game_id, username, amount) VALUES (?, ?, ?)",
        (game_id, username, int(amount))
    )
    if inserted.rowcount != 1:
        return 0
    conn.execute("UPDATE users SET coins = coins + ? WHERE username = ?", (int(amount), username))
    return int(amount)


def award_bot_coins(conn, game_id: str, username: str, winner: str, player_is_white: bool, time_initial: int, time_increment: int) -> int:
    mode = categorize_time_control(time_initial, time_increment)
    table = {'bullet': {'win': 3, 'draw': 1}, 'blitz': {'win': 5, 'draw': 1}, 'rapid': {'win': 8, 'draw': 2}, 'custom': {'win': 5, 'draw': 1}}
    values = table.get(mode, table['blitz'])
    player_won = (winner == 'white' and player_is_white) or (winner == 'black' and not player_is_white)
    amount = values['win'] if player_won else values['draw'] if winner == 'draw' else 0
    return award_game_coins(conn, game_id, username, amount)


def award_pvp_coins(conn, game_id: str, white_user: str, black_user: str, winner: str, time_initial: int, time_increment: int, current_user: str = '') -> int:
    mode = categorize_time_control(time_initial, time_increment)
    table = {'bullet': {'win': 15, 'draw': 5}, 'blitz': {'win': 30, 'draw': 10}, 'rapid': {'win': 50, 'draw': 15}, 'custom': {'win': 25, 'draw': 5}}
    values = table.get(mode, table['blitz'])
    white_amount = values['win'] if winner == 'white' else values['draw'] if winner == 'draw' else 0
    black_amount = values['win'] if winner == 'black' else values['draw'] if winner == 'draw' else 0
    paid_white = award_game_coins(conn, game_id, white_user, white_amount)
    paid_black = award_game_coins(conn, game_id, black_user, black_amount)
    return paid_white if current_user == white_user else paid_black if current_user == black_user else 0


def _current_game_id() -> str:
    try:
        return str((request.view_args or {}).get('game_id') or '')
    except RuntimeError:
        return ''

def claim_result_settlement(conn, kind: str) -> bool:
    game_id = _current_game_id()
    if not game_id:
        return True
    inserted = conn.execute(
        "INSERT OR IGNORE INTO game_result_settlements (game_id, kind) VALUES (?, ?)",
        (game_id, kind)
    )
    return inserted.rowcount == 1


def update_pvp_rating_transaction(conn, white_user: str, black_user: str, winner: str):
    return settle_pvp_ratings(conn, _current_game_id(), white_user, black_user, winner)

def update_pvp_game_ratings(conn, white_user: str, black_user: str, winner: str):
    """Fim de partida entre jogadores: Rankeada atualiza o rating oficial; Bermuda, o rating Bermuda do ritmo."""
    game_id = _current_game_id()
    game = conn.execute("SELECT rated, classic_mode FROM games WHERE id = ?", (game_id,)).fetchone()
    if not game or not claim_result_settlement(conn, 'pvp_rating'):
        return 0
    if game['rated']:
        return update_pvp_rating_transaction(conn, white_user, black_user, winner)
    if game['classic_mode']:
        return settle_bermuda_pvp_rating(conn, game_id, game['classic_mode'], white_user, black_user, winner, CLASSIC_MODES)
    return 0

def parse_request_integer(data: dict, field: str, default: int) -> int | None:
    value = data.get(field, default)
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return None

def board_from_game_state(fen: str, history: list[dict]) -> chess.Board:
    board = chess.Board()
    try:
        for item in history:
            move = chess.Move.from_uci(item['uci'])
            if move not in board.legal_moves:
                raise ValueError('Histórico contém lance ilegal.')
            board.push(move)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('Histórico de lances inválido; não é possível validar regras dependentes de repetição.') from error

    if board.fen() != fen:
        raise ValueError('Histórico de lances não corresponde à posição atual.')
    return board

def _current_game_is_restored(conn) -> bool:
    """Partidas restauradas do navegador (após perda de dados) não alteram rating, moedas, missões nem selos."""
    game_id = _current_game_id()
    if not game_id:
        return False
    row = conn.execute("SELECT restored, assisted FROM games WHERE id = ?", (game_id,)).fetchone()
    return bool(row and (row['restored'] or row['assisted']))


def update_initial_calibration_result(
    conn, game_type: str, white_user: str, black_user: str, bot_number: int,
    bot_rating: int, winner: str
) -> tuple[int, int | None]:
    if not CALIBRATION_ENABLED or _current_game_is_restored(conn) or not claim_result_settlement(conn, 'bot_calibration'):
        return 0, None
    return settle_bot_calibration(
        conn, _current_game_id(), game_type, white_user, black_user, bot_number, bot_rating, winner
    )

def update_classic_rating_result(
    conn, game_type: str, classic_mode: str, classic_bot_number: int,
    bot_rating: int, white_user: str, black_user: str, winner: str
) -> int:
    if _current_game_is_restored(conn) or not claim_result_settlement(conn, 'classic_rating'):
        return 0
    return settle_bermuda_rating(
        conn, _current_game_id(), game_type, classic_mode, classic_bot_number, bot_rating,
        white_user, black_user, winner, CLASSIC_MODES
    )

def update_missions_progress(
    conn, username: str, mode: str, bot_rating: int, result: str,
    player_color: str, termination_status: str, history: list[dict]
) -> list[int]:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO missions (username, mission_id) VALUES (?, ?)",
        [(username, mission[0]) for mission in MISSION_DEFINITIONS]
    )
    p_row = cursor.execute("SELECT rating FROM classic_profiles WHERE username = ? AND mode = ?", (username, mode)).fetchone()
    profile_rating = p_row['rating'] if p_row else 1200
    player_turn = 'w' if player_color == 'white' else 'b'
    player_moves = [move for move in history if move.get('turn') == player_turn]
    player_san = [move.get('san', '') for move in player_moves]
    captures = sum('x' in san for san in player_san)
    is_win = result == 'win'
    events = {
        'games': 1,
        'wins': int(is_win),
        'wins_blitz': int(is_win and mode == 'blitz'),
        'wins_bullet': int(is_win and mode == 'bullet'),
        'wins_rapid': int(is_win and mode == 'rapid'),
        'wins_black': int(is_win and player_color == 'black'),
        'wins_white': int(is_win and player_color == 'white'),
        'upset_wins': int(is_win and bot_rating >= profile_rating + 200),
        'games_blitz': int(mode == 'blitz'),
        'games_rapid': int(mode == 'rapid'),
        'draws': int(result == 'draw'),
        'wins_1000': int(is_win and bot_rating >= 1000),
        'wins_1500': int(is_win and bot_rating >= 1500),
        'checkmate_wins': int(is_win and termination_status == 'checkmate'),
        'quick_wins': int(is_win and len(player_moves) <= 20),
        'promotion_games': int(any(len(move.get('uci', '')) == 5 for move in player_moves)),
        'capture_rich_games': int(captures >= 5),
        'castling_games': int(any(san.startswith('O-O') for san in player_san)),
        'check_games': int(sum(san.endswith(('+', '#')) for san in player_san) >= 3),
        'wins_2000': int(is_win and bot_rating >= 2000),
        'no_capture_wins': int(is_win and captures == 0),
        'black_wins_2000': int(is_win and player_color == 'black' and bot_rating >= 2000),
    }
    progress_rows = cursor.execute(
        "SELECT mission_id, progress, completed FROM missions WHERE username = ?",
        (username,)
    ).fetchall()
    progress_by_id = {row['mission_id']: row for row in progress_rows}
    newly_completed = []
    for mission_id, _title, target, _reward, _difficulty, event_key in MISSION_DEFINITIONS:
        current = progress_by_id.get(mission_id)
        if not current or current['completed'] or not events.get(event_key, 0):
            continue
        progress = min(target, current['progress'] + events.get(event_key, 0))
        completed = int(progress >= target)
        cursor.execute(
            "UPDATE missions SET progress = ?, completed = ? WHERE username = ? AND mission_id = ?",
            (progress, completed, username, mission_id)
        )
        if completed:
            newly_completed.append(mission_id)
            # Registro de onde cada missão foi conquistada (aparece na lista de missões).
            cursor.execute("INSERT INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, ?)", (username, mission_id, _current_game_id() or None))
    return newly_completed

def award_bot_seal_if_earned(conn, username: str, seal: str) -> bool:
    """Selo de um bot oficial: só depois de vencê-lo SEAL_WINS_REQUIRED vezes (conta as partidas encerradas no servidor)."""
    if not seal:
        return False
    wins = conn.execute(
        """SELECT COUNT(*) AS n FROM games
           WHERE game_type = 'bot' AND bot_seal = ? AND COALESCE(restored, 0) = 0
             AND status NOT IN ('waiting', 'active', 'pending', 'aborted')
             AND ((white_user = ? AND winner = 'white') OR (black_user = ? AND winner = 'black'))""",
        (seal, username, username)
    ).fetchone()['n']
    if wins < SEAL_WINS_REQUIRED:
        return False
    return conn.execute("INSERT OR IGNORE INTO achievements (username, seal) VALUES (?, ?)", (username, seal)).rowcount == 1


def update_bot_missions_for_result(
    conn, game_type: str, white_user: str, black_user: str, bot_rating: int,
    time_initial: int, time_increment: int, winner: str, termination_status: str,
    history: list[dict]
) -> list[int]:
    if game_type != 'bot' or not winner or _current_game_is_restored(conn) or not claim_result_settlement(conn, 'bot_missions'):
        return []

    bot_is_white = bool(white_user and white_user.startswith('Bot:'))
    player_user = black_user if bot_is_white else white_user
    if not player_user or player_user.startswith('Bot:'):
        return []

    player_color = 'black' if bot_is_white else 'white'
    player_won = (winner == 'white' and player_color == 'white') or (winner == 'black' and player_color == 'black')
    result = 'win' if player_won else ('draw' if winner == 'draw' else 'loss')
    mode = categorize_time_control(time_initial, time_increment)
    if mode == 'custom':
        mode = 'blitz'
    return update_missions_progress(
        conn, player_user, mode, bot_rating, result, player_color,
        termination_status, history
    )

@game_bp.route('/game/create', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_create():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or _guest_username()

    mode = data.get('mode', 'bot')
    color_choice = data.get('color', 'random')
    time_control = data.get('time_control', '180,2')
    bot_number = parse_request_integer(data, 'bot_number', 1)
    bot_rating = parse_request_integer(data, 'bot_rating', 500)
    rated_value = data.get('rated', True)

    if not isinstance(mode, str) or mode not in {'bot', 'pvp'}:
        return jsonify({"error": "Modo de partida inválido."}), 400
    if not isinstance(color_choice, str) or color_choice not in {'white', 'black', 'random'}:
        return jsonify({"error": "Cor inválida."}), 400
    if bot_number is None or not 1 <= bot_number <= CLASSIC_BOT_NUMBER_MAX:
        return jsonify({"error": "Número do bot inválido."}), 400
    if bot_rating is None or not 200 <= bot_rating <= 3000:  # bots do modo Bermuda podem cair abaixo de 500
        return jsonify({"error": "Rating do bot deve estar entre 200 e 3000 Elo."}), 400
    if not isinstance(rated_value, bool):
        return jsonify({"error": "A opção de rating deve ser booleana."}), 400
    rated = int(rated_value)
    bermuda_value = data.get('bermuda', False)
    if not isinstance(bermuda_value, bool):
        return jsonify({"error": "A opção Bermuda deve ser booleana."}), 400
    if bermuda_value and mode == 'pvp':
        rated = 0  # partida Bermuda vale no rating Bermuda, nunca no rating oficial

    if mode == 'pvp':
        color_choice = 'random'  # online ninguém escolhe cor: sorteio sempre
        authenticated_username = session.get('username')
        if not authenticated_username:
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 401
        with get_db() as conn:
            if not google_account_is_linked(conn, authenticated_username):
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        username = authenticated_username

    if time_control == 'random':
        time_control = random.choice(tuple(TIME_CONTROLS))
    if not isinstance(time_control, str) or time_control not in TIME_CONTROLS:
        return jsonify({"error": "Controle de tempo inválido."}), 400

    if mode == 'pvp' and (rated or bermuda_value):
        authenticated_username = session.get('username')
        if not authenticated_username:
            return jsonify({"error": "Entre na sua conta antes do modo ranqueado."}), 401
        with get_db() as conn:
            user = conn.execute(
                "SELECT calibrated FROM users WHERE username = ?",
                (authenticated_username,)
            ).fetchone()
        if not user:
            return jsonify({"error": "Entre na sua conta antes do modo ranqueado ou Bermuda."}), 403

    authenticated_username = session.get('username')
    if mode == 'bot' and authenticated_username:
        with get_db() as conn:
            user = conn.execute(
                "SELECT calibrated FROM users WHERE username = ?",
                (authenticated_username,)
            ).fetchone()

    time_initial, time_increment = (int(part) for part in time_control.split(',', 1))

    pvp_classic_mode = ''
    if mode == 'pvp' and bermuda_value:
        pvp_classic_mode = categorize_time_control(time_initial, time_increment)
        if pvp_classic_mode not in CLASSIC_MODES:
            return jsonify({"error": "Este ritmo não vale para o rating Bermuda. Use Bullet, Blitz ou Rápida."}), 400

    game_id = secrets.token_urlsafe(12)

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        active_count = conn.execute(
            "SELECT COUNT(*) AS n FROM games WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
            (username, username)
        ).fetchone()['n']
        if active_count >= 3:
            return jsonify({"error": "Conclua uma das suas partidas ativas antes de criar outra."}), 409
        cursor = conn.cursor()
        if mode == 'bot':
            bot_names = {1: "Capivarão", 2: "Pirata", 3: "Marinheiro", 4: "Governador", 5: "Imperador",
                         6: "Pedro", 7: "Dill", 8: "Erick", 9: "Anonimus", 10: "Camargo", 11: "Fish", 12: "Rafachess"}
            bot_seals = {1: "C", 2: "P", 3: "M", 4: "G", 5: "I", 6: "NM", 7: "FM", 8: "IM", 9: "GM", 10: "SP", 11: "ST", 12: "RF"}
            classic_mode = str(data.get('classic_mode', ''))
            classic_opponent = None
            bonus_index = bot_number - 701
            if 0 <= bonus_index < len(CLASSIC_BONUS_BOTS) and not classic_mode:
                # Bots extras: podem ser desafiados na aba Bots, mas não calibram nem dão selo.
                bonus_name, bot_rating = CLASSIC_BONUS_BOTS[bonus_index]
                bot_name = f"Bot: {bonus_name}"
                seal = ''
                opponent_country = classic_bot_country(bot_number)
            elif classic_mode or bot_number > 12:
                if classic_mode not in CLASSIC_MODES or categorize_time_control(time_initial, time_increment) != classic_mode:
                    return jsonify({"error": "Adversário clássico inválido para este ritmo."}), 400
                name_language = data.get('language', 'pt')
                name_column = f"name_{name_language}" if name_language in {'pt', 'en', 'es', 'fr'} else 'name_pt'
                classic_opponent = cursor.execute(
                    f"SELECT rating, {name_column} AS bot_name FROM classic_bots WHERE username = ? AND mode = ? AND bot_number = ?",
                    (username, classic_mode, bot_number)
                ).fetchone()
                if not classic_opponent:
                    return jsonify({"error": "O bot clássico não pertence ao seu catálogo de rating."}), 404
                bot_rating = classic_opponent['rating']
                bot_name = f"Bot: {classic_opponent['bot_name']}"
                seal = ''
                opponent_country = classic_bot_country(bot_number)
            else:
                official_ratings = {1: 500, 2: 1000, 3: 1500, 4: 2100, 5: 2150, 6: 2300,
                                    7: 2400, 8: 2500, 9: 2700, 10: 2850, 11: 3000, 12: 1900}
                if bot_rating != official_ratings.get(bot_number):
                    # Slider de força alterado: partida personalizada, sem selo nem identidade oficial.
                    bot_name = f"Bot: Personalizado {bot_rating}"
                    seal = ''
                    bot_number = 0
                    opponent_country = ''
                else:
                    bot_name = f"Bot: {bot_names.get(bot_number, f'Capy_{bot_rating}')}"
                    seal = bot_seals.get(bot_number, "C")
                    opponent_country = OFFICIAL_BOT_COUNTRIES.get(bot_number, '')

            assigned_color = color_choice
            if assigned_color == 'random':
                assigned_color = random.choice(['white', 'black'])

            if assigned_color == 'white':
                white_user = username
                black_user = bot_name
            else:
                white_user = bot_name
                black_user = username

            board = chess.Board()
            history = []
            turn = 'w'
            status = 'active'
            last_move_time = time.time()

            if white_user == bot_name:
                try:
                    bot_uci, _ = get_bot_move_fide(board, bot_rating, remaining_time=float(time_initial))
                except Exception:
                    bot_uci, think_ms = random.choice(list(board.legal_moves)).uci(), 1
                if bot_uci:
                    bot_move_obj = chess.Move.from_uci(bot_uci)
                    san = board.san(bot_move_obj)
                    board.push(bot_move_obj)
                    history.append({"uci": bot_uci, "san": san, "turn": 'w'})
                    turn = 'b'
                    last_move_time = time.time()

            cursor.execute('''
                INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,
                                  time_initial, time_increment, white_time, black_time, last_move_time,
                                                                    fen, history, turn, status, bot_number, bot_rating, bot_seal,
                                                                    classic_mode, classic_bot_number, rated)
                                VALUES (?, ?, ?, ?, ?, 'bot', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (game_id, white_user, black_user, username, color_choice, time_initial, time_increment,
                  float(time_initial), float(time_initial), last_move_time, board.fen(),
                                    json.dumps(history), turn, status, bot_number, bot_rating, seal,
                                    classic_mode if classic_opponent else '', bot_number if classic_opponent else 0, rated))

            return jsonify({
                "success": True,
                "game_id": game_id,
                "game_type": "bot",
                "time_initial": time_initial,
                "bot_number": bot_number,
                "bot_rating": bot_rating,
                "bot_strength_level": get_bot_strength_profile(bot_rating)['level'],
                "bot_seal": seal,
                "opponent_country": opponent_country,
                "classic_mode": classic_mode if classic_opponent else '',
                "white_user": white_user,
                "black_user": black_user,
                "player_color": assigned_color,
                "fen": board.fen(),
                "history": history,
                "turn": turn,
                "status": status,
                "white_time": float(time_initial),
                "black_time": float(time_initial),
                "time_increment": time_increment
            })
        else:
            white_user = None
            black_user = None
            if color_choice == 'white':
                white_user = username
            elif color_choice == 'black':
                black_user = username

            cursor.execute('''
                INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,
                                  time_initial, time_increment, white_time, black_time, last_move_time,
                                  fen, history, turn, status, rated, classic_mode)
                VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, NULL, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'waiting', ?, ?)
            ''', (game_id, white_user, black_user, username, color_choice, time_initial, time_increment,
                  float(time_initial), float(time_initial), rated, pvp_classic_mode))
            if pvp_classic_mode:
                ensure_bermuda_profiles(conn, username, CLASSIC_MODES)

            challenge_url = f"{request.host_url}?join={game_id}"
            return jsonify({
                "success": True,
                "game_id": game_id,
                "status": "waiting",
                "creator": username,
                "color_choice": color_choice,
                "challenge_url": challenge_url,
                "rating_kind": "ranked" if rated else ("bermuda" if pvp_classic_mode else "friendly")
            })

@game_bp.route('/game/<game_id>/join', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_join(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        row = conn.execute("SELECT id, white_user, black_user, creator_user, creator_color, status, rated, game_type, classic_mode, created_at FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        if row['status'] == 'waiting':
            expired = conn.execute(
                "SELECT 1 FROM games WHERE id = ? AND created_at < datetime('now', '-1 day')", (game_id,)
            ).fetchone()
            if expired:
                conn.execute("UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Desafio expirado.' WHERE id = ? AND status = 'waiting'", (game_id,))
                return jsonify({"error": "Este desafio expirou. Crie um novo link."}), 410
        if row['game_type'] == 'pvp':
            authenticated_username = session.get('username')
            if not authenticated_username:
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 401
            if not google_account_is_linked(conn, authenticated_username):
                return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        username = resolve_game_actor(conn, supplied_username) or _guest_username()

        white_user = row['white_user']
        black_user = row['black_user']
        creator_user = row['creator_user']
        creator_color = row['creator_color']
        status = row['status']
        if row['rated'] or (row['game_type'] == 'pvp' and row['classic_mode']):
            user = conn.execute("SELECT calibrated FROM users WHERE username = ?", (username,)).fetchone()
            if not user:
                return jsonify({"error": "Entre na sua conta antes de entrar em uma partida ranqueada ou Bermuda."}), 403

        if row['classic_mode'] and row['game_type'] == 'pvp' and status == 'waiting':
            ensure_bermuda_profiles(conn, username, CLASSIC_MODES)

        if status == 'active':
            player_color = 'white' if white_user == username else ('black' if black_user == username else 'spectator')
            return jsonify({"success": True, "already_joined": True, "player_color": player_color})

        if status != 'waiting':
            return jsonify({"error": "Esta partida já terminou ou foi cancelada."}), 400

        if username == creator_user:
            return jsonify({"success": True, "waiting": True, "player_color": creator_color if creator_color in ('white', 'black') else None})

        if creator_color == 'white':
            white_user = creator_user
            black_user = username
        elif creator_color == 'black':
            black_user = creator_user
            white_user = username
        else:
            if random.random() < 0.5:
                white_user = creator_user
                black_user = username
            else:
                white_user = username
                black_user = creator_user

        now = time.time()
        joined = conn.execute("""
            UPDATE games SET white_user = ?, black_user = ?, status = 'active', last_move_time = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'waiting'
        """, (white_user, black_user, now, game_id))
        if joined.rowcount != 1:
            return jsonify({"error": "Esta partida não está mais aguardando jogador."}), 409

    my_color = 'white' if white_user == username else 'black'
    return jsonify({
        "success": True,
        "game_id": game_id,
        "white_user": white_user,
        "black_user": black_user,
        "player_color": my_color,
        "status": "active"
    })

@game_bp.route('/matchmaking/ranked/join', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def ranked_queue_join():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para buscar uma partida ranqueada."}), 401

    data = request.get_json(silent=True) or {}
    time_control = str(data.get('time_control', DEFAULT_TIME_CONTROL))
    controls = TIME_CONTROLS
    if time_control not in controls:
        return jsonify({"error": "Controle de tempo inválido."}), 400

    min_offset = parse_bounded_integer(data.get('min_offset', -100), -100000, 200)
    max_offset = parse_bounded_integer(data.get('max_offset', 200), -300, 100000)
    if min_offset is None or max_offset is None or max_offset < min_offset:
        return jsonify({"error": "Faixa de rating inválida."}), 400
    # -9999 ou menos = infinito para baixo; 9999 ou mais = infinito para cima.
    open_below = min_offset <= -9999
    open_above = max_offset >= 9999

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT rating, calibrated, google_sub FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        if not user['google_sub']:
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403

        # Entrar no online encerra automaticamente qualquer partida anterior
        # (bot/Bermuda aborta; PvP conta como desistência de quem entrou na fila).
        active_games = conn.execute("""
            SELECT * FROM games
            WHERE status IN ('active', 'waiting') AND (white_user = ? OR black_user = ?)
        """, (username, username)).fetchall()
        for old_game in active_games:
            if old_game['status'] == 'waiting' or old_game['game_type'] == 'bot':
                conn.execute("""
                    UPDATE games SET status = 'aborted', winner = 'aborted',
                                     termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                                     updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status IN ('active', 'waiting')
                """, (old_game['id'],))
            else:
                winner = 'black' if old_game['white_user'] == username else 'white'
                conn.execute("""
                    UPDATE games SET status = 'resigned', winner = ?,
                                     termination_reason = 'Desistência automática ao entrar em outra partida online.',
                                     updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status = 'active'
                """, (winner, old_game['id']))
                if old_game['rated']:
                    settle_pvp_ratings(conn, old_game['id'], old_game['white_user'], old_game['black_user'], winner)
                elif old_game['classic_mode']:
                    settle_bermuda_pvp_rating(conn, old_game['id'], old_game['classic_mode'],
                                              old_game['white_user'], old_game['black_user'], winner, CLASSIC_MODES)
                award_pvp_coins(conn, old_game['id'], old_game['white_user'], old_game['black_user'], winner,
                                old_game['time_initial'], old_game['time_increment'], username)

        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
        """, (username,))
        cleanup_ephemeral_sessions(conn, username)
        minimum_rating = 0 if open_below else max(0, user['rating'] + min_offset)
        maximum_rating = (
            2147483647 if open_above else max(0, user['rating'] + max_offset)
        )
        existing_queue = conn.execute(
            "SELECT status, time_control, game_id, min_rating, max_rating FROM ranked_queue WHERE username = ?",
            (username,)
        ).fetchone()
        if (
            existing_queue
            and existing_queue['status'] == 'waiting'
            and existing_queue['time_control'] == time_control
            and existing_queue['min_rating'] == minimum_rating
            and existing_queue['max_rating'] == maximum_rating
        ):
            conn.execute("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?", (username,))
            return jsonify({"success": True, "status": "queued", "rating": user['rating']})
        conn.execute("DELETE FROM ranked_queue WHERE username = ?", (username,))

        candidate_order = (
            "q.queued_at ASC"
            if (open_above or open_below)
            else "ABS(q.rating - ?), q.queued_at ASC"
        )
        candidate_params = (
            time_control, username, minimum_rating, maximum_rating,
            user['rating'], user['rating']
        )
        if not (open_above or open_below):
            candidate_params += (user['rating'],)

        candidates = conn.execute(f"""
            SELECT q.username, q.rating, q.queued_at
            FROM ranked_queue q
            JOIN users u ON u.username = q.username
            JOIN user_presence p ON p.username = q.username
            WHERE q.status = 'waiting' AND q.time_control = ? AND q.username != ?
              AND q.rating BETWEEN ? AND ?
              AND q.min_rating <= ? AND q.max_rating >= ?
               AND p.last_seen_at >= datetime('now', '-120 seconds')
              AND COALESCE(q.heartbeat_at, q.queued_at) >= datetime('now', '-90 seconds')
              AND NOT EXISTS (
                  SELECT 1 FROM games g WHERE g.status = 'active' AND g.game_type = 'pvp'
                    AND (g.white_user = q.username OR g.black_user = q.username)
              )
            ORDER BY {candidate_order}
        """, candidate_params).fetchall()
        opponent = candidates[0] if candidates else None

        if not opponent:
            conn.execute("""
                INSERT INTO ranked_queue (
                    username, rating, min_rating, max_rating, time_control, status, game_id, queued_at, heartbeat_at
                ) VALUES (?, ?, ?, ?, ?, 'waiting', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (username, user['rating'], minimum_rating, maximum_rating, time_control))
            return jsonify({"success": True, "status": "queued", "rating": user['rating']})

        conn.execute("""
            UPDATE games SET status = 'aborted', winner = 'aborted',
                             termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                             updated_at = CURRENT_TIMESTAMP
            WHERE status IN ('active', 'waiting') AND game_type = 'bot'
              AND (white_user = ? OR black_user = ?)
        """, (opponent['username'], opponent['username']))
        time_initial, time_increment = controls[time_control]
        game_id = secrets.token_urlsafe(12)
        white_user, black_user = (username, opponent['username']) if random.random() < 0.5 else (opponent['username'], username)
        creator_color = 'white' if white_user == username else 'black'
        conn.execute("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated
            ) VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?,
                      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'active', 1)
        """, (
            game_id, white_user, black_user, username, creator_color,
            time_initial, time_increment, float(time_initial), float(time_initial), time.time()
        ))
        conn.execute(
            "UPDATE ranked_queue SET status = 'matched', game_id = ? WHERE username = ?",
            (game_id, opponent['username'])
        )
        conn.execute("""
            INSERT INTO ranked_queue (
                username, rating, min_rating, max_rating, time_control, status, game_id, queued_at
            ) VALUES (?, ?, ?, ?, ?, 'matched', ?, CURRENT_TIMESTAMP)
        """, (username, user['rating'], minimum_rating, maximum_rating, time_control, game_id))

    return jsonify({"success": True, "status": "matched", "game_id": game_id})

@game_bp.route('/matchmaking/ranked/status', methods=['GET'])
@rate_limit(max_requests=90, window_seconds=60)
def ranked_queue_status():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
        """, (username,))
        conn.execute("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP WHERE username = ? AND status = 'waiting'", (username,))
        cleanup_ephemeral_sessions(conn, username)
        queued = conn.execute(
            "SELECT status, game_id, time_control, "
            "CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds "
            "FROM ranked_queue WHERE username = ?",
            (username,)
        ).fetchone()
        if not queued:
            return jsonify({"status": "idle"})
        if queued['status'] == 'matched' and queued['game_id']:
            game = conn.execute("SELECT status FROM games WHERE id = ?", (queued['game_id'],)).fetchone()
            if game and game['status'] == 'active':
                return jsonify({"status": "matched", "game_id": queued['game_id']})
            conn.execute("DELETE FROM ranked_queue WHERE game_id = ?", (queued['game_id'],))
            return jsonify({"status": "idle"})
        if queued['status'] == 'waiting':
            conn.execute("UPDATE ranked_queue SET heartbeat_at = CURRENT_TIMESTAMP WHERE username = ? AND status = 'waiting'", (username,))
            matched_game = rematch_waiting_player(conn, username)
            if matched_game:
                return jsonify({"status": "matched", "game_id": matched_game})
        waiting = conn.execute(
            "SELECT COUNT(*) AS n FROM ranked_queue WHERE status = 'waiting' AND time_control = ?",
            (queued['time_control'],)).fetchone()['n']
        return jsonify({"status": queued['status'],
                        "queued_seconds": max(0, queued['queued_seconds'] or 0),
                        "waiting_players": waiting})

def rematch_waiting_player(conn, username):
    """Re-search on every status poll, so two players already waiting find each other."""
    me = conn.execute(
        "SELECT rating, min_rating, max_rating, time_control, status, "
        "CAST((julianday('now') - julianday(queued_at)) * 86400 AS INTEGER) AS queued_seconds "
        "FROM ranked_queue WHERE username = ?",
        (username,)
    ).fetchone()
    if not me or me['status'] != 'waiting':
        return None
    conn.execute("""
        INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
        ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
    """, (username,))
    expand_time_control = (me['queued_seconds'] or 0) >= 10
    opponent = conn.execute(f"""
        SELECT q.username, q.time_control FROM ranked_queue q
        JOIN users u ON u.username = q.username
        JOIN user_presence p ON p.username = q.username
        WHERE q.status = 'waiting' {'AND q.time_control = ?' if not expand_time_control else ''} AND q.username != ?
          AND q.rating BETWEEN ? AND ?
          AND q.min_rating <= ? AND q.max_rating >= ?
           AND p.last_seen_at >= datetime('now', '-120 seconds')
          AND COALESCE(q.heartbeat_at, q.queued_at) >= datetime('now', '-90 seconds')
          AND NOT EXISTS (
              SELECT 1 FROM games g WHERE g.status = 'active' AND g.game_type = 'pvp'
                AND (g.white_user = q.username OR g.black_user = q.username)
          )
        ORDER BY ABS(q.rating - ?), q.queued_at ASC LIMIT 1
    """, ((me['time_control'],) if not expand_time_control else ()) + (username, me['min_rating'], me['max_rating'],
          me['rating'], me['rating'], me['rating'])).fetchone()
    if not opponent:
        return None
    time_initial, time_increment = TIME_CONTROLS.get(opponent['time_control'] or me['time_control'], TIME_CONTROLS[DEFAULT_TIME_CONTROL])
    game_id = secrets.token_urlsafe(12)
    # The atomic UPDATE claims both rows; if another request already matched one, nothing changes.
    claimed = conn.execute(
        "UPDATE ranked_queue SET status = 'matched', game_id = ? WHERE username IN (?, ?) AND status = 'waiting'",
        (game_id, username, opponent['username'])
    )
    if claimed.rowcount != 2:
        conn.rollback()
        return None
    conn.execute("""
        UPDATE games SET status = 'aborted', winner = 'aborted',
                         termination_reason = 'Partida encerrada automaticamente ao entrar no online.',
                         updated_at = CURRENT_TIMESTAMP
        WHERE status IN ('active', 'waiting') AND game_type = 'bot'
          AND (white_user IN (?, ?) OR black_user IN (?, ?))
    """, (username, opponent['username'], username, opponent['username']))
    white_user, black_user = (username, opponent['username']) if random.random() < 0.5 else (opponent['username'], username)
    conn.execute("""
        INSERT INTO games (
            id, white_user, black_user, creator_user, creator_color, game_type,
            time_initial, time_increment, white_time, black_time, last_move_time,
            fen, history, turn, status, rated
        ) VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?,
                  'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'active', 1)
    """, (
        game_id, white_user, black_user, username, 'white' if white_user == username else 'black',
        time_initial, time_increment, float(time_initial), float(time_initial), time.time()
    ))
    return game_id


@game_bp.route('/matchmaking/ranked/leave', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def ranked_queue_leave():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("DELETE FROM ranked_queue WHERE username = ? AND status = 'waiting'", (username,))
    return jsonify({"success": True})

FIRST_MOVE_LIMIT_SECONDS = 20

# Tolerância de rede: só dá bandeira quando o tempo estourou por MAIS que isto. O relógio do servidor
# começa quando ele termina de calcular, mas o jogador só vê a posição depois da viagem da resposta;
# sem folga, quem jogava com ~1 s no relógio perdia por latência mesmo tendo lançado o lance a tempo.
# O tempo é descontado normalmente (nunca fica negativo) e o incremento é somado depois.
MOVE_LAG_GRACE_SECONDS = 0.5
# O relógio do servidor também conta a ida e a volta da internet. O app mede quanto tempo a pessoa levou de verdade
# (client_elapsed_ms) e o servidor devolve a diferença, no máximo 1 s por lance, para não beneficiar quem manipular o aparelho (teto de 250 ms na beta).
LAG_COMPENSATION_MAX_SECONDS = 0.25


def apply_lag_compensation(server_elapsed: float, client_elapsed_ms) -> float:
    client_elapsed = parse_bounded_integer(client_elapsed_ms, 0, 3_600_000)
    if client_elapsed is None:
        return server_elapsed
    credit = min(max(0.0, server_elapsed - client_elapsed / 1000.0), LAG_COMPENSATION_MAX_SECONDS)
    return server_elapsed - credit

def clock_expired(remaining: float) -> bool:
    return remaining <= -MOVE_LAG_GRACE_SECONDS

def first_move_seconds_left(history: list[dict], turn: str, last_move_time, status: str):
    """Seconds left for the side to move to play its first move, or None if not applicable."""
    if status != 'active' or not last_move_time or turn not in ('w', 'b'):
        return None
    if any(item.get('turn') == turn for item in history):
        return None
    return FIRST_MOVE_LIMIT_SECONDS - max(0.0, time.time() - float(last_move_time))

def auto_abort_idle_game(conn, game_id: str, history: list[dict], turn: str, last_move_time, status: str) -> bool:
    """Abort (rating-neutral, not counted in the daily limit) when a first move takes over 20s."""
    left = first_move_seconds_left(history, turn, last_move_time, status)
    if left is None or left > 0:
        return False
    cursor = conn.execute("""
        UPDATE games SET status = 'aborted', winner = 'aborted',
            termination_reason = 'Partida abortada automaticamente: primeiro lance não feito em 20 segundos.',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status = 'active'
    """, (game_id,))
    conn.execute("DELETE FROM ranked_queue WHERE game_id = ?", (game_id,))
    return cursor.rowcount > 0

@game_bp.route('/game/<game_id>/abort', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def game_abort(game_id):
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para abortar uma partida."}), 401
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        row = conn.execute(
            "SELECT white_user, black_user, creator_user, status, history FROM games WHERE id = ?",
            (game_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        if username not in (row['white_user'], row['black_user'], row['creator_user']):
            return jsonify({"error": "Você não participa desta partida."}), 403
        if row['status'] not in ('active', 'waiting'):
            return jsonify({"error": "Esta partida já foi encerrada."}), 409
        my_turn_letter = 'w' if username == row['white_user'] else ('b' if username == row['black_user'] else None)
        if my_turn_letter and any(
            item.get('turn') == my_turn_letter for item in json.loads(row['history'] or '[]')
        ):
            return jsonify({"error": "Não é possível abortar depois de fazer um lance."}), 409

        used = conn.execute("""
            SELECT COUNT(*) AS used FROM game_aborts
            WHERE username = ? AND aborted_at >= datetime('now', '-24 hours')
        """, (username,)).fetchone()['used']
        if used >= 7:
            return jsonify({"error": "Você já usou os 7 abortos das últimas 24 horas."}), 429

        conn.execute(
            "INSERT INTO game_aborts (game_id, username) VALUES (?, ?)",
            (game_id, username)
        )
        conn.execute("""
            UPDATE games SET status = 'aborted', winner = 'aborted',
                termination_reason = 'Partida abortada por um participante.',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status IN ('active', 'waiting')
        """, (game_id,))
        conn.execute("DELETE FROM ranked_queue WHERE game_id = ?", (game_id,))
        remaining = 6 - used

    return jsonify({
        "success": True,
        "status": "aborted",
        "remaining": remaining,
        "reason": "Partida abortada."
    })

@game_bp.route('/game/<game_id>/rematch', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def request_rematch(game_id):
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para solicitar uma revanche."}), 401
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        game = conn.execute(
            "SELECT white_user, black_user, game_type, status FROM games WHERE id = ?",
            (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if game['game_type'] != 'pvp' or game['status'] in ('active', 'waiting'):
            return jsonify({"error": "A revanche só está disponível após uma partida online encerrada."}), 409
        if username not in (game['white_user'], game['black_user']):
            return jsonify({"error": "Você não participou desta partida."}), 403

        opponent = game['black_user'] if username == game['white_user'] else game['white_user']
        if not opponent:
            return jsonify({"error": "Não foi possível identificar o adversário."}), 409
        existing = conn.execute(
            "SELECT id, status FROM rematch_requests WHERE game_id = ? AND requester = ?",
            (game_id, username)
        ).fetchone()
        if existing and existing['status'] == 'pending':
            return jsonify({"success": True, "status": "pending", "message": "Aguardando resposta do adversário."})
        if existing:
            conn.execute("""
                UPDATE rematch_requests SET opponent = ?, status = 'pending',
                    new_game_id = NULL, created_at = CURRENT_TIMESTAMP, responded_at = NULL
                WHERE id = ?
            """, (opponent, existing['id']))
        else:
            conn.execute("""
                INSERT INTO rematch_requests (game_id, requester, opponent)
                VALUES (?, ?, ?)
            """, (game_id, username, opponent))

    return jsonify({"success": True, "status": "pending", "message": "Pedido de revanche enviado."})

@game_bp.route('/game/rematch/respond', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def respond_rematch():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para responder à revanche."}), 401
    data = request.get_json(silent=True) or {}
    request_id = parse_request_integer(data, 'request_id', -1)
    if request_id is None or request_id < 1 or not isinstance(data.get('accept'), bool):
        return jsonify({"error": "Resposta de revanche inválida."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"rematch:{request_id}")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        rematch = conn.execute("""
            SELECT rr.*, g.white_user, g.black_user, g.time_initial, g.time_increment,
                   g.game_type, g.status AS game_status
            FROM rematch_requests rr
            JOIN games g ON g.id = rr.game_id
            WHERE rr.id = ? AND rr.opponent = ? AND rr.status = 'pending'
              AND rr.created_at >= datetime('now', '-7 days')
        """, (request_id, username)).fetchone()
        if not rematch:
            return jsonify({"error": "Pedido de revanche não encontrado ou expirado."}), 404
        if rematch['game_type'] != 'pvp' or rematch['game_status'] in ('active', 'waiting'):
            return jsonify({"error": "A partida original ainda não foi encerrada."}), 409

        if not data['accept']:
            conn.execute(
                "UPDATE rematch_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP WHERE id = ?",
                (request_id,)
            )
            return jsonify({"success": True, "status": "declined"})

        game_id = secrets.token_urlsafe(12)
        white_user, black_user = ((rematch['white_user'], rematch['black_user']) if random.random() < 0.5
                                  else (rematch['black_user'], rematch['white_user']))
        # A revanche é casual para impedir que pedidos consentidos virem rating farm.
        conn.execute("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated
            ) VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?,
                      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
                      '[]', 'w', 'active', 0)
        """, (
            game_id, white_user, black_user, rematch['requester'], 'random',
            rematch['time_initial'], rematch['time_increment'],
            float(rematch['time_initial']), float(rematch['time_initial']), time.time()
        ))
        conn.execute(
            "UPDATE rematch_requests SET status = 'accepted', new_game_id = ?, responded_at = CURRENT_TIMESTAMP WHERE id = ?",
            (game_id, request_id)
        )

    return jsonify({"success": True, "status": "accepted", "game_id": game_id})

@game_bp.after_request
def attach_rating_summary(response):
    """Anexa o resultado de rating de quem está pedindo quando a partida já acabou."""
    try:
        if not response.is_json or response.status_code >= 500:
            return response
        game_id = (request.view_args or {}).get('game_id')
        if not game_id:
            return response
        payload = response.get_json(silent=True)
        if not isinstance(payload, dict):
            return response
        finished = bool(payload.get('game_over')) or payload.get('status') not in (None, 'active', 'waiting')
        if not finished:
            return response
        body = request.get_json(silent=True) if request.is_json else None
        username = session.get('username') or session.get('guest_username')
        username = str(username or '').strip()
        if not username:
            return response
        with get_db() as conn:
            row = conn.execute("SELECT classic_mode FROM games WHERE id = ?", (game_id,)).fetchone()
            prefer = 'bermuda' if row and row['classic_mode'] else 'online'
            summary = get_rating_summary(conn, game_id, username, prefer)
        if not summary:
            return response
        payload['rating_summary'] = summary
        payload['rating_change'] = summary['delta']
        payload['new_rating'] = summary['new_rating']
        response.set_data(json.dumps(payload))
    except Exception:
        pass
    return response

@game_bp.route('/game/active', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def game_active():
    """Partida ativa mais recente do jogador logado (para retomar após recarregar a página ou religar o servidor)."""
    username = session.get('username')
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, white_user, black_user, game_type, time_initial, time_increment, turn "
            "FROM games WHERE status = 'active' AND (white_user = ? OR black_user = ?) "
            "ORDER BY updated_at DESC, created_at DESC LIMIT 3",
            (username, username)
        ).fetchall()
    games = [{"game_id": r['id'],
              "opponent": r['black_user'] if r['white_user'] == username else r['white_user'],
              "game_type": r['game_type'], "time_initial": r['time_initial'],
              "time_increment": r['time_increment'],
              "your_turn": (r['turn'] == 'w') == (r['white_user'] == username)} for r in rows]
    return jsonify({"game_id": games[0]['game_id'] if games else None, "games": games})


RESTORE_OFFICIAL_RATINGS = {1: 500, 2: 1000, 3: 1500, 4: 2100, 5: 2150, 6: 2300, 7: 2400, 8: 2500, 9: 2700, 10: 2850, 11: 3000, 12: 1900}
RESTORE_BOT_NAMES = {1: "Capivarão", 2: "Pirata", 3: "Marinheiro", 4: "Governador", 5: "Imperador", 6: "Pedro",
                     7: "Dill", 8: "Erick", 9: "Anonimus", 10: "Camargo", 11: "Fish", 12: "Rafachess"}


@game_bp.route('/game/restore', methods=['POST'])
@rate_limit(max_requests=6, window_seconds=60)
def game_restore():
    """Recria uma partida contra bot a partir do que o navegador guardou (localStorage).

    Serve para quando o servidor perdeu os dados. Tudo é revalidado aqui: o bot e o rating vêm das tabelas
    do servidor, a lista de lances precisa ser uma sequência legal a partir da posição inicial, e a partida
    restaurada é marcada como `restored` (não altera rating, moedas, missões nem selos).
    """
    username = session.get('username')
    data = request.get_json(silent=True) or {}
    history_uci = data.get('history')
    bot_number = parse_request_integer(data, 'bot_number', 0)
    time_control = str(data.get('time_control', ''))
    color = data.get('color')
    if (not username or not isinstance(history_uci, list) or len(history_uci) > 600
            or color not in ('white', 'black') or time_control not in TIME_CONTROLS
            or not all(validate_uci_move(move) for move in history_uci)):
        return jsonify({"error": "Dados da partida inválidos."}), 400
    if bot_number is None or not (1 <= bot_number <= 12 or 701 <= bot_number <= CLASSIC_BOT_NUMBER_MAX):
        return jsonify({"error": "Bot inválido para restaurar."}), 400

    board = chess.Board()
    history = []
    for move_uci in history_uci:
        move = chess.Move.from_uci(move_uci.lower())
        if move not in board.legal_moves:
            return jsonify({"error": "Sequência de lances inválida."}), 400
        history.append({"uci": move_uci.lower(), "san": board.san(move), "turn": 'w' if board.turn == chess.WHITE else 'b'})
        board.push(move)
    if board.is_game_over():
        return jsonify({"error": "A partida já terminou."}), 400

    time_initial, time_increment = (int(part) for part in time_control.split(',', 1))
    try:
        white_time = min(float(data.get('white_time', time_initial)), float(time_initial) * 2 + 60)
        black_time = min(float(data.get('black_time', time_initial)), float(time_initial) * 2 + 60)
        if not (white_time == white_time and black_time == black_time) or white_time in (float('inf'), float('-inf')) or black_time in (float('inf'), float('-inf')):
            raise ValueError('Relógio não finito')
    except (TypeError, ValueError):
        return jsonify({"error": "Relógios inválidos."}), 400
    white_time, black_time = max(white_time, 5.0), max(black_time, 5.0)

    with get_db() as conn:
        user = conn.execute("SELECT calibrated FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        if bot_number <= 12:
            bot_rating, bot_name, seal = RESTORE_OFFICIAL_RATINGS[bot_number], RESTORE_BOT_NAMES[bot_number], ''
        else:
            bot_name, bot_rating = CLASSIC_BONUS_BOTS[bot_number - 701]
            seal = ''
        existing = conn.execute(
            "SELECT 1 FROM games WHERE status = 'active' AND (white_user = ? OR black_user = ?)", (username, username)
        ).fetchone()
        if existing:
            return jsonify({"error": "Você já tem uma partida em andamento."}), 409

        bot_label = f"Bot: {bot_name}"
        white_user, black_user = (username, bot_label) if color == 'white' else (bot_label, username)
        turn = 'w' if board.turn == chess.WHITE else 'b'
        player_turn = 'w' if color == 'white' else 'b'
        if turn != player_turn:
            # O bot estava pensando quando os dados se perderam: ele joga agora.
            try:
                bot_uci, _ = get_bot_move_fide(board, bot_rating, remaining_time=white_time if turn == 'w' else black_time)
            except RuntimeError:
                return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
            if bot_uci:
                bot_move = chess.Move.from_uci(bot_uci)
                history.append({"uci": bot_uci, "san": board.san(bot_move), "turn": turn})
                board.push(bot_move)
                turn = 'w' if board.turn == chess.WHITE else 'b'

        game_id = secrets.token_urlsafe(12)
        conn.execute('''
            INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,
                               time_initial, time_increment, white_time, black_time, last_move_time,
                               fen, history, turn, status, bot_number, bot_rating, bot_seal,
                               classic_mode, classic_bot_number, rated, restored)
            VALUES (?, ?, ?, ?, ?, 'bot', ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, '', 0, 0, 1)
        ''', (game_id, white_user, black_user, username, color, time_initial, time_increment,
              white_time, black_time, time.time(), board.fen(), json.dumps(history), turn,
              bot_number, bot_rating, seal))
    return jsonify({"success": True, "game_id": game_id})


@game_bp.route('/game/<game_id>/state', methods=['GET'])
@rate_limit(max_requests=180, window_seconds=60)
def game_state(game_id):
    supplied_username = request.args.get('username', '').strip()
    with get_db() as conn:
        authenticated_user = session.get('username')
        current_user = resolve_game_actor(conn, supplied_username)
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        gid = row['id']
        white_user = row['white_user']
        black_user = row['black_user']
        game_type = row['game_type']
        time_initial = row['time_initial']
        time_increment = row['time_increment']
        white_time = row['white_time']
        black_time = row['black_time']
        last_move_time = row['last_move_time']
        fen = row['fen']
        history = json.loads(row['history'] or '[]')
        turn = row['turn']
        status = row['status']
        winner = row['winner']
        termination_reason = row['termination_reason']
        bot_number = row['bot_number']
        bot_rating = row['bot_rating']
        classic_mode = row['classic_mode']
        classic_bot_number = row['classic_bot_number']
        bot_seal = row['bot_seal']
        opponent_country = ''
        opponent_avatar = ''
        if game_type == 'bot':
            opponent_country = (
                classic_bot_country(classic_bot_number or bot_number) if (classic_bot_number or bot_number > 12)
                else OFFICIAL_BOT_COUNTRIES.get(bot_number, '')
            )
        else:
            # Partida entre jogadores: a bandeira do adversário (vem do país da conta Google dele).
            opponent_name = black_user if current_user == white_user else white_user
            if opponent_name:
                opponent_row = conn.execute("SELECT country_code, avatar FROM users WHERE username = ?", (opponent_name,)).fetchone()
                opponent_country = (opponent_row['country_code'] if opponent_row else '') or ''
                opponent_avatar = (opponent_row['avatar'] if opponent_row else '') or ''
        rated = row['rated']
        draw_offered_by = row['draw_offered_by']
        takeback_requested_by = row['takeback_requested_by'] if 'takeback_requested_by' in row.keys() else None
        missions_completed = []
        rating_change = 0
        new_user_rating = None
        classic_rating_change = 0
        display_ratings = describe_ratings(
            conn, game_type, classic_mode, bot_number, bot_rating, white_user, black_user, current_user
        )

        is_participant = current_user in (white_user, black_user)
        if not is_participant:
            if not authenticated_user or status == 'waiting':
                return jsonify({"error": "Apenas os participantes ou amigos autenticados podem assistir a esta partida."}), 403
            friendship = conn.execute("""
                SELECT 1 FROM friend_requests
                WHERE status = 'accepted' AND (
                    (sender = ? AND recipient IN (?, ?)) OR
                    (recipient = ? AND sender IN (?, ?))
                ) LIMIT 1
            """, (
                authenticated_user, white_user, black_user,
                authenticated_user, white_user, black_user
            )).fetchone()
            if not friendship:
                return jsonify({"error": "Somente amigos aceitos podem assistir a esta partida."}), 403
        if auto_abort_idle_game(conn, game_id, history, turn, last_move_time, status):
            status = 'aborted'
            winner = 'aborted'
            termination_reason = 'Partida abortada automaticamente: primeiro lance não feito em 20 segundos.'

        now = time.time()
        w_time = float(white_time)
        b_time = float(black_time)
        # Tabuleiro reconstruído no máximo uma vez por consulta: o polling online
        # chama /state a cada 800 ms e reconstruir o histórico duas vezes pesava.
        state_board = None

        if status == 'active' and time_initial > 0 and last_move_time:
            elapsed = max(0.0, now - float(last_move_time))
            state_board = board_from_game_state(fen, history)
            board = state_board
            if turn == 'w':
                w_time = max(0.0, white_time - elapsed)
                w_flagged = clock_expired(white_time - elapsed)
                if w_flagged and is_participant:
                    winner, termination_reason = check_timeout_fide(board, 'white')
                    status = 'timeout'
                    claimed = conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, white_time = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'active'", (winner, termination_reason, game_id))
                    if claimed.rowcount != 1:
                        status = 'timeout'
                        winner = winner
                    elif game_type == 'pvp':
                        update_pvp_game_ratings(conn, white_user, black_user, winner)
                        award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, current_user)
                    rating_change, new_user_rating = update_initial_calibration_result(
                        conn, game_type, white_user, black_user, bot_number,
                        bot_rating or 0, winner
                    )
                    missions_completed = update_bot_missions_for_result(
                        conn, game_type, white_user, black_user, bot_rating,
                        time_initial, time_increment, winner, 'timeout', history
                    )
                    classic_rating_change = update_classic_rating_result(
                        conn, game_type, classic_mode, classic_bot_number,
                        bot_rating or 0, white_user, black_user, winner
                    )
                elif w_flagged:
                    winner, termination_reason = check_timeout_fide(board, 'white')
                    status = 'timeout'
            elif turn == 'b':
                b_time = max(0.0, black_time - elapsed)
                b_flagged = clock_expired(black_time - elapsed)
                if b_flagged and is_participant:
                    winner, termination_reason = check_timeout_fide(board, 'black')
                    status = 'timeout'
                    claimed = conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, black_time = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'active'", (winner, termination_reason, game_id))
                    if claimed.rowcount != 1:
                        status = 'timeout'
                        winner = winner
                    elif game_type == 'pvp':
                        update_pvp_game_ratings(conn, white_user, black_user, winner)
                        award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, current_user)
                    rating_change, new_user_rating = update_initial_calibration_result(
                        conn, game_type, white_user, black_user, bot_number,
                        bot_rating or 0, winner
                    )
                    missions_completed = update_bot_missions_for_result(
                        conn, game_type, white_user, black_user, bot_rating,
                        time_initial, time_increment, winner, 'timeout', history
                    )
                    classic_rating_change = update_classic_rating_result(
                        conn, game_type, classic_mode, classic_bot_number,
                        bot_rating or 0, white_user, black_user, winner
                    )
                elif b_flagged:
                    winner, termination_reason = check_timeout_fide(board, 'black')
                    status = 'timeout'

    player_color = 'white' if current_user and white_user == current_user else ('black' if current_user and black_user == current_user else 'spectator')
    first_left = first_move_seconds_left(history, turn, last_move_time, status)
    claimable = None
    # Tripla repetição exige pelo menos 8 meios-lances; antes disso nem monta o tabuleiro.
    if status == 'active' and len(history) >= 8:
        try:
            claimable = claimable_draw_reason(state_board or board_from_game_state(fen, history))
        except ValueError:
            claimable = None

    return jsonify({
        "game_id": gid,
        "white_user": white_user or 'Aguardando...',
        "black_user": black_user or 'Aguardando...',
        "player_color": player_color,
        "game_type": game_type,
        "time_initial": time_initial,
        "time_increment": time_increment,
        "white_time": round(w_time, 1),
        "black_time": round(b_time, 1),
        "fen": fen,
        "history": history,
        "turn": turn,
        "status": status,
        "winner": winner,
        "termination_reason": termination_reason,
        "bot_number": bot_number,
        "bot_rating": bot_rating,
        "bot_strength_level": get_bot_strength_profile(bot_rating)['level'] if game_type == 'bot' else None,
        "bot_seal": bot_seal,
        "opponent_country": opponent_country,
        "opponent_avatar": opponent_avatar,
        "rated": bool(rated),
        "classic_mode": classic_mode or "",
        "draw_offered_by": draw_offered_by,
        "draw_claimable": bool(claimable),
        "draw_claim_reason": claimable[1] if claimable else None,
        "takeback_requested_by": takeback_requested_by,
        "missions_completed": missions_completed,
        "rating_change": rating_change,
        "new_rating": new_user_rating,
        "classic_rating_change": classic_rating_change,
        "display_ratings": display_ratings,
        "first_move_seconds_left": (
            None if first_left is None else round(max(0.0, first_left), 1)
        ),
        "player_has_moved": any(
            item.get('turn') == ('w' if player_color == 'white' else 'b') for item in history
        ) if player_color != 'spectator' else True
    })

@game_bp.route('/game/<game_id>/move', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def game_move(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()
    move_uci = str(data.get('move', '')).strip().lower()

    if not supplied_username and not session.get('username') or not validate_uci_move(move_uci):
        return jsonify({"error": "Lance ou jogador inválido."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para mover com uma conta registrada."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        gid = row['id']
        white_user = row['white_user']
        black_user = row['black_user']
        game_type = row['game_type']
        time_initial = row['time_initial']
        time_increment = row['time_increment']
        white_time = row['white_time']
        black_time = row['black_time']
        last_move_time = row['last_move_time']
        fen = row['fen']
        history = json.loads(row['history'] or '[]')
        turn = row['turn']
        status = row['status']
        bot_rating = row['bot_rating']
        bot_number = row['bot_number']
        bot_seal = row['bot_seal']
        classic_mode = row['classic_mode']
        classic_bot_number = row['classic_bot_number']
        rated = row['rated']

        # Reenvio do mesmo lance (recuperação de conexão): se ele já foi aplicado
        # e o bot já respondeu, devolve o estado atual em vez de aplicar de novo.
        if (game_type == 'bot' and len(history) >= 2
                and history[-2].get('uci') == move_uci
                and history[-1].get('turn') != turn):
            return jsonify({
                "success": True, "fen": fen, "history": history, "turn": turn,
                "white_time": round(float(white_time), 1), "black_time": round(float(black_time), 1),
                "status": status, "winner": row['winner'],
                "termination_reason": row['termination_reason'],
                "bot_move": {"uci": history[-1].get('uci'), "san": history[-1].get('san')},
                "game_over": status != 'active',
                "draw_claimable": False, "draw_claim_reason": None,
                "earned_coins": 0, "missions_completed": [], "rating_change": 0,
                "new_rating": None, "classic_rating_change": 0
            })

        if status != 'active':
            return jsonify({"error": "Esta partida não está ativa."}), 400

        # Validação estrita de identidade e turno (Anti-Cheat)
        if turn == 'w' and white_user != username:
            return jsonify({"error": "Não é a sua vez de jogar (Turno das Brancas)."}), 403
        if turn == 'b' and black_user != username:
            return jsonify({"error": "Não é a sua vez de jogar (Turno das Pretas)."}), 403

        now = time.time()
        if auto_abort_idle_game(conn, game_id, history, turn, last_move_time, status):
            return jsonify({
                "error": "Partida abortada automaticamente: primeiro lance não feito em 20 segundos.",
                "game_over": True, "status": "aborted", "winner": "aborted"
            }), 409
        w_time = float(white_time)
        b_time = float(black_time)
        board = board_from_game_state(fen, history)

        if time_initial > 0 and last_move_time:
            elapsed = apply_lag_compensation(max(0.0, now - float(last_move_time)), data.get('client_elapsed_ms'))
            if turn == 'w':
                w_time -= elapsed
                if clock_expired(w_time):
                    winner, reason = check_timeout_fide(board, 'white')
                    conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, white_time = 0 WHERE id = ?", (winner, reason, game_id))
                    if game_type == 'pvp':
                        update_pvp_game_ratings(conn, white_user, black_user, winner)
                        award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                    rating_change, new_user_rating = update_initial_calibration_result(
                        conn, game_type, white_user, black_user, bot_number,
                        bot_rating or 0, winner
                    )
                    missions_completed = update_bot_missions_for_result(
                        conn, game_type, white_user, black_user, bot_rating,
                        time_initial, time_increment, winner, 'timeout', history
                    )
                    classic_rating_change = update_classic_rating_result(
                        conn, game_type, classic_mode, classic_bot_number,
                        bot_rating or 0, white_user, black_user, winner
                    )
                    return jsonify({"error": reason, "game_over": True, "status": "timeout", "winner": winner, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})
                w_time = max(0.0, w_time) + time_increment
            else:
                b_time -= elapsed
                if clock_expired(b_time):
                    winner, reason = check_timeout_fide(board, 'black')
                    conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, black_time = 0 WHERE id = ?", (winner, reason, game_id))
                    if game_type == 'pvp':
                        update_pvp_game_ratings(conn, white_user, black_user, winner)
                        award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                    rating_change, new_user_rating = update_initial_calibration_result(
                        conn, game_type, white_user, black_user, bot_number,
                        bot_rating or 0, winner
                    )
                    missions_completed = update_bot_missions_for_result(
                        conn, game_type, white_user, black_user, bot_rating,
                        time_initial, time_increment, winner, 'timeout', history
                    )
                    classic_rating_change = update_classic_rating_result(
                        conn, game_type, classic_mode, classic_bot_number,
                        bot_rating or 0, white_user, black_user, winner
                    )
                    return jsonify({"error": reason, "game_over": True, "status": "timeout", "winner": winner, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})
                b_time = max(0.0, b_time) + time_increment

        try:
            move_obj = chess.Move.from_uci(move_uci)
        except Exception:
            return jsonify({"error": "Formato de lance UCI inválido."}), 400

        if move_obj not in board.legal_moves:
            return jsonify({"error": "Lance ilegal segundo as regras da FIDE."}), 400

        san = board.san(move_obj)
        board.push(move_obj)
        history.append({"uci": move_uci, "san": san, "turn": turn, "white_time": round(w_time, 3), "black_time": round(b_time, 3)})
        next_turn = 'w' if board.turn == chess.WHITE else 'b'
        last_move_time = time.time()

        is_over, end_status, winner, reason = check_fide_end_conditions(board)

        bot_moved = None
        if not is_over and game_type == 'bot':
            bot_color_name = 'white' if board.turn == chess.WHITE else 'black'
            bot_time = w_time if board.turn == chess.WHITE else b_time
            bot_flagged = time_initial > 0 and bot_time <= 0  # relógio do bot já zerado: nem chega a jogar
            bot_uci = None
            if not bot_flagged:
                bot_think_start = time.time()
                try:
                    bot_uci, think_ms = get_bot_move_fide(board, bot_rating, remaining_time=bot_time)
                except RuntimeError:
                    return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
                # O relógio do bot é descontado pelo tempo real gasto pensando; se a bandeira cai
                # antes do lance ficar pronto, o bot perde por tempo (regra FIDE 6.9) e o lance não vale.
                # A espera por uma vaga do motor (servidor cheio) não é culpa do bot: o desconto é limitado
                # ao tempo de pensar previsto (mínimo de 4 s, ou ~1 s no modo automático).
                bot_real_elapsed = min(max(0.0, time.time() - bot_think_start), max(BOT_MIN_THINK_SECONDS, think_ms / 1000.0 + 1.0) if think_ms > 1 else 1.0)
                if bot_uci and time_initial > 0 and bot_real_elapsed >= bot_time:
                    bot_flagged = True
                    bot_uci = None
            if bot_flagged:
                is_over, end_status = True, 'timeout'
                winner, reason = check_timeout_fide(board, bot_color_name)
                if bot_color_name == 'white':
                    w_time = 0.0
                else:
                    b_time = 0.0
                last_move_time = time.time()
            elif bot_uci:
                bot_obj = chess.Move.from_uci(bot_uci)
                bot_san = board.san(bot_obj)
                board.push(bot_obj)
                history.append({"uci": bot_uci, "san": bot_san, "turn": next_turn})
                bot_moved = {"uci": bot_uci, "san": bot_san, "think_time_ms": think_ms}

                if next_turn == 'w':
                    w_time = max(0.0, w_time - bot_real_elapsed) + time_increment
                else:
                    b_time = max(0.0, b_time - bot_real_elapsed) + time_increment
                history[-1].update({"white_time": round(w_time, 3), "black_time": round(b_time, 3)})

                next_turn = 'w' if board.turn == chess.WHITE else 'b'
                last_move_time = time.time()
                is_over, end_status, winner, reason = check_fide_end_conditions(board)

        earned_coins = 0
        missions_completed = []
        classic_rating_change = 0
        fide_delta = 0
        new_user_rating = None

        if is_over:
            conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, status = ?, winner = ?,
                                 termination_reason = ?, white_time = ?, black_time = ?, last_move_time = ?,
                                 draw_offered_by = NULL, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (board.fen(), json.dumps(history), next_turn, end_status, winner, reason, w_time, b_time, last_move_time, game_id))

            tc_mode = categorize_time_control(time_initial, time_increment)

            if game_type == 'bot' and winner:
                player_is_white = (white_user == username)
                player_won = (winner == 'white' and player_is_white) or (winner == 'black' and not player_is_white)
                is_draw = (winner == 'draw')
                res_key = 'win' if player_won else ('draw' if is_draw else 'loss')

                earned_coins = award_bot_coins(conn, game_id, username, winner, player_is_white, time_initial, time_increment)

                if player_won and bot_seal and not _current_game_is_restored(conn):
                    award_bot_seal_if_earned(conn, username, bot_seal)

                fide_delta, new_user_rating = update_initial_calibration_result(
                    conn, game_type, white_user, black_user, bot_number,
                    bot_rating or 0, winner
                )
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, bot_rating,
                    time_initial, time_increment, winner, end_status, history
                )
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, classic_mode, classic_bot_number,
                    bot_rating or 0, white_user, black_user, winner
                )

            elif game_type == 'pvp' and winner:
                earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                update_pvp_game_ratings(conn, white_user, black_user, winner)
        else:
            conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, draw_offered_by = NULL, takeback_requested_by = NULL,
                                 updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (board.fen(), json.dumps(history), next_turn, w_time, b_time, last_move_time, game_id))

    return jsonify({
        "success": True,
        "fen": board.fen(),
        "history": history,
        "turn": next_turn,
        "white_time": round(w_time, 1),
        "black_time": round(b_time, 1),
        "status": end_status if is_over else "active",
        "winner": winner,
        "termination_reason": reason,
        "bot_move": bot_moved,
        "game_over": is_over,
        "draw_claimable": bool(not is_over and claimable_draw_reason(board)),
        "draw_claim_reason": (claimable_draw_reason(board) or (None, None))[1] if not is_over else None,
        "earned_coins": earned_coins,
        "missions_completed": missions_completed,
        "rating_change": fide_delta,
        "new_rating": new_user_rating,
        "classic_rating_change": classic_rating_change
    })

@game_bp.route('/game/<game_id>/resign', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_resign(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para desistir com uma conta registrada."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = row['white_user']
        black_user = row['black_user']
        status = row['status']
        game_type = row['game_type']
        rated = row['rated']
        history = json.loads(row['history'] or '[]')

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400

        if username == white_user:
            winner = 'black'
            reason = f"Vitória das Pretas por desistência de {white_user}."
        elif username == black_user:
            winner = 'white'
            reason = f"Vitória das Brancas por desistência de {black_user}."
        else:
            return jsonify({"error": "Você não é participante desta partida."}), 403
        try:
            resign_board = board_from_game_state(row['fen'], history)
        except ValueError:
            resign_board = None
        if resign_board is not None and not mate_possible(
                resign_board, chess.WHITE if winner == 'white' else chess.BLACK):
            winner = 'draw'
            reason = 'Empate: o adversário não tem como dar xeque-mate por nenhuma sequência legal.'

        conn.execute("""
            UPDATE games SET status = 'resigned', winner = ?, termination_reason = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (winner, reason, game_id))

        missions_completed = update_bot_missions_for_result(
            conn, game_type, white_user, black_user, row['bot_rating'] or 0,
            row['time_initial'], row['time_increment'], winner, 'resigned', history
        )
        rating_change, new_user_rating = update_initial_calibration_result(
            conn, game_type, white_user, black_user, row['bot_number'],
            row['bot_rating'] or 0, winner
        )
        classic_rating_change = update_classic_rating_result(
            conn, game_type, row['classic_mode'], row['classic_bot_number'],
            row['bot_rating'] or 0, white_user, black_user, winner
        )

        if game_type == 'pvp':
            update_pvp_game_ratings(conn, white_user, black_user, winner)
            award_pvp_coins(conn, game_id, white_user, black_user, winner, row['time_initial'], row['time_increment'], username)

    return jsonify({"success": True, "status": "resigned", "winner": winner, "reason": reason, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})


@game_bp.route('/game/<game_id>/claim_draw', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_claim_draw(game_id):
    """Reivindica empate por tripla repetição/50 lances já consumados."""
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para reivindicar empate."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404
        white_user, black_user = row['white_user'], row['black_user']
        if row['status'] != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403
        turn_user = white_user if row['turn'] == 'w' else black_user
        if username != turn_user:
            return jsonify({"error": "Só o jogador da vez pode reivindicar o empate."}), 403
        history = json.loads(row['history'] or '[]')
        board = board_from_game_state(row['fen'], history)
        claimable = claimable_draw_reason(board)
        if not claimable:
            return jsonify({"error": "A posição ainda não repetiu três vezes e a regra dos 50 lances não foi atingida."}), 400
        end_status, reason = claimable
        conn.execute(
            "UPDATE games SET status = ?, winner = 'draw', termination_reason = ?, draw_offered_by = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'active'",
            (end_status, reason, game_id))
        earned_coins = 0
        missions_completed = []
        rating_change, new_user_rating, classic_rating_change = 0, None, 0
        if row['game_type'] == 'bot':
            earned_coins = award_bot_coins(conn, game_id, username, 'draw', username == white_user,
                                           row['time_initial'], row['time_increment'])
            rating_change, new_user_rating = update_initial_calibration_result(
                conn, row['game_type'], white_user, black_user, row['bot_number'], row['bot_rating'] or 0, 'draw')
            missions_completed = update_bot_missions_for_result(
                conn, row['game_type'], white_user, black_user, row['bot_rating'],
                row['time_initial'], row['time_increment'], 'draw', end_status, history)
            classic_rating_change = update_classic_rating_result(
                conn, row['game_type'], row['classic_mode'], row['classic_bot_number'],
                row['bot_rating'] or 0, white_user, black_user, 'draw')
        elif row['game_type'] == 'pvp':
            update_pvp_game_ratings(conn, white_user, black_user, 'draw')
            earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, 'draw',
                                           row['time_initial'], row['time_increment'], username)
    return jsonify({"success": True, "status": end_status, "winner": "draw", "reason": reason,
                    "earned_coins": earned_coins, "missions_completed": missions_completed,
                    "rating_change": rating_change, "new_rating": new_user_rating,
                    "classic_rating_change": classic_rating_change})

@game_bp.route('/game/<game_id>/draw_offer', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_draw_offer(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()
    action = data.get('action', 'offer')

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para alterar uma partida de conta registrada."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = row['white_user']
        black_user = row['black_user']
        status = row['status']
        game_type = row['game_type']
        draw_offered_by = row['draw_offered_by']
        fen = row['fen']
        rated = row['rated']
        history = json.loads(row['history'] or '[]')

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403

        opponent = black_user if username == white_user else white_user

        if game_type == 'bot':
            board = board_from_game_state(fen, history)
            draw_count = row['draw_offer_count'] if 'draw_offer_count' in row.keys() else 0
            draw_history_len = row['draw_offer_history_len'] if 'draw_offer_history_len' in row.keys() else -1
            if draw_history_len == len(history):
                return jsonify({"success": True, "accepted": False, "message": "O Bot já respondeu nesta posição. Jogue um lance antes de propor de novo."})
            if draw_count >= 3:
                return jsonify({"success": True, "accepted": False, "message": "Limite de propostas de empate nesta partida atingido."})
            conn.execute(
                "UPDATE games SET draw_offer_count = ?, draw_offer_history_len = ? WHERE id = ?",
                (draw_count + 1, len(history), game_id)
            )
            digest = hashlib.sha256(f"{game_id}:{fen}:{len(history)}".encode()).digest()
            values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
            material = sum(values.get(piece.piece_type, 0) * (1 if piece.color == chess.WHITE else -1)
                           for piece in board.piece_map().values())
            bot_is_white = white_user.startswith('Bot:')
            bot_material = material if bot_is_white else -material
            bot_accepts = (board.is_insufficient_material() or len(board.piece_map()) <= 6
                           or bot_material <= -2 or (bot_material <= 0 and digest[0] < 128)
                           or (bot_material <= 2 and digest[0] < 32))
            if bot_accepts:
                reason = "Empate aceito pelo Bot por mútuo acordo."
                conn.execute("UPDATE games SET status = 'draw_agreed', winner = 'draw', termination_reason = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (reason, game_id))
                rating_change, new_rating = update_initial_calibration_result(
                    conn, game_type, white_user, black_user, row['bot_number'],
                    row['bot_rating'] or 0, 'draw'
                )
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, row['classic_mode'], row['classic_bot_number'],
                    row['bot_rating'] or 0, white_user, black_user, 'draw'
                )
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, row['bot_rating'] or 0,
                    row['time_initial'], row['time_increment'], 'draw', 'draw_agreed', history
                )
                earned_coins = award_bot_coins(conn, game_id, username, 'draw', username == white_user, row['time_initial'], row['time_increment'])
                return jsonify({"success": True, "accepted": True, "status": "draw_agreed", "reason": reason, "rating_change": rating_change, "new_rating": new_rating, "classic_rating_change": classic_rating_change, "missions_completed": missions_completed, "earned_coins": earned_coins})
            else:
                return jsonify({"success": True, "accepted": False, "message": "O Bot recusou a proposta de empate."})

        if action == 'offer':
            if draw_offered_by == opponent:
                return jsonify({"error": "O adversário já propôs empate. Aceite ou recuse a proposta dele."}), 409
            else:
                conn.execute("UPDATE games SET draw_offered_by = ? WHERE id = ?", (username, game_id))
                return jsonify({"success": True, "message": "Proposta de empate enviada ao adversário."})

        elif action == 'accept':
            if draw_offered_by == opponent:
                reason = "Empate aceito por mútuo acordo."
                conn.execute("UPDATE games SET status = 'draw_agreed', winner = 'draw', termination_reason = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (reason, game_id))
                update_pvp_game_ratings(conn, white_user, black_user, 'draw')
                earned_coins = award_pvp_coins(conn, game_id, white_user, black_user, 'draw', row['time_initial'], row['time_increment'], username)
                return jsonify({"success": True, "status": "draw_agreed", "reason": reason, "earned_coins": earned_coins})
            else:
                return jsonify({"error": "Nenhuma proposta de empate pendente do adversário."}), 400

        elif action == 'cancel':
            if draw_offered_by != username:
                return jsonify({"error": "Você não tem proposta de empate pendente."}), 400
            conn.execute("UPDATE games SET draw_offered_by = NULL WHERE id = ?", (game_id,))
            return jsonify({"success": True, "message": "Proposta de empate cancelada."})

        elif action == 'decline':
            if draw_offered_by != opponent:
                return jsonify({"error": "Nenhuma proposta de empate pendente do adversário."}), 400
            conn.execute("UPDATE games SET draw_offered_by = NULL WHERE id = ?", (game_id,))
            return jsonify({"success": True, "message": "Proposta de empate recusada."})

    return jsonify({"error": "Ação inválida."}), 400

PGN_RESULTS = {'white': '1-0', 'black': '0-1', 'draw': '1/2-1/2'}


@game_bp.route('/game/<game_id>/replay', methods=['GET'])
@rate_limit(max_requests=40, window_seconds=60)
def game_replay(game_id):
    """Partida encerrada para rever lance a lance: lances (SAN), posições (FEN) e PGN completo."""
    viewer = session.get('username')
    if not viewer:
        return jsonify({"error": "Entre na sua conta para rever partidas."}), 401
    with get_db() as conn:
        game = conn.execute(
            "SELECT id, white_user, black_user, game_type, time_initial, time_increment, history, status, winner, "
            "termination_reason, rated, classic_mode, created_at FROM games WHERE id = ?", (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if game['status'] in ('waiting', 'active', 'pending'):
            return jsonify({"error": "A partida ainda está em andamento."}), 409
        if viewer not in (game['white_user'], game['black_user']):
            friendship = conn.execute("""
                SELECT 1 FROM friend_requests
                WHERE status = 'accepted' AND (
                    (sender = ? AND recipient IN (?, ?)) OR
                    (recipient = ? AND sender IN (?, ?))
                ) LIMIT 1
            """, (viewer, game['white_user'], game['black_user'], viewer, game['white_user'], game['black_user'])).fetchone()
            if not friendship:
                return jsonify({"error": "Só os jogadores e amigos aceitos veem o replay desta partida."}), 403

    board = chess.Board()
    fens, sans, pgn_game = [board.fen()], [], chess.pgn.Game()
    node = pgn_game
    try:
        for item in json.loads(game['history'] or '[]'):
            move = chess.Move.from_uci(item['uci'])
            sans.append(board.san(move))
            board.push(move)
            fens.append(board.fen())
            node = node.add_variation(move)
    except (ValueError, KeyError, TypeError, AssertionError):
        return jsonify({"error": "O registro desta partida está incompleto."}), 422

    result = PGN_RESULTS.get(game['winner'] or '', '*')
    played_at = (game['created_at'] or '')[:10].replace('-', '.') or '????.??.??'
    pgn_game.headers.update({
        "Event": "Capybara Chess", "Site": "capybarachess.onrender.com", "Date": played_at, "Round": "1",
        "White": game['white_user'] or '?', "Black": game['black_user'] or '?', "Result": result,
        "TimeControl": f"{game['time_initial']}+{game['time_increment']}" if game['time_initial'] else "-",
    })
    if game['termination_reason']:
        pgn_game.headers["Termination"] = game['termination_reason']
    pgn = str(pgn_game)
    return jsonify({
        "game": {
            "id": game['id'], "white": game['white_user'], "black": game['black_user'], "result": result,
            "winner": game['winner'] or '', "status": game['status'],
            "termination_reason": game['termination_reason'] or '', "played_at": game['created_at'] or '',
            "time_initial": game['time_initial'], "time_increment": game['time_increment'],
            "kind": 'bot' if game['game_type'] == 'bot' else ('ranked' if game['rated'] else ('bermuda' if game['classic_mode'] else 'friendly')),
        },
        "moves": sans, "fens": fens, "pgn": pgn
    })


@game_bp.route('/analysis/position', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def analysis_position():
    if not session.get('username'):
        return jsonify({"error": "Entre na sua conta para continuar."}), 401
    data = request.get_json(silent=True) or {}
    fen = str(data.get('fen') or '')
    if not validate_fen(fen):
        return jsonify({"error": "Posição inválida."}), 400
    try:
        board = chess.Board(fen)
    except (ValueError, AssertionError):
        return jsonify({"error": "Posição inválida."}), 400
    from core.analysis import analyze_position
    try:
        return jsonify({"success": True, "position": analyze_position(board)})
    except Exception:
        return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503


@game_bp.route('/game/<game_id>/analysis', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def game_analysis(game_id):
    """Avaliação da partida com Stockfish: precisão, barrinha e classificação por lance."""
    viewer = session.get('username')
    if not viewer:
        return jsonify({"error": "Entre na sua conta para avaliar partidas."}), 401
    with get_db() as conn:
        game = conn.execute(
            "SELECT white_user, black_user, history, status FROM games WHERE id = ?", (game_id,)
        ).fetchone()
        if not game:
            return jsonify({"error": "Partida não encontrada."}), 404
        if game['status'] in ('waiting', 'active', 'pending'):
            return jsonify({"error": "A partida ainda está em andamento."}), 409
        if viewer not in (game['white_user'], game['black_user']):
            friendship = conn.execute("""
                SELECT 1 FROM friend_requests
                WHERE status = 'accepted' AND (
                    (sender = ? AND recipient IN (?, ?)) OR
                    (recipient = ? AND sender IN (?, ?))
                ) LIMIT 1
            """, (viewer, game['white_user'], game['black_user'], viewer, game['white_user'], game['black_user'])).fetchone()
            if not friendship:
                return jsonify({"error": "Só os jogadores e amigos aceitos avaliam esta partida."}), 403
        try:
            history = json.loads(game['history'] or '[]')
            moves_uci = [item['uci'] for item in history]
        except (ValueError, KeyError, TypeError):
            return jsonify({"error": "O registro desta partida está incompleto."}), 422
        if not moves_uci:
            return jsonify({"error": "Partida sem lances para avaliar."}), 400
        if len(moves_uci) > 240:
            return jsonify({"error": "Partida longa demais para avaliar de uma vez."}), 400
        cached = conn.execute(
            "SELECT payload FROM game_analysis WHERE game_id = ? AND history_len = ?",
            (game_id, len(moves_uci))).fetchone()
        if cached:
            payload = json.loads(cached['payload'])
            if payload.get('precision_version') == 3:
                return jsonify({"success": True, "cached": True, "analysis": payload})
    from core.analysis import analyze_game
    try:
        analysis = analyze_game(moves_uci)
    except Exception:
        return jsonify({"error": "O Stockfish não conseguiu avaliar esta partida agora. Tente de novo."}), 503
    with get_db() as conn:
        conn.execute(
            "INSERT INTO game_analysis (game_id, history_len, payload) VALUES (?, ?, ?) "
            "ON CONFLICT(game_id) DO UPDATE SET history_len = excluded.history_len, payload = excluded.payload",
            (game_id, len(moves_uci), json.dumps(analysis)))
    return jsonify({"success": True, "cached": False, "analysis": analysis})


CHAT_MAX_LENGTH = 200
CHAT_MAX_MESSAGES = 300


def _chat_participant(conn, game_id, username):
    """Devolve (partida, erro): só os dois jogadores de uma partida entre jogadores usam o chat."""
    game = conn.execute("SELECT white_user, black_user, game_type FROM games WHERE id = ?", (game_id,)).fetchone()
    if not game:
        return None, (jsonify({"error": "Partida não encontrada."}), 404)
    if game['game_type'] != 'pvp':
        return None, (jsonify({"error": "O chat existe só em partidas entre jogadores."}), 400)
    if username not in (game['white_user'], game['black_user']):
        return None, (jsonify({"error": "Só os jogadores da partida podem usar o chat."}), 403)
    return game, None


@game_bp.route('/game/<game_id>/chat', methods=['GET'])
@rate_limit(max_requests=90, window_seconds=60)
def game_chat_list(game_id):
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para usar o chat."}), 401
    after = parse_bounded_integer(request.args.get('after', 0), 0, 2_147_483_647)
    if after is None:
        return jsonify({"error": "Posição do chat inválida."}), 400
    with get_db() as conn:
        game, error = _chat_participant(conn, game_id, username)
        if error:
            return error
        rows = conn.execute(
            "SELECT id, sender, message, created_at FROM game_chat WHERE game_id = ? AND id > ? ORDER BY id ASC LIMIT 100",
            (game_id, after)
        ).fetchall()
    return jsonify({"messages": [
        {"id": row['id'], "sender": row['sender'], "message": row['message'], "created_at": row['created_at']}
        for row in rows
    ]})


@game_bp.route('/game/<game_id>/chat', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def game_chat_send(game_id):
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para usar o chat."}), 401
    data = request.get_json(silent=True) or {}
    message = data.get('message')
    if not isinstance(message, str):
        return jsonify({"error": "Mensagem inválida."}), 400
    message = re.sub(r'[\x00-\x1f\x7f\s]+', ' ', message).strip()  # sem caracteres de controle nem espaços repetidos
    if not message:
        return jsonify({"error": "Escreva uma mensagem."}), 400
    if len(message) > CHAT_MAX_LENGTH:
        return jsonify({"error": f"A mensagem deve ter no máximo {CHAT_MAX_LENGTH} caracteres."}), 400
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        game, error = _chat_participant(conn, game_id, username)
        if error:
            return error
        total = conn.execute("SELECT COUNT(*) AS n FROM game_chat WHERE game_id = ?", (game_id,)).fetchone()['n']
        if total >= CHAT_MAX_MESSAGES:
            return jsonify({"error": "O chat desta partida atingiu o limite de mensagens."}), 400
        conn.execute("INSERT INTO game_chat (game_id, sender, message) VALUES (?, ?, ?)", (game_id, username, message))
    return jsonify({"success": True})


def _clocks_after_history(history, time_initial):
    for item in reversed(history):
        if isinstance(item.get('white_time'), (int, float)) and isinstance(item.get('black_time'), (int, float)):
            return float(item['white_time']), float(item['black_time'])
    return float(time_initial), float(time_initial)


@game_bp.route('/game/<game_id>/takeback', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def game_takeback(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()
    action = str(data.get('action', 'request')).strip().lower()

    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para alterar uma partida de conta registrada."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = row['white_user']
        black_user = row['black_user']
        status = row['status']
        game_type = row['game_type']
        history = json.loads(row['history'] or '[]')
        requested_by = row['takeback_requested_by'] if 'takeback_requested_by' in row.keys() else None

        if status != 'active':
            return jsonify({"error": "Partida não está ativa."}), 400
        if username not in (white_user, black_user):
            return jsonify({"error": "Você não é participante desta partida."}), 403

        # --- Contra bot: desfaz na hora (2 lances: o do bot e o seu) ---
        if game_type == 'bot':
            if len(history) < 2:
                return jsonify({"error": "Não há lances suficientes para voltar."}), 400

            history.pop()
            history.pop()

            new_board = chess.Board()
            for item in history:
                new_board.push(chess.Move.from_uci(item['uci']))

            next_turn = 'w' if new_board.turn == chess.WHITE else 'b'
            white_time, black_time = _clocks_after_history(history, row['time_initial'])
            conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, draw_offered_by = NULL, takeback_requested_by = NULL,
                                 assisted = 1, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_board.fen(), json.dumps(history), next_turn, white_time, black_time,
                  time.time(), game_id))

            return jsonify({
                "success": True, "fen": new_board.fen(), "history": history, "turn": next_turn,
                "white_time": white_time, "black_time": black_time, "assisted": True
            })

        # --- Contra humano: precisa da aprovação do adversário ---
        opponent = black_user if username == white_user else white_user
        my_parity = 0 if username == white_user else 1
        opponent_parity = 1 - my_parity

        if action == 'request':
            if not any(i % 2 == my_parity for i in range(len(history))):
                return jsonify({"error": "Você ainda não fez nenhum lance para voltar."}), 400
            if requested_by == opponent:
                return jsonify({"error": "O adversário também pediu para voltar um lance. Responda ao pedido dele."}), 409
            conn.execute(
                "UPDATE games SET takeback_requested_by = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (username, game_id)
            )
            return jsonify({"success": True, "pending": True, "message": "Pedido enviado. Aguardando o adversário aceitar."})

        if action == 'cancel':
            if requested_by == username:
                conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE id = ?", (game_id,))
            return jsonify({"success": True, "message": "Pedido cancelado."})

        if action == 'decline':
            if requested_by != opponent:
                return jsonify({"error": "Nenhum pedido pendente do adversário."}), 400
            conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE id = ?", (game_id,))
            return jsonify({"success": True, "message": "Pedido recusado."})

        if action == 'accept':
            if requested_by != opponent:
                return jsonify({"error": "Nenhum pedido pendente do adversário."}), 400
            requester_plies = [i for i in range(len(history)) if i % 2 == opponent_parity]
            if requester_plies and requester_plies[-1] < len(history) - 2:
                conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE id = ?", (game_id,))
                return jsonify({"error": "O pedido de voltar lance expirou porque a partida continuou."}), 409
            if not requester_plies:
                conn.execute("UPDATE games SET takeback_requested_by = NULL WHERE id = ?", (game_id,))
                return jsonify({"error": "Não há lance para voltar."}), 400

            history = history[:requester_plies[-1]]
            new_board = chess.Board()
            for item in history:
                new_board.push(chess.Move.from_uci(item['uci']))
            next_turn = 'w' if new_board.turn == chess.WHITE else 'b'
            white_time, black_time = _clocks_after_history(history, row['time_initial'])
            conn.execute("""
                UPDATE games SET fen = ?, history = ?, turn = ?, white_time = ?, black_time = ?,
                                 last_move_time = ?, takeback_requested_by = NULL, draw_offered_by = NULL,
                                 updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_board.fen(), json.dumps(history), next_turn, white_time, black_time,
                  time.time(), game_id))

            return jsonify({
                "success": True, "fen": new_board.fen(), "history": history, "turn": next_turn,
                "white_time": white_time, "black_time": black_time
            })

        return jsonify({"error": "Ação inválida."}), 400

@game_bp.route('/game/<game_id>/claim_timeout', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def game_claim_timeout(game_id):
    data = request.get_json(silent=True) or {}
    supplied_username = str(data.get('username', '')).strip()
    with get_db() as conn:
        begin_scoped_transaction(conn, f"game:{game_id}")
        username = resolve_game_actor(conn, supplied_username)
        if not username:
            return jsonify({"error": "Autenticação necessária para reivindicar timeout."}), 401
        row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not row:
            return jsonify({"error": "Partida não encontrada."}), 404

        white_user = row['white_user']
        black_user = row['black_user']
        if username not in (white_user, black_user):
            return jsonify({"error": "Somente os participantes podem reivindicar timeout."}), 403
        status = row['status']
        time_initial = row['time_initial']
        white_time = row['white_time']
        black_time = row['black_time']
        last_move_time = row['last_move_time']
        fen = row['fen']
        turn = row['turn']
        rated = row['rated']
        game_type = row['game_type']
        time_increment = row['time_increment']
        bot_rating = row['bot_rating'] or 0
        bot_number = row['bot_number']
        classic_mode = row['classic_mode']
        classic_bot_number = row['classic_bot_number']
        history = json.loads(row['history'] or '[]')

        if status == 'timeout':
            return jsonify({"success": True, "status": "timeout", "winner": row['winner'],
                            "reason": row['termination_reason'] or 'Tempo esgotado!',
                            "missions_completed": [], "rating_change": 0, "new_rating": None,
                            "classic_rating_change": 0})
        if status != 'active' or time_initial <= 0:
            return jsonify({"error": "Partida sem relógio ativo."}), 400
        now = time.time()
        if not last_move_time:
            last_move_time = now
        elapsed = max(0.0, now - float(last_move_time))
        board = board_from_game_state(fen, history)

        if turn == 'w':
            current_w_time = white_time - elapsed
            if clock_expired(current_w_time):
                winner, reason = check_timeout_fide(board, 'white')
                conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, white_time = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (winner, reason, game_id))
                if game_type == 'pvp':
                    update_pvp_game_ratings(conn, white_user, black_user, winner)
                    award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                rating_change, new_user_rating = update_initial_calibration_result(
                    conn, game_type, white_user, black_user, bot_number,
                    bot_rating, winner
                )
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, bot_rating,
                    time_initial, time_increment, winner, 'timeout', history
                )
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, classic_mode, classic_bot_number,
                    bot_rating, white_user, black_user, winner
                )
                return jsonify({"success": True, "status": "timeout", "winner": winner, "reason": reason, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})
        else:
            current_b_time = black_time - elapsed
            if clock_expired(current_b_time):
                winner, reason = check_timeout_fide(board, 'black')
                conn.execute("UPDATE games SET status = 'timeout', winner = ?, termination_reason = ?, black_time = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (winner, reason, game_id))
                if game_type == 'pvp':
                    update_pvp_game_ratings(conn, white_user, black_user, winner)
                    award_pvp_coins(conn, game_id, white_user, black_user, winner, time_initial, time_increment, username)
                rating_change, new_user_rating = update_initial_calibration_result(
                    conn, game_type, white_user, black_user, bot_number,
                    bot_rating, winner
                )
                missions_completed = update_bot_missions_for_result(
                    conn, game_type, white_user, black_user, bot_rating,
                    time_initial, time_increment, winner, 'timeout', history
                )
                classic_rating_change = update_classic_rating_result(
                    conn, game_type, classic_mode, classic_bot_number,
                    bot_rating, white_user, black_user, winner
                )
                return jsonify({"success": True, "status": "timeout", "winner": winner, "reason": reason, "missions_completed": missions_completed, "rating_change": rating_change, "new_rating": new_user_rating, "classic_rating_change": classic_rating_change})

    return jsonify({"success": False, "message": "O tempo ainda não expirou."})

@game_bp.route('/bot_move', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def bot_move():
    data = request.get_json(silent=True) or {}
    fen = data.get('fen')
    bot_rating = parse_request_integer(data, 'rating', 500)
    if bot_rating is None or not 200 <= bot_rating <= 3000:  # bots do modo Bermuda podem cair abaixo de 500
        return jsonify({"error": "Rating do bot deve estar entre 200 e 3000 Elo."}), 400
    if not validate_fen(fen):
        return jsonify({"error": "Posição FEN inválida."}), 400
    try:
        b = chess.Board(fen)
        if b.is_game_over():
            return jsonify({"error": "A partida já terminou."}), 400
        move_uci, think_ms = get_bot_move_fide(b, bot_rating)
        return jsonify({"move": move_uci, "think_time_ms": think_ms})
    except Exception as e:
        return jsonify({"error": "O motor de xadrez está temporariamente indisponível."}), 503
