"""Beta 300: latencia da semeadura — bots/missoes/perfis de conta nova
em lote VALUES (era executemany linha a linha).

Medido na Beta 299 (contagem de SQL por requisicao, mesmo metodo das
Betas 297-299): 1a carga do ranking Bermuda de conta nova = 2.249 SQL
(2.237 INSERTs em classic_bots); 1a carga de /missions = 142 SQL
(101 INSERTs em missions). No PostgreSQL cada INSERT e um round-trip
Render<->Neon. Agora: ranking novo em lotes de 80 (teto folgado aqui),
missoes em 1 consulta — mesmo padrao WITH...VALUES...WHERE NOT EXISTS
da Beta 290 em game.py, com a mesma guarda via CAST das Betas 117/119/124
(gemea BLOB nao duplica; copia do blitz preserva rating evoluido).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402
from blueprints.user import (  # noqa: E402
    CLASSIC_BASE_BOT_COUNT, CLASSIC_BONUS_BOTS, CLASSIC_MODES,
    _insert_missions_missing, classic_bot_rating, ensure_classic_profile)
from core.constants import MISSION_DEFINITIONS  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!300xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPECTED_BOTS = CLASSIC_BASE_BOT_COUNT + len(CLASSIC_BONUS_BOTS)


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:  # rerun no mesmo banco local
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo da medicao das Betas 297/298/299)
_stats = {'sql': 0, 'queries': []}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
    conn = _orig_get_conn()
    try:
        conn.set_trace_callback(
            lambda s: (_stats.__setitem__('sql', _stats['sql'] + 1),
                       _stats['queries'].append(s)))
    except Exception:
        pass
    return conn


dbmod.get_db_connection = _counting_conn


def counted(fn):
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def bot_rows(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT CAST(mode AS TEXT) AS mode, CAST(bot_number AS INTEGER) AS n, "
            "CAST(rating AS INTEGER) AS rating FROM classic_bots "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()


def mission_count(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) AS n FROM missions WHERE CAST(username AS TEXT) = ? "
            "AND CAST(mission_id AS TEXT) IN ({})".format(
                ','.join("'%s'" % m.id for m in MISSION_DEFINITIONS)),
            (username,)).fetchone()['n']


# --- 1. conta nova: ranking Bermuda semeia em lote (299: 2.249 SQL) ---
eve = client('eve300')
r, sql_n, queries = counted(
    lambda: eve.get('/classic/ranking?username=eve300&language=pt&mode=blitz'))
check(r.status_code == 200, 'ranking Bermuda abre p/ conta nova')
check(sql_n <= 80, f'semeadura em lote: {sql_n} SQL (299: 2249)')
bot_inserts = [q for q in queries if 'INSERT INTO CLASSIC_BOTS' in q.upper()]
check(0 < len(bot_inserts) <= 40,
      f'INSERTs de bots em lote: {len(bot_inserts)} (299: 2237)')
mission_inserts = [q for q in queries if 'INSERT INTO MISSIONS' in q.upper()]
check(len(mission_inserts) == 1,
      f'missoes semeadas em 1 consulta ({len(mission_inserts)})')

rows = bot_rows('eve300')
check(len(rows) == EXPECTED_BOTS * len(CLASSIC_MODES),
      f'bots semeados completos: {len(rows)} linhas '
      f'({EXPECTED_BOTS}/modo x {len(CLASSIC_MODES)} modos)')
per_mode = {}
for row in rows:
    per_mode.setdefault(row['mode'], set()).add(row['n'])
check(all(per_mode.get(mode) == set(range(1, EXPECTED_BOTS + 1))
          for mode in CLASSIC_MODES),
      'numeros 1..711 presentes em cada modo, sem duplicar')
check(mission_count('eve300') == len(MISSION_DEFINITIONS),
      'missoes completas na semeadura')
with get_db() as conn:
    profiles = conn.execute(
        "SELECT COUNT(*) AS n FROM classic_profiles WHERE CAST(username AS TEXT) = 'eve300' "
        "AND CAST(rating AS INTEGER) = 400").fetchone()['n']
check(profiles == len(CLASSIC_MODES), 'perfis dos 3 modos criados com rating 400')

# quente: nenhuma escrita de semeadura
r, sql_n, queries = counted(
    lambda: eve.get('/classic/ranking?username=eve300&language=pt&mode=blitz'))
seed_writes = [q for q in queries if 'INSERT INTO CLASSIC_BOTS' in q.upper()
               or 'INSERT INTO MISSIONS' in q.upper()
               or 'INSERT INTO CLASSIC_PROFILES' in q.upper()]
check(r.status_code == 200 and sql_n <= 15 and not seed_writes,
      f'ranking quente sem semeadura: {sql_n} SQL, 0 INSERT de semente')

# --- 2. conta nova: /missions semeia em 1 consulta (299: 142 SQL) ---
bia = client('bia300')
r, sql_n, queries = counted(lambda: bia.get('/missions'))
j = r.get_json() or {}
check(r.status_code == 200, 'missoes abrem p/ conta nova')
check(sql_n <= 70, f'/missions 1a carga: {sql_n} SQL (299: 142)')
check(len([q for q in queries if 'INSERT INTO MISSIONS' in q.upper()]) == 1,
      'insert de missoes em 1 consulta no /missions')
check(len(j.get('missions') or []) == len(MISSION_DEFINITIONS),
      'payload de missoes completo')

# --- 3. reparo: copia do blitz preserva rating; semente so o faltante ---
cy = client('cy300')
cy.get('/classic/ranking?username=cy300&language=pt&mode=blitz')
with get_db() as conn:
    conn.execute("UPDATE classic_bots SET rating = 1234 WHERE CAST(username AS TEXT) = 'cy300' "
                 "AND CAST(mode AS TEXT) = 'blitz' AND CAST(bot_number AS INTEGER) = 5")
    conn.execute("DELETE FROM classic_bots WHERE CAST(username AS TEXT) = 'cy300' "
                 "AND CAST(mode AS TEXT) = 'rapid' AND CAST(bot_number AS INTEGER) = 5")
    conn.execute("DELETE FROM classic_bots WHERE CAST(username AS TEXT) = 'cy300' "
                 "AND CAST(bot_number AS INTEGER) = 6")
ensure_classic_profile('cy300')
ratings = {(row['mode'], row['n']): row['rating'] for row in bot_rows('cy300')}
check(ratings.get(('blitz', 5)) == 1234 and ratings.get(('rapid', 5)) == 1234,
      'bot 5: rating evoluido do blitz copiado p/ rapid (nao resetado)')
check(ratings.get(('blitz', 6)) == classic_bot_rating(6)
      and ratings.get(('rapid', 6)) == classic_bot_rating(6),
      'bot 6 apagado nos modos: semente recria com rating da formula')
rows = bot_rows('cy300')
check(len(rows) == EXPECTED_BOTS * len(CLASSIC_MODES),
      'reparo nao duplicou nem perdeu bots')
ensure_classic_profile('cy300')
check(len(bot_rows('cy300')) == EXPECTED_BOTS * len(CLASSIC_MODES),
      'ensure repetido e idempotente')

# --- 4. gemea BLOB de missao nao ganha gemea em texto (Beta 119) ---
dio = client('dio300')
with get_db() as conn:
    conn.execute("INSERT INTO missions (username, mission_id) VALUES (?, ?)",
                 (sqlite3.Binary(b'dio300'), sqlite3.Binary(b'1')))
    _insert_missions_missing(conn, 'dio300')
with get_db() as conn:
    twin = conn.execute(
        "SELECT COUNT(*) AS n FROM missions WHERE CAST(username AS TEXT) = 'dio300' "
        "AND CAST(mission_id AS TEXT) = '1'").fetchone()['n']
check(twin == 1, f'missao gemea BLOB sem duplicar em texto ({twin} linha)')
check(mission_count('dio300') == len(MISSION_DEFINITIONS),
      'demais missoes semeadas ao redor da gemea')
with get_db() as conn:
    _insert_missions_missing(conn, 'dio300')
check(mission_count('dio300') == len(MISSION_DEFINITIONS),
      'helper repetido nao duplica missoes')

# --- 5. traducao PostgreSQL do padrao VALUES (sem servidor PG aqui) ---
from core.db_postgres import translate_sql  # noqa: E402
_values_sql = ', '.join('(?, ?)' for _ in MISSION_DEFINITIONS[:3])
_sample = (f"WITH v(username, mission_id) AS (VALUES {_values_sql}) "
           "INSERT INTO missions (username, mission_id) "
           "SELECT v.username, v.mission_id FROM v WHERE NOT EXISTS "
           "(SELECT 1 FROM missions WHERE CAST(missions.username AS TEXT) = CAST(v.username AS TEXT) "
           "AND CAST(missions.mission_id AS TEXT) = CAST(v.mission_id AS TEXT))")
_translated = translate_sql(_sample).sql
check(_translated.count('%s') == 6 and '?' not in _translated
      and _translated.startswith('WITH v(username, mission_id)'),
      'translate_sql: ? vira %s e o WITH...VALUES fica intacto p/ PG')

user_src = read('blueprints', 'user.py')
check('def _insert_classic_bots_missing' in user_src
      and '_insert_classic_bots_missing(cursor, copy_rows)' in user_src
      and '_insert_classic_bots_missing(cursor, seed_rows)' in user_src,
      'copia e semente separadas (ordem da Beta 124 preservada)')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
