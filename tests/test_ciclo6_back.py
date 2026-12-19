"""Ciclo 6 back: Bermuda agrupamento magro unico, busca de ranking
materializada, adesivo na guerra de clubes, leave pareado 409
tratavel, contrato Google fresco p/ recuperacao, moeda do presente
no sino.

DATABASE_PATH=/tmp/ciclo6back.db python3 tests/test_ciclo6_back.py
(banco descartavel; compra real desligada, sem producao/segredos)
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo6back.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
import core.db as dbmod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.sanitize import as_text as _as_text, safe_int as _safe_int  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo6'

_stats = {'sql': 0, 'queries': []}
_orig_conn = dbmod.get_db_connection


def _counting_conn():
    conn = _orig_conn()
    try:
        conn.set_trace_callback(
            lambda s: (_stats.__setitem__('sql', _stats['sql'] + 1),
                       _stats['queries'].append(s)))
    except Exception:
        pass
    return conn


dbmod.get_db_connection = _counting_conn


def counted(fn):
    limiter._requests.clear()
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, coins=100000, penta=100):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    sql("UPDATE users SET avatar_hash = '0', coins = ?, pentacoins = ? "
        "WHERE username = ?", (coins, penta, name))
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


sql("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")

# --- 1. Bermuda: equivalencia com fixture suja + SQL=4 + indice ---
me = register('berm6')
me.get('/classic/ranking?mode=blitz')  # assenta ensure/sim
sql("UPDATE classic_profiles SET rating = 1500 "
    "WHERE username = 'berm6' AND mode = 'blitz'")
# Contas limpas com empate/sem perfil + sujeira classica.
for name, rating in (('topo6', 2000), ('empate6', 1500),
                     ('baixo6', 900)):
    sql("INSERT INTO users (username, password, display_name, "
        "active_banner, active_frame, country_code) "
        "VALUES (?, 'x', ?, 'banner_rio', 'frame_x', 'BR')",
        (name, 'Nome ' + name))
    sql("INSERT INTO classic_profiles (username, mode, rating) "
        "VALUES (?, 'blitz', ?)", (name, rating))
sql("INSERT INTO users (username, password) VALUES ('semperfil6', 'x')")
# Gemea BLOB de usuario + gemea BLOB de perfil (mesmo CAST texto).
# Base legada suja: com gemeas o indice unico nem nasce no boot
# (core/db.py avisa e segue) — derruba aqui p/ simular essa base.
sql("DROP INDEX IF EXISTS users_username_lower_unique")
sql("INSERT INTO users (username, password, display_name) "
    "VALUES (CAST('gemea6' AS BLOB), 'x', 'Gemea Blob')")
sql("INSERT INTO users (username, password, display_name) "
    "VALUES ('gemea6', 'x', 'Gemea Texto')")
sql("INSERT INTO classic_profiles (username, mode, rating) "
    "VALUES ('gemea6', 'blitz', 1700)")
sql("INSERT INTO classic_profiles (username, mode, rating) "
    "VALUES (CAST('gemea6' AS BLOB), CAST('blitz' AS BLOB), 1800)")
# Fantasma (perfil sem conta), rating lixo/real/gigante.
sql("INSERT INTO classic_profiles (username, mode, rating) "
    "VALUES ('fantasma6', 'blitz', 9999)")
for name, rating in (('lixo6', 'abc'), ('real6', 1500.9),
                     ('gigante6', 10 ** 16)):
    sql("INSERT INTO users (username, password) VALUES (?, 'x')", (name,))
    sql("INSERT INTO classic_profiles (username, mode, rating) "
        "VALUES (?, 'blitz', ?)", (name, rating))


def ref_players(limit, offset):
    """Consulta larga de antes do ciclo 6 (referencia)."""
    rows = sql(
        "SELECT CAST(u.username AS TEXT) AS username, "
        "COALESCE(MAX(CAST(cp.rating AS INTEGER)), 400) AS rating, "
        "MAX(CAST(u.display_name AS TEXT)) AS display_name, "
        "MAX(CAST(u.active_banner AS TEXT)) AS active_banner, "
        "MAX(CAST(u.active_frame AS TEXT)) AS active_frame, "
        "MAX(CAST(u.country_code AS TEXT)) AS country_code "
        "FROM users u LEFT JOIN classic_profiles cp "
        "ON CAST(cp.username AS TEXT) = CAST(u.username AS TEXT) "
        "AND CAST(cp.mode AS TEXT) = 'blitz' "
        "GROUP BY CAST(u.username AS TEXT) "
        "ORDER BY rating DESC, MIN(u.id) ASC LIMIT ? OFFSET ?",
        (limit, offset))
    return [{"rank": i, "username": _as_text(r['username']),
             "display_name": _as_text(r['display_name'])
             or _as_text(r['username']),
             "name": _as_text(r['display_name'])
             or _as_text(r['username']),
             "active_banner": _as_text(r['active_banner']),
             "active_frame": _as_text(r['active_frame']),
             "country_code": _as_text(r['country_code']),
             "rating": _safe_int(r['rating'], 400)}
            for i, r in enumerate(rows, offset + 1)]


def ref_meta():
    grouped = (
        "SELECT CAST(u.username AS TEXT) AS username, MIN(u.id) AS uid, "
        "COALESCE(MAX(CAST(cp.rating AS INTEGER)), 400) AS rating "
        "FROM users u LEFT JOIN classic_profiles cp "
        "ON CAST(cp.username AS TEXT) = CAST(u.username AS TEXT) "
        "AND CAST(cp.mode AS TEXT) = 'blitz' "
        "GROUP BY CAST(u.username AS TEXT)")
    row = one(
        "SELECT COALESCE(SUM(CASE WHEN g.rating > COALESCE("
        "(SELECT MAX(CAST(rating AS INTEGER)) FROM classic_profiles "
        "WHERE CAST(username AS TEXT) = 'berm6' "
        "AND CAST(mode AS TEXT) = 'blitz'), 400) "
        "OR (g.rating = COALESCE("
        "(SELECT MAX(CAST(rating AS INTEGER)) FROM classic_profiles "
        "WHERE CAST(username AS TEXT) = 'berm6' "
        "AND CAST(mode AS TEXT) = 'blitz'), 400) "
        "AND g.uid < (SELECT MIN(id) FROM users "
        "WHERE CAST(username AS TEXT) = 'berm6')) "
        f"THEN 1 ELSE 0 END), 0) + 1 AS r, COUNT(*) AS t "
        f"FROM ({grouped}) AS g")
    return _safe_int(row['r']), _safe_int(row['t'])


exp_rank, exp_total = ref_meta()
for offset, limit in ((0, 3), (0, 20), (5, 3), (100, 20)):
    page = me.get(
        f'/classic/ranking?mode=blitz&bots_offset=1&bots_limit=2'
        f'&players_offset={offset}&players_limit={limit}').get_json()
    check(page['players'] == ref_players(limit, offset)
          and page['player']['players_rank'] == exp_rank
          and page['players_total'] == exp_total
          and page['player']['players_total'] == exp_total,
          f'Bermuda sujo offset={offset} limit={limit} = referencia '
          f"(rank {page['player']['players_rank']}/{exp_rank}, "
          f"total {page['players_total']}/{exp_total})")
legacy = me.get('/classic/ranking?mode=blitz').get_json()
check(legacy['players'] == ref_players(100, 0)
      and legacy['player']['players_rank'] == exp_rank,
      'Bermuda legado jogadores/meta = referencia')
check(all(p['username'] != 'fantasma6' for p in legacy['players']),
      'fantasma fora da escada')
# Poll quente: SQL segue 4, 1 agrupamento so, traduz p/ Postgres.
me.get('/classic/ranking?mode=blitz&bots_offset=60&bots_limit=60')
r, n_sql, queries = counted(
    lambda: me.get('/classic/ranking?mode=blitz&bots_offset=60'
                   '&bots_limit=60&players_offset=0&players_limit=20'))
check(n_sql == 4, f'Bermuda poll quente 4 SQL (veio {n_sql})')
_groupings = [q for q in queries
              if 'GROUP BY CAST(u.username AS TEXT)' in q]
check(len(_groupings) == 1 and 'WITH g AS' in _groupings[0]
      and 'UNION ALL' in _groupings[0],
      f'1 agrupamento magro CTE+UNION ALL (veio {len(_groupings)})')
from core.db_postgres import translate_sql  # noqa: E402
_translated = translate_sql(_groupings[0]).sql
check('?' not in _translated and 'WITH g AS' in _translated,
      'SQL Bermuda jogadores traduz p/ Postgres (sem ? vazado)')
_idx = one("SELECT name FROM sqlite_master WHERE type = 'index' "
           "AND name = 'classic_profiles_user_mode_rating_cast_idx'")
check(_idx is not None, 'indice cobrindo classic_profiles existe')

# --- 2. Busca de ranking: equivalencia + materializada ----------
for i in range(40):
    name = f'busca{i:02d}'
    sql("INSERT INTO users (username, password, display_name, rating) "
        "VALUES (?, 'x', ?, ?)",
        (name, 'João Busca' if i % 7 == 0 else 'Busca ' + name,
         1000 + (i % 5) * 100))
    if i % 3:
        sql("INSERT INTO classic_profiles (username, mode, rating) "
            "VALUES (?, 'blitz', ?)", (name, 800 + (i % 4) * 150))
        sql("INSERT INTO online_profiles (username, mode, rating) "
            "VALUES (?, 'blitz', ?)", (name, 1100 + (i % 6) * 90))
sql("UPDATE users SET rating = NULL WHERE username = 'busca39'")


def ref_search(kind, q):
    """Busca de antes do ciclo 6 (rank reagrupando por match)."""
    like = '%' + q + '%'
    where = ("(LOWER(CAST(u.username AS TEXT)) LIKE LOWER(?) ESCAPE '\\' "
             "OR LOWER(CAST(u.display_name AS TEXT)) "
             "LIKE LOWER(?) ESCAPE '\\')")
    if kind == 'bermuda':
        grouped = (
            "SELECT CAST(u.username AS TEXT) AS username, "
            "MIN(u.id) AS uid, "
            "MAX(CAST(u.display_name AS TEXT)) AS display_name, "
            "MAX(CAST(u.active_banner AS TEXT)) AS active_banner, "
            "MAX(CAST(u.active_frame AS TEXT)) AS active_frame, "
            "COALESCE(MAX(CAST(cp.rating AS INTEGER)), 400) AS rating "
            "FROM users u LEFT JOIN classic_profiles cp "
            "ON CAST(cp.username AS TEXT) = CAST(u.username AS TEXT) "
            "AND CAST(cp.mode AS TEXT) = 'blitz' "
            "GROUP BY CAST(u.username AS TEXT)")
        rows = sql(
            "SELECT g.username, g.display_name, g.active_banner, "
            "g.active_frame, g.rating, "
            f"(SELECT COUNT(*) FROM ({grouped}) AS g2 "
            "WHERE g2.rating > g.rating "
            "OR (g2.rating = g.rating AND g2.uid < g.uid)) + 1 AS rank "
            f"FROM ({grouped}) AS g "
            f"WHERE {where.replace('u.', 'g.')} "
            "ORDER BY g.rating DESC, g.uid ASC LIMIT 20",
            (like, like))
    else:
        eff = ("COALESCE((SELECT op.rating FROM online_profiles op "
               "WHERE CAST(op.username AS TEXT) "
               "= CAST({a}.username AS TEXT) "
               "AND CAST(op.mode AS TEXT) = 'blitz'), {a}.rating)")
        rows = sql(
            "SELECT u.username, u.display_name, u.active_banner, "
            "u.active_frame, "
            f"CAST({eff.format(a='u')} AS INTEGER) AS rating, "
            f"(SELECT COUNT(*) FROM users u2 "
            f"WHERE CAST({eff.format(a='u2')} AS INTEGER) > "
            f"CAST({eff.format(a='u')} AS INTEGER) "
            f"OR (CAST({eff.format(a='u2')} AS INTEGER) = "
            f"CAST({eff.format(a='u')} AS INTEGER) "
            "AND u2.id < u.id)) + 1 AS rank "
            f"FROM users u WHERE ({where}) "
            f"AND {eff.format(a='u')} IS NOT NULL "
            f"ORDER BY CAST({eff.format(a='u')} AS INTEGER) DESC, "
            "u.id ASC LIMIT 20", (like, like))
    return [{'username': _as_text(r['username']),
             'display_name': _as_text(r['display_name'])
             or _as_text(r['username']),
             'active_banner': _as_text(r['active_banner']),
             'active_frame': _as_text(r['active_frame']),
             'rating': _safe_int(r['rating'], 400),
             'rank': _safe_int(r['rank'], 0)} for r in rows]


anon = client()
for kind in ('bermuda', 'online'):
    for q in ('busca07', 'busca', 'joao', 'zzzzz'):
        limiter._requests.clear()
        got = anon.get(
            f'/ranking/search?q={q}&kind={kind}&mode=blitz'
        ).get_json()['results']
        if q == 'joao':
            # 2a passada sem acento: so confere que acha e rank bate
            # com a referencia do nome acentuado.
            exp = ref_search(kind, 'joão')
            check(got == exp and len(got) > 0,
                  f'busca {kind} sem acento = referencia ({len(got)})')
        else:
            check(got == ref_search(kind, q),
                  f'busca {kind} q={q} = referencia ({len(got)})')
r, n_sql, queries = counted(
    lambda: anon.get('/ranking/search?q=busca&kind=online&mode=blitz'))
check(any('AS MATERIALIZED' in q for q in queries),
      'busca online usa CTE AS MATERIALIZED')
for q in queries:
    if 'MATERIALIZED' in q:
        check('?' not in translate_sql(q).sql,
              'SQL busca traduz p/ Postgres (sem ? vazado)')
# Regressao quadratica nao volta: base maior, termo que casa todos.
with get_db() as conn:
    conn.executemany(
        "INSERT INTO users (username, password, rating) "
        "VALUES (?, 'x', 1200)",
        [(f'massa{i:04d}',) for i in range(3000)])
limiter._requests.clear()
_t0 = time.process_time()
got = anon.get('/ranking/search?q=massa&kind=bermuda&mode=blitz'
               ).get_json()['results']
_elapsed = time.process_time() - _t0
check(len(got) == 20 and _elapsed < 3.0,
      f'busca em 3 mil contas nao e quadratica ({_elapsed:.2f}s CPU)')
sql("DELETE FROM users WHERE username LIKE 'massa%'")

# --- 3. Adesivo na guerra de clubes ------------------------------
ana = register('guerraana')
bob = register('guerrabob')
cid = register('guerracid')  # membro fora do elenco
sql("UPDATE users SET inventory = ? WHERE username IN "
    "('guerraana', 'guerracid')", (json.dumps(['stickers_penta']),))
sql("INSERT INTO clubs (name, leader) VALUES ('Clube A6', 'guerraana')")
club_a = one("SELECT id FROM clubs WHERE name = 'Clube A6'")['id']
sql("INSERT INTO clubs (name, leader) VALUES ('Clube B6', 'guerrabob')")
club_b = one("SELECT id FROM clubs WHERE name = 'Clube B6'")['id']
for club_id, name, role in ((club_a, 'guerraana', 'leader'),
                            (club_a, 'guerracid', 'member'),
                            (club_b, 'guerrabob', 'leader')):
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, ?)", (club_id, name, role))
sql("INSERT INTO club_wars (club_a, club_b, status, created_by) "
    "VALUES (?, ?, 'active', 'guerraana')", (club_a, club_b))
war = one("SELECT MAX(id) AS id FROM club_wars")['id']
sql("INSERT INTO club_war_members (war_id, club_id, username) "
    "VALUES (?, ?, 'guerraana'), (?, ?, 'guerrabob')",
    (war, club_a, war, club_b))
war_url = f'/clubs/{club_a}/wars/{war}/message'


def war_count():
    return one("SELECT COUNT(*) AS n FROM club_war_messages")['n']


limiter._requests.clear()
r = ana.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 200
      and r.get_json()['message']['content'] == '[sticker:rei]'
      and one("SELECT content FROM club_war_messages")['content']
      == '[sticker:rei]',
      f'guerra com item grava token ({r.status_code})')
limiter._requests.clear()
r = bob.post(f'/clubs/{club_b}/wars/{war}/message',
             json={'sticker': 'rei'})
check(r.status_code == 403 and war_count() == 1,
      f'guerra sem item 403, nada grava ({r.status_code})')
for payload, label in (({'content': '[sticker:rei]'}, 'token digitado'),
                       ({'sticker': 'xpto'}, 'sticker desconhecido'),
                       ({'sticker': 7}, 'sticker nao-texto'),
                       ({'sticker': 'rei', 'content': 'oi'},
                        'sticker+texto')):
    limiter._requests.clear()
    r = ana.post(war_url, json=payload)
    check(r.status_code == 400 and war_count() == 1,
          f'guerra {label} 400 ({r.status_code})')
# Sem oraculo: fora do elenco (com item) e nao-membro veem o de sempre.
limiter._requests.clear()
r = cid.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 404,
      f'fora do elenco com item: 404 de sempre ({r.status_code})')
sql("UPDATE users SET inventory = '[]' WHERE username = 'guerracid'")
limiter._requests.clear()
r = cid.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 404,
      f'fora do elenco sem item: mesmo 404 ({r.status_code})')
outsider = register('guerraout')
sql("UPDATE users SET inventory = ? WHERE username = 'guerraout'",
    (json.dumps(['stickers_penta']),))
limiter._requests.clear()
r = outsider.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 403
      and 'adesivos' not in r.get_json().get('error', ''),
      f'nao-membro: 403 de membro, sem oraculo ({r.status_code})')
# Silenciado com item: 403 de mute, nao de posse.
sql("UPDATE users SET inventory = ? WHERE username = 'guerraana'",
    (json.dumps(['stickers_penta']),))
sql("UPDATE club_members SET muted_until = datetime('now', '+1 hour') "
    "WHERE club_id = ? AND username = 'guerraana'", (club_a,))
limiter._requests.clear()
r = ana.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 403 and 'silenciado' in r.get_json()['error'],
      f'silenciado: 403 de mute ({r.status_code})')
sql("UPDATE club_members SET muted_until = NULL "
    "WHERE club_id = ? AND username = 'guerraana'", (club_a,))
# Guerra pending: 404 com e sem item.
sql("UPDATE club_wars SET status = 'pending' WHERE id = ?", (war,))
limiter._requests.clear()
r = ana.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 404 and war_count() == 1,
      f'guerra pending 404 ({r.status_code})')
sql("UPDATE club_wars SET status = 'active' WHERE id = ?", (war,))
# Inventario corrompido: fail-closed 403, nunca 500.
sql("UPDATE users SET inventory = CAST('lixo' AS BLOB) "
    "WHERE username = 'guerraana'")
limiter._requests.clear()
r = ana.post(war_url, json={'sticker': 'rei'})
check(r.status_code == 403 and war_count() == 1,
      f'inventario corrompido 403 ({r.status_code})')
sql("UPDATE users SET inventory = ? WHERE username = 'guerraana'",
    (json.dumps(['stickers_penta']),))
# Texto segue igual (e o teto de 400 tambem).
limiter._requests.clear()
r = ana.post(war_url, json={'content': 'boa guerra'})
check(r.status_code == 200, f'texto na guerra segue 200 ({r.status_code})')
limiter._requests.clear()
r = ana.post(war_url, json={'content': 'x' * 401})
check(r.status_code == 400, f'texto >400 segue 400 ({r.status_code})')

# --- 4. Cancelar fila ja pareado ---------------------------------
q1 = register('filaum6')
q2 = register('filadois6')
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, rated, time_initial, time_increment, "
    "white_time, black_time, last_move_time) VALUES "
    "('gfila6', 'filaum6', 'filadois6', 'filaum6', 'pvp', 'active', "
    "1, 1800, 30, 1800, 1800, ?)", (time.time(),))
sql("INSERT INTO ranked_queue (username, status, game_id, "
    "time_control, rating) VALUES "
    "('filaum6', 'matched', 'gfila6', '1800,30', 1500), "
    "('filadois6', 'matched', 'gfila6', '1800,30', 1500)")
limiter._requests.clear()
r = q1.post('/matchmaking/ranked/leave', json={})
body = r.get_json()
check(r.status_code == 409 and body.get('success') is False
      and body.get('code') == 'already_matched'
      and body.get('status') == 'matched'
      and body.get('game_id') == 'gfila6'
      and body.get('opponent') == 'filadois6',
      f'leave pareado 409 tratavel ({r.status_code} {body})')
check(one("SELECT status FROM games WHERE id = 'gfila6'")['status']
      == 'active', 'partida segue ativa apos leave pareado')
# Waiting cancela de verdade; sem vaga e idle; encerrada e finished.
sql("INSERT INTO ranked_queue (username, status, time_control, "
    "rating) VALUES ('guerraout', 'waiting', '1800,30', 1500)")
limiter._requests.clear()
r = outsider.post('/matchmaking/ranked/leave', json={})
check(r.status_code == 200 and r.get_json().get('status') == 'cancelled'
      and one("SELECT COUNT(*) AS n FROM ranked_queue "
              "WHERE username = 'guerraout'")['n'] == 0,
      'leave waiting cancela (200 cancelled)')
limiter._requests.clear()
r = outsider.post('/matchmaking/ranked/leave', json={})
check(r.status_code == 200 and r.get_json().get('status') == 'idle',
      'leave sem vaga 200 idle')
sql("UPDATE games SET status = 'finished' WHERE id = 'gfila6'")
limiter._requests.clear()
r = q1.post('/matchmaking/ranked/leave', json={})
check(r.status_code == 200 and r.get_json().get('status') == 'finished',
      'leave pareado encerrado 200 finished')

# --- 5. Google fresco: contrato de reautenticacao ----------------
g = register('goog6')
sql("UPDATE users SET google_sub = 'g-goog6' WHERE username = 'goog6'")
with g.session_transaction() as sess:
    sess['auth_method'] = 'google'
    sess['auth_time'] = time.time() - 3600
limiter._requests.clear()
r = g.post('/account/recovery-code', json={'current_password': ''})
body = r.get_json()
check(r.status_code == 403
      and body.get('code') == 'recovery_proof_required'
      and body.get('google_linked') is True
      and body.get('google_fresh') is False
      and body.get('google_reauth_url') == '/auth/google'
      and body.get('recovery_fresh_window_seconds') == 600,
      f'recovery google velho: contrato tratavel ({body})')
limiter._requests.clear()
me_body = g.get('/auth/me').get_json()
check(me_body.get('google_linked') is True
      and me_body.get('google_fresh') is False
      and me_body.get('google_reauth_url') == '/auth/google'
      and me_body.get('recovery_fresh_window_seconds') == 600,
      '/auth/me expoe frescor/reauth')
# Fresco gera; revogar velho tambem traz o contrato.
with g.session_transaction() as sess:
    sess['auth_time'] = time.time()
limiter._requests.clear()
r = g.post('/account/recovery-code', json={'current_password': ''})
check(r.status_code == 200 and r.get_json().get('recovery_code'),
      f'google fresco gera codigo ({r.status_code})')
limiter._requests.clear()
check(g.get('/auth/me').get_json().get('google_fresh') is True,
      '/auth/me google_fresh dentro da janela')
with g.session_transaction() as sess:
    sess['auth_time'] = time.time() - 3600
limiter._requests.clear()
r = g.post('/account/recovery-code/revoke', json={'current_password': ''})
check(r.status_code == 403
      and r.get_json().get('code') == 'recovery_proof_required',
      'revogar google velho: mesmo contrato')
# Sem Google: sem reauth_url, senha continua o caminho (e funciona).
h = register('semgoog6')
limiter._requests.clear()
r = h.post('/account/recovery-code', json={'current_password': 'errada!1'})
check(r.status_code == 403 and r.get_json().get('google_linked') is False
      and r.get_json().get('google_reauth_url') is None,
      'sem google: contrato sem reauth')
limiter._requests.clear()
r = h.post('/account/recovery-code', json={'current_password': PW})
check(r.status_code == 200, 'senha atual segue gerando codigo')

# --- 6. Presente dual: moeda + total no sino ---------------------
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('guerraana', 'guerrabob', 'accepted')")
limiter._requests.clear()
r = ana.post('/gifts', json={'recipient': 'guerrabob',
                             'item_id': 'banner_rio',
                             'currency': 'pentacoins',
                             'message': 'oi'})
check(r.status_code == 200, f'presente dual penta ({r.status_code})')
limiter._requests.clear()
gifts = bob.get('/notifications').get_json()['gifts']
check(len(gifts) == 1 and gifts[0]['currency'] == 'pentacoins'
      and gifts[0]['total'] == gifts[0]['item_price'] + gifts[0]['fee'],
      f'sino traz moeda pentacoins + total ({gifts})')
limiter._requests.clear()
r = ana.post('/gifts', json={'recipient': 'guerrabob',
                             'item_id': 'banner_carnaval',
                             'currency': 'camarcoins',
                             'message': 'oi2'})
check(r.status_code == 200, f'presente dual camar ({r.status_code})')
limiter._requests.clear()
gifts = bob.get('/notifications').get_json()['gifts']
_camar = [x for x in gifts if x['item_id'] == 'banner_carnaval']
check(len(_camar) == 1 and _camar[0]['currency'] == 'camarcoins'
      and _camar[0]['total'] == _camar[0]['item_price']
      + _camar[0]['fee'],
      f'sino traz moeda camarcoins + total ({_camar})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
