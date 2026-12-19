"""Ciclo 9 back: latencia cadastro/troca de nome/canonical/login
(colunas username_skeleton/display_skeleton/username_fold +
indices, candidatos reverificados, fallback NULL, backfill em
lotes), bugs Postgres P0 (aceite de desafio de clube ranqueado),
P1 (/clubs/list is_member), P2/P3 (ordem NULL de selos, LIKE caixa).

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo9back.db python3 tests/test_ciclo9_back.py
Bateria Postgres (mesmas expectativas, banco descartavel; BLOB e
trace sao so do SQLite — coluna TEXT do PG nao guarda BLOB):
    DATABASE_URL=postgresql://... python3 tests/test_ciclo9_back.py
(compra real desligada, sem producao/segredos)

Latencia provada por CONTAGEM de linhas candidatas/SQL, nao por
tempo de parede: com 2.000 contas preenchidas, a sonda de cadastro
livre le 0 candidatos (antes lia as 2.000+ linhas, 2x por cadastro).
"""
import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo9back.db')
    if os.environ['DATABASE_PATH'].startswith('/tmp/'):
        for _suffix in ('', '-wal', '-shm'):
            try:
                os.unlink(os.environ['DATABASE_PATH'] + _suffix)
            except OSError:
                pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []
_checks = [0]


def check(cond, label):
    _checks[0] += 1
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
import core.db as dbmod  # noqa: E402
from core.config import USING_POSTGRES  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.sanitize import as_text  # noqa: E402
from core.security import (  # noqa: E402
    confusable_skeleton, hash_password, limiter, username_fold)
import blueprints.auth as auth_mod  # noqa: E402
from blueprints.social import _canonical_username  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo9'
PW_HASH = hash_password(PW)

_stats = {'queries': []}
_orig_conn = dbmod.get_db_connection


def _counting_conn():
    conn = _orig_conn()
    try:
        conn.set_trace_callback(
            lambda s: _stats['queries'].append(s))
    except Exception:
        pass
    return conn


dbmod.get_db_connection = _counting_conn


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, expect=None):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if expect is not None:
        check(r.status_code == expect,
              f'cadastro {name!r} -> {expect} (veio {r.status_code})')
    return c, r


def login(name):
    c = client()
    r = c.post('/login', json={'username': name, 'password': PW})
    return c, r


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def val(row, key):
    return row[key] if isinstance(row, dict) else row[key]


def seed(username, display, filled=False):
    """Conta suja legada direto no banco (colunas NULL = legado)."""
    cols = (confusable_skeleton(as_text(username)),
            confusable_skeleton(as_text(display)),
            username_fold(as_text(username))) if filled else (None,) * 3
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (username, display_name, password, "
            "coins, rating, username_skeleton, display_skeleton, "
            "username_fold) VALUES (?, ?, ?, 5000, 900, ?, ?, ?)",
            (username, display, PW_HASH) + cols)


# --- 0. Fonte/tradutor: SQL novo sem residuo, sem varredura velha --
_src = {name: open(os.path.join(ROOT, path), encoding='utf-8').read()
        for name, path in (('auth', 'blueprints/auth.py'),
                           ('user', 'blueprints/user.py'),
                           ('social', 'blueprints/social.py'),
                           ('db', 'core/db.py'),
                           ('xadrez', 'xadrez.py'))}
check("SELECT username, display_name FROM users\")" not in _src['auth']
      and 'username_skeleton = ?' in _src['auth'],
      'cadastro sem varredura inteira, candidatos por esqueleto')
check("SELECT username FROM users\")" not in _src['social']
      and 'username_fold = ?' in _src['social'],
      'canonical sem varredura inteira, candidatos por fold')
check("date('now')" not in _src['social']
      and "substr(datetime('now'), 1, 10)" in _src['social'],
      "P0: sem date('now') no social (500 no PG)")
check('CAST(EXISTS(SELECT 1 FROM club_members' in _src['social'],
      'P1: is_mine com CAST AS INTEGER')
for _q in (
        "SELECT username, display_name FROM users "
        "WHERE username_skeleton = ? OR display_skeleton = ? "
        "OR username_skeleton IS NULL OR display_skeleton IS NULL",
        "SELECT username FROM users WHERE username_fold = ? "
        "OR username_fold IS NULL ORDER BY username",
        "SELECT id FROM users WHERE username_fold = ? "
        "OR username_fold IS NULL ORDER BY id",
        "UPDATE users SET username_skeleton = ?, "
        "display_skeleton = ?, username_fold = ? WHERE id = ?",
        "SELECT COUNT(*) AS n FROM club_challenges cc JOIN games g "
        "ON CAST(g.id AS TEXT) = CAST(cc.game_id AS TEXT) "
        "WHERE CAST(g.created_at AS TEXT) "
        ">= substr(datetime('now'), 1, 10)"):
    _t = translate_sql(_q)
    check('?' not in _t.sql and _t.sql.count('%s') == _q.count('?'),
          f'tradutor PG sem residuo: {_q[:48]}...')

# --- 1. Base suja legada (colunas NULL) ----------------------------
# Gemeas legadas ana/Ana so existem em base onde o indice unico
# LOWER(username) nao foi criado (boot pula com duplicados); a
# fixture derruba o indice p/ simular essa base.
with get_db() as conn:
    conn.execute("DROP INDEX IF EXISTS users_username_lower_unique")
seed('ana', 'ana')            # gemea de menor id
seed('Ana', 'Ana')            # gemea: canonical cai nela
seed('mariaé', 'Maria É')
seed('dono1', 'Capivara Rei')
seed('dono3', 'ope')  # display latino p/ homoglifo cirilico puro
seed('straße', 'straße')
seed('İSTANBUL', 'İSTANBUL')
seed('ﬀplayer', 'ﬀplayer')
seed('Kelvin', 'Kelvin')
seed('ｊｏｇａｄｏｒ', 'ｊｏｇａｄｏｒ')   # largura cheia
seed('αλφα', 'αλφα')          # grego legitimo
seed('semdisplay', None)
seed('displayvazio', '')
seed('displayespaco', '   ')
seed('decomp', 'José')   # display decomposto (NFD)
if not USING_POSTGRES:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (username, display_name, password, "
            "coins, rating) VALUES (CAST('blobuser' AS BLOB), "
            "CAST('Blob Display' AS BLOB), ?, 5000, 900)", (PW_HASH,))


def sondas_repetiveis(fase):
    """Mesmas respostas com NULL (fallback) e apos backfill."""
    # 'оре' = homoglifo cirilico puro do display 'ope' (misturado
    # com latino a validacao de username ja recusa 400, como antes)
    for nome in ('MARIAÉ', 'strasse', 'jogador', 'оре'):
        _c, r = register(nome)
        check(r.status_code == 409
              and r.get_json().get('error')
              == 'Nome de usuário já está em uso.',
              f'{fase}: cadastro {nome!r} 409 (veio {r.status_code})')
    with get_db() as conn:
        check(_canonical_username(conn, 'ANA') == 'Ana',
              f'{fase}: canonical ANA -> Ana (ordem binaria)')
        check(_canonical_username(conn, 'ana') == 'ana',
              f'{fase}: canonical exato ana -> ana')
        check(_canonical_username(conn, 'STRASSE') == 'straße',
              f'{fase}: canonical STRASSE -> straße (ß->ss)')
        check(_canonical_username(conn, 'i̇stanbul') == 'İSTANBUL',
              f'{fase}: canonical i+combinante -> İSTANBUL')
        check(_canonical_username(conn, 'FFPLAYER') == 'ﬀplayer',
              f'{fase}: canonical FFPLAYER -> ﬀplayer')
        check(_canonical_username(conn, 'KELVIN') == 'Kelvin',
              f'{fase}: canonical KELVIN -> Kelvin')
        check(_canonical_username(conn, 'JOGADOR') == 'JOGADOR',
              f'{fase}: canonical nao dobra largura cheia (como antes)')
        check(_canonical_username(conn, 'ninguem9') == 'ninguem9',
              f'{fase}: canonical inexistente devolve digitado')
        if not USING_POSTGRES:
            check(_canonical_username(conn, 'BLOBUSER') == 'blobuser',
                  f'{fase}: canonical BLOBUSER -> blobuser (BLOB)')
    _c, r = login('ANA')
    check(r.status_code == 200
          and r.get_json().get('username') == 'ana',
          f'{fase}: login ANA -> ana menor id (veio '
          f"{r.status_code} {r.get_json().get('username')})")
    _c, r = login('Ana')
    check(r.get_json().get('username') == 'Ana',
          f'{fase}: login exato Ana -> Ana')
    _c, r = login('STRASSE')
    check(r.get_json().get('username') == 'straße',
          f'{fase}: login STRASSE -> straße')


sondas_repetiveis('NULL')

# troca de nome com fallback NULL: mensagens distintas preservadas
troca, _r = register('trocanome9', expect=200)
limiter._requests.clear()
r = troca.post('/profile/name', json={'display_name': 'Ana'})
check(r.status_code == 400 and r.get_json().get('error')
      == 'Esse nome já é o usuário de outra conta.',
      f'NULL: nome = username alheio 400 msg username ({r.status_code})')
limiter._requests.clear()
r = troca.post('/profile/name', json={'display_name': 'Capivara Rei'})
check(r.status_code == 400 and r.get_json().get('error')
      == 'Esse nome já está em uso por outra conta.',
      f'NULL: nome = display alheio 400 msg display ({r.status_code})')
limiter._requests.clear()
r = troca.post('/profile/name',
               json={'display_name': 'Cаpivara Rei'})
check(r.status_code == 400 and r.get_json().get('error')
      == 'Esse nome já está em uso por outra conta.',
      f'NULL: nome homoglifo de display 400 msg display ({r.status_code})')

# --- 2. Backfill no boot: completo, marcador, idempotente ----------
init_db()
_nulls = one("SELECT COUNT(*) AS n FROM users "
             "WHERE username_skeleton IS NULL "
             "OR display_skeleton IS NULL OR username_fold IS NULL")
check(val(_nulls, 'n') == 0, 'backfill: 0 NULLs apos boot')
_marker = one("SELECT COUNT(*) AS n FROM schema_migrations "
              "WHERE version = 'name_skeletons_v1'")
check(val(_marker, 'n') == 1, 'backfill: marcador name_skeletons_v1')
_row = one("SELECT username_skeleton, display_skeleton, username_fold "
           "FROM users WHERE CAST(username AS TEXT) = 'straße'")
check((val(_row, 'username_skeleton'), val(_row, 'username_fold'))
      == ('strasse', 'strasse'),
      'backfill: straße esqueleto/fold = strasse')
_row = one("SELECT display_name, display_skeleton FROM users "
           "WHERE CAST(username AS TEXT) = 'semdisplay'")
check(val(_row, 'display_name') == 'semdisplay'
      and val(_row, 'display_skeleton') == 'semdisplay',
      'boot: cura display NULL->username anula e backfill recomputa')
_antes = [(val(r, 'username_skeleton'), val(r, 'display_skeleton'),
           val(r, 'username_fold')) for r in sql(
               "SELECT username_skeleton, display_skeleton, "
               "username_fold FROM users ORDER BY id")]
init_db()
_depois = [(val(r, 'username_skeleton'), val(r, 'display_skeleton'),
            val(r, 'username_fold')) for r in sql(
                "SELECT username_skeleton, display_skeleton, "
                "username_fold FROM users ORDER BY id")]
check(_antes == _depois, 'backfill: 2o boot idempotente')
sondas_repetiveis('backfill')

# --- 3. Permitidos identicos + colunas gravadas pelos escritores ---
_c, r = register('mariae', expect=200)   # acento distingue
_row = one("SELECT username_skeleton, display_skeleton, username_fold "
           "FROM users WHERE CAST(username AS TEXT) = 'mariae'")
check((val(_row, 'username_skeleton'), val(_row, 'display_skeleton'),
       val(_row, 'username_fold')) == ('mariae', '', 'mariae'),
      'cadastro grava esqueleto/fold, display nasce vazio')
register('Capivara Rei', expect=200)     # grafia exata do display
register('alpha', expect=200)            # grego nao bloqueia latino
register('josé', expect=200)             # exato do display decomposto
if not USING_POSTGRES:
    _c, r = register('blobuser')
    check(r.status_code == 409, 'cadastro = username BLOB 409')
    _c, r = register('Blob Display')
    check(r.status_code == 200,
          f'cadastro = grafia exata do display BLOB 200 ({r.status_code})')

# recusa antes do scrypt (contagem de hash = 0)
_hash_calls = [0]
_orig_hash = auth_mod.hash_password


def _counting_hash(password):
    _hash_calls[0] += 1
    return _orig_hash(password)


auth_mod.hash_password = _counting_hash
try:
    _c, r = register('MARIAÉ')
finally:
    auth_mod.hash_password = _orig_hash
check(r.status_code == 409 and _hash_calls[0] == 0,
      f'nick tomado recusa antes do scrypt (hash x{_hash_calls[0]})')

# troca de nome: sucesso grava display_skeleton; reenvio nao cobra
limiter._requests.clear()
r = troca.post('/profile/name', json={'display_name': 'Troca Nove'})
check(r.status_code == 200 and r.get_json().get('charged') == 0,
      f'troca de nome livre 200 sem cobranca ({r.status_code})')
_row = one("SELECT display_skeleton FROM users "
           "WHERE CAST(username AS TEXT) = 'trocanome9'")
check(val(_row, 'display_skeleton') == 'troca nove',
      'troca grava display_skeleton no mesmo UPDATE')
limiter._requests.clear()
r = troca.post('/profile/name', json={'display_name': 'Troca Nove'})
check(r.status_code == 200 and r.get_json().get('charged') == 0,
      'reenviar nome atual nao cobra nem colide')
limiter._requests.clear()
r = troca.post('/profile/name', json={'display_name': 'Ana'})
check(r.status_code == 400 and r.get_json().get('error')
      == 'Esse nome já é o usuário de outra conta.',
      'backfill: nome = username alheio segue 400 msg username')

# reset: display volta ao username com esqueleto copiado
limiter._requests.clear()
r = troca.post('/account/reset',
               json={'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(r.status_code == 200, f'reset 200 ({r.status_code})')
_row = one("SELECT display_name, display_skeleton, username_skeleton "
           "FROM users WHERE CAST(username AS TEXT) = 'trocanome9'")
check(val(_row, 'display_name') == 'trocanome9'
      and val(_row, 'display_skeleton')
      == val(_row, 'username_skeleton') == 'trocanome9',
      'reset copia username_skeleton p/ display_skeleton')

# Google: conta nova grava as colunas (callback simulado)
google = xadrez.oauth.google
google.authorize_access_token = lambda: {'userinfo': {
    'sub': 'g-ciclo9', 'email': 'ciclo9@example.com',
    'email_verified': True, 'name': 'Google Nove', 'locale': 'pt-BR'}}
gc = client()
with gc.session_transaction() as sess:
    sess['google_intent'] = {'intent': 'login', 'username': None,
                             'issued_at': time.time()}
r = gc.get('/auth/google/callback')
check(r.status_code == 302, f'google callback 302 ({r.status_code})')
_row = one("SELECT username, username_skeleton, display_skeleton, "
           "username_fold FROM users WHERE google_sub = 'g-ciclo9'")
check(_row is not None
      and val(_row, 'username_skeleton')
      == confusable_skeleton(val(_row, 'username'))
      and val(_row, 'display_skeleton') == ''
      and val(_row, 'username_fold')
      == username_fold(val(_row, 'username')),
      'cadastro Google grava esqueleto/fold')

# corrida de gemeas: 1 sucesso + 1x409
_results = []
_barrier = threading.Barrier(2)


def _race(name):
    c = app.test_client()
    _barrier.wait()
    _results.append(c.post(
        '/register', json={'username': name, 'password': PW}).status_code)


limiter._requests.clear()
_threads = [threading.Thread(target=_race, args=(n,))
            for n in ('corrida9', 'CORRIDA9')]
for _t in _threads:
    _t.start()
for _t in _threads:
    _t.join()
check(sorted(_results) == [200, 409],
      f'corrida de gemeas 1x200+1x409 (veio {sorted(_results)})')

# --- 4. Latencia por contagem: 2.000 contas, candidatos ~0 ---------
with get_db() as conn:
    conn.executemany(
        "INSERT INTO users (username, display_name, password, coins, "
        "rating, username_skeleton, display_skeleton, username_fold) "
        "VALUES (?, ?, ?, 100, 400, ?, ?, ?)",
        [(f'jogador{i:06d}', f'Jogador {i:06d}', PW_HASH,
          f'jogador{i:06d}', f'jogador {i:06d}', f'jogador{i:06d}')
         for i in range(2000)])
_total = val(one("SELECT COUNT(*) AS n FROM users"), 'n')
_cand = sql("SELECT username, display_name FROM users "
            "WHERE username_skeleton = ? OR display_skeleton = ? "
            "OR username_skeleton IS NULL OR display_skeleton IS NULL",
            ('livre9xyz', 'livre9xyz'))
check(len(_cand) == 0 and _total >= 2000,
      f'cadastro livre le 0 candidatos de {_total} contas '
      f'(antes lia {_total} linhas x2)')
_cand = sql("SELECT username FROM users WHERE username_fold = ? "
            "OR username_fold IS NULL", ('ninguem9xyz',))
check(len(_cand) == 0,
      f'canonical miss le 0 candidatos de {_total} contas')
_stats['queries'] = []
register('livre9xyz', expect=200)
if not USING_POSTGRES:
    _velha = [q for q in _stats['queries']
              if q.strip() == 'SELECT username, display_name FROM users']
    _nova = [q for q in _stats['queries'] if 'username_skeleton = ' in q]
    check(not _velha and len(_nova) == 2,
          f'trace cadastro: 0 varredura velha, 2 sondas indexadas '
          f'(pre-scrypt + BEGIN IMMEDIATE) (veio {len(_nova)})')
else:
    check(True, 'trace so no SQLite; PG prova pela execucao real')

# --- 5. P0/P1 clubes + P2 selos + P3 LIKE --------------------------
lider, _r = register('lider9', expect=200)
membro, _r = register('membro9', expect=200)
fora, _r = register('fora9', expect=200)
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000, google_sub = 'g-lider9' "
                 "WHERE CAST(username AS TEXT) = 'lider9'")
    conn.execute("UPDATE users SET google_sub = 'g-membro9' "
                 "WHERE CAST(username AS TEXT) = 'membro9'")
limiter._requests.clear()
r = lider.post('/clubs/create', json={
    'name': 'Clube Ciclo Nove', 'description': 'descricao visivel',
    'badge_id': 2, 'privacy': 'private_password',
    'password': 'SenhaClube9'})
check(r.status_code == 200, f'criar clube privado 200 ({r.status_code})')
club_id = r.get_json()['club_id']
limiter._requests.clear()
r = membro.post('/clubs/join',
                json={'club_id': club_id, 'password': 'SenhaClube9'})
check(r.status_code == 200, f'membro entra 200 ({r.status_code})')
for _c, _quem, _membro, _desc in (
        (lider, 'lider', True, 'descricao visivel'),
        (membro, 'membro', True, 'descricao visivel'),
        (fora, 'nao-membro', False, '')):
    limiter._requests.clear()
    _clubs = _c.get('/clubs/list').get_json()['clubs']
    _mine = [c for c in _clubs if c['id'] == club_id]
    check(len(_mine) == 1 and _mine[0]['is_member'] is _membro
          and _mine[0]['description'] == _desc,
          f'P1: /clubs/list {_quem} is_member={_membro} '
          f'descricao={_desc!r} (veio {_mine})')
limiter._requests.clear()
r = lider.post(f'/clubs/{club_id}/challenge',
               json={'time_control': '180,2', 'mode': 'blitz'})
check(r.status_code == 200, f'desafio de clube 200 ({r.status_code})')
_ch_id = r.get_json()['challenge']['id']
limiter._requests.clear()
r = membro.post(f'/clubs/{club_id}/accept_challenge',
                json={'challenge_id': _ch_id})
check(r.status_code == 200 and bool(r.get_json().get('game_id')),
      f'P0: aceitar desafio ranqueado 200+partida ({r.status_code})')
_game = one("SELECT rated FROM games WHERE CAST(id AS TEXT) = ?",
            (r.get_json().get('game_id'),))
check(_game is not None and val(_game, 'rated') == 1,
      'P0: partida do aceite nasce ranqueada (teto do par contou)')

# P2: selo earned_at NULL primeiro (ordem do SQLite nos dois)
with get_db() as conn:
    conn.execute("INSERT INTO achievements (username, seal, earned_at) "
                 "VALUES ('lider9', 'selo_velho9', '2020-01-01 00:00:00')")
    conn.execute("INSERT INTO achievements (username, seal, earned_at) "
                 "VALUES ('lider9', 'selo_nulo9', NULL)")
limiter._requests.clear()
_seals = lider.get('/achievements').get_json()['seals']
check(_seals[:2] == ['selo_nulo9', 'selo_velho9'],
      f'P2: selos NULL primeiro nos dois bancos (veio {_seals[:2]})')

# P3: 'CHECKMATE' conta mate; tema 'KIDS:3' nao consome teto
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, winner, termination_reason) VALUES ('ciclo9mate', "
        "'lider9', 'membro9', 'lider9', "
        "'finished', 'white', 'CHECKMATE')")
    conn.execute(
        "INSERT INTO study_solved (username, puzzle_id, theme, "
        "solved_at) VALUES ('lider9', 'kids:1', 'KIDS:3', "
        "datetime('now'))")
_mates = one(
    "SELECT SUM(CASE WHEN LOWER(CAST(termination_reason AS TEXT)) "
    "LIKE '%mate%' THEN 1 ELSE 0 END) AS n FROM games "
    "WHERE CAST(id AS TEXT) = 'ciclo9mate'")
check(val(_mates, 'n') == 1, "P3: LOWER LIKE conta 'CHECKMATE' nos dois")
_teto = one(
    "SELECT COUNT(*) AS n FROM study_solved "
    "WHERE CAST(username AS TEXT) = 'lider9' "
    "AND LOWER(CAST(theme AS TEXT)) NOT LIKE 'kids:%'")
check(val(_teto, 'n') == 0, "P3: tema 'KIDS:3' fora do teto nos dois")

print(f'\n{_checks[0]} checks, {len(errors)} falhas'
      f' ({"Postgres" if USING_POSTGRES else "SQLite"})')
sys.exit(1 if errors else 0)
