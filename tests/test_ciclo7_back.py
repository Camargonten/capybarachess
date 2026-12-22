"""Ciclo 7 back: ranking online fundido (lista+total+banner 1 SQL,
busca magra, indice users cast/id/rating), Estudos multi-aba dono
declarado + 409, claim_all saldo pentacoin, claim rating_peak sem
abrir lista, resumo Coletar tudo no GET /missions.

DATABASE_PATH=/tmp/ciclo7back.db python3 tests/test_ciclo7_back.py
(banco descartavel; compra real desligada, sem producao/segredos)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo7back.db')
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
from core.db_postgres import translate_sql  # noqa: E402
from core.sanitize import as_text as _as_text, safe_int as _safe_int  # noqa: E402
from core.security import limiter  # noqa: E402
from blueprints.social import format_user_id  # noqa: E402
from blueprints.user import _study_puzzle_themes  # noqa: E402
from core.daily_missions import daily_definitions, server_today  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo7'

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


def register(name, coins=1000, penta=0):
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

# --- 1. Ranking vazio / todos NULL --------------------------------
eu = register('eu7fora')
sql("UPDATE users SET rating = NULL")
sql("DELETE FROM online_profiles")
anon = client()
r, n_sql, _q = counted(lambda: anon.get('/ranking/online?avatar_hashes='))
d = r.get_json()
check(d['ranking'] == [] and d['total_players'] == 0
      and d['current_user_rank'] is None and n_sql == 1,
      f'ranking vazio anonimo: [] total 0, 1 SQL ({n_sql})')
r, n_sql, _q = counted(lambda: eu.get('/ranking/online?avatar_hashes='))
d = r.get_json()
check(d['ranking'] == [] and d['current_user_rank'] is None
      and d['current_user_rating'] is None and n_sql == 2,
      f'ranking vazio logado: rank/rating None, 2 SQL ({n_sql})')

# --- Fixture suja --------------------------------------------------
sql("UPDATE users SET rating = 1500 WHERE username = 'eu7fora'")
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES ('eu7fora', 'blitz', 1500)")
topo = register('topo7')
sql("UPDATE users SET rating = 2900, show_seal = 1 "
    "WHERE username = 'topo7'")
sql("INSERT INTO achievements (username, seal, earned_at) "
    "VALUES ('topo7', 'selo_topo7', datetime('now'))")
sql("INSERT INTO user_presence (username, last_seen_at) "
    "VALUES ('topo7', datetime('now'))")
lixo = register('lixo7')
sql("UPDATE users SET rating = 'abc' WHERE username = 'lixo7'")
sql("DELETE FROM online_profiles WHERE username = 'lixo7'")
nulo = register('nulo7')
sql("UPDATE users SET rating = NULL WHERE username = 'nulo7'")
sql("DELETE FROM online_profiles WHERE username = 'nulo7'")
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES ('nulo7', 'rapid', 1700)")
gemea = register('gemea7')
sql("UPDATE users SET rating = 1111 WHERE username = 'gemea7'")
sql("DELETE FROM online_profiles WHERE username = 'gemea7'")
# Gemea de perfil: escalar escolhe a 1a inserida (1800 BLOB).
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES (CAST('gemea7' AS BLOB), 'blitz', 1800)")
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES ('gemea7', 'blitz', 1600)")
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES ('gemea7', CAST('blitz' AS BLOB), 2400)")
# Gemea de usuario BLOB (base legada: indice unico nem nasce).
sql("DROP INDEX IF EXISTS users_username_lower_unique")
sql("INSERT INTO users (username, password, display_name, rating, "
    "avatar_hash) VALUES (CAST('gemea7' AS BLOB), 'x', 'Gemea Blob', "
    "1111, '0')")
for name, rating, display in (
        ('gigante7', 10 ** 16, 'Gigante'), ('real7', 1500.9, 'Real'),
        ('empatea7', 1500, 'Empate A'), ('empateb7', 1500, 'Empate B'),
        ('empatec7', 1500, 'Empate C'), ('semperfil7', 1400, 'Sem Perfil'),
        ('joao7', 1350, 'João Sete')):
    sql("INSERT INTO users (username, password, display_name, rating, "
        "avatar_hash) VALUES (?, 'x', ?, ?, '0')", (name, display, rating))
sql("INSERT INTO online_profiles (username, mode, rating) "
    "VALUES ('fantasma7', 'blitz', 9999)")  # perfil sem conta: fora
# 120 fillers empurram eu/gemea/lixo p/ fora do top 100.
with get_db() as conn:
    conn.executemany(
        "INSERT INTO users (username, password, display_name, rating, "
        "avatar_hash) VALUES (?, 'x', ?, ?, '0')",
        [(f'filler7_{i:03d}', f'Filler {i}', 2100 - i)
         for i in range(120)])


def ref_ranking(mode, current_user, optin):
    """Rota de antes do ciclo 7 (lista + minha posicao separadas)."""
    avatar_col = 'u.avatar' if not optin else 'u.avatar_hash AS avatar_hash'
    rows = sql(f"""
        SELECT t.id, u.username, u.display_name, t.rating AS rating,
            {avatar_col}, u.active_frame, u.active_banner, u.show_seal,
            (SELECT a.seal FROM achievements a WHERE CAST(a.username AS TEXT) = CAST(u.username AS TEXT) AND CAST(a.earned_at AS TEXT) <= datetime('now', '+1 day') ORDER BY CAST(a.earned_at AS TEXT) DESC LIMIT 1) AS seal,
            CASE WHEN EXISTS (SELECT 1 FROM user_presence p WHERE CAST(p.username AS TEXT) = CAST(u.username AS TEXT) AND julianday(CAST(p.last_seen_at AS TEXT)) BETWEEN julianday('now', '-90 seconds') AND julianday('now', '+5 seconds')) AND NOT (u.presence_invisible IS NOT NULL AND LOWER(TRIM(CAST(u.presence_invisible AS TEXT))) NOT IN ('', '0', '0.0', 'false', 'nao', 'não', 'no')) THEN 1 ELSE 0 END AS online,
            t.total_players AS total_players
        FROM (SELECT id, rating, COUNT(*) OVER () AS total_players FROM
                (SELECT u.id,
                        COALESCE((SELECT op.rating FROM online_profiles op WHERE CAST(op.username AS TEXT) = CAST(u.username AS TEXT) AND CAST(op.mode AS TEXT) = '{mode}'), u.rating) AS rating
                 FROM users u) AS eff
              WHERE rating IS NOT NULL
              ORDER BY CAST(rating AS INTEGER) DESC, id ASC LIMIT 100) t
        JOIN users u ON u.id = t.id
        ORDER BY CAST(t.rating AS INTEGER) DESC, t.id ASC""")
    ranking, user_rank, user_rating = [], None, None
    for idx, row in enumerate(rows, 1):
        uname = _as_text(row['username'])
        if optin:
            avatar_fields = {"avatar": "", "avatar_hash": "",
                             "avatar_unchanged": False}
        else:
            avatar_fields = {"avatar": _as_text(row['avatar'])}
        ranking.append({
            "rank": idx, "user_id": row['id'],
            "formatted_id": format_user_id(row['id']),
            "username": uname,
            "display_name": _as_text(row['display_name']) or uname,
            "rating": _safe_int(row['rating'], 400), **avatar_fields,
            "active_frame": _as_text(row['active_frame']),
            "active_banner": _as_text(row['active_banner']),
            # Beta 346: selo fora do catalogo (MD/RF/lixo) nao vaza.
            "seal": _as_text(row['seal'])
                    if (_safe_int(row['show_seal'], 0) == 1
                        and _as_text(row['seal']) in
                        {'C', 'P', 'M', 'G', 'I', 'NM', 'FM', 'IM', 'GM', 'SP', 'ST'})
                    else '',
            "online": bool(_safe_int(row['online'], 0))})
        if current_user and uname == current_user:
            user_rank, user_rating = idx, _safe_int(row['rating'], 400)
    total = rows[0]['total_players'] if rows else 0
    if current_user and user_rank is None:
        eff = ("COALESCE((SELECT op.rating FROM online_profiles op "
               "WHERE CAST(op.username AS TEXT) = CAST({a}.username AS TEXT) "
               f"AND CAST(op.mode AS TEXT) = '{mode}'), {{a}}.rating)")
        mine = one(
            f"SELECT id, {eff.format(a='users')} AS rating, "
            f"CAST({eff.format(a='users')} AS INTEGER) AS rating_cast, "
            f"(SELECT COUNT(*) FROM users u2 WHERE CAST({eff.format(a='u2')} AS INTEGER) > CAST({eff.format(a='users')} AS INTEGER) "
            f"OR (CAST({eff.format(a='u2')} AS INTEGER) = CAST({eff.format(a='users')} AS INTEGER) AND u2.id < users.id)) AS ahead "
            "FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1",
            (current_user,))
        if mine and mine['rating'] is not None:
            user_rating = _safe_int(mine['rating'], 400)
            if user_rating == mine['rating_cast']:
                user_rank = mine['ahead'] + 1
            else:
                ahead = one(
                    f"SELECT COUNT(*) AS n FROM users u2 WHERE CAST({eff.format(a='u2')} AS INTEGER) > ? OR (CAST({eff.format(a='u2')} AS INTEGER) = ? AND u2.id < ?)",
                    (user_rating, user_rating, mine['id']))['n']
                user_rank = ahead + 1
    return {"success": True, "ranking": ranking,
            "current_user_rank": user_rank,
            "current_user_rating": user_rating,
            "total_players": total}


def canon(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


for who, c, name in (('anonimo', anon, None), ('topo', topo, 'topo7'),
                     ('fora', eu, 'eu7fora'), ('lixo', lixo, 'lixo7'),
                     ('nulo', nulo, 'nulo7'), ('gemea', gemea, 'gemea7')):
    for mode in ('blitz', 'rapid', 'bullet', 'invalido'):
        eff_mode = mode if mode in ('bullet', 'blitz', 'rapid') else 'blitz'
        for optin in (True, False):
            limiter._requests.clear()
            url = f'/ranking/online?mode={mode}' + (
                '&avatar_hashes=' if optin else '')
            got = c.get(url).get_json()
            exp = ref_ranking(eff_mode, name, optin)
            check(canon(got) == canon(exp),
                  f'ranking fundido {who} {mode} optin={optin} '
                  f'byte-identico (rank {got["current_user_rank"]}/'
                  f'{exp["current_user_rank"]}, total '
                  f'{got["total_players"]}/{exp["total_players"]})')

# Contagem exata de SQL (auth incluida p/ logado).
for label, c, want in (('anonimo', anon, 1), ('topo', topo, 2),
                       ('fora do top', eu, 2), ('fallback lixo', lixo, 3),
                       ('nulo fora', nulo, 2)):
    r, n_sql, queries = counted(
        lambda c=c: c.get('/ranking/online?mode=blitz&avatar_hashes='))
    check(n_sql == want, f'ranking {label}: {want} SQL (veio {n_sql})')
    if label == 'fora do top':
        fused = [q for q in queries if 'AS MATERIALIZED' in q]
        check(len(fused) == 1 and 'UNION ALL' in fused[0]
              and "'meta'" in fused[0],
              'poll fundido: 1 CTE materializada + UNION ALL meta')
        tr = translate_sql(fused[0]).sql
        check('?' not in tr and 'MATERIALIZED' in tr,
              'SQL fundida traduz p/ Postgres (sem ? vazado)')
# Gemea de perfil segue 1800 (1a inserida), fantasma fora.
limiter._requests.clear()
d = gemea.get('/ranking/online?mode=blitz&avatar_hashes=').get_json()
check(d['current_user_rating'] == 1800,
      f"gemea perfil banner 1800, nao trocou ({d['current_user_rating']})")
check(all(p['username'] != 'fantasma7' for p in d['ranking']),
      'perfil fantasma fora da lista')
# Indice novo existe; indice cobrindo online_profiles NAO (decisao Gabriel).
idx = one("SELECT sql FROM sqlite_master WHERE type = 'index' "
          "AND name = 'users_username_id_rating_cast_idx'")
check(idx is not None and 'CAST(username AS TEXT)' in idx['sql']
      and 'rating' in idx['sql'],
      f"indice users (CAST(username), id, rating) existe ({idx['sql'] if idx else None})")
bad = sql("SELECT name, sql FROM sqlite_master WHERE type = 'index' "
          "AND tbl_name = 'online_profiles' AND sql LIKE '%rating%'")
check(not bad, f'sem indice cobrindo online_profiles c/ rating ({bad})')

# --- Busca magra: equivalencia com a busca do ciclo 6 -------------
def ref_search(q):
    like = '%' + q + '%'
    where = ("(LOWER(CAST(u.username AS TEXT)) LIKE LOWER(?) ESCAPE '\\' "
             "OR LOWER(CAST(u.display_name AS TEXT)) "
             "LIKE LOWER(?) ESCAPE '\\')")
    eff = ("COALESCE((SELECT op.rating FROM online_profiles op "
           "WHERE CAST(op.username AS TEXT) = CAST({a}.username AS TEXT) "
           "AND CAST(op.mode AS TEXT) = 'blitz'), {a}.rating)")
    rows = sql(
        "WITH eff AS MATERIALIZED ("
        "SELECT id, username, display_name, active_banner, "
        "active_frame, CAST(eff_raw AS INTEGER) AS rating FROM ("
        "SELECT u.id, u.username, u.display_name, "
        "u.active_banner, u.active_frame, "
        f"{eff.format(a='u')} AS eff_raw FROM users u) AS _raw "
        "WHERE eff_raw IS NOT NULL), "
        "m AS (SELECT id, username, display_name, active_banner, "
        "active_frame, rating FROM eff "
        f"WHERE ({where.replace('u.', 'eff.')}) "
        "ORDER BY eff.rating DESC, eff.id ASC LIMIT 20) "
        "SELECT m.username, m.display_name, m.active_banner, "
        "m.active_frame, m.rating, "
        "(SELECT COUNT(*) FROM eff AS e2 "
        "WHERE e2.rating > m.rating "
        "OR (e2.rating = m.rating AND e2.id < m.id)) + 1 AS rank "
        "FROM m ORDER BY m.rating DESC, m.id ASC", (like, like))
    return [{'username': _as_text(r['username']),
             'display_name': _as_text(r['display_name'])
             or _as_text(r['username']),
             'active_banner': _as_text(r['active_banner']),
             'active_frame': _as_text(r['active_frame']),
             'rating': _safe_int(r['rating'], 400),
             'rank': _safe_int(r['rank'], 0)} for r in rows]


for q in ('filler7', 'gemea7', 'lixo7', 'empate', 'gigante7', 'zzzzz'):
    limiter._requests.clear()
    got = anon.get(f'/ranking/search?q={q}&kind=online&mode=blitz'
                   ).get_json()['results']
    check(got == ref_search(q), f'busca magra q={q} = ciclo 6 ({len(got)})')
limiter._requests.clear()
got = anon.get('/ranking/search?q=joao&kind=online&mode=blitz'
               ).get_json()['results']
check(got == ref_search('joão') and len(got) == 1,
      'busca magra sem acento acha João igual')
r, n_sql, queries = counted(
    lambda: anon.get('/ranking/search?q=filler7&kind=online&mode=blitz'))
check(any('is_match' in q and 'AS MATERIALIZED' in q for q in queries),
      'busca magra materializa (id, rating, is_match)')
for q in queries:
    if 'is_match' in q:
        check('?' not in translate_sql(q).sql,
              'SQL busca magra traduz p/ Postgres (sem ? vazado)')

# --- 2. Estudos multi-aba: dono declarado + 409 --------------------
ana = register('ana7')
bia = register('bia7')
puzzles = sorted(_study_puzzle_themes())
p1, p2, p3 = puzzles[0], puzzles[1], puzzles[2]


def study_rows(name):
    return {_as_text(r['puzzle_id']) for r in sql(
        "SELECT puzzle_id FROM study_solved WHERE username = ?", (name,))}


limiter._requests.clear()
r = bia.post('/studies/progress',
             json={'username': 'ana7', 'solved_ids': [p1]})
body = r.get_json()
check(r.status_code == 409 and body.get('code') == 'session_owner_mismatch'
      and p1 not in study_rows('bia7') and p1 not in study_rows('ana7'),
      f'POST estudos dono divergente 409, nada grava ({r.status_code} {body})')
limiter._requests.clear()
r = ana.post('/studies/progress',
             json={'username': 'ANA7', 'solved_ids': [p1]})
check(r.status_code == 200 and p1 in study_rows('ana7'),
      'POST estudos dono certo (sem caixa) 200 e grava')
limiter._requests.clear()
r = ana.post('/studies/progress', json={'solved_ids': [p2]})
check(r.status_code == 200 and p2 in study_rows('ana7'),
      'POST estudos sem declarar (cliente antigo) segue 200')
limiter._requests.clear()
r = ana.post('/studies/progress',
             json={'username': '', 'solved_ids': [p3]})
check(r.status_code == 200 and p3 in study_rows('ana7'),
      'POST estudos dono vazio = nao declarou, 200')
limiter._requests.clear()
r = ana.post('/studies/progress',
             json={'username': 123, 'solved_ids': [puzzles[3]]})
check(r.status_code == 409
      and puzzles[3] not in study_rows('ana7'),
      'POST estudos dono nao-texto 409 fail-closed')
for label, c, url, headers, want in (
        ('GET estudos query divergente', bia,
         '/studies/progress?username=ana7', {}, 409),
        ('GET estudos query certa', ana,
         '/studies/progress?username=ana7', {}, 200),
        ('GET estudos header divergente', bia, '/studies/progress',
         {'X-Capybara-Owner': 'ana7'}, 409),
        ('GET estudos header certa', ana, '/studies/progress',
         {'X-Capybara-Owner': 'ana7'}, 200),
        ('GET estudos sem declarar', ana, '/studies/progress', {}, 200),
        ('GET learning query divergente', bia,
         '/studies/learning-progress?username=ana7', {}, 409),
        ('GET learning header divergente', bia,
         '/studies/learning-progress', {'X-Capybara-Owner': 'ana7'}, 409),
        ('GET learning certa', ana,
         '/studies/learning-progress?username=ana7', {}, 200),
        ('GET learning sem declarar', ana,
         '/studies/learning-progress', {}, 200)):
    limiter._requests.clear()
    r = c.get(url, headers=headers)
    check(r.status_code == want
          and (want != 409
               or r.get_json().get('code') == 'session_owner_mismatch'),
          f'{label}: {want} ({r.status_code})')
    if want == 409:
        check('ana7' not in r.get_data(as_text=True).replace(
            'outra aba', ''), f'{label}: 409 nao vaza conta da sessao')
limiter._requests.clear()
r = bia.post('/studies/learning-progress', json={
    'username': 'ana7', 'kids': {'done': ['pawn'], 'stars': {'pawn': 3}},
    'abc': {'done': ['board']}})
check(r.status_code == 409 and not study_rows('bia7')
      and not any(x.startswith(('kids:', 'abc:'))
                  for x in study_rows('ana7')),
      'POST learning dono divergente 409, nada funde/grava')
limiter._requests.clear()
r = ana.post('/studies/learning-progress', json={
    'username': 'ana7', 'kids': {'done': ['pawn'], 'stars': {'pawn': 3}},
    'abc': {'done': ['board']}})
check(r.status_code == 200
      and r.get_json()['kids']['done'] == ['pawn'],
      'POST learning dono certo 200')
limiter._requests.clear()
r = ana.post('/studies/learning-progress', json={
    'kids': {'done': ['knight'], 'stars': {}}, 'abc': {'done': []}})
check(r.status_code == 200
      and 'knight' in r.get_json()['kids']['done'],
      'POST learning sem declarar (cliente antigo) segue 200')
limiter._requests.clear()
r = client().get('/studies/progress?username=ana7')
check(r.status_code == 401, 'sem login segue 401 (auth antes do dono)')

# --- 3a. Claim rating_peak sem abrir a lista ------------------------
peak = register('peak7', coins=1000)
sql("UPDATE users SET rating = 1600 WHERE username = 'peak7'")
sql("DELETE FROM missions WHERE username = 'peak7'")
limiter._requests.clear()
badge = peak.get('/missions?badge=1').get_json()['claimable']
limiter._requests.clear()
r = peak.post('/missions/claim', json={'mission_id': 81})
body = r.get_json()
check(badge >= 1 and r.status_code == 200 and body.get('reward') == 50
      and body.get('coins') == 1050,
      f'claim rating_peak 81 sem lista: 200 +50 (badge {badge}, {body})')
limiter._requests.clear()
r = peak.post('/missions/claim', json={'mission_id': 81})
check(r.status_code == 400, 'claim rating_peak repetido nao duplica (400)')
# Linha velha (progress 0) tambem alinha; acima do rating segue 400.
sql("INSERT OR IGNORE INTO missions (username, mission_id, progress, "
    "completed, claimed) VALUES ('peak7', 82, 0, 0, 0)")
sql("UPDATE missions SET progress = 0, completed = 0, claimed = 0 "
    "WHERE username = 'peak7' AND mission_id = 82")
limiter._requests.clear()
r = peak.post('/missions/claim', json={'mission_id': 82})
check(r.status_code == 200 and r.get_json().get('reward') == 50,
      'claim rating_peak linha velha: rating atual conclui')
from core.constants import MISSION_DEFINITIONS  # noqa: E402
_above = next(m for m in MISSION_DEFINITIONS
              if m.event_key == 'rating_peak' and m.target > 1600)
limiter._requests.clear()
r = peak.post('/missions/claim', json={'mission_id': _above.id})
check(r.status_code == 400,
      f'claim rating_peak acima do rating segue 400 (meta {_above.target})')
_not_peak = next(m for m in MISSION_DEFINITIONS
                 if m.event_key not in ('rating_peak',) and m.target > 1)
sql("DELETE FROM missions WHERE username = 'peak7' AND mission_id = ?",
    (_not_peak.id,))
limiter._requests.clear()
r = peak.post('/missions/claim', json={'mission_id': _not_peak.id})
check(r.status_code == 400,
      'claim nao-peak sem progresso segue 400 (semeadura nao concede)')

# --- 3b. claim_all devolve saldo pentacoin + resumo ----------------
lend = register('lend7', coins=1000, penta=5)
sql("UPDATE users SET rating = 400 WHERE username = 'lend7'")
# Beta 346: diploma de selos conta so os 11 oficiais.
for _seal in ('C', 'P', 'M', 'G', 'I', 'NM', 'FM', 'IM', 'GM', 'SP', 'ST'):
    sql("INSERT INTO achievements (username, seal, earned_at) "
        "VALUES ('lend7', ?, datetime('now'))", (_seal,))
limiter._requests.clear()
badge = lend.get('/missions?badge=1').get_json()['claimable']
limiter._requests.clear()
lista = lend.get('/missions').get_json()
summary = lista.get('claim_all_summary') or {}
check(summary.get('count') == badge and summary.get('diploma_count') == 2
      and summary.get('reward', 0) >= 1100,
      f'resumo Coletar tudo = badge, 2 diplomas selos ({summary}, badge {badge})')
limiter._requests.clear()
r = lend.post('/missions/claim_all', json={})
body = r.get_json()
check(r.status_code == 200 and body.get('pentacoins_granted') == 2
      and body.get('pentacoins') == 7
      and one("SELECT pentacoins FROM users WHERE username = 'lend7'"
              )['pentacoins'] == 7,
      f'claim_all lendario: granted 2 + saldo pentacoin 7 ({body})')
check(body.get('count') == summary.get('count')
      and body.get('reward') == summary.get('reward'),
      f"claim_all count/reward = resumo ({body.get('count')}/"
      f"{summary.get('count')}, {body.get('reward')}/"
      f"{summary.get('reward')})")
limiter._requests.clear()
r = lend.post('/missions/claim_all', json={})
body = r.get_json()
check(body.get('reward') == 0 and body.get('pentacoins_granted') == 0
      and body.get('pentacoins') == 7,
      f'claim_all vazio: saldo pentacoin segue no payload ({body})')

# Resumo com so diaria pronta (P2-4): botao nao pode mentir.
dia = register('dia7', coins=1000)
sql("UPDATE users SET rating = 400 WHERE username = 'dia7'")
_key, _event, _target, _reward = daily_definitions()[0]
sql("INSERT INTO daily_missions (username, day, mission_key, progress, "
    "claimed) VALUES ('dia7', ?, ?, ?, 0)",
    (server_today().isoformat(), _key, _target))
limiter._requests.clear()
badge = dia.get('/missions?badge=1').get_json()['claimable']
limiter._requests.clear()
summary = dia.get('/missions').get_json().get('claim_all_summary') or {}
check(summary.get('daily_count') == 1 and summary.get('count') == badge
      and summary.get('reward', 0) >= _reward,
      f'resumo so-diaria: daily 1, count=badge ({summary}, badge {badge})')
limiter._requests.clear()
body = dia.post('/missions/claim_all', json={}).get_json()
check(body.get('count') == summary.get('count')
      and body.get('reward') == summary.get('reward')
      and body.get('daily_count') == 1
      and 'pentacoins' in body,
      f"claim_all so-diaria = resumo ({body})")

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
