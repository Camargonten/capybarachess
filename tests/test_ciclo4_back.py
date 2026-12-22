"""Ciclo 4 back: regressoes dos relatorios ciclo4-sql-latencia,
ciclo4-clubes, ciclo4-bermuda-adversarial, ciclo4-qa-suite (analise
fria) e ciclo4-i18n (mensagens do servidor ao jogador).

DATABASE_PATH=/tmp/ciclo4back.db python3 tests/test_ciclo4_back.py
(banco descartavel; compra real desligada, sem producao/segredos)
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo4back.db')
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
from core.daily_missions import daily_definitions, server_today  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo4'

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


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


# --- 1. Analise fria: warm-up do livro fora do orcamento ------------
import chess  # noqa: E402
import chess.engine  # noqa: E402
from core import opening_book  # noqa: E402
from core.analysis import analyze_game  # noqa: E402


class FakeEngine:
    def __init__(self):
        self.calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def configure(self, _options):
        pass

    def analyse(self, position, limit, multipv=1):
        self.calls += 1
        infos = []
        for index, legal in enumerate(list(position.legal_moves)[:multipv]):
            cp = 30 - 10 * index
            if position.turn == chess.BLACK:
                cp = -cp
            infos.append({'score': chess.engine.PovScore(
                chess.engine.Cp(cp), chess.WHITE), 'pv': [legal],
                'depth': 20})
        return infos


# Livro frio de verdade (como apos deploy): 1a analise nao pode
# degradar nem diferir da 2a (check do test_beta141, sem afrouxar).
opening_book._positions = None
opening_book._named = None
opening_book._failed_at = 0.0
opening_book._stats.update(positions=0, named=0, loaded=False)
_moves = ['g1f3', 'g8f6', 'f3g1', 'f6g8'] * 6
_e1, _e2 = FakeEngine(), FakeEngine()
_p1 = analyze_game(_moves, total_budget=2.0,
                   engine_factory=lambda timeout=15.0: _e1)
check(opening_book.opening_book_stats()['loaded'],
      'analise fria aqueceu o livro')
_p2 = analyze_game(_moves, total_budget=2.0,
                   engine_factory=lambda timeout=15.0: _e2)
check(json.dumps(_p1, sort_keys=True) == json.dumps(_p2, sort_keys=True)
      and _e1.calls == _e2.calls,
      f'analise fria = quente (calls {_e1.calls} x {_e2.calls})')
check(opening_book.warm_opening_book() is True,
      'warm_opening_book idempotente')

# --- 2. Notifications: player_gifts no UNION (3 -> 2 SQL) ----------
ana = register('ana4')
bob = register('bob4')
vis = register('vis4')
sql("UPDATE users SET avatar_hash = '0', coins = 50000, "
    "pentacoins = 100, rating = 1600, google_sub = 'g-' || username "
    "WHERE username IN ('ana4', 'bob4', 'vis4')")
sql("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")
sql("INSERT INTO player_gifts (recipient, gift_type, item_id, amount, "
    "message, sent_by, status, expires_at) VALUES "
    "('ana4', 'camarcoins', '', 250, 'oi', 'admin', 'pending', ''), "
    "('ana4', 'pentacoins', 'skin_rio', 7, 'novo', 'admin', 'pending', "
    "'2999-01-01 00:00:00'), "
    "('ana4', 'camarcoins', '', 999, 'vencido', 'admin', 'pending', "
    "'2000-01-01 00:00:00')")
ana.get('/notifications')  # varredura de expirados (throttle 60 s)
r, n_sql, _q = counted(lambda: ana.get('/notifications'))
body = r.get_json()
check(n_sql == 2, f'notifications quente 2 SQL (veio {n_sql})')
check([g['amount'] for g in body['admin_gifts']] == [7, 250]
      and body['admin_gifts'][0]['gift_type'] == 'pentacoins'
      and body['admin_gifts'][0]['sent_by'] == 'admin',
      f'admin_gifts do UNION, vencido fora, ordem id DESC ({body["admin_gifts"]})')

# --- 3. /state: rating da classe sem SQL novo (4 -> 3) -------------
sql("INSERT INTO online_profiles (username, mode, rating, calib2_games) "
    "VALUES ('ana4', 'blitz', 2100, 9), ('bob4', 'blitz', 1900, 3)")
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, time_initial, time_increment, white_time, "
    "black_time, last_move_time, fen, history, turn, rated) VALUES "
    "('c4-game', 'ana4', 'bob4', 'ana4', 'pvp', 'active', 180, 2, "
    "180, 180, ?, 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
    "'[]', 'w', 0)", (time.time(),))
ana.get('/game/c4-game/state')
r, n_sql, queries = counted(lambda: ana.get('/game/c4-game/state'))
state = r.get_json()
ratings = state.get('display_ratings') or state.get('ratings') or {}
check(n_sql == 3, f'/state jogador 3 SQL (veio {n_sql})')
check(not any('online_profiles' in q and 'SELECT username' in q
              for q in queries),
      '/state sem SELECT separado de online_profiles')
check(ratings.get('my_rating') == 2100
      and ratings.get('opp_rating') == 1900
      and ratings.get('mode') == 'blitz',
      f'/state rating da classe dos dois lados ({ratings})')
r, n_sql, _q = counted(lambda: vis.get('/game/c4-game/state'))
check(r.status_code == 200 and n_sql == 3,
      f'/state espectador 3 SQL (veio {n_sql})')
# Sem perfil da classe: fallback espelho, calibrando do espelho.
sql("DELETE FROM online_profiles WHERE username = 'ana4'")
r = ana.get('/game/c4-game/state')
ratings = (r.get_json().get('display_ratings') or {})
check(ratings.get('my_rating') == 1600,
      f'/state sem perfil cai no espelho ({ratings})')
sql("INSERT INTO online_profiles (username, mode, rating, calib2_games) "
    "VALUES ('ana4', 'blitz', 2100, 9)")

# --- 4. Badge 11 -> 5 + diploma_metrics 6 -> 3 ---------------------
from core.diplomas import diploma_metrics, diplomas_payload  # noqa: E402

sql("INSERT INTO study_solved (username, puzzle_id, theme) VALUES "
    "('ana4', 'abc:board', 'abc'), ('ana4', 'kids:pawn', 'kids:3'), "
    # mesmo puzzle sob outro tema (linha legada): distinct global 1x
    "('ana4', 'abc:board2', 'attack')")
# abc:board2 nao e abc: de verdade p/ contagem; gemea real abaixo:
sql("INSERT INTO study_solved (username, puzzle_id, theme) VALUES "
    "('ana4', 'kids:rook', 'kids:2')")
with get_db() as conn:
    _stats['sql'] = 0
    metrics = diploma_metrics(conn, 'ana4')
    n_metrics = _stats['sql']
check(n_metrics == 3, f'diploma_metrics 3 SQL (veio {n_metrics})')
check(metrics['abc'] == 2 and metrics['kids'] == 2
      and metrics['kids_stars'] == 5 and metrics['rating'] == 1600,
      f'metricas abc/kids/rating exatas ({metrics})')
with get_db() as conn:
    _stats['sql'] = 0
    metrics2 = diploma_metrics(conn, 'ana4', known_rating=1600)
check(metrics2 == metrics, 'known_rating nao muda metrica')
badge_c = register('badge4')
sql("INSERT INTO study_solved (username, puzzle_id, theme) VALUES "
    "('badge4', 'abc:board', 'abc'), ('badge4', 'kids:pawn', 'kids:3')")
key, _event, target, _reward = daily_definitions()[0]
sql("INSERT INTO missions (username, mission_id, progress, completed, "
    "claimed) VALUES ('badge4', 1, 1, 1, 0)")
sql("INSERT INTO daily_missions (username, day, mission_key, progress, "
    "claimed) VALUES ('badge4', ?, ?, ?, 0)",
    (server_today().isoformat(), key, target))
badge_c.get('/missions?badge=1')
r, n_sql, _q = counted(lambda: badge_c.get('/missions?badge=1'))
check(n_sql == 5, f'badge quente 5 SQL (veio {n_sql})')
# classica 1 + diaria 1 + diplomas (abc_start, kids_start) 2
check(r.get_json()['claimable'] == 4,
      f'badge conta classica+diaria+diplomas ({r.get_json()})')
# Beta 349: payload traz as parcelas (missions/daily/diplomas/
# gifts/seals_unseen) p/ badge de cada lugar; segue leve (~79 B)
# e no mesmo numero de SQL/poll.
check(len(r.get_data()) <= 90, 'badge segue leve (bytes)')
check(r.get_json()['missions'] == 1 and r.get_json()['daily'] == 1
      and r.get_json()['diplomas'] == 2,
      f"badge parcelas separadas ({r.get_json()})")

# --- 5. /auth/me 7 -> 5, is_admin da linha, marcas fundidas --------
sql("INSERT INTO server_state (key, value) VALUES "
    "('password_changed:ana4', ?), ('google_email_changed:ana4', ?) "
    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
    (repr(time.time() - 60), repr(time.time() - 30)))
ana.get('/auth/me')
r, n_sql, _q = counted(lambda: ana.get('/auth/me'))
me = r.get_json()
check(n_sql == 5, f'/auth/me quente 5 SQL (veio {n_sql})')
check(me['password_changed_at'] and me['google_email_changed_at']
      and me['is_admin'] is False,
      'marcas de troca + is_admin no payload')
sql("UPDATE users SET is_admin = 1.9 WHERE username = 'ana4'")
check(ana.get('/auth/me').get_json()['is_admin'] is False,
      'is_admin 1.9 nao vira admin (mesma regra da porta)')
sql("UPDATE users SET is_admin = 1 WHERE username = 'ana4'")
check(ana.get('/auth/me').get_json()['is_admin'] is True,
      'is_admin 1 vira admin sem reler users')
sql("UPDATE users SET is_admin = 0 WHERE username = 'ana4'")

# --- 6. Ranking online: variante segura, payload igual -------------
for name, rating, mode_rating in (('tiea4', 400, 2000),
                                  ('tieb4', 3000, 2000),
                                  ('null4', None, 2500),
                                  ('low4', 2900, 500)):
    register(name)
    sql("UPDATE users SET rating = ? WHERE username = ?", (rating, name))
    sql("INSERT INTO online_profiles (username, mode, rating) "
        "VALUES (?, 'rapid', ?)", (name, mode_rating))
r, n_sql, _q = counted(lambda: client().get('/ranking/online?mode=rapid'))
ranking = r.get_json()
names = [x['username'] for x in ranking['ranking']]
check(n_sql == 1, f'ranking online anonimo 1 SQL (veio {n_sql})')
check(names.index('null4') < names.index('tiea4')
      < names.index('tieb4') < names.index('low4'),
      f'ranking ordena pelo modo com desempate id ({names[:8]})')
check(ranking['total_players'] == len(names)
      or ranking['total_players'] >= len(names),
      f"total_players do COUNT OVER ({ranking['total_players']})")
by_name = {x['username']: x for x in ranking['ranking']}
res = client().get('/ranking/search?q=tiea4&mode=rapid').get_json()['results']
check(res and res[0]['rank'] == by_name['tiea4']['rank'],
      'busca online rank = lista')

# --- 7. Clubes: cache, role, feed, follows, contribution -----------
cur = sql("INSERT INTO clubs (name, leader, privacy, member_count, "
          "founder) VALUES ('Clube C4', 'ana4', 'public', 2, 'ana4')")
club_id = one("SELECT id FROM clubs WHERE name = 'Clube C4'")['id']
sql("INSERT INTO club_members (club_id, username, role, checkins, "
    "donated) VALUES (?, 'ana4', 'leader', 3, 1000), "
    "(?, 'bob4', 'member', 1, 0)", (club_id, club_id))
for i in range(20):
    sql("INSERT INTO club_events (club_id, actor, kind) "
        "VALUES (?, 'ana4', 'checkin')", (club_id,))
    sql("INSERT INTO club_messages (club_id, sender, content) "
        "VALUES (?, 'bob4', ?)", (club_id, f'msg{i}'))
sql("INSERT INTO club_challenges (club_id, creator, time_control, mode, "
    "status) VALUES (?, 'bob4', '180,2', 'blitz', 'open')", (club_id,))
sql("INSERT INTO club_follows (club_id, username) VALUES (?, 'vis4')",
    (club_id,))
ana.get(f'/clubs/{club_id}?members_limit=50')
r, n_member, _q = counted(
    lambda: ana.get(f'/clubs/{club_id}?members_limit=50'))
detail = r.get_json()
check(n_member == 28, f'clube slim membro 28 SQL (veio {n_member})')
check(len(detail['extra']['feed']) == 10, 'feed slim manda 10')
check(detail['extra']['followers'] == 1
      and detail['extra']['is_following'] is False,
      'followers/is_following fundidos')
check(detail['challenges'] and detail['extra']['my_role'] == 'leader',
      'membro ve desafios e cargo')
r, n_vis, queries = counted(
    lambda: vis.get(f'/clubs/{club_id}?members_limit=50'))
vdetail = r.get_json()
# Ciclo 13: visitante pula war_points + contagens zeradas: 14 -> 12.
check(n_vis == 12, f'clube slim visitante 12 SQL ciclo13 (veio {n_vis})')
check(vdetail['challenges'] == []
      and vdetail['extra']['is_following'] is True,
      'visitante sem desafios internos, segue o clube')
check(not any("IN ('bob4')" in q for q in queries),
      'visitante nao resolve identidade descartada do desafio')
r, n_legacy, _q = counted(lambda: ana.get(f'/clubs/{club_id}'))
check(len(r.get_json()['extra']['feed']) == 20,
      'feed legado segue 20')
check(n_legacy == 28, f'clube legado membro 28 SQL (veio {n_legacy})')

# Cache de identidades: miss 1x, hit 0 SQL, fallback cacheado,
# alem do lote nao entra no cache.
from core import identity as identity_mod  # noqa: E402

_cache = {}
with get_db() as conn:
    _stats['sql'] = 0
    first = identity_mod.player_identities(conn, ['ana4', 'fantasma4'],
                                           cache=_cache)
    n_first = _stats['sql']
    _stats['sql'] = 0
    second = identity_mod.player_identities(conn, ['ana4', 'fantasma4'],
                                            cache=_cache)
    n_second = _stats['sql']
check(n_first == 1 and n_second == 0 and first == second
      and first['fantasma4']['display_name'] == 'fantasma4',
      'cache por request: hit sem SQL, fallback cacheado')
second['ana4']['display_name'] = 'MUTADO'
check(_cache['ana4']['display_name'] != 'MUTADO',
      'cache devolve copia (mutacao nao vaza)')
_old_max = identity_mod.IDENTITY_BATCH_MAX
identity_mod.IDENTITY_BATCH_MAX = 1
_cache2 = {}
with get_db() as conn:
    identity_mod.player_identities(conn, ['ana4', 'bob4'], cache=_cache2)
identity_mod.IDENTITY_BATCH_MAX = _old_max
check('ana4' in _cache2 and 'bob4' not in _cache2,
      'nome alem do lote nao entra no cache')

# Doar/check-in: contribution aditivo = detalhe recarregado.
r = bob.post(f'/clubs/{club_id}/donate', json={'amount': 10000})
donate = r.get_json()
check(r.status_code == 200 and 'contribution' in donate,
      f'doar devolve contribution ({donate})')
detail = ana.get(f'/clubs/{club_id}?members_limit=50').get_json()
top = {m['username']: m['contribution']
       for m in detail['extra']['top_contributors']}
check(top.get('bob4') == donate['contribution'],
      f"contribution doar = top recarregado ({top} x {donate['contribution']})")
r = bob.post(f'/clubs/{club_id}/checkin', json={})
checkin = r.get_json()
check(r.status_code == 200
      and checkin['contribution'] == round(donate['contribution'] + 1, 1),
      f'check-in contribution +1 ({checkin})')

# Subquery IN acima de 500 membros (atividade/live/recent).
cur = sql("INSERT INTO clubs (name, leader, privacy, member_count, "
          "founder) VALUES ('Clube Grande C4', 'ana4', 'public', 502, "
          "'ana4')")
big_id = one("SELECT id FROM clubs WHERE name = 'Clube Grande C4'")['id']
with get_db() as conn:
    conn.execute("INSERT INTO club_members (club_id, username, role) "
                 "VALUES (?, 'ana4', 'leader')", (big_id,))
    for i in range(501):
        name = f'big{i:03d}c4'
        conn.execute("INSERT OR IGNORE INTO users (username, password) "
                     "VALUES (?, 'x')", (name,))
        conn.execute("INSERT INTO club_members (club_id, username, role) "
                     "VALUES (?, ?, 'member')", (big_id, name))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, time_initial, time_increment, "
        "white_time, black_time, last_move_time, fen, history, turn, "
        "rated, updated_at) VALUES ('c4-big-game', 'big000c4', 'ana4', "
        "'ana4', 'pvp', 'checkmate', 'white', 180, 2, 180, 180, ?, "
        "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
        "'[]', 'b', 0, CURRENT_TIMESTAMP)", (time.time(),))
ana.get(f'/clubs/{big_id}?members_limit=50')
r, _n, queries = counted(
    lambda: ana.get(f'/clubs/{big_id}?members_limit=50'))
big = r.get_json()
check(any('IN (SELECT CAST(cm.username AS TEXT) FROM club_members cm' in q
          for q in queries),
      'clube >500 usa IN (SELECT club_members)')
# Ciclo 12: recent_games slim sem id (campo morto); acha pelos
# jogadores da partida da subquery.
check(any(g['white_user'] == 'big000c4'
          and g['black_user'] == 'ana4'
          for g in big['extra']['recent_games']),
      'recent_games da subquery acha a partida')
check(sum(a['games'] for a in big['extra']['activity']) >= 1,
      'atividade da subquery conta a partida')

# --- 8. Bermuda paginado + universo unico --------------------------
main = register('mainberm4')
sql("UPDATE users SET avatar_hash = '0' WHERE username = 'mainberm4'")
legacy = main.get('/classic/ranking?mode=blitz').get_json()
check(len(legacy['bots']) == 711 and legacy['bots_total'] == 711
      and legacy['bots_offset'] == 0,
      f"legado sem parametros: 711 bots ({len(legacy['bots'])})")
for name in ('tieberm1', 'tieberm2', 'tieberm3'):
    sql("INSERT INTO users (username, password) VALUES (?, 'x')", (name,))
    sql("INSERT INTO classic_profiles (username, mode, rating) "
        "VALUES (?, 'blitz', 2900)", (name,))
sql("INSERT INTO users (username, password) VALUES ('semperfil4', 'x')")
sql("INSERT INTO classic_profiles (username, mode, rating) "
    "VALUES ('fantasma4', 'blitz', 2950)")  # sem conta: fora de tudo
paged = main.get('/classic/ranking?mode=blitz&bots_offset=0&bots_limit=60'
                 '&players_offset=0&players_limit=20').get_json()
check(len(paged['bots']) == 60 and len(paged['players']) == 20
      and paged['bots'][0]['rank'] == 1
      and paged['players'][0]['rank'] == 1,
      'pagina 1: 60 bots + 20 jogadores')
check(paged['bots'] == legacy['bots'][:60],
      'pagina 1 de bots = inicio do legado')
page2 = main.get('/classic/ranking?mode=blitz&bots_offset=60&bots_limit=60'
                 '&players_offset=20&players_limit=20').get_json()
check(page2['bots'][0]['rank'] == 61
      and page2['bots'] == legacy['bots'][60:120]
      and page2['players'][0]['rank'] == 21,
      'pagina 2 continua numeracao sem repetir/pular')
check(paged['player']['players_rank'] is not None
      and paged['player']['players_total'] == paged['players_total']
      and paged['players_total'] > 20,
      f"players_rank/total ({paged['player']})")
names = [p['username'] for p in
         main.get('/classic/ranking?mode=blitz&players_offset=0'
                  '&players_limit=100').get_json()['players']]
check('fantasma4' not in names, 'fantasma fora da lista')
tie_ranks = {}
for name in ('tieberm1', 'tieberm2', 'tieberm3'):
    res = client().get(
        f'/ranking/search?q={name}&kind=bermuda&mode=blitz'
    ).get_json()['results']
    hit = next((x for x in res if x['username'] == name), None)
    tie_ranks[name] = hit['rank'] if hit else None
check(list(tie_ranks.values()) == sorted(tie_ranks.values())
      and len(set(tie_ranks.values())) == 3,
      f'empate Bermuda: busca numera como a lista ({tie_ranks})')
res = client().get('/ranking/search?q=semperfil4&kind=bermuda&mode=blitz'
                   ).get_json()['results']
check(res and res[0]['rating'] == 400,
      f'sem perfil entra na busca com 400 ({res})')
bad = main.get('/classic/ranking?mode=blitz&bots_limit=99999'
               '&players_limit=-5&bots_offset=lixo').get_json()
check(len(bad['bots']) == 60 and len(bad['players']) == 20,
      'limit gigante/negativo/texto cai no padrao, nao devolve 711')
# Simulacao/ensure so na pagina 1: pagina 2 nao recria perfil.
sql("DELETE FROM classic_profiles WHERE username = 'mainberm4'")
main.get('/classic/ranking?mode=blitz&bots_offset=60&bots_limit=60')
check(one("SELECT 1 FROM classic_profiles WHERE username = 'mainberm4' "
          "AND mode = 'blitz'") is None,
      'pagina 2 nao semeia perfil nem simula')
import blueprints.user as user_mod  # noqa: E402
user_mod._CLASSIC_PROFILE_OK_CACHE.clear()
user_mod._CLASSIC_SIM_PEEK_CACHE.clear()
main.get('/classic/ranking?mode=blitz&bots_offset=0&bots_limit=60')
check(one("SELECT 1 FROM classic_profiles WHERE username = 'mainberm4' "
          "AND mode = 'blitz'") is not None,
      'pagina 1 semeia perfil')

# --- 9. currency nao-string recusada (compra e presente) -----------
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana4', 'bob4', 'accepted')")
before = one("SELECT coins, pentacoins FROM users WHERE username = 'ana4'")
for bad_currency in (True, 123, None, ['pentacoins']):
    r = ana.post('/purchase', json={'item': 'skin_rio',
                                   'currency': bad_currency})
    check(r.status_code == 400,
          f'compra currency={bad_currency!r} recusada')
    r = ana.post('/gifts', json={'recipient': 'bob4',
                                 'item_id': 'skin_rio',
                                 'currency': bad_currency})
    check(r.status_code == 400,
          f'presente currency={bad_currency!r} recusado')
after = one("SELECT coins, pentacoins FROM users WHERE username = 'ana4'")
check(after['coins'] == before['coins']
      and after['pentacoins'] == before['pentacoins'],
      'recusa de currency nao debitou nada')

# --- 10. Reset: vitrine sai, pentacoins/claims ficam ---------------
reset_c = register('reset4')
sql("UPDATE users SET pentacoins = 77 WHERE username = 'reset4'")
sql("INSERT INTO user_showcase (username, item_key, position) "
    "VALUES ('reset4', 'diploma:bermuda_1500', 0)")
sql("INSERT INTO diploma_claims (username, diploma_key) "
    "VALUES ('reset4', 'bermuda_1500')")
r = reset_c.post('/account/reset', json={
    'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(r.status_code == 200, f'reset ok ({r.status_code})')
check(one("SELECT 1 FROM user_showcase WHERE username = 'reset4'") is None,
      'reset apaga a vitrine')
row = one("SELECT pentacoins FROM users WHERE username = 'reset4'")
check(row['pentacoins'] == 77, 'reset mantem pentacoins (decisao)')
check(one("SELECT 1 FROM diploma_claims WHERE username = 'reset4'")
      is not None, 'reset mantem claims (anti-farm)')

# --- 11. Mensagens do servidor traduziveis -------------------------
sql("UPDATE users SET inventory = '[]' WHERE username = 'ana4'")
r = ana.post('/achievements/showcase',
             json={'items': ['seal:a', 'seal:b', 'seal:c', 'seal:d']})
check(r.get_json().get('error') == 'Escolha ate 3 itens.',
      f"vitrine diz o teto no padrao traduzivel ({r.get_json()})")
r = ana.post('/bug-reports', json={'title': 'oi',
                                   'description': 'descricao valida'})
check(r.get_json().get('error') ==
      'Título do relatório deve ter entre 3 e 120 caracteres.',
      'Reportar Bug titulo com limites na mensagem')
r = ana.post('/bug-reports', json={'title': 'titulo valido',
                                   'description': 'oi'})
check(r.get_json().get('error') ==
      'Descrição deve ter entre 5 e 2000 caracteres.',
      'Reportar Bug descricao com limites na mensagem')
# Resgate de presente mora em admin_api.py (intocado): so registra.
admin_api_src = open(os.path.join(ROOT, 'blueprints', 'admin_api.py'),
                     encoding='utf-8').read()
check('Presente não encontrado.' in admin_api_src,
      'resgate: mensagem segue em admin_api.py (registrado, nao tocado)')

# --- 12. Convencoes: constantes/docstrings, compra desligada -------
user_src = open(os.path.join(ROOT, 'blueprints', 'user.py'),
                encoding='utf-8').read()
social_src = open(os.path.join(ROOT, 'blueprints', 'social.py'),
                  encoding='utf-8').read()
auth_src = open(os.path.join(ROOT, 'blueprints', 'auth.py'),
                encoding='utf-8').read()
check('SHOP_PACK_CHECKOUT_RATE_LIMIT = 30' in user_src
      and 'max_requests=30, window_seconds=60' not in user_src,
      'checkout sem literal de rate')
check('CLUB_FEED_SLIM_PAYLOAD_LIMIT = 10' in social_src
      and 'feed[:10]' not in social_src,
      'feed slim sem literal')
check('ADMIN_GIFT_INBOX_LIMIT = 100' in social_src
      and 'ORDER BY id DESC LIMIT 20' not in social_src,
      'presente ADM sem literal de limite')
check('AUTH_RECOVERY_RETRY_FALLBACK_SECONDS = 60' in auth_src
      and 'or 60)' not in auth_src,
      'retry recuperacao sem literal')
for fn in ('generate_recovery_code', 'revoke_recovery_code',
           'recovery_reset'):
    chunk = auth_src.split(f'def {fn}')[1][:400]
    check('Acesso:' in chunk, f'docstring com Acesso: {fn}')
check('Acesso: logado' in user_src.split('def shop_pack_checkout')[1][:400],
      'docstring com Acesso: shop_pack_checkout')
from core.packs import PAYMENTS_ENABLED  # noqa: E402
check(PAYMENTS_ENABLED is False, 'compra real segue DESLIGADA')
r = ana.post('/shop/packs/camar_500/checkout', json={})
check(r.status_code == 503, 'checkout segue 503 sem credito')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
