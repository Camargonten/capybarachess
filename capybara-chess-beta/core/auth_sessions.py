"""Sessões persistentes revogáveis (remember-me) do Capybara Chess Beta.

O cookie guarda apenas um token aleatório. No banco fica somente o SHA-256
dele, portanto um vazamento do banco não entrega cookies utilizáveis. A
sessão Flask continua existindo, mas este token permite restaurá-la depois
de reinício do servidor, troca da SECRET_KEY ou fechamento do navegador,
desde que o banco configurado seja persistente.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from core.config import COOKIE_SECURE, REMEMBER_COOKIE_NAME, SESSION_LIFETIME_DAYS
from flask import g, session

from core.db import get_db
from core.security import get_csrf_token

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_MAX_SESSIONS_PER_USER = 12


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_remember_token(username: str) -> str:
    """Cria um token novo para o usuário e limita sessões antigas acumuladas."""
    token = secrets.token_urlsafe(32)
    now = _now()
    expires = now + timedelta(days=SESSION_LIFETIME_DAYS)
    with get_db() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (_stamp(now),))
        conn.execute(
            """
            INSERT INTO auth_sessions (token_hash, username, created_at, expires_at, last_used_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (_hash(token), username, _stamp(now), _stamp(expires), _stamp(now)),
        )
        rows = conn.execute(
            """
            SELECT token_hash FROM auth_sessions
            WHERE username = ?
            ORDER BY created_at DESC, token_hash DESC
            """,
            (username,),
        ).fetchall()
        for row in rows[_MAX_SESSIONS_PER_USER:]:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (row["token_hash"],))
    return token


def authenticate_remember_token(token: str | None) -> str | None:
    if not token or not _TOKEN_RE.fullmatch(token):
        return None
    now = _stamp(_now())
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT s.username
            FROM auth_sessions s
            JOIN users u ON u.username = s.username
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (_hash(token), now),
        ).fetchone()
        if not row:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_hash(token),))
            return None
        conn.execute(
            "UPDATE auth_sessions SET last_used_at = ? WHERE token_hash = ?",
            (now, _hash(token)),
        )
        return row["username"]


def revoke_remember_token(token: str | None) -> None:
    if not token or not _TOKEN_RE.fullmatch(token):
        return
    with get_db() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_hash(token),))


def revoke_user_sessions(username: str) -> None:
    with get_db() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE username = ?", (username,))


def set_remember_cookie(response, token: str):
    response.set_cookie(
        REMEMBER_COOKIE_NAME,
        token,
        max_age=SESSION_LIFETIME_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        path="/",
    )
    return response


def clear_remember_cookie(response):
    response.delete_cookie(
        REMEMBER_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        path="/",
    )
    return response


def establish_authenticated_session(username: str, response=None):
    """Grava identidade revogável na sessão e emite cookie persistente."""
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, auth_version FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not user:
        raise LookupError("Conta não encontrada ao criar sessão.")
    session.clear()
    session.permanent = True
    session["username"] = username
    session["user_id"] = int(user["id"])
    session["auth_version"] = int(user["auth_version"] or 1)
    get_csrf_token()
    token = issue_remember_token(username)
    if response is not None:
        response.headers["X-CSRF-Token"] = session.get("_csrf_token", "")
        set_remember_cookie(response, token)
    else:
        g.pending_remember_token = token
        g.clear_remember_cookie = False
    return response


def session_identity_is_valid() -> bool:
    username = session.get("username")
    user_id = session.get("user_id")
    auth_version = session.get("auth_version")
    if not username or not isinstance(user_id, int) or not isinstance(auth_version, int):
        return False
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, auth_version FROM users WHERE username = ?", (username,)
        ).fetchone()
    return bool(user and int(user["id"]) == user_id and int(user["auth_version"] or 1) == auth_version)
