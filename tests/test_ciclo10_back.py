"""Ciclo 10 back: P0 Postgres (NUL do usuario, data impossivel no
cast seguro do tradutor, cura de missoes sem IS ?), P1 (ordem NULL
restante + sucessor alinhado ao user.py, clamp int4 nos creditos),
adversarial (backfill COALESCE, convite de clube x bloqueio,
recovery pela variante de fold).

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo10back.db python3 tests/test_ciclo10_back.py
Bateria Postgres (mesmas expectativas, banco descartavel):
    DATABASE_URL=postgresql://... python3 tests/test_ciclo10_back.py
(compra real desligada, sem producao/segredos)

Divergencias documentadas (sem decisao do Gabriel, nao travadas
como igualdade): data impossivel normaliza no SQLite e vira NULL
no PG (so o status 200 e igual); LOWER Unicode na busca de clube
acha acentuado no PG e nao no SQLite.
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo10back.db')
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
import chess  # noqa: E402
import xadrez  # noqa: E402
from core.config import USING_POSTGRES  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.db_postgres import _SAFE_TS_RE_PY, translate_sql  # noqa: E402
from core.pentacoin import grant_pentacoins  # noqa: E402
from core.rating import get_rating_summary  # noqa: E402
from core.sanitize import text_field  # noqa: E402
from core.security import limiter  # noqa: E402
from blueprints.social import (  # noqa: E402
    _club_xp, _message_has_unsafe_chars, _refund_gift_to_sender)

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo10'
INT4_MAX = 2147483647


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, expect=200):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    check(r.status_code == expect,
          f'cadastro {name!r} -> {expect} (veio {r.status_code})')
    return c, r


def login(name, password=PW):
    c = client()
    return c, c.post('/login', json={'username': name,
                                     'password': password})


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def val(row, key):
    return row[key] if row is not None else None


# --- 0. Unidade/fonte: NUL, regex de data, SQL novo ----------------
check(text_field('a\x00b') == 'ab', 'text_field tira NUL')
check(_message_has_unsafe_chars('a\x00b')
      and not _message_has_unsafe_chars('a\nb\tc'),
      'mensagem: NUL inseguro, quebra de linha/tab passam')
for _s, _ok in (('2026-02-31', False), ('2026-04-31', False),
                ('2023-02-29', False), ('1900-02-29', False),
                ('2024-02-29', True), ('2000-02-29', True),
                ('2026-01-01 25:00:00', False),
                ('2026-01-01 10:60:00', False),
                ('2026-01-01 10:00:60', False),
                ('2026-01-01lixo', False), ('0000-01-01', False),
                ('2026-13-01', False), ('2026-01-00', False),
                ('2026-01-01', True),
                ('2026-01-01 23:59:59', True),
                ('2026-01-01T10:00:00.123Z', True),
                ('2026-01-01 10:00:00+15:59', True),
                ('2026-01-01 10:00:00+16:00', False),
                ('lixo', False)):
    check(bool(_SAFE_TS_RE_PY.match(_s)) == _ok,
          f'regex data {_s!r} -> {_ok}')
_t = translate_sql(
    "SELECT julianday(CAST(created_at AS TEXT)) FROM games").sql
check('CASE WHEN' in _t and '::text ~' in _t and '::timestamp' in _t
      and '?' not in _t,
      'tradutor: julianday(col) com cast seguro apertado, sem ? vazado')
_t = translate_sql(
    "SELECT datetime(created_at, '+60 seconds') FROM games").sql
check('CASE WHEN' in _t and 'interval' in _t,
      'tradutor: datetime(col, modificador) tambem seguro')
check('NULL' in translate_sql(
    "SELECT julianday('2026-02-31')").sql,
    'tradutor: literal impossivel vira NULL')
check('EXTRACT' in translate_sql(
    "SELECT julianday('2024-02-29')").sql,
    'tradutor: literal bissexto valido traduz')
_src = {name: open(os.path.join(ROOT, path), encoding='utf-8').read()
        for name, path in (('game', 'blueprints/game.py'),
                           ('social', 'blueprints/social.py'),
                           ('user', 'blueprints/user.py'),
                           ('auth', 'blueprints/auth.py'),
                           ('admin', 'blueprints/admin.py'),
                           ('db', 'core/db.py'),
                           ('rating', 'core/rating.py'))}
check('AND progress IS ?' not in _src['game']
      and '(progress = ? OR (progress IS NULL AND ? IS NULL))'
      in _src['game'],
      'cura de missoes sem IS ? (SyntaxError no PG)')
check('(CAST(updated_at AS TEXT) IS NULL) ASC' in _src['game']
      and '(queued_at IS NULL) DESC' in _src['game']
      and '(CAST(created_at AS TEXT) IS NULL) DESC' in _src['game'],
      'ordem NULL: game/active, fila e PvP/limpeza com termo')
check('CASE WHEN cm.joined_at IS NULL THEN 1 ELSE 0 END'
      in _src['social'] and 'CASE WHEN cm.joined_at IS NULL THEN 1 '
      'ELSE 0 END' in _src['db'],
      'sucessor social+boot alinhado ao user.py (NULL por ultimo)')
check('(CAST(created_at AS TEXT) IS NULL) ASC' in _src['admin']
      and '(created_at IS NULL) ASC' in _src['rating'],
      'ordem NULL: admin ao vivo e resumo de rating com termo')
check(_src['user'].count('> 2147483647 - ?') >= 5
      and _src['social'].count('2147483647') >= 5
      and '> 2147483647 - ?' in _src['game'],
      'clamp int4 nos creditos (user/social/game)')
check('COALESCE(display_skeleton, ?)' in _src['db']
      and 'COALESCE(username_skeleton, ?)' in _src['db']
      and 'COALESCE(username_fold, ?)' in _src['db'],
      'backfill COALESCE nas 3 colunas')
check('block_between(conn, username, invitee)' in _src['social']
      and 'CAST(ub.blocked AS TEXT) = CAST(i.inviter AS TEXT)'
      in _src['social'],
      'convite de clube confere bloqueio + lista filtra')
check('WHERE username_fold = ?' in _src['auth']
      and 'LIKE ? ESCAPE' not in _src['auth'].split(
          'recovery_reset')[1].split('logout_all')[0],
      'recovery por username_fold (sem LIKE de tamanho fixo)')

# --- 1. NUL nas rotas provadas + DM/buscas -------------------------
ana, _r = register('ana10')
beto, _r = register('beto10')
sql("UPDATE users SET coins = 10000, google_sub = 'g-ana10' "
    "WHERE CAST(username AS TEXT) = 'ana10'")
sql("UPDATE users SET coins = 10000 "
    "WHERE CAST(username AS TEXT) = 'beto10'")
limiter._requests.clear()
r = ana.post('/bug-reports', json={
    'title': 'Bug\x00 grave', 'description': 'Descricao\x00 detalhe'})
check(r.status_code == 201, f'NUL bug-report 201 ({r.status_code})')
_row = one("SELECT title, description FROM bug_reports "
           "WHERE CAST(username AS TEXT) = 'ana10'")
check(val(_row, 'title') == 'Bug grave'
      and val(_row, 'description') == 'Descricao detalhe',
      'NUL bug-report gravado sem NUL')
limiter._requests.clear()
r = ana.post('/clubs/create', json={
    'name': 'Clube Ciclo Dez', 'description': 'Desc\x00ricao dez',
    'badge_id': 2, 'privacy': 'public'})
check(r.status_code == 200, f'NUL criar clube 200 ({r.status_code})')
club_id = r.get_json()['club_id']
_row = one("SELECT description FROM clubs WHERE id = ?", (club_id,))
check(val(_row, 'description') == 'Descricao dez',
      'NUL descricao do clube gravada sem NUL')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/polls', json={
    'question': 'Pergunta\x00 dez?', 'options': ['Sim\x00', 'Nao']})
check(r.status_code == 200, f'NUL enquete 200 ({r.status_code})')
_row = one("SELECT question, options FROM club_polls "
           "WHERE club_id = ?", (club_id,))
check(val(_row, 'question') == 'Pergunta dez?'
      and json.loads(val(_row, 'options')) == ['Sim', 'Nao'],
      'NUL enquete gravada sem NUL')
for _q in ('%00', 'clube%00', '%00clube'):
    limiter._requests.clear()
    r = ana.get(f'/clubs/list?q={_q}')
    check(r.status_code == 200
          and any(c['id'] == club_id
                  for c in r.get_json()['clubs']),
          f'NUL busca clube q={_q} 200 e acha ({r.status_code})')
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana10', 'beto10', 'accepted')")
limiter._requests.clear()
r = ana.post('/messages', json={
    'sender': 'ana10', 'recipient': 'beto10',
    'content': 'oi\x00beto'})
check(r.status_code == 200, f'NUL DM 200 ({r.status_code})')
_row = one("SELECT content FROM messages "
           "WHERE CAST(sender AS TEXT) = 'ana10'")
check(val(_row, 'content') == 'oibeto', 'NUL DM gravada sem NUL')
limiter._requests.clear()
r = ana.get('/users/search?query=bet%00o10')
check(r.status_code == 200
      and any(u['username'] == 'beto10'
              for u in r.get_json()['users']),
      f'NUL busca usuario 200 e acha ({r.status_code})')
limiter._requests.clear()
r = ana.get('/ranking/search?q=bet%00o')
check(r.status_code == 200, f'NUL busca ranking 200 ({r.status_code})')
limiter._requests.clear()
r = ana.get('/players/beto%0010')
check(r.status_code == 200, f'NUL perfil no caminho 200 ({r.status_code})')
limiter._requests.clear()
r = ana.get('/messages?user=ana10&friend=bet%00o10')
check(r.status_code == 200, f'NUL DM leitura 200 ({r.status_code})')

# --- 2. Data impossivel nas 6 rotas provadas -----------------------
sql("INSERT INTO user_presence (username, last_seen_at) "
    "VALUES ('beto10', '2026-02-31 10:00:00')")
limiter._requests.clear()
r = ana.get('/ranking/online')
check(r.status_code == 200,
      f'data impossivel presenca /ranking/online 200 ({r.status_code})')
limiter._requests.clear()
r = ana.get('/users/search?query=beto10')
check(r.status_code == 200,
      f'data impossivel presenca /users/search 200 ({r.status_code})')
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, winner, created_at, updated_at) VALUES "
    "('c10-perfil', 'ana10', 'beto10', 'ana10', 'pvp', 'checkmate', "
    "'white', '2026-01-01 25:00:00', '2026-01-01 25:00:00')")
limiter._requests.clear()
r = ana.get('/players/beto10')
check(r.status_code == 200,
      f'data impossivel games.created_at /players 200 ({r.status_code})')
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, winner) VALUES ('c10-rematch', 'ana10', "
    "'beto10', 'ana10', 'pvp', 'resigned', 'white')")
sql("INSERT INTO rematch_requests (game_id, requester, opponent, "
    "status, created_at) VALUES ('c10-rematch', 'ana10', 'beto10', "
    "'pending', '2026-02-31 10:00:00')")
limiter._requests.clear()
r = ana.post('/game/c10-rematch/rematch', json={})
check(r.status_code == 200
      and r.get_json().get('status') == 'pending',
      f'data impossivel rematch 200 pending ({r.status_code})')
sql("INSERT INTO ranked_queue (username, rating, time_control, "
    "status, queued_at, heartbeat_at) VALUES ('ana10', 900, "
    "'180,2', 'waiting', '2026-02-31 10:00:00', "
    "datetime('now'))")
limiter._requests.clear()
r = ana.get('/matchmaking/ranked/status')
check(r.status_code == 200
      and r.get_json().get('status') == 'waiting',
      f'data impossivel fila status 200 waiting ({r.status_code})')
sql("DELETE FROM ranked_queue WHERE CAST(username AS TEXT) = 'ana10'")
sql("INSERT INTO club_events (club_id, actor, kind, detail, "
    "created_at) VALUES (?, 'ana10', 'poll', 'velho', "
    "'2026-02-31 10:00:00')", (club_id,))
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/donate', json={'amount': 10})
check(r.status_code == 200,
      f'data impossivel club_events donate 200 ({r.status_code})')
# SQL direto: valido igual; impossivel NULL no PG (SQLite normaliza,
# divergencia documentada — so nao pode explodir).
for _v, _valid in (('2024-02-29 10:00:00', True),
                   ('2026-02-31 10:00:00', False),
                   ('2026-01-01 25:00:00', False),
                   ('2026-01-01lixo', False), ('lixo', False)):
    _row = one("SELECT julianday(created_at) AS j, "
               "datetime(created_at) AS d, "
               "datetime(created_at, '+60 seconds') AS d2 "
               "FROM (SELECT ? AS created_at) t", (_v,))
    if _valid:
        check(val(_row, 'j') is not None
              and str(val(_row, 'd')).startswith('2024-02-29')
              and str(val(_row, 'd2')).startswith('2024-02-29 10:01'),
              'SQL data valida julianday/datetime/+60s')
    elif USING_POSTGRES:
        check(val(_row, 'j') is None and val(_row, 'd') is None
              and val(_row, 'd2') is None,
              f'SQL data impossivel {_v!r} NULL no PG')
    else:
        check(True, f'SQL data impossivel {_v!r} sem explodir '
                    f'(SQLite normaliza, documentado)')

# --- 3. Cura de missoes (resign bot real, 10 lances) ---------------
_history = [{'uci': u, 'turn': 'w' if i % 2 == 0 else 'b'}
            for i, u in enumerate(
                ('e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5',
                 'a7a6', 'b5a4', 'g8f6', 'e1g1', 'f8e7'))]
_board = chess.Board()
for _m in _history:
    _board.push_uci(_m['uci'])
_fen = _board.fen()


def bot_game(game_id, user):
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, time_initial, time_increment, white_time, "
        "black_time, last_move_time, fen, history, turn, rated, "
        "bot_rating) VALUES (?, ?, 'Bot: Capivara', ?, 'bot', "
        "'active', 180, 2, 180, 180, ?, ?, ?, 'w', 0, 400)",
        (game_id, user, user, time.time(), _fen,
         json.dumps(_history)))


miss, _r = register('miss10')
sql("INSERT INTO missions (username, mission_id, progress, "
    "completed, claimed) VALUES ('miss10', 6, -5, 0, 0), "
    "('miss10', 27, 0, 2, 0), ('miss10', 11, 0, -1, 0)")
bot_game('c10-bot1', 'miss10')
limiter._requests.clear()
r = miss.post('/game/c10-bot1/resign', json={})
check(r.status_code == 200,
      f'cura missoes resign 200 ({r.status_code})')
check(val(one("SELECT status FROM games WHERE id = 'c10-bot1'"),
          'status') == 'resigned', 'cura: partida encerrou')
for _mid, _prog, _comp in ((6, 1, 0), (27, 0, 1), (11, 1, 0)):
    _row = one("SELECT progress, completed FROM missions "
               "WHERE CAST(username AS TEXT) = 'miss10' "
               "AND CAST(mission_id AS TEXT) = CAST(? AS TEXT)",
               (_mid,))
    check((val(_row, 'progress'), val(_row, 'completed'))
          == (_prog, _comp),
          f'cura missao {_mid} -> progress={_prog} completed={_comp} '
          f'(veio {val(_row, "progress")}/{val(_row, "completed")})')
miss2, _r = register('miss11')
sql("INSERT INTO missions (username, mission_id, progress, "
    "completed, claimed) VALUES ('miss11', 6, NULL, NULL, 0)")
bot_game('c10-bot2', 'miss11')
limiter._requests.clear()
r = miss2.post('/game/c10-bot2/resign', json={})
_row = one("SELECT progress, completed FROM missions "
           "WHERE CAST(username AS TEXT) = 'miss11' "
           "AND CAST(mission_id AS TEXT) = '6'")
check(r.status_code == 200
      and (val(_row, 'progress'), val(_row, 'completed')) == (1, 0),
      f'cura missao NULL/NULL -> 1/0 ({r.status_code})')

# --- 4. Ordem NULL: game/active, sucessor, PvP, rating -------------
ativo, _r = register('ativo10')
for _gid, _upd in (('c10-ativa3', '2026-01-03 10:00:00'),
                   ('c10-ativa2', '2026-01-02 10:00:00'),
                   ('c10-ativa1', '2026-01-01 10:00:00'),
                   ('c10-ativanula', None)):
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, fen, history, turn, created_at, "
        "updated_at) VALUES (?, 'ativo10', 'beto10', 'ativo10', "
        "'pvp', 'active', ?, '[]', 'w', ?, ?)",
        (_gid, chess.STARTING_FEN, _upd, _upd))
limiter._requests.clear()
r = ativo.get('/game/active')
_ids = [g['game_id'] for g in r.get_json()['games']]
check(_ids == ['c10-ativa3', 'c10-ativa2', 'c10-ativa1'],
      f'game/active NULL por ultimo, datadas no LIMIT 3 (veio {_ids})')
lider, _r = register('lider10')
_vice, _r = register('vice10')
_nulo, _r = register('nulo10')
sql("UPDATE users SET coins = 10000 WHERE CAST(username AS TEXT) "
    "= 'lider10'")
limiter._requests.clear()
r = lider.post('/clubs/create', json={
    'name': 'Clube Sucessao Dez', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
_suc_club = r.get_json()['club_id']
sql("INSERT INTO club_members (club_id, username, role, joined_at) "
    "VALUES (?, 'vice10', 'vice', '2020-01-01 00:00:00'), "
    "(?, 'nulo10', 'vice', NULL)", (_suc_club, _suc_club))
limiter._requests.clear()
r = lider.post(f'/clubs/{_suc_club}/leave', json={})
check(r.status_code == 200
      and val(one("SELECT leader FROM clubs WHERE id = ?",
                  (_suc_club,)), 'leader') == 'vice10',
      f'sucessor: vice datado vence vice NULL ({r.status_code})')
pvp, _r = register('pvp10')
sql("UPDATE users SET google_sub = 'g-pvp10' "
    "WHERE CAST(username AS TEXT) = 'pvp10'")
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, created_at) VALUES ('c10-pvp-datada', "
    "'pvp10', 'beto10', 'pvp10', 'pvp', 'active', "
    "'2020-01-01 00:00:00'), ('c10-pvp-nula', 'pvp10', 'beto10', "
    "'pvp10', 'pvp', 'active', NULL)")
limiter._requests.clear()
r = pvp.post('/matchmaking/ranked/join',
             json={'time_control': '180,2'})
check(r.status_code == 409
      and r.get_json().get('active_game_id') == 'c10-pvp-nula',
      f'PvP ativo NULL primeiro (SQLite) no 409 ({r.status_code}, '
      f"{r.get_json().get('active_game_id')})")
sql("INSERT INTO game_rating_results (game_id, username, kind, "
    "mode, old_rating, new_rating, delta, phase, created_at) VALUES "
    "('c10-rating', 'ana10', 'bermuda', 'blitz', 900, 1111, 211, "
    "'x', NULL), ('c10-rating', 'ana10', 'online', 'blitz', 900, "
    "950, 50, 'x', '2026-01-01 00:00:00')")
with get_db() as conn:
    _summary = get_rating_summary(conn, 'c10-rating', 'ana10')
check(_summary is not None and _summary['new_rating'] == 950,
      f'resumo rating: datado vence NULL (veio {_summary})')

# --- 5. Overflow int4: claim provado + demais creditos -------------
rico, _r = register('rico10')
sql("UPDATE users SET coins = ?, pentacoins = ? "
    "WHERE CAST(username AS TEXT) = 'rico10'", (INT4_MAX, INT4_MAX))
sql("INSERT INTO missions (username, mission_id, progress, "
    "completed, claimed) VALUES ('rico10', 1, 1, 1, 0)")
limiter._requests.clear()
r = rico.post('/missions/claim', json={'mission_id': 1})
check(r.status_code == 200
      and r.get_json().get('coins') == INT4_MAX
      and val(one("SELECT coins FROM users "
                  "WHERE CAST(username AS TEXT) = 'rico10'"),
              'coins') == INT4_MAX,
      f'claim moedas no teto 200 clampado ({r.status_code})')
with get_db() as conn:
    _granted = grant_pentacoins(conn, 'rico10', 'diploma_lendario')
check(_granted == 2
      and val(one("SELECT pentacoins FROM users "
                  "WHERE CAST(username AS TEXT) = 'rico10'"),
              'pentacoins') == INT4_MAX,
      'grant pentacoin no teto clampado')
sql("UPDATE clubs SET treasury = ?, xp = ? WHERE id = ?",
    (INT4_MAX, INT4_MAX, club_id))
sql("UPDATE club_members SET donated = ? WHERE club_id = ? "
    "AND CAST(username AS TEXT) = 'ana10'", (INT4_MAX, club_id))
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/donate', json={'amount': 10})
_row = one("SELECT treasury FROM clubs WHERE id = ?", (club_id,))
_don = one("SELECT donated FROM club_members WHERE club_id = ? "
           "AND CAST(username AS TEXT) = 'ana10'", (club_id,))
check(r.status_code == 200 and val(_row, 'treasury') == INT4_MAX
      and val(_don, 'donated') == INT4_MAX,
      f'doacao cofre/doado no teto clampados ({r.status_code})')
with get_db() as conn:
    _club_xp(conn, club_id, 5)
check(val(one("SELECT xp FROM clubs WHERE id = ?", (club_id,)),
          'xp') == INT4_MAX, 'xp do clube no teto clampado')
with get_db() as conn:
    _refunded = _refund_gift_to_sender(conn, {
        'sender': 'rico10', 'item_id': 'frame_caramelo',
        'item_price': 450, 'fee': 50}, 'rico10')
check(_refunded > 0
      and val(one("SELECT coins FROM users "
                  "WHERE CAST(username AS TEXT) = 'rico10'"),
              'coins') == INT4_MAX,
      f'estorno presente no teto clampado (estornou {_refunded})')
# Integracao ciclo 10: aceite de presente em moedas era o unico
# credito do padrao sem clamp (provado: teto + 100 estourava int4).
sql("INSERT INTO gift_requests (sender, recipient, item_id, "
    "message, item_price, fee, status) VALUES ('ana10', 'rico10', "
    "'__camarcoins__', '', 100, 0, 'pending')")
_gift_teto = val(one("SELECT id FROM gift_requests WHERE "
                     "CAST(recipient AS TEXT) = 'rico10' AND "
                     "CAST(status AS TEXT) = 'pending'"), 'id')
limiter._requests.clear()
r = rico.post('/gifts/respond',
              json={'gift_id': _gift_teto, 'accept': True})
check(r.status_code == 200
      and val(one("SELECT coins FROM users "
                  "WHERE CAST(username AS TEXT) = 'rico10'"),
              'coins') == INT4_MAX,
      f'aceite presente moedas no teto 200 clampado '
      f'({r.status_code})')

# --- 6. Convite de clube x bloqueio --------------------------------
carol, _r = register('carol10')
sql("UPDATE users SET coins = 10000 WHERE CAST(username AS TEXT) "
    "IN ('beto10', 'carol10')")
limiter._requests.clear()
r = beto.post('/clubs/create', json={
    'name': 'Clube do Beto Dez', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
_beto_club = r.get_json()['club_id']
limiter._requests.clear()
r = beto.post(f'/clubs/{_beto_club}/invite',
              json={'username': 'ana10'})
check(r.status_code == 200,
      f'convite normal antes do bloqueio 200 ({r.status_code})')
limiter._requests.clear()
_invites = ana.get('/clubs/invites/me').get_json()['invites']
check(any(i['club_id'] == _beto_club for i in _invites),
      'convite pendente aparece antes do bloqueio')
limiter._requests.clear()
r = ana.post('/users/block', json={'username': 'beto10'})
check(r.status_code == 200, f'ana bloqueia beto ({r.status_code})')
limiter._requests.clear()
_invites = ana.get('/clubs/invites/me').get_json()['invites']
check(not any(i['club_id'] == _beto_club for i in _invites),
      'convite de bloqueado some da lista da vitima')
limiter._requests.clear()
r = beto.post(f'/clubs/{_beto_club}/invite',
              json={'username': 'ana10'})
check(r.status_code == 404,
      f'bloqueado convidando de novo 404 generico ({r.status_code})')
limiter._requests.clear()
r = carol.post('/clubs/create', json={
    'name': 'Clube da Carol Dez', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
_carol_club = r.get_json()['club_id']
limiter._requests.clear()
r = carol.post(f'/clubs/{_carol_club}/invite',
               json={'username': 'ana10'})
limiter._requests.clear()
_invites = ana.get('/clubs/invites/me').get_json()['invites']
check(r.status_code == 200
      and any(i['club_id'] == _carol_club for i in _invites)
      and not any(i['club_id'] == _beto_club for i in _invites),
      'convite normal segue 200 e aparece; bloqueado nao')

# --- 7. Recovery pela variante de fold -----------------------------
rei, _r = register('ßrei10')
_c, r = login('SSREI10')
check(r.status_code == 200,
      f'login variante SSREI10 200 ({r.status_code})')
limiter._requests.clear()
r = rei.post('/account/recovery-code',
             json={'current_password': PW})
_code = (r.get_json() or {}).get('recovery_code', '')
check(r.status_code == 200 and _code.startswith('CAPY-'),
      f'gera codigo de recuperacao ({r.status_code})')
# Fallback NULL incluso: fold anulado, candidatos reverificados.
sql("UPDATE users SET username_fold = NULL "
    "WHERE CAST(username AS TEXT) = 'ßrei10'")
anon = client()
r = anon.post('/auth/recovery/reset', json={
    'username': 'SSREI10',
    'recovery_code': 'CAPY-0000-0000-0000-0000',
    'new_password': 'nova!senha10'})
check(r.status_code == 401,
      f'recovery variante codigo errado 401 ({r.status_code})')
anon = client()
r = anon.post('/auth/recovery/reset', json={
    'username': 'SSREI10', 'recovery_code': _code,
    'new_password': 'nova!senha10'})
check(r.status_code == 200,
      f'recovery variante SSREI10 codigo certo 200 ({r.status_code})')
_c, r = login('SSREI10', 'nova!senha10')
check(r.status_code == 200,
      f'login variante com senha nova 200 ({r.status_code})')

# --- 8. Backfill COALESCE + sucessor da cura no boot ---------------
vitima, _r = register('vitima10')
sql("UPDATE users SET display_name = 'ReiNovo10', "
    "display_skeleton = 'reinovo10', username_skeleton = NULL, "
    "username_fold = NULL WHERE CAST(username AS TEXT) = 'vitima10'")
_datado, _r = register('datado10')
sql("INSERT INTO clubs (name, description, leader, badge_id, "
    "privacy, member_count) VALUES ('Clube Cura Dez', '', "
    "'fantasma10', 1, 'public', 2)")
_cura_club = val(one("SELECT id FROM clubs "
                     "WHERE CAST(name AS TEXT) = 'Clube Cura Dez'"),
                 'id')
sql("INSERT INTO club_members (club_id, username, role, joined_at) "
    "VALUES (?, 'datado10', 'member', '2020-01-01 00:00:00'), "
    "(?, 'nulo10', 'member', NULL)", (_cura_club, _cura_club))
init_db()
_row = one("SELECT username_skeleton, display_skeleton, "
           "username_fold FROM users "
           "WHERE CAST(username AS TEXT) = 'vitima10'")
check(val(_row, 'display_skeleton') == 'reinovo10'
      and val(_row, 'username_skeleton') == 'vitima10'
      and val(_row, 'username_fold') == 'vitima10',
      f'backfill preserva display novo e preenche NULLs ({_row})')
check(val(one("SELECT leader FROM clubs WHERE id = ?",
              (_cura_club,)), 'leader') == 'datado10',
      'cura no boot: sucessor datado vence NULL')
_c, r = register('ｒｅｉｎｏｖｏ１０', expect=409)
check(r.status_code == 409,
      'homoglifo do display novo segue barrado pos-backfill')

# --- 9. Documentado: LOWER Unicode + compra desligada --------------
limiter._requests.clear()
r = carol.post('/clubs/create', json={
    'name': 'Clube Águia Dez', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
check(r.status_code == 200, f'cria clube acentuado ({r.status_code})')
limiter._requests.clear()
r = ana.get('/clubs/list?q=%C3%A1guia')
check(r.status_code == 200,
      'busca acentuada 200 (acerto difere por banco, documentado)')
limiter._requests.clear()
r = ana.post('/shop/packs/pack10/checkout', json={'paid': True})
check(r.status_code == 503,
      f'compra real segue desligada 503 ({r.status_code})')

print(f'\n{_checks[0]} checks, {len(errors)} falhas'
      f' ({"Postgres" if USING_POSTGRES else "SQLite"})')
sys.exit(1 if errors else 0)
