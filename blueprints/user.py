import base64
import binascii
import json
import os
import random
import re
import secrets
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash
from core.db import begin_scoped_transaction, get_db
from core.constants import (
    SHOP_ITEMS, PROMO_CODES, BOT_SEALS, CLASSIC_MODES, MISSION_DEFINITIONS,
    MISSION_ITEMS, MISSION_ITEM_BY_MISSION,
    CLASSIC_LEGENDS, CLASSIC_OFFICIAL_BOTS, CLASSIC_BONUS_BOTS, CLASSIC_FIRST_NAMES,
    CLASSIC_LAST_NAMES, CLASSIC_STYLES
)
from core.bot_identity import classic_bot_country, classic_bot_identity
from core.security import rate_limit, parse_bounded_integer
from core.engine import elo_expected, apply_fide_rating_update
from blueprints.auth import is_user_admin
from core.auth_sessions import clear_remember_cookie, revoke_user_sessions

user_bp = Blueprint('user', __name__)

LANGUAGE_COLUMN_WHITELIST = {
    'pt': 'name_pt', 'en': 'name_en', 'es': 'name_es', 'fr': 'name_fr',
}

def parse_inventory(raw) -> set:
    try:
        parsed = json.loads(raw or '[]')
    except (TypeError, ValueError):
        return set()
    return {item for item in parsed if isinstance(item, str)} if isinstance(parsed, list) else set()
def user_is_calibrated(conn, username: str) -> bool:
    # Calibração obrigatória foi excluída: ninguém fica bloqueado por ela.
    # Mantido como função para os chamadores antigos não quebrarem.
    return True

def classic_bot_rating(bot_number: int) -> int:
    if len(CLASSIC_LEGENDS) < bot_number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
        return CLASSIC_OFFICIAL_BOTS[bot_number - len(CLASSIC_LEGENDS) - 1][1]
    if 700 < bot_number <= 700 + len(CLASSIC_BONUS_BOTS):
        return CLASSIC_BONUS_BOTS[bot_number - 701][1]
    return round(300 + (700 - bot_number) * 2550 / 699)

def ensure_classic_profile(username: str):
    with get_db() as conn:
        begin_scoped_transaction(conn, f"classic:{username}")
        cursor = conn.cursor()
        user = cursor.execute("SELECT rating, calibrated FROM users WHERE username = ?", (username,)).fetchone()
        seed_rating = 400
        cursor.executemany(
            "INSERT OR IGNORE INTO classic_profiles (username, mode, rating) VALUES (?, ?, ?)",
            [(username, mode, seed_rating) for mode in CLASSIC_MODES]
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO missions (username, mission_id) VALUES (?, ?)",
            [(username, m[0]) for m in MISSION_DEFINITIONS]
        )
        row = cursor.execute("SELECT COUNT(*) as cnt FROM classic_bots WHERE username = ? AND mode = 'blitz'", (username,)).fetchone()
        if row and row['cnt'] >= 700:
            for mode in CLASSIC_MODES:
                if mode == 'blitz':
                    continue
                cursor.execute("""
                    INSERT OR IGNORE INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
                    SELECT username, bot_number, ?, name_pt, name_en, name_es, name_fr, rating, style
                    FROM classic_bots WHERE username = ? AND mode = 'blitz'
                """, (mode, username))
            bonus_rows = [
                (username, 700 + index, mode, name, name, name, name, rating, CLASSIC_STYLES[(index - 1) % len(CLASSIC_STYLES)])
                for index, (name, rating) in enumerate(CLASSIC_BONUS_BOTS, 1)
                for mode in CLASSIC_MODES
            ]
            cursor.executemany("""
                INSERT OR IGNORE INTO classic_bots
                    (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, bonus_rows)
            return

        bot_rows = []
        for bot_number in range(1, 701):
            if bot_number <= len(CLASSIC_LEGENDS):
                names = [CLASSIC_LEGENDS[bot_number - 1]] * 4
            elif bot_number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
                names = [CLASSIC_OFFICIAL_BOTS[bot_number - len(CLASSIC_LEGENDS) - 1][0]] * 4
            else:
                names = [classic_bot_identity(bot_number)[0]] * 4
            bot_rows.append((username, bot_number, 'blitz', *names, classic_bot_rating(bot_number), CLASSIC_STYLES[(bot_number - 1) % len(CLASSIC_STYLES)]))

        cursor.executemany("""
            INSERT OR IGNORE INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, bot_rows)

        for mode in CLASSIC_MODES:
            if mode == 'blitz':
                continue
            cursor.execute("""
                INSERT OR IGNORE INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
                SELECT username, bot_number, ?, name_pt, name_en, name_es, name_fr, rating, style
                FROM classic_bots WHERE username = ? AND mode = 'blitz'
            """, (mode, username))
        bonus_rows = [
            (username, 700 + index, mode, name, name, name, name, rating, CLASSIC_STYLES[(index - 1) % len(CLASSIC_STYLES)])
            for index, (name, rating) in enumerate(CLASSIC_BONUS_BOTS, 1)
            for mode in CLASSIC_MODES
        ]
        cursor.executemany("""
            INSERT OR IGNORE INTO classic_bots
                (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, bonus_rows)

def simulate_classic_bots(username: str, mode: str = 'blitz'):
    with get_db() as conn:
        begin_scoped_transaction(conn, f"classic:{username}:{mode}")
        cursor = conn.cursor()
        profile = cursor.execute(
            "SELECT last_simulation, CAST((julianday('now') - julianday(last_simulation)) * 1440 AS INTEGER) as elapsed FROM classic_profiles WHERE username = ? AND mode = ?",
            (username, mode)
        ).fetchone()
        if not profile:
            return
        elapsed_minutes = profile['elapsed'] or 0
        rounds = min(10, elapsed_minutes // 10)
        if not rounds:
            return
        claimed = cursor.execute(
            "UPDATE classic_profiles SET last_simulation = CURRENT_TIMESTAMP WHERE username = ? AND mode = ? AND last_simulation = ?",
            (username, mode, profile['last_simulation'])
        )
        if claimed.rowcount != 1:
            return

        bot_rows = cursor.execute("SELECT bot_number, rating FROM classic_bots WHERE username = ? AND mode = ?", (username, mode)).fetchall()
        ratings = {r['bot_number']: r['rating'] for r in bot_rows}

        for _ in range(rounds * 25):
            first_num = random.choice(list(ratings))
            first_r = ratings[first_num]
            opponents = [num for num, r in ratings.items() if abs(r - first_r) <= 250 and num != first_num]
            if not opponents:
                continue
            second_num = random.choice(opponents)
            second_r = ratings[second_num]

            expected_1 = elo_expected(first_r, second_r)
            score_1 = 1.0 if random.random() < expected_1 else 0.0

            k1 = 8 if first_r >= 2500 else (14 if first_r >= 1800 else 28)
            k2 = 8 if second_r >= 2500 else (14 if second_r >= 1800 else 28)

            ratings[first_num] = max(200, round(first_r + k1 * (score_1 - expected_1)))
            ratings[second_num] = max(200, round(second_r + k2 * ((1.0 - score_1) - (1.0 - expected_1))))

        cursor.executemany(
            "UPDATE classic_bots SET rating = ? WHERE username = ? AND mode = ? AND bot_number = ?",
            [(r, username, mode, num) for num, r in ratings.items()]
        )

@user_bp.route('/profile/avatar', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def update_avatar():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    avatar = data.get('avatar', '')
    if avatar == '':
        if not username:
            return jsonify({"error": "Não autenticado."}), 401
        with get_db() as conn:
            conn.execute("UPDATE users SET avatar = '' WHERE username = ?", (username,))
        return jsonify({"success": True, "avatar": ""})
    avatar = ''.join(avatar.split()) if isinstance(avatar, str) else avatar
    match = re.fullmatch(r'data:image/(png|jpe?g|webp);base64,([A-Za-z0-9+/=]+)', avatar) if isinstance(avatar, str) else None
    valid_image = False
    if match and len(avatar) <= 1_400_000:
        try:
            raw = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            raw = b''
        kind = match.group(1)
        valid_image = (
            (kind == 'png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or
            (kind in ('jpeg', 'jpg') and raw.startswith(b'\xff\xd8\xff')) or
            (kind == 'webp' and len(raw) >= 12 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP')
        ) and 0 < len(raw) <= 1_048_576
    if not username or not valid_image:
        return jsonify({"error": "Imagem inválida ou muito grande (máximo 1MB)."}), 400

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET avatar = ? WHERE username = ? COLLATE NOCASE", (avatar, username))
        if cursor.rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404

    return jsonify({"success": True, "avatar": avatar})

@user_bp.route('/profile/name', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def update_profile_name():
    username = session.get('username')
    data = request.get_json(silent=True) or {}
    display_name = str(data.get('display_name', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not display_name or len(display_name) > 30 or any(ord(char) < 32 or 0x202A <= ord(char) <= 0x202E or 0x2066 <= ord(char) <= 0x2069 for char in display_name):
        return jsonify({"error": "O nome de perfil deve ter entre 1 e 30 caracteres."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute(
            "SELECT display_name, display_name_changes, coins FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404

        current_name = user['display_name'] or username
        changes = user['display_name_changes'] or 0
        if display_name == current_name:
            return jsonify({
                "success": True,
                "display_name": current_name,
                "display_name_changes": changes,
                "coins": user['coins'],
                "charged": 0
            })

        charged = 0 if changes == 0 else 100
        if user['coins'] < charged:
            return jsonify({"error": "São necessárias 100 moedas para alterar o nome novamente."}), 400

        conn.execute(
            "UPDATE users SET display_name = ?, display_name_changes = ?, coins = coins - ? WHERE username = ?",
            (display_name, changes + 1, charged, username)
        )
        remaining_coins = user['coins'] - charged
    return jsonify({
        "success": True,
        "display_name": display_name,
        "display_name_changes": changes + 1,
        "coins": remaining_coins,
        "charged": charged
    })

@user_bp.route('/profile/bio', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def update_profile_bio():
    username = session.get('username')
    data = request.get_json(silent=True) or {}
    bio = str(data.get('bio', '')).strip()
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if len(bio) > 30 or any(ord(char) < 32 or 0x202A <= ord(char) <= 0x202E or 0x2066 <= ord(char) <= 0x2069 for char in bio):
        return jsonify({"error": "A bio deve ter no máximo 30 caracteres."}), 400

    with get_db() as conn:
        cursor = conn.execute("UPDATE users SET bio = ? WHERE username = ?", (bio, username))
        if cursor.rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404
    return jsonify({"success": True, "bio": bio})

@user_bp.route('/profile/settings', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def profile_settings():
    data = request.get_json(silent=True) or {}
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401

    updates = {}
    for field in ('colorblind_mode', 'skip_animation', 'confirm_moves', 'show_seal'):
        if field in data:
            if not isinstance(data[field], bool):
                return jsonify({"error": "Configuração inválida."}), 400
            updates[field] = 1 if data[field] else 0
    if 'bgm_choice' in data:
        bgm = parse_bounded_integer(data.get('bgm_choice'), 1, 4)
        if bgm is None:
            return jsonify({"error": "Opção de música inválida."}), 400
        updates['bgm_choice'] = bgm
    if not updates:
        return jsonify({"error": "Nenhuma configuração enviada."}), 400

    with get_db() as conn:
        assignments = ', '.join(f'{field} = ?' for field in updates)
        conn.execute(f"UPDATE users SET {assignments} WHERE username = ?",
                     (*updates.values(), username))
        row = conn.execute(
            "SELECT colorblind_mode, skip_animation, bgm_choice, confirm_moves, show_seal FROM users WHERE username = ?",
            (username,)).fetchone()
    if not row:
        return jsonify({"error": "Conta não encontrada."}), 404
    return jsonify({
        "success": True,
        "colorblind_mode": bool(row['colorblind_mode']),
        "skip_animation": bool(row['skip_animation']),
        "bgm_choice": row['bgm_choice'],
        "confirm_moves": bool(row['confirm_moves']),
        "show_seal": bool(row['show_seal']),
    })

@user_bp.route('/profile/country', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def set_profile_country():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    return jsonify({
        "error": "A bandeira é definida automaticamente pela região da conta Google e não pode ser alterada."
    }), 403

@user_bp.route('/profile/equip', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def profile_equip():
    data = request.get_json(silent=True) or {}
    username = session.get('username')
    item_id = str(data.get('item', '')).strip()

    if not username:
        return jsonify({"error": "Usuário inválido."}), 400

    with get_db() as conn:
        user = conn.execute("SELECT inventory, active_frame, active_banner, active_piece_skin FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404

        inventory_items = parse_inventory(user['inventory'])
        current_frame = user['active_frame'] or ''
        current_banner = user['active_banner'] or ''
        current_piece_skin = user['active_piece_skin'] or ''

        if not item_id:
            slot = str(data.get('slot', '')).strip()
            columns = {'frame': 'active_frame', 'banner': 'active_banner', 'skin': 'active_piece_skin'}
            if slot not in columns:
                return jsonify({"error": "Informe qual item deseja desequipar."}), 400
            conn.execute(f"UPDATE users SET {columns[slot]} = '' WHERE username = ?", (username,))
            if slot == 'frame': current_frame = ''
            elif slot == 'banner': current_banner = ''
            else: current_piece_skin = ''
            return jsonify({"success": True, "active_frame": current_frame, "active_banner": current_banner, "active_piece_skin": current_piece_skin})

        if item_id not in inventory_items or (item_id not in SHOP_ITEMS and item_id not in MISSION_ITEMS):
            return jsonify({"error": "Você ainda não possui este item."}), 400

        if item_id.startswith('frame_'):
            current_frame = item_id
            conn.execute("UPDATE users SET active_frame = ? WHERE username = ?", (current_frame, username))
        elif item_id.startswith('banner_'):
            current_banner = item_id
            conn.execute("UPDATE users SET active_banner = ? WHERE username = ?", (current_banner, username))
        elif item_id.startswith('skin_'):
            current_piece_skin = item_id
            conn.execute("UPDATE users SET active_piece_skin = ? WHERE username = ?", (current_piece_skin, username))
        else:
            return jsonify({"error": "Item não equipável."}), 400

    return jsonify({"success": True, "active_frame": current_frame, "active_banner": current_banner, "active_piece_skin": current_piece_skin})

@user_bp.route('/account/reset', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=300)
def reset_account():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    if not username or data.get('confirmation') != 'RESET_ACCOUNT':
        return jsonify({"error": "Confirmação de reinício inválida."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT password, google_sub FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        if not user['google_sub']:
            supplied = data.get('password', '')
            stored = user['password'] or ''
            valid = isinstance(supplied, str) and stored.startswith(('pbkdf2:', 'scrypt:')) and check_password_hash(stored, supplied)
            if not valid:
                return jsonify({"error": "Digite sua senha para reiniciar a conta."}), 403
        conn.execute("UPDATE users SET coins = 100, rating = 400, promo_count = 0, display_name = username, display_name_changes = 0, inventory = '[]', is_admin = 0, calibrated = 1, calibration_games = 0, avatar = '', bio = '', active_frame = '', active_banner = '', active_piece_skin = '', calib1_results = '[]', calib_base_rating = 0, calib2_games = 0, auth_version = auth_version + 1 WHERE username = ?", (username,))
        for table, column in (
            ('achievements', 'username'), ('missions', 'username'), ('mission_awards', 'username'),
            ('classic_profiles', 'username'), ('classic_bots', 'username'),
            ('game_rating_results', 'username'), ('game_coin_awards', 'username'),
            ('ranked_queue', 'username'), ('user_presence', 'username'), ('auth_sessions', 'username'),
            ('club_join_requests', 'username'),
        ):
            conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (username,))
        # Códigos de uso limitado (max_global_uses) guardam o resgate, anonimizado, para o limite global valer mesmo após excluir a conta.
        limited_codes = [code for code, cfg in PROMO_CODES.items() if cfg.get('max_global_uses') is not None]
        marks = ','.join(['?'] * len(limited_codes)) or "''"
        conn.execute(f"DELETE FROM promo_redemptions WHERE username = ? AND code NOT IN ({marks})", (username, *limited_codes))
        club_ids = [r['club_id'] for r in conn.execute(
            "SELECT club_id FROM club_members WHERE username = ?", (username,)).fetchall()]
        conn.execute("DELETE FROM club_members WHERE username = ?", (username,))
        for club_id in club_ids:
            conn.execute(
                "UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members WHERE club_id = ?) WHERE id = ?",
                (club_id, club_id))
        for table, first, second in (
            ('friend_requests', 'sender', 'recipient'), ('messages', 'sender', 'recipient'),
            ('direct_challenges', 'sender', 'recipient'), ('gift_requests', 'sender', 'recipient'),
            ('rematch_requests', 'requester', 'opponent'),
        ):
            conn.execute(f"DELETE FROM {table} WHERE {first} = ? OR {second} = ?", (username, username))
        conn.execute(
            "UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Conta reiniciada.' "
            "WHERE status IN ('active', 'waiting') AND (white_user = ? OR black_user = ? OR creator_user = ?)",
            (username, username, username))
    session.clear()
    return clear_remember_cookie(jsonify({"success": True, "message": "Conta reiniciada com sucesso."}))

@user_bp.route('/account/delete', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def delete_account():
    """Exclui a conta e os dados pessoais (exigência da Play Store e direito da LGPD, art. 18)."""
    data = request.get_json(silent=True) or {}
    username = session.get('username')
    if not username or data.get('confirmation') != username:
        return jsonify({"error": "Digite o seu nome de usuário para confirmar a exclusão."}), 400

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT password, google_sub FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            session.clear()
            return jsonify({"error": "Conta não encontrada."}), 404
        # Contas só com senha precisam provar a senha; contas vinculadas ao Google já provaram a identidade no login.
        if not user['google_sub']:
            password = str(data.get('password', ''))
            stored = user['password'] or ''
            valid = check_password_hash(stored, password) if stored.startswith(('pbkdf2:', 'scrypt:')) else False
            if not valid:
                return jsonify({"error": "Senha incorreta."}), 403

        conn.execute(
            "UPDATE clubs SET member_count = member_count - 1 "
            "WHERE leader != ? AND id IN (SELECT club_id FROM club_members WHERE username = ?)", (username, username))
        for table, column in (
            ('achievements', 'username'), ('user_presence', 'username'), ('ranked_queue', 'username'),
            ('club_members', 'username'), ('game_aborts', 'username'), ('classic_profiles', 'username'),
            ('classic_bots', 'username'), ('game_rating_results', 'username'), ('missions', 'username'),
            ('club_messages', 'sender'), ('club_challenges', 'creator'), ('game_chat', 'sender'), ('mission_awards', 'username'),
            ('auth_sessions', 'username'), ('club_join_requests', 'username'), ('game_coin_awards', 'username'),
        ):
            conn.execute(f"DELETE FROM {table} WHERE {column} = ?", (username,))
        for table, first, second in (
            ('friend_requests', 'sender', 'recipient'), ('direct_challenges', 'sender', 'recipient'),
            ('messages', 'sender', 'recipient'), ('gift_requests', 'sender', 'recipient'),
            ('rematch_requests', 'requester', 'opponent'),
        ):
            conn.execute(f"DELETE FROM {table} WHERE {first} = ? OR {second} = ?", (username, username))
        led_clubs = [row['id'] for row in conn.execute("SELECT id FROM clubs WHERE leader = ?", (username,)).fetchall()]
        for club_id in led_clubs:
            for table in ('club_members', 'club_messages', 'club_challenges', 'club_join_requests'):
                conn.execute(f"DELETE FROM {table} WHERE club_id = ?", (club_id,))
            conn.execute("DELETE FROM clubs WHERE id = ?", (club_id,))
        conn.execute(
            "UPDATE games SET status = 'aborted', winner = 'aborted', termination_reason = 'Conta excluída.' "
            "WHERE status IN ('active', 'waiting') AND (white_user = ? OR black_user = ? OR creator_user = ?)",
            (username, username, username))
        for column in ('white_user', 'black_user', 'creator_user'):
            conn.execute(f"UPDATE games SET {column} = 'Conta excluída' WHERE {column} = ?", (username,))
        # O código promocional de uso único continua "usado", agora sem identificar ninguém.
        conn.execute("UPDATE promo_redemptions SET username = ? WHERE username = ?", (f"excluida-{secrets.token_hex(6)}", username))
        conn.execute("DELETE FROM users WHERE username = ?", (username,))

    session.clear()
    return clear_remember_cookie(jsonify({"success": True}))

@user_bp.route('/calibrate', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def calibrate():
    return jsonify({"error": "O rating é calibrado automaticamente ao concluir duas partidas contra os bots oficiais iniciais."}), 410

@user_bp.route('/purchase', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def purchase():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    item = str(data.get('item', '')).strip()
    price = SHOP_ITEMS.get(item)

    if item in MISSION_ITEMS:
        return jsonify({"error": "Este item é exclusivo de missão: complete a missão para desbloquear."}), 403
    if price is None:
        return jsonify({"error": "Item inválido."}), 400

    with get_db() as conn:
        begin_scoped_transaction(conn, f"user:{username}")
        user = conn.execute("SELECT coins, inventory FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404
        coins = user['coins']
        inventory = parse_inventory(user['inventory'])
        if item in inventory:
            return jsonify({"success": True, "already_owned": True, "coins": coins, "inventory": sorted(inventory)})
        if coins < price:
            return jsonify({"error": "Camarcoins insuficientes."}), 400
        inventory.add(item)
        remaining_coins = coins - price
        updated = conn.execute(
            "UPDATE users SET coins = coins - ?, inventory = ? WHERE username = ? AND coins >= ?",
            (price, json.dumps(sorted(inventory)), username, price)
        )
        if updated.rowcount != 1:
            return jsonify({"error": "Camarcoins insuficientes."}), 400

    return jsonify({"success": True, "coins": remaining_coins, "inventory": sorted(inventory)})

@user_bp.route('/redeem_promo', methods=['POST'])
@rate_limit(max_requests=6, window_seconds=60)
def redeem_promo():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code', '')).strip().lower()
    username = session.get('username') or ''

    if not username or not code:
        return jsonify({"error": "Dados inválidos."}), 400

    promo_config = PROMO_CODES.get(code)
    if not promo_config:
        return jsonify({"error": "Código promocional inválido ou expirado."}), 400

    if promo_config.get('admin_only') and not is_user_admin(username):
        return jsonify({"error": f"O código '{code}' é restrito ao Administrador do sistema."}), 403

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT id, coins, inventory FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return jsonify({"error": "Conta não encontrada."}), 404

        used = conn.execute("SELECT 1 FROM promo_redemptions WHERE code = ? AND username = ?", (code, username)).fetchone()
        if used:
            return jsonify({"error": "Este código já foi usado nesta conta."}), 400

        max_global = promo_config.get('max_global_uses')
        if max_global is not None:
            g_count = conn.execute("SELECT COUNT(DISTINCT username) as cnt FROM promo_redemptions WHERE code = ?", (code,)).fetchone()
            if g_count and g_count['cnt'] >= max_global:
                return jsonify({"error": f"Limite global de {max_global} utilizadores atingido para este código."}), 400

        conn.execute("INSERT INTO promo_redemptions (code, username) VALUES (?, ?)", (code, username))
        response_data = {"success": True}

        if promo_config['type'] == 'unlock_all':
            owned_items = parse_inventory(user['inventory']) | set(SHOP_ITEMS.keys()) | set(MISSION_ITEMS.keys())
            set_coins = promo_config.get('set_coins')
            if set_coins is not None:
                conn.execute("UPDATE users SET inventory = ?, coins = ? WHERE username = ?", (json.dumps(sorted(owned_items)), int(set_coins), username))
            else:
                conn.execute("UPDATE users SET inventory = ? WHERE username = ?", (json.dumps(sorted(owned_items)), username))
            response_data['inventory'] = sorted(owned_items)
            if set_coins is not None:
                response_data['coins'] = int(set_coins)
            response_data['message'] = "Todos os itens da loja foram liberados com sucesso!"
        elif promo_config['type'] == 'coins':
            amount = promo_config['amount']
            new_coins = user['coins'] + amount
            conn.execute("UPDATE users SET coins = ?, promo_count = promo_count + 1 WHERE username = ?", (new_coins, username))
            response_data['coins'] = new_coins
            response_data['message'] = f"+{amount} Camarcoins adicionadas com sucesso à sua conta!"

    return jsonify(response_data)

def _mission_item_info(mission_id):
    """Item cosmético exclusivo ligado a uma missão (ou None)."""
    item = MISSION_ITEM_BY_MISSION.get(mission_id)
    if not item:
        return None
    name, _mission, rarity = MISSION_ITEMS[item]
    return {"id": item, "name": name, "rarity": rarity}


def _grant_mission_items(conn, username, mission_ids):
    """Entrega ao inventário os itens exclusivos das missões resgatadas. Devolve (novos, inventário)."""
    row = conn.execute("SELECT inventory FROM users WHERE username = ?", (username,)).fetchone()
    inventory = parse_inventory(row['inventory'] if row else '[]')
    granted = []
    for mission_id in mission_ids:
        info = _mission_item_info(mission_id)
        if info and info['id'] not in inventory:
            inventory.add(info['id'])
            granted.append(info)
    if granted:
        conn.execute("UPDATE users SET inventory = ? WHERE username = ?", (json.dumps(sorted(inventory)), username))
    return granted, sorted(inventory)


_STUDY_PUZZLE_THEMES = None

def _study_puzzle_themes():
    """Mapa id -> tema dos problemas de Estudos, lido do arquivo servido ao cliente."""
    global _STUDY_PUZZLE_THEMES
    if _STUDY_PUZZLE_THEMES is None:
        path = os.path.join(os.path.dirname(__file__), '..', 'static', 'capybara-puzzles.js')
        try:
            raw = open(path, encoding='utf-8').read().strip()
            puzzles = json.loads(raw.removeprefix('window.CAPYBARA_PUZZLES = ').removesuffix(';'))
            _STUDY_PUZZLE_THEMES = {p['id']: p['theme'] for p in puzzles}
        except (OSError, ValueError, KeyError, TypeError):
            _STUDY_PUZZLE_THEMES = {}
    return _STUDY_PUZZLE_THEMES


_GAMBIT_EXERCISE_THEMES = None

def _gambit_exercise_themes():
    """Mapa id do exercício -> gambito, lido do arquivo servido ao cliente."""
    global _GAMBIT_EXERCISE_THEMES
    if _GAMBIT_EXERCISE_THEMES is None:
        path = os.path.join(os.path.dirname(__file__), '..', 'static', 'capybara-gambits.js')
        try:
            raw = open(path, encoding='utf-8').read().strip()
            gambits = json.loads(raw.removeprefix('window.CAPYBARA_GAMBITS = ').removesuffix(';'))
            _GAMBIT_EXERCISE_THEMES = {
                exercise['id']: gambit['id']
                for gambit in gambits for exercise in gambit['exercises']
            }
        except (OSError, ValueError, KeyError, TypeError):
            _GAMBIT_EXERCISE_THEMES = {}
    return _GAMBIT_EXERCISE_THEMES


@user_bp.route('/studies/progress', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def sync_study_progress():
    """Sincroniza os problemas resolvidos e atualiza as missões de Estudos."""
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = request.get_json(silent=True) or {}
    solved_ids = data.get('solved_ids') or []
    gambit_ids = data.get('gambit_ids') or []
    if (not isinstance(solved_ids, list) or len(solved_ids) > 2500
            or not isinstance(gambit_ids, list) or len(gambit_ids) > 500):
        return jsonify({"error": "Progresso de Estudos inválido."}), 400
    themes_by_id = _study_puzzle_themes()
    valid = []
    seen = set()
    for puzzle_id in solved_ids:
        if isinstance(puzzle_id, str) and puzzle_id in themes_by_id and puzzle_id not in seen:
            seen.add(puzzle_id)
            valid.append((username, puzzle_id, themes_by_id[puzzle_id]))
    gambit_themes_by_id = _gambit_exercise_themes()
    for exercise_id in gambit_ids:
        if isinstance(exercise_id, str) and exercise_id in gambit_themes_by_id and exercise_id not in seen:
            seen.add(exercise_id)
            valid.append((username, exercise_id, 'gambit_' + gambit_themes_by_id[exercise_id]))
    study_themes = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king']
    gambit_ids_all = ['kings', 'queens', 'evans', 'danish', 'scotch',
                      'budapest', 'benko', 'latvian', 'englund', 'smith-morra']
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) VALUES (?, ?, ?)", valid)
        conn.executemany(
            "INSERT OR IGNORE INTO missions (username, mission_id) VALUES (?, ?)",
            [(username, mission[0]) for mission in MISSION_DEFINITIONS])
        counts = {theme: 0 for theme in study_themes}
        gambit_counts = {gambit_id: 0 for gambit_id in gambit_ids_all}
        for row in conn.execute(
                "SELECT theme, COUNT(*) AS n FROM study_solved WHERE username = ? GROUP BY theme",
                (username,)).fetchall():
            if row['theme'] in counts:
                counts[row['theme']] = row['n']
            elif row['theme'].startswith('gambit_') and row['theme'][7:] in gambit_counts:
                gambit_counts[row['theme'][7:]] = row['n']
        computed = {
            'study_solved': sum(counts.values()),
            'study_mate': counts['mate1'] + counts['mate2'] + counts['mate3'],
            'study_each_theme': min(counts.values()) if counts else 0,
        }
        for theme in study_themes:
            computed[f'study_{theme}'] = counts[theme]
        computed['gambit_solved'] = sum(gambit_counts.values())
        computed['gambit_each'] = min(gambit_counts.values()) if gambit_counts else 0
        for gambit_id in gambit_ids_all:
            computed[f'gambit_{gambit_id}'] = gambit_counts[gambit_id]
        rows = {
            row['mission_id']: row for row in conn.execute(
                "SELECT mission_id, progress, completed FROM missions WHERE username = ?",
                (username,)).fetchall()
        }
        newly_completed = []
        for mission_id, _title, target, _reward, _difficulty, event_key in MISSION_DEFINITIONS:
            if event_key not in computed:
                continue
            current = rows.get(mission_id)
            if not current:
                continue
            progress = min(target, computed[event_key])
            completed = int(bool(current['completed']) or progress >= target)
            if progress != current['progress'] or completed != current['completed']:
                conn.execute(
                    "UPDATE missions SET progress = ?, completed = ? WHERE username = ? AND mission_id = ?",
                    (progress, completed, username, mission_id))
            if completed and not current['completed']:
                newly_completed.append(mission_id)
                conn.execute(
                    "INSERT INTO mission_awards (username, mission_id, game_id) VALUES (?, ?, NULL)",
                    (username, mission_id))
    return jsonify({
        "success": True,
        "solved": computed['study_solved'],
        "by_theme": counts,
        "gambit_solved": computed['gambit_solved'],
        "by_gambit": gambit_counts,
        "newly_completed": newly_completed,
    })


@user_bp.route('/missions', methods=['GET'])
def list_missions():
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Não autenticado.", "missions": []}), 401

    ensure_classic_profile(username)
    with get_db() as conn:
        rows = conn.execute("SELECT mission_id, progress, completed, claimed FROM missions WHERE username = ?", (username,)).fetchall()
        row_dict = {r['mission_id']: dict(r) for r in rows}
        # Onde cada missão foi conquistada (partida, adversário e resultado), para o jogador poder conferir.
        earned_notes = {}
        for award in conn.execute(
            """SELECT a.mission_id, a.awarded_at, g.white_user, g.black_user, g.winner, g.termination_reason
               FROM mission_awards a LEFT JOIN games g ON g.id = a.game_id
               WHERE a.username = ? ORDER BY a.id""", (username,)
        ).fetchall():
            if award['mission_id'] >= 61:
                earned_notes[award['mission_id']] = f"Conquistada nos Gambitos · {(award['awarded_at'] or '')[:10]}"
            elif award['mission_id'] >= 41:
                earned_notes[award['mission_id']] = f"Conquistada nos Estudos · {(award['awarded_at'] or '')[:10]}"
            elif award['white_user']:
                opponent = award['black_user'] if award['white_user'] == username else award['white_user']
                side = 'white' if award['white_user'] == username else 'black'
                outcome = 'vitória' if award['winner'] == side else ('empate' if award['winner'] == 'draw' else 'derrota')
                earned_notes[award['mission_id']] = f"Conquistada contra {opponent} · {outcome} · {(award['awarded_at'] or '')[:10]}"

    return jsonify({"missions": [{
        "id": mission[0], "title": mission[1], "target": mission[2],
        "reward": mission[3], "difficulty": mission[4],
        "progress": min(row_dict.get(mission[0], {}).get('progress', 0), mission[2]),
        "completed": row_dict.get(mission[0], {}).get('completed', 0),
        "claimed": row_dict.get(mission[0], {}).get('claimed', 0),
        "earned_note": earned_notes.get(mission[0], ""),
        "item": _mission_item_info(mission[0])
    } for mission in MISSION_DEFINITIONS]})

@user_bp.route('/missions/claim', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def claim_mission():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    mission_id = parse_bounded_integer(data.get('mission_id'), 1, 100000)

    if not username or mission_id is None:
        return jsonify({"error": "Missão inválida."}), 400

    mission = next((m for m in MISSION_DEFINITIONS if m[0] == mission_id), None)
    if not mission:
        return jsonify({"error": "Missão não encontrada."}), 404

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT progress, completed, claimed FROM missions WHERE username = ? AND mission_id = ?",
            (username, mission_id)
        ).fetchone()
        if not row or row['completed'] == 0 or row['claimed'] == 1:
            return jsonify({"error": "Missão ainda não disponível para resgate."}), 400

        u_row = conn.execute("SELECT coins FROM users WHERE username = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404
        coins = u_row['coins']
        cursor = conn.execute(
            "UPDATE missions SET claimed = 1 WHERE username = ? AND mission_id = ? AND completed = 1 AND claimed = 0",
            (username, mission_id)
        )
        if cursor.rowcount != 1:
            return jsonify({"error": "Esta recompensa já foi resgatada."}), 409
        conn.execute("UPDATE users SET coins = coins + ? WHERE username = ?", (mission[3], username))
        granted, inventory_now = _grant_mission_items(conn, username, [mission_id])

    return jsonify({"success": True, "coins": coins + mission[3], "reward": mission[3], "items": granted, "inventory": inventory_now})

@user_bp.route('/missions/claim_all', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def claim_all_missions():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    if not username:
        return jsonify({"error": "Conta inválida."}), 400

    rewards = {mission[0]: mission[3] for mission in MISSION_DEFINITIONS}

    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        u_row = conn.execute("SELECT coins FROM users WHERE username = ?", (username,)).fetchone()
        if not u_row:
            return jsonify({"error": "Conta não encontrada."}), 404

        rows = conn.execute(
            "SELECT mission_id FROM missions WHERE username = ? AND completed = 1 AND claimed = 0",
            (username,)
        ).fetchall()

        total = 0
        count = 0
        claimed_ids = []
        for row in rows:
            mission_id = row['mission_id']
            if mission_id not in rewards:
                continue
            cursor = conn.execute(
                "UPDATE missions SET claimed = 1 WHERE username = ? AND mission_id = ? AND completed = 1 AND claimed = 0",
                (username, mission_id)
            )
            if cursor.rowcount == 1:
                total += rewards[mission_id]
                count += 1
                claimed_ids.append(mission_id)

        if count == 0:
            return jsonify({"success": True, "coins": u_row['coins'], "reward": 0, "count": 0, "items": []})

        conn.execute("UPDATE users SET coins = coins + ? WHERE username = ?", (total, username))
        coins = u_row['coins'] + total
        granted_all, inventory_now = _grant_mission_items(conn, username, claimed_ids)

    return jsonify({"success": True, "coins": coins, "reward": total, "count": count, "items": granted_all, "inventory": inventory_now})

@user_bp.route('/classic/ranking', methods=['GET'])
def classic_ranking():
    username = session.get('username') or ''
    language = request.args.get('language', 'pt')
    mode = request.args.get('mode', 'blitz')
    if mode not in CLASSIC_MODES:
        mode = 'blitz'
    if not username:
        return jsonify({"error": "Ranking inválido."}), 400

    with get_db() as conn:
        if not user_is_calibrated(conn, username):
            return jsonify({"error": "Conclua duas partidas de calibração antes de acessar o modo clássico."}), 403

    ensure_classic_profile(username)
    simulate_classic_bots(username, mode)

    with get_db() as conn:
        p_row = conn.execute("SELECT rating FROM classic_profiles WHERE username = ? AND mode = ?", (username, mode)).fetchone()
        player_rating = p_row['rating'] if p_row else 400
        col_name = LANGUAGE_COLUMN_WHITELIST.get(language, "name_pt")
        bot_rows = conn.execute(
            f"SELECT bot_number, {col_name} as bname, rating, style FROM classic_bots WHERE username = ? AND mode = ? ORDER BY rating DESC, bot_number ASC",
            (username, mode)
        ).fetchall()
        bots = [{"rank": idx, "number": r['bot_number'], "name": r['bname'], "rating": r['rating'], "style": r['style'], "country": classic_bot_country(r['bot_number'])} for idx, r in enumerate(bot_rows, 1)]
        player_rank = 1 + sum(b["rating"] > player_rating for b in bots)

    with get_db() as conn:
        player_rows = conn.execute(
            "SELECT username, rating FROM classic_profiles WHERE mode = ? ORDER BY rating DESC LIMIT 100",
            (mode,)).fetchall()
    players = [{"rank": i, "name": r['username'], "rating": r['rating']} for i, r in enumerate(player_rows, 1)]
    return jsonify({"mode": mode, "player": {"name": username, "rating": player_rating, "rank": player_rank}, "bots": bots, "players": players})

@user_bp.route('/classic/result', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def classic_result():
    return jsonify({"error": "O resultado clássico é processado automaticamente ao encerrar a partida."}), 410

@user_bp.route('/classic/matchmake', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def classic_matchmake():
    data = request.get_json(silent=True) or {}
    username = session.get('username') or ''
    language = request.args.get('language') or data.get('language', 'pt')
    mode = data.get('mode', 'blitz')
    if mode not in CLASSIC_MODES:
        mode = 'blitz'
    if not username:
        return jsonify({"error": "Emparelhamento inválido."}), 400

    with get_db() as conn:
        if not user_is_calibrated(conn, username):
            return jsonify({"error": "Conclua duas partidas de calibração antes de buscar bots clássicos."}), 403

    min_offset = parse_bounded_integer(data.get('min_offset', -100), -100000, 200)
    max_offset = parse_bounded_integer(data.get('max_offset', 200), -300, 100000)
    if min_offset is None or max_offset is None or max_offset < min_offset:
        return jsonify({"error": "Faixa de rating inválida."}), 400
    # -9999 ou menos = aberto para baixo; 9999 ou mais = aberto para cima.
    # Mesmo com faixa aberta, o pareamento é aleatório dentro da faixa efetiva.
    open_below = min_offset <= -9999
    open_above = max_offset >= 9999
    exclude_bot_number = parse_bounded_integer(data.get('exclude_bot_number', 0), 0, 100000) or 0

    ensure_classic_profile(username)
    simulate_classic_bots(username, mode)
    with get_db() as conn:
        p_row = conn.execute("SELECT rating FROM classic_profiles WHERE username = ? AND mode = ?", (username, mode)).fetchone()
        player_rating = p_row['rating'] if p_row else 400
        col_name = LANGUAGE_COLUMN_WHITELIST.get(language, "name_pt")
        minimum_rating = 0 if open_below else max(0, player_rating + min_offset)
        maximum_rating = (
            2147483647 if open_above else max(0, player_rating + max_offset)
        )

        candidates = conn.execute(f"""
            SELECT bot_number, {col_name} as bname, rating, style
            FROM classic_bots
            WHERE username = ? AND mode = ? AND rating BETWEEN ? AND ?
            ORDER BY bot_number
        """, (username, mode, minimum_rating, maximum_rating)).fetchall()

    if not candidates:
        # Elo fora da escala dos bots (muito baixo ou muito alto): joga contra o bot mais próximo em vez de falhar.
        with get_db() as conn:
            span = conn.execute("SELECT MIN(rating) AS low, MAX(rating) AS high FROM classic_bots WHERE username = ? AND mode = ?", (username, mode)).fetchone()
            if span and span['low'] is not None and (player_rating < span['low'] or player_rating > span['high']):
                candidates = conn.execute(
                    f"""SELECT bot_number, {col_name} as bname, rating, style FROM classic_bots
                        WHERE username = ? AND mode = ? ORDER BY ABS(rating - ?), bot_number LIMIT 1""",
                    (username, mode, player_rating)
                ).fetchall()
    if not candidates:
        return jsonify({"error": "Nenhum adversário disponível nesta faixa."}), 404

    alternatives = [c for c in candidates if c['bot_number'] != exclude_bot_number]
    bot = random.choice(alternatives or candidates)
    return jsonify({"success": True, "mode": mode, "player_rating": player_rating, "bot": {"number": bot['bot_number'], "name": bot['bname'], "rating": bot['rating'], "style": bot['style'], "country": classic_bot_country(bot['bot_number'])}})

@user_bp.route('/classic/rematch', methods=['POST'])
@rate_limit(max_requests=15, window_seconds=60)
def classic_rematch():
    accepted = random.random() < 0.6
    return jsonify({"accepted": accepted})


@user_bp.route('/shop/catalog', methods=['GET'])
def shop_catalog():
    return jsonify({"items": [{"id": k, "price": v} for k, v in sorted(SHOP_ITEMS.items())],
                    "mission_items": sorted(MISSION_ITEMS)})
