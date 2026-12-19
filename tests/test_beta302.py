"""Beta 302: latencia dos diplomas — diploma_metrics fundido.

Antes (Beta 301): 15 consultas por chamada — study_solved lido 4x
(COUNT DISTINCT abc, COUNT DISTINCT kids, estrelas kids e GROUP BY
de temas) e games 3x (jogos, vitorias, mates). A funcao roda em
GET /achievements, no claim de diploma e ao salvar a vitrine.
Agora: 1 leitura de study_solved (DISTINCT por puzzle via conjunto
em Python; puzzle NULL fora, como no COUNT antigo) e 1 agregado de
games com SUM(CASE). Total: 15 -> 10 consultas, metricas identicas
— inclusive duplicata de linha (conta 1x no DISTINCT, mas soma
estrela 2x como antes), winner corrompido fora das contagens e
estrela kids invalida/clampada como antes.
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
from core.diplomas import diploma_metrics  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!302xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:  # rerun no mesmo banco local
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo das Betas 297-301)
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


ana = client('ana302')

# --- semente com duplicatas, NULL e valores corrompidos ---
with get_db() as conn:
    conn.execute("DELETE FROM study_solved WHERE CAST(username AS TEXT) = 'ana302'")
    conn.execute("DELETE FROM games WHERE CAST(creator_user AS TEXT) = 'ana302'")
    conn.executemany(
        "INSERT INTO study_solved (username, puzzle_id, theme) VALUES (?, ?, ?)",
        [('ana302', 'abc:1', 'attack'),
         ('ana302', sqlite3.Binary(b'abc:1'), 'attack'),  # gemea BLOB: DISTINCT conta 1x
         ('ana302', 'abc:2', 'defense'),
         ('ana302', 'kids:1', 'kids:2'),
         ('ana302', 'kids:2', 'kids:5'),     # estrela clampada em 3
         ('ana302', 'kids:3', 'kids:x'),     # estrela invalida: 0
         ('ana302', sqlite3.Binary(b'kids:1'), 'kids:2'),  # gemea: estrela soma 2x
         ('ana302', 'p1', 'mate1'),
         ('ana302', 'p2', 'gambit_italian'),
         ('ana302', 'p3', 'gambit_italian')])  # puzzle_id e NOT NULL no schema
    conn.executemany(
        "INSERT INTO games (id, creator_user, white_user, black_user, winner, "
        "termination_reason) VALUES (?, ?, ?, ?, ?, ?)",
        [('b302g1', 'ana302', 'ana302', 'bob302', 'white', 'checkmate'),
         ('b302g2', 'ana302', 'bob302', 'ana302', 'black', 'resigned'),
         ('b302g3', 'ana302', 'ana302', 'bob302', 'draw', 'draw_agreed'),
         ('b302g4', 'ana302', 'ana302', 'bob302', 'xyz', 'checkmate')])  # corrompido


def metrics_of():
    with get_db() as conn:
        return diploma_metrics(conn, 'ana302')


m, sql_n, queries = counted(metrics_of)
check(m['abc'] == 2, f"abc distinct = 2 ({m['abc']})")
check(m['kids'] == 3, f"kids distinct = 3 ({m['kids']})")
check(m['kids_stars'] == 7,
      f"kids_stars por linha com clamp/invalida = 7 ({m['kids_stars']})")
check(m['study'] == 3, f"study (attack/defense/mate1) = 3 ({m['study']})")
check(m['study_mate'] == 1, f"study_mate = 1 ({m['study_mate']})")
check(m['gambit'] == 2, f"gambit distinct = 2 ({m['gambit']})")
check(m['games'] == 3, f"games sem o corrompido = 3 ({m['games']})")
check(m['wins'] == 2, f"wins = 2 ({m['wins']})")
check(m['checkmates'] == 1, f"checkmates = 1 ({m['checkmates']})")
# Ciclo 4: 3 exato — ABC/Kids viraram subqueries escalares
# COUNT(DISTINCT) na leitura agrupada; rating/classic no agregado.
check(sql_n == 3, f'diploma_metrics = 3 SQL (Ciclo 4: subqueries escalares) ({sql_n})')
study_reads = [q for q in queries if 'FROM study_solved' in q]
check(len(study_reads) == 1,
      f'study_solved lido 1x (Ciclo 4, era 2x) ({len(study_reads)})')
# Ciclo 15: o agregado SUM(CASE) virou 3 contagens com teto na
# meta (LIMIT 200/50/25) na MESMA consulta — payload identico
# (provado em test_ciclo15_back), historia nao e mais varrida.
game_reads = [q for q in queries if 'capped_games' in q]
check(len(game_reads) == 1
      and all(f'LIMIT {n}' in game_reads[0] for n in (200, 50, 25)),
      'games lido 1x com teto na meta (Ciclo 15, era SUM(CASE)')

# --- endpoint: /achievements segue respondendo com os diplomas ---
r = ana.get('/achievements')
check(r.status_code == 200, f'/achievements 200 ({r.status_code})')
j = r.get_json() or {}
diplomas = {d['key']: d for d in (j.get('diplomas') or [])}
check(diplomas.get('abc_start', {}).get('progress') == 1
      and diplomas['abc_start']['completed'] == 1,
      'diploma abc_start concluido')
check(diplomas.get('kids_stars', {}).get('progress') == 7,
      f"diploma kids_stars progresso 7 "
      f"({diplomas.get('kids_stars', {}).get('progress')})")
check(diplomas.get('games_50', {}).get('progress') == 3,
      f"diploma games_50 progresso 3 "
      f"({diplomas.get('games_50', {}).get('progress')})")

print('ERROS:', len(errors))
sys.exit(1 if errors else 0)
