"""Retencao por inatividade (rodada 354/355).

Regra publicada em /termos e /privacidade: conta comum ou de
adolescente sem atividade por 24 meses e excluida; conta de
crianca, 12 meses. Atividade = ultimo login ou ultima presenca
(o maior). Conta admin e responsavel de crianca existente nao
sao excluidos pela rotina. Data ilegivel/ausente nao exclui
(fail-safe: na duvida, fica).

Uso: scripts/retention.py (dry-run por padrao) e rotina
oportunista diaria em thread (xadrez.py), com teto por rodada.
Decisao formal em docs/RETENCAO_DECISAO.md: sem cron pago sem
ordem do Gabriel; politica sem garantia de data exata.
A exclusao reusa o mesmo purge da exclusao pelo usuario
(blueprints/user.py), incluindo residuos legais.
"""
import logging
import threading
import time
from datetime import datetime, timezone

from core.audit import record_security_event
from core.config import (
    RETENTION_CHILD_MONTHS, RETENTION_INACTIVE_MONTHS)
from core.db import get_db
from core.sanitize import as_text as _as_text

logger = logging.getLogger('capybara_retention')
_last_opportunistic = 0.0
_opportunistic_lock = threading.Lock()


def _parse_stamp(raw):
    text = _as_text(raw).strip()
    if not text:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S',
                '%Y-%m-%d'):
        try:
            return datetime.strptime(text, fmt).replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def inactive_candidates(conn, now=None, limit=100):
    """Contas vencidas pela regra, sem excluir nada."""
    now = now or datetime.now(timezone.utc)
    rows = conn.execute(
        "SELECT u.id, u.username, u.age_band, u.account_kind, "
        "u.is_admin, u.last_login, "
        "(SELECT MAX(CAST(p.last_seen_at AS TEXT)) "
        " FROM user_presence p "
        " WHERE CAST(p.username AS TEXT) = "
        "CAST(u.username AS TEXT)) AS last_seen "
        "FROM users u ORDER BY u.id").fetchall()
    guardian_ids = {row['guardian_user_id'] for row in conn.execute(
        "SELECT DISTINCT guardian_user_id FROM users "
        "WHERE guardian_user_id IS NOT NULL")}
    candidates = []
    for row in rows:
        try:
            if int(row['is_admin'] or 0) == 1:
                continue
        except (TypeError, ValueError, OverflowError):
            pass
        if row['id'] in guardian_ids:
            continue
        stamps = [stamp for stamp in (
            _parse_stamp(row['last_login']),
            _parse_stamp(row['last_seen'])) if stamp]
        if not stamps:
            continue
        last_activity = max(stamps)
        is_child = (_as_text(row['account_kind']) == 'child'
                    or _as_text(row['age_band']) == 'under_13')
        months = (RETENTION_CHILD_MONTHS if is_child
                  else RETENTION_INACTIVE_MONTHS)
        # Meses de calendario (24 meses != 720 dias).
        total = now.year * 12 + (now.month - 1) - months
        year, month = total // 12, total % 12 + 1
        day = min(now.day, [31, 29 if year % 4 == 0 and
                            (year % 100 != 0 or year % 400 == 0)
                            else 28, 31, 30, 31, 30, 31, 31, 30,
                            31, 30, 31][month - 1])
        cutoff = now.replace(year=year, month=month, day=day)
        if last_activity < cutoff:
            candidates.append({
                'user_id': row['id'],
                'username': _as_text(row['username']),
                'is_child': is_child,
                'last_activity': last_activity.isoformat(),
                'months': months,
            })
            if len(candidates) >= limit:
                break
    return candidates


def delete_inactive_account(conn, username, user_id):
    """Mesmo purge da exclusao pelo usuario, sem sessao."""
    import secrets as _secrets

    from blueprints.user import (
        _ACCOUNT_PURGE_DELETE_ONLY, _purge_account_pairs,
        _purge_account_residue, _purge_account_tables,
        _purge_club_references, _purge_legal_residue,
        _refund_pending_gifts_to_recipient,
        _succeed_or_delete_led_clubs)
    from core.db import recalc_club_member_count

    member_club_ids = [r['club_id'] for r in conn.execute(
        "SELECT club_id FROM club_members "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()]
    for club_id in _succeed_or_delete_led_clubs(conn, username):
        if club_id not in member_club_ids:
            member_club_ids.append(club_id)
    _purge_club_references(conn, username)
    _purge_account_tables(conn, username,
                          _ACCOUNT_PURGE_DELETE_ONLY)
    _purge_account_residue(conn, username)
    _refund_pending_gifts_to_recipient(conn, username)
    _purge_account_pairs(conn, username)
    for club_id in member_club_ids:
        recalc_club_member_count(conn, club_id)
    conn.execute(
        "UPDATE games SET status = 'aborted', winner = 'aborted', "
        "termination_reason = 'Conta excluída.' "
        "WHERE CAST(status AS TEXT) IN ('active', 'waiting') AND "
        "(CAST(white_user AS TEXT) = ? OR "
        "CAST(black_user AS TEXT) = ? OR "
        "CAST(creator_user AS TEXT) = ?)",
        (username, username, username))
    for column in ('white_user', 'black_user', 'creator_user',
                   'draw_offered_by', 'takeback_requested_by'):
        conn.execute(
            f"UPDATE games SET {column} = 'Conta excluída' "
            f"WHERE CAST({column} AS TEXT) = ?", (username,))
    conn.execute(
        "UPDATE promo_redemptions SET username = ? "
        "WHERE CAST(username AS TEXT) = ?",
        (f"excluida-{_secrets.token_hex(6)}", username))
    _purge_legal_residue(conn, username, user_id)
    conn.execute(
        "DELETE FROM users WHERE id = ?", (user_id,))


def run_retention(apply=False, limit=100, now=None):
    """Devolve candidatos; com apply=True exclui (teto limit)."""
    with get_db() as conn:
        candidates = inactive_candidates(conn, now=now,
                                         limit=limit)
    if not apply:
        return candidates
    deleted = []
    for candidate in candidates:
        try:
            with get_db() as conn:
                conn.execute('BEGIN IMMEDIATE')
                # Reconfere dentro da trava: login concorrente
                # entre a listagem e a exclusao salva a conta.
                fresh = inactive_candidates(conn, now=now,
                                            limit=100000)
                if not any(c['user_id'] == candidate['user_id']
                           for c in fresh):
                    continue
                delete_inactive_account(
                    conn, candidate['username'],
                    candidate['user_id'])
            deleted.append(candidate)
            record_security_event(
                'account_retention_delete',
                username=candidate['username'])
        except Exception:
            logger.exception('retention delete failed')
    return deleted


def maybe_run_opportunistic():
    """No maximo 1x/dia por processo, em thread, teto pequeno.
    Chamado do before_request; nunca bloqueia a requisicao."""
    global _last_opportunistic
    now = time.time()
    with _opportunistic_lock:
        if now - _last_opportunistic < 86400:
            return False
        _last_opportunistic = now
    thread = threading.Thread(
        target=lambda: run_retention(apply=True, limit=20),
        name='capybara-retention', daemon=True)
    thread.start()
    return True
