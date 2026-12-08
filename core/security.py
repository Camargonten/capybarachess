import hmac
import re
import secrets
import sqlite3
import time
import logging
from urllib.parse import urlsplit
from threading import Lock
from functools import wraps
from flask import request, jsonify, session
import chess

logger = logging.getLogger("capybara_security")

class InMemoryRateLimiter:
    """
    Sliding window rate limiter thread-safe em memória.
    Sem dependências externas pesadas (Redis/memcached), ultra-leve e escalável.
    """
    def __init__(self):
        self._requests = {}
        self._lock = Lock()
        self._last_cleanup = time.time()

    def _cleanup(self, now: float) -> None:
        # Chaves de visitantes que sumiram não podem ficar na memória para sempre.
        self._last_cleanup = now
        horizon = now - 3600
        self._requests = {k: v for k, v in self._requests.items() if v and v[-1] > horizon}

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.time()
        with self._lock:
            # Limpeza periódica (a cada minuto) de quem não aparece há mais de uma hora
            if now - self._last_cleanup > 60 or len(self._requests) > 10000:
                self._cleanup(now)

            timestamps = self._requests.get(key, [])
            cutoff = now - window_seconds
            timestamps = [t for t in timestamps if t > cutoff]
            if len(timestamps) >= max_requests:
                self._requests[key] = timestamps
                return False
            timestamps.append(now)
            self._requests[key] = timestamps
            return True

limiter = InMemoryRateLimiter()


class LoginThrottle:
    """Bloqueio temporário após falhas de login (força bruta).

    Conta falhas por (IP, usuário) e por usuário. Em memória; para vários servidores
    troque por Redis mantendo a mesma interface.
    """
    PER_IP_USER_LIMIT = 5
    PER_USER_LIMIT = 20
    WINDOW_SECONDS = 15 * 60

    def __init__(self):
        self._failures = {}
        self._lock = Lock()
        self._last_cleanup = time.time()

    @staticmethod
    def _keys(ip: str, username: str):
        name = username.strip().lower()
        return (f"ipu:{ip}:{name}", f"u:{name}")

    def _recent(self, key: str, now: float):
        recent = [t for t in self._failures.get(key, []) if t > now - self.WINDOW_SECONDS]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def is_blocked(self, ip: str, username: str) -> bool:
        now = time.time()
        ip_user_key, user_key = self._keys(ip, username)
        with self._lock:
            return (len(self._recent(ip_user_key, now)) >= self.PER_IP_USER_LIMIT
                    or len(self._recent(user_key, now)) >= self.PER_USER_LIMIT)

    def record_failure(self, ip: str, username: str) -> None:
        now = time.time()
        with self._lock:
            if now - self._last_cleanup > 300 or len(self._failures) > 20000:
                self._last_cleanup = now
                self._failures = {k: v for k, v in self._failures.items() if v and v[-1] > now - self.WINDOW_SECONDS}
            for key in self._keys(ip, username):
                self._failures.setdefault(key, []).append(now)

    def reset(self, ip: str, username: str) -> None:
        with self._lock:
            self._failures.pop(self._keys(ip, username)[0], None)


login_throttle = LoginThrottle()

def same_origin_guard():
    if request.method in {'GET', 'HEAD', 'OPTIONS'}:
        return None
    if request.headers.get('Sec-Fetch-Site', '').lower() == 'cross-site':
        return jsonify({"error": "Requisição entre sites bloqueada."}), 403
    origin = request.headers.get('Origin')
    if not origin:
        return None
    try:
        parsed_origin = urlsplit(origin)
    except ValueError:
        return jsonify({"error": "Origem da requisição inválida."}), 403
    if parsed_origin.scheme not in {'http', 'https'} or parsed_origin.netloc.lower() != request.host.lower():
        return jsonify({"error": "Origem da requisição inválida."}), 403
    return None

def rate_limit(max_requests: int, window_seconds: int = 60):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr or 'unknown'
            who = session.get('username') or ip
            key = f"{who}:{request.endpoint}"
            if not limiter.is_allowed(key, max_requests, window_seconds):
                logger.warning(f"Rate limit exceeded for {key}")
                response = jsonify({
                    "error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."
                })
                response.headers['Retry-After'] = str(window_seconds)
                return response, 429
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_csrf_token() -> str:
    token = session.get('_csrf_token')
    if not isinstance(token, str) or len(token) < 32:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


def csrf_guard():
    """Exige token CSRF em escrita autenticada; login/cadastro ficam fora."""
    if request.method in {'GET', 'HEAD', 'OPTIONS'}:
        return None
    if request.endpoint in {'auth.login', 'auth.register', 'google_login', 'google_callback'}:
        return None
    if not session.get('username'):
        return None
    expected = session.get('_csrf_token')
    supplied = request.headers.get('X-CSRF-Token', '')
    if not expected or not supplied or not hmac.compare_digest(str(expected), supplied):
        return jsonify({"error": "Sessão expirada ou token de segurança ausente. Recarregue a página."}), 403
    return None


def apply_security_headers(response):
    """
    Aplica os Security Headers recomendados pela OWASP e NIST.
    """
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com https://code.jquery.com https://unpkg.com https://cdnjs.cloudflare.com https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://unpkg.com; "
        "img-src 'self' data: https:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "worker-src 'self' blob:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none';"
    )
    response.headers['Content-Security-Policy'] = csp
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy'] = 'geolocation=(), camera=(), microphone=()'
    response.headers['Cross-Origin-Opener-Policy'] = 'same-origin-allow-popups'
    response.headers['Server'] = 'Capybara'
    if request.is_secure or request.headers.get('X-Forwarded-Proto', '').lower() == 'https':
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    if not request.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-store'
    if request.path.startswith('/static/'):
        # Assets versionados por query na beta; cache longo acelera muito no celular.
        response.headers.setdefault('Cache-Control', 'public, max-age=604800, immutable')
    return response

def validate_username(username: str) -> bool:
    if not isinstance(username, str) or len(username) < 3 or len(username) > 25:
        return False
    if username != username.strip() or '  ' in username:
        return False
    return re.fullmatch(r'[\w .-]+', username) is not None

def password_meets_policy(password) -> bool:
    """Regra única para cadastro e troca de senha: 7 a 128 caracteres e ao menos um símbolo."""
    if not isinstance(password, str) or not 7 <= len(password) <= 128:
        return False
    return any(not character.isalnum() and not character.isspace() for character in password)

def google_account_is_linked(conn: sqlite3.Connection, username: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM users WHERE username = ? AND google_sub IS NOT NULL",
        (username,)
    ).fetchone() is not None

def parse_bounded_integer(value, minimum: int, maximum: int) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and re.fullmatch(r'-?[0-9]+', value):
        parsed = int(value)
    else:
        return None
    return parsed if minimum <= parsed <= maximum else None

def validate_uci_move(move_str: str) -> bool:
    if not isinstance(move_str, str) or len(move_str) not in (4, 5):
        return False
    return re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', move_str.lower()) is not None

def validate_fen(fen_str: str) -> bool:
    if not isinstance(fen_str, str) or not fen_str or len(fen_str) > 120:
        return False
    if re.fullmatch(r'[A-Za-z0-9/ -]+', fen_str) is None or len(fen_str.split(' ')) != 6:
        return False
    try:
        return chess.Board(fen_str).is_valid()
    except Exception:
        return False


def country_from_accept_language(header: str) -> str:
    """Região do idioma do aparelho (cabeçalho Accept-Language, ex.: "pt-BR,pt;q=0.9,en;q=0.8" -> "BR").

    Serve de plano B para a bandeira quando o Google não informa o país. Escolhe o idioma de maior prioridade
    que traga uma região de duas letras.
    """
    if not isinstance(header, str):
        return ''
    candidates = []
    for position, part in enumerate(header.split(',')[:12]):
        tag, _, params = part.strip().partition(';')
        quality = 1.0
        if params.strip().lower().startswith('q='):
            try:
                quality = float(params.strip()[2:])
            except ValueError:
                quality = 0.0
        match = re.fullmatch(r'[A-Za-z]{2,3}[-_]([A-Za-z]{2})', tag.strip())
        if match and quality > 0:
            region = match.group(1).upper()
            if region not in {'XA', 'XB', 'ZZ', 'UN', 'EU'}:
                candidates.append((-quality, position, region))
    return min(candidates)[2] if candidates else ''
