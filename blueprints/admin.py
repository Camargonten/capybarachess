"""Blueprint administrativo e de telemetria em tempo real (Beta 334).

Fornece painel separado (/admin) e endpoints de leitura/operacao restritos
exclusivamente a contas com is_admin == 1 (via is_user_admin), alem do endpoint
autenticado POST /bug-reports para jogadores reportarem falhas diretamente.
"""
from __future__ import annotations

import datetime
import json
import time

from flask import Blueprint, jsonify, render_template, request, session

from blueprints.auth import is_user_admin
from core.config import APP_NAME, APP_VERSION, USING_POSTGRES
from core.constants import SHOP_ITEMS
from core.db import get_db
from core.metrics import burst_snapshot
from core.pentacoin import PENTACOIN_ITEMS
from core.security import get_csrf_token, rate_limit

admin_bp = Blueprint('admin', __name__)

_PROCESS_STARTED_AT = time.monotonic()
_ONLINE_WINDOW_SECONDS = 90
_VALID_BUG_CATEGORIES = {'bug', 'clock', 'ui', 'network', 'economy', 'other'}
_VALID_BUG_SEVERITIES = {'low', 'medium', 'high', 'critical'}
_VALID_BUG_STATUSES = {'open', 'investigating', 'resolved', 'wontfix'}


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso_cutoff(seconds: int) -> str:
    return (_utc_now() - datetime.timedelta(seconds=seconds)).strftime('%Y-%m-%d %H:%M:%S')


def _parse_utc_ts(raw) -> datetime.datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    if not text:
        return None
    # Normaliza sufixos comuns de ISO/Postgres/SQLite
    text = text.replace('T', ' ')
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


def _require_admin_session(conn):
    username = session.get('username')
    if not username:
        return None, (jsonify({'error': 'Entre na sua conta para continuar.'}), 401)
    if not is_user_admin(username, conn):
        return None, (jsonify({'error': 'Acesso restrito a administradores.'}), 403)
    return username, None


@admin_bp.route('/admin', methods=['GET'])
def admin_panel():
    """Pagina separada do painel administrativo/telemetria (somente admin)."""
    username = session.get('username')
    if not username:
        return render_template(
            'admin.html',
            app_name=APP_NAME,
            app_version=APP_VERSION,
            csrf_token='',
            admin_username='',
            access_denied=True,
            denied_reason='Entre com uma conta administrativa no jogo antes de abrir o painel.',
        ), 401
    with get_db() as conn:
        if not is_user_admin(username, conn):
            return render_template(
                'admin.html',
                app_name=APP_NAME,
                app_version=APP_VERSION,
                csrf_token='',
                admin_username=username,
                access_denied=True,
                denied_reason='Esta conta não possui permissão de administrador.',
            ), 403
    return render_template(
        'admin.html',
        app_name=APP_NAME,
        app_version=APP_VERSION,
        csrf_token=get_csrf_token(),
        admin_username=username,
        access_denied=False,
        denied_reason='',
    )


@admin_bp.route('/admin/api/overview', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_overview():
    """Resumo consolidado em tempo real: usuarios, partidas, economia, bugs e saude."""
    t0 = time.monotonic()
    now = _utc_now()
    cutoff_online = _iso_cutoff(_ONLINE_WINDOW_SECONDS)
    cutoff_15m = _iso_cutoff(15 * 60)
    cutoff_24h = _iso_cutoff(24 * 3600)
    cutoff_7d = _iso_cutoff(7 * 86400)
    cutoff_14d = _iso_cutoff(14 * 86400)
    cutoff_30d = _iso_cutoff(30 * 86400)

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err

        # Mede latencia pura do banco
        db_t0 = time.monotonic()
        conn.execute('SELECT 1').fetchone()
        db_latency_ms = round((time.monotonic() - db_t0) * 1000.0, 2)

        # 1) Usuarios: presenca, inatividade, ratings e saldos
        user_rows = conn.execute(
            """
            SELECT u.username, u.display_name, u.coins, u.pentacoins, u.rating,
                   u.inventory, u.last_login, u.google_sub, u.is_admin,
                   u.presence_invisible, p.last_seen_at
            FROM users u
            LEFT JOIN user_presence p
              ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            """
        ).fetchall()

        total_users = len(user_rows)
        online_now = 0
        active_15m = 0
        active_24h = 0
        active_7d = 0
        active_30d = 0
        inactive_1_7d = 0
        inactive_7_30d = 0
        inactive_30d_plus = 0
        never_seen = 0
        google_linked_users = 0
        admin_users = 0

        total_coins = 0
        max_coins = 0
        total_pentacoins = 0
        users_with_pentacoins = 0
        total_unlocked_items = 0
        catalog_value_coins = 0
        catalog_value_penta = 0
        item_counts: dict[str, int] = {}
        wallets = []

        rating_buckets = {
            '400-599': 0,
            '600-799': 0,
            '800-999': 0,
            '1000-1199': 0,
            '1200-1499': 0,
            '1500+': 0,
        }

        for row in user_rows:
            coins = max(0, _safe_int(row['coins'], 0))
            penta = max(0, _safe_int(row['pentacoins'], 0))
            rating = _safe_int(row['rating'], 400)
            total_coins += coins
            if coins > max_coins:
                max_coins = coins
            total_pentacoins += penta
            if penta > 0:
                users_with_pentacoins += 1
            if row['google_sub']:
                google_linked_users += 1
            if str(row['is_admin']).strip() == '1':
                admin_users += 1

            wallets.append({
                'username': str(row['username']),
                'display_name': str(row['display_name'] or row['username']),
                'coins': coins,
                'pentacoins': penta,
                'rating': rating,
            })

            if rating < 600:
                rating_buckets['400-599'] += 1
            elif rating < 800:
                rating_buckets['600-799'] += 1
            elif rating < 1000:
                rating_buckets['800-999'] += 1
            elif rating < 1200:
                rating_buckets['1000-1199'] += 1
            elif rating < 1500:
                rating_buckets['1200-1499'] += 1
            else:
                rating_buckets['1500+'] += 1

            try:
                inv = json.loads(row['inventory'] or '[]')
                if isinstance(inv, list):
                    seen_inv = set()
                    for item_id in inv:
                        if isinstance(item_id, str) and item_id and item_id not in seen_inv:
                            seen_inv.add(item_id)
                            total_unlocked_items += 1
                            item_counts[item_id] = item_counts.get(item_id, 0) + 1
                            if item_id in SHOP_ITEMS:
                                catalog_value_coins += _safe_int(SHOP_ITEMS[item_id], 0)
                            elif item_id in PENTACOIN_ITEMS:
                                catalog_value_penta += _safe_int(PENTACOIN_ITEMS[item_id], 0)
            except (TypeError, ValueError):
                pass

            last_dt = _parse_utc_ts(row['last_seen_at']) or _parse_utc_ts(row['last_login'])
            if last_dt is None:
                never_seen += 1
            else:
                diff_sec = max(0, int((now - last_dt).total_seconds()))
                if diff_sec <= _ONLINE_WINDOW_SECONDS:
                    online_now += 1
                if diff_sec <= 15 * 60:
                    active_15m += 1
                if diff_sec <= 24 * 3600:
                    active_24h += 1
                if diff_sec <= 7 * 86400:
                    active_7d += 1
                if diff_sec <= 30 * 86400:
                    active_30d += 1
                if 24 * 3600 < diff_sec <= 7 * 86400:
                    inactive_1_7d += 1
                elif 7 * 86400 < diff_sec <= 30 * 86400:
                    inactive_7_30d += 1
                elif diff_sec > 30 * 86400:
                    inactive_30d_plus += 1

        wallets.sort(key=lambda w: (w['pentacoins'] * 1000 + w['coins']), reverse=True)
        top_items = sorted(
            [
                {
                    'item_id': k,
                    'owners': v,
                    'currency': 'pentacoin' if k in PENTACOIN_ITEMS else 'camarcoin',
                    'price': PENTACOIN_ITEMS.get(k, SHOP_ITEMS.get(k, 0)),
                }
                for k, v in item_counts.items()
            ],
            key=lambda x: x['owners'],
            reverse=True,
        )[:10]

        # 2) Partidas ao vivo, fila e historico
        live_rows = conn.execute(
            """
            SELECT id, game_type, classic_mode, white_user, black_user,
                   time_initial, time_increment, status, created_at
            FROM games
            WHERE CAST(status AS TEXT) IN ('active', 'waiting')
            ORDER BY CAST(created_at AS TEXT) DESC
            LIMIT 40
            """
        ).fetchall()
        live_games = [
            {
                'id': str(r['id']),
                'game_type': str(r['game_type'] or 'bot'),
                'classic_mode': str(r['classic_mode'] or ''),
                'white_user': str(r['white_user'] or '-'),
                'black_user': str(r['black_user'] or '-'),
                'time_control': f"{max(1, _safe_int(r['time_initial'], 180) // 60)}+{_safe_int(r['time_increment'], 0)}",
                'status': str(r['status']),
                'created_at': str(r['created_at'] or ''),
            }
            for r in live_rows
        ]

        games_agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? THEN 1 ELSE 0 END) AS g24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? THEN 1 ELSE 0 END) AS g7d,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(status AS TEXT) = 'finished' THEN 1 ELSE 0 END) AS finished_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(game_type AS TEXT) = 'bot' THEN 1 ELSE 0 END) AS bot_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(game_type AS TEXT) != 'bot' THEN 1 ELSE 0 END) AS pvp_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND COALESCE(CAST(classic_mode AS TEXT), '') != '' THEN 1 ELSE 0 END) AS classic_24h
            FROM games
            """,
            (cutoff_24h, cutoff_7d, cutoff_24h, cutoff_24h, cutoff_24h, cutoff_24h),
        ).fetchone()

        aborts_24h = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM game_aborts WHERE CAST(created_at AS TEXT) >= ?",
                (cutoff_24h,),
            ).fetchone()['c']
        )
        ranked_queue_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM ranked_queue WHERE CAST(COALESCE(heartbeat_at, queued_at) AS TEXT) >= ?",
                (cutoff_15m,),
            ).fetchone()['c']
        )
        pending_challenges_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM direct_challenges WHERE CAST(status AS TEXT) = 'pending'"
            ).fetchone()['c']
        )

        # Serie diaria dos ultimos 14 dias
        daily_rows = conn.execute(
            """
            SELECT SUBSTR(CAST(created_at AS TEXT), 1, 10) AS day,
                   COUNT(*) AS games_count,
                   SUM(CASE WHEN CAST(game_type AS TEXT) != 'bot' THEN 1 ELSE 0 END) AS pvp_count
            FROM games
            WHERE CAST(created_at AS TEXT) >= ?
            GROUP BY SUBSTR(CAST(created_at AS TEXT), 1, 10)
            ORDER BY day ASC
            """,
            (cutoff_14d,),
        ).fetchall()
        daily_map = {str(r['day']): (_safe_int(r['games_count']), _safe_int(r['pvp_count'])) for r in daily_rows if r['day']}
        daily_series_14d = []
        for delta in range(13, -1, -1):
            day_str = (now - datetime.timedelta(days=delta)).strftime('%Y-%m-%d')
            g_cnt, pvp_cnt = daily_map.get(day_str, (0, 0))
            daily_series_14d.append({
                'day': day_str,
                'label': day_str[5:],
                'games': g_cnt,
                'pvp': pvp_cnt,
            })

        mode_rows = conn.execute(
            """
            SELECT COALESCE(NULLIF(CAST(classic_mode AS TEXT), ''), CAST(game_type AS TEXT), 'bot') AS mode_name,
                   COUNT(*) AS cnt
            FROM games
            GROUP BY COALESCE(NULLIF(CAST(classic_mode AS TEXT), ''), CAST(game_type AS TEXT), 'bot')
            ORDER BY cnt DESC
            LIMIT 8
            """
        ).fetchall()
        mode_breakdown = [{'mode': str(r['mode_name']), 'count': _safe_int(r['cnt'])} for r in mode_rows]

        # 3) Economia / Financeiro
        coins_from_games = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM game_coin_awards").fetchone()['s']
        )
        coins_from_missions = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM mission_awards").fetchone()['s']
        )
        pentacoins_granted = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM pentacoin_grants").fetchone()['s']
        )
        promo_redemptions_count = _safe_int(
            conn.execute("SELECT COUNT(*) AS c FROM promo_redemptions").fetchone()['c']
        )
        gift_row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'accepted' THEN 1 ELSE 0 END) AS accepted,
                   COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'accepted' THEN item_price ELSE 0 END), 0) AS volume
            FROM gift_requests
            """
        ).fetchone()

        # 4) Engajamento extra
        clubs_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM clubs").fetchone()['c'])
        studies_solved_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM study_solved").fetchone()['c'])
        diplomas_claimed_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM diploma_claims").fetchone()['c'])

        # 5) Relatorios de bugs & denuncias
        bug_row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'open' THEN 1 ELSE 0 END) AS open_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'investigating' THEN 1 ELSE 0 END) AS inv_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'resolved' THEN 1 ELSE 0 END) AS res_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) IN ('open', 'investigating') AND CAST(severity AS TEXT) = 'critical' THEN 1 ELSE 0 END) AS crit_cnt
            FROM bug_reports
            """
        ).fetchone()
        msg_rep_row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'pending' THEN 1 ELSE 0 END) AS pending_cnt
            FROM message_reports
            """
        ).fetchone()

        # 6) Seguranca & sessoes
        sec_rows = conn.execute(
            """
            SELECT CAST(event AS TEXT) AS ev, COUNT(*) AS cnt
            FROM security_events
            WHERE CAST(created_at AS TEXT) >= ?
            GROUP BY CAST(event AS TEXT)
            ORDER BY cnt DESC
            LIMIT 10
            """,
            (cutoff_24h,),
        ).fetchall()
        active_sessions_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM auth_sessions WHERE CAST(expires_at AS TEXT) >= ?",
                (_iso_cutoff(0),),
            ).fetchone()['c']
        )

    return jsonify({
        'generated_at_utc': now.strftime('%Y-%m-%d %H:%M:%S UTC'),
        'generation_ms': round((time.monotonic() - t0) * 1000.0, 2),
        'users': {
            'total': total_users,
            'online_now': online_now,
            'active_15m': active_15m,
            'active_24h': active_24h,
            'active_7d': active_7d,
            'active_30d': active_30d,
            'inactive_total': max(0, total_users - online_now),
            'inactive_1_7d': inactive_1_7d,
            'inactive_7_30d': inactive_7_30d,
            'inactive_30d_plus': inactive_30d_plus,
            'never_seen': never_seen,
            'google_linked': google_linked_users,
            'admins': admin_users,
            'rating_buckets': rating_buckets,
        },
        'games': {
            'live_count': len(live_games),
            'live_games': live_games,
            'ranked_queue': ranked_queue_count,
            'pending_challenges': pending_challenges_count,
            'total': _safe_int(games_agg['total']),
            'last_24h': _safe_int(games_agg['g24h']),
            'last_7d': _safe_int(games_agg['g7d']),
            'finished_24h': _safe_int(games_agg['finished_24h']),
            'aborts_24h': aborts_24h,
            'bot_24h': _safe_int(games_agg['bot_24h']),
            'pvp_24h': _safe_int(games_agg['pvp_24h']),
            'classic_24h': _safe_int(games_agg['classic_24h']),
            'daily_series_14d': daily_series_14d,
            'mode_breakdown': mode_breakdown,
            'clubs_total': clubs_total,
            'studies_solved_total': studies_solved_total,
            'diplomas_claimed_total': diplomas_claimed_total,
        },
        'economy': {
            'total_coins': total_coins,
            'avg_coins': round(total_coins / total_users, 1) if total_users else 0.0,
            'max_coins': max_coins,
            'total_pentacoins': total_pentacoins,
            'avg_pentacoins': round(total_pentacoins / total_users, 2) if total_users else 0.0,
            'users_with_pentacoins': users_with_pentacoins,
            'coins_from_games': coins_from_games,
            'coins_from_missions': coins_from_missions,
            'pentacoins_granted': pentacoins_granted,
            'promo_redemptions': promo_redemptions_count,
            'gifts_total': _safe_int(gift_row['total']),
            'gifts_accepted': _safe_int(gift_row['accepted']),
            'gifts_volume_coins': _safe_int(gift_row['volume']),
            'total_unlocked_items': total_unlocked_items,
            'catalog_value_coins': catalog_value_coins,
            'catalog_value_pentacoins': catalog_value_penta,
            'top_wallets': wallets[:8],
            'top_items': top_items,
        },
        'reports': {
            'bugs_total': _safe_int(bug_row['total']),
            'bugs_open': _safe_int(bug_row['open_cnt']),
            'bugs_investigating': _safe_int(bug_row['inv_cnt']),
            'bugs_resolved': _safe_int(bug_row['res_cnt']),
            'bugs_critical_open': _safe_int(bug_row['crit_cnt']),
            'message_reports_total': _safe_int(msg_rep_row['total']),
            'message_reports_pending': _safe_int(msg_rep_row['pending_cnt']),
        },
        'system': {
            'app_name': APP_NAME,
            'app_version': APP_VERSION,
            'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
            'db_latency_ms': db_latency_ms,
            'uptime_seconds': int(time.monotonic() - _PROCESS_STARTED_AT),
            'active_sessions': active_sessions_count,
            'online_cutoff_utc': cutoff_online,
            'burst': burst_snapshot(),
            'security_events_24h': [
                {'event': str(r['ev']), 'count': _safe_int(r['cnt'])} for r in sec_rows
            ],
        },
    })


@admin_bp.route('/admin/api/users', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_users_list():
    """Lista detalhada de usuarios ativos e inativos com tempo exato de inatividade."""
    now = _utc_now()
    filter_mode = (request.args.get('filter') or 'all').strip().lower()
    query_text = (request.args.get('q') or '').strip().lower()
    sort_by = (request.args.get('sort') or 'last_seen').strip().lower()
    limit = min(200, max(10, _safe_int(request.args.get('limit'), 100)))

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err

        rows = conn.execute(
            """
            SELECT u.username, u.display_name, u.coins, u.pentacoins, u.rating,
                   u.last_login, u.google_sub, u.is_admin, u.country_code,
                   u.presence_invisible, p.last_seen_at
            FROM users u
            LEFT JOIN user_presence p
              ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            """
        ).fetchall()

        game_counts_rows = conn.execute(
            """
            SELECT player, COUNT(*) AS cnt FROM (
                SELECT CAST(white_user AS TEXT) AS player FROM games WHERE white_user IS NOT NULL AND white_user != ''
                UNION ALL
                SELECT CAST(black_user AS TEXT) AS player FROM games WHERE black_user IS NOT NULL AND black_user != ''
            ) t
            GROUP BY player
            """
        ).fetchall()
        games_by_user = {str(r['player']): _safe_int(r['cnt']) for r in game_counts_rows}

    users_out = []
    for row in rows:
        uname = str(row['username'])
        dname = str(row['display_name'] or uname)
        if query_text and query_text not in uname.lower() and query_text not in dname.lower():
            continue

        last_dt = _parse_utc_ts(row['last_seen_at']) or _parse_utc_ts(row['last_login'])
        diff_sec = max(0, int((now - last_dt).total_seconds())) if last_dt else None
        is_online = diff_sec is not None and diff_sec <= _ONLINE_WINDOW_SECONDS

        if filter_mode == 'online' and not is_online:
            continue
        if filter_mode == 'inactive' and is_online:
            continue
        if filter_mode == 'inactive_24h' and (is_online or diff_sec is None or diff_sec > 24 * 3600):
            continue
        if filter_mode == 'inactive_7d' and (diff_sec is None or diff_sec <= 24 * 3600 or diff_sec > 7 * 86400):
            continue
        if filter_mode == 'inactive_30d' and (diff_sec is None or diff_sec <= 7 * 86400):
            continue
        if filter_mode == 'never' and diff_sec is not None:
            continue

        users_out.append({
            'username': uname,
            'display_name': dname,
            'online': is_online,
            'invisible': str(row['presence_invisible'] or '0').strip() not in ('', '0', 'false'),
            'last_seen_at': last_dt.strftime('%Y-%m-%d %H:%M:%S UTC') if last_dt else '',
            'inactive_seconds': diff_sec,
            'inactive_label': _format_inactivity(diff_sec, is_online),
            'rating': _safe_int(row['rating'], 400),
            'coins': max(0, _safe_int(row['coins'], 0)),
            'pentacoins': max(0, _safe_int(row['pentacoins'], 0)),
            'games_played': games_by_user.get(uname, 0),
            'google_linked': bool(row['google_sub']),
            'is_admin': str(row['is_admin']).strip() == '1',
            'country_code': str(row['country_code'] or ''),
        })

    if sort_by == 'inactivity':
        users_out.sort(key=lambda u: (u['inactive_seconds'] is None, u['inactive_seconds'] or 0), reverse=True)
    elif sort_by == 'rating':
        users_out.sort(key=lambda u: u['rating'], reverse=True)
    elif sort_by == 'coins':
        users_out.sort(key=lambda u: u['coins'], reverse=True)
    elif sort_by == 'pentacoins':
        users_out.sort(key=lambda u: u['pentacoins'], reverse=True)
    elif sort_by == 'games':
        users_out.sort(key=lambda u: u['games_played'], reverse=True)
    else:
        users_out.sort(key=lambda u: (u['inactive_seconds'] is None, u['inactive_seconds'] if u['inactive_seconds'] is not None else 10**12))

    return jsonify({
        'total_matched': len(users_out),
        'users': users_out[:limit],
    })


@admin_bp.route('/admin/api/bugs', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_bugs_list():
    """Lista relatorios de bugs com filtros por status, severidade e busca."""
    status_filter = (request.args.get('status') or 'all').strip().lower()
    severity_filter = (request.args.get('severity') or 'all').strip().lower()
    q_filter = (request.args.get('q') or '').strip().lower()

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err

        rows = conn.execute(
            """
            SELECT id, username, category, severity, title, description,
                   page_context, app_version, user_agent, status,
                   admin_notes, resolved_by, created_at, updated_at
            FROM bug_reports
            ORDER BY id DESC
            LIMIT 200
            """
        ).fetchall()

    bugs = []
    for r in rows:
        st = str(r['status'] or 'open').lower()
        sev = str(r['severity'] or 'medium').lower()
        title = str(r['title'] or '')
        desc = str(r['description'] or '')
        uname = str(r['username'] or '')
        if status_filter != 'all' and st != status_filter:
            continue
        if severity_filter != 'all' and sev != severity_filter:
            continue
        if q_filter and q_filter not in title.lower() and q_filter not in desc.lower() and q_filter not in uname.lower():
            continue
        bugs.append({
            'id': _safe_int(r['id']),
            'username': uname,
            'category': str(r['category'] or 'bug'),
            'severity': sev,
            'title': title,
            'description': desc,
            'page_context': str(r['page_context'] or ''),
            'app_version': str(r['app_version'] or ''),
            'user_agent': str(r['user_agent'] or ''),
            'status': st,
            'admin_notes': str(r['admin_notes'] or ''),
            'resolved_by': str(r['resolved_by'] or ''),
            'created_at': str(r['created_at'] or ''),
            'updated_at': str(r['updated_at'] or ''),
        })

    return jsonify({'bugs': bugs, 'total': len(bugs)})


@admin_bp.route('/admin/api/bugs/<int:bug_id>/status', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_bug_update_status(bug_id: int):
    """Atualiza status e notas administrativas de um relatorio de bug."""
    data = request.get_json(silent=True) or {}
    new_status = str(data.get('status') or '').strip().lower()
    admin_notes = str(data.get('admin_notes') or '').strip()[:1000]

    if new_status not in _VALID_BUG_STATUSES:
        return jsonify({'error': 'Status inválido.'}), 400

    with get_db() as conn:
        admin_username, err = _require_admin_session(conn)
        if err:
            return err

        existing = conn.execute('SELECT id FROM bug_reports WHERE id = ?', (bug_id,)).fetchone()
        if not existing:
            return jsonify({'error': 'Relatório não encontrado.'}), 404

        resolved_by = admin_username if new_status in ('resolved', 'wontfix') else ''
        conn.execute(
            """
            UPDATE bug_reports
            SET status = ?, admin_notes = ?, resolved_by = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, admin_notes, resolved_by, bug_id),
        )
        conn.commit()

    return jsonify({'ok': True, 'id': bug_id, 'status': new_status, 'resolved_by': resolved_by})


@admin_bp.route('/bug-reports', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def submit_bug_report():
    """Permite que usuarios logados enviem relatorios de bugs para o painel."""
    username = session.get('username')
    if not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401

    data = request.get_json(silent=True) or {}
    title = str(data.get('title') or '').strip()
    description = str(data.get('description') or '').strip()
    category = str(data.get('category') or 'bug').strip().lower()
    severity = str(data.get('severity') or 'medium').strip().lower()
    page_context = str(data.get('page_context') or '').strip()[:120]
    app_version = str(data.get('app_version') or APP_VERSION).strip()[:40]
    user_agent = str(request.headers.get('User-Agent') or '').strip()[:240]

    if len(title) < 3 or len(title) > 120:
        return jsonify({'error': 'Título do relatório deve ter entre 3 e 120 caracteres.'}), 400
    if len(description) < 5 or len(description) > 2000:
        return jsonify({'error': 'Descrição deve ter entre 5 e 2000 caracteres.'}), 400
    if category not in _VALID_BUG_CATEGORIES:
        category = 'other'
    if severity not in _VALID_BUG_SEVERITIES:
        severity = 'medium'

    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO bug_reports (
                username, category, severity, title, description,
                page_context, app_version, user_agent, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open')
            """,
            (username, category, severity, title, description, page_context, app_version, user_agent),
        )
        bug_id = cursor.lastrowid
        conn.commit()

    return jsonify({'ok': True, 'id': bug_id}), 201
