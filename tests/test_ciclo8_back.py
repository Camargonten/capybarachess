"""Ciclo 8 back: Bermuda CAST BIGINT (P0 Postgres) + varredura
desafios/amigos, overview do painel interno, cache Bermuda
reset/exclusao+recriacao, busca #id com bloqueio, Reportar Bug
_text_field, teto diario de Estudos distinguivel, promo
admin_only no lockout.

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo8back.db python3 tests/test_ciclo8_back.py
Bateria Postgres (mesmas expectativas exatas, banco descartavel):
    DATABASE_URL=postgresql://... python3 tests/test_ciclo8_back.py
(compra real desligada, sem producao/segredos)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo8back.db')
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
from core.db import get_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.security import limiter, promo_failures  # noqa: E402
import blueprints.user as user_mod  # noqa: E402
from blueprints.user import _study_puzzle_themes  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo8'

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


def register(name):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


def login(name):
    c = client()
    r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def scalar(statement, params=()):
    row = one(statement, params)
    return list(row.values())[0] if isinstance(row, dict) else row[0]


# --- 0. Fonte: CAST exatos, nenhum NULL nu em subquery -------------
_user_src = open(os.path.join(ROOT, 'blueprints', 'user.py'),
                 encoding='utf-8').read()
_social_src = open(os.path.join(ROOT, 'blueprints', 'social.py'),
                   encoding='utf-8').read()
check(_user_src.count('CAST(NULL AS BIGINT) AS') == 6,
      'Bermuda: exatamente 6 CAST(NULL AS BIGINT) pagina+meta')
check(_social_src.count('CAST(NULL AS BIGINT) AS') == 4,
      'social: exatamente 4 CAST BIGINT (user_id desafios; '
      'id/rating/online amigos)')
_bare = re.findall(r'(?<!CAST\()NULL AS \w+',
                   _user_src + _social_src)
check(_bare == ['NULL AS mine_id', 'NULL AS mine_rating',
                'NULL AS mine_cast', 'NULL AS ahead'],
      f'unico NULL nu restante e o UNION direto do ranking '
      f'online (provado no PG): {_bare}')

# --- 1. Overview do painel interno ---------------------------------
adm = register('adm8')
sql("UPDATE users SET is_admin = 1 WHERE username = 'adm8'")
# Mescla 344 (342): legado so dono/equipe ativa, is_admin solto nao entra.
sql("INSERT INTO admin_users (username, password_hash, role, "
    "daily_gift_limit, is_active) VALUES ('adm8', 'x', 'admin', 25000, 1)")
plain = register('plain8')
# Fixture exata: 1 abort recente + 1 antigo; missoes resgatadas
# 41 (10) x2 contas, 42 so concluida (15, fora), 9999 desconhecida
# (0); 2 denuncias de mensagem.
sql("INSERT INTO game_aborts (game_id, username) "
    "VALUES ('abort8a', 'adm8')")
sql("INSERT INTO game_aborts (game_id, username, aborted_at) "
    "VALUES ('abort8b', 'adm8', '2000-01-01 00:00:00')")
for _u, _m, _done, _claimed in (('adm8', 41, 1, 1),
                                ('plain8', 41, 1, 1),
                                ('adm8', 42, 1, 0),
                                ('adm8', 9999, 1, 1)):
    sql("INSERT INTO missions (username, mission_id, progress, "
        "completed, claimed) VALUES (?, ?, 1, ?, ?)",
        (_u, _m, _done, _claimed))
for _mid in (8101, 8102):
    sql("INSERT INTO message_reports (message_id, reporter, "
        "reported_user, content_snapshot, reason) "
        "VALUES (?, 'plain8', 'adm8', 'x', 'spam')", (_mid,))
r = adm.get('/admin/api/overview')
check(r.status_code == 200, f'overview admin 200 ({r.status_code})')
ov = r.get_json() or {}
check(ov.get('games', {}).get('aborts_24h') == 1,
      f"aborts_24h == 1 via aborted_at "
      f"({ov.get('games', {}).get('aborts_24h')})")
check(ov.get('economy', {}).get('coins_from_missions') == 20,
      f"coins_from_missions == 20 (41 resgatada x2; 42 so "
      f"concluida e 9999 fora) "
      f"({ov.get('economy', {}).get('coins_from_missions')})")
check(ov.get('reports', {}).get('message_reports_total') == 2
      and ov.get('reports', {}).get('message_reports_pending') == 2,
      f"message_reports total/pending == 2/2 sem coluna status "
      f"({ov.get('reports')})")
check(ov.get('users', {}).get('total') == 2
      and ov.get('users', {}).get('admins') == 1,
      f"overview users total/admins == 2/1 ({ov.get('users')})")
r = plain.get('/admin/api/overview')
check(r.status_code == 403, f'overview nao-admin 403 ({r.status_code})')
r = client().get('/admin/api/overview')
check(r.status_code == 401, f'overview anonimo 401 ({r.status_code})')
r = adm.get('/admin/api/users')
check(r.status_code == 200
      and (r.get_json() or {}).get('total_matched') == 2,
      f'admin users 200 total 2 ({r.status_code})')
r = adm.get('/admin/api/bugs')
check(r.status_code == 200
      and (r.get_json() or {}).get('total') == 0,
      f'admin bugs 200 total 0 ({r.status_code})')

# --- 2. Bermuda: legado x paginado identicos ------------------------
berm = register('berm8')
limiter._requests.clear()
legacy = berm.get('/classic/ranking?mode=blitz').get_json()
check(legacy['bots_total'] == 711 and len(legacy['bots']) == 711,
      f"legado bots_total/len == 711 ({legacy['bots_total']})")
check(legacy['players_total'] == 3
      and [p['username'] for p in legacy['players']]
      == ['adm8', 'plain8', 'berm8'],
      f"legado jogadores 3 na ordem id "
      f"({[p['username'] for p in legacy['players']]})")
check(legacy['player']['players_rank'] == 3
      and legacy['player']['players_total'] == 3,
      f"meta jogadores rank/total == 3/3 ({legacy['player']})")
r, _n, _queries = counted(lambda: berm.get(
    '/classic/ranking?mode=blitz&bots_offset=60&bots_limit=60'
    '&players_offset=1&players_limit=1'))
page = r.get_json()
check(page['bots'] == legacy['bots'][60:120]
      and page['bots_total'] == 711,
      'paginado bots[60:120] identico ao legado, total 711')
check(page['players'] == legacy['players'][1:2]
      and page['players_total'] == 3
      and page['player']['players_rank'] == 3,
      'paginado jogador[1:2] identico, meta rank 3 total 3')
_bots_q = [q for q in _queries if '_bots_page' in q]
_players_q = [q for q in _queries if '_page' in q
              and 'players_rank' in q]
if os.environ.get('DATABASE_URL'):
    # Postgres: sem trace callback; a prova e a execucao real
    # acima (legado/paginado/alem do fim com os mesmos valores).
    check(_bots_q == [] and _players_q == [],
          'PG: execucao real do Bermuda (sem trace SQLite)')
    check(_user_src.count('CAST(NULL AS BIGINT) AS') == 6,
          'PG: fonte segue com os 6 CAST BIGINT')
else:
    check(len(_bots_q) == 1
          and translate_sql(_bots_q[0]).sql.count(
              'CAST(NULL AS BIGINT)') == 4
          and '?' not in translate_sql(_bots_q[0]).sql,
          'SQL bots pagina: 4 CAST BIGINT, traduz sem ? residual')
    check(len(_players_q) == 1
          and translate_sql(_players_q[0]).sql.count(
              'CAST(NULL AS BIGINT)') == 2
          and '?' not in translate_sql(_players_q[0]).sql,
          'SQL jogadores pagina: 2 CAST BIGINT, traduz sem ?')
limiter._requests.clear()
beyond = berm.get('/classic/ranking?mode=rapid&bots_offset=10000'
                  '&bots_limit=60&players_offset=10000'
                  '&players_limit=20').get_json()
check(beyond['bots'] == [] and beyond['bots_total'] == 711
      and beyond['players'] == [] and beyond['players_total'] == 3,
      f"alem do fim: pagina vazia, meta 711/3 ({beyond['bots_total']}"
      f"/{beyond['players_total']})")

# --- 3. Cache Bermuda: reset e exclusao+recriacao -------------------
cache_c = register('cache8')
for _ in range(2):
    limiter._requests.clear()
    d = cache_c.get('/classic/ranking?mode=blitz').get_json()
check(d['bots_total'] == 711
      and 'cache8' in user_mod._CLASSIC_PROFILE_OK_CACHE,
      'cache gravado apos 2o ranking (bots_total 711)')
_r, n_sql, _q = counted(
    lambda: user_mod.ensure_classic_profile('cache8'))
check(n_sql == 0, f'fast-path do cache segue 0 SQL ({n_sql})')
limiter._requests.clear()
r = cache_c.post('/account/reset', json={
    'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(r.status_code == 200, f'reset cache8 200 ({r.status_code})')
check('cache8' not in user_mod._CLASSIC_PROFILE_OK_CACHE
      and all(k[0] != 'cache8'
              for k in user_mod._CLASSIC_SIM_PEEK_CACHE),
      'reset invalida os dois caches do nick')
cache_c = login('cache8')
limiter._requests.clear()
d = cache_c.get('/classic/ranking?mode=blitz').get_json()
check(d['bots_total'] == 711,
      f"ranking pos-reset bots_total 711 ({d['bots_total']})")
limiter._requests.clear()
r = cache_c.post('/classic/matchmake', json={'mode': 'blitz'})
check(r.status_code == 200,
      f'matchmake pos-reset 200 ({r.status_code})')

del_c = register('del8')
for _ in range(2):
    limiter._requests.clear()
    d = del_c.get('/classic/ranking?mode=blitz').get_json()
check(d['bots_total'] == 711
      and 'del8' in user_mod._CLASSIC_PROFILE_OK_CACHE,
      'cache gravado p/ del8 (bots_total 711)')
limiter._requests.clear()
r = del_c.post('/account/delete', json={
    'confirmation': 'del8', 'password': PW})
check(r.status_code == 200, f'exclusao del8 200 ({r.status_code})')
check('del8' not in user_mod._CLASSIC_PROFILE_OK_CACHE,
      'exclusao invalida o cache do nick')
del_c = register('Del8')  # recria, caixa diferente
limiter._requests.clear()
d = del_c.get('/classic/ranking?mode=blitz').get_json()
check(d['bots_total'] == 711,
      f"ranking conta recriada bots_total 711 ({d['bots_total']})")
limiter._requests.clear()
r = del_c.post('/classic/matchmake', json={'mode': 'blitz'})
check(r.status_code == 200,
      f'matchmake conta recriada 200 ({r.status_code})')

# --- 4. Busca #id/numerica respeita bloqueio ------------------------
bob = register('bob8x')
ana = register('ana8')
carol = register('carol8')
bob_id = scalar("SELECT id FROM users WHERE username = 'bob8x'")
sql("INSERT INTO user_blocks (blocker, blocked) "
    "VALUES ('bob8x', 'ana8')")
for _q in ('bob8x', f'#{bob_id}', str(bob_id).zfill(2)):
    limiter._requests.clear()
    got = ana.get('/users/search', query_string={'query': _q}).get_json()
    check(got == {'users': []},
          f'bloqueada busca {_q!r} vazia ({got})')
limiter._requests.clear()
got = carol.get('/users/search',
                query_string={'query': f'#{bob_id}'}).get_json()
check([u['username'] for u in got['users']] == ['bob8x'],
      f"sem bloqueio busca #{bob_id} acha bob8x ({got})")

# --- 5. Amigos/desafios fundidos (CAST da varredura) ----------------
dave = register('dave8')
erin = register('erin8')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('carol8', 'dave8', 'accepted')")
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('erin8', 'carol8', 'pending')")
limiter._requests.clear()
got = carol.get('/friends').get_json()
check(got['friends'] == ['dave8'] and got['incoming'] == ['erin8'],
      f"amigos [dave8] pedidos [erin8] ({got['friends']}/"
      f"{got['incoming']})")
sql("INSERT INTO direct_challenges (sender, recipient, "
    "time_control, status) VALUES ('dave8', 'carol8', '180,2', "
    "'pending')")
sql("INSERT INTO direct_challenges (sender, recipient, "
    "time_control, status) VALUES ('carol8', 'erin8', '180,2', "
    "'pending')")
limiter._requests.clear()
got = carol.get('/challenges/direct').get_json()
check([c['sender'] for c in got['incoming']] == ['dave8']
      and [c['recipient'] for c in got['outgoing']] == ['erin8'],
      f"desafios entrada [dave8] saida [erin8] ({got})")

# --- 6. Reportar Bug: tipo errado nao grava repr --------------------
bugs_before = scalar("SELECT COUNT(*) FROM bug_reports")
for _payload, _label in (
        ({'title': ['x', 'y', 'z'], 'description': {'a': 1}},
         'titulo lista + descricao dict'),
        ({'title': 'titulo valido', 'description': ['x']},
         'descricao lista'),
        ({'title': 12345, 'description': 'descricao valida'},
         'titulo numero')):
    limiter._requests.clear()
    r = ana.post('/bug-reports', json=_payload)
    check(r.status_code == 400,
          f'bug {_label} 400 ({r.status_code})')
check(scalar("SELECT COUNT(*) FROM bug_reports") == bugs_before,
      f'nada gravado dos tipos errados ({bugs_before})')
limiter._requests.clear()
r = ana.post('/bug-reports', json={
    'title': 'titulo valido', 'description': 'descricao valida',
    'category': ['ui'], 'severity': {'s': 1},
    'page_context': ['x'], 'app_version': {'v': 1}})
# Mescla 344 (343 estrito): campo textual com tipo errado e 400
# ('Campos do relatório devem ser texto.'), nada gravado sem repr.
check(r.status_code == 400
      and (r.get_json() or {}).get('error')
      == 'Campos do relatório devem ser texto.',
      f'bug valido c/ opcionais errados 400 ({r.status_code})')
check(scalar("SELECT COUNT(*) FROM bug_reports") == bugs_before,
      f'nada gravado dos opcionais errados ({bugs_before})')
limiter._requests.clear()
r = ana.post('/bug-reports', json={
    'title': 'titulo valido', 'description': 'descricao valida'})
check(r.status_code == 201, f'bug valido 201 ({r.status_code})')
bug_id = r.get_json()['id']
row = one("SELECT category, severity, page_context, app_version, "
          "title FROM bug_reports WHERE id = ?", (bug_id,))
check((row['category'], row['severity'], row['page_context'],
       row['title']) == ('bug', 'medium', '', 'titulo valido')
      and row['app_version'] not in ('', "{'v': 1}"),
      f'padroes bug/medium/sem repr ({dict(row)})')
limiter._requests.clear()
r = adm.post(f'/admin/api/bugs/{bug_id}/status',
             json={'status': ['resolved'], 'admin_notes': 'ok'})
check(r.status_code == 400,
      f'status lista 400 ({r.status_code})')
limiter._requests.clear()
r = adm.post(f'/admin/api/bugs/{bug_id}/status',
             json={'status': 'resolved',
                   'admin_notes': {'n': 1}})
row = one("SELECT status, admin_notes FROM bug_reports "
          "WHERE id = ?", (bug_id,))
# Mescla 344 (343 estrito): notas com tipo errado = 400, nada grava.
check(r.status_code == 400 and row['status'] == 'open'
      and row['admin_notes'] == '',
      f'notas dict 400 sem gravar ({r.status_code}, {dict(row)})')
limiter._requests.clear()
r = adm.post(f'/admin/api/bugs/{bug_id}/status',
             json={'status': 'resolved', 'admin_notes': 'ok'})
row = one("SELECT status, admin_notes FROM bug_reports "
          "WHERE id = ?", (bug_id,))
check(r.status_code == 200 and row['status'] == 'resolved'
      and row['admin_notes'] == 'ok',
      f'status+notas texto gravam ({dict(row)})')

# --- 7. Estudos: teto diario distinguivel ---------------------------
puzzle_ids = sorted(_study_puzzle_themes())
stu = register('stu8')
with get_db() as conn:
    conn.executemany(
        "INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('stu8', ?, 'attack')",
        [(f'seed8_{i}',) for i in range(350)])
limiter._requests.clear()
r = stu.post('/studies/progress',
             json={'solved_ids': puzzle_ids[:100]})
body = r.get_json() or {}
check(r.status_code == 400
      and body.get('code') == 'study_daily_limit'
      and body.get('remaining') == 50
      and body.get('fast_remaining') == 150
      and body.get('error') == 'Progresso de Estudos inválido.'
      and body.get('success') is False,
      f'350+100: 400 code/remaining 50/fast 150 ({body})')
check(scalar("SELECT COUNT(*) FROM study_solved "
             "WHERE username = 'stu8'") == 350,
      'lote recusado inteiro: nada gravado (350)')
limiter._requests.clear()
r = stu.post('/studies/progress',
             json={'solved_ids': puzzle_ids[:50]})
check(r.status_code == 200
      and scalar("SELECT COUNT(*) FROM study_solved "
                 "WHERE username = 'stu8'") == 400,
      f're-fatia de 50 entra, total 400 ({r.status_code})')
limiter._requests.clear()
r = stu.post('/studies/progress',
             json={'solved_ids': [puzzle_ids[50]]})
body = r.get_json() or {}
check(r.status_code == 400
      and body.get('code') == 'study_daily_limit'
      and body.get('remaining') == 0
      and body.get('fast_remaining') == 150,
      f'teto cheio: remaining 0 ({body})')
limiter._requests.clear()
r = stu.post('/studies/progress', json={'solved_ids': 'nao-lista'})
check(r.status_code == 400
      and r.get_json() == {'error': 'Progresso de Estudos inválido.'},
      f'payload invalido segue generico sem code ({r.get_json()})')

stuf = register('stuf8')
with get_db() as conn:
    conn.executemany(
        "INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('stuf8', ?, 'study_fast')",
        [(f'seedf8_{i}:fast',) for i in range(140)])
limiter._requests.clear()
r = stuf.post('/studies/progress', json={
    'solved_ids': puzzle_ids[:20], 'fast_ids': puzzle_ids[:20]})
body = r.get_json() or {}
check(r.status_code == 400
      and body.get('code') == 'study_daily_limit'
      and body.get('remaining') == 260
      and body.get('fast_remaining') == 10,
      f'140 fast + 20/20: remaining 260 fast_remaining 10 ({body})')
check(scalar("SELECT COUNT(*) FROM study_solved "
             "WHERE username = 'stuf8'") == 140,
      'fast estourado nao grava nem os solved (140)')
limiter._requests.clear()
r = stuf.post('/studies/progress',
              json={'solved_ids': puzzle_ids[:20]})
check(r.status_code == 200,
      f'sem fast os 20 solved entram ({r.status_code})')
limiter._requests.clear()
r = stuf.post('/studies/progress', json={
    'solved_ids': puzzle_ids[:10], 'fast_ids': puzzle_ids[:10]})
check(r.status_code == 200,
      f'10 fast restantes entram ({r.status_code})')
limiter._requests.clear()
r = stuf.post('/studies/progress', json={
    'solved_ids': [puzzle_ids[10]], 'fast_ids': [puzzle_ids[10]]})
body = r.get_json() or {}
check(r.status_code == 400
      and body.get('remaining') == 230
      and body.get('fast_remaining') == 0,
      f'fast cheio: remaining 230 fast_remaining 0 ({body})')

# --- 8. Promo admin_only/tipo desconhecido no lockout ---------------
_orig_find = user_mod.find_promo_code


def _fake_find(code):
    if code == 'adm8x':
        return ('hash8adm', {'admin_only': True, 'type': 'coins'})
    if code == 'tipo8x':
        return ('hash8tipo', {'admin_only': False, 'type': 'zzz'})
    return _orig_find(code)


user_mod.find_promo_code = _fake_find
try:
    for _code in ('adm8x', 'tipo8x'):
        promo_failures._requests.clear()
        codes = []
        for _ in range(11):
            limiter._requests.clear()
            codes.append(plain.post(
                '/redeem_promo', json={'code': _code}).status_code)
        check(codes == [400] * 10 + [429],
              f'promo {_code}: 10x400 depois 429 lockout ({codes})')
finally:
    user_mod.find_promo_code = _orig_find
    promo_failures._requests.clear()

# --- 9. Compra real segue desligada ---------------------------------
limiter._requests.clear()
r = plain.post('/shop/packs/penta_110/checkout', json={})
check(r.status_code == 503,
      f'checkout real desligado 503 ({r.status_code})')

print()
if errors:
    print(f'{len(errors)} FALHA(S) de {_checks[0]} checks')
    sys.exit(1)
print(f'TODOS OK ({_checks[0]} checks)')
