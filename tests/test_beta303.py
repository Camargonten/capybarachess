"""Beta 303: latencia dos diplomas — contagens fundidas em UNION ALL.

Antes (Beta 302): diploma_metrics fazia 10 consultas — as 6 do fim
(amizades, clube, mensagens de clube, analises, selos, diarias)
eram 1 SELECT COUNT por tabela. Agora sao 1 UNION ALL com rotulo
por ramo (sem subconsulta escalar: nenhum ramo le users, entao a
gemea legada que a Beta 302 evitou nao quebra). Total: 10 -> 5
consultas por chamada, metricas identicas — inclusive pendente
fora da contagem de amizades, claimed texto podre fora das
diarias e analise de jogo alheio fora das analises. rating e
classic_rating seguem separados de proposito (Beta 302).
"""
import os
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
PW = 'Capy!303xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-302)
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


ana = client('ana303')

# --- semente das 6 contagens fundidas (+ jogo p/ analise) ---
with get_db() as conn:
    conn.execute("DELETE FROM friend_requests WHERE CAST(sender AS TEXT) = 'ana303' "
                 "OR CAST(recipient AS TEXT) = 'ana303'")
    conn.execute("DELETE FROM club_members WHERE CAST(username AS TEXT) = 'ana303'")
    conn.execute("DELETE FROM club_messages WHERE CAST(sender AS TEXT) = 'ana303'")
    conn.execute("DELETE FROM achievements WHERE CAST(username AS TEXT) = 'ana303'")
    conn.execute("DELETE FROM daily_missions WHERE CAST(username AS TEXT) = 'ana303'")
    conn.execute("DELETE FROM games WHERE CAST(id AS TEXT) IN ('b303g1', 'b303g2')")
    conn.execute("DELETE FROM game_analysis WHERE CAST(game_id AS TEXT) IN ('b303g1', 'b303g2')")
    conn.executemany(
        "INSERT INTO friend_requests (sender, recipient, status) VALUES (?, ?, ?)",
        [('ana303', 'bob303', 'accepted'),
         ('carol303', 'ana303', 'accepted'),
         ('ana303', 'dave303', 'pending')])  # pendente: fora
    conn.execute(
        "INSERT INTO club_members (club_id, username, role) VALUES (1, 'ana303', 'member')")
    conn.executemany(
        "INSERT INTO club_messages (club_id, sender, content) VALUES (1, 'ana303', ?)",
        [('oi',), ('ola',), ('bom dia',)])
    conn.executemany(
        "INSERT INTO games (id, creator_user, white_user, black_user, winner, "
        "termination_reason) VALUES (?, ?, ?, ?, ?, ?)",
        [('b303g1', 'ana303', 'ana303', 'bob303', 'white', 'checkmate'),
         ('b303g2', 'bob303', 'bob303', 'carol303', 'white', 'checkmate')])
    conn.executemany(
        "INSERT INTO game_analysis (game_id, history_len, payload) VALUES (?, 10, '{}')",
        [('b303g1',), ('b303g2',)])  # so a propria conta
    conn.executemany(
        "INSERT INTO achievements (username, seal) VALUES ('ana303', ?)",
        [('selo_a',), ('selo_b',)])
    conn.executemany(
        "INSERT INTO daily_missions (username, day, mission_key, claimed) "
        "VALUES ('ana303', '2026-12-14', ?, ?)",
        [('m1', 1), ('m2', 0), ('m3', 'x')])  # texto podre: CAST=0, fora


def metrics_of():
    with get_db() as conn:
        return diploma_metrics(conn, 'ana303')


m, sql_n, queries = counted(metrics_of)
check(m['friends'] == 2, f"friends aceitos (2 de 3, pendente fora) = 2 ({m['friends']})")
check(m['club'] == 1, f"club = 1 ({m['club']})")
check(m['club_messages'] == 3, f"club_messages = 3 ({m['club_messages']})")
check(m['analyses'] == 1, f"analyses so da propria partida = 1 ({m['analyses']})")
check(m['seals'] == 2, f"seals distintos = 2 ({m['seals']})")
check(m['daily_claimed'] == 1,
      f"daily_claimed (texto podre fora) = 1 ({m['daily_claimed']})")
# Ciclo 4: 3 exato (subqueries escalares ABC/Kids/rating).
check(sql_n == 3, f'diploma_metrics = 3 SQL (Ciclo 4) ({sql_n})')
union_reads = [q for q in queries if 'UNION ALL' in q]
check(len(union_reads) == 1,
      f'contagens fundidas em 1 UNION ALL (era 6) ({len(union_reads)})')
check(m['games'] == 1 and m['wins'] == 1 and m['checkmates'] == 1,
      f"games/wins/mates seguem do agregado da 302 ({m['games']}/{m['wins']}/{m['checkmates']})")

# --- usuario sem nada: tudo zero, sem erro, mesmo numero de SQL ---
def empty_metrics():
    with get_db() as conn:
        return diploma_metrics(conn, 'ninguem303')


m0, sql0, _q0 = counted(empty_metrics)
check(all(m0.get(k) == 0 for k in
          ('friends', 'club', 'club_messages', 'analyses', 'seals',
           'daily_claimed', 'games', 'wins', 'checkmates')),
      f"sem dados = zeros ({ {k: m0.get(k) for k in ('friends', 'seals', 'daily_claimed')} })")
check(sql0 == 3, f'sem dados tambem 3 SQL ({sql0})')

# --- endpoint: /achievements segue respondendo com os diplomas ---
r = ana.get('/achievements')
check(r.status_code == 200, f'/achievements 200 ({r.status_code})')
j = r.get_json() or {}
diplomas = {d['key']: d for d in (j.get('diplomas') or [])}
check(diplomas.get('friends_5', {}).get('progress') == 2,
      f"diploma friends_5 progresso 2 ({diplomas.get('friends_5', {}).get('progress')})")
check(diplomas.get('club_member', {}).get('completed') == 1,
      'diploma club_member concluido')
check(diplomas.get('club_voice', {}).get('progress') == 3,
      f"diploma club_voice progresso 3 ({diplomas.get('club_voice', {}).get('progress')})")
check(diplomas.get('daily_20', {}).get('progress') == 1,
      f"diploma daily_20 progresso 1 ({diplomas.get('daily_20', {}).get('progress')})")
check(diplomas.get('seals_6', {}).get('progress') == 2,
      f"diploma seals_6 progresso 2 ({diplomas.get('seals_6', {}).get('progress')})")
check(diplomas.get('analyst_10', {}).get('progress') == 1,
      f"diploma analyst_10 progresso 1 ({diplomas.get('analyst_10', {}).get('progress')})")

print('ERROS:', len(errors))
sys.exit(1 if errors else 0)
