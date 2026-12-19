"""Ciclo 11 back: esqueleto de clube (latencia), painel interno
overview/users hibrido (limpo SQL + sujo Python, payload identico
em base suja incl. erro 'inf'), fila ranqueada x bloqueio +
revanche, nomes de equipe reservados, P3 (bidi/Cf fora dos chats,
dono de Estudos por fold, 404 de API em JSON).

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo11back.db python3 tests/test_ciclo11_back.py
Bateria Postgres (mesmas expectativas, banco descartavel):
    DATABASE_URL=postgresql://... python3 tests/test_ciclo11_back.py
(compra real desligada, sem producao/segredos)

Divergencias documentadas: sujeira de TIPO (BLOB/texto em coluna
numerica) so existe no SQLite — no PG a fixture roda a parte
semantica (datas, negativo, admin=2, inventario malformado) e a
referencia e calculada das linhas reais dos dois bancos. Dia do
clube UTC x Sao Paulo NAO muda neste ciclo (decisao do Gabriel:
a transicao mexe em last_checkin/livro-razao de XP).
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo11back.db')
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
from core.db import get_db, init_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import hash_password, is_reserved_name, limiter  # noqa: E402
from blueprints.admin import (  # noqa: E402
    _admin_overview_users, _admin_users_page, _format_inactivity,
    _parse_utc_ts, _safe_int)

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo11'
NOW = datetime.datetime(2026, 12, 19, 12, 0, 0, 500000,
                        tzinfo=datetime.timezone.utc)
B = lambda text: text.encode('utf-8')  # noqa: E731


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


# --- 0. Unidade: tradutor AS BLOB, reservados ----------------------
_t = translate_sql(
    "SELECT LENGTH(CAST(username AS BLOB)) FROM users").sql
check('convert_to((username)::text' in _t and 'BLOB' not in _t,
      f'tradutor: CAST AS BLOB vira convert_to UTF8 ({_t})')
_t = translate_sql("SELECT 'AS BLOB' AS blob FROM users").sql
check("'AS BLOB'" in _t and 'AS blob' in _t and 'BYTEA' not in _t,
      f'tradutor: literal/alias AS BLOB intactos ({_t})')
for _name in ('suporte', 'Moderador', 'mod', 'staff', 'equipe',
              'oficial', 'ajuda', 'capivara', 'Capivarao',
              'capivarão', 'suporte_oficial', 'Suporte Oficial',
              'Equipe Capybara', 'Capivara Oficial',
              'Moderacao Capybara', 'moderação', 'sᴜporte'):
    check(is_reserved_name(_name), f'reservado {_name!r}')
for _name in ('suportefan11', 'Equipe do Bairro', 'Ajuda no Xadrez',
              'moderno11', 'ana11', 'Clube do Bairro'):
    check(not is_reserved_name(_name), f'livre {_name!r}')

# --- 1. Admin: fixture suja x referencia (logica antiga) -----------
# (username, display, coins, penta, rating, inventory, last_login,
#  google, is_admin, country, invisible, presence)
FIXTURE = [
    ('ana11', 'Ana', 500, 3, 1200, '["frame_oak", "frame_rio"]',
     '2026-12-01 10:00:00', 'g-ana', 0, 'BR', 0,
     '2026-12-19 11:58:30'),                      # diff 90: online
    ('beto11', 'Beto', 500, 3, 599, '["frame_oak"]',
     '2026-12-01 10:00:00', '', 0, 'BR', 1,
     '2026-12-19 11:58:29'),                      # diff 91
    ('carla11', None, -50, -1, 600, '[]', None, None, None, '', None,
     '2026-12-19 11:45:00'),                      # diff 900
    ('davi11', '', 0, 0, 799, None, '', '0', '1', 'US', '1',
     '2026-12-19 11:44:59'),
    ('elena11', 'Éclair', 1000, 10, 800,
     '["banner_penta_aurora", "banner_penta_aurora", "sumido11", 7]',
     '2026-12-18 12:00:00', 'g-elena', 1, 'FR', 0, None),  # 24h exato
    ('fabio11', 'Fabio', 1000, 10, 999, '{"a": 1}',
     '2026-12-18 11:59:59', None, 0, '', 2, ''),   # login fallback
    ('gabi11', 'Gabi', 10, 0, 1000, 'lixo[', '2026-12-12 12:00:00',
     None, 0, '', 0, 'lixo'),                     # 7d exato, fallback
    ('heitor11', 'Heitor', 10, 0, 1199, '[["frame_oak"]]',
     '2026-12-12 11:59:59', None, 0, '', 0, None),
    ('iris11', 'Iris', 10, 0, 1200, '["frame\\u005foak"]',
     '2026-11-19 12:00:00', None, 0, '', 0, None),  # 30d exato
    ('joao11', 'Joao', 10, 0, 1499, '[]', '2026-11-19 11:59:59',
     None, 0, '', 0, None),
    ('kira11', 'Kira', 10, 0, 1500, '[]', '2026-12-20 12:00:00',
     None, 0, '', 0, '2026-12-19 13:00:00'),       # futuro
    ('luis11', 'Luis', 10, 0, 400, '[]', None, None, 0, '', 0, None),
    ('maria11', 'Maria', 10, 0, 400, '[]', 'lixo', None, 0, '', 0, ''),
    ('nina11', 'Nina', 10, 0, 400, '[]', '2026-12-19',
     None, 0, '', 0, '2026-12-19'),                # so data
    ('otavio11', 'Otavio', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19T11:59:00Z'),      # T/Z sujo
    ('paula11', 'Paula', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19 11:59:00+03:00'),  # offset ignorado
    ('rafa11', 'Rafa', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19 11:59:00.999'),   # fracao
    ('sara11', 'Sara', 10, 0, 400, '[]', '2026-12-9 1:2:3',
     None, 0, '', 0, None),                        # digito unico
    ('tiago11', 'Tiago', 10, 0, 400, '[]', '2026-12-19 11:59:30',
     None, 0, '', 0, '2026-02-31 10:00:00'),       # impossivel->login
    ('uma11', 'Uma', 10, 0, 400, '[]', '2026-02-31 10:00:00',
     None, 0, '', 0, '2026-02-31 10:00:00'),       # impossivel nos 2
    ('vitor11', 'Vitor', '1_000', '2', '700', '[]',
     '2026-12-19 10:00:00', None, ' 1 ', '', 'false', None),
    ('wanda11', 'Wanda', '1.9', 1.9, 799.9, '[]',
     '2026-12-19 10:00:00', None, 1.5, '', 'true', None),
    ('xuxa11', 'Xuxa', 10 ** 18, 0, -5, '[]',
     '2026-12-19 10:00:00', None, 2, '', 0, None),
    ('yuri11', B('yuri11'), B('500'), 0, 400, B('["frame_bronze"]'),
     B('2026-12-19 10:00:00'), B('g-yuri'), B('1'), B('BR'), B('1'),
     B('2026-12-19 11:59:00')),
    (B('blob11'), 'Blob', 700, 1, 900, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('zeca11', 'İstanbul', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('İrem11', 'Irem', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('Kaan11', 'Kaan', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('sigma11', 'ΣΣ', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('pct11', 'a%b_c\\d', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('twin11', 'Twin', 300, 2, 1100, '["frame_steel"]',
     '2026-12-19 10:00:00', 'g-twin', 0, 'BR', 0,
     '2026-12-19 11:59:00'),
    ('adm11', 'Adm', 99999, 99, 2000, '["frame_royal"]',
     '2026-12-19 11:59:59', 'g-adm', 1, 'BR', 0,
     '2026-12-19 11:59:59'),
]


def _pg_compatible(row):
    (_u, display, coins, penta, rating, inventory, login, google,
     is_admin, country, invisible, _p) = row
    for value in (coins, penta, rating):
        if value is not None and (not isinstance(value, int)
                                  or isinstance(value, bool)
                                  or abs(value) > 2147483647):
            return False
    for value in (display, inventory, login, google, country):
        if value is not None and not isinstance(value, str):
            return False
    for value in (is_admin, invisible):
        if value is not None and not isinstance(value, int):
            return False
    return isinstance(row[0], str)


for _row in FIXTURE:
    if USING_POSTGRES and not _pg_compatible(_row):
        continue
    sql("INSERT INTO users (username, display_name, password, coins, "
        "pentacoins, rating, inventory, last_login, google_sub, "
        "is_admin, country_code, presence_invisible) "
        "VALUES (?, ?, 'x', ?, ?, ?, ?, ?, ?, ?, ?, ?)", _row[:11])
    if _row[11] is not None:
        sql("INSERT INTO user_presence (username, last_seen_at) "
            "VALUES (?, ?)", (_row[0], _row[11]))
if not USING_POSTGRES:
    # Gemea de presenca TEXT+BLOB: PK nao impede, JOIN multiplica.
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, ?)", (B('twin11'), '2026-12-19 11:59:00'))
for _gid, _white, _black in (
        ('c11-g1', 'ana11', 'beto11'), ('c11-g2', 'ana11', 'ana11'),
        ('c11-g3', B('ana11'), 'carla11'), ('c11-g4', '', 'ana11'),
        ('c11-g5', None, 'beto11'), ('c11-g6', 'twin11', 'adm11')):
    if USING_POSTGRES and isinstance(_white, bytes):
        continue
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status) VALUES (?, ?, ?, 'ana11', 'pvp', "
        "'finished')", (_gid, _white, _black))


def _raw_rows():
    return sql(
        "SELECT u.id AS _uid, u.username, u.display_name, u.coins, "
        "u.pentacoins, u.rating, u.inventory, u.last_login, "
        "u.google_sub, u.is_admin, u.country_code, "
        "u.presence_invisible, p.last_seen_at FROM users u "
        "LEFT JOIN user_presence p "
        "ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT) "
        "ORDER BY u.id")


def _txt(value):
    # Mescla 344 (343): BLOB decodificado (_as_text), nao repr b'...'.
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).decode('utf-8', 'replace')
    return '' if value is None else str(value)


def _is_admin_ref(value):
    if isinstance(value, float):
        return value == 1.0
    try:
        return int(_txt(value).strip()) == 1
    except (TypeError, ValueError, OverflowError):
        return False


def _ref_overview(rows):
    out = {key: 0 for key in (
        'online_now', 'active_15m', 'active_24h', 'active_7d',
        'active_30d', 'inactive_1_7d', 'inactive_7_30d',
        'inactive_30d_plus', 'never_seen', 'google_linked', 'admins',
        'total_coins', 'max_coins', 'total_pentacoins',
        'users_with_pentacoins', 'total_unlocked_items',
        'catalog_value_coins', 'catalog_value_penta')}
    buckets = {'400-599': 0, '600-799': 0, '800-999': 0,
               '1000-1199': 0, '1200-1499': 0, '1500+': 0}
    item_counts = {}
    wallets = []
    for row in rows:
        coins = max(0, _safe_int(row['coins'], 0))
        penta = max(0, _safe_int(row['pentacoins'], 0))
        rating = _safe_int(row['rating'], 400)
        out['total_coins'] += coins
        out['max_coins'] = max(out['max_coins'], coins)
        out['total_pentacoins'] += penta
        out['users_with_pentacoins'] += penta > 0
        out['google_linked'] += bool(row['google_sub'])
        out['admins'] += _is_admin_ref(row['is_admin'])
        wallets.append({
            'username': _txt(row['username']),
            'display_name': _txt(row['display_name']) or _txt(row['username']),
            'coins': coins, 'pentacoins': penta, 'rating': rating})
        for limit, label in ((600, '400-599'), (800, '600-799'),
                             (1000, '800-999'), (1200, '1000-1199'),
                             (1500, '1200-1499')):
            if rating < limit:
                buckets[label] += 1
                break
        else:
            buckets['1500+'] += 1
        try:
            inv = json.loads(row['inventory'] or '[]')
            if isinstance(inv, list):
                seen = set()
                for item_id in inv:
                    if isinstance(item_id, str) and item_id \
                            and item_id not in seen:
                        seen.add(item_id)
                        out['total_unlocked_items'] += 1
                        item_counts[item_id] = \
                            item_counts.get(item_id, 0) + 1
                        if item_id in SHOP_ITEMS:
                            out['catalog_value_coins'] += \
                                _safe_int(SHOP_ITEMS[item_id], 0)
                        elif item_id in PENTACOIN_ITEMS:
                            out['catalog_value_penta'] += \
                                _safe_int(PENTACOIN_ITEMS[item_id], 0)
        except (TypeError, ValueError):
            pass
        last_dt = (_parse_utc_ts(row['last_seen_at'])
                   or _parse_utc_ts(row['last_login']))
        if last_dt is None:
            out['never_seen'] += 1
        else:
            diff = max(0, int((NOW - last_dt).total_seconds()))
            out['online_now'] += diff <= 90
            out['active_15m'] += diff <= 900
            out['active_24h'] += diff <= 86400
            out['active_7d'] += diff <= 7 * 86400
            out['active_30d'] += diff <= 30 * 86400
            if 86400 < diff <= 7 * 86400:
                out['inactive_1_7d'] += 1
            elif 7 * 86400 < diff <= 30 * 86400:
                out['inactive_7_30d'] += 1
            elif diff > 30 * 86400:
                out['inactive_30d_plus'] += 1
    wallets.sort(key=lambda w: w['pentacoins'] * 1000 + w['coins'],
                 reverse=True)
    top_items = sorted(
        [{'item_id': k, 'owners': v,
          'currency': 'pentacoin' if k in PENTACOIN_ITEMS
                      else 'camarcoin',
          'price': PENTACOIN_ITEMS.get(k, SHOP_ITEMS.get(k, 0))}
         for k, v in item_counts.items()],
        key=lambda x: x['owners'], reverse=True)[:10]
    return {'total_users': len(rows), 'rating_buckets': buckets,
            'top_wallets': wallets[:8], 'top_items': top_items, **out}


_REF_COUNTS = [None]


def _ref_users(rows, filter_mode, query_text, sort_by, limit):
    if _REF_COUNTS[0] is not None:
        counts = _REF_COUNTS[0]
        return _ref_users_counted(rows, filter_mode, query_text,
                                  sort_by, limit, counts)
    counts = {}
    for row in sql("SELECT player, COUNT(*) AS cnt FROM ("
                   "SELECT CAST(white_user AS TEXT) AS player FROM games "
                   "WHERE white_user IS NOT NULL AND white_user != '' "
                   "UNION ALL "
                   "SELECT CAST(black_user AS TEXT) AS player FROM games "
                   "WHERE black_user IS NOT NULL AND black_user != ''"
                   ") t GROUP BY player"):
        counts[str(row['player'])] = _safe_int(row['cnt'])
    _REF_COUNTS[0] = counts
    return _ref_users_counted(rows, filter_mode, query_text,
                              sort_by, limit, counts)


def _ref_users_counted(rows, filter_mode, query_text, sort_by, limit,
                       counts):
    out = []
    for row in rows:
        uname = _txt(row['username'])
        dname = _txt(row['display_name']) or uname
        if query_text and query_text not in uname.lower() \
                and query_text not in dname.lower():
            continue
        last_dt = (_parse_utc_ts(row['last_seen_at'])
                   or _parse_utc_ts(row['last_login']))
        diff = (max(0, int((NOW - last_dt).total_seconds()))
                if last_dt else None)
        online = diff is not None and diff <= 90
        if filter_mode == 'online' and not online:
            continue
        if filter_mode == 'inactive' and online:
            continue
        if filter_mode == 'inactive_24h' and (
                online or diff is None or diff > 86400):
            continue
        if filter_mode == 'inactive_7d' and (
                diff is None or diff <= 86400 or diff > 7 * 86400):
            continue
        if filter_mode == 'inactive_30d' and (
                diff is None or diff <= 7 * 86400):
            continue
        if filter_mode == 'never' and diff is not None:
            continue
        out.append({
            'username': uname, 'display_name': dname,
            'online': online,
            'invisible': _txt(row['presence_invisible'] or '0').strip()
                         not in ('', '0', 'false'),
            'last_seen_at': last_dt.strftime('%Y-%m-%d %H:%M:%S UTC')
                            if last_dt else '',
            'inactive_seconds': diff,
            'inactive_label': _format_inactivity(diff, online),
            'rating': _safe_int(row['rating'], 400),
            'coins': max(0, _safe_int(row['coins'], 0)),
            'pentacoins': max(0, _safe_int(row['pentacoins'], 0)),
            'games_played': counts.get(uname, 0),
            'google_linked': bool(row['google_sub']),
            'is_admin': _is_admin_ref(row['is_admin']),
            'country_code': _txt(row['country_code'])})
    if sort_by == 'inactivity':
        out.sort(key=lambda u: (u['inactive_seconds'] is None,
                                u['inactive_seconds'] or 0),
                 reverse=True)
    elif sort_by in ('rating', 'coins', 'pentacoins', 'games'):
        field = 'games_played' if sort_by == 'games' else sort_by
        out.sort(key=lambda u: u[field], reverse=True)
    else:
        out.sort(key=lambda u: (
            u['inactive_seconds'] is None,
            u['inactive_seconds']
            if u['inactive_seconds'] is not None else 10 ** 12))
    return len(out), out[:limit]


_rows = _raw_rows()
with get_db() as _conn:
    _got = _admin_overview_users(_conn, NOW)
_want = _ref_overview(_rows)
check(_got == _want,
      f'admin overview identico em base suja '
      f'({ {k: (_got.get(k), _want.get(k)) for k in _want if _got.get(k) != _want.get(k)} })')

_mismatch = []
_combos = 0
with get_db() as _conn:
    for _filter in ('all', 'online', 'inactive', 'inactive_24h',
                    'inactive_7d', 'inactive_30d', 'never', 'lixo'):
        for _sort in ('last_seen', 'inactivity', 'rating', 'coins',
                      'pentacoins', 'games', 'lixo'):
            for _q in ('', 'ana', 'É', 'é', 'i', 'k', 'İ', 'K',
                       '%', '_', '\\', 'σ', 'ς', 'clair', 'blob',
                       'twin'):
                for _limit in (10, 200):
                    _combos += 1
                    _got = _admin_users_page(
                        _conn, NOW, _filter, _q.lower(), _sort, _limit)
                    _want = _ref_users(
                        _rows, _filter, _q.lower(), _sort, _limit)
                    if _got != _want and len(_mismatch) < 3:
                        _mismatch.append((_filter, _sort, _q, _limit,
                                          _got, _want))
check(not _mismatch,
      f'admin users {_combos} combinacoes identicas ({_mismatch})')

# Mescla 344: coins='inf' cai no _safe_int da 343 (padrao 0, sem
# OverflowError/500 que os ciclos preservavam).
if not USING_POSTGRES:
    sql("INSERT INTO users (username, display_name, password, coins) "
        "VALUES ('inf11', 'Inf', 'x', 'inf')")
    with get_db() as _conn:
        _ov_inf = _admin_overview_users(_conn, NOW)
        _total_inf, _page_inf = _admin_users_page(
            _conn, NOW, 'all', 'inf11', 'coins', 200)
    check(_page_inf and _page_inf[0]['coins'] == 0
          and _ov_inf['total_coins'] == _ref_overview(_rows)['total_coins'],
          "admin coins='inf' vira 0 sem levantar (mescla 344)")
    sql("DELETE FROM users WHERE username = 'inf11'")

# Forma da consulta: sem fetchall de users sem WHERE/LIMIT; agrupado
# de partidas so em sort=games (trace so no SQLite).
if not USING_POSTGRES:
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_users_page(_conn, NOW, 'all', '', 'last_seen', 10)
        _admin_overview_users(_conn, NOW)
        _conn.set_trace_callback(None)
    _joined = ' '.join(_traces)
    # Ciclo 13: inventario base sem JOIN (FROM users GROUP BY
    # inventory); GROUP BY u.inventory so na correcao de gemea.
    check('clean = 1' in _joined and 'LIMIT 10' in _joined
          and 'FROM users GROUP BY inventory' in _joined,
          'trace admin: limpo com LIMIT + inventario agrupado')
    check('GROUP BY player' not in _joined
          or 'IN (' in _joined,
          'trace admin: games da pagina por IN, sem agrupar tudo')
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_users_page(_conn, NOW, 'all', '', 'games', 10)
        _conn.set_trace_callback(None)
    check('GROUP BY player' in ' '.join(_traces),
          'trace admin: sort=games mantem agrupamento no banco')

# Rotas do painel com a fixture (now real: so forma/total).
sql("UPDATE users SET password = ? WHERE username = 'adm11'",
    (hash_password(PW),))
# Mescla 344 (342): legado so dono/equipe ativa; adm11 entra na equipe.
sql("INSERT INTO admin_users (username, password_hash, role, "
    "daily_gift_limit, is_active) VALUES (?, 'x', 'admin', 25000, 1) "
    "ON CONFLICT (username) DO UPDATE SET role = 'admin', is_active = 1",
    ('adm11',))
adm = client()
r = adm.post('/login', json={'username': 'adm11', 'password': PW})
check(r.status_code == 200, f'login adm11 ({r.status_code})')
limiter._requests.clear()
r = adm.get('/admin/api/overview')
check(r.status_code == 200
      and (r.get_json() or {}).get('users', {}).get('total')
      == len(_rows),
      f'rota overview 200 total da fixture ({r.status_code})')
r = adm.get('/admin/api/users?limit=10')
check(r.status_code == 200
      and (r.get_json() or {}).get('total_matched') == len(_rows)
      and len((r.get_json() or {}).get('users', [])) == 10,
      f'rota users 200 pagina 10 ({r.status_code})')
r = client().get('/admin/api/overview')
check(r.status_code == 401, f'overview anonimo 401 ({r.status_code})')

# --- 2. Reservados nas rotas + conta existente ---------------------
for _name in ('suporte', 'moderador', 'mod', 'staff', 'equipe',
              'oficial', 'ajuda', 'capivara', 'capivarao'):
    register(_name, expect=400)
fan, _r = register('suportefan11')
sql("UPDATE users SET coins = 100000, google_sub = 'g-fan11' "
    "WHERE username = 'suportefan11'")
for _display in ('Suporte', 'Equipe Capybara', 'Capivara Oficial',
                 'Moderacao Capybara'):
    limiter._requests.clear()
    r = fan.post('/profile/name', json={'display_name': _display})
    check(r.status_code == 400,
          f'display {_display!r} 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/profile/name', json={'display_name': 'Equipe do Bairro'})
check(r.status_code == 200,
      f'display Equipe do Bairro 200 ({r.status_code})')
# Conta antiga com nome que virou reservado: reenviar o atual passa.
legado, _r = register('legado11')
sql("UPDATE users SET display_name = 'suporte', "
    "display_skeleton = 'suporte' WHERE username = 'legado11'")
limiter._requests.clear()
r = legado.post('/profile/name', json={'display_name': 'Suporte'})
check(r.status_code == 200,
      f'display legado reenviado 200 ({r.status_code})')
limiter._requests.clear()
r = legado.post('/profile/name', json={'display_name': 'Moderador'})
check(r.status_code == 400,
      f'display legado trocar p/ reservado 400 ({r.status_code})')

# --- 3. Clube: esqueleto, reservado, Cf, backfill ------------------
for _club in ('Suporte Oficial', 'Equipe Capybara',
              'Moderacao Capybara'):
    limiter._requests.clear()
    r = fan.post('/clubs/create', json={
        'name': _club, 'description': '', 'badge_id': 1,
        'privacy': 'public'})
    check(r.status_code == 400,
          f'clube {_club!r} 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/clubs/create', json={
    'name': 'Clube Cf Onze', 'description': 'pague ‮odaciflas‬ agora​!',
    'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 400,
      f'clube descricao Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/clubs/create', json={
    'name': 'Clube Onze', 'description': 'clube de teste',
    'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Onze ({r.status_code})')
club_id = (r.get_json() or {}).get('club_id')
_row = one("SELECT name_skeleton, tag_skeleton FROM clubs "
           "WHERE id = ?", (club_id,))
check(val(_row, 'name_skeleton') == 'clube onze'
      and val(_row, 'tag_skeleton') == '',
      f'esqueletos gravados na criacao ({dict(_row) if _row else None})')
for _club in ('Clube Оnze', 'Clube  Onze', 'CLUBE ONZE'):
    limiter._requests.clear()
    r = fan.post('/clubs/create', json={
        'name': _club, 'description': '', 'badge_id': 1,
        'privacy': 'public'})
    check(r.status_code == 409,
          f'clube homoglifo/espaco/caixa {_club!r} 409 '
          f'({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings', json={'tag': 'ONZE'})
check(r.status_code == 200, f'tag ONZE 200 ({r.status_code})')
_row = one("SELECT tag_skeleton FROM clubs WHERE id = ?", (club_id,))
check(val(_row, 'tag_skeleton') == 'onze',
      'tag_skeleton acompanha a troca')
limiter._requests.clear()
r = fan.post('/clubs/create', json={
    'name': 'Outro Clube Onze', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
check(r.status_code == 200, f'cria Outro Clube Onze ({r.status_code})')
club2_id = (r.get_json() or {}).get('club_id')
limiter._requests.clear()
r = fan.post(f'/clubs/{club2_id}/settings', json={'tag': 'оnze'})
check(r.status_code == 409,
      f'tag homoglifa colide 409 ({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club2_id}/settings', json={'tag': 'suporte'})
check(r.status_code == 400, f'tag reservada 400 ({r.status_code})')
# Reenviar tag atual + limpar: esqueleto acompanha, evento limpo.
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings',
             json={'tag': 'ONZE', 'slogan': 'vai onze'})
check(r.status_code == 200, f'reenvia tag atual 200 ({r.status_code})')
_ev = one("SELECT detail FROM club_events WHERE club_id = ? "
          "AND CAST(kind AS TEXT) = 'settings' ORDER BY id DESC",
          (club_id,))
check('tag_skeleton' not in str(val(_ev, 'detail') or ''),
      f"evento settings sem tag_skeleton ({val(_ev, 'detail')})")
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings', json={'tag': ''})
_row = one("SELECT tag, tag_skeleton FROM clubs WHERE id = ?",
           (club_id,))
check(r.status_code == 200 and val(_row, 'tag') == ''
      and val(_row, 'tag_skeleton') == '',
      'limpar tag grava esqueleto vazio (nao NULL)')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings', json={'tag': 'ONZE'})
check(r.status_code == 200, f'tag de volta 200 ({r.status_code})')
# Settings Cf: novo 400, reenvio legado passa.
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings',
             json={'description': 'oi ‮inverte‬'})
check(r.status_code == 400,
      f'settings descricao Cf 400 ({r.status_code})')
sql("UPDATE clubs SET description = ? WHERE id = ?",
    ('legado ‮inverte‬', club_id))
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/settings', json={
    'description': 'legado ‮inverte‬', 'slogan': 'segue onze'})
check(r.status_code == 200,
      f'settings reenvio legado Cf 200 ({r.status_code})')
sql("UPDATE clubs SET description = 'clube de teste' WHERE id = ?",
    (club_id,))

# Fallback NULL: clube de escritor externo sem esqueleto.
sql("INSERT INTO clubs (name, description, leader, badge_id, "
    "privacy, member_count, founder, tag) VALUES "
    "('Clube Externo Onze', '', 'suportefan11', 1, 'public', 1, "
    "'suportefan11', 'EXT11')")
limiter._requests.clear()
r = fan.post('/clubs/create', json={
    'name': 'Clube Externо Onze', 'description': '', 'badge_id': 1,
    'privacy': 'public'})
check(r.status_code == 409,
      f'fallback NULL nome homoglifo 409 ({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club2_id}/settings', json={'tag': 'ext11'})
check(r.status_code == 409,
      f'fallback NULL tag colide 409 ({r.status_code})')
# Backfill: metade NULL -> boot preenche, marcador, idempotente.
sql("UPDATE clubs SET name_skeleton = NULL, tag_skeleton = NULL "
    "WHERE id = ?", (club2_id,))
init_db()
_nulls = val(one("SELECT COUNT(*) AS n FROM clubs "
                 "WHERE name_skeleton IS NULL "
                 "OR tag_skeleton IS NULL"), 'n')
check(_nulls == 0, f'backfill clube 0 NULLs ({_nulls})')
_marker = val(one("SELECT COUNT(*) AS n FROM schema_migrations "
                  "WHERE CAST(version AS TEXT) = 'club_skeletons_v1'"),
              'n')
check(_marker == 1, f'marcador club_skeletons_v1 1x ({_marker})')
init_db()
_marker = val(one("SELECT COUNT(*) AS n FROM schema_migrations "
                  "WHERE CAST(version AS TEXT) = 'club_skeletons_v1'"),
              'n')
check(_marker == 1, 'boot 2x marcador segue 1 (idempotente)')
# COALESCE: esqueleto ja gravado nao e sobrescrito pelo backfill.
sql("UPDATE clubs SET name_skeleton = NULL, "
    "tag_skeleton = 'concorrente11' WHERE id = ?", (club_id,))
init_db()
_row = one("SELECT name_skeleton, tag_skeleton FROM clubs "
           "WHERE id = ?", (club_id,))
check(val(_row, 'name_skeleton') == 'clube onze'
      and val(_row, 'tag_skeleton') == 'concorrente11',
      'backfill COALESCE preserva tag concorrente')
sql("UPDATE clubs SET tag_skeleton = 'onze' WHERE id = ?", (club_id,))
if not USING_POSTGRES:
    _cols = {row['name'] for row in sql("PRAGMA table_info(clubs)")}
    _idx = {row['name'] for row in sql(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND tbl_name = 'clubs'")}
    check({'name_skeleton', 'tag_skeleton'} <= _cols
          and {'clubs_name_skeleton_idx',
               'clubs_tag_skeleton_idx'} <= _idx,
          'schema clube: colunas + indices de esqueleto')

# Cf em enquete/evento/torneio; emoji composto passa.
_cf = 'pague ‮odaciflas‬ agora​!'
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/polls',
             json={'question': _cf, 'options': ['sim', 'nao']})
check(r.status_code == 400, f'enquete pergunta Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/polls',
             json={'question': 'vai?', 'options': [_cf, 'nao']})
check(r.status_code == 400, f'enquete opcao Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/polls', json={
    'question': 'familia 👨‍👩‍👧 joga?', 'options': ['sim ❤️', 'nao']})
check(r.status_code == 200,
      f'enquete emoji ZWJ/VS16 200 ({r.status_code})')
_future = (datetime.datetime.now(datetime.timezone.utc)
           + datetime.timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/events',
             json={'title': _cf, 'starts_at': _future})
check(r.status_code == 400, f'evento titulo Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post(f'/clubs/{club_id}/tournaments',
             json={'name': _cf, 'days': 7})
check(r.status_code == 400, f'torneio nome Cf 400 ({r.status_code})')

# --- 4. Fila ranqueada x bloqueio + revanche ------------------------
qa, _r = register('filaana11')
qb, _r = register('filabeto11')
qc, _r = register('filacarla11')
for _name in ('filaana11', 'filabeto11', 'filacarla11'):
    sql("UPDATE users SET google_sub = ?, rating = 1000 "
        "WHERE username = ?", (f'g-{_name}', _name))
limiter._requests.clear()
r = qa.post('/users/block', json={'username': 'filabeto11'})
check(r.status_code == 200, f'ana bloqueia beto ({r.status_code})')
limiter._requests.clear()
r = qb.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check((r.get_json() or {}).get('status') == 'queued',
      f'beto entra na fila ({r.get_json()})')
limiter._requests.clear()
r = qa.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check((r.get_json() or {}).get('status') == 'queued',
      f'ana NAO pareia com bloqueado ({r.get_json()})')
limiter._requests.clear()
r = qb.get('/matchmaking/ranked/status')
check((r.get_json() or {}).get('status') == 'waiting',
      f'poll do bloqueado nao pareia ({r.get_json()})')
check(one("SELECT 1 AS x FROM games WHERE CAST(status AS TEXT) = "
          "'active' AND ((CAST(white_user AS TEXT) = 'filaana11' "
          "AND CAST(black_user AS TEXT) = 'filabeto11') OR "
          "(CAST(white_user AS TEXT) = 'filabeto11' AND "
          "CAST(black_user AS TEXT) = 'filaana11'))") is None,
      'nenhuma partida ana x beto criada')
limiter._requests.clear()
r = qc.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check((r.get_json() or {}).get('status') == 'matched',
      f'terceiro pareia normal ({r.get_json()})')
sql("DELETE FROM ranked_queue WHERE CAST(username AS TEXT) IN "
    "('filaana11', 'filabeto11', 'filacarla11')")
sql("UPDATE games SET status = 'aborted' WHERE "
    "CAST(white_user AS TEXT) IN ('filaana11', 'filabeto11', "
    "'filacarla11') OR CAST(black_user AS TEXT) IN ('filaana11', "
    "'filabeto11', 'filacarla11')")

sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, rated) VALUES ('c11-rematch', 'filaana11', "
    "'filabeto11', 'filaana11', 'pvp', 'finished', 1)")
limiter._requests.clear()
r = qb.post('/game/c11-rematch/rematch', json={})
check(r.status_code == 409,
      f'revanche do bloqueado 409 generico ({r.status_code})')
check(one("SELECT 1 AS x FROM rematch_requests WHERE "
          "CAST(game_id AS TEXT) = 'c11-rematch'") is None,
      'revanche bloqueada nao grava pedido')
# Pedido anterior ao bloqueio: aceite nao vira partida, recusar vai.
sql("INSERT INTO rematch_requests (game_id, requester, opponent, "
    "status, created_at) VALUES ('c11-rematch', 'filabeto11', "
    "'filaana11', 'pending', CURRENT_TIMESTAMP)")
_req = val(one("SELECT id FROM rematch_requests WHERE "
               "CAST(game_id AS TEXT) = 'c11-rematch'"), 'id')
limiter._requests.clear()
r = qa.post('/game/rematch/respond',
            json={'request_id': _req, 'accept': True})
check(r.status_code == 404,
      f'aceite com bloqueio 404 generico ({r.status_code})')
limiter._requests.clear()
r = qa.post('/game/rematch/respond',
            json={'request_id': _req, 'accept': False})
check(r.status_code == 200,
      f'recusar com bloqueio segue 200 ({r.status_code})')

# --- 5. P3: presente Cf, bug-report Cf, Estudos fold, 404 ----------
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('suportefan11', 'legado11', 'accepted')")
limiter._requests.clear()
r = fan.post('/gifts', json={
    'recipient': 'legado11', 'item_id': 'frame_oak',
    'message': _cf})
check(r.status_code == 400,
      f'presente mensagem Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/gifts', json={
    'recipient': 'legado11', 'item_id': 'frame_oak',
    'message': 'parabens 👨‍👩‍👧 ❤️'})
check(r.status_code == 200,
      f'presente emoji ZWJ/VS16 200 ({r.status_code} {r.get_json()})')
limiter._requests.clear()
r = fan.post('/bug-reports', json={
    'title': _cf, 'description': 'descricao valida do bug',
    'category': 'bug', 'severity': 'low'})
check(r.status_code == 400, f'bug-report titulo Cf 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/bug-reports', json={
    'title': 'bug da familia 👨‍👩‍👧',
    'description': 'descricao valida ❤️ do bug',
    'category': 'bug', 'severity': 'low'})
check(r.status_code == 201,
      f'bug-report emoji 201 ({r.status_code})')

estudos, _r = register('ßrei11')
limiter._requests.clear()
r = estudos.get('/studies/progress?username=SSREI11')
check(r.status_code == 200,
      f'Estudos GET dono fold 200 ({r.status_code})')
limiter._requests.clear()
r = estudos.post('/studies/progress', json={
    'username': 'SSREI11', 'solved_ids': [], 'gambit_ids': [],
    'fast_ids': []})
check(r.status_code == 200,
      f'Estudos POST dono fold 200 ({r.status_code})')
limiter._requests.clear()
r = estudos.get('/studies/progress?username=outra11')
check(r.status_code == 409
      and (r.get_json() or {}).get('code') == 'session_owner_mismatch',
      f'Estudos dono de outra conta 409 ({r.status_code})')

for _path in ('/messages/inexistente', '/studies/inexistente',
              '/users/inexistente', '/notifications/inexistente',
              '/achievements/inexistente', '/matchmaking/inexistente',
              '/gifts/inexistente', '/presence/inexistente',
              '/analysis/inexistente', '/bot_move/inexistente',
              '/bug-reports/inexistente', '/redeem_promo/inexistente',
              '/game/inexistente/xyz'):
    r = client().get(_path)
    check(r.status_code == 404 and r.is_json,
          f'404 JSON {_path} ({r.status_code})')
r = client().get('/pagina-inexistente-onze')
check(r.status_code == 302,
      f'pagina inexistente segue redirect ({r.status_code})')

# Compra real segue desligada.
limiter._requests.clear()
r = fan.post('/shop/packs/pack10/checkout', json={'paid': True})
check(r.status_code == 503,
      f'compra real segue desligada 503 ({r.status_code})')

print(f'\n{_checks[0]} checks, {len(errors)} falhas '
      f'({"Postgres" if USING_POSTGRES else "SQLite"})')
sys.exit(1 if errors else 0)
