"""Blueprint administrativo e de telemetria em tempo real (Beta 334).

Fornece painel separado (/admin) e endpoints de leitura/operacao restritos
exclusivamente ao dono do ambiente ou membro ativo owner/admin da equipe,
alem do endpoint
autenticado POST /bug-reports para jogadores reportarem falhas diretamente.

Beta 341 (auditoria do painel legado): o legado nao pode ser porta dos
fundos do painel novo — membro da equipe (admin_users) desativado ou com
cargo support/readonly nao ganha acesso total aqui so por ter is_admin=1
na conta do jogo, e sessao restaurada pelo remember (sem login recente)
nao abre telemetria nem altera bugs. Escrita de bug grava auditoria em
admin_audit_log, como as acoes da API interna assinada.
Beta 342 (funcao login/equipe L2): is_admin solto NAO abre mais o
legado. So entra o dono do ambiente (ADMIN_OWNER_USER) ou membro ATIVO
da equipe com cargo owner/admin, com login recente. Quem tinha so
is_admin=1 perde o /admin ate ser cadastrado na equipe pelo painel.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import time

from flask import Blueprint, jsonify, render_template, request, session

from core.config import APP_NAME, APP_VERSION, USING_POSTGRES
from core.constants import MISSION_DEFINITIONS, SHOP_ITEMS
from core.db import get_db, presence_invisible_value
from core.metrics import burst_snapshot
from core.pentacoin import PENTACOIN_ITEMS
from core.sanitize import as_text as _as_text, safe_int as _safe_int_base
from core.security import get_csrf_token, rate_limit

admin_bp = Blueprint('admin', __name__)

_PROCESS_STARTED_AT = time.monotonic()
_ONLINE_WINDOW_SECONDS = 90
_VALID_BUG_CATEGORIES = {'bug', 'clock', 'ui', 'network', 'economy', 'other'}
_VALID_BUG_SEVERITIES = {'low', 'medium', 'high', 'critical'}
_VALID_BUG_STATUSES = {'open', 'investigating', 'resolved', 'wontfix'}
# Login recente (senha/Google/cadastro) de no maximo 12h: o remember-token
# restaura sessao por dias sem provar identidade; telemetria completa e
# escrita administrativa nao podem viver so dele (cookie roubado = painel
# para sempre). 12h cobre o dia de trabalho sem quebrar o polling.
_ADMIN_FRESH_AUTH_SECONDS = 12 * 3600
# Cargos da equipe que podem usar o legado; support/readonly ficam no
# painel novo, com os limites de la.
_LEGACY_ALLOWED_ROLES = {'owner', 'admin'}
# Controles/bidi em texto livre de bug: forjam leitura no painel e em log.
_CONTROL_OR_BIDI_RE = re.compile(
    r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069\ufeff]')
# Segredo colado sem querer no relato (senha/token/hash) nao fica gravado
# em claro para todo admin ler depois; so o valor apos a chave e apagado.
_SECRET_VALUE_RE = re.compile(
    r'(?i)\b(password|senha|token|secret|segredo|api[_-]?key|authorization)'
    # Com ':'/'=' qualquer valor; so com espaco, valor longo (relato
    # legitimo "password field broken" nao e mutilado).
    r'(\s*[:=]\s*|\s+(?=[^\s,;]{12,}))([^\s,;]{4,})')
_BEARER_RE = re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}')
_HASH_RE = re.compile(r'\b(?:scrypt|pbkdf2)(?::[^\s]+)+')


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso_cutoff(seconds: int) -> str:
    return (_utc_now() - datetime.timedelta(seconds=seconds)).strftime('%Y-%m-%d %H:%M:%S')


def _parse_utc_ts(raw) -> datetime.datetime | None:
    # BLOB de data decodifica; str(b'...') nunca parseava e a conta
    # aparecia como "nunca acessou" mesmo ativa.
    if isinstance(raw, (bytes, bytearray, memoryview)):
        raw = bytes(raw).decode('utf-8', 'replace')
    text = raw.strip() if isinstance(raw, str) else ''
    if not text:
        return None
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
    # Helper unico de core.sanitize: a copia local nao tratava
    # OverflowError (limit=inf derrubava a lista com 500) nem teto de
    # magnitude/BLOB numerico.
    return _safe_int_base(val, default)


def _is_admin_value(raw) -> bool:
    """Mesma leitura saneada de is_user_admin para exibir/contar admins.

    Antes a lista/contagem usava str(raw) == '1': admin gravado como
    BLOB b'1' ou float 1.0 tinha acesso de verdade mas aparecia como
    nao-admin (admin invisivel na propria telemetria).
    """
    if isinstance(raw, float):
        return raw == 1.0
    try:
        return int(_as_text(raw).strip()) == 1 if isinstance(
            raw, (bytes, bytearray, memoryview, str)) else int(raw) == 1
    except (TypeError, ValueError, OverflowError):
        return False


def _clean_free_text(value: str, *, keep_newlines: bool = False) -> str:
    """Remove controles/bidi e apaga valor de segredo colado no relato."""
    text = _CONTROL_OR_BIDI_RE.sub('', value)
    if not keep_newlines:
        text = text.replace('\r', ' ').replace('\n', ' ')
    text = _BEARER_RE.sub('Bearer [removido]', text)
    text = _HASH_RE.sub('[hash removido]', text)
    return _SECRET_VALUE_RE.sub(r'\1\2[removido]', text)


def _strict_text(data: dict, field: str) -> str | None:
    """Campo textual do cliente: ausente vira '', tipo errado vira None.

    str(['a']) gravava "['a']" como titulo/nota (confusao de tipo);
    quem chama traduz None para 400, sem interpretacao criativa.
    """
    value = data.get(field)
    if value is None:
        return ''
    if not isinstance(value, str):
        return None
    return value.encode('utf-8', 'replace').decode('utf-8')


def _owner_username() -> str:
    # Mesmo dono da API interna (admin_api._owner_username).
    return os.environ.get('ADMIN_OWNER_USER', '').strip() or 'Gabriel'


def _admin_access(conn):
    """(username, motivo_negacao). Motivo: '', 'anon', 'not_admin',
    'team_blocked' ou 'stale_auth'.

    Beta 342: so o dono do ambiente ou membro ativo owner/admin da
    equipe (admin_users) entra; is_admin=1 fora da equipe nao e mais
    porta paralela sem 2FA/cargo. Desativar/rebaixar no painel novo
    revoga tambem o legado. Login recente (auth_time) continua
    exigido: remember restaurado nao abre telemetria.
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return None, 'anon'
    if username.casefold() == _owner_username().casefold():
        # Integracao 1 (B9): membro-sombra com o nome do dono barra
        # tambem o legado, igual a API interna (_authenticate):
        # identidade ambigua nao entra por nenhuma das portas ate o
        # dono remover/renomear a linha da equipe. Vale qualquer
        # cargo/estado da sombra, como na API.
        for row in conn.execute(
                'SELECT username FROM admin_users').fetchall():
            if _as_text(row['username']).casefold() == username.casefold():
                return None, 'team_blocked'
    else:
        # Equipe e pequena; casefold em Python porque LOWER() do SQLite
        # so dobra ASCII e o nick da equipe pode diferir na caixa.
        member = None
        for row in conn.execute(
                'SELECT username, role, is_active FROM admin_users').fetchall():
            if _as_text(row['username']).casefold() == username.casefold():
                member = row
                break
        if member is None:
            return None, 'not_admin'
        role = _as_text(member['role']).strip().lower()
        active_raw = member['is_active']
        active_text = _as_text(active_raw).strip() if isinstance(
            active_raw, (bytes, bytearray, memoryview, str)) \
            else str(active_raw).strip()
        if active_text != '1' or role not in _LEGACY_ALLOWED_ROLES:
            return None, 'team_blocked'
    auth_time = session.get('auth_time')
    if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) \
            or not (0 <= time.time() - auth_time <= _ADMIN_FRESH_AUTH_SECONDS):
        return None, 'stale_auth'
    return username, ''


def _require_admin_session(conn):
    username, reason = _admin_access(conn)
    if reason == 'anon':
        return None, (jsonify({'error': 'Entre na sua conta para continuar.'}), 401)
    if reason == 'stale_auth':
        return None, (jsonify({
            'error': 'Por segurança, entre novamente na sua conta para '
                     'usar o painel administrativo.'}), 403)
    if reason:
        return None, (jsonify({'error': 'Acesso restrito a administradores.'}), 403)
    return username, None


@admin_bp.route('/admin', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_panel():
    """Pagina separada do painel administrativo/telemetria.
    Acesso: somente admin com login recente (ver _admin_access)."""
    # Mesma porta das APIs: pagina negada nao entrega token CSRF nem
    # confirma cargo; motivo so orienta o operador legitimo.
    denied = {
        'anon': (401, 'Entre com uma conta administrativa no jogo antes de abrir o painel.'),
        'not_admin': (403, 'Esta conta não possui permissão de administrador.'),
        'team_blocked': (403, 'Esta conta não possui permissão de administrador.'),
        'stale_auth': (403, 'Por segurança, entre novamente na sua conta para usar o painel administrativo.'),
    }
    with get_db() as conn:
        username, reason = _admin_access(conn)
    if reason:
        status, message = denied[reason]
        return render_template(
            'admin.html',
            app_name=APP_NAME,
            app_version=APP_VERSION,
            csrf_token='',
            admin_username='',
            access_denied=True,
            denied_reason=message,
        ), status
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
    """Resumo consolidado em tempo real: usuarios, partidas, economia, bugs e saude.
    Acesso: somente admin com login recente (ver _admin_access)."""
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
                   p.last_seen_at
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
            if _as_text(row['google_sub']):
                google_linked_users += 1
            if _is_admin_value(row['is_admin']):
                admin_users += 1

            wallets.append({
                'username': _as_text(row['username']),
                'display_name': _as_text(row['display_name']) or _as_text(row['username']),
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
                inv = json.loads(_as_text(row['inventory']) or '[]')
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
                'id': _as_text(r['id']),
                'game_type': _as_text(r['game_type']) or 'bot',
                'classic_mode': _as_text(r['classic_mode']),
                'white_user': _as_text(r['white_user']) or '-',
                'black_user': _as_text(r['black_user']) or '-',
                'time_control': f"{max(1, _safe_int(r['time_initial'], 180) // 60)}+{_safe_int(r['time_increment'], 0)}",
                'status': _as_text(r['status']),
                'created_at': _as_text(r['created_at']),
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
                "SELECT COUNT(*) AS c FROM game_aborts WHERE CAST(aborted_at AS TEXT) >= ?",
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
        daily_map = {_as_text(r['day']): (_safe_int(r['games_count']), _safe_int(r['pvp_count'])) for r in daily_rows if r['day']}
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
        mode_breakdown = [{'mode': _as_text(r['mode_name']), 'count': _safe_int(r['cnt'])} for r in mode_rows]

        # 3) Economia / Financeiro
        coins_from_games = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM game_coin_awards").fetchone()['s']
        )
        # mission_awards nao guarda valor: soma recompensa da definicao
        # atual por missao resgatada (SUM(amount) era coluna inexistente
        # e derrubava o overview inteiro com 500).
        _mission_rewards = {m.id: m.reward for m in MISSION_DEFINITIONS}
        coins_from_missions = sum(
            _mission_rewards.get(_safe_int(r['mission_id']), 0) * _safe_int(r['cnt'])
            for r in conn.execute(
                "SELECT mission_id, COUNT(*) AS cnt FROM mission_awards "
                "GROUP BY mission_id").fetchall())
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
        # message_reports nao tem coluna status (idem 500): denuncia
        # registrada e pendente ate existir fluxo de resolucao.
        msg_rep_total = _safe_int(conn.execute(
            "SELECT COUNT(*) AS c FROM message_reports").fetchone()['c'])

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
            'message_reports_total': msg_rep_total,
            'message_reports_pending': msg_rep_total,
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
                {'event': _as_text(r['ev']), 'count': _safe_int(r['cnt'])} for r in sec_rows
            ],
        },
    })


@admin_bp.route('/admin/api/users', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_users_list():
    """Lista detalhada de usuarios ativos e inativos com tempo exato de inatividade.
    Acesso: somente admin com login recente (ver _admin_access)."""
    now = _utc_now()
    filter_mode = (request.args.get('filter') or 'all').strip().lower()
    # Busca limitada: q gigante so gastava CPU no lower()/comparacoes.
    query_text = (request.args.get('q') or '').strip().lower()[:100]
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
        games_by_user = {_as_text(r['player']): _safe_int(r['cnt']) for r in game_counts_rows}

    users_out = []
    for row in rows:
        uname = _as_text(row['username'])
        dname = _as_text(row['display_name']) or uname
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
            # Leitura unica de privacidade: 'False'/0.0/BLOB nao invertem.
            'invisible': presence_invisible_value(row['presence_invisible']),
            'last_seen_at': last_dt.strftime('%Y-%m-%d %H:%M:%S UTC') if last_dt else '',
            'inactive_seconds': diff_sec,
            'inactive_label': _format_inactivity(diff_sec, is_online),
            'rating': _safe_int(row['rating'], 400),
            'coins': max(0, _safe_int(row['coins'], 0)),
            'pentacoins': max(0, _safe_int(row['pentacoins'], 0)),
            'games_played': games_by_user.get(uname, 0),
            'google_linked': bool(_as_text(row['google_sub'])),
            'is_admin': _is_admin_value(row['is_admin']),
            'country_code': _as_text(row['country_code']),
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
    """Lista relatorios de bugs com filtros por status, severidade e busca.
    Acesso: somente admin com login recente (ver _admin_access)."""
    status_filter = (request.args.get('status') or 'all').strip().lower()[:20]
    severity_filter = (request.args.get('severity') or 'all').strip().lower()[:20]
    q_filter = (request.args.get('q') or '').strip().lower()[:100]

    # Filtro no SQL ANTES do LIMIT: antes buscava os 200 mais novos e
    # filtrava em Python — 200 relatos novos (spam de alts) escondiam
    # um critico antigo de qualquer busca/filtro do painel.
    clauses, params = [], []
    if status_filter != 'all':
        clauses.append(
            "LOWER(COALESCE(NULLIF(CAST(status AS TEXT), ''), 'open')) = ?")
        params.append(status_filter)
    if severity_filter != 'all':
        clauses.append(
            "LOWER(COALESCE(NULLIF(CAST(severity AS TEXT), ''), 'medium')) = ?")
        params.append(severity_filter)
    if q_filter:
        # LIKE com escape: %/_ da busca sao texto, nao curinga.
        like = '%' + q_filter.replace('\\', '\\\\').replace(
            '%', '\\%').replace('_', '\\_') + '%'
        clauses.append(
            "(LOWER(CAST(title AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(description AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(username AS TEXT)) LIKE ? ESCAPE '\\')")
        params.extend([like, like, like])
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err
        # user_agent fora da resposta: o painel nao exibe e e dado do
        # aparelho do jogador sem necessidade operacional aqui.
        rows = conn.execute(
            "SELECT id, username, category, severity, title, description, "
            "page_context, app_version, status, admin_notes, resolved_by, "
            "created_at, updated_at FROM bug_reports" + where +
            " ORDER BY id DESC LIMIT 200",
            tuple(params),
        ).fetchall()

    bugs = [{
        'id': _safe_int(r['id']),
        'username': _as_text(r['username']),
        'category': _as_text(r['category']) or 'bug',
        'severity': (_as_text(r['severity']) or 'medium').lower(),
        'title': _as_text(r['title']),
        'description': _as_text(r['description']),
        'page_context': _as_text(r['page_context']),
        'app_version': _as_text(r['app_version']),
        'status': (_as_text(r['status']) or 'open').lower(),
        'admin_notes': _as_text(r['admin_notes']),
        'resolved_by': _as_text(r['resolved_by']),
        'created_at': _as_text(r['created_at']),
        'updated_at': _as_text(r['updated_at']),
    } for r in rows]
    return jsonify({'bugs': bugs, 'total': len(bugs)})


@admin_bp.route('/admin/api/bugs/<int:bug_id>/status', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_bug_update_status(bug_id: int):
    """Atualiza status e notas administrativas de um relatorio de bug.
    Acesso: somente admin com login recente (ver _admin_access); CSRF e
    same-origin vem da guarda global (xadrez.py)."""
    # Id fora do int64 nao existe: ligar no SQLite/Postgres era 500.
    if bug_id > 9223372036854775807:
        return jsonify({'error': 'Relatório não encontrado.'}), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    with get_db() as conn:
        # Autorizacao antes da validacao: nao-admin nao recebe oraculo
        # de payload valido/invalido (400 x 403) desta rota.
        admin_username, err = _require_admin_session(conn)
        if err:
            return err

        status_raw = _strict_text(data, 'status')
        new_status = (status_raw or '').strip().lower()
        if status_raw is None or new_status not in _VALID_BUG_STATUSES:
            return jsonify({'error': 'Status inválido.'}), 400
        # admin_notes ausente preserva a nota atual (antes, mudar so o
        # status apagava a nota); presente precisa ser texto ate 1000.
        notes_present = 'admin_notes' in data and data.get('admin_notes') is not None
        admin_notes = _strict_text(data, 'admin_notes') if notes_present else None
        if notes_present and (admin_notes is None or len(admin_notes.strip()) > 1000):
            return jsonify({'error': 'Notas devem ser texto de até 1000 caracteres.'}), 400
        if admin_notes is not None:
            admin_notes = _clean_free_text(admin_notes.strip(), keep_newlines=True)

        existing = conn.execute(
            'SELECT username, status, admin_notes FROM bug_reports WHERE id = ?',
            (bug_id,)).fetchone()
        if not existing:
            return jsonify({'error': 'Relatório não encontrado.'}), 404
        if admin_notes is None:
            admin_notes = _as_text(existing['admin_notes'])

        resolved_by = admin_username if new_status in ('resolved', 'wontfix') else ''
        conn.execute(
            """
            UPDATE bug_reports
            SET status = ?, admin_notes = ?, resolved_by = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, admin_notes, resolved_by, bug_id),
        )
        # Auditoria na mesma transacao, como na API interna: sem ela,
        # trocar status/nota nao deixava rastro de quem fez (e reabrir
        # apagava resolved_by sem historico).
        conn.execute(
            """
            INSERT INTO admin_audit_log (
                operator_name, action, target_user, detail,
                before_val, after_val, reason, ip_address, idempotency_key
            ) VALUES (?, 'bug_status', ?, ?, ?, ?, ?, ?, '')
            """,
            (
                admin_username[:50],
                _as_text(existing['username'])[:80],
                f"bug #{bug_id}: {_as_text(existing['status'])} -> {new_status}"[:500],
                _as_text(existing['status'])[:300],
                new_status[:300],
                admin_notes[:300],
                (request.remote_addr or '')[:64],
            ),
        )
        conn.commit()

    return jsonify({'ok': True, 'id': bug_id, 'status': new_status, 'resolved_by': resolved_by})


@admin_bp.route('/bug-reports', methods=['POST'])
# by_ip alem da conta: alts do mesmo endereco nao somam 10/min cada
# para inundar a fila e empurrar relato legitimo para fora da lista.
@rate_limit(max_requests=10, window_seconds=60, by_ip=True)
def submit_bug_report():
    """Permite que usuarios logados enviem relatorios de bugs para o painel.
    Acesso: logado (conta existente); CSRF/same-origin da guarda global."""
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    fields = {name: _strict_text(data, name) for name in (
        'title', 'description', 'category', 'severity',
        'page_context', 'app_version')}
    if any(value is None for value in fields.values()):
        return jsonify({'error': 'Campos do relatório devem ser texto.'}), 400
    title = _clean_free_text(fields['title'].strip())
    description = _clean_free_text(fields['description'].strip(), keep_newlines=True)
    category = (fields['category'] or 'bug').strip().lower()
    severity = (fields['severity'] or 'medium').strip().lower()
    page_context = _clean_free_text(fields['page_context'].strip())[:120]
    app_version = _clean_free_text(fields['app_version'].strip() or APP_VERSION)[:40]
    user_agent = _CONTROL_OR_BIDI_RE.sub(
        '', request.headers.get('User-Agent') or '').strip()[:240]

    if len(title) < 3 or len(title) > 120:
        return jsonify({'error': 'Título do relatório deve ter entre 3 e 120 caracteres.'}), 400
    if len(description) < 5 or len(description) > 2000:
        return jsonify({'error': 'Descrição deve ter entre 5 e 2000 caracteres.'}), 400
    # Valor desconhecido segue coagido (cliente antigo nao quebra);
    # tipo errado ja foi recusado acima.
    if category not in _VALID_BUG_CATEGORIES:
        category = 'other'
    if severity not in _VALID_BUG_SEVERITIES:
        severity = 'medium'

    with get_db() as conn:
        # Sessao de conta excluida nao grava relato orfao (corrida com
        # a guarda global de identidade).
        if not conn.execute(
                'SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?',
                (username,)).fetchone():
            return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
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
