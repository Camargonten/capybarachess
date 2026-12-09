import os
import secrets
import shutil
import warnings
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, '.env'))

APP_ENV = os.environ.get('APP_ENV', 'development').lower()
APP_DEBUG = os.environ.get('APP_DEBUG', 'false').lower() == 'true'
PORT = int(os.environ.get('PORT', 5000))
APP_NAME = 'Capybara Chess Beta'
APP_VERSION = '0.9.0-beta.34'

def _bounded_env_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))

# Sessão longa por padrão: fechar o navegador/PWA ou reiniciar o servidor não
# deve obrigar o jogador a entrar de novo. O token revogável fica no banco.
SESSION_LIFETIME_DAYS = _bounded_env_int('SESSION_LIFETIME_DAYS', 180, 1, 365)
REMEMBER_COOKIE_NAME = 'capybara_remember'
REQUIRE_PERSISTENT_DB = os.environ.get('REQUIRE_PERSISTENT_DB', 'false').lower() == 'true'

SECRET_KEY = os.environ.get('SECRET_KEY')
if APP_ENV == 'production' and not SECRET_KEY:
    raise RuntimeError('FATAL: SECRET_KEY precisa ser configurada no ambiente de produção.')
if APP_ENV == 'production' and APP_DEBUG:
    raise RuntimeError('FATAL: APP_DEBUG não pode estar ligado em produção.')
if APP_ENV == 'production' and SECRET_KEY and len(SECRET_KEY) < 32:
    raise RuntimeError('FATAL: SECRET_KEY de produção precisa ter pelo menos 32 caracteres.')
if not 1 <= PORT <= 65535:
    raise RuntimeError('FATAL: PORT fora do intervalo válido.')
SECRET_KEY = SECRET_KEY or secrets.token_hex(32)

# Banco persistente (PostgreSQL: Neon, Supabase, Render Postgres...). Sem DATABASE_URL o app usa SQLite local.
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
USING_POSTGRES = DATABASE_URL.lower().startswith(('postgres://', 'postgresql://'))
if DATABASE_URL and not USING_POSTGRES:
    raise RuntimeError('DATABASE_URL deve começar com postgres:// ou postgresql://')

DATABASE_PATH = os.environ.get('DATABASE_PATH', os.path.join(BASE_DIR, 'capybara.db'))
if APP_ENV == 'production' and USING_POSTGRES:
    pass  # os dados ficam no PostgreSQL; DATABASE_PATH não é usado
elif APP_ENV == 'production':
    configured_database_path = os.environ.get('DATABASE_PATH')
    if not configured_database_path or not os.path.isabs(configured_database_path):
        raise RuntimeError('DATABASE_PATH deve apontar para um caminho absoluto.')
    database_directory = os.path.dirname(configured_database_path)
    try:
        os.makedirs(database_directory, exist_ok=True)
    except OSError as error:
        if os.environ.get('RENDER', '').lower() != 'true':
            raise RuntimeError('O diretório configurado em DATABASE_PATH não pode ser criado.') from error
        database_directory = '/tmp'
        DATABASE_PATH = os.path.join(database_directory, 'capybara.db')
        warnings.warn('DATABASE_PATH não é gravável no Render; usando /tmp/capybara.db.', RuntimeWarning)
    database_file_writable = not os.path.exists(DATABASE_PATH) or os.access(DATABASE_PATH, os.W_OK)
    if not os.access(database_directory, os.W_OK) or not database_file_writable:
        if os.environ.get('RENDER', '').lower() == 'true':
            database_directory = '/tmp'
            DATABASE_PATH = os.path.join(database_directory, 'capybara.db')
            warnings.warn('DATABASE_PATH não é gravável no Render; usando /tmp/capybara.db.', RuntimeWarning)
        else:
            raise RuntimeError('O diretório configurado em DATABASE_PATH não permite escrita.')
if APP_ENV == 'production' and not USING_POSTGRES:
    message = ('Banco persistente não configurado: usando SQLite local. Em hospedagem com disco efêmero '
               '(ex.: Render grátis), os dados serão APAGADOS a cada reinício. Configure um PostgreSQL externo (veja DEPLOY.md).')
    if REQUIRE_PERSISTENT_DB:
        raise RuntimeError('FATAL: ' + message)
    warnings.warn(message, RuntimeWarning)

DATABASE_PERSISTENCE = 'postgres' if USING_POSTGRES else 'sqlite'
DATABASE_PERSISTENT_EXPECTED = USING_POSTGRES or APP_ENV != 'production'
COOKIE_SECURE = os.environ.get('COOKIE_SECURE', str(APP_ENV == 'production')).lower() == 'true'

def resolve_stockfish_candidates(configured_path: str | None = None) -> tuple[str, ...]:
    candidates = [
        configured_path,
        shutil.which('stockfish'),
        '/usr/games/stockfish',
        '/usr/bin/stockfish',
        'stockfish',
    ]
    seen = set()
    resolved_candidates = []
    for candidate in candidates:
        if not candidate:
            continue
        resolved = shutil.which(candidate) if os.path.sep not in candidate else os.path.abspath(candidate)
        if not resolved or resolved in seen:
            continue
        seen.add(resolved)
        real_path = os.path.realpath(resolved)
        if os.path.isfile(real_path) and os.access(real_path, os.X_OK):
            resolved_candidates.append(resolved)
    return tuple(resolved_candidates)

STOCKFISH_CANDIDATES = resolve_stockfish_candidates(os.environ.get('STOCKFISH_PATH'))
STOCKFISH_PATH = STOCKFISH_CANDIDATES[0] if STOCKFISH_CANDIDATES else None
if APP_ENV == 'production' and not STOCKFISH_PATH:
    raise RuntimeError('Stockfish não foi encontrado como arquivo executável; configure STOCKFISH_PATH no ambiente de produção.')

GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()

ADMIN_USERS = [u.strip().lower() for u in os.environ.get('ADMIN_USERS', '').split(',') if u.strip()]

