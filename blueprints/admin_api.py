"""API interna de administracao (/admin-api/...) e Caixa de Presentes oficial (Beta 336).

Arquitetura Capybara Admin (Fase 1):
- O painel separado (capybara-admin) NUNCA escreve direto no banco de dados.
- Todas as operacoes passam por /admin-api/... autenticadas via ADMIN_API_SECRET,
  com controle de cargo (owner, admin, support, readonly), chave de idempotencia
  (X-Idempotency-Key) e registro imutavel em admin_audit_log.
- Os jogadores acessam apenas GET /player-gifts e POST /player-gifts/<id>/claim
  para resgatar presentes enviados pela administracao.
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import struct
import time

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from core.config import APP_NAME, APP_VERSION, USING_POSTGRES
from core.constants import SHOP_ITEMS
from core.db import begin_scoped_transaction, get_db
from core.metrics import burst_snapshot
from core.pentacoin import PENTACOIN_ITEMS
from core.security import rate_limit

admin_api_bp = Blueprint('admin_api', __name__)

_ONLINE_WINDOW_SECONDS = 90
_VALID_ROLES = {'owner', 'admin', 'support', 'readonly'}
_SUPPORT_MAX_CAMARCOINS = 500
_ADMIN_MAX_CAMARCOINS = 5000
_ADMIN_MAX_PENTACOINS = 50
_DEFAULT_GIFT_DAYS = 30


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso_str(dt: datetime.datetime) -> str:
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def _parse_utc_ts(raw) -> datetime.datetime | None:
    if not raw:
        return None
    text = str(raw).strip().replace('T', ' ')
    if text.endswith('Z'):
        text = text[:-1]
    if '+' in text:
        text = text.split('+', 1)[0].strip()
    if '.' in text:
        text = text.split('.', 1)[0].strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.datetime.strptime(text[:19], fmt).replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
    return None


def _format_inactivity(seconds: int | None, is_online: bool) -> str:
    if is_online:
        return 'Online agora'
    if seconds is None:
        return 'Nunca acessou'
    if seconds < 60:
        return f'{max(1, seconds)}s'
    minutes = seconds // 60
    if minutes < 60:
        return f'{minutes}m'
    hours = minutes // 60
    rem_min = minutes % 60
    if hours < 24:
        return f'{hours}h {rem_min}m' if rem_min else f'{hours}h'
    days = hours // 24
    rem_hours = hours % 24
    if days < 30:
        return f'{days}d {rem_hours}h' if rem_hours else f'{days}d'
    months = days // 30
    rem_days = days % 30
    return f'{months}me {rem_days}d' if rem_days else f'{months}me'


def _safe_int(val, default=0) -> int:
    try:
        if val is None or isinstance(val, bool):
            return default
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _verify_totp(secret_b32: str, code: str) -> bool:
    """TOTP de 6 digitos (RFC 6238), janela de +/- 1 passo."""
    code = (code or '').strip().replace(' ', '')
    if not secret_b32 or len(code) != 6 or not code.isdigit():
        return False
    key = base64.b32decode(secret_b32, casefold=True)
    step = int(time.time() // 30)
    for counter in (step - 1, step, step + 1):
        digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
        pos = digest[-1] & 0x0F
        num = struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF
        if secrets.compare_digest(f'{num % 1_000_000:06d}', code):
            return True
    return False


def _require_internal_api(allowed_roles=None):
    """Valida segredo compartilhado (ADMIN_API_SECRET) e cargo do operador."""
    expected = os.environ.get('ADMIN_API_SECRET', '').strip()
    if not expected:
        return None, (jsonify({'error': 'ADMIN_API_SECRET não configurado no servidor do jogo.'}), 503)
    sent = (request.headers.get('X-Admin-Api-Key') or '').strip()
    if not sent or not secrets.compare_digest(sent, expected):
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    operator = (request.headers.get('X-Admin-Operator') or 'owner').strip()[:50] or 'owner'
    role = (request.headers.get('X-Admin-Role') or 'owner').strip().lower()
    # Beta 338: para membro da equipe vale o banco, nao o cabecalho
    # (desativar ou rebaixar passa a valer na hora).
    with get_db() as conn:
        member = conn.execute(
            "SELECT role, is_active FROM admin_users WHERE CAST(username AS TEXT) = ?",
            (operator,),
        ).fetchone()
    if member:
        if str(member['is_active']).strip() != '1':
            return None, (jsonify({'error': 'Operador desativado.'}), 403)
        role = str(member['role']).strip().lower()
    if role not in _VALID_ROLES:
        return None, (jsonify({'error': 'Cargo administrativo inválido.'}), 403)
    if allowed_roles and role not in allowed_roles:
        return None, (jsonify({'error': f'Cargo "{role}" não tem permissão para esta ação.'}), 403)
    return {'operator': operator, 'role': role, 'ip': (request.remote_addr or '')[:64]}, None


def _check_idempotency(conn, key: str, endpoint: str):
    if not key:
        return None
    row = conn.execute(
        "SELECT response_json, status_code FROM admin_idempotency WHERE idempotency_key = ? AND endpoint = ?",
        (key[:120], endpoint),
    ).fetchone()
    if row:
        try:
            payload = json.loads(row['response_json'])
        except (TypeError, ValueError):
            payload = {'ok': True}
        return jsonify(payload), _safe_int(row['status_code'], 200)
    return None


def _save_idempotency(conn, key: str, endpoint: str, payload: dict, status_code: int) -> None:
    if not key:
        return
    conn.execute(
        """
        INSERT INTO admin_idempotency (idempotency_key, endpoint, response_json, status_code)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (idempotency_key) DO NOTHING
        """,
        (key[:120], endpoint, json.dumps(payload, ensure_ascii=False), status_code),
    )


def _record_audit(conn, operator: str, action: str, target_user: str, before_val: str, after_val: str, reason: str, ip: str, idem_key: str) -> None:
    conn.execute(
        """
        INSERT INTO admin_audit_log (
            operator_name, action, target_user, detail,
            before_val, after_val, reason, ip_address, idempotency_key
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            operator[:50],
            action[:60],
            target_user[:80],
            f"{before_val} -> {after_val}"[:500],
            before_val[:300],
            after_val[:300],
            reason[:300],
            ip[:64],
            idem_key[:120],
        ),
    )


# ---------------------------------------------------------------------------
# Endpoints internos (/admin-api/...) chamados apenas pelo capybara-admin
# ---------------------------------------------------------------------------

@admin_api_bp.route('/admin-api/health', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_health():
    ctx, err = _require_internal_api()
    if err:
        return err
    t0 = time.monotonic()
    with get_db() as conn:
        conn.execute('SELECT 1').fetchone()
    return jsonify({
        'ok': True,
        'service': 'capybarachess-admin-api',
        'app_name': APP_NAME,
        'version': APP_VERSION,
        'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
        'db_latency_ms': round((time.monotonic() - t0) * 1000.0, 2),
        'operator': ctx['operator'],
    })


@admin_api_bp.route('/admin-api/overview', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_overview():
    _, err = _require_internal_api()
    if err:
        return err
    now = _utc_now()
    cutoff_24h = _iso_str(now - datetime.timedelta(hours=24))
    cutoff_14d = _iso_str(now - datetime.timedelta(days=14))
    cutoff_15m = _iso_str(now - datetime.timedelta(minutes=15))

    with get_db() as conn:
        t0 = time.monotonic()
        conn.execute('SELECT 1').fetchone()
        db_ms = round((time.monotonic() - t0) * 1000.0, 2)

        users_rows = conn.execute(
            """
            SELECT u.username, u.coins, u.pentacoins, u.rating, u.last_login,
                   u.is_banned, p.last_seen_at
            FROM users u
            LEFT JOIN user_presence p ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            """
        ).fetchall()

        total_users = len(users_rows)
        online_now = active_24h = inactive_7d_plus = banned_count = 0
        total_coins = total_penta = 0
        for r in users_rows:
            total_coins += max(0, _safe_int(r['coins'], 0))
            total_penta += max(0, _safe_int(r['pentacoins'], 0))
            if str(r['is_banned'] if 'is_banned' in r.keys() else 0).strip() == '1':
                banned_count += 1
            dt = _parse_utc_ts(r['last_seen_at']) or _parse_utc_ts(r['last_login'])
            if dt is not None:
                diff = max(0, int((now - dt).total_seconds()))
                if diff <= _ONLINE_WINDOW_SECONDS:
                    online_now += 1
                if diff <= 86400:
                    active_24h += 1
                if diff > 7 * 86400:
                    inactive_7d_plus += 1

        games_24h = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM games WHERE CAST(created_at AS TEXT) >= ?", (cutoff_24h,)).fetchone()['c'])
        live_games = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM games WHERE CAST(status AS TEXT) IN ('active', 'waiting')").fetchone()['c'])
        ranked_q = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM ranked_queue WHERE CAST(COALESCE(heartbeat_at, queued_at) AS TEXT) >= ?", (cutoff_15m,)).fetchone()['c'])
        pending_gifts = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM player_gifts WHERE CAST(status AS TEXT) = 'pending'").fetchone()['c'])
        open_bugs = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM bug_reports WHERE CAST(status AS TEXT) IN ('open', 'investigating')").fetchone()['c'])

        daily_rows = conn.execute(
            """
            SELECT SUBSTR(CAST(created_at AS TEXT), 1, 10) AS day, COUNT(*) AS cnt
            FROM games WHERE CAST(created_at AS TEXT) >= ?
            GROUP BY SUBSTR(CAST(created_at AS TEXT), 1, 10) ORDER BY day ASC
            """,
            (cutoff_14d,),
        ).fetchall()

    return jsonify({
        'generated_at_utc': _iso_str(now) + ' UTC',
        'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
        'db_latency_ms': db_ms,
        'app_version': APP_VERSION,
        'users': {
            'total': total_users,
            'online_now': online_now,
            'active_24h': active_24h,
            'inactive_7d_plus': inactive_7d_plus,
            'banned': banned_count,
        },
        'games': {
            'live_count': live_games,
            'ranked_queue': ranked_q,
            'games_24h': games_24h,
            'daily_14d': [{'day': str(r['day']), 'games': _safe_int(r['cnt'])} for r in daily_rows if r['day']],
        },
        'economy': {
            'total_coins': total_coins,
            'total_pentacoins': total_penta,
            'pending_gifts': pending_gifts,
        },
        'reports': {
            'open_bugs': open_bugs,
        },
        'burst': burst_snapshot(),
    })


@admin_api_bp.route('/admin-api/players', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_players():
    _, err = _require_internal_api()
    if err:
        return err
    now = _utc_now()
    busca = (request.args.get('busca') or '').strip().lower()
    filter_mode = (request.args.get('filter') or 'all').strip().lower()
    sort_by = (request.args.get('sort') or 'last_seen').strip().lower()

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.username, u.display_name, u.coins, u.pentacoins, u.rating,
                   u.last_login, u.is_admin, u.is_banned, u.ban_reason, u.ban_expires_at,
                   p.last_seen_at
            FROM users u
            LEFT JOIN user_presence p ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            """
        ).fetchall()

    players = []
    for r in rows:
        uname = str(r['username'])
        dname = str(r['display_name'] or uname)
        if busca and busca not in uname.lower() and busca not in dname.lower():
            continue
        dt = _parse_utc_ts(r['last_seen_at']) or _parse_utc_ts(r['last_login'])
        diff = max(0, int((now - dt).total_seconds())) if dt else None
        is_online = diff is not None and diff <= _ONLINE_WINDOW_SECONDS
        is_banned = str(r['is_banned'] if 'is_banned' in r.keys() else 0).strip() == '1'

        if filter_mode == 'online' and not is_online:
            continue
        if filter_mode == 'inactive' and is_online:
            continue
        if filter_mode == 'banned' and not is_banned:
            continue

        players.append({
            'id': _safe_int(r['id']),
            'username': uname,
            'display_name': dname,
            'online': is_online,
            'inactive_seconds': diff,
            'inactive_label': _format_inactivity(diff, is_online),
            'last_seen_at': (_iso_str(dt) + ' UTC') if dt else '',
            'rating': _safe_int(r['rating'], 400),
            'coins': max(0, _safe_int(r['coins'], 0)),
            'pentacoins': max(0, _safe_int(r['pentacoins'], 0)),
            'is_admin': str(r['is_admin']).strip() == '1',
            'is_banned': is_banned,
            'ban_reason': str(r['ban_reason'] or ''),
            'ban_expires_at': str(r['ban_expires_at'] or ''),
        })

    if sort_by == 'rating':
        players.sort(key=lambda x: x['rating'], reverse=True)
    elif sort_by == 'coins':
        players.sort(key=lambda x: x['coins'], reverse=True)
    elif sort_by == 'inactivity':
        players.sort(key=lambda x: (x['inactive_seconds'] is None, x['inactive_seconds'] or 0), reverse=True)
    else:
        players.sort(key=lambda x: (x['inactive_seconds'] is None, x['inactive_seconds'] if x['inactive_seconds'] is not None else 10**12))

    return jsonify({'total': len(players), 'players': players[:200]})


@admin_api_bp.route('/admin-api/players/<username>', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_player_detail(username: str):
    _, err = _require_internal_api()
    if err:
        return err
    with get_db() as conn:
        user = conn.execute(
            """
            SELECT u.id, u.username, u.display_name, u.bio, u.coins, u.pentacoins, u.rating,
                   u.inventory, u.last_login, u.country_code, u.is_admin, u.is_banned,
                   u.ban_reason, u.ban_expires_at, p.last_seen_at
            FROM users u
            LEFT JOIN user_presence p ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            WHERE CAST(u.username AS TEXT) = ?
            """,
            (username,),
        ).fetchone()
        if not user:
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        bans = [
            dict(b) for b in conn.execute(
                "SELECT id, reason, banned_by, duration_hours, expires_at, is_active, unbanned_by, unbanned_at, created_at FROM player_bans WHERE CAST(username AS TEXT) = ? ORDER BY id DESC LIMIT 20",
                (username,),
            ).fetchall()
        ]
        gifts = [
            dict(g) for g in conn.execute(
                "SELECT id, gift_type, item_id, amount, message, sent_by, status, expires_at, claimed_at, created_at FROM player_gifts WHERE CAST(recipient AS TEXT) = ? ORDER BY id DESC LIMIT 20",
                (username,),
            ).fetchall()
        ]
    return jsonify({
        'player': {
            'id': _safe_int(user['id']),
            'username': str(user['username']),
            'display_name': str(user['display_name'] or user['username']),
            'coins': max(0, _safe_int(user['coins'], 0)),
            'pentacoins': max(0, _safe_int(user['pentacoins'], 0)),
            'rating': _safe_int(user['rating'], 400),
            'country_code': str(user['country_code'] or ''),
            'is_admin': str(user['is_admin']).strip() == '1',
            'is_banned': str(user['is_banned'] if 'is_banned' in user.keys() else 0).strip() == '1',
            'ban_reason': str(user['ban_reason'] or ''),
            'ban_expires_at': str(user['ban_expires_at'] or ''),
            'last_login': str(user['last_login'] or ''),
            'last_seen_at': str(user['last_seen_at'] or ''),
        },
        'bans': bans,
        'gifts': gifts,
    })


@admin_api_bp.route('/admin-api/players/<username>/ban', methods=['POST'])
@rate_limit(max_requests=40, window_seconds=60)
def admin_api_ban_player(username: str):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or '').strip()[:240]
    confirm_username = str(data.get('confirm_username') or '').strip()
    duration_hours = max(0, _safe_int(data.get('duration_hours'), 0))
    idem_key = (request.headers.get('X-Idempotency-Key') or '').strip()

    if not reason:
        return jsonify({'error': 'Motivo do banimento é obrigatório.'}), 400
    if confirm_username != username:
        return jsonify({'error': 'Confirmação inválida: digite o nick exato do jogador.'}), 400
    if duration_hours == 0 and ctx['role'] != 'owner':
        return jsonify({'error': 'Banimento permanente exige cargo Dono.'}), 403

    expires_at = _iso_str(_utc_now() + datetime.timedelta(hours=duration_hours)) if duration_hours > 0 else ''

    with get_db() as conn:
        cached = _check_idempotency(conn, idem_key, f'ban:{username}')
        if cached:
            return cached
        begin_scoped_transaction(conn, f'admin_ban:{username}')
        user = conn.execute(
            "SELECT username, is_admin, is_banned, auth_version FROM users WHERE CAST(username AS TEXT) = ?",
            (username,),
        ).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        if str(user['is_admin']).strip() == '1':
            conn.rollback()
            return jsonify({'error': 'Conta administrativa não pode ser banida.'}), 400

        next_ver = _safe_int(user['auth_version'], 1) + 1
        conn.execute(
            "UPDATE users SET is_banned = 1, ban_reason = ?, ban_expires_at = ?, auth_version = ? WHERE CAST(username AS TEXT) = ?",
            (reason, expires_at, next_ver, username),
        )
        conn.execute("DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ?", (username,))
        conn.execute(
            """
            INSERT INTO player_bans (username, reason, banned_by, duration_hours, expires_at, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (username, reason, ctx['operator'], duration_hours, expires_at),
        )

        # Decisao do Gabriel: banimento durante partida da ponto ao adversario.
        active_games = conn.execute(
            """
            SELECT id, white_user, black_user
            FROM games
            WHERE CAST(status AS TEXT) IN ('active', 'waiting')
              AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?)
            """,
            (username, username),
        ).fetchall()
        forfeit_count = 0
        for g in active_games:
            w = str(g['white_user'] or '')
            b = str(g['black_user'] or '')
            winner = b if w == username else (w if b == username else '')
            conn.execute(
                """
                UPDATE games
                SET status = 'finished', winner = ?, termination_reason = 'ban', updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) IN ('active', 'waiting')
                """,
                (winner, g['id']),
            )
            forfeit_count += 1

        payload = {
            'ok': True,
            'username': username,
            'is_banned': True,
            'expires_at': expires_at,
            'forfeited_games': forfeit_count,
        }
        _record_audit(
            conn, ctx['operator'], 'ban_player', username,
            f"is_banned={user['is_banned']}", f"is_banned=1 (dur={duration_hours}h, jogos={forfeit_count})",
            reason, ctx['ip'], idem_key,
        )
        _save_idempotency(conn, idem_key, f'ban:{username}', payload, 200)
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/players/<username>/unban', methods=['POST'])
@rate_limit(max_requests=40, window_seconds=60)
def admin_api_unban_player(username: str):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or 'Desbanido pela administração.').strip()[:240]
    idem_key = (request.headers.get('X-Idempotency-Key') or '').strip()

    with get_db() as conn:
        cached = _check_idempotency(conn, idem_key, f'unban:{username}')
        if cached:
            return cached
        begin_scoped_transaction(conn, f'admin_unban:{username}')
        user = conn.execute("SELECT username, is_banned FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        conn.execute(
            "UPDATE users SET is_banned = 0, ban_reason = '', ban_expires_at = '' WHERE CAST(username AS TEXT) = ?",
            (username,),
        )
        conn.execute(
            "UPDATE player_bans SET is_active = 0, unbanned_by = ?, unbanned_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND is_active = 1",
            (ctx['operator'], username),
        )
        payload = {'ok': True, 'username': username, 'is_banned': False}
        _record_audit(conn, ctx['operator'], 'unban_player', username, f"is_banned={user['is_banned']}", 'is_banned=0', reason, ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, f'unban:{username}', payload, 200)
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/players/<username>/gifts', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_api_send_gift(username: str):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    data = request.get_json(silent=True) or {}
    gift_type = str(data.get('gift_type') or 'camarcoins').strip().lower()
    amount = _safe_int(data.get('amount'), 0)
    item_id = str(data.get('item_id') or '').strip()
    message = str(data.get('message') or 'Presente da Administração do Capybara Chess!').strip()[:240]
    confirm_username = str(data.get('confirm_username') or '').strip()
    valid_days = min(365, max(1, _safe_int(data.get('valid_days'), _DEFAULT_GIFT_DAYS)))
    idem_key = (request.headers.get('X-Idempotency-Key') or '').strip()

    if confirm_username != username:
        return jsonify({'error': 'Confirmação inválida: digite o nick exato do jogador.'}), 400
    if gift_type not in ('camarcoins', 'pentacoins', 'item'):
        return jsonify({'error': 'Tipo de presente inválido.'}), 400

    # Regras de menor privilegio por cargo
    role = ctx['role']
    if gift_type == 'camarcoins':
        if amount < 1 or amount > 1_000_000:
            return jsonify({'error': 'Quantidade inválida (1 a 1.000.000).'}), 400
        if role == 'support' and amount > _SUPPORT_MAX_CAMARCOINS:
            return jsonify({'error': f'Suporte só pode enviar até {_SUPPORT_MAX_CAMARCOINS} Camarcoins.'}), 403
        if role == 'admin' and amount > _ADMIN_MAX_CAMARCOINS:
            return jsonify({'error': f'Presente acima de {_ADMIN_MAX_CAMARCOINS} Camarcoins exige aprovação do Dono.'}), 403
    elif gift_type == 'pentacoins':
        if amount < 1 or amount > 100_000:
            return jsonify({'error': 'Quantidade inválida (1 a 100.000).'}), 400
        if role == 'support':
            return jsonify({'error': 'Suporte não pode enviar Pentacoins.'}), 403
        if role == 'admin' and amount > _ADMIN_MAX_PENTACOINS:
            return jsonify({'error': f'Acima de {_ADMIN_MAX_PENTACOINS} Pentacoins exige aprovação do Dono.'}), 403
    else:
        if item_id not in SHOP_ITEMS and item_id not in PENTACOIN_ITEMS:
            return jsonify({'error': 'Item não encontrado no catálogo.'}), 400
        if role == 'support':
            return jsonify({'error': 'Suporte não pode enviar itens de catálogo.'}), 403
        if role == 'admin' and item_id in PENTACOIN_ITEMS:
            return jsonify({'error': 'Item raro (Pentacoin) exige aprovação do Dono.'}), 403
        amount = 1

    expires_at = _iso_str(_utc_now() + datetime.timedelta(days=valid_days))

    with get_db() as conn:
        cached = _check_idempotency(conn, idem_key, f'gift:{username}')
        if cached:
            return cached
        begin_scoped_transaction(conn, f"admin_gift_op:{ctx['operator']}")
        user = conn.execute("SELECT username FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404

        # Beta 338: limite diario de Camarcoins por membro da equipe (dia UTC)
        if gift_type == 'camarcoins':
            member = conn.execute(
                "SELECT daily_gift_limit FROM admin_users WHERE CAST(username AS TEXT) = ?",
                (ctx['operator'],),
            ).fetchone()
            if member:
                limit = max(0, _safe_int(member['daily_gift_limit'], 0))
                total = conn.execute(
                    "SELECT COALESCE(SUM(amount), 0) AS total FROM player_gifts "
                    "WHERE CAST(sent_by AS TEXT) = ? AND CAST(gift_type AS TEXT) = 'camarcoins' "
                    "AND CAST(status AS TEXT) != 'cancelled' AND CAST(created_at AS TEXT) >= ?",
                    (ctx['operator'], _utc_now().strftime('%Y-%m-%d')),
                ).fetchone()
                if _safe_int(total['total'], 0) + amount > limit:
                    conn.rollback()
                    return jsonify({'error': f'Limite diário de {limit} Camarcoins atingido.'}), 403

        cur = conn.execute(
            """
            INSERT INTO player_gifts (recipient, gift_type, item_id, amount, message, sent_by, status, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (username, gift_type, item_id, amount, message, ctx['operator'], expires_at),
        )
        gift_id = getattr(cur, 'lastrowid', None)
        payload = {
            'ok': True,
            'gift_id': gift_id,
            'recipient': username,
            'gift_type': gift_type,
            'item_id': item_id,
            'amount': amount,
            'expires_at': expires_at,
        }
        _record_audit(
            conn, ctx['operator'], f'send_gift_{gift_type}', username,
            'pending', f'{gift_type}:{item_id or amount} (exp {expires_at})',
            message, ctx['ip'], idem_key,
        )
        _save_idempotency(conn, idem_key, f'gift:{username}', payload, 201)
        conn.commit()
    return jsonify(payload), 201


@admin_api_bp.route('/admin-api/gifts', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_gifts_list():
    _, err = _require_internal_api()
    if err:
        return err
    now_str = _iso_str(_utc_now())
    with get_db() as conn:
        conn.execute(
            "UPDATE player_gifts SET status = 'expired' WHERE CAST(status AS TEXT) = 'pending' AND CAST(expires_at AS TEXT) != '' AND CAST(expires_at AS TEXT) < ?",
            (now_str,),
        )
        conn.commit()
        rows = [dict(r) for r in conn.execute("SELECT * FROM player_gifts ORDER BY id DESC LIMIT 150").fetchall()]
    return jsonify({'gifts': rows})


@admin_api_bp.route('/admin-api/gifts/<int:gift_id>/resend', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_api_resend_gift(gift_id: int):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    new_expires_at = _iso_str(_utc_now() + datetime.timedelta(days=_DEFAULT_GIFT_DAYS))
    with get_db() as conn:
        begin_scoped_transaction(conn, f'admin_resend_gift:{gift_id}')
        gift = conn.execute("SELECT * FROM player_gifts WHERE id = ?", (gift_id,)).fetchone()
        if not gift:
            conn.rollback()
            return jsonify({'error': 'Presente não encontrado.'}), 404
        if str(gift['status'] or '').strip() != 'expired':
            conn.rollback()
            return jsonify({'error': 'Apenas presentes expirados podem ser reenviados.'}), 409
        role = ctx['role']
        gtype = str(gift['gift_type'] or 'camarcoins')
        amt = _safe_int(gift['amount'], 0)
        iid = str(gift['item_id'] or '')
        if role == 'support' and (gtype != 'camarcoins' or amt > _SUPPORT_MAX_CAMARCOINS):
            conn.rollback()
            return jsonify({'error': 'Cargo Suporte não tem permissão para reenviar este presente.'}), 403
        if role == 'admin':
            if (gtype == 'camarcoins' and amt > _ADMIN_MAX_CAMARCOINS) or (gtype == 'pentacoins' and amt > _ADMIN_MAX_PENTACOINS) or (gtype == 'item' and iid in PENTACOIN_ITEMS):
                conn.rollback()
                return jsonify({'error': 'Reenvio deste presente exige aprovação do Dono.'}), 403
        conn.execute(
            "UPDATE player_gifts SET status = 'pending', expires_at = ? WHERE id = ? AND CAST(status AS TEXT) = 'expired'",
            (new_expires_at, gift_id),
        )
        _record_audit(
            conn, ctx['operator'], 'resend_gift', str(gift['recipient']),
            'expired', f'pending (exp {new_expires_at})', f'Reenvio do presente #{gift_id}', ctx['ip'], '',
        )
        conn.commit()
    return jsonify({'ok': True, 'gift_id': gift_id, 'status': 'pending', 'expires_at': new_expires_at})


@admin_api_bp.route('/admin-api/gifts/<int:gift_id>/cancel', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_api_cancel_gift(gift_id: int):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    with get_db() as conn:
        res = conn.execute(
            "UPDATE player_gifts SET status = 'cancelled' WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (gift_id,),
        )
        if res.rowcount != 1:
            return jsonify({'error': 'Presente não está mais pendente.'}), 409
        _record_audit(conn, ctx['operator'], 'cancel_gift', f'gift#{gift_id}', 'pending', 'cancelled', 'Cancelado pelo painel', ctx['ip'], '')
        conn.commit()
    return jsonify({'ok': True, 'gift_id': gift_id, 'status': 'cancelled'})


@admin_api_bp.route('/admin-api/audit', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_api_audit():
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    target = (request.args.get('target') or '').strip()
    operator_q = (request.args.get('operator') or '').strip()
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM admin_audit_log ORDER BY id DESC LIMIT 200").fetchall()]
    if ctx['role'] == 'support':
        rows = [r for r in rows if str(r.get('operator_name') or '') == ctx['operator']]
    if target:
        rows = [r for r in rows if target.lower() in str(r.get('target_user') or '').lower()]
    if operator_q:
        rows = [r for r in rows if operator_q.lower() in str(r.get('operator_name') or '').lower()]
    return jsonify({'logs': rows})


@admin_api_bp.route('/admin-api/auth/verify', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def admin_api_auth_verify():
    # Valida login de funcionario cadastrado em admin_users (sem exigir cargo pre-definido)
    key = (request.headers.get('X-Admin-Api-Key') or '').strip()
    ADMIN_API_SECRET = os.environ.get('ADMIN_API_SECRET', '').strip()
    if not ADMIN_API_SECRET or not secrets.compare_digest(key, ADMIN_API_SECRET):
        return jsonify({'error': 'Credencial interna inválida.'}), 401
    data = request.get_json(silent=True) or {}
    uname = str(data.get('username') or '').strip()
    password = str(data.get('password') or '')
    if not uname or not password:
        return jsonify({'error': 'Informe usuário e senha.'}), 400
    ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or '').split(',')[0].strip()
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role, totp_secret, totp_enabled, is_active, daily_gift_limit FROM admin_users WHERE CAST(username AS TEXT) = ?",
            (uname,),
        ).fetchone()
        if not row or str(row['is_active']).strip() != '1':
            return jsonify({'error': 'Operador não encontrado ou desativado.'}), 401
        if not check_password_hash(str(row['password_hash'] or ''), password):
            return jsonify({'error': 'Operador ou senha inválidos.'}), 401
        if str(row['totp_enabled']).strip() != '1':
            return jsonify({'error': 'Conta sem 2FA. Peça ao Dono para salvá-la de novo.'}), 401
        if not _verify_totp(str(row['totp_secret'] or ''), str(data.get('totp') or '')):
            return jsonify({'error': 'Código 2FA (TOTP) inválido.'}), 401
        conn.execute(
            "UPDATE admin_users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?",
            (row['id'],),
        )
        _record_audit(conn, str(row['username']), 'team_login', str(row['username']), '', f"role={row['role']}", 'Login no Capybara Admin', ip, '')
        conn.commit()
        return jsonify({
            'ok': True,
            'username': str(row['username']),
            'role': str(row['role']),
            'daily_gift_limit': _safe_int(row['daily_gift_limit'], 0),
        })


@admin_api_bp.route('/admin-api/team/<username>/status', methods=['POST'])
@rate_limit(max_requests=40, window_seconds=60)
def admin_api_team_status(username: str):
    ctx, err = _require_internal_api(allowed_roles={'owner'})
    if err:
        return err
    data = request.get_json(silent=True) or {}
    active = 1 if bool(data.get('is_active')) else 0
    with get_db() as conn:
        res = conn.execute(
            "UPDATE admin_users SET is_active = ? WHERE CAST(username AS TEXT) = ?",
            (active, username),
        )
        if res.rowcount != 1:
            return jsonify({'error': 'Membro não encontrado.'}), 404
        _record_audit(conn, ctx['operator'], 'team_status', username, '', f'is_active={active}', 'Alteração de status da equipe', ctx['ip'], '')
        conn.commit()
    return jsonify({'ok': True, 'username': username, 'is_active': bool(active)})


@admin_api_bp.route('/admin-api/team', methods=['GET', 'POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_api_team():
    ctx, err = _require_internal_api(allowed_roles={'owner'})
    if err:
        return err
    with get_db() as conn:
        if request.method == 'GET':
            rows = [dict(r) for r in conn.execute("SELECT id, username, role, totp_enabled, is_active, daily_gift_limit, created_at, last_login_at FROM admin_users ORDER BY id ASC").fetchall()]
            return jsonify({'team': rows})

        data = request.get_json(silent=True) or {}
        uname = str(data.get('username') or '').strip()
        role = str(data.get('role') or 'readonly').strip().lower()
        password = str(data.get('password') or '')
        daily_limit = max(0, _safe_int(data.get('daily_gift_limit'), 500))
        if len(uname) < 3 or role not in _VALID_ROLES or len(password) < 8:
            return jsonify({'error': 'Informe usuário (>=3), cargo válido e senha (>=8 caracteres).'}), 400
        pwd_hash = generate_password_hash(password)
        totp_secret = base64.b32encode(secrets.token_bytes(20)).decode('ascii')
        conn.execute(
            """
            INSERT INTO admin_users (username, password_hash, role, daily_gift_limit, is_active, totp_secret, totp_enabled)
            VALUES (?, ?, ?, ?, 1, ?, 1)
            ON CONFLICT (username) DO UPDATE SET password_hash = excluded.password_hash, role = excluded.role, daily_gift_limit = excluded.daily_gift_limit, is_active = 1, totp_secret = excluded.totp_secret, totp_enabled = 1
            """,
            (uname, pwd_hash, role, daily_limit, totp_secret),
        )
        _record_audit(conn, ctx['operator'], 'team_upsert', uname, '', f'role={role}, limit={daily_limit}', 'Gestão de equipe', ctx['ip'], '')
        conn.commit()
    return jsonify({'ok': True, 'username': uname, 'role': role, 'totp_secret': totp_secret})


# ---------------------------------------------------------------------------
# Endpoints dos jogadores no jogo: Caixa de Presentes oficial (player_gifts)
# ---------------------------------------------------------------------------

@admin_api_bp.route('/player-gifts', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def player_gifts_list():
    username = session.get('username')
    if not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
    now_str = _iso_str(_utc_now())
    with get_db() as conn:
        conn.execute(
            "UPDATE player_gifts SET status = 'expired' WHERE CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending' AND CAST(expires_at AS TEXT) != '' AND CAST(expires_at AS TEXT) < ?",
            (username, now_str),
        )
        conn.commit()
        rows = [
            dict(r) for r in conn.execute(
                "SELECT id, gift_type, item_id, amount, message, sent_by, expires_at, created_at FROM player_gifts WHERE CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending' ORDER BY id DESC",
                (username,),
            ).fetchall()
        ]
    return jsonify({'gifts': rows})


@admin_api_bp.route('/player-gifts/<int:gift_id>/claim', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def player_gifts_claim(gift_id: int):
    username = session.get('username')
    if not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
    now_str = _iso_str(_utc_now())

    with get_db() as conn:
        begin_scoped_transaction(conn, f'claim_player_gift:{username}')
        gift = conn.execute(
            "SELECT id, recipient, gift_type, item_id, amount, expires_at, status FROM player_gifts WHERE id = ? AND CAST(recipient AS TEXT) = ?",
            (gift_id, username),
        ).fetchone()
        if not gift:
            conn.rollback()
            return jsonify({'error': 'Presente não encontrado.'}), 404
        if str(gift['status']) != 'pending':
            conn.rollback()
            return jsonify({'error': 'Este presente já foi resgatado ou encerrado.'}), 409
        if gift['expires_at'] and str(gift['expires_at']) < now_str:
            conn.execute("UPDATE player_gifts SET status = 'expired' WHERE id = ? AND CAST(status AS TEXT) = 'pending'", (gift_id,))
            conn.commit()
            return jsonify({'error': 'Este presente expirou.'}), 410

        # Reivindica atomicamente ANTES de creditar (clique duplo nunca duplica)
        claimed = conn.execute(
            "UPDATE player_gifts SET status = 'claimed', claimed_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'",
            (gift_id, username),
        )
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Presente já resgatado.'}), 409

        gtype = str(gift['gift_type'])
        amount = max(0, _safe_int(gift['amount'], 0))
        item_id = str(gift['item_id'] or '')

        if gtype == 'camarcoins':
            conn.execute(
                "UPDATE users SET coins = COALESCE(CAST(coins AS INTEGER), 0) + ? WHERE CAST(username AS TEXT) = ?",
                (amount, username),
            )
        elif gtype == 'pentacoins':
            conn.execute(
                "UPDATE users SET pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) + ? WHERE CAST(username AS TEXT) = ?",
                (amount, username),
            )
        elif gtype == 'item' and item_id:
            u = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            try:
                inv = set(json.loads(u['inventory'] or '[]')) if u else set()
            except (TypeError, ValueError):
                inv = set()
            inv.add(item_id)
            conn.execute(
                "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ?",
                (json.dumps(sorted(inv)), username),
            )
        conn.commit()

    return jsonify({'ok': True, 'gift_id': gift_id, 'gift_type': gtype, 'amount': amount, 'item_id': item_id})
