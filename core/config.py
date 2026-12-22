"""Configuração por variáveis de ambiente (única fonte).

Produção falha fechada: SECRET_KEY fraca/ausente, debug ligado ou
APP_ENV desconhecido não sobem em silêncio. Sem DATABASE_URL usa
SQLite local; com ela, PostgreSQL (core/db_postgres.py).
"""
import os
import secrets
import shutil
import unicodedata
import warnings
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Beta 129 (500#87): em producao declarada no ambiente, .env local nao
# sobrescreve/completa segredo do host em silencio.
if os.environ.get('APP_ENV', '').strip().lower() not in ('production', 'prod'):
    load_dotenv(os.path.join(BASE_DIR, '.env'))

# Beta 72: 'prod' é apelido de produção — um typo comum não pode desligar
# as guardas de SECRET_KEY/debug/banco persistente.
APP_ENV = os.environ.get('APP_ENV', 'development').strip().lower()
if APP_ENV == 'prod':
    APP_ENV = 'production'
elif APP_ENV not in ('development', 'production', 'test', 'testing'):
    # Beta 95: APP_ENV desconhecido (typo) desligava as guardas de
    # produção em silêncio — avisa e trata como produção (fail-closed).
    warnings.warn(f'APP_ENV desconhecido ({APP_ENV!r}); tratando como production.', RuntimeWarning)
    APP_ENV = 'production'
def _env_bool(name, default=False):
    # Beta 95: '1'/'yes'/'on' também são verdade — só aceitar 'true'
    # desligava COOKIE_SECURE em produção sem aviso.
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in ('true', '1', 'yes', 'on'):
        return True
    if value in ('false', '0', 'no', 'off', ''):
        return False
    # Beta 96: typo ('banana') virava False em silencio e desligava guarda.
    warnings.warn(f'{name} invalido ({raw!r}); usando o padrao.', RuntimeWarning)
    return default


APP_DEBUG = _env_bool('APP_DEBUG')
# Beta 72: PORT inválido (texto ou fora do intervalo) cai no padrão com
# aviso, em vez de derrubar o boot com traceback.
try:
    PORT = int(os.environ.get('PORT', 5000))
    if not 1 <= PORT <= 65535:
        raise ValueError(PORT)
except (TypeError, ValueError):
    warnings.warn('PORT inválido; usando a porta padrão 5000.', RuntimeWarning)
    PORT = 5000
APP_NAME = 'Capybara Chess Beta'
APP_VERSION = '0.9.0-beta.355'

def _bounded_env_int(name, default, minimum, maximum):
    try:
        value = int(os.environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))

# Beta 144 (500#34): sessao e remember com vidas SEPARADAS. O cookie
# de sessao Flask (assinado, sem revogacao propria) vale no maximo
# SESSION_LIFETIME_DAYS (padrao 30); quem mantem o login por meses e
# o remember revogavel/rotativo (padrao 180), que restaura a sessao
# vencida em silencio. Antes um unico valor (180, ate 365) valia
# para os dois: cookie de sessao roubado valia o mesmo que o
# remember. Deploy que definiu SESSION_LIFETIME_DAYS pensando no
# login longo deve definir tambem REMEMBER_LIFETIME_DAYS.
SESSION_LIFETIME_DAYS = _bounded_env_int('SESSION_LIFETIME_DAYS', 30, 1, 365)
REMEMBER_LIFETIME_DAYS = _bounded_env_int('REMEMBER_LIFETIME_DAYS', 180, 1, 365)
REQUIRE_PERSISTENT_DB = _env_bool('REQUIRE_PERSISTENT_DB')
# Beta 136 (500#39/#41): ProxyFix so atras de proxy confiavel. Antes
# era incondicional: deploy direto permitia forjar X-Forwarded-For
# (furava rate-limit/throttle por IP) e X-Forwarded-Proto (HSTS).
# Render sempre define RENDER=true e poe o proxy na frente; outro
# host atras de proxy declara TRUST_PROXY=true explicitamente.
TRUST_PROXY = _env_bool('TRUST_PROXY') or os.environ.get('RENDER', '').strip().lower() == 'true'
# Beta 136 (500#40, parcial): allowlist opcional de Host. Definida
# (ALLOWED_HOSTS=a.com,b.com), Host fora da lista e recusado antes
# de qualquer rota (callback OAuth/same-origin nao confiam em Host
# forjado). Sem definir, comportamento atual (o dono configura).
ALLOWED_HOSTS = frozenset(
    h.strip().lower() for h in os.environ.get('ALLOWED_HOSTS', '').split(',') if h.strip())

def _normalized_secret(value):
    # Sem acento/caixa/separador: exemplo publico disfarcado ou com
    # prefixo/sufixo colado continua sendo o mesmo exemplo.
    decomposed = unicodedata.normalize('NFKD', str(value or ''))
    return ''.join(ch for ch in decomposed.upper()
                   if ch.isalnum() and not unicodedata.combining(ch))


# Exemplos publicos longos (README/.env.example dos dois lados):
# contidos no valor, mesmo com prefixo/sufixo, nao valem como segredo.
_PLACEHOLDER_SECRETS_NORMALIZED = {
    _normalized_secret(item) for item in (
        'mesmo-segredo-configurado-no-jogo', 'sua-senha-do-painel',
        'troque-por-um-segredo-longo-e-aleatorio', 'troque-esta-senha',
        'troque-por-uma-chave-aleatoria-longa',
        'troque-por-outra-chave-aleatoria',
        'defina-uma-senha-longa-so-sua', 'troque-por-uma-senha-longa',
        'replace-with-a-random-secret', 'escolha-um-codigo-secreto',
        'troque-por-um-codigo-secreto',
    )
}


def _weak_production_secret(value) -> bool:
    """Regua unica de chave de sessao em producao (principal e fallback).

    Beta 129 (500#85): comprimento so nao basta — 'a'*32 ou frase
    obvia assinava sessao previsivel. Integracao 1 (E3): o fallback
    so conferia comprimento, entao 'a'*32 e o placeholder longo do
    painel subiam em producao e cookie assinado com chave previsivel
    voltava a ser forjavel durante a rotacao. Chave gerada
    (Render/token_hex) passa folgado.
    """
    if not value or len(value) < 32 or len(set(value)) < 12:
        return True
    if any(word in value.lower() for word in (
            'secret', 'segredo', 'changeme', 'password', 'senha',
            'capybara', 'capivara', '123456', 'troque', 'replace',
            'example', 'exemplo', 'placeholder')):
        return True
    normalized = _normalized_secret(value)
    if any(item in normalized for item in _PLACEHOLDER_SECRETS_NORMALIZED):
        return True
    # Bloco repetido ('0123456789abcdef' x2): distinto alto, previsivel.
    for period in range(1, 33):
        if len(value) >= 2 * period and all(
                value[i] == value[i % period] for i in range(len(value))):
            return True
    return False


SECRET_KEY = os.environ.get('SECRET_KEY')
if APP_ENV == 'production' and not SECRET_KEY:
    raise RuntimeError('FATAL: SECRET_KEY precisa ser configurada no ambiente de produção.')
if APP_ENV == 'production' and APP_DEBUG:
    raise RuntimeError('FATAL: APP_DEBUG não pode estar ligado em produção.')
if APP_ENV == 'production' and SECRET_KEY and len(SECRET_KEY) < 32:
    raise RuntimeError('FATAL: SECRET_KEY de produção precisa ter pelo menos 32 caracteres.')
if APP_ENV == 'production' and SECRET_KEY and _weak_production_secret(SECRET_KEY):
    raise RuntimeError('FATAL: SECRET_KEY de produção fraca/previsível; gere uma aleatória (openssl rand -hex 32).')
SECRET_KEY = SECRET_KEY or secrets.token_hex(32)
# Beta 136 (500#86): rotacao sem deslogar todo mundo. Runbook: a
# chave nova vira SECRET_KEY e a antiga entra em
# SECRET_KEY_FALLBACKS (separadas por virgula, max. 3) por um ciclo;
# depois a antiga sai. Cookie assinado com a antiga continua
# legivel (Flask SECRET_KEY_FALLBACKS); sessao nova assina com a
# principal. Mesma forca minima da principal em producao.
SECRET_KEY_FALLBACKS = [
    k.strip() for k in os.environ.get('SECRET_KEY_FALLBACKS', '').split(',')
    if k.strip()][:3]
if APP_ENV == 'production' and any(len(k) < 32 for k in SECRET_KEY_FALLBACKS):
    raise RuntimeError('FATAL: SECRET_KEY_FALLBACKS de producao precisa ter pelo menos 32 caracteres cada.')
# Integracao 1 (E3): fallback passa pela MESMA regua da principal
# (distintos/palavras fracas/placeholder/bloco repetido), nao so
# comprimento: cookie antigo assinado com chave previsivel nao pode
# voltar a ser forjavel so porque entrou na rotacao.
if APP_ENV == 'production' and any(
        _weak_production_secret(k) for k in SECRET_KEY_FALLBACKS):
    raise RuntimeError('FATAL: SECRET_KEY_FALLBACKS de producao fraca/previsivel; use a chave antiga real gerada, nao exemplo nem repeticao.')

# Integracao 1 (E4): ADM_PROMO_CODE/PROMO_CODE_* de exemplo com
# prefixo/sufixo ('escolha-um-codigo-secreto-123') ativava o
# unlock_all previsivel a partir do .env.example -- a conferencia em
# core/constants.py era igualdade da forma normalizada. Sem mexer em
# constants (frente do catalogo), a limpeza roda aqui: config e
# importado antes de constants no app (xadrez.py/blueprints), entao
# remover a variavel do ambiente impede a ativacao. Rotacao
# previsivel removida cai no comportamento ja documentado de env
# invalida (codigo atual segue valendo). O valor nunca vai ao aviso.
_PROMO_PLACEHOLDERS_NORMALIZED = {
    _normalized_secret(item) for item in (
        'escolha-um-codigo-secreto', 'troque-por-um-codigo-secreto')}


def predictable_promo_code(value) -> bool:
    normalized = _normalized_secret(
        str(value or '').strip().strip('\'"'))
    if len(normalized) < 12:
        return False  # curto ja e recusado em constants, com o aviso dele
    if any(item in normalized or item.startswith(normalized)
           for item in _PROMO_PLACEHOLDERS_NORMALIZED):
        return True
    for brand in ('CAPYBARA', 'CAPIVARA', 'XADREZ'):
        if normalized.startswith(brand) and \
                normalized[len(brand):].isdigit():
            return True
    return False


for _promo_env_name in list(os.environ):
    if _promo_env_name == 'ADM_PROMO_CODE' or \
            _promo_env_name.startswith('PROMO_CODE_'):
        if predictable_promo_code(os.environ.get(_promo_env_name)):
            del os.environ[_promo_env_name]
            warnings.warn(
                f'{_promo_env_name} previsivel/de exemplo; codigo nao '
                'ativado. Troque por um codigo secreto de verdade.',
                RuntimeWarning)
del _promo_env_name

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
COOKIE_SECURE = _env_bool('COOKIE_SECURE', APP_ENV == 'production')
if APP_ENV == 'production' and not COOKIE_SECURE:
    # Beta 96: cookie de sessao sem Secure em producao e fail-open.
    raise RuntimeError('FATAL: COOKIE_SECURE nao pode ser falso em producao.')

# Beta 143 (500#25): com cookie Secure (producao), sessao e remember
# usam o prefixo __Host- (exige Secure + Path=/ + sem Domain, tudo ja
# verdade aqui): subdominio comprometido nao planta/sobrescreve o
# cookie da conta. Em dev http o prefixo seria recusado pelo
# navegador, entao o nome classico segue. O nome antigo do remember
# continua sendo LIDO (migracao sem deslogar) e apagado na rotacao.
LEGACY_REMEMBER_COOKIE_NAME = 'capybara_remember'
REMEMBER_COOKIE_NAME = ('__Host-capybara_remember' if COOKIE_SECURE
                        else LEGACY_REMEMBER_COOKIE_NAME)
SESSION_COOKIE_NAME = '__Host-session' if COOKIE_SECURE else 'session'
# Beta 143 (500#67): versao vigente dos termos aceitos no cadastro;
# o aceite (versao + instante) fica registrado no servidor. Mudou o
# texto dos termos, sobe esta data junto.
TERMS_VERSION = '2026-12-22.2'  # juizes: GPL-3.0-or-later, selos internos, bots ficticios
# Rodada 354/355 (Kids/LGPD): privacidade e consentimento do
# responsavel tem versao propria, aceita com clique real e
# registrada em legal_acceptances (append-only). Mudou o texto,
# sobe a data junto e o reaceite e pedido (sem regravar em
# silencio no login).
PRIVACY_VERSION = '2026-12-22.1'  # juizes: exportacao/retencao de denuncia
GUARDIAN_CONSENT_VERSION = '2026-12-22'
LEGAL_GRACE_DAYS = 30  # legado sem idade/aceite: carencia registrada
# Juiz 2: carencia so p/ conta anterior a esta data (2026-12-22
# 00:00 America/Sao_Paulo); conta nova (senha ou Google) sem
# idade/aceite nao ganha carencia: social/loja fechados ate declarar.
LEGAL_GRACE_CUTOFF_EPOCH = 1797908400
RETENTION_INACTIVE_MONTHS = 24  # conta comum/adolescente
RETENTION_CHILD_MONTHS = 12  # conta de crianca (<13)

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
# Beta 141 (500#355): aquecer 1 motor no boot so em producao (primeiro
# lance do bot sem pagar a abertura do Stockfish). Teste/dev nunca
# aquecem; producao pode desligar com ENGINE_WARMUP=false.
ENGINE_WARMUP = APP_ENV == 'production' and _env_bool('ENGINE_WARMUP', True)
if APP_ENV == 'production' and not STOCKFISH_PATH:
    raise RuntimeError('Stockfish não foi encontrado como arquivo executável; configure STOCKFISH_PATH no ambiente de produção.')

GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()

# Beta 129 (500#89): so um dos GOOGLE_CLIENT_* desliga o Google em
# silencio (typo no painel) — avisa no boot sem derrubar o jogo.
if bool(GOOGLE_CLIENT_ID) != bool(GOOGLE_CLIENT_SECRET):
    warnings.warn('GOOGLE_CLIENT_ID/GOOGLE_CLIENT_SECRET incompletos: login Google desligado.', RuntimeWarning)

ADMIN_USERS = [u.strip().lower() for u in os.environ.get('ADMIN_USERS', '').split(',') if u.strip()]

