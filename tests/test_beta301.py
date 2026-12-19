"""Beta 301: latencia do /missions — leitura em lote das missoes
rating_peak (era 1 SELECT por missao, 16 no total, logo apos a
semeadura em lote da Beta 300).

Medido na Beta 300 (mesma contagem de SQL por requisicao das Betas
297-300): 1a carga de conta nova = 42 SQL (16 SELECTs do laco
rating_peak + 16 UPDATEs guardados); conta com rating 2100 antes da
1a carga = 58 SQL (as mesmas 32 + 16 INSERTs de premio); carga
quente = 6 SQL. Agora: 1 SELECT unico com IN sobre os ids
rating_peak, relido sob a trava user:{username} (Beta 115); o
UPDATE guardado por linha (Beta 65/89, COALESCE+CAST) e o premio
somente com rowcount == 1 seguem byte a byte iguais.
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
from core.constants import MISSION_DEFINITIONS  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!301xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PEAK_IDS = [m.id for m in MISSION_DEFINITIONS if m.event_key == 'rating_peak']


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


# contagem de SQL (mesmo metodo da medicao das Betas 297-300)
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


def per_row_selects(queries):
    return [q for q in queries
            if q.startswith('SELECT progress, completed FROM missions')]


def batched_selects(queries):
    return [q for q in queries
            if 'FROM missions' in q and ' IN (' in q
            and q.startswith('SELECT mission_id')]


def mission_updates(queries):
    return [q for q in queries if q.startswith('UPDATE missions')]


def award_inserts(queries):
    return [q for q in queries if 'INSERT INTO MISSION_AWARDS' in q.upper()]


def awards_of(username, mission_id=None):
    with get_db() as conn:
        if mission_id is None:
            return conn.execute(
                "SELECT COUNT(*) AS n FROM mission_awards "
                "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()['n']
        return conn.execute(
            "SELECT COUNT(*) AS n FROM mission_awards "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)",
            (username, mission_id)).fetchone()['n']


def missions_by_id(payload):
    return {m['id']: m for m in (payload.get('missions') or [])}


check(len(PEAK_IDS) == 16, f'16 missoes rating_peak ({len(PEAK_IDS)})')

# --- 1. conta nova (rating 400): 1 SELECT em lote, UPDATEs iguais ---
ana = client('ana301')
r, sql_n, queries = counted(lambda: ana.get('/missions'))
j = r.get_json() or {}
by_id = missions_by_id(j)
check(r.status_code == 200, 'missoes abrem p/ conta nova')
# Ciclo 7: claim_all_summary soma diplomas (+2 SQL medidos).
check(sql_n <= 31, f'/missions 1a carga: {sql_n} SQL (Beta 300: 42; ciclo 7: resumo +2)')
check(len(per_row_selects(queries)) == 0,
      f'SELECT por missao rating_peak: {len(per_row_selects(queries))} (300: 16)')
check(len(batched_selects(queries)) == 1,
      f'SELECT em lote das rating_peak: {len(batched_selects(queries))}')
check(len(mission_updates(queries)) == 16,
      f'UPDATEs guardados das 16 rating_peak: {len(mission_updates(queries))}')
check(by_id.get(81, {}).get('progress') == 400
      and by_id.get(81, {}).get('completed') == 0,
      'missao 81: progresso 400 (rating), nao concluida')
check(all(by_id[m]['progress'] == 400 and by_id[m]['completed'] == 0
          for m in PEAK_IDS),
      'todas as rating_peak com progresso 400 apos a 1a carga')

# quente: sem escrita nenhuma (peek sincronizado)
r, sql_n, queries = counted(lambda: ana.get('/missions'))
check(r.status_code == 200 and sql_n <= 10  # Ciclo 7: resumo +2 SQL
      and not mission_updates(queries) and not award_inserts(queries),
      f'carga quente sem escrita: {sql_n} SQL (Beta 300: 6; ciclo 7: resumo +2)')

# --- 2. falta outra missao, rating_peak ja sincronizado: so reler ---
with get_db() as conn:
    conn.execute("DELETE FROM missions WHERE CAST(username AS TEXT) = 'ana301' "
                 "AND CAST(mission_id AS TEXT) = '1'")
r, sql_n, queries = counted(lambda: ana.get('/missions'))
by_id = missions_by_id(r.get_json() or {})
check(r.status_code == 200 and 1 in by_id, 'missao faltante ressemeada')
check(len(per_row_selects(queries)) == 0
      and len(batched_selects(queries)) == 1
      and not mission_updates(queries),
      f'peak sincronizado nao relê linha a linha: '
      f'{len(per_row_selects(queries))} SELECTs, '
      f'{len(mission_updates(queries))} UPDATEs')

# --- 3. rating alto antes da 1a carga: completa tudo, 1 premio cada ---
bia = client('bia301')
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 2100 "
                 "WHERE CAST(username AS TEXT) = 'bia301'")
r, sql_n, queries = counted(lambda: bia.get('/missions'))
by_id = missions_by_id(r.get_json() or {})
check(r.status_code == 200, 'missoes abrem com rating alto')
check(sql_n <= 47, f'/missions rating 2100: {sql_n} SQL (Beta 300: 58; ciclo 7: resumo +2)')
check(len(per_row_selects(queries)) == 0 and len(batched_selects(queries)) == 1,
      'rating alto: leitura em lote unica')
check(all(by_id[m]['completed'] == 1 and by_id[m]['progress'] == by_id[m]['target']
          for m in PEAK_IDS),
      '16 rating_peak concluidas no teto com rating 2100')
check(awards_of('bia301') == 16,
      f'1 premio por missao rating_peak ({awards_of("bia301")})')
r, sql_n, queries = counted(lambda: bia.get('/missions'))
check(awards_of('bia301') == 16 and not mission_updates(queries),
      '2a carga nao duplica premio nem escreve')

# rating cai depois: recorde nao regride
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 400 "
                 "WHERE CAST(username AS TEXT) = 'bia301'")
r = bia.get('/missions')
by_id = missions_by_id(r.get_json() or {})
check(all(by_id[m]['completed'] == 1 and by_id[m]['progress'] == by_id[m]['target']
          for m in PEAK_IDS),
      'rating cai p/ 400: recorde e conclusao preservados')

# --- 4. progress/completed NULL (Beta 89) cura em lote tambem ---
cy = client('cy301')
cy.get('/missions')
with get_db() as conn:
    conn.execute("UPDATE users SET rating = 600 "
                 "WHERE CAST(username AS TEXT) = 'cy301'")
    conn.execute("UPDATE missions SET progress = NULL, completed = NULL "
                 "WHERE CAST(username AS TEXT) = 'cy301' "
                 "AND CAST(mission_id AS TEXT) = '81'")
r, sql_n, queries = counted(lambda: cy.get('/missions'))
by_id = missions_by_id(r.get_json() or {})
check(by_id.get(81, {}).get('progress') == 500
      and by_id.get(81, {}).get('completed') == 1,
      'missao 81 NULL curada e concluida (rating 600)')
check(awards_of('cy301', 81) == 1, 'premio da 81 NULL uma unica vez')

# --- 5. gemea BLOB unica de rating_peak: nao duplica, sincroniza ---
dio = client('dio301')
with get_db() as conn:
    conn.execute("INSERT INTO missions (username, mission_id, progress, completed) "
                 "VALUES (?, ?, NULL, NULL)",
                 (sqlite3.Binary(b'dio301'), sqlite3.Binary(b'81')))
r = dio.get('/missions')
by_id = missions_by_id(r.get_json() or {})
with get_db() as conn:
    twin_n = conn.execute(
        "SELECT COUNT(*) AS n FROM missions WHERE CAST(username AS TEXT) = 'dio301' "
        "AND CAST(mission_id AS TEXT) = '81'").fetchone()['n']
check(twin_n == 1, f'gemea BLOB da 81 sem duplicar ({twin_n} linha)')
check(by_id.get(81, {}).get('progress') == 400,
      'gemea BLOB sincronizada pelo rating (400)')

# --- 6. gemeas duplicadas legado: UPDATE pega as duas, sem premio ---
eli = client('eli301')
with get_db() as conn:
    conn.execute("INSERT INTO missions (username, mission_id, progress, completed) "
                 "VALUES ('eli301', 81, 0, 0)")
    conn.execute("INSERT INTO missions (username, mission_id, progress, completed) "
                 "VALUES (?, ?, 0, 0)",
                 (sqlite3.Binary(b'eli301'), sqlite3.Binary(b'81')))
    conn.execute("UPDATE users SET rating = 600 "
                 "WHERE CAST(username AS TEXT) = 'eli301'")
r = eli.get('/missions')
by_id = missions_by_id(r.get_json() or {})
with get_db() as conn:
    both = conn.execute(
        "SELECT COUNT(*) AS n FROM missions WHERE CAST(username AS TEXT) = 'eli301' "
        "AND CAST(mission_id AS TEXT) = '81' "
        "AND CAST(progress AS INTEGER) = 500 AND CAST(completed AS INTEGER) = 1"
    ).fetchone()['n']
check(both == 2, f'UPDATE guardado alcanca as duas gemeas ({both} linhas)')
check(awards_of('eli301', 81) == 0,
      'sem premio com gemeas (rowcount 2, semantica Beta 65)')
check(by_id.get(81, {}).get('completed') == 1,
      'payload da 81 concluida mesmo com gemeas')

# --- 7. traducao PostgreSQL do SELECT em lote (sem servidor PG aqui) ---
from core.db_postgres import translate_sql  # noqa: E402
_in_sql = ', '.join('CAST(? AS TEXT)' for _ in PEAK_IDS)
_sample = ("SELECT mission_id, progress, completed FROM missions "
           f"WHERE CAST(username AS TEXT) = ? AND CAST(mission_id AS TEXT) IN ({_in_sql})")
_translated = translate_sql(_sample).sql
check(_translated.count('%s') == 1 + len(PEAK_IDS) and '?' not in _translated
      and ' IN (' in _translated,
      'translate_sql: IN de CAST vira %s no PG sem quebrar a consulta')

user_src = read('blueprints', 'user.py')
check("SELECT progress, completed FROM missions WHERE CAST(username AS TEXT) = ? "
      "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)" not in user_src,
      'SELECT por linha do rating_peak removido do codigo')
check('Beta 301' in user_src and 'IN ({_in_sql})' in user_src,
      'leitura em lote do rating_peak presente (Beta 301)')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
