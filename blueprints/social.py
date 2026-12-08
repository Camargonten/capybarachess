import json
import random
import re
import secrets
import time
from flask import Blueprint, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash
from core.db import get_db, cleanup_ephemeral_sessions
from core.engine import categorize_time_control
from core.constants import CLASSIC_MODES, CLAN_BADGES, SHOP_ITEMS, TIME_CONTROLS, DEFAULT_TIME_CONTROL
from core.security import rate_limit, parse_bounded_integer, google_account_is_linked

social_bp = Blueprint('social', __name__)

def format_user_id(user_id: int) -> str:
    return f"#{int(user_id):02d}"

def is_user_online(conn, username: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM user_presence WHERE username = ? AND last_seen_at >= datetime('now', '-45 seconds')",
        (username,)
    ).fetchone() is not None

def are_friends(conn, first_user: str, second_user: str) -> bool:
    row = conn.execute("""
        SELECT 1 FROM friend_requests
        WHERE status = 'accepted' AND (
            (sender = ? AND recipient = ?) OR (sender = ? AND recipient = ?)
        )
    """, (first_user, second_user, second_user, first_user)).fetchone()
    return row is not None

@social_bp.route('/ranking/online', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60)
def ranking_online():
    current_user = session.get('username')
    with get_db() as conn:
        rows = conn.execute("""
                 SELECT u.id, u.username, u.display_name, u.rating, u.avatar, u.active_frame,
                     u.active_banner, u.calibrated,
                     (SELECT a.seal FROM achievements a WHERE a.username = u.username ORDER BY a.earned_at DESC LIMIT 1) AS seal,
                     CASE WHEN p.last_seen_at >= datetime('now', '-45 seconds') THEN 1 ELSE 0 END AS online
                 FROM users u LEFT JOIN user_presence p ON p.username = u.username
                 WHERE u.rating IS NOT NULL
                 ORDER BY u.rating DESC, u.id ASC
            LIMIT 100
        """).fetchall()

        ranking = []
        user_rank = None
        for idx, row in enumerate(rows, 1):
            uname = row['username']
            seal = row['seal']

            ranking.append({
                "rank": idx,
                "user_id": row['id'],
                "formatted_id": format_user_id(row['id']),
                "username": uname,
                "display_name": row['display_name'] or uname,
                "rating": row['rating'],
                "avatar": row['avatar'] or '',
                "active_frame": row['active_frame'] or '',
                "active_banner": row['active_banner'] or '',
                "seal": seal,
                "calibrated": bool(row['calibrated']),
                "online": bool(row['online'])
            })
            if current_user and uname == current_user:
                user_rank = idx
        total_players = conn.execute("SELECT COUNT(*) AS n FROM users WHERE rating IS NOT NULL").fetchone()['n']
        if current_user and user_rank is None:
            mine = conn.execute("SELECT rating FROM users WHERE username = ?", (current_user,)).fetchone()
            if mine and mine['rating'] is not None:
                ahead = conn.execute(
                    "SELECT COUNT(*) AS n FROM users WHERE rating > ?", (mine['rating'],)
                ).fetchone()['n']
                user_rank = ahead + 1

    return jsonify({
        "success": True,
        "ranking": ranking,
        "current_user_rank": user_rank,
        "total_players": total_players
    })

@social_bp.route('/users/search', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60)
def search_users():
    username = session.get('username') or ''
    query = request.args.get('query', '').strip()
    if not username or not query:
        return jsonify({"users": []})

    id_match = re.fullmatch(r'#?(\d+)', query)
    with get_db() as conn:
        if id_match and query.startswith('#'):
            rows = conn.execute("""
                SELECT u.id, u.username, u.display_name, u.rating, u.avatar,
                       CASE WHEN p.last_seen_at >= datetime('now', '-45 seconds') THEN 1 ELSE 0 END AS online
                FROM users u LEFT JOIN user_presence p ON p.username = u.username
                WHERE u.username != ? AND u.id = ?
                ORDER BY u.id ASC LIMIT 10
            """, (username, int(id_match.group(1)))).fetchall()
        elif id_match:
            rows = conn.execute("""
                SELECT u.id, u.username, u.display_name, u.rating, u.avatar,
                       CASE WHEN p.last_seen_at >= datetime('now', '-45 seconds') THEN 1 ELSE 0 END AS online
                FROM users u LEFT JOIN user_presence p ON p.username = u.username
                WHERE u.username != ? AND (u.id = ? OR u.username = ? COLLATE NOCASE OR u.display_name = ? COLLATE NOCASE)
                ORDER BY u.id ASC LIMIT 10
            """, (username, int(id_match.group(1)), query, query)).fetchall()
        else:
            prefix = query.replace(chr(92), chr(92)*2).replace('%', chr(92)+'%').replace('_', chr(92)+'_') + '%'
            rows = conn.execute("""
                SELECT u.id, u.username, u.display_name, u.rating, u.avatar,
                       CASE WHEN p.last_seen_at >= datetime('now', '-45 seconds') THEN 1 ELSE 0 END AS online
                FROM users u LEFT JOIN user_presence p ON p.username = u.username
                WHERE u.username != ? AND (u.username LIKE ? ESCAPE '\\' COLLATE NOCASE
                      OR u.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE)
                ORDER BY u.rating DESC LIMIT 10
            """, (username, prefix, prefix)).fetchall()
        users = [{
            "user_id": row['id'],
            "formatted_id": format_user_id(row['id']),
            "username": row['username'],
            "display_name": row['display_name'] or row['username'],
            "rating": row['rating'],
            "avatar": row['avatar'] or '',
            "online": bool(row['online'])
        } for row in rows]

    return jsonify({"users": users})

@social_bp.route('/players/<username>', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def player_profile(username):
    viewer = session.get('username') or ''
    with get_db() as conn:
        player = conn.execute(
            "SELECT id, username, display_name, bio, rating, avatar, country_code, active_banner, active_frame FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        if not player:
            return jsonify({"error": "Jogador não encontrado."}), 404

        friend_status = 'none'
        if viewer == username:
            friend_status = 'self'
        elif viewer:
            if are_friends(conn, viewer, username):
                friend_status = 'friends'
            else:
                sent = conn.execute(
                    "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
                    (viewer, username)
                ).fetchone()
                received = conn.execute(
                    "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
                    (username, viewer)
                ).fetchone()
                friend_status = 'sent' if sent else 'received' if received else 'none'

        # Histórico: só partidas encerradas; abortadas aparecem na lista, mas não contam nas estatísticas.
        games = conn.execute("""
            SELECT id, white_user, black_user, status, winner, termination_reason, created_at,
                   game_type, time_initial, time_increment, rated, classic_mode
            FROM games
            WHERE (white_user = ? OR black_user = ?) AND status NOT IN ('waiting', 'active', 'pending')
            ORDER BY created_at DESC LIMIT 25 OFFSET ?
        """, (username, username, parse_bounded_integer(request.args.get('offset'), 0, 100000) or 0)).fetchall()
        stats = conn.execute("""
            SELECT COUNT(*) AS played,
                   SUM(CASE WHEN (white_user = ? AND winner = 'white') OR (black_user = ? AND winner = 'black') THEN 1 ELSE 0 END) AS wins,
                   SUM(CASE WHEN winner = 'draw' THEN 1 ELSE 0 END) AS draws
            FROM games
            WHERE (white_user = ? OR black_user = ?) AND status NOT IN ('waiting', 'active', 'pending', 'aborted')
        """, (username, username, username, username)).fetchone()
        online = is_user_online(conn, username)

    history = []
    for game in games:
        player_side = 'white' if game['white_user'] == username else 'black'
        opponent = game['black_user'] if player_side == 'white' else game['white_user']
        if game['status'] == 'aborted' or not game['winner']:
            result = 'aborted'
        elif game['winner'] == 'draw':
            result = 'draw'
        else:
            result = 'win' if game['winner'] == player_side else 'loss'
        if game['game_type'] == 'bot':
            kind = 'bot'
        else:
            kind = 'ranked' if game['rated'] else ('bermuda' if game['classic_mode'] else 'friendly')
        history.append({
            "game_id": game['id'],
            "opponent": opponent or 'Desconhecido',
            "result": result,
            "status": game['status'],
            "termination_reason": game['termination_reason'] or '',
            "played_at": game['created_at'] or '',
            "kind": kind,
            "time_initial": game['time_initial'],
            "time_increment": game['time_increment'],
            "player_color": player_side
        })

    return jsonify({
        "success": True,
        "user_id": player['id'],
        "formatted_id": format_user_id(player['id']),
        "username": player['username'],
        "display_name": player['display_name'] or player['username'],
        "bio": player['bio'] or '',
        "rating": player['rating'],
        "country_code": player['country_code'] or '',
        "avatar": player['avatar'] or '',
        "active_banner": player['active_banner'] or '',
        "active_frame": player['active_frame'] or '',
        "online": online,
        "stats": {
            "played": stats['played'] or 0,
            "wins": stats['wins'] or 0,
            "draws": stats['draws'] or 0,
            "losses": (stats['played'] or 0) - (stats['wins'] or 0) - (stats['draws'] or 0)
        },
        "friend_status": friend_status,
        "history": history
    })

@social_bp.route('/presence/ping', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def presence_ping():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("""
            INSERT INTO user_presence (username, last_seen_at) VALUES (?, CURRENT_TIMESTAMP)
            ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP
        """, (username,))
        cleanup_ephemeral_sessions(conn, username)
    return jsonify({"success": True})

@social_bp.route('/challenges/direct', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def send_direct_challenge():
    sender = session.get('username')
    data = request.get_json(silent=True) or {}
    recipient = str(data.get('recipient', '')).strip()
    time_control = str(data.get('time_control', DEFAULT_TIME_CONTROL))
    if not sender:
        return jsonify({"error": "Não autenticado."}), 401
    if not recipient or recipient == sender:
        return jsonify({"error": "Desafio inválido."}), 400
    if time_control not in TIME_CONTROLS:
        return jsonify({"error": "Controle de tempo inválido."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not google_account_is_linked(conn, sender):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        target = conn.execute("""
            SELECT u.id, u.display_name FROM users u
            JOIN user_presence p ON p.username = u.username
            WHERE u.username = ? AND p.last_seen_at >= datetime('now', '-45 seconds')
        """, (recipient,)).fetchone()
        if not target:
            return jsonify({"error": "Este jogador não está online."}), 404
        pending = conn.execute("""
            SELECT id FROM direct_challenges
            WHERE sender = ? AND recipient = ? AND status = 'pending'
        """, (sender, recipient)).fetchone()
        if pending:
            return jsonify({"error": "Já existe um convite pendente para este jogador."}), 409
        challenge = conn.execute(
            "INSERT INTO direct_challenges (sender, recipient, time_control) VALUES (?, ?, ?)",
            (sender, recipient, time_control)
        )
        challenge_id = challenge.lastrowid

    return jsonify({"success": True, "challenge_id": challenge_id, "message": "Convite enviado."})

@social_bp.route('/challenges/direct', methods=['GET'])
def list_direct_challenges():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("""
            UPDATE direct_challenges SET status = 'expired', responded_at = CURRENT_TIMESTAMP
            WHERE status = 'pending' AND created_at < datetime('now', '-2 minutes')
        """)
        incoming_rows = conn.execute("""
            SELECT c.id, c.sender, c.time_control, u.id AS user_id, u.display_name
            FROM direct_challenges c JOIN users u ON u.username = c.sender
            WHERE c.recipient = ? AND c.status = 'pending'
            ORDER BY c.created_at ASC LIMIT 10
        """, (username,)).fetchall()
        outgoing_rows = conn.execute("""
            SELECT c.id, c.recipient, c.status, c.game_id
            FROM direct_challenges c
            WHERE c.sender = ? AND c.created_at >= datetime('now', '-1 day')
            ORDER BY c.id DESC LIMIT 20
        """, (username,)).fetchall()
    return jsonify({
        "incoming": [{
            "id": row['id'], "sender": row['sender'],
            "display_name": row['display_name'] or row['sender'],
            "time_control": row['time_control'],
            "formatted_id": format_user_id(row['user_id'])
        } for row in incoming_rows],
        "outgoing": [{
            "id": row['id'], "recipient": row['recipient'],
            "status": row['status'], "game_id": row['game_id']
        } for row in outgoing_rows]
    })

@social_bp.route('/challenges/direct/respond', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def respond_direct_challenge():
    recipient = session.get('username')
    data = request.get_json(silent=True) or {}
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    accept = data.get('accept') is True
    if not recipient:
        return jsonify({"error": "Não autenticado."}), 401
    if challenge_id is None:
        return jsonify({"error": "Convite inválido."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        challenge = conn.execute("""
            SELECT sender, recipient, time_control FROM direct_challenges
            WHERE id = ? AND recipient = ? AND status = 'pending'
              AND created_at >= datetime('now', '-2 minutes')
        """, (challenge_id, recipient)).fetchone()
        if not challenge:
            return jsonify({"error": "Convite não encontrado ou já respondido."}), 404

        game_id = None
        if accept:
            if not google_account_is_linked(conn, recipient) or not google_account_is_linked(conn, challenge['sender']):
                return jsonify({"error": "Para jogar online, os dois jogadores precisam vincular uma conta Google."}), 403
            active = conn.execute(
                "SELECT 1 FROM games WHERE status = 'active' AND (white_user IN (?, ?) OR black_user IN (?, ?)) LIMIT 1",
                (recipient, challenge['sender'], recipient, challenge['sender'])
            ).fetchone()
            if active:
                return jsonify({"error": "Um dos jogadores já está em uma partida ativa."}), 409
            try:
                initial_time, increment = (int(part) for part in challenge['time_control'].split(',', 1))
            except (ValueError, AttributeError):
                initial_time, increment = 180, 2
            game_id = secrets.token_urlsafe(8)
            white_user, black_user = ((challenge['sender'], recipient) if random.random() < 0.5
                                      else (recipient, challenge['sender']))
            conn.execute("""
                INSERT INTO games (
                    id, white_user, black_user, creator_user, creator_color, game_type,
                    time_initial, time_increment, white_time, black_time, last_move_time,
                    fen, history, turn, status, rated
                ) VALUES (?, ?, ?, ?, 'random', 'pvp', ?, ?, ?, ?, ?,
                          'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'active', 0)
            """, (
                game_id, white_user, black_user, challenge['sender'],
                initial_time, increment, float(initial_time), float(initial_time), time.time()
            ))
        status = 'accepted' if accept else 'declined'
        conn.execute(
            "UPDATE direct_challenges SET status = ?, game_id = ?, responded_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, game_id, challenge_id)
        )
    return jsonify({"success": True, "status": status, "game_id": game_id})

@social_bp.route('/notifications', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def notifications():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expired_gifts = conn.execute("""
            SELECT id, sender, item_price, fee FROM gift_requests
            WHERE status = 'pending' AND created_at < datetime('now', '-7 days')
              AND (sender = ? OR recipient = ?)
        """, (username, username)).fetchall()
        for gift in expired_gifts:
            conn.execute(
                "UPDATE gift_requests SET status = 'expired', responded_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'pending'",
                (gift['id'],)
            )
            conn.execute(
                "UPDATE users SET coins = coins + ? WHERE username = ?",
                (gift['item_price'] + gift['fee'], gift['sender'])
            )
        conn.execute("""
            UPDATE rematch_requests SET status = 'expired'
            WHERE status = 'pending' AND created_at < datetime('now', '-7 days')
              AND (requester = ? OR opponent = ?)
        """, (username, username))
        rows = conn.execute("""
            SELECT fr.sender, u.display_name, fr.created_at
            FROM friend_requests fr JOIN users u ON u.username = fr.sender
            WHERE fr.recipient = ? AND fr.status = 'pending'
            ORDER BY fr.created_at DESC
        """, (username,)).fetchall()
        rematches = conn.execute("""
            SELECT rr.id, rr.requester, u.display_name, rr.created_at
            FROM rematch_requests rr
            JOIN users u ON u.username = rr.requester
            WHERE rr.opponent = ? AND rr.status = 'pending'
            ORDER BY rr.created_at DESC
        """, (username,)).fetchall()
        rematch_updates = conn.execute("""
            SELECT id, status, new_game_id, responded_at
            FROM rematch_requests
            WHERE requester = ? AND status IN ('accepted', 'declined')
              AND responded_at >= datetime('now', '-1 day')
            ORDER BY responded_at DESC
        """, (username,)).fetchall()
        club_games = conn.execute("""
            SELECT cc.game_id, cc.club_id
            FROM club_challenges cc JOIN games g ON g.id = cc.game_id
            WHERE cc.creator = ? AND cc.status = 'accepted' AND g.status = 'active'
            ORDER BY cc.id DESC LIMIT 5
        """, (username,)).fetchall()
        gifts = conn.execute("""
            SELECT gr.id, gr.sender, u.display_name, gr.item_id, gr.message,
                   gr.item_price, gr.fee, gr.created_at
            FROM gift_requests gr
            JOIN users u ON u.username = gr.sender
            WHERE gr.recipient = ? AND gr.status = 'pending'
            ORDER BY gr.created_at DESC
        """, (username,)).fetchall()

    return jsonify({
        "notifications": [
        {"sender": row['sender'], "display_name": row['display_name'] or row['sender'], "created_at": row['created_at']}
        for row in rows
        ],
        "rematches": [
            {"id": row['id'], "requester": row['requester'], "display_name": row['display_name'] or row['requester'], "created_at": row['created_at']}
            for row in rematches
        ],
        "rematch_updates": [
            {"id": row['id'], "status": row['status'], "game_id": row['new_game_id']}
            for row in rematch_updates
        ],
        "club_games": [
            {"game_id": row['game_id'], "club_id": row['club_id']} for row in club_games
        ],
        "gifts": [
            {
                "id": row['id'], "sender": row['sender'],
                "display_name": row['display_name'] or row['sender'],
                "item_id": row['item_id'], "message": row['message'],
                "item_price": row['item_price'], "fee": row['fee'],
                "created_at": row['created_at']
            }
            for row in gifts
        ]
    })

@social_bp.route('/gifts', methods=['POST'])
@rate_limit(max_requests=8, window_seconds=60)
def send_gift():
    sender = session.get('username')
    if not sender:
        return jsonify({"error": "Entre na sua conta para enviar presentes."}), 401
    data = request.get_json(silent=True) or {}
    recipient = str(data.get('recipient', '')).strip()
    item_id = str(data.get('item_id', '')).strip()
    message = data.get('message', '')
    if not isinstance(message, str) or len(message) > 200:
        return jsonify({"error": "A mensagem deve ter no máximo 200 caracteres."}), 400
    message = message.strip()
    item_price = SHOP_ITEMS.get(item_id)
    if not recipient or recipient == sender or item_price is None:
        return jsonify({"error": "Destinatário ou item inválido."}), 400

    fee = 50
    total = item_price + fee
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        recipient_row = conn.execute(
            "SELECT inventory FROM users WHERE username = ?",
            (recipient,)
        ).fetchone()
        sender_row = conn.execute(
            "SELECT coins FROM users WHERE username = ?",
            (sender,)
        ).fetchone()
        if not recipient_row or not sender_row:
            return jsonify({"error": "Conta de origem ou destinatário não encontrada."}), 404
        if not are_friends(conn, sender, recipient):
            return jsonify({"error": "Só é possível enviar presentes a amigos."}), 403
        recipient_inventory = set(json.loads(recipient_row['inventory'] or '[]'))
        if item_id in recipient_inventory:
            return jsonify({"error": "Seu amigo já possui este item."}), 409
        if sender_row['coins'] < total:
            return jsonify({"error": "Saldo insuficiente para o item e a taxa de emissão."}), 400

        conn.execute(
            "UPDATE users SET coins = coins - ? WHERE username = ? AND coins >= ?",
            (total, sender, total)
        )
        conn.execute("""
            INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sender, recipient, item_id, message, item_price, fee))
        remaining = sender_row['coins'] - total

    return jsonify({"success": True, "coins": remaining, "total_charged": total})

@social_bp.route('/gifts/respond', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def respond_gift():
    recipient = session.get('username')
    if not recipient:
        return jsonify({"error": "Entre na sua conta para responder ao presente."}), 401
    data = request.get_json(silent=True) or {}
    gift_id = parse_bounded_integer(data.get('gift_id'), 1, 2_147_483_647)
    accept = data.get('accept')
    if gift_id is None or not isinstance(accept, bool):
        return jsonify({"error": "Resposta ao presente inválida."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        gift = conn.execute("""
            SELECT * FROM gift_requests
            WHERE id = ? AND recipient = ? AND status = 'pending'
        """, (gift_id, recipient)).fetchone()
        if not gift:
            return jsonify({"error": "Presente não encontrado ou já respondido."}), 404
        expired = conn.execute(
            "SELECT ? < datetime('now', '-7 days') AS expired",
            (gift['created_at'],)
        ).fetchone()['expired']
        if expired:
            conn.execute("""
                UPDATE gift_requests SET status = 'expired', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending'
            """, (gift_id,))
            conn.execute(
                "UPDATE users SET coins = coins + ? WHERE username = ?",
                (gift['item_price'] + gift['fee'], gift['sender'])
            )
            return jsonify({"error": "O presente expirou e o valor foi devolvido ao remetente."}), 410

        if not accept:
            conn.execute("""
                UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending'
            """, (gift_id,))
            conn.execute(
                "UPDATE users SET coins = coins + ? WHERE username = ?",
                (gift['item_price'] + gift['fee'], gift['sender'])
            )
            return jsonify({"success": True, "status": "declined"})

        user = conn.execute(
            "SELECT inventory FROM users WHERE username = ?",
            (recipient,)
        ).fetchone()
        inventory = set(json.loads(user['inventory'] or '[]'))
        if gift['item_id'] in inventory:
            conn.execute("""
                UPDATE gift_requests SET status = 'declined', responded_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending'
            """, (gift_id,))
            conn.execute(
                "UPDATE users SET coins = coins + ? WHERE username = ?",
                (gift['item_price'] + gift['fee'], gift['sender'])
            )
            return jsonify({"error": "Você já possui este item; o presente foi devolvido ao remetente."}), 409

        inventory.add(gift['item_id'])
        conn.execute(
            "UPDATE users SET inventory = ? WHERE username = ?",
            (json.dumps(sorted(inventory)), recipient)
        )
        conn.execute("""
            UPDATE gift_requests SET status = 'accepted', responded_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'pending'
        """, (gift_id,))

    return jsonify({
        "success": True, "status": "accepted", "item_id": gift['item_id'],
        "sender": gift['sender'], "message": gift['message']
    })

@social_bp.route('/friends/request', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def send_friend_request():
    data = request.get_json(silent=True) or {}
    sender = session.get('username')
    recipient = str(data.get('recipient', '')).strip()

    if not sender:
        return jsonify({"error": "Não autenticado."}), 401
    if not recipient or sender == recipient:
        return jsonify({"error": "Pedido de amizade inválido."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        source = conn.execute("SELECT 1 FROM users WHERE username = ?", (sender,)).fetchone()
        target = conn.execute("SELECT 1 FROM users WHERE username = ?", (recipient,)).fetchone()
        if not source:
            return jsonify({"error": "Conta remetente não encontrada."}), 404
        if not target:
            return jsonify({"error": "Usuário não encontrado."}), 404
        if are_friends(conn, sender, recipient):
            return jsonify({"error": "Este usuário já é seu amigo."}), 400

        reverse = conn.execute(
            "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
            (recipient, sender)
        ).fetchone()
        if reverse:
            conn.execute(
                "UPDATE friend_requests SET status = 'accepted' WHERE sender = ? AND recipient = ?",
                (recipient, sender)
            )
            return jsonify({"success": True, "accepted": True, "message": "Pedido recíproco aceito; vocês agora são amigos."})

        existing = conn.execute(
            "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
            (sender, recipient)
        ).fetchone()
        if existing:
            return jsonify({"error": "Pedido já enviado."}), 400

        conn.execute(
            "INSERT INTO friend_requests (sender, recipient, status) VALUES (?, ?, 'pending')",
            (sender, recipient)
        )

    return jsonify({"success": True, "message": "Pedido de amizade enviado!"})

@social_bp.route('/friends/respond', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def respond_friend_request():
    data = request.get_json(silent=True) or {}
    recipient = session.get('username')
    sender = str(data.get('sender', '')).strip()
    accept = data.get('accept') is True
    if not recipient:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        req = conn.execute(
            "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
            (sender, recipient)
        ).fetchone()
        if not req:
            return jsonify({"error": "Pedido não encontrado."}), 404

        if accept:
            conn.execute("UPDATE friend_requests SET status = 'accepted' WHERE sender = ? AND recipient = ?", (sender, recipient))
        else:
            conn.execute("DELETE FROM friend_requests WHERE sender = ? AND recipient = ?", (sender, recipient))

    return jsonify({"success": True})

@social_bp.route('/friends', methods=['GET'])
def list_friends():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        f_rows = conn.execute("""
            SELECT CASE WHEN sender = ? THEN recipient ELSE sender END as friend
            FROM friend_requests
            WHERE status = 'accepted' AND (sender = ? OR recipient = ?)
        """, (username, username, username)).fetchall()
        friends = [r['friend'] for r in f_rows]
        friend_details = []
        for name in friends:
            row = conn.execute("""
                SELECT u.username, u.display_name, u.rating, u.avatar,
                       CASE WHEN p.last_seen_at >= datetime('now', '-45 seconds') THEN 1 ELSE 0 END AS online
                FROM users u LEFT JOIN user_presence p ON p.username = u.username
                WHERE u.username = ?
            """, (name,)).fetchone()
            if row:
                friend_details.append({"username": row['username'],
                    "display_name": row['display_name'] or row['username'],
                    "rating": row['rating'], "avatar": row['avatar'] or '',
                    "online": bool(row['online'])})

        inc_rows = conn.execute(
            "SELECT sender FROM friend_requests WHERE recipient = ? AND status = 'pending'", (username,)
        ).fetchall()
        incoming = [r['sender'] for r in inc_rows]

    return jsonify({"friends": friends, "friend_details": friend_details, "incoming": incoming})

@social_bp.route('/friends/active_games', methods=['GET'])
def friend_active_games():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        # Only accepted friends' active games are discoverable by spectators.
        rows = conn.execute("""
            SELECT g.id, g.white_user, g.black_user, g.game_type,
                   g.time_initial, g.time_increment, g.updated_at,
                   white.display_name AS white_display_name,
                   black.display_name AS black_display_name
            FROM games g
            LEFT JOIN users white ON white.username = g.white_user
            LEFT JOIN users black ON black.username = g.black_user
            WHERE g.status = 'active'
              AND (g.game_type = 'pvp' OR g.game_type = 'bot')
              AND EXISTS (
                  SELECT 1 FROM friend_requests fr
                  WHERE fr.status = 'accepted' AND (
                      (fr.sender = ? AND fr.recipient = g.white_user) OR
                      (fr.recipient = ? AND fr.sender = g.white_user) OR
                      (fr.sender = ? AND fr.recipient = g.black_user) OR
                      (fr.recipient = ? AND fr.sender = g.black_user)
                  )
              )
            ORDER BY g.updated_at DESC LIMIT 20
        """, (username, username, username, username)).fetchall()

    active_games = [{
        "game_id": row['id'],
        "white_user": row['white_display_name'] or row['white_user'],
        "black_user": row['black_display_name'] or row['black_user'],
        "game_type": row['game_type'],
        "time_initial": row['time_initial'],
        "time_increment": row['time_increment'],
        "updated_at": row['updated_at'] or ''
    } for row in rows]
    return jsonify({"games": active_games})

@social_bp.route('/messages', methods=['GET', 'POST'])
@rate_limit(max_requests=90, window_seconds=60)
def messages():
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        sender = session.get('username')
        recipient = str(data.get('recipient', '')).strip()
        content = str(data.get('content', '')).strip()[:500]

        if not sender:
            return jsonify({"error": "Não autenticado."}), 401
        if not recipient or not content:
            return jsonify({"error": "Mensagem inválida."}), 400

        with get_db() as conn:
            if not are_friends(conn, sender, recipient):
                return jsonify({"error": "Você só pode conversar com amigos confirmados."}), 403
            conn.execute(
                "INSERT INTO messages (sender, recipient, content) VALUES (?, ?, ?)",
                (sender, recipient, content)
            )
        return jsonify({"success": True})

    user = session.get('username')
    friend = request.args.get('friend', '').strip()
    after_id = parse_bounded_integer(request.args.get('after'), 0, 2_147_483_647) or 0
    if not user:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        if not are_friends(conn, user, friend):
            return jsonify({"error": "Você só pode conversar com amigos confirmados."}), 403
        rows = conn.execute("""
            SELECT id, sender, content, sent_at FROM messages
            WHERE ((sender = ? AND recipient = ?) OR (sender = ? AND recipient = ?)) AND id > ?
            ORDER BY id DESC LIMIT 50
        """, (user, friend, friend, user, after_id)).fetchall()
        messages_list = [{"id": r['id'], "sender": r['sender'], "content": r['content'], "sent_at": r['sent_at']} for r in reversed(rows)]

    return jsonify({"messages": messages_list})

# --- SISTEMA DE CLUBES ---
@social_bp.route('/clubs/list', methods=['GET'])
def clubs_list():
    username = session.get('username') or ''
    query = request.args.get('q', '').strip().lower()

    with get_db() as conn:
        if query:
            rows = conn.execute("""
                SELECT id, name, description, leader, badge_id, privacy, min_rating, member_count, created_at
                FROM clubs WHERE LOWER(name) LIKE ? ORDER BY member_count DESC, id ASC LIMIT 50
            """, (f"%{query}%",)).fetchall()
        else:
            rows = conn.execute("""
                SELECT id, name, description, leader, badge_id, privacy, min_rating, member_count, created_at
                FROM clubs ORDER BY member_count DESC, id ASC LIMIT 50
            """).fetchall()

        user_club_ids = set()
        if username:
            u_clubs = conn.execute("SELECT club_id FROM club_members WHERE username = ?", (username,)).fetchall()
            user_club_ids = {r['club_id'] for r in u_clubs}

    clubs = []
    for r in rows:
        cid = r['id']
        badge_id = r['badge_id']
        badge_info = CLAN_BADGES.get(badge_id, CLAN_BADGES[1])
        clubs.append({
            "id": cid,
            "name": r['name'],
            "description": r['description'] or '',
            "leader": r['leader'],
            "badge_id": badge_id,
            "badge_name": badge_info["name"],
            "badge_icon": badge_info["icon"],
            "privacy": r['privacy'],
            "has_password": r['privacy'] == 'private_password',
            "min_rating": r['min_rating'],
            "member_count": r['member_count'],
            "is_member": cid in user_club_ids,
            "is_leader": r['leader'] == username
        })
    return jsonify({"success": True, "clubs": clubs})

@social_bp.route('/clubs/create', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def clubs_create():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Faça login para criar um clube."}), 401

    name = str(data.get('name', '')).strip()
    description = str(data.get('description', '')).strip()[:200]
    badge_id = parse_bounded_integer(data.get('badge_id', 1), 1, 10)
    if badge_id is None:
        return jsonify({"error": "Brasão inválido."}), 400
    privacy = data.get('privacy', 'public')
    if privacy not in ('public', 'private_password', 'private_approval'):
        privacy = 'public'
    password = str(data.get('password', '')).strip()
    min_rating = parse_bounded_integer(data.get('min_rating', 0), 0, 3000)
    if min_rating is None:
        return jsonify({"error": "Rating mínimo inválido."}), 400

    if not name or len(name) < 3 or len(name) > 30 or any(ord(char) < 32 for char in name):
        return jsonify({"error": "Nome do clube deve ter entre 3 e 30 caracteres."}), 400
    if privacy == 'private_password' and len(password) < 4:
        return jsonify({"error": "Clube com senha precisa de uma senha com pelo menos 4 caracteres."}), 400

    password_hash = generate_password_hash(password) if privacy == 'private_password' and password else None

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u_row = conn.execute("SELECT coins FROM users WHERE username = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404
        if conn.execute("SELECT 1 FROM clubs WHERE LOWER(name) = LOWER(?)", (name,)).fetchone():
            return jsonify({"error": "Já existe um clube com esse nome."}), 409
        coins = u_row['coins']
        if coins < 600:
            return jsonify({"error": "Saldo insuficiente: criar um clube custa 600 Camacoins."}), 400
        try:
            debit = conn.execute("UPDATE users SET coins = coins - 600 WHERE username = ? AND coins >= 600", (username,))
            if debit.rowcount != 1:
                return jsonify({"error": "Saldo insuficiente: criar um clube custa 600 Camacoins."}), 400
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO clubs (name, description, leader, badge_id, privacy, password_hash, min_rating, member_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """, (name, description, username, badge_id, privacy, password_hash, min_rating))
            club_id = cursor.lastrowid
            conn.execute("""
                INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'leader')
            """, (club_id, username))
        except Exception:
            conn.rollback()
            return jsonify({"error": "Já existe um clube com esse nome."}), 409

    return jsonify({"success": True, "club_id": club_id, "coins_remaining": coins - 600, "message": "Clube fundado com sucesso!"})

@social_bp.route('/clubs/join', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def clubs_join():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    club_id = parse_bounded_integer(data.get('club_id'), 1, 2_147_483_647)
    password = str(data.get('password', '')).strip()

    if not username or club_id is None:
        return jsonify({"error": "Dados inválidos."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u_row = conn.execute("SELECT rating FROM users WHERE username = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Usuário não encontrado."}), 404
        user_rating = u_row['rating']

        c_row = conn.execute("SELECT * FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404

        min_r = c_row['min_rating']
        if user_rating < min_r:
            return jsonify({"error": f"Rating mínimo de {min_r} necessário (seu rating: {user_rating})."}), 403

        if c_row['privacy'] == 'private_password':
            pwd_hash = c_row['password_hash']
            if not pwd_hash or not check_password_hash(pwd_hash, password):
                return jsonify({"error": "Senha do clube incorreta."}), 403

        existing = conn.execute("SELECT 1 FROM club_members WHERE club_id = ? AND username = ?", (club_id, username)).fetchone()
        if existing:
            return jsonify({"error": "Você já é membro deste clube."}), 400
        if c_row['privacy'] == 'private_approval':
            conn.execute(
                "INSERT OR IGNORE INTO club_join_requests (club_id, username, status) VALUES (?, ?, 'pending')",
                (club_id, username)
            )
            return jsonify({"success": True, "pending_approval": True, "message": "Pedido enviado. O líder do clube precisa aprovar sua entrada."})
        conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, ?, 'member')", (club_id, username))
        conn.execute("UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members WHERE club_id = ?) WHERE id = ?", (club_id, club_id))

    return jsonify({"success": True, "message": f"Você entrou no clube {c_row['name']}!"})

@social_bp.route('/clubs/<int:club_id>', methods=['GET'])
def clubs_detail(club_id):
    username = session.get('username') or ''
    with get_db() as conn:
        c_row = conn.execute("SELECT * FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404

        badge_id = c_row['badge_id']
        badge_info = CLAN_BADGES.get(badge_id, CLAN_BADGES[1])
        member_row = conn.execute(
            "SELECT role FROM club_members WHERE club_id = ? AND username = ?", (club_id, username)
        ).fetchone()
        if c_row['privacy'] != 'public' and not member_row:
            return jsonify({"error": "Este clube é privado. Entre nele para ver membros, mensagens e desafios."}), 403

        m_rows = conn.execute("""
            SELECT cm.username, cm.role, u.rating, u.avatar, u.active_frame
            FROM club_members cm
            JOIN users u ON cm.username = u.username
            WHERE cm.club_id = ?
            ORDER BY CASE WHEN cm.role = 'leader' THEN 0 ELSE 1 END, u.rating DESC
        """, (club_id,)).fetchall()
        member_list = [{
            "username": r['username'], "role": r['role'], "rating": r['rating'],
            "avatar": r['avatar'] or '', "active_frame": r['active_frame'] or ''
        } for r in m_rows]

        msg_rows = conn.execute("""
            SELECT sender, content, sent_at FROM club_messages
            WHERE club_id = ? ORDER BY id DESC LIMIT 40
        """, (club_id,)).fetchall()
        messages = [{"sender": r['sender'], "content": r['content'], "sent_at": r['sent_at']} for r in reversed(msg_rows)]

        ch_rows = conn.execute("""
            SELECT id, creator, time_control, mode, status, game_id, created_at
            FROM club_challenges
            WHERE club_id = ? AND status = 'open'
            ORDER BY id DESC LIMIT 10
        """, (club_id,)).fetchall()
        challenges = [{
            "id": r['id'], "creator": r['creator'], "time_control": r['time_control'],
            "mode": r['mode'], "status": r['status'], "game_id": r['game_id'], "created_at": r['created_at']
        } for r in ch_rows]
        join_requests = []
        if c_row['leader'] == username:
            join_requests = [
                {"username": r['username'], "created_at": r['created_at']}
                for r in conn.execute(
                    "SELECT username, created_at FROM club_join_requests WHERE club_id = ? AND status = 'pending' ORDER BY created_at ASC",
                    (club_id,)
                ).fetchall()
            ]

    is_member = any(m["username"] == username for m in member_list)
    return jsonify({
        "success": True,
        "club": {
            "id": c_row['id'], "name": c_row['name'], "description": c_row['description'], "leader": c_row['leader'],
            "badge_id": badge_id, "badge_name": badge_info["name"], "badge_icon": badge_info["icon"],
            "privacy": c_row['privacy'], "min_rating": c_row['min_rating'], "member_count": c_row['member_count'],
            "is_member": is_member, "is_leader": c_row['leader'] == username
        },
        "members": member_list,
        "messages": messages,
        "challenges": challenges,
        "join_requests": join_requests
    })

@social_bp.route('/clubs/<int:club_id>/join_requests/respond', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def clubs_respond_join_request(club_id):
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    candidate = str(data.get('username', '')).strip()
    accept = data.get('accept') is True
    if not username or not candidate:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        club = conn.execute("SELECT leader, min_rating FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not club:
            return jsonify({"error": "Clube não encontrado."}), 404
        if club['leader'] != username:
            return jsonify({"error": "Somente o líder pode aprovar pedidos de entrada."}), 403
        pending = conn.execute(
            "SELECT 1 FROM club_join_requests WHERE club_id = ? AND username = ? AND status = 'pending'",
            (club_id, candidate)
        ).fetchone()
        if not pending:
            return jsonify({"error": "Pedido não encontrado."}), 404
        if accept:
            user = conn.execute("SELECT rating FROM users WHERE username = ?", (candidate,)).fetchone()
            if not user:
                return jsonify({"error": "Usuário não encontrado."}), 404
            if user['rating'] < club['min_rating']:
                return jsonify({"error": "O jogador não atinge o rating mínimo do clube."}), 403
            conn.execute("INSERT OR IGNORE INTO club_members (club_id, username, role) VALUES (?, ?, 'member')", (club_id, candidate))
            conn.execute("UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members WHERE club_id = ?) WHERE id = ?", (club_id, club_id))
        conn.execute(
            "UPDATE club_join_requests SET status = ? WHERE club_id = ? AND username = ?",
            ('accepted' if accept else 'declined', club_id, candidate)
        )
    return jsonify({"success": True, "accepted": accept})


@social_bp.route('/clubs/<int:club_id>/message', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def clubs_message(club_id):
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    content = str(data.get('content', '')).strip()[:400]
    if not username or not content:
        return jsonify({"error": "Mensagem inválida."}), 400

    with get_db() as conn:
        member = conn.execute("SELECT 1 FROM club_members WHERE club_id = ? AND username = ?", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para enviar mensagens."}), 403
        conn.execute("INSERT INTO club_messages (club_id, sender, content) VALUES (?, ?, ?)", (club_id, username, content))

    return jsonify({"success": True})

@social_bp.route('/clubs/<int:club_id>/challenge', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def clubs_challenge(club_id):
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    time_control = str(data.get('time_control', DEFAULT_TIME_CONTROL))
    mode = str(data.get('mode', 'blitz'))

    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if time_control not in TIME_CONTROLS:
        return jsonify({"error": "Controle de tempo inválido."}), 400
    if mode not in {'bullet', 'blitz', 'rapid', 'classic'}:
        return jsonify({"error": "Modo de desafio inválido."}), 400

    with get_db() as conn:
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        member = conn.execute("SELECT 1 FROM club_members WHERE club_id = ? AND username = ?", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para criar desafios."}), 403

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO club_challenges (club_id, creator, time_control, mode, status)
            VALUES (?, ?, ?, ?, 'open')
        """, (club_id, username, time_control, mode))
        cid = cursor.lastrowid

    return jsonify({"success": True, "challenge_id": cid})

@social_bp.route('/clubs/<int:club_id>/accept_challenge', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def clubs_accept_challenge(club_id):
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)

    if not username or challenge_id is None:
        return jsonify({"error": "Dados inválidos."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not google_account_is_linked(conn, username):
            return jsonify({"error": "Para jogar online, conecte uma conta Google ao seu perfil."}), 403
        member = conn.execute("SELECT 1 FROM club_members WHERE club_id = ? AND username = ?", (club_id, username)).fetchone()
        if not member:
            return jsonify({"error": "Você precisa ser membro do clube para aceitar desafios."}), 403

        conn.execute("UPDATE club_challenges SET status = 'expired' WHERE club_id = ? AND status = 'open' AND created_at < datetime('now', '-1 day')", (club_id,))
        ch = conn.execute(
            "SELECT creator, time_control, mode, status, game_id FROM club_challenges WHERE id = ? AND club_id = ?",
            (challenge_id, club_id)
        ).fetchone()
        if not ch:
            return jsonify({"error": "Desafio não encontrado."}), 404
        if not google_account_is_linked(conn, ch['creator']):
            return jsonify({"error": "Para jogar online, os dois jogadores precisam vincular uma conta Google."}), 403

        creator = ch['creator']
        time_control = ch['time_control']
        challenge_mode = ch['mode'] or 'blitz'
        status = ch['status']
        existing_gid = ch['game_id']

        if status == 'accepted' and existing_gid:
            return jsonify({"success": True, "game_id": existing_gid})
        if status != 'open':
            return jsonify({"error": "Desafio já aceito ou cancelado."}), 400
        if creator == username:
            return jsonify({"error": "Você não pode aceitar seu próprio desafio."}), 400
        calibrated = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE username IN (?, ?) AND calibrated = 1 AND google_sub IS NOT NULL",
            (creator, username)
        ).fetchone()['n']
        if calibrated != 2:
            return jsonify({"error": "Desafios ranqueados de clube exigem os dois jogadores calibrados e com Google vinculado."}), 403
        active = conn.execute(
            "SELECT 1 FROM games WHERE status = 'active' AND (white_user IN (?, ?) OR black_user IN (?, ?)) LIMIT 1",
            (creator, username, creator, username)
        ).fetchone()
        if active:
            return jsonify({"error": "Um dos jogadores já está em uma partida ativa."}), 409
        if time_control not in TIME_CONTROLS:
            return jsonify({"error": "Controle de tempo do desafio é inválido."}), 400

        t_parts = time_control.split(',')
        time_initial = int(t_parts[0])
        time_increment = int(t_parts[1]) if len(t_parts) > 1 else 0
        game_id = secrets.token_urlsafe(8)

        white_user = creator if random.random() < 0.5 else username
        black_user = username if white_user == creator else creator

        is_bermuda = challenge_mode == 'classic'
        bermuda_mode = categorize_time_control(time_initial, time_increment) if is_bermuda else ''
        if is_bermuda and bermuda_mode not in CLASSIC_MODES:
            return jsonify({"error": "Este ritmo não vale para o rating Bermuda."}), 400
        conn.execute('''
            INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,
                              time_initial, time_increment, white_time, black_time, last_move_time,
                              fen, history, turn, status, rated, classic_mode)
            VALUES (?, ?, ?, ?, 'random', 'pvp', ?, ?, ?, ?, ?, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', '[]', 'w', 'active', ?, ?)
        ''', (game_id, white_user, black_user, creator, time_initial, time_increment,
              float(time_initial), float(time_initial), time.time(), 0 if is_bermuda else 1, bermuda_mode))

        claimed = conn.execute(
            "UPDATE club_challenges SET status = 'accepted', game_id = ? WHERE id = ? AND club_id = ? AND status = 'open'",
            (game_id, challenge_id, club_id)
        )
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Desafio já aceito ou cancelado."}), 409

    return jsonify({"success": True, "game_id": game_id, "white_user": white_user, "black_user": black_user})

@social_bp.route('/clubs/<int:club_id>/leave', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def clubs_leave(club_id):
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        c_row = conn.execute("SELECT leader FROM clubs WHERE id = ?", (club_id,)).fetchone()
        if not c_row:
            return jsonify({"error": "Clube não encontrado."}), 404
        leader = c_row['leader']
        if leader == username:
            next_leader = conn.execute(
                "SELECT username FROM club_members WHERE club_id = ? AND username != ? LIMIT 1",
                (club_id, username)
            ).fetchone()
            if next_leader:
                conn.execute("UPDATE clubs SET leader = ? WHERE id = ?", (next_leader['username'], club_id))
                conn.execute("UPDATE club_members SET role = 'leader' WHERE club_id = ? AND username = ?", (club_id, next_leader['username']))
                conn.execute("DELETE FROM club_members WHERE club_id = ? AND username = ?", (club_id, username))
                conn.execute("UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members WHERE club_id = ?) WHERE id = ?", (club_id, club_id))
            else:
                conn.execute("DELETE FROM club_messages WHERE club_id = ?", (club_id,))
                conn.execute("DELETE FROM club_challenges WHERE club_id = ?", (club_id,))
                conn.execute("DELETE FROM club_members WHERE club_id = ?", (club_id,))
                conn.execute("DELETE FROM clubs WHERE id = ?", (club_id,))
        else:
            conn.execute("DELETE FROM club_members WHERE club_id = ? AND username = ?", (club_id, username))
            conn.execute("UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members WHERE club_id = ?) WHERE id = ?", (club_id, club_id))

    return jsonify({"success": True, "message": "Você saiu do clube."})


@social_bp.route('/challenges/direct/cancel', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def cancel_direct_challenge():
    sender = session.get('username')
    data = request.get_json(silent=True) or {}
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    if not sender or challenge_id is None:
        return jsonify({"error": "Convite inválido."}), 400
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE direct_challenges SET status = 'cancelled', responded_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND sender = ? AND status = 'pending'", (challenge_id, sender))
        if updated.rowcount != 1:
            return jsonify({"error": "Convite não encontrado ou já respondido."}), 404
    return jsonify({"success": True})


@social_bp.route('/friends/remove', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def remove_friend():
    username = session.get('username')
    data = request.get_json(silent=True) or {}
    friend = str(data.get('friend', '')).strip()
    if not username or not friend:
        return jsonify({"error": "Amigo inválido."}), 400
    with get_db() as conn:
        conn.execute(
            "DELETE FROM friend_requests WHERE status = 'accepted' AND "
            "((sender = ? AND recipient = ?) OR (sender = ? AND recipient = ?))",
            (username, friend, friend, username))
    return jsonify({"success": True})


@social_bp.route('/clubs/<int:club_id>/cancel_challenge', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def clubs_cancel_challenge(club_id):
    username = session.get('username') or ''
    data = request.get_json(silent=True) or {}
    challenge_id = parse_bounded_integer(data.get('challenge_id'), 1, 2_147_483_647)
    if not username or challenge_id is None:
        return jsonify({"error": "Dados inválidos."}), 400
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE club_challenges SET status = 'cancelled' WHERE id = ? AND club_id = ? "
            "AND creator = ? AND status = 'open'", (challenge_id, club_id, username))
        if updated.rowcount != 1:
            return jsonify({"error": "Desafio não encontrado ou já aceito."}), 404
    return jsonify({"success": True})
