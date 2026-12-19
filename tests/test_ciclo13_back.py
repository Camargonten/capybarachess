"""Ciclo 13 back: adversarial P2/P3 (bloqueio x entrada/chat do
clube, reservado com acento, bio ponto Unicode, offset alem do
teto, enquete variation selector), overview inventario sem JOIN
(gatilho total_users, +1 consulta so com gemea), payload clube
defer=utilities,management + section=utilities|management
(opt-in; sem parametro byte a byte), visitante sem war_points/
contagens zeradas, campos mortos slim, perfil fields=modal +
fusoes amizade/online/vitrine, clubs/list fields=id_name.
Front inline F1-F9 aplicado na integracao (defer/toggle/
placeholder c/ as 3 armadilhas, guarda dono/geracao na
paginacao e no loadActiveClub, fields=modal/id_name) e travado
nos checks de front no fim desta suite.

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo13back.db python3 tests/test_ciclo13_back.py
Bateria Postgres (mesmas expectativas semanticas, banco
descartavel): DATABASE_URL=postgres://... (compra real
desligada, sem producao/segredos). Sujeira de TIPO (BLOB) so
SQLite; no PG a fixture roda a parte semantica e a referencia
do overview e calculada das linhas reais.
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo13back.db')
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
from core.config import USING_POSTGRES  # noqa: E402
from core.constants import SHOP_ITEMS  # noqa: E402
from core.db import get_db  # noqa: E402
from core.packs import PAYMENTS_ENABLED  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import hash_password, is_reserved_name, limiter  # noqa: E402
from blueprints.admin import _admin_overview_users, _safe_int  # noqa: E402
from blueprints.social import (  # noqa: E402
    _CLUB_EXTRA_CORE_KEYS, _CLUB_EXTRA_MANAGEMENT_KEYS,
    _CLUB_EXTRA_UTILITIES_KEYS, _club_extra_payload)

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo13'
NOW = datetime.datetime(2026, 12, 19, 12, 0, 0, 500000,
                        tzinfo=datetime.timezone.utc)
B = lambda text: text.encode('utf-8')  # noqa: E731

check(PAYMENTS_ENABLED is False, 'compra real desligada')


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, expect=200):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    check(r.status_code == expect,
          f'cadastro {name!r} -> {expect} (veio {r.status_code})')
    return c, r


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        return cur.fetchall() if cur.description else []


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def val(row, key):
    return row[key] if row is not None else None


def post(c, url, payload=None):
    limiter._requests.clear()
    return c.post(url, json=payload or {})


def get(c, url):
    limiter._requests.clear()
    return c.get(url)


# --- 0. Unidade: reservado com acento ------------------------------
for _name in ('supórte', 'mód', 'ádmin', 'óficial', 'stáff',
              'capybará', 'equípe', 'ajúda', 'moderádor',
              'Supórte Oficial', 'capivarão', 'móderação'):
    check(is_reserved_name(_name), f'reservado acentuado {_name!r}')
for _name in ('módulo', 'ajudante', 'suportefan', 'Equipe do Bairro',
              'moderno12', 'mariaé', 'Ajuda no Xadrez'):
    check(not is_reserved_name(_name), f'livre {_name!r}')

# --- 1. Overview: inventario sem JOIN x referencia antiga ----------
# Fixture suja: gemea TEXT+BLOB, gemea invertida (usuario BLOB),
# dois usuarios mesmo CAST inventarios diferentes, mesmo
# inventario um com gemea outro sem, fronteira top-10/first_id,
# NULL/BLOB/malformado com gemea, presenca orfa duplicada, NULL
# duplicada, gemea invalida sem usuario. c>=3 de presenca e
# impossivel sob a PK (so TEXT+BLOB casam no CAST); a formula
# (c-1) com c=3 e provada na tabela temporaria abaixo e a
# multiplicacao 2 usuarios x 2 presencas na fixture.
_OV = [
    # username, inventory, presences
    ('tri13', '["item13_a", "item13_b"]', ['tri13', B('tri13')]),
    ('solo13', '["item13_a", "item13_b"]', ['solo13']),
    (B('inv13'), '["item13_c"]', ['inv13', B('inv13')]),
    ('dup13', '["item13_d"]', ['dup13', B('dup13')]),
    # Dois usuarios mesmo CAST: impossivel sob o indice unico
    # LOWER(username) (TEXT x BLOB colidem) — gemea e so presenca.
    ('dupb13', '["item13_e"]', []),
    ('nulo13', None, ['nulo13', B('nulo13')]),
    ('blobinv13', B('["item13_f"]'), ['blobinv13', B('blobinv13')]),
    ('mal13', 'lixo[', ['mal13', B('mal13')]),
    ('top13a', json.dumps([f'top13_{i:02d}' for i in range(1, 10)]),
     []),
    ('top13b', '["top13_10"]', []),
    ('top13c', '["top13_11"]', ['top13c', B('top13c')]),
    ('top13d', '["top13_12"]', []),
]
for _u, _inv, _pres in _OV:
    if USING_POSTGRES and (isinstance(_u, bytes)
                           or isinstance(_inv, bytes)):
        continue
    sql("INSERT INTO users (username, display_name, password, "
        "coins, pentacoins, rating, inventory) "
        "VALUES (?, 'Ov', 'x', 10, 0, 400, ?)", (_u, _inv))
    for _p in _pres:
        if USING_POSTGRES and isinstance(_p, bytes):
            continue
        sql("INSERT INTO user_presence (username, last_seen_at) "
            "VALUES (?, '2026-12-19 11:59:00')", (_p,))
if not USING_POSTGRES:
    # Presenca orfa duplicada + NULL duplicada + gemea invalida
    # sem usuario: nao somam nada nem levantam erro novo.
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES ('orf13', '2026-12-19 11:59:00')")
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, '2026-12-19 11:59:00')", (B('orf13'),))
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (NULL, '2026-12-19 11:59:00')")
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (NULL, '2026-12-19 11:58:00')")
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, '2026-12-19 11:59:00')", (B('orf\xff13'),))
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "SELECT CAST(x'6f7266ff3133' AS TEXT), "
        "'2026-12-19 11:59:00'")


def _ref_inventory():
    """Logica antiga: GROUP BY sobre o JOIN com presenca."""
    total = coins = penta = 0
    counts, first = {}, {}
    for row in sql(
            "SELECT u.inventory AS inventory, COUNT(*) AS n, "
            "MIN(u.id) AS first_id FROM users u "
            "LEFT JOIN user_presence p "
            "ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT) "
            "GROUP BY u.inventory"):
        n = _safe_int(row['n'])
        first_id = _safe_int(row['first_id'])
        try:
            inv = json.loads(row['inventory'] or '[]')
        except (TypeError, ValueError):
            continue
        if not isinstance(inv, list):
            continue
        seen = set()
        for pos, item_id in enumerate(inv):
            if isinstance(item_id, str) and item_id \
                    and item_id not in seen:
                seen.add(item_id)
                total += n
                counts[item_id] = counts.get(item_id, 0) + n
                cand = (first_id, pos)
                if item_id not in first or cand < first[item_id]:
                    first[item_id] = cand
                if item_id in SHOP_ITEMS:
                    coins += _safe_int(SHOP_ITEMS[item_id], 0) * n
                elif item_id in PENTACOIN_ITEMS:
                    penta += _safe_int(PENTACOIN_ITEMS[item_id], 0) * n
    top = sorted(
        [{'item_id': k, 'owners': v,
          'currency': ('pentacoin' if k in PENTACOIN_ITEMS
                       else 'camarcoin'),
          'price': PENTACOIN_ITEMS.get(k, SHOP_ITEMS.get(k, 0))}
         for k, v in counts.items()],
        key=lambda x: (-x['owners'], first[x['item_id']]))[:10]
    return {'top_items': top, 'total_unlocked_items': total,
            'catalog_value_coins': coins,
            'catalog_value_penta': penta}


with get_db() as _conn:
    _ov = _admin_overview_users(_conn, NOW)
_ref = _ref_inventory()
for _key in _ref:
    check(_ov[_key] == _ref[_key],
          f'overview {_key} identico a referencia JOIN')
check(json.dumps({k: _ov[k] for k in _ref}, sort_keys=True)
      == json.dumps(_ref, sort_keys=True),
      'overview inventario byte a byte (json sort_keys)')
if not USING_POSTGRES:
    _top_ids = [t['item_id'] for t in _ov['top_items']]
    check(_ov['top_items'][0]['owners'] == 3
          and 'top13_11' in _top_ids
          and 'top13_10' not in _top_ids,
          'fronteira top-10: gemea sobe top13_11, top13_10 fora')
    # Formula (c-1) com c=3 em tabela temporaria (PK real so
    # permite TEXT+BLOB): mesma forma de SQL da correcao.
    with get_db() as _conn:
        _conn.execute("CREATE TEMP TABLE pres13 (username)")
        _conn.execute("CREATE TEMP TABLE users13 (username, "
                      "inventory)")
        for _v in ('c3', B('c3'), B('c3x')):
            _conn.execute("INSERT INTO pres13 VALUES (?)", (_v,))
        _conn.execute("UPDATE pres13 SET username = 'c3' "
                      "WHERE CAST(username AS TEXT) = 'c3x'")
        _conn.execute("INSERT INTO users13 VALUES ('c3', 'inv')")
        _extra = _conn.execute(
            "SELECT SUM(d.c - 1) AS extra FROM users13 u "
            "JOIN (SELECT CAST(username AS TEXT) AS k, "
            "COUNT(*) AS c FROM pres13 "
            "GROUP BY CAST(username AS TEXT) "
            "HAVING COUNT(*) > 1) d "
            "ON CAST(u.username AS TEXT) = d.k").fetchone()
        check(_safe_int(_extra['extra']) == 2,
              'formula extra c=3 soma 2')
        _conn.execute("DROP TABLE pres13")
        _conn.execute("DROP TABLE users13")
    # Trace: sem JOIN no inventario; extra exatamente 1x com
    # gemea, 0x sem gemea casada; contagem exata da funcao.
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_overview_users(_conn, NOW)
        _conn.set_trace_callback(None)
    _inv_q = [t for t in _traces if 'GROUP BY inventory' in t]
    _extra_q = [t for t in _traces if 'HAVING COUNT(*) > 1' in t]
    check(len(_inv_q) == 1 and 'JOIN' not in _inv_q[0],
          'trace inventario sem JOIN 1x')
    check(len(_extra_q) == 1, 'trace extra gemea exatamente 1x')
    check(len(_traces) == 6, 'overview users SQL exato c/ gemea 6')
    sql("DELETE FROM user_presence WHERE username <> "
        "CAST(username AS TEXT)")
    sql("DELETE FROM user_presence WHERE username IS NULL")
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_overview_users(_conn, NOW)
        _conn.set_trace_callback(None)
    check(not [t for t in _traces if 'HAVING COUNT(*) > 1' in t],
          'trace sem gemea: extra nao roda')
    check(len(_traces) == 5, 'overview users SQL exato s/ gemea 5')

# --- 2. Contas/clubes base -----------------------------------------
ana, _ = register('ana13')
beto, _ = register('beto13')
carla, _ = register('carla13')
davi, _ = register('davi13')
eva, _ = register('eva13')
fabio, _ = register('fabio13')
gabi, _ = register('gabi13')
heitor, _ = register('heitor13')
for _n in ('ana13', 'beto13', 'carla13', 'davi13', 'eva13',
           'fabio13', 'gabi13', 'heitor13'):
    sql("UPDATE users SET coins = 100000, google_sub = ? "
        "WHERE username = ?", (f'g-{_n}', _n))

r = post(ana, '/clubs/create', {'name': 'Clube Treze',
                                'description': 'teste',
                                'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Treze ({r.status_code})')
club_id = (r.get_json() or {}).get('club_id')
for _n in ('beto13', 'carla13', 'fabio13'):
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')", (club_id, _n))
r = post(ana, '/clubs/create', {'name': 'Clube Aprovacao13',
                                'description': 'teste',
                                'badge_id': 1,
                                'privacy': 'private_approval'})
appr_id = (r.get_json() or {}).get('club_id')
check(r.status_code == 200, 'cria clube aprovacao')
r = post(ana, '/clubs/create', {'name': 'Clube Senha13',
                                'description': 'teste',
                                'badge_id': 1,
                                'privacy': 'private_password',
                                'password': 'senha-clube-13'})
pwd_id = (r.get_json() or {}).get('club_id')
check(r.status_code == 200, f'cria clube senha ({r.status_code})')

# --- 3. P2: bloqueado nao entra no clube do bloqueador -------------
post(ana, '/users/block', {'username': 'davi13'})
r = post(davi, '/clubs/join', {'club_id': club_id})
check(r.status_code == 404, f'bloqueado join publico 404 ({r.status_code})')
_code = val(one("SELECT invite_code FROM clubs WHERE id = ?",
                (club_id,)), 'invite_code')
_uses = val(one("SELECT invite_code_uses FROM clubs WHERE id = ?",
                (club_id,)), 'invite_code_uses')
r = post(davi, '/clubs/join-by-code', {'code': _code})
check(r.status_code == 404, f'bloqueado codigo 404 ({r.status_code})')
check(val(one("SELECT invite_code_uses FROM clubs WHERE id = ?",
              (club_id,)), 'invite_code_uses') == _uses,
      'codigo nao consumiu uso')
r = post(davi, '/clubs/join', {'club_id': appr_id})
check(r.status_code == 404
      and one("SELECT 1 AS x FROM club_join_requests "
              "WHERE club_id = ? AND username = 'davi13'",
              (appr_id,)) is None,
      'bloqueado aprovacao 404 sem pedido')
r = post(davi, '/clubs/join', {'club_id': pwd_id,
                               'password': 'senha-clube-13'})
check(r.status_code == 404, f'bloqueado senha certa 404 ({r.status_code})')
check(one("SELECT 1 AS x FROM club_members WHERE username = 'davi13' "
          "AND club_id IN (?, ?, ?)",
          (club_id, appr_id, pwd_id)) is None,
      'bloqueado nao virou membro em nenhum caminho')
# Sentido inverso: quem bloqueou o lider tambem nao entra.
post(eva, '/users/block', {'username': 'ana13'})
r = post(eva, '/clubs/join', {'club_id': club_id})
check(r.status_code == 404, 'quem bloqueou lider nao entra')
r = post(eva, '/clubs/join', {'club_id': pwd_id,
                              'password': 'senha-clube-13'})
check(r.status_code == 404, 'quem bloqueou lider nao entra c/ senha')
# Aprovacao: pedido anterior ao bloqueio nao aprova depois.
r = post(gabi, '/clubs/join', {'club_id': appr_id})
check(r.status_code == 200
      and (r.get_json() or {}).get('pending_approval'),
      'gabi pede aprovacao')
post(ana, '/users/block', {'username': 'gabi13'})
r = post(ana, f'/clubs/{appr_id}/join_requests/respond',
         {'username': 'gabi13', 'accept': True})
check(r.status_code == 404, f'aprovar bloqueado 404 ({r.status_code})')
check(one("SELECT 1 AS x FROM club_members WHERE club_id = ? "
          "AND username = 'gabi13'", (appr_id,)) is None,
      'aprovado bloqueado nao entrou')
# Terceiro sem bloqueio entra normal (publico e codigo).
r = post(heitor, '/clubs/join', {'club_id': club_id})
check(r.status_code == 200, 'terceiro entra publico')
sql("DELETE FROM club_members WHERE club_id = ? "
    "AND username = 'heitor13'", (club_id,))
r = post(heitor, '/clubs/join-by-code', {'code': _code})
check(r.status_code == 200, 'terceiro entra por codigo')
sql("DELETE FROM club_members WHERE club_id = ? "
    "AND username = 'heitor13'", (club_id,))

# --- 4. P3: chat do clube x bloqueio --------------------------------
r = post(carla, f'/clubs/{club_id}/message',
         {'content': 'segredo bloqueado 13'})
check(r.status_code == 200, f'carla posta no clube ({r.status_code})')
_msg_id = val(one("SELECT id FROM club_messages WHERE club_id = ? "
                  "AND sender = 'carla13' ORDER BY id DESC",
                  (club_id,)), 'id')
post(beto, '/users/block', {'username': 'carla13'})
for _label, _url in (
        ('slim', f'/clubs/{club_id}?members_limit=50&messages_limit=30'),
        ('cheio', f'/clubs/{club_id}'),
        ('section', f'/clubs/{club_id}?section=messages&messages_limit=30')):
    r = get(beto, _url)
    _msgs = (r.get_json() or {}).get('messages') or []
    check(all('segredo bloqueado' not in (m.get('content') or '')
              for m in _msgs),
          f'chat {_label} sem mensagem de bloqueada')
r = get(fabio, f'/clubs/{club_id}?members_limit=50')
check(any('segredo bloqueado' in (m.get('content') or '')
          for m in (r.get_json() or {}).get('messages') or []),
      'terceiro membro segue vendo a mensagem')
r = post(beto, f'/clubs/{club_id}/messages/{_msg_id}/like')
check(r.status_code == 404, f'curtir bloqueada 404 ({r.status_code})')
r = post(fabio, f'/clubs/{club_id}/messages/{_msg_id}/like')
check(r.status_code == 200, 'terceiro curte normal')
# Fixada de bloqueada some p/ quem bloqueou.
r = post(ana, f'/clubs/{club_id}/pin', {'message_id': _msg_id})
check(r.status_code == 200, 'ana fixa mensagem da carla')
r = get(beto, f'/clubs/{club_id}?members_limit=50')
check(((r.get_json() or {}).get('extra') or {})
      .get('pinned_message') is None,
      'fixada de bloqueada some p/ quem bloqueou')
r = get(fabio, f'/clubs/{club_id}?members_limit=50')
check((((r.get_json() or {}).get('extra') or {})
       .get('pinned_message') or {}).get('content')
      == 'segredo bloqueado 13',
      'fixada segue p/ terceiro')

# --- 5. Reservado/bio nas rotas --------------------------------------
register('supórte', expect=400)
r = post(fabio, '/profile/name', {'display_name': 'Ádmin'})
check(r.status_code == 400, 'display Ádmin 400')
r = post(fabio, '/profile/name', {'display_name': 'Módulo'})
check(r.status_code == 200, 'display Módulo livre 200')
r = post(fabio, '/profile/name', {'display_name': 'Equipe do Bairro'})
check(r.status_code == 200, 'display Equipe do Bairro livre 200')
r = post(ana, '/clubs/create', {'name': 'Supórte',
                                'description': 'x', 'badge_id': 1,
                                'privacy': 'public'})
check(r.status_code == 400, f'clube Supórte 400 ({r.status_code})')
for _bio in ('t。me/grupo', 't․me/grupo', 't．me/grupo',
             'exemplo。com', 'bit。ly/x', 'discord。gg/x',
             't. me/grupo', 'wa. me/123'):
    r = post(fabio, '/profile/bio', {'bio': _bio})
    check(r.status_code == 400, f'bio link {_bio!r} 400 ({r.status_code})')
for _bio in ('Jogo xadrez. Com amigos', 'exemplo. com amigos',
             'Capivara fã. Bora jogar'):
    r = post(fabio, '/profile/bio', {'bio': _bio})
    check(r.status_code == 200, f'bio comum {_bio!r} 200 ({r.status_code})')

# --- 6. Offset alem do teto + enquete VS ----------------------------
for _i in range(30):
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, rated) VALUES "
        "(?, 'ana13', 'beto13', 'ana13', 'pvp', 'finished', "
        "'white', 1)", (f'c13-g{_i}',))
r = get(ana, '/players/ana13?history_only=1&offset=0')
check(len((r.get_json() or {}).get('history') or []) == 25,
      'historico offset 0 = 25')
for _off in (100001, 999999):
    r = get(ana, f'/players/ana13?history_only=1&offset={_off}')
    check((r.get_json() or {}).get('history') == [],
          f'historico offset {_off} vazio (nao duplica)')
r = get(ana, f'/clubs/{club_id}?members_limit=50&members_offset=10001')
_body = r.get_json() or {}
check(_body.get('members') == []
      and 'members_offset' not in _body
      and 'members_limit' not in _body,
      'members_offset alem do teto vazio + sem eco slim')
r = post(ana, f'/clubs/{club_id}/polls',
         {'question': 'Bora?', 'options': ['Sim', 'Sim️']})
check(r.status_code == 400, f'enquete Sim x Sim+VS 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/polls',
         {'question': 'Bora?', 'options': ['Sim', 'Sím']})
check(r.status_code == 200, f'enquete Sim x Sím 200 ({r.status_code})')

# --- 7. Payload clube: defer/section igualdade -----------------------
# Enriquece o clube: evento+rsvp, banido, guerra ativa+chat,
# torneio, feed.
_future = (datetime.datetime.now(datetime.timezone.utc)
           + datetime.timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S')
sql("INSERT INTO club_calendar_events (club_id, title, starts_at, "
    "created_by) VALUES (?, 'Treino 13', ?, 'ana13')",
    (club_id, _future))
_ev = val(one("SELECT id FROM club_calendar_events WHERE club_id = ?",
              (club_id,)), 'id')
sql("INSERT INTO club_event_rsvps (event_id, username, status) "
    "VALUES (?, 'beto13', 'going')", (_ev,))
sql("INSERT INTO club_bans (club_id, username, banned_by) "
    "VALUES (?, 'davi13', 'ana13')", (club_id,))
sql("INSERT INTO club_tournaments (club_id, name, starts_at, "
    "ends_at, status, created_by) VALUES (?, 'Torneio 13', "
    "'2026-01-01 00:00:00', '2099-01-01 00:00:00', 'open', 'ana13')",
    (club_id,))
sql("INSERT INTO club_wars (club_a, club_b, status, starts_at, "
    "ends_at, created_by) VALUES (?, ?, 'active', "
    "'2026-01-01 00:00:00', '2099-01-01 00:00:00', 'ana13')",
    (club_id, appr_id))
_war = val(one("SELECT id FROM club_wars WHERE club_a = ?",
               (club_id,)), 'id')
sql("INSERT INTO club_war_members (war_id, club_id, username) "
    "VALUES (?, ?, 'ana13')", (_war, club_id))
sql("INSERT INTO club_war_games (war_id, game_id, points_a, "
    "points_b, white_user, black_user, winner) VALUES "
    "(?, 'c13-g0', 1, 0, 'ana13', 'beto13', 'white')", (_war,))
sql("INSERT INTO club_war_messages (war_id, club_id, sender, "
    "content) VALUES (?, ?, 'ana13', 'guerra 13')", (_war, club_id))
sql("UPDATE clubs SET officer_notes = 'nota13', "
    "watchlist = 'watch13' WHERE id = ?", (club_id,))

check(not (set(_CLUB_EXTRA_CORE_KEYS)
           & set(_CLUB_EXTRA_UTILITIES_KEYS))
      and not (set(_CLUB_EXTRA_CORE_KEYS)
               & set(_CLUB_EXTRA_MANAGEMENT_KEYS))
      and not (set(_CLUB_EXTRA_UTILITIES_KEYS)
               & set(_CLUB_EXTRA_MANAGEMENT_KEYS)),
      'particao extra sem sobreposicao')
for _label, _c in (('oficial', ana), ('membro', beto),
                   ('visitante', heitor)):
    _slim = (get(_c, f'/clubs/{club_id}?members_limit=50'
                     '&messages_limit=30').get_json() or {})
    _core = (get(_c, f'/clubs/{club_id}?members_limit=50'
                     '&messages_limit=30'
                     '&defer=utilities,management')
             .get_json() or {})
    _util = (get(_c, f'/clubs/{club_id}?section=utilities')
             .get_json() or {}).get('extra') or {}
    _mgmt = (get(_c, f'/clubs/{club_id}?section=management')
             .get_json() or {}).get('extra') or {}
    check(_core.get('extra', {}).get('deferred')
          == ['utilities', 'management'],
          f'{_label} deferred marcador')
    check(set(_core['extra']) - {'deferred'}
          == set(_CLUB_EXTRA_CORE_KEYS),
          f'{_label} nucleo so chaves core')
    check(set(_util) == set(_CLUB_EXTRA_UTILITIES_KEYS)
          and set(_mgmt) == set(_CLUB_EXTRA_MANAGEMENT_KEYS),
          f'{_label} secoes so chaves da parte')
    _merged = {k: v for k, v in _core['extra'].items()
               if k != 'deferred'}
    _merged.update(_util)
    _merged.update(_mgmt)
    check(_merged == _slim.get('extra'),
          f'{_label} nucleo+util+gestao == slim chave a chave')
    check('deferred' not in (_slim.get('extra') or {}),
          f'{_label} slim sem defer sem marcador')
    # Defer de uma parte so tambem fecha a igualdade.
    _core1 = (get(_c, f'/clubs/{club_id}?members_limit=50'
                      '&messages_limit=30&defer=utilities')
              .get_json() or {})
    _merged1 = {k: v for k, v in _core1['extra'].items()
                if k != 'deferred'}
    _merged1.update(_util)
    check(_merged1 == _slim.get('extra'),
          f'{_label} defer=utilities + secao == slim')
# Sem slim, defer ignorado (aba antiga byte a byte no extra).
_full = (get(ana, f'/clubs/{club_id}').get_json() or {})
_full_defer = (get(ana, f'/clubs/{club_id}'
                        '?defer=utilities,management')
               .get_json() or {})
check(_full_defer.get('extra') == _full.get('extra')
      and 'deferred' not in (_full_defer.get('extra') or {}),
      'defer sem slim ignorado')
_bad = (get(ana, f'/clubs/{club_id}?members_limit=50&defer=lixo')
        .get_json() or {})
_slim_ana = (get(ana, f'/clubs/{club_id}?members_limit=50'
                      '&messages_limit=30').get_json() or {})
check(_bad.get('extra') == _slim_ana.get('extra'),
      'defer invalido = slim de sempre')
# Privado: secao 403 antes de tudo; gestao nao-oficial sem oraculo.
r = get(heitor, f'/clubs/{appr_id}?section=utilities')
check(r.status_code == 403, 'secao utilities clube privado 403')
_mgmt_beto = (get(beto, f'/clubs/{club_id}?section=management')
              .get_json() or {}).get('extra') or {}
check(_mgmt_beto.get('bans') == []
      and _mgmt_beto.get('invite_code') is None
      and _mgmt_beto.get('officer_notes') is None,
      'gestao membro comum vazia/None como hoje')
# Campos mortos slim (carona) fora; cheio mantem.
_ev_slim = (_slim_ana['extra'].get('events') or [{}])[0]
check('created_by' not in _ev_slim and 'going' not in _ev_slim,
      'slim evento sem created_by/going')
_war_slim = _slim_ana['extra'].get('current_war') or {}
check('created_by' not in _war_slim
      and 'winner_club_id' not in _war_slim
      and all('club_id' not in m and 'created_at' not in m
              for m in _war_slim.get('messages') or []),
      'slim guerra sem campos mortos')
check('created_by' in ((_full.get('extra') or {})
                       .get('current_war') or {}),
      'cheio guerra mantem created_by')
# SQL do extra por parte (trace direto, contagem exata declarada
# no relatorio; aqui ordem de grandeza + ausencia dos blocos).
if not USING_POSTGRES:
    _club_row = one(f"SELECT * FROM clubs WHERE id = ?", (club_id,))
    # _club_extra_payload le colunas nomeadas da linha; SELECT *
    # so no teste p/ montar a linha (nao e blueprint).
    def _extra_trace(parts, role='leader', user='ana13'):
        with get_db() as _conn:
            _traces = []
            _conn.set_trace_callback(_traces.append)
            _club_extra_payload(
                _conn, _club_row, user, role,
                members_window=['ana13', 'beto13', 'carla13',
                                'fabio13'],
                slim=True, id_cache={}, parts=parts)
            _conn.set_trace_callback(None)
        return _traces
    _t_full = _extra_trace(None)
    _t_core = _extra_trace({'core'})
    _t_util = _extra_trace({'utilities'})
    _t_mgmt = _extra_trace({'management'})
    check(len(_t_core) < len(_t_full)
          and len(_t_mgmt) < len(_t_core),
          'nucleo/gestao menos SQL que o extra inteiro')
    check(not any('club_polls' in t or 'club_calendar_events' in t
                  or 'club_tournaments' in t for t in _t_core),
          'nucleo nao consulta enquetes/eventos/torneios')
    check(not any('SELECT username, banned_by FROM club_bans' in t
                  for t in _t_core),
          'nucleo nao consulta lista de banidos (sync guerra ok)')
    check((len(_t_full), len(_t_core), len(_t_util),
           len(_t_mgmt)) == (36, 20, 24, 10),
          'extra SQL exato full/core/util/mgmt 36/20/24/10')
    # Visitante: sem war_points nem contagens zeradas.
    _t_vis = _extra_trace(None, role=None, user='heitor13')
    check(not any('war_sides' in t for t in _t_vis),
          'visitante sem war_points de todos')
    check(not any("'msg' AS k" in t for t in _t_vis),
          'visitante sem contagens semana zeradas')
    check(any('war_sides' in t for t in _t_full),
          'membro segue calculando war_points')
    check(len(_t_vis) == 8, 'extra visitante SQL exato 8')

# --- 8. Perfil modal/fusoes + clubs/list id_name ---------------------
for _i in range(6):
    sql("INSERT INTO user_showcase (username, item_key, position) "
        "VALUES ('ana13', ?, ?)", (f'selo13_{_i}', _i))
_full_p = (get(beto, '/players/ana13').get_json() or {})
_modal_p = (get(beto, '/players/ana13?fields=modal')
            .get_json() or {})
check(len(_full_p.get('showcase') or []) == 6
      and len(_modal_p.get('showcase') or []) == 4,
      'vitrine cheia 6, modal LIMIT 4')
check('unknown' in (_full_p.get('stats') or {})
      and 'unknown' not in (_modal_p.get('stats') or {}),
      'modal sem stats.unknown')
check(all('player_color' in h and 'termination_reason' in h
          for h in _full_p.get('history') or [])
      and all('player_color' not in h
              and 'termination_reason' not in h
              for h in _modal_p.get('history') or []),
      'modal historico sem campos mortos')
_expect_modal = json.loads(json.dumps(_full_p))
_expect_modal['showcase'] = _expect_modal['showcase'][:4]
_expect_modal['stats'].pop('unknown')
for _h in _expect_modal['history']:
    _h.pop('player_color')
    _h.pop('termination_reason')
check(_modal_p == _expect_modal,
      'modal == cheio menos chaves removidas')
_hist_modal = (get(beto, '/players/ana13?history_only=1'
                         '&fields=modal').get_json() or {})
check(set(_hist_modal) == {'success', 'history'}
      and all('player_color' not in h
              for h in _hist_modal.get('history') or []),
      'history_only+modal projetado')
_bad_p = (get(beto, '/players/ana13?fields=lixo').get_json() or {})
check(_bad_p == _full_p, 'fields invalido = perfil cheio')
# Amizade fundida: estados.
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana13', 'beto13', 'accepted')")
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('carla13', 'ana13', 'pending')")
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('ana13', 'davi13', 'pending')")
for _viewer, _target, _expect in (
        (beto, 'ana13', 'friends'), (ana, 'carla13', 'received'),
        (ana, 'davi13', 'sent'), (ana, 'eva13', 'none'),
        (ana, 'ana13', 'self')):
    _p = (get(_viewer, f'/players/{_target}').get_json() or {})
    check(_p.get('friend_status') == _expect,
          f'friend_status {_target} = {_expect}')
# Online fundido: presenca, invisivel, sem presenca, gemea.
sql("INSERT INTO user_presence (username, last_seen_at) "
    "VALUES ('beto13', CURRENT_TIMESTAMP) "
    "ON CONFLICT(username) DO UPDATE SET "
    "last_seen_at = CURRENT_TIMESTAMP")
if not USING_POSTGRES:
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, CURRENT_TIMESTAMP)", (B('beto13'),))
sql("UPDATE users SET presence_invisible = 1 "
    "WHERE username = 'carla13'")
sql("INSERT INTO user_presence (username, last_seen_at) "
    "VALUES ('carla13', CURRENT_TIMESTAMP) "
    "ON CONFLICT(username) DO UPDATE SET "
    "last_seen_at = CURRENT_TIMESTAMP")
check((get(ana, '/players/beto13').get_json() or {})
      .get('online') is True, 'online com presenca (gemea nao duplica)')
check((get(ana, '/players/carla13').get_json() or {})
      .get('online') is False, 'invisivel aparece offline')
check((get(ana, '/players/davi13').get_json() or {})
      .get('online') is False, 'sem presenca offline')
# clubs/list id_name: mesmo conjunto/ordem, so id+nome.
_list_full = (get(ana, '/clubs/list').get_json() or {}).get('clubs')
_list_id = (get(ana, '/clubs/list?fields=id_name')
            .get_json() or {}).get('clubs')
check(_list_id == [{'id': c['id'], 'name': c['name']}
                   for c in _list_full],
      'clubs/list id_name mesmo conjunto/ordem projetado')
_list_q = (get(ana, '/clubs/list?fields=id_name&q=treze')
           .get_json() or {}).get('clubs')
check(_list_q == [{'id': club_id, 'name': 'Clube Treze'}],
      'clubs/list id_name com busca')

# Front inline (integracao Ciclo 13): F1-F8 do impl-back aplicados
# no template, sem mudar o comportamento visivel alem do ganho.
_tpl13 = open(os.path.join(
    ROOT, 'templates', 'index.html', 'index.html'),
    encoding='utf-8').read()
def _seg13(inicio, fim):
    return _tpl13[_tpl13.index(inicio):_tpl13.index(fim,
        _tpl13.index(inicio))]
_load13 = _seg13('function loadActiveClub', 'function loadMoreClubMembers')
check('&defer=utilities,management&${avatarHashesQuery()}' in _load13
      and '?username=' not in _load13 and '&username=' not in _load13
      and '!sessionStillCurrent(username, generation)' in _load13,
      'front F1/F2: abertura defer, sem username=, guarda dono/geracao')
_members13 = _seg13('function loadMoreClubMembers',
                    'function loadOlderClubMessages')
check('?section=members&members_limit=${CLUB_MEMBERS_PAGE}'
      '&members_offset=${shown}&${avatarHashesQuery()}' in _members13
      and '?username=' not in _members13 and '&username=' not in _members13
      and '!sessionStillCurrent(username, generation)' in _members13,
      'front F1: pagina de membros sem username=, nada anexa na conta seguinte')
_msgs13 = _seg13('function loadOlderClubMessages', 'function sendClubMessage')
check('?section=messages&messages_limit=${CLUB_MESSAGES_PAGE}'
      '&messages_before_id=${safeId(cursor)}' in _msgs13
      and '?username=' not in _msgs13 and '&username=' not in _msgs13
      and '!sessionStillCurrent(username, generation)' in _msgs13,
      'front F1: mensagens anteriores sem username=, guarda dono/geracao')
check('id="club-utilities-wrap"' in _tpl13
      and "addEventListener('toggle'" in _tpl13
      and 'fetch(`/clubs/${safeId(clubId)}?section=${part}`)' in _tpl13
      and 'Object.assign(extra, data.extra);' in _tpl13
      and 'extra.deferred = extra.deferred.filter(' in _tpl13,
      'front F3/F5: toggle busca a secao 1x e sobrescreve a chave inteira')
check("clubSectionDeferred(extra, 'utilities')" in _tpl13
      and "clubSectionPlaceholder(extra, 'utilities')" in _tpl13
      and "clubSectionDeferred(extra, 'management')" in _tpl13
      and "clubSectionPlaceholder(extra, 'management')" in _tpl13
      and 'onclick="loadClubSection(\'${part}\')"' in _tpl13,
      'front F4/F6: adiado e so placeholder, erro mantem tentar de novo')
check("if (part === 'management' && !clubIsOfficer()) return;" in _tpl13
      and 'activeClubPayload !== payload' in _tpl13
      and 'loadOpenClubSections();  // Ciclo 13' in _tpl13,
      'front F3/F6: gestao so oficial, mescla so no clube/conta da abertura, painel aberto busca logo')
_hist13 = _seg13('function loadMoreProfileHistory',
                 'function openPlayerProfile')
check('?offset=${offset}&history_only=1&fields=modal`' in _hist13
      and 'avatarHashesQuery' not in _hist13
      and '?fields=modal&${avatarHashesQuery()}' in _tpl13,
      'front F7: perfil modal projetado, historico sem avatar_hashes')
check("fetch('/clubs/list?fields=id_name')" in _tpl13,
      'front F8: declarar guerra baixa so id/nome')
check('activeClubId = null;  // Ciclo 13' in _tpl13,
      'front F1: logout zera activeClubId')
check(_tpl13.count('avatarHashesQuery()') == 7
      and _tpl13.count('resolveAvatarEntries(data.members);') == 2,
      'front F9: avatarHashes definicao+6, membros resolvidos nas 2 respostas')

print(f'\n{_checks[0] - len(errors)}/{_checks[0]} checks ok')
if errors:
    print('FALHAS:', errors)
    sys.exit(1)
