import hmac
import os
import secrets
import sqlite3
from flask import Blueprint, jsonify, request, session, redirect, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from core.db import IntegrityError, get_db
from core.config import APP_NAME, APP_VERSION, DATABASE_PERSISTENCE, DATABASE_PERSISTENT_EXPECTED, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, ADMIN_USERS
from core.auth_sessions import clear_remember_cookie, establish_authenticated_session, revoke_remember_token, revoke_user_sessions
from core.security import country_from_accept_language, get_csrf_token, login_throttle, password_meets_policy, rate_limit, validate_username

auth_bp = Blueprint('auth', __name__)
DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_hex(16))

def is_user_admin(username: str, conn=None) -> bool:
    if not username:
        return False
    if username.lower() in ADMIN_USERS:
        return True
    if conn is not None:
        row = conn.execute("SELECT is_admin FROM users WHERE username = ?", (username,)).fetchone()
        return bool(row and row['is_admin'] == 1)
    with get_db() as own_conn:
        row = own_conn.execute("SELECT is_admin FROM users WHERE username = ?", (username,)).fetchone()
        return bool(row and row['is_admin'] == 1)

def build_auth_payload(username: str):
    with get_db() as conn:
        user = conn.execute("""
                 SELECT id, username, display_name, display_name_changes, bio, coins, rating, inventory, calibrated, avatar, google_sub, google_email, country_code, country_locked, is_admin,
                     active_frame, active_banner, active_piece_skin, calibration_games, colorblind_mode, skip_animation, bgm_choice, confirm_moves, show_seal
            FROM users WHERE username = ?
        """, (username,)).fetchone()
        if not user:
            return None
        
        achievements_rows = conn.execute(
            "SELECT seal FROM achievements WHERE username = ? ORDER BY earned_at", (username,)
        ).fetchall()
        achievements = [r['seal'] for r in achievements_rows]
        
        # Calibração obrigatória foi excluída: rating começa em 400 e ajusta jogando.
        # Os campos abaixo ficam só por compatibilidade com clientes antigos.
        cal_games = user['calibration_games'] or 0
        return {
            "success": True,
            "user_id": user['id'],
            "username": username,
            "display_name": user['display_name'] or username,
            "display_name_changes": user['display_name_changes'] or 0,
            "bio": user['bio'] or '',
            "coins": user['coins'],
            "rating": user['rating'],
            "inventory": user['inventory'] or '[]',
            "achievements": achievements,
            "calibration_allowed": False,
            "calibration_games": cal_games,
            "calibrated": True,
            "avatar": user['avatar'] or '',
            "google_linked": bool(user['google_sub']),
            "google_email": user['google_email'] or '',
            "country_code": user['country_code'] or '',
            "country_locked": bool(user['country_locked']),
            "is_admin": bool(user['is_admin'] or is_user_admin(username, conn)),
            "active_frame": user['active_frame'] or '',
            "active_banner": user['active_banner'] or '',
            "active_piece_skin": user['active_piece_skin'] or '',
            "colorblind_mode": bool(user['colorblind_mode']),
            "skip_animation": bool(user['skip_animation']),
            "bgm_choice": user['bgm_choice'] or 1,
            "confirm_moves": bool(user['confirm_moves']),
            "show_seal": bool(user['show_seal']),
            "csrf_token": get_csrf_token(),
        }

@auth_bp.route('/register', methods=['POST'])
@rate_limit(max_requests=5, window_seconds=60)
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', ''))
    
    if not validate_username(username):
        return jsonify({"error": "O nome de usuário deve ter de 3 a 25 caracteres (letras, números, espaço, _ - ou .)."}), 400
    if not password_meets_policy(password):
        return jsonify({
            "error": "A senha deve ter de 7 a 128 caracteres e incluir pelo menos um símbolo."
        }), 400
        
    if username.lower() in {'admin', 'administrador', 'sistema', 'system', 'capybara', 'conta excluída'} or username.lower().startswith(('bot:', 'convidado_')):
        return jsonify({"error": "Este nome de usuário é reservado."}), 400
    pwd_hash = generate_password_hash(password)
    try:
        with get_db() as conn:
            if conn.execute("SELECT 1 FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone():
                return jsonify({"error": "Nome de usuário já está em uso."}), 409
            cursor = conn.cursor()
            initial_coins = 100
            initial_is_admin = 0

            cursor.execute(
                "INSERT INTO users (username, password, coins, rating, is_admin, country_code, country_locked) VALUES (?, ?, ?, 400, ?, '', 0)",
                (username, pwd_hash, initial_coins, initial_is_admin)
            )
            user_id = cursor.lastrowid
        response = jsonify({
            "success": True,
            "user_id": user_id,
            "coins": initial_coins,
            "rating": 400,
            "username": username,
            "is_admin": bool(initial_is_admin)
        })
        return establish_authenticated_session(username, response)
    except IntegrityError:
        return jsonify({"error": "Nome de usuário já está em uso."}), 409

@auth_bp.route('/login', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', ''))
    
    if not username or not password:
        return jsonify({"error": "Nick ou senha incorretos."}), 401

    client_ip = request.remote_addr or 'unknown'
    if login_throttle.is_blocked(client_ip, username):
        return jsonify({"error": "Muitas tentativas de login. Aguarde alguns minutos e tente de novo."}), 429

    with get_db() as conn:
        user = conn.execute(
            "SELECT id, username, password, coins, rating, inventory, calibrated, avatar FROM users WHERE username = ? COLLATE NOCASE",
            (username,)
        ).fetchone()
        if not user:
            # Hash de mentira: o tempo de resposta não revela se o nick existe.
            check_password_hash(DUMMY_PASSWORD_HASH, password)
            login_throttle.record_failure(client_ip, username)
            return jsonify({"error": "Nick ou senha incorretos."}), 401

        stored_password = user['password']
        valid_password = check_password_hash(stored_password, password) if stored_password.startswith(('pbkdf2:', 'scrypt:')) else hmac.compare_digest(stored_password.encode(), password.encode())
        if not valid_password:
            login_throttle.record_failure(client_ip, username)
            return jsonify({"error": "Nick ou senha incorretos."}), 401
        login_throttle.reset(client_ip, username)

        if not stored_password.startswith(('pbkdf2:', 'scrypt:')):
            conn.execute("UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(password), user['id']))
        conn.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user['id'],))
        username = user['username']

    payload = build_auth_payload(username)
    return establish_authenticated_session(username, jsonify(payload))

@auth_bp.route('/auth/me', methods=['GET'])
def auth_me():
    username = session.get('username')
    payload = build_auth_payload(username) if username else None
    if not payload:
        session.clear()
        return jsonify({"authenticated": False}), 401
    return jsonify(payload)

@auth_bp.route('/auth/country/detect', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def detect_country():
    """Contas com Google sem bandeira: define o país pela região do idioma do aparelho (uma única vez)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para continuar."}), 401
    with get_db() as conn:
        user = conn.execute("SELECT google_sub, country_code FROM users WHERE username = ?", (username,)).fetchone()
        if not user or not user['google_sub']:
            return jsonify({"error": "Vincule uma conta Google para receber a bandeira."}), 403
        if user['country_code']:
            return jsonify({"country_code": user['country_code'], "detected": False})
        detected = country_from_accept_language(request.headers.get('Accept-Language', ''))
        if not detected:
            return jsonify({"country_code": "", "detected": False,
                            "message": "O idioma do aparelho não informa a região do país."})
        conn.execute("UPDATE users SET country_code = ?, country_locked = 1 WHERE username = ? AND country_code = ''",
                     (detected, username))
    return jsonify({"country_code": detected, "detected": True})


@auth_bp.route('/logout', methods=['POST'])
def logout():
    revoke_remember_token(request.cookies.get('capybara_remember'))
    session.clear()
    return clear_remember_cookie(jsonify({"success": True}))

@auth_bp.route('/auth/config', methods=['GET'])
def auth_config():
    configured = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
    return jsonify({
        "google_enabled": configured,
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "database": DATABASE_PERSISTENCE,
        "database_persistent_expected": DATABASE_PERSISTENT_EXPECTED,
        "csrf_token": get_csrf_token(),
    })


@auth_bp.route('/account/password', methods=['POST'])
def change_password():
    username = session.get('username')
    data = request.get_json(silent=True) or {}
    current = data.get('current_password', '')
    new = data.get('new_password', '')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not password_meets_policy(new):
        return jsonify({"error": "A senha deve ter de 7 a 128 caracteres e incluir pelo menos um símbolo."}), 400
    with get_db() as conn:
        user = conn.execute("SELECT password FROM users WHERE username = ?", (username,)).fetchone()
        stored = (user['password'] or '') if user else ''
        valid = isinstance(current, str) and stored.startswith(('pbkdf2:', 'scrypt:')) and check_password_hash(stored, current)
        if not valid:
            return jsonify({"error": "Senha atual incorreta."}), 403
        conn.execute(
            "UPDATE users SET password = ?, auth_version = auth_version + 1 WHERE username = ?",
            (generate_password_hash(new), username))
    revoke_user_sessions(username)
    session.clear()
    return clear_remember_cookie(jsonify({"success": True, "message": "Senha alterada. Entre novamente."}))


@auth_bp.route('/account/logout_all', methods=['POST'])
def logout_all():
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        conn.execute("UPDATE users SET auth_version = auth_version + 1 WHERE username = ?", (username,))
    revoke_user_sessions(username)
    session.clear()
    return clear_remember_cookie(jsonify({"success": True}))
