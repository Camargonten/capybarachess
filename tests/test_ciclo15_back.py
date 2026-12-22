"""Ciclo 15 back: latencia provada + P3 da busca.

1. Diploma/badge: games/wins/checkmates/analyses/club_messages
   contam com teto na maior meta (200/50/25/50/20) — payload
   identico ao da contagem exata (referencia antiga refeita
   aqui), inclusive BLOB/empate/WHITE maiusculo/sem partidas.
2. Estatico ?v=beta339cN ganha o cache immutable (mesma regex
   do SW); versao velha/forjada/sem ?v= segue max-age=3600.
3. Indices (club_id, id) em club_messages/club_polls/
   club_tournaments/club_calendar_events + expressao
   CAST(sender AS TEXT) em club_messages (diploma club_voice).
4. Busca de jogadores/clubes trunca o termo em 40 (mesmo teto
   do ranking): 50 mil letras nao da mais 500 no SQLite e a
   busca normal nao muda.
5. Home com ETag forte por representacao + private,no-cache:
   corpo identico anonimo/logado, meta CSRF vazia, token so no
   header (inclusive no 304), Vary so Accept-Encoding nela
   (Cookie sai so do index; demais rotas mantem), 304 correto
   p/ fraco/lista/*/HEAD e 200 p/ divergente/outra variante.
6. DM com assinatura opt-in (?sig=): servidor emite a
   assinatura do payload inteiro, eco igual responde
   {"unchanged": true}; editar/excluir/renomear/trocar capa/
   mensagem nova muda a assinatura e a resposta cheia volta;
   sem ?sig o payload e o de sempre; bloqueio/nao-amigo segue
   403 mesmo com sig valida.

7. Front inline F1-F8 (integracao): loja/presente/fila com
   dono/geracao e busy por geracao, logout marca fila
   cancelada, cliente da assinatura DM (checks de arquivo,
   iguais no PG). SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo15back.db python3 tests/test_ciclo15_back.py
Bateria Postgres: mesmas expectativas semanticas; checks de
trace/tradutor so SQLite (contagem PG declarada no relatorio).
Compra real desligada, sem producao/segredos.
"""
import gzip
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo15back.db')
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
from core.config import APP_VERSION, USING_POSTGRES  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.diplomas import DIPLOMAS, diploma_metrics, diplomas_payload  # noqa: E402
from core.packs import PAYMENTS_ENABLED  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo15'
B = lambda text: text.encode('utf-8')  # noqa: E731

check(PAYMENTS_ENABLED is False, 'compra real desligada')
check(APP_VERSION == '0.9.0-beta.349', f'versao Beta 349 ({APP_VERSION})')


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    check(r.status_code == 200, f'cadastro {name} -> 200 (veio {r.status_code})')
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        rows = cur.fetchall() if cur.description else []
        conn.commit()
        return rows


def get(c, url, **kw):
    limiter._requests.clear()
    return c.get(url, **kw)


ana = register('ana15')
bia = register('bia15')
caio = register('caio15')

# --- 1. Diploma com teto na meta -----------------------------------
# Heroina acima de todas as metas, com sujeira: empate, aborto
# (winner NULL), 'WHITE' maiusculo (nao conta), vitoria de
# pretas, mate na derrota (nao conta), CHECKMATE maiusculo.
_games = []
for i in range(400):
    _winner = ('white', 'black', 'draw', None, 'WHITE')[i % 5]
    _term = ('checkmate', 'CHECKMATE', 'resign', None)[i % 4]
    _white, _black = (('ana15', 'dummy15') if i % 2
                      else ('dummy15', 'ana15'))
    _games.append((f'c15g{i}', 'ana15', _white, _black, _winner, _term))
# Bia abaixo das metas: 3 partidas, 1 vitoria com mate.
_games += [
    ('c15b1', 'bia15', 'bia15', 'caio15', 'white', 'checkmate'),
    ('c15b2', 'bia15', 'bia15', 'caio15', 'black', 'resign'),
    ('c15b3', 'bia15', 'caio15', 'bia15', 'draw', None),
]
with get_db() as conn:
    conn.executemany(
        "INSERT INTO games (id, creator_user, white_user, black_user, "
        "winner, termination_reason) VALUES (?, ?, ?, ?, ?, ?)", _games)
    if not USING_POSTGRES:
        # Gemea BLOB: CAST casa no SQLite (legado); PG nao tem BLOB.
        conn.execute(
            "INSERT INTO games (id, creator_user, white_user, black_user, "
            "winner, termination_reason) VALUES ('c15blob', 'ana15', ?, "
            "'bia15', 'white', 'checkmate')", (B('ana15'),))
    conn.execute("INSERT INTO clubs (name, leader) VALUES ('Clube C15', 'ana15')")
    _club_id = conn.execute(
        "SELECT id FROM clubs WHERE name = 'Clube C15'").fetchone()[0]
    conn.executemany(
        "INSERT INTO club_messages (club_id, sender, content) "
        "VALUES (?, 'ana15', 'oi')", [(_club_id,)] * 25)
    conn.executemany(
        "INSERT INTO club_messages (club_id, sender, content) "
        "VALUES (?, 'bia15', 'oi')", [(_club_id,)] * 2)
    conn.executemany(
        "INSERT INTO game_analysis (game_id, history_len, payload) "
        "VALUES (?, 1, '{}')", [(f'c15g{i}',) for i in range(60)])
    conn.execute(
        "INSERT INTO game_analysis (game_id, history_len, payload) "
        "VALUES ('c15b1', 1, '{}')")
    conn.commit()

_CAPS = {'games': 200, 'wins': 50, 'checkmates': 25,
         'analyses': 50, 'club_messages': 20}


def _exact_metrics(conn, username):
    """Referencia: contagens exatas do agregado antigo (sem teto)."""
    _win = ("(CAST(white_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'white') "
            "OR (CAST(black_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'black')")
    row = conn.execute(
        "SELECT COUNT(*), "
        f"SUM(CASE WHEN {_win} THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN LOWER(CAST(termination_reason AS TEXT)) LIKE '%mate%' "
        f"AND ({_win}) THEN 1 ELSE 0 END) "
        "FROM games WHERE (CAST(white_user AS TEXT) = ? "
        "OR CAST(black_user AS TEXT) = ?) "
        "AND CAST(winner AS TEXT) IN ('white','black','draw')",
        (username,) * 4 + (username, username)).fetchone()
    exact = {'games': row[0] or 0, 'wins': row[1] or 0,
             'checkmates': row[2] or 0}
    exact['club_messages'] = conn.execute(
        "SELECT COUNT(*) FROM club_messages "
        "WHERE CAST(sender AS TEXT) = ?", (username,)).fetchone()[0]
    exact['analyses'] = conn.execute(
        "SELECT COUNT(*) FROM game_analysis a JOIN games g ON g.id = a.game_id "
        "WHERE CAST(g.white_user AS TEXT) = ? OR CAST(g.black_user AS TEXT) = ?",
        (username, username)).fetchone()[0]
    return exact


for _user in ('ana15', 'bia15', 'caio15', 'ninguem15'):
    with get_db() as conn:
        _exact = _exact_metrics(conn, _user)
        _metrics = diploma_metrics(conn, _user)
        _payload = diplomas_payload(conn, _user)
    check(all(_metrics[k] == min(_exact[k], _CAPS[k]) for k in _CAPS),
          f'diploma {_user}: metricas = min(exata, meta) '
          f'(exatas {_exact})')
    _ref = {key: (min(_exact[metric], target),
                  1 if _exact[metric] >= target else 0)
            for key, metric, target, _r, _w in DIPLOMAS
            if metric in _CAPS}
    check(all((d['progress'], d['completed']) == _ref[d['key']]
              for d in _payload if d['key'] in _ref),
          f'diploma {_user}: payload identico ao da contagem exata')

with get_db() as conn:
    _ana_exact = _exact_metrics(conn, 'ana15')
check(_ana_exact['games'] > 200 and _ana_exact['wins'] > 50
      and _ana_exact['checkmates'] > 25
      and _ana_exact['analyses'] > 50
      and _ana_exact['club_messages'] > 20,
      f'fixture acima de todas as metas ({_ana_exact})')

if not USING_POSTGRES:
    with get_db() as conn:
        _traced = []
        conn.set_trace_callback(_traced.append)
        diploma_metrics(conn, 'ana15')
        conn.set_trace_callback(None)
    check(len(_traced) == 3,
          f'diploma_metrics segue 3 SQL (veio {len(_traced)})')
    _joined = ' '.join(_traced)
    check(all(f'LIMIT {n}' in _joined for n in (200, 50, 25, 20)),
          'tetos LIMIT 200/50/25/20 no SQL capturado')
    check(all(alias in _joined for alias in
              ('capped_games', 'capped_wins', 'capped_mates',
               'capped_cm', 'capped_an')),
          'subqueries com alias (PG exige alias em FROM)')
    check(all('?' not in translate_sql(s).sql for s in _traced),
          'tradutor PG: nenhum ? vazado nas consultas do diploma')

r = get(ana, '/achievements')
check(r.status_code == 200, f'/achievements -> 200 (veio {r.status_code})')
_dips = {d['key']: d for d in r.get_json()['diplomas']}
check(_dips['games_200']['progress'] == 200
      and _dips['games_200']['completed'] == 1
      and _dips['club_voice']['progress'] == 20,
      'achievements: progresso capado na meta, completed intacto')
r = get(ana, '/missions?badge=1')
check(r.status_code == 200
      and isinstance(r.get_json().get('claimable'), int),
      'badge de missoes -> 200 com claimable inteiro')

# --- 2. Cache immutable p/ beta339cN -------------------------------
# Ciclo 16: c999 saiu da lista immutable — sufixo futuro/forjado
# (acima do ciclo atual) nao ganha 7 dias; re-travado so neste
# delta, coberto em test_ciclo16_back.
for _v in ('beta350',):  # Beta 350: so o uniforme ganha immutable
    r = get(client(), f'/static/capybara-beta.css?v={_v}')
    check(r.headers.get('Cache-Control')
          == 'public, max-age=604800, immutable',
          f'estatico ?v={_v} immutable (veio {r.headers.get("Cache-Control")})')
for _v in ('beta338', 'beta340', 'beta339', 'beta339c12',
           'beta344c1', 'beta344c15', 'beta344x', 'beta344c',
           'qualquer', 'beta344 '):  # antigo/futuro/forjado: curto
    r = get(client(), '/static/capybara-beta.css?v='
            + urllib.parse.quote(_v))
    check(r.headers.get('Cache-Control') == 'public, max-age=3600',
          f'estatico ?v={_v!r} cache curto (veio {r.headers.get("Cache-Control")})')
r = get(client(), '/static/capybara-beta.css')
check(r.headers.get('Cache-Control') == 'public, max-age=3600',
      'estatico sem ?v= cache curto')

# --- 3. Indices de clube -------------------------------------------
_INDEXES = ('club_messages_club_idx', 'club_polls_club_idx',
            'club_tournaments_club_idx', 'club_calendar_events_club_idx',
            'club_messages_sender_cast_idx')
if USING_POSTGRES:
    _found = {row[0] for row in sql(
        "SELECT indexname FROM pg_indexes WHERE indexname IN "
        "('club_messages_club_idx', 'club_polls_club_idx', "
        "'club_tournaments_club_idx', 'club_calendar_events_club_idx', "
        "'club_messages_sender_cast_idx')")}
else:
    _found = {row[0] for row in sql(
        "SELECT name FROM sqlite_master WHERE type = 'index'")}
for _name in _INDEXES:
    check(_name in _found, f'indice {_name} existe apos o boot')


def _plan(statement, params=()):
    with get_db() as conn:
        if USING_POSTGRES:
            conn.execute("SET LOCAL enable_seqscan = off")
            rows = conn.execute('EXPLAIN ' + statement, params).fetchall()
            conn.rollback()
        else:
            rows = conn.execute(
                'EXPLAIN QUERY PLAN ' + statement, params).fetchall()
    return ' '.join(str(col) for row in rows for col in row)


check('club_messages_club_idx' in _plan(
    "SELECT COUNT(*) FROM club_messages WHERE club_id = ?", (_club_id,)),
    'EXPLAIN contagem de mensagens usa club_messages_club_idx')
check('club_messages_club_idx' in _plan(
    "SELECT id, sender, content, sent_at FROM club_messages "
    "WHERE club_id = ? ORDER BY id DESC LIMIT 51", (_club_id,)),
    'EXPLAIN pagina de mensagens usa club_messages_club_idx')
check('club_polls_club_idx' in _plan(
    "SELECT id FROM club_polls WHERE club_id = ? ORDER BY id DESC",
    (_club_id,)), 'EXPLAIN enquetes usa club_polls_club_idx')
check('club_tournaments_club_idx' in _plan(
    "SELECT id FROM club_tournaments WHERE club_id = ? ORDER BY id DESC",
    (_club_id,)), 'EXPLAIN torneios usa club_tournaments_club_idx')
check('club_calendar_events_club_idx' in _plan(
    "SELECT id FROM club_calendar_events WHERE club_id = ?", (_club_id,)),
    'EXPLAIN calendario usa club_calendar_events_club_idx')
check('club_messages_sender_cast_idx' in _plan(
    "SELECT COUNT(*) FROM (SELECT 1 FROM club_messages "
    "WHERE CAST(sender AS TEXT) = ? LIMIT 20) AS capped_cm", ('ana15',)),
    'EXPLAIN club_voice usa club_messages_sender_cast_idx')

init_db()  # boot de novo: CREATE INDEX IF NOT EXISTS nao quebra
check(True, 'init_db repetido (indices idempotentes) sem erro')

# --- 4. Busca com termo truncado em 40 -----------------------------
sql("UPDATE users SET display_name = 'João Bia' WHERE username = 'bia15'")
r = get(ana, '/users/search?query=bia15')
check(r.status_code == 200
      and any(u['username'] == 'bia15' for u in r.get_json()['users']),
      'busca normal acha bia15')
r = get(ana, '/users/search?query=joao')
check(r.status_code == 200
      and any(u['username'] == 'bia15' for u in r.get_json()['users']),
      'busca sem acento segue achando (segunda passada)')
_bia_id = sql("SELECT id FROM users WHERE username = 'bia15'")[0][0]
r = get(ana, f'/users/search?query=%23{_bia_id}')
check(r.status_code == 200
      and any(u['username'] == 'bia15' for u in r.get_json()['users']),
      'busca #id segue igual')
sql("INSERT INTO user_blocks (blocker, blocked) VALUES ('caio15', 'ana15')")
r = get(ana, '/users/search?query=caio15')
check(r.status_code == 200
      and not any(u['username'] == 'caio15' for u in r.get_json()['users']),
      'bloqueado segue fora da busca')
sql("DELETE FROM user_blocks WHERE blocker = 'caio15' AND blocked = 'ana15'")
for _label, _term in (('50 mil letras', 'a' * 50000),
                      ('100 mil letras', 'a' * 100000),
                      ('% repetido', '%' * 50000),
                      ('_ repetido', '_' * 50000),
                      ('# gigante', '#' + '9' * 5000),
                      ('digitos gigantes', '9' * 5000)):
    r = get(ana, '/users/search?query=' + urllib.parse.quote(_term))
    check(r.status_code == 200 and r.get_json()['users'] == [],
          f'busca {_label} -> 200 lista vazia (veio {r.status_code})')

_long_club = 'Clube ' + 'a' * 44  # 50 caracteres
sql("INSERT INTO clubs (name, leader) VALUES (?, 'ana15')", (_long_club,))
r = get(ana, '/clubs/list?q=' + urllib.parse.quote('clube c15'))
check(r.status_code == 200
      and any(c['name'] == 'Clube C15' for c in r.get_json()['clubs']),
      'busca de clube normal segue igual')
r = get(ana, '/clubs/list?q=' + urllib.parse.quote(_long_club.lower()))
check(r.status_code == 200
      and any(c['name'] == _long_club for c in r.get_json()['clubs']),
      'busca de clube com nome > 40 acha pelo trecho truncado')
r = get(ana, '/clubs/list?q=' + 'a' * 100000)
check(r.status_code == 200, f'clubes q gigante -> 200 (veio {r.status_code})')

# --- 5. Home ETag + private,no-cache -------------------------------
_anon = client()
r_gz = get(_anon, '/', headers={'Accept-Encoding': 'gzip'})
check(r_gz.status_code == 200
      and r_gz.headers.get('Content-Encoding') == 'gzip',
      'home gzip -> 200')
check(r_gz.headers.get('Cache-Control') == 'private, no-cache',
      f'home Cache-Control private,no-cache (veio {r_gz.headers.get("Cache-Control")})')
_etag_gz = r_gz.headers.get('ETag') or ''
check(re.fullmatch(r'"[0-9a-f]{64}"', _etag_gz) is not None,
      f'home ETag forte (veio {_etag_gz!r})')
check(r_gz.headers.get('Vary') == 'Accept-Encoding',
      f'home Vary so Accept-Encoding (veio {r_gz.headers.get("Vary")!r})')
_body = gzip.decompress(r_gz.data)
check(b'name="csrf-token" content=""' in _body
      or b'content="" name="csrf-token"' in _body,
      'home meta CSRF vazia (token nao vaza no corpo)')
r_id = get(_anon, '/', headers={'Accept-Encoding': 'identity'})
check(r_id.status_code == 200 and r_id.data == _body,
      'home identity: corpo identico ao gzip descomprimido')
_etag_id = r_id.headers.get('ETag') or ''
check(_etag_id and _etag_id != _etag_gz,
      'ETag identity difere do gzip (por representacao)')

r = get(_anon, '/', headers={'Accept-Encoding': 'gzip',
                             'If-None-Match': _etag_gz})
check(r.status_code == 304 and r.data == b'',
      f'If-None-Match igual -> 304 vazio (veio {r.status_code})')
check(r.headers.get('ETag') == _etag_gz
      and r.headers.get('Cache-Control') == 'private, no-cache'
      and r.headers.get('Vary') == 'Accept-Encoding',
      '304 carrega ETag/Cache-Control/Vary')
check('X-CSRF-Token' in r.headers,
      '304 carrega X-CSRF-Token (vazio p/ anonimo, como no 200)')
for _label, _inm in (('fraco W/', 'W/' + _etag_gz),
                     ('lista', '"outro", ' + _etag_gz),
                     ('*', '*')):
    r = get(_anon, '/', headers={'Accept-Encoding': 'gzip',
                                 'If-None-Match': _inm})
    check(r.status_code == 304, f'If-None-Match {_label} -> 304')
r = get(_anon, '/', headers={'Accept-Encoding': 'gzip',
                             'If-None-Match': '"divergente"'})
check(r.status_code == 200 and r.data == r_gz.data,
      'If-None-Match divergente -> 200 inteiro identico')
r = get(_anon, '/', headers={'Accept-Encoding': 'gzip',
                             'If-None-Match': _etag_id})
check(r.status_code == 200 and r.data == r_gz.data,
      'ETag da outra variante (identity) -> 200 gzip inteiro')
r = get(_anon, '/?desafio=abc', headers={'Accept-Encoding': 'gzip',
                                         'If-None-Match': _etag_gz})
check(r.status_code == 304, 'home com query revalida igual (corpo mesmo)')
limiter._requests.clear()
r = _anon.head('/', headers={'Accept-Encoding': 'gzip'})
check(r.status_code == 200 and r.data == b''
      and r.headers.get('ETag') == _etag_gz,
      'HEAD home -> 200 sem corpo, mesmo ETag')
limiter._requests.clear()
r = _anon.head('/', headers={'Accept-Encoding': 'gzip',
                             'If-None-Match': _etag_gz})
check(r.status_code == 304, 'HEAD com If-None-Match -> 304')

r_ana_home = get(ana, '/', headers={'Accept-Encoding': 'identity'})
check(r_ana_home.status_code == 200 and r_ana_home.data == _body,
      'home logado: corpo identico ao anonimo')
_token = r_ana_home.headers.get('X-CSRF-Token') or ''
check(bool(_token), 'home logado: X-CSRF-Token no header')
r = get(ana, '/', headers={'Accept-Encoding': 'identity',
                           'If-None-Match': _etag_id})
check(r.status_code == 304
      and (r.headers.get('X-CSRF-Token') or '') == _token,
      '304 logado: token fresco da sessao segue no header')
r = get(ana, '/auth/me')
check('Cookie' in (r.headers.get('Vary') or ''),
      'rota comum mantem Vary: Cookie (strip so no index)')

# --- 6. DM assinatura opt-in ---------------------------------------
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana15', 'bia15', 'accepted')")
sql("INSERT INTO messages (sender, recipient, content) "
    "VALUES ('bia15', 'ana15', 'oi ana')")
sql("INSERT INTO messages (sender, recipient, content) "
    "VALUES ('ana15', 'bia15', 'oi bia')")
_dm_url = '/messages?user=ana15&friend=bia15'
r = get(ana, _dm_url)
_dm = r.get_json()
check(r.status_code == 200
      and set(_dm) == {'messages', 'friend_display_name',
                       'friend_banner', 'friend_frame'},
      'DM sem ?sig: payload de sempre, sem campo novo')
r = get(ana, _dm_url + '&sig=')
_dm = r.get_json()
_sig = _dm.get('sig') or ''
check(r.status_code == 200 and len(_dm['messages']) == 2
      and re.fullmatch(r'[0-9a-f]{16}', _sig) is not None,
      f'DM com ?sig= vazio: cheia + assinatura (veio {_sig!r})')
r = get(ana, _dm_url + '&sig=' + _sig)
check(r.status_code == 200 and r.get_json() == {'unchanged': True}
      and len(r.data) < 30,
      f'DM ociosa: unchanged ~20 B (veio {len(r.data)} B)')
r = get(ana, _dm_url + '&sig=zzz')
check(r.status_code == 200 and r.get_json().get('sig') == _sig
      and len(r.get_json()['messages']) == 2,
      'DM sig invalida: cheia + sig atual')

_own_id = [m['id'] for m in _dm['messages']
           if m['sender'] == 'ana15'][0]
limiter._requests.clear()
r = ana.post(f'/messages/{_own_id}/edit',
             json={'content': 'oi bia (editado)'})
check(r.status_code == 200, 'editar DM propria -> 200')
r = get(ana, _dm_url + '&sig=' + _sig)
_dm2 = r.get_json()
check('unchanged' not in _dm2
      and any(m['content'] == 'oi bia (editado)'
              for m in _dm2['messages'])
      and _dm2.get('sig') not in (None, _sig),
      'edicao muda a assinatura: resposta cheia com texto novo')
_sig = _dm2['sig']

limiter._requests.clear()
r = ana.post(f'/messages/{_own_id}/delete', json={})
check(r.status_code == 200, 'apagar DM propria -> 200')
r = get(ana, _dm_url + '&sig=' + _sig)
_dm2 = r.get_json()
check('unchanged' not in _dm2 and len(_dm2['messages']) == 1,
      'exclusao muda a assinatura: cheia sem a mensagem')
_sig = _dm2['sig']

sql("UPDATE users SET display_name = 'Bia Nova' WHERE username = 'bia15'")
r = get(ana, _dm_url + '&sig=' + _sig)
_dm2 = r.get_json()
check(_dm2.get('friend_display_name') == 'Bia Nova'
      and 'unchanged' not in _dm2,
      'renomear amigo muda a assinatura: cheia com nome novo')
_sig = _dm2['sig']

sql("UPDATE users SET active_banner = 'banner_cafe' "
    "WHERE username = 'bia15'")
r = get(ana, _dm_url + '&sig=' + _sig)
_dm2 = r.get_json()
check(_dm2.get('friend_banner') == 'banner_cafe'
      and 'unchanged' not in _dm2,
      'trocar capa do amigo muda a assinatura')
_sig = _dm2['sig']

sql("INSERT INTO messages (sender, recipient, content) "
    "VALUES ('bia15', 'ana15', 'chegou outra')")
r = get(ana, _dm_url + '&sig=' + _sig)
_dm2 = r.get_json()
check('unchanged' not in _dm2 and len(_dm2['messages']) == 2,
      'mensagem nova muda a assinatura')
_sig = _dm2['sig']
r = get(ana, _dm_url + '&sig=' + _sig)
check(r.get_json() == {'unchanged': True},
      'poll seguinte volta ao unchanged')

sql("INSERT INTO user_blocks (blocker, blocked) VALUES ('bia15', 'ana15')")
r = get(ana, _dm_url + '&sig=' + _sig)
check(r.status_code == 403,
      f'bloqueio com sig valida segue 403 (veio {r.status_code})')
sql("DELETE FROM user_blocks WHERE blocker = 'bia15' AND blocked = 'ana15'")
r = get(caio, '/messages?user=caio15&friend=ana15&sig=' + _sig)
check(r.status_code == 403,
      f'nao-amigo com sig de outra conversa segue 403 (veio {r.status_code})')


# Front inline (integracao Ciclo 15): F1-F8 do impl-back aplicados
# no template, sem id/frase/asset novo; busy por geracao e resposta
# da conta anterior nao grava/alerta/abre na seguinte.
_tpl15 = open(os.path.join(
    ROOT, 'templates', 'index.html', 'index.html'),
    encoding='utf-8').read()
def _seg15(inicio, fim):
    return _tpl15[_tpl15.index(inicio):_tpl15.index(fim,
        _tpl15.index(inicio))]
_equip15 = _seg15('function equipItem', 'function renderAchievements()')
_buy15 = _seg15('function purchaseItem', 'function redeemCode')
check('let shopActionBusyGeneration = -1;' in _tpl15
      and all('(shopActionBusy && shopActionBusyGeneration === generation)' in seg
              and 'username: owner' in seg
              and seg.count('sessionStillCurrent(owner, generation)') == 2
              and 'if (shopActionBusyGeneration === generation) shopActionBusy = false;' in seg
              for seg in (_equip15, _buy15)),
      'front F1: equipar/comprar busy/guarda dono/geracao')
_redeem15 = _seg15('function redeemCode', 'function searchRanking')
check('let redeemBusyGeneration = -1;' in _tpl15
      and '(redeemBusy && redeemBusyGeneration === generation)' in _redeem15
      and 'username: owner' in _redeem15
      and _redeem15.count('sessionStillCurrent(owner, generation)') == 2
      and 'if (redeemBusyGeneration === generation) redeemBusy = false;' in _redeem15,
      'front F2: resgatar codigo busy/guarda dono/geracao')
_resp15 = _seg15('function respondToGift', 'function playGiftReveal')
check('let giftRespondBusyGeneration = -1;' in _tpl15
      and '(giftRespondBusy && giftRespondBusyGeneration === generation)' in _resp15
      and _resp15.count('sessionStillCurrent(owner, generation)') == 2
      and _resp15.index('sessionStillCurrent(owner, generation)')
          < _resp15.index('refreshNotifications();')
      and 'if (giftRespondBusyGeneration === generation) giftRespondBusy = false;' in _resp15,
      'front F3: responder presente busy/guarda dono/geracao')
_send15 = _seg15('async function sendGift', 'let adminGiftClaimBusy')
check('let giftSendingGeneration = -1;' in _tpl15
      and '(giftSending && giftSendingGeneration === generation)' in _send15
      and _send15.index('const recipient = giftRecipientName;')
          < _send15.index('await uiConfirm')
      and _send15.index("const message = document.getElementById('gift-message').value;")
          < _send15.index('await uiConfirm')
      and _send15.count('sessionStillCurrent(owner, generation)') == 3
      and 'if (giftSendingGeneration === generation) giftSending = false;' in _send15,
      'front F4: enviar presente captura antes do confirm e guarda')
_join15 = _seg15('async function joinRankedQueue',
                 'function pollRankedQueue')
check('let rankedJoinInFlightGeneration = -1;' in _tpl15
      and '(rankedJoinInFlight && rankedJoinInFlightGeneration === generation)' in _join15
      and _join15.index('const owner = userData.username')
          < _join15.index('await uiConfirm')
      and _join15.count('sessionStillCurrent(owner, generation)') == 4
      and 'if (rankedJoinInFlightGeneration === generation) rankedJoinInFlight = false;' in _join15,
      'front F5: entrar na fila guarda apos cada await')
_poll15 = _seg15('function pollRankedQueue',
                 'function resyncClockOnReturn')
check('let rankedQueuePollInFlightGeneration = -1;' in _tpl15
      and '(rankedQueuePollInFlight && rankedQueuePollInFlightGeneration === generation)' in _poll15
      and 'rankedQueueCancelled || !sessionStillCurrent(owner, generation)' in _poll15
      and 'if (rankedQueuePollInFlightGeneration === generation) rankedQueuePollInFlight = false;' in _poll15,
      'front F6: poll da fila nao abre jogo nem reenfileira outra conta')
_logout15 = _seg15('async function logout(', 'async function logoutAllDevices')
check('rankedQueueCancelled = true;  // Ciclo 15' in _logout15
      and _logout15.index('clearInterval(rankedQueuePollInterval);')
          < _logout15.index('rankedQueueCancelled = true;  // Ciclo 15'),
      'front F7: logout marca fila cancelada p/ poll em voo')
_dm15 = _seg15('function openChat', 'const deletingMessageIds')
check("let dmServerSig = '', dmServerSigKey = '';" in _tpl15
      and _dm15.count("dmServerSig = ''; dmServerSigKey = '';  // Ciclo 15") == 1
      and "dmServerSig = ''; dmServerSigKey = '';  // Ciclo 15" in _logout15
      and "const sigKey = ownerAtFetch + '|' + friendAtFetch;" in _dm15
      and "&sig=${encodeURIComponent(dmServerSigKey === sigKey ? dmServerSig : '')}" in _dm15
      and 'if (data.unchanged) return;' in _dm15
      and 'if (data.sig) { dmServerSig = data.sig; dmServerSigKey = sigKey; }' in _dm15
      and _dm15.index('if (data.unchanged) return;')
          > _dm15.index('friendAtFetch !== selectedFriend'),
      'front F8: cliente DM manda sig, unchanged nao remonta, zera troca/logout')
check(_tpl15.count('sessionStillCurrent(') == 140  # Beta 349: badges/visto guardados; ciclo 16: 135
      and _tpl15.count('escapeHtml(') == 355
      and _tpl15.count('innerHTML') == 107,
      'front F1-F8: +16 guardas, sem escapeHtml/innerHTML novo')

print(f'\n{_checks[0] - len(errors)}/{_checks[0]} checks')
if errors:
    print('FALHAS:', *errors, sep='\n - ')
    sys.exit(1)
print('OK')
