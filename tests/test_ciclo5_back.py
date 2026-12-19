"""Ciclo 5 back: Bermuda paginado no SQL, records de clube no patch,
fila cruzada pela classe jogada + confirmacao p/ resignar PvP ativo,
presente premium/dual (moeda+nome) e marcador Acesso: no admin.py.

DATABASE_PATH=/tmp/ciclo5back.db /tmp/capybara-qa-venv/bin/python \
    tests/test_ciclo5_back.py
(banco descartavel; compra real desligada, sem producao/segredos)
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo5back.db')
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
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo5'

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
    sql("UPDATE users SET avatar_hash = '0', coins = ?, pentacoins = ?, "
        "google_sub = 'g-' || username WHERE username = ?",
        (coins, penta, name))
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


sql("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")

# --- 1. Bermuda paginado: pagina+agregado 1 SQL, legado intacto ----
berm = register('berm5')
legacy = berm.get('/classic/ranking?mode=blitz').get_json()
check(len(legacy['bots']) == 711 and legacy['bots_total'] == 711,
      f"legado 711 bots ({len(legacy['bots'])})")
legacy_bytes = json.dumps(legacy, sort_keys=True)
for offset, limit in ((0, 60), (59, 1), (60, 37), (650, 60), (700, 100),
                      (710, 60), (711, 60), (10000, 60)):
    page = berm.get(
        f'/classic/ranking?mode=blitz&bots_offset={offset}'
        f'&bots_limit={limit}&players_offset=0&players_limit=5'
    ).get_json()
    check(page['bots'] == legacy['bots'][offset:offset + limit]
          and page['bots_total'] == 711
          and page['player']['rank'] == legacy['player']['rank']
          and page['player']['rating'] == legacy['player']['rating'],
          f'pagina offset={offset} limit={limit} = fatia do legado '
          f"(total {page['bots_total']}, rank {page['player']['rank']})")
# Empate de rating com o jogador: rank antes dos empatados.
sql("UPDATE classic_profiles SET rating = 1500 "
    "WHERE username = 'berm5' AND mode = 'blitz'")
sql("UPDATE classic_bots SET rating = 1500 WHERE username = 'berm5' "
    "AND mode = 'blitz' AND bot_number IN (1, 2, 3)")
tie_legacy = berm.get('/classic/ranking?mode=blitz').get_json()
tie_page = berm.get('/classic/ranking?mode=blitz&bots_offset=0'
                    '&bots_limit=60').get_json()
check(tie_page['player']['rank'] == tie_legacy['player']['rank']
      and tie_page['bots'] == tie_legacy['bots'][:60],
      'empate com jogador: rank/pagina iguais ao legado')
# SQL contado: pagina 2 quente = 4 (1 auth + 3 rota), sem ler 711.
berm.get('/classic/ranking?mode=blitz&bots_offset=60&bots_limit=60')
r, n_sql, queries = counted(
    lambda: berm.get('/classic/ranking?mode=blitz&bots_offset=60'
                     '&bots_limit=60&players_offset=0&players_limit=5'))
check(n_sql == 4, f'Bermuda paginado quente 4 SQL (veio {n_sql})')
check(any('LIMIT' in q and 'UNION ALL' in q and 'classic_bots' in q
          for q in queries),
      'pagina de bots vem de LIMIT/OFFSET UNION ALL agregado')
from core.db_postgres import translate_sql  # noqa: E402
_bot_sql = next(q for q in queries if 'classic_bots' in q)
_translated = translate_sql(_bot_sql).sql
check('?' not in _translated and 'LIMIT' in _translated,
      'SQL Bermuda traduz p/ Postgres (sem ? vazado)')
# Idioma da whitelist na pagina = legado no mesmo idioma.
for lang in ('en', 'es', 'fr', 'ru'):
    leg = berm.get(
        f'/classic/ranking?mode=blitz&language={lang}').get_json()
    pag = berm.get(
        f'/classic/ranking?mode=blitz&language={lang}'
        '&bots_offset=10&bots_limit=10').get_json()
    check(pag['bots'] == leg['bots'][10:20], f'idioma {lang} na pagina')
# Sujeira/gemea: fallback caminho completo, igual ao legado.
sql("UPDATE classic_bots SET rating = 'lixo' WHERE username = 'berm5' "
    "AND mode = 'blitz' AND bot_number = 5")
sql("INSERT INTO classic_bots (username, bot_number, mode, name_pt, "
    "name_en, name_es, name_fr, rating, style) SELECT username, "
    "CAST(bot_number AS BLOB), mode, name_pt, name_en, name_es, "
    "name_fr, 2900, style FROM classic_bots WHERE username = 'berm5' "
    "AND mode = 'blitz' AND bot_number = 7")
dirty_legacy = berm.get('/classic/ranking?mode=blitz').get_json()
dirty_page = berm.get('/classic/ranking?mode=blitz&bots_offset=0'
                      '&bots_limit=60').get_json()
check(dirty_page['bots'] == dirty_legacy['bots'][:60]
      and dirty_page['bots_total'] == dirty_legacy['bots_total']
      and dirty_page['player']['rank'] == dirty_legacy['player']['rank'],
      'gemea BLOB + rating lixo: fallback = legado (sem duplicar)')
check(len({b['number'] for b in dirty_page['bots']})
      == len(dirty_page['bots']), 'pagina suja sem bot duplicado')
# Legado byte-identico apos as paginadas (mesmo estado limpo de novo).
sql("DELETE FROM classic_bots WHERE username = 'berm5' AND mode = 'blitz' "
    "AND typeof(bot_number) = 'blob'")
sql("UPDATE classic_bots SET rating = 400 WHERE username = 'berm5' "
    "AND mode = 'blitz' AND bot_number IN (1, 2, 3, 5)")
# (ratings 1/2/3/5 mudaram de proposito; so confere forma do legado)
leg2 = berm.get('/classic/ranking?mode=blitz').get_json()
check(len(leg2['bots']) == 711 and leg2['bots_offset'] == 0
      and leg2['bots_limit'] == 711, 'legado segue escada inteira')
# Rating real/gigante tambem cai no fallback exato.
sql("UPDATE classic_bots SET rating = 1500.9 WHERE username = 'berm5' "
    "AND mode = 'blitz' AND bot_number = 9")
sql("UPDATE classic_bots SET rating = 10000000000000000 "
    "WHERE username = 'berm5' AND mode = 'blitz' AND bot_number = 10")
dirty2_legacy = berm.get('/classic/ranking?mode=blitz').get_json()
dirty2_page = berm.get('/classic/ranking?mode=blitz&bots_offset=0'
                       '&bots_limit=60').get_json()
check(dirty2_page['bots'] == dirty2_legacy['bots'][:60]
      and dirty2_page['player']['rank']
      == dirty2_legacy['player']['rank'],
      'rating real/gigante: fallback = legado')
# Sem bots (pagina 2 nao semeia): meta segura total 0/rank 1.
sql("DELETE FROM classic_bots WHERE username = 'berm5' "
    "AND mode = 'rapid'")
empty = berm.get('/classic/ranking?mode=rapid&bots_offset=60'
                 '&bots_limit=60').get_json()
check(empty['bots'] == [] and empty['bots_total'] == 0
      and empty['player']['rank'] == 1,
      f"pagina vazia sem bots: total/rank do meta ({empty['player']})")

# --- 2. Records de clube: parcial doar/check-in, completo kick/join -
ana = register('ana5')
bob = register('bob5')
carol = register('carol5')
sql("UPDATE users SET rating = 900 WHERE username = 'ana5'")
sql("UPDATE users SET rating = 500 WHERE username = 'bob5'")
sql("UPDATE users SET rating = 2000 WHERE username = 'carol5'")
sql("INSERT INTO clubs (name, leader, privacy, member_count, founder) "
    "VALUES ('Clube C5', 'ana5', 'public', 2, 'ana5')")
club_id = one("SELECT id FROM clubs WHERE name = 'Clube C5'")['id']
sql("INSERT INTO club_members (club_id, username, role, checkins, "
    "donated) VALUES (?, 'ana5', 'leader', 3, 1000), "
    "(?, 'bob5', 'member', 1, 0)", (club_id, club_id))


def detail_records(c):
    d = c.get(f'/clubs/{club_id}?members_limit=50').get_json()
    return d['extra']['records']


before = detail_records(ana)
check(before['top_donor'] == 'ana5'
      and before['most_checkins'] == 'ana5', f'records antes ({before})')
r = bob.post(f'/clubs/{club_id}/donate', json={'amount': 5000})
donate = r.get_json()
check(r.status_code == 200 and donate.get('records', {}).get('top_donor')
      == 'bob5', f'doar devolve records.top_donor novo ({donate})')
check(donate.get('records', {}).get('top_donor')
      == detail_records(ana)['top_donor']
      and donate.get('records', {}).get('top_donor_display_name')
      == detail_records(ana)['top_donor_display_name'],
      'records parcial doar = detalhe recarregado')
# Check-in cruzando: bob 1 -> 2,3,4 (um por dia: mexe no historico).
for _day in range(3):
    sql("DELETE FROM club_events WHERE club_id = ? AND actor = 'bob5' "
        "AND kind = 'checkin'", (club_id,))
    sql("DELETE FROM server_state WHERE key LIKE '%checkin%'")
    with get_db() as conn:
        conn.execute(
            "DELETE FROM club_xp_ledger WHERE club_id = ? "
            "AND CAST(kind AS TEXT) = 'checkin'", (club_id,)) \
            if one("SELECT name FROM sqlite_master WHERE type='table' "
                   "AND name='club_xp_ledger'") else None
    sql("UPDATE club_members SET last_checkin = NULL WHERE club_id = ? "
        "AND username = 'bob5'", (club_id,))
    r = bob.post(f'/clubs/{club_id}/checkin', json={})
    checkin = r.get_json()
check(r.status_code == 200
      and checkin.get('records', {}).get('most_checkins') == 'bob5',
      f'check-in devolve records.most_checkins novo ({checkin})')
check(checkin.get('records', {}).get('most_checkins')
      == detail_records(ana)['most_checkins'],
      'records parcial check-in = detalhe recarregado')
# Empate de donated: desempate cargo/rating/username igual ao detalhe.
sql("UPDATE club_members SET donated = 5000 WHERE club_id = ? "
    "AND username = 'ana5'", (club_id,))
r = bob.post(f'/clubs/{club_id}/donate', json={'amount': 1})
# bob 5001 > ana 5000; volta ao empate exato e doa de novo p/ ler holder
sql("UPDATE club_members SET donated = 5001 WHERE club_id = ? "
    "AND username = 'ana5'", (club_id,))
r = ana.post(f'/clubs/{club_id}/donate', json={'amount': 1})
tie_donate = r.get_json()
check(tie_donate.get('records', {}).get('top_donor')
      == detail_records(ana)['top_donor'] == 'ana5',
      f'empate donated: lider vence igual ao detalhe ({tie_donate})')
# Kick do detentor: records completo = reload.
r = ana.post(f'/clubs/{club_id}/members/kick',
             json={'username': 'bob5', 'ban': False})
kick = r.get_json()
check(r.status_code == 200 and kick.get('records') == detail_records(ana),
      f'kick devolve records completo = reload ({kick.get("records")})')
check(kick.get('records', {}).get('top_donor') == 'ana5',
      'expulso nao segue top_donor no patch')
# Aprovar pedido rating alto: records completo = reload.
sql("INSERT INTO club_join_requests (club_id, username, status) "
    "VALUES (?, 'carol5', 'pending')", (club_id,))
r = ana.post(f'/clubs/{club_id}/join_requests/respond',
             json={'username': 'carol5', 'accept': True})
join = r.get_json()
check(r.status_code == 200 and join.get('records') == detail_records(ana),
      f'aprovar pedido devolve records completo = reload '
      f'({join.get("records")})')
check(join.get('records', {}).get('best_rating') == 2000,
      'best_rating acompanha entrada no patch')
# SQL dos helpers: parcial 1, completo 3 (membros + stats 2).
import blueprints.social as social_mod  # noqa: E402
with get_db() as conn:
    _stats['sql'] = 0
    holder = social_mod._club_record_holder(conn, club_id, 'donated') \
        if hasattr(social_mod, '_club_record_holder') else (None, None)
    n_holder = _stats['sql']
check(n_holder == 1 and holder[0] == 'ana5',
      f'holder parcial 1 SQL ({n_holder}, {holder})')
with get_db() as conn:
    _stats['sql'] = 0
    full = social_mod._club_records(conn, club_id) \
        if hasattr(social_mod, '_club_records') else None
    n_full = _stats['sql']
check(n_full == 3 and full == detail_records(ana),
      f'records completo 3 SQL e = detalhe ({n_full})')
# Gemea BLOB do detentor: holder mescla igual ao detalhe.
sql("INSERT INTO club_members (club_id, username, role, checkins, "
    "donated) VALUES (?, CAST('ana5' AS BLOB), 'member', 99, 9999)",
    (club_id,))
with get_db() as conn:
    twin_holder = social_mod._club_record_holder(conn, club_id, 'donated')
check(twin_holder[0] == 'ana5'
      and detail_records(ana)['top_donor'] == 'ana5',
      f'gemea BLOB: holder = detalhe ({twin_holder})')
sql("DELETE FROM club_members WHERE club_id = ? "
    "AND typeof(username) = 'blob'", (club_id,))
# Visitante: records sem nomes (refatoracao nao vaza interno).
vis5 = register('vis5')
vis_records = detail_records(vis5)
check(vis_records['top_donor'] is None
      and vis_records['most_games'] is None
      and vis_records['best_rating'] == 2000,
      f'visitante records sem nomes ({vis_records})')

# --- 3. Fila cruzada pela classe jogada + confirmacao PvP ativo ----
def queue_user(name, profiles, mirror):
    c = register(name)
    sql("UPDATE users SET rating = ? WHERE username = ?", (mirror, name))
    for mode, rating in profiles.items():
        sql("INSERT INTO online_profiles (username, mode, rating) "
            "VALUES (?, ?, ?)", (name, mode, rating))
    return c


def join(c, tc):
    r = c.post('/matchmaking/ranked/join', json={
        'time_control': tc, 'min_offset': -100, 'max_offset': 100,
        'allow_other_time_control': True})
    assert r.status_code == 200, (tc, r.status_code, r.get_json())
    return r.get_json()


def age_queue(name, seconds):
    sql("UPDATE ranked_queue SET queued_at = datetime('now', ?), "
        "heartbeat_at = CURRENT_TIMESTAMP WHERE username = ?",
        (f'-{seconds} seconds', name))
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, CURRENT_TIMESTAMP) ON CONFLICT(username) "
        "DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP", (name,))


# Sonda: A bullet2000/rapid400 x B rapid2000, +-100, cruzado consentido.
qa = queue_user('qa5', {'bullet': 2000, 'rapid': 400}, 2000)
qb = queue_user('qb5', {'rapid': 2000, 'bullet': 2000}, 2000)
join(qb, '600,0')
join(qa, '60,0')
age_queue('qb5', 60)   # B espera mais: ritmo jogado seria rapid
age_queue('qa5', 30)
r = qa.get('/matchmaking/ranked/status')
check(r.get_json().get('status') == 'waiting',
      f'cruzado rapid 400x2000 fora da faixa nao pareia ({r.get_json()})')
check(one("SELECT 1 FROM games WHERE white_user IN ('qa5','qb5') "
          "OR black_user IN ('qa5','qb5')") is None,
      'nenhuma partida criada no cruzado fora da faixa')
sql("DELETE FROM ranked_queue WHERE username IN ('qa5', 'qb5')")
# Positivo: C bullet400/rapid2000 x D rapid2000 -> rapid 2000x2000 pareia.
qc = queue_user('qc5', {'bullet': 400, 'rapid': 2000}, 400)
qd = queue_user('qd5', {'rapid': 2000}, 2000)
join(qd, '600,0')
join(qc, '60,0')
age_queue('qd5', 60)
age_queue('qc5', 30)
r = qc.get('/matchmaking/ranked/status')
body = r.get_json()
game = one("SELECT time_initial, status FROM games WHERE id = ?",
           (body.get('game_id') or '',))
check(body.get('status') == 'matched' and game
      and game['time_initial'] == 600 and game['status'] == 'active',
      f'cruzado valido na classe jogada pareia rapid ({body}, {game})')
sql("DELETE FROM ranked_queue WHERE username IN ('qc5', 'qd5')")
sql("UPDATE games SET status = 'aborted', winner = 'aborted' "
    "WHERE white_user IN ('qc5','qd5') OR black_user IN ('qc5','qd5')")
# Variante: quem polla esperou mais (ritmo jogado = o dele, rapid).
qe = queue_user('qe5', {'rapid': 400, 'bullet': 2000}, 400)
qf = queue_user('qf5', {'bullet': 2000, 'rapid': 2000}, 2000)
join(qf, '60,0')
join(qe, '600,0')
age_queue('qe5', 60)
age_queue('qf5', 30)
r = qe.get('/matchmaking/ranked/status')
check(r.get_json().get('status') == 'waiting',
      f'cruzado ritmo do poller rapid 400x2000 nao pareia '
      f'({r.get_json()})')
sql("DELETE FROM ranked_queue WHERE username IN ('qe5', 'qf5')")
# Ritmo exato segue pareando no join (sem cruzado).
qg = queue_user('qg5', {'blitz': 1500}, 1500)
qh = queue_user('qh5', {'blitz': 1550}, 1550)
join(qg, '180,2')
r = qh.post('/matchmaking/ranked/join', json={
    'time_control': '180,2', 'min_offset': -100, 'max_offset': 100})
check(r.get_json().get('status') == 'matched',
      f'exato pareia no join como sempre ({r.get_json()})')
sql("DELETE FROM ranked_queue WHERE username IN ('qg5', 'qh5')")
sql("UPDATE games SET status = 'aborted', winner = 'aborted' "
    "WHERE white_user IN ('qg5','qh5') OR black_user IN ('qg5','qh5')")

# Join nao resigna PvP ativo sem confirmacao explicita.
pa = queue_user('pa5', {'blitz': 1500}, 1500)
pb = queue_user('pb5', {'blitz': 1500}, 1500)
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, time_initial, time_increment, white_time, "
    "black_time, last_move_time, fen, history, turn, rated) VALUES "
    "('c5-pvp', 'pa5', 'pb5', 'pa5', 'pvp', 'active', 180, 2, 180, 180, "
    "?, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
    "'[\"e2e4\",\"e7e5\"]', 'w', 1)", (time.time(),))
for bad_confirm in (None, 'true', 1):
    payload = {'time_control': '180,2'}
    if bad_confirm is not None:
        payload['confirm_resign_active_pvp'] = bad_confirm
    r = pa.post('/matchmaking/ranked/join', json=payload)
    body = r.get_json() or {}
    check(r.status_code == 409
          and body.get('error_code')
          == 'active_pvp_confirmation_required'
          and body.get('requires_confirmation') is True
          and body.get('confirm_field') == 'confirm_resign_active_pvp',
          f'join com PvP ativo sem confirmacao ({bad_confirm!r}) '
          f'recusa tratavel 409 ({r.status_code}, {body})')
check(one("SELECT status FROM games WHERE id = 'c5-pvp'")['status']
      == 'active', 'PvP ativo intacto apos recusa')
check(one("SELECT 1 FROM ranked_queue WHERE username = 'pa5'") is None,
      'recusa nao entra na fila')
r = pa.post('/matchmaking/ranked/join', json={
    'time_control': '180,2', 'confirm_resign_active_pvp': True})
check(r.status_code == 200, f'join confirmado entra ({r.get_json()})')
row = one("SELECT status, winner FROM games WHERE id = 'c5-pvp'")
check(row['status'] == 'resigned' and row['winner'] == 'black',
      f'confirmado resigna como antes ({dict(row)})')
sql("DELETE FROM ranked_queue WHERE username = 'pa5'")
# Bot ativo aborta em silencio, sem confirmacao.
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, time_initial, time_increment, white_time, "
    "black_time, last_move_time, fen, history, turn, rated) VALUES "
    "('c5-bot', 'pa5', 'bot:x', 'pa5', 'bot', 'active', 180, 2, 180, "
    "180, ?, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
    "'[]', 'w', 0)", (time.time(),))
r = pa.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200
      and one("SELECT status FROM games WHERE id = 'c5-bot'")['status']
      == 'aborted', 'bot ativo segue abortando sem confirmacao')
sql("DELETE FROM ranked_queue WHERE username = 'pa5'")

# --- 4. Presente premium/dual: moeda certa + nome completo ---------
ga = register('ga5')
gb = register('gb5')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ga5', 'gb5', 'accepted')")
catalog = ga.get('/shop/catalog').get_json()
dual_items = {i['id']: i for i in catalog['items']}
dual_penta = {i['id']: i for i in catalog['penta_items']}
check(dual_items.get('frame_rio', {}).get('name')
      == 'Moldura Rio da Capivara'
      and dual_items.get('frame_rio', {}).get('prices')
      == {'camarcoins': 360, 'pentacoins': 4},
      f"catalogo dual nome completo + precos ({dual_items.get('frame_rio')})")
check(dual_penta.get('skin_cafe', {}).get('name')
      == 'Peças Café & Madeira'
      and dual_penta.get('skin_cafe', {}).get('prices')
      == {'camarcoins': 900, 'pentacoins': 10},
      f"catalogo penta dual idem ({dual_penta.get('skin_cafe')})")
check(dual_penta.get('banner_penta_aurora', {}).get('prices')
      == {'camarcoins': None, 'pentacoins': 8},
      'premium puro: so pentacoins no contrato')
before = one("SELECT coins, pentacoins FROM users WHERE username='ga5'")
r = ga.post('/gifts', json={'recipient': 'gb5', 'item_id': 'frame_rio',
                            'currency': 'camarcoins'})
gift = r.get_json() or {}
after = one("SELECT coins, pentacoins FROM users WHERE username='ga5'")
check(r.status_code == 200 and gift.get('currency') == 'camarcoins'
      and gift.get('total_charged') == 410 and gift.get('fee') == 50
      and gift.get('item_price') == 360
      and gift.get('item_name') == 'Moldura Rio da Capivara'
      and before['coins'] - after['coins'] == 410
      and after['pentacoins'] == before['pentacoins'],
      f'presente dual camarcoins cobra camar ({gift})')
r = ga.post('/gifts', json={'recipient': 'gb5', 'item_id': 'banner_rio',
                            'currency': 'pentacoins'})
gift = r.get_json() or {}
after2 = one("SELECT coins, pentacoins FROM users WHERE username='ga5'")
check(r.status_code == 200 and gift.get('currency') == 'pentacoins'
      and gift.get('total_charged') == 6 and gift.get('fee') == 1
      and gift.get('item_name') == 'Capa Rio da Capivara'
      and before['pentacoins'] - after2['pentacoins'] == 6
      and after2['coins'] == after['coins'],
      f'presente dual pentacoins cobra penta ({gift})')
r = ga.post('/gifts', json={'recipient': 'gb5',
                            'item_id': 'banner_penta_aurora',
                            'currency': 'camarcoins'})
check(r.status_code == 400, 'premium puro com camarcoins recusado')
r = ga.post('/gifts', json={'recipient': 'gb5',
                            'item_id': 'banner_penta_aurora',
                            'currency': 'pentacoins'})
gift = r.get_json() or {}
check(r.status_code == 200 and gift.get('currency') == 'pentacoins'
      and gift.get('total_charged') == 9,
      f'presente premium pentacoins ({gift})')
# Compra real segue desligada.
r = ga.post('/shop/packs/penta_110/checkout', json={})
check(r.status_code == 503, f'checkout real desligado ({r.status_code})')

# --- 5. admin.py: marcador Acesso: somente admin. nas 5 rotas ------
admin_src = open(os.path.join(ROOT, 'blueprints', 'admin.py'),
                 encoding='utf-8').read()
for fn in ('admin_panel', 'admin_overview', 'admin_users_list',
           'admin_bugs_list', 'admin_bug_update_status'):
    chunk = admin_src.split(f'def {fn}')[1][:500]
    check('Acesso: somente admin' in chunk,  # mescla: + login recente
          f'docstring Acesso: somente admin. em {fn}')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
