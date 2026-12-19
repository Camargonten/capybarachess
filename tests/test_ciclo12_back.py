"""Ciclo 12 back: adversarial P2/P3 (desafio interno/convite/
presente x bloqueio, data de evento, reservado colado/leet/ponto,
bio anti-link, enquete homoglifa), perfil UNION duas fases +
estatisticas UNION + indices cobrindo + modos opt-in
history_only/nome-so, clube slim projetado + paginas
section=members/messages + torneios 1 varredura +
_club_member_stats JOIN, overview missoes hibrido + users
sort=games sem agrupar 2x. Integracao: front inline
(history_only/nome-so/section=members/messages anexando).

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo12back.db python3 tests/test_ciclo12_back.py
Bateria Postgres (mesmas expectativas, banco descartavel):
    DATABASE_URL=postgres://... python3 tests/test_ciclo12_back.py
(compra real desligada, sem producao/segredos)

Divergencias documentadas: sujeira de TIPO (BLOB/texto em coluna
numerica) so existe no SQLite — no PG a fixture roda a parte
semantica e a referencia e calculada das linhas reais dos dois
bancos. Desempate de membros por username, avatar tamanho/
formato, dia do clube UTC x SP e demais decisoes do Gabriel NAO
mudam neste ciclo.
"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo12back.db')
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
from core.constants import MISSION_DEFINITIONS, SHOP_ITEMS  # noqa: E402
from core.db import get_db  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import hash_password, is_reserved_name, limiter  # noqa: E402
from blueprints.admin import (  # noqa: E402
    _admin_coins_from_missions, _admin_overview_users,
    _admin_users_page, _parse_utc_ts, _safe_int)
from blueprints.social import _club_member_stats  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo12'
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


# --- 0. Unidade: reservado colado/digito/leet/ponto ----------------
for _name in ('sup0rte', 'suporte1', 'm0derador', 'capybara1',
              'EquipeOficial', 'equipeoficial', 's.u.p.o.r.t.e',
              'm o d', 'Clube Suporte1', 'MOD1', 'Sup0rte',
              'Suporte1', 'ajuda1', 'equipe1', '5uporte',
              'cap1vara', 'EquipeCapybara', 's.u.p.o.r.t.e1'):
    check(is_reserved_name(_name), f'reservado {_name!r}')
for _name in ('suportefan12', 'suportefan', 'Equipe do Bairro',
              'Ajuda no Xadrez', 'moderno12', 'ana12',
              'Clube do Bairro', 'sup', 'equipeajuda',
              'Clube Capybara', 'ajudante', 'moderadorfan'):
    check(not is_reserved_name(_name), f'livre {_name!r}')
check(is_reserved_name('SUP', ('sup',))
      and is_reserved_name('SUP1', ('sup',))
      and not is_reserved_name('sup'),
      'tag SUP/SUP1 reservada, username sup livre')

# --- 1. Admin: fixture suja x referencia + missoes + modos ---------
# (username, display, coins, penta, rating, inventory, last_login,
#  google, is_admin, country, invisible, presence)
FIXTURE = [
    ('ana12', 'Ana', 500, 3, 1200, '["frame_oak", "frame_rio"]',
     '2026-12-01 10:00:00', 'g-ana', 0, 'BR', 0,
     '2026-12-19 11:58:30'),
    ('beto12', 'Beto', 500, 3, 599, '["frame_oak"]',
     '2026-12-01 10:00:00', '', 0, 'BR', 1,
     '2026-12-19 11:58:29'),
    ('carla12', None, -50, -1, 600, '[]', None, None, None, '',
     None, '2026-12-19 11:45:00'),
    ('davi12', '', 0, 0, 799, None, '', '0', '1', 'US', '1',
     '2026-12-19 11:44:59'),
    ('elena12', 'Éclair', 1000, 10, 800,
     '["banner_penta_aurora", "banner_penta_aurora", "sumido12", 7]',
     '2026-12-18 12:00:00', 'g-elena', 1, 'FR', 0, None),
    ('fabio12', 'Fabio', 1000, 10, 999, '{"a": 1}',
     '2026-12-18 11:59:59', None, 0, '', 2, ''),
    ('gabi12', 'Gabi', 10, 0, 1000, 'lixo[', '2026-12-12 12:00:00',
     None, 0, '', 0, 'lixo'),
    ('heitor12', 'Heitor', 10, 0, 1199, '[["frame_oak"]]',
     '2026-12-12 11:59:59', None, 0, '', 0, None),
    ('iris12', 'Iris', 10, 0, 1200, '["frame\\u005foak"]',
     '2026-11-19 12:00:00', None, 0, '', 0, None),
    ('joao12', 'Joao', 10, 0, 1499, '[]', '2026-11-19 11:59:59',
     None, 0, '', 0, None),
    ('kira12', 'Kira', 10, 0, 1500, '[]', '2026-12-20 12:00:00',
     None, 0, '', 0, '2026-12-19 13:00:00'),
    ('luis12', 'Luis', 10, 0, 400, '[]', None, None, 0, '', 0,
     None),
    ('maria12', 'Maria', 10, 0, 400, '[]', 'lixo', None, 0, '', 0,
     ''),
    ('nina12', 'Nina', 10, 0, 400, '[]', '2026-12-19',
     None, 0, '', 0, '2026-12-19'),
    ('otavio12', 'Otavio', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19T11:59:00Z'),
    ('paula12', 'Paula', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19 11:59:00+03:00'),
    ('rafa12', 'Rafa', 10, 0, 400, '[]', '2026-01-01 00:00:00',
     None, 0, '', 0, '2026-12-19 11:59:00.999'),
    ('sara12', 'Sara', 10, 0, 400, '[]', '2026-12-9 1:2:3',
     None, 0, '', 0, None),
    ('tiago12', 'Tiago', 10, 0, 400, '[]', '2026-12-19 11:59:30',
     None, 0, '', 0, '2026-02-31 10:00:00'),
    ('uma12', 'Uma', 10, 0, 400, '[]', '2026-02-31 10:00:00',
     None, 0, '', 0, '2026-02-31 10:00:00'),
    ('vitor12', 'Vitor', '1_000', '2', '700', '[]',
     '2026-12-19 10:00:00', None, ' 1 ', '', 'false', None),
    ('wanda12', 'Wanda', '1.9', 1.9, 799.9, '[]',
     '2026-12-19 10:00:00', None, 1.5, '', 'true', None),
    ('xuxa12', 'Xuxa', 10 ** 18, 0, -5, '[]',
     '2026-12-19 10:00:00', None, 2, '', 0, None),
    ('yuri12', B('yuri12'), B('500'), 0, 400, B('["frame_bronze"]'),
     B('2026-12-19 10:00:00'), B('g-yuri'), B('1'), B('BR'), B('1'),
     B('2026-12-19 11:59:00')),
    (B('blob12'), 'Blob', 700, 1, 900, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('zeca12', 'İstanbul', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('İrem12', 'Irem', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('Kaan12', 'Kaan', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('sigma12', 'ΣΣ', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('pct12', 'a%b_c\\d', 10, 0, 400, '[]', '2026-12-19 10:00:00',
     None, 0, '', 0, None),
    ('twin12', 'Twin', 300, 2, 1100, '["frame_steel"]',
     '2026-12-19 10:00:00', 'g-twin', 0, 'BR', 0,
     '2026-12-19 11:59:00'),
    ('adm12', 'Adm', 99999, 99, 2000, '["frame_royal"]',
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
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, ?)", (B('twin12'), '2026-12-19 11:59:00'))
for _gid, _white, _black in (
        ('c12-g1', 'ana12', 'beto12'), ('c12-g2', 'ana12', 'ana12'),
        ('c12-g3', B('ana12'), 'carla12'), ('c12-g4', '', 'ana12'),
        ('c12-g5', None, 'beto12'), ('c12-g6', 'twin12', 'adm12')):
    if USING_POSTGRES and isinstance(_white, bytes):
        continue
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status) VALUES (?, ?, ?, 'ana12', 'pvp', "
        "'finished')", (_gid, _white, _black))
# Modos empatados (>8): mode_breakdown NAO fundido com games_agg
# (quebra empate, decisao do Gabriel) — top-8 sao 8 dos empatados.
for _i in range(10):
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, classic_mode, status) VALUES (?, 'ana12', "
        "'beto12', 'ana12', 'pvp', ?, 'finished')",
        (f'c12-mode{_i}', f'modo12_{_i}'))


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
    if _REF_COUNTS[0] is None:
        counts = {}
        for row in sql("SELECT player, COUNT(*) AS cnt FROM ("
                       "SELECT CAST(white_user AS TEXT) AS player "
                       "FROM games WHERE white_user IS NOT NULL "
                       "AND white_user != '' UNION ALL "
                       "SELECT CAST(black_user AS TEXT) AS player "
                       "FROM games WHERE black_user IS NOT NULL "
                       "AND black_user != ''"
                       ") t GROUP BY player"):
            counts[str(row['player'])] = _safe_int(row['cnt'])
        _REF_COUNTS[0] = counts
    counts = _REF_COUNTS[0]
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
            'inactive_label': __import__(
                'blueprints.admin', fromlist=['_format_inactivity']
            )._format_inactivity(diff, online),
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
      'admin overview identico em base suja '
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
                        _mismatch.append((_filter, _sort, _q, _limit))
check(_combos == 1792 and not _mismatch,
      f'admin users {_combos} combinacoes identicas ({_mismatch})')

# Missoes: fixture suja estendida x consulta antiga (referencia).
_MISSIONS_CLEAN = [('ana12', 1, 1), ('beto12', 1, 1),
                   ('ana12', 2, 0), ('carla12', 3, None),
                   ('luis12', 4, 1), ('heitor12', 999, 1),
                   ('iris12', 0, 1), ('joao12', -5, 1)]
for _u, _m, _c in _MISSIONS_CLEAN:
    sql("INSERT INTO missions (username, mission_id, claimed) "
        "VALUES (?, ?, ?)", (_u, _m, _c))
if not USING_POSTGRES:
    for _u, _m, _c in [
            (B('ana12'), 1, 1),          # gemea BLOB da limpa
            ('ana12', B('2'), 1),        # mission BLOB canonica
            ('davi12', 1.5, 1), ('elena12', '1abc', 1),
            ('fabio12', 3, '1abc'), ('gabi12', 4, 0.5),
            ('kira12', ' 4 ', 1),
            ('nina12', 5, B('1')),
            ('otavio12', '04', 1)]:
        sql("INSERT INTO missions (username, mission_id, claimed) "
            "VALUES (?, ?, ?)", (_u, _m, _c))
_rewards = {m.id: m.reward for m in MISSION_DEFINITIONS}
_ref_missions = sum(
    _rewards.get(_safe_int(r['mid']), 0) * _safe_int(r['owners'])
    for r in sql(
        "SELECT mid, COUNT(*) AS owners FROM ("
        "SELECT DISTINCT CAST(username AS TEXT) AS uname, "
        "CAST(mission_id AS TEXT) AS mid FROM missions "
        "WHERE COALESCE(CAST(claimed AS INTEGER), 0) >= 1"
        ") claimed_missions GROUP BY mid"))
with get_db() as _conn:
    _got_missions = _admin_coins_from_missions(_conn)
check(_got_missions == _ref_missions,
      f'missoes hibrido == antigo ({_got_missions} x '
      f'{_ref_missions})')
if not USING_POSTGRES:
    # Mescla 344: 'inf' cai no _safe_int da 343 (padrao, sem
    # OverflowError/500); total de missoes nao muda.
    sql("INSERT INTO missions (username, mission_id, claimed) "
        "VALUES ('xuxa12', 'inf', 1)")
    with get_db() as _conn:
        check(_admin_coins_from_missions(_conn) == _ref_missions,
              "missoes mission_id='inf' nao levanta nem soma (mescla)")
    sql("DELETE FROM missions WHERE username = 'xuxa12'")
    sql("INSERT INTO users (username, display_name, password, coins) "
        "VALUES ('inf12', 'Inf', 'x', 'inf')")
    with get_db() as _conn:
        _ov_inf = _admin_overview_users(_conn, NOW)
        _total_inf, _page_inf = _admin_users_page(
            _conn, NOW, 'all', 'inf12', 'coins', 200)
    check(_page_inf and _page_inf[0]['coins'] == 0
          and _ov_inf['total_coins'] == _ref_overview(_rows)['total_coins'],
          "admin coins='inf' vira 0 sem levantar (mescla 344)")
    sql("DELETE FROM users WHERE username = 'inf12'")

# Trace: agrupamento inteiro 1x em sort=games; DISTINCT de missoes
# so no ramo sujo.
if not USING_POSTGRES:
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_users_page(_conn, NOW, 'all', '', 'games', 10)
        _admin_coins_from_missions(_conn)
        _conn.set_trace_callback(None)
    _full = [t for t in _traces
             if 'GROUP BY player' in t and 'game_counts' in t]
    check(len(_full) == 1,
          f'trace sort=games: agrupamento inteiro 1x ({len(_full)})')
    _distinct = [t for t in _traces if 'DISTINCT' in t
                 and 'missions' in t]
    check(_distinct and all('= 0' in t for t in _distinct),
          'trace missoes: DISTINCT so no ramo sujo')

# Rotas do painel + empate de modos.
sql("UPDATE users SET password = ? WHERE username = 'adm12'",
    (hash_password(PW),))
# Mescla 344 (342): legado so dono/equipe ativa; adm12 entra na equipe.
sql("INSERT INTO admin_users (username, password_hash, role, "
    "daily_gift_limit, is_active) VALUES (?, 'x', 'admin', 25000, 1) "
    "ON CONFLICT (username) DO UPDATE SET role = 'admin', is_active = 1",
    ('adm12',))
adm = client()
r = adm.post('/login', json={'username': 'adm12', 'password': PW})
check(r.status_code == 200, f'login adm12 ({r.status_code})')
limiter._requests.clear()
r = adm.get('/admin/api/overview')
_ov = r.get_json() or {}
check(r.status_code == 200
      and _ov.get('users', {}).get('total') == len(_rows)
      and _ov.get('economy', {}).get('coins_from_missions')
      == _ref_missions,
      f'rota overview 200 missoes identicas ({r.status_code})')
_modes = _ov.get('games', {}).get('mode_breakdown', [])
check(len(_modes) == 8
      and [m['count'] for m in _modes]
      == sorted((m['count'] for m in _modes), reverse=True)
      and sum(1 for m in _modes
              if m['mode'].startswith('modo12_')) == 7,
      f'mode_breakdown empate >8 modos, top-8 ({_modes})')
r = client().get('/admin/api/overview')
check(r.status_code == 401, f'overview anonimo 401 ({r.status_code})')

# --- 2. Adversarial: bloqueio, evento, enquete, reservado, bio -----
def login(name):
    # Linha suja da fixture pode nao existir no PG (tipo): cria.
    if one("SELECT 1 AS x FROM users WHERE username = ?",
           (name,)) is None:
        sql("INSERT INTO users (username, display_name, password) "
            "VALUES (?, ?, 'x')", (name, name.upper()))
    sql("UPDATE users SET password = ?, coins = 100000, "
        "google_sub = ? WHERE username = ?",
        (hash_password(PW), f'g-{name}', name))
    c = client()
    r = c.post('/login', json={'username': name, 'password': PW})
    check(r.status_code == 200, f'login {name} ({r.status_code})')
    return c


ana = login('ana12')
beto = login('beto12')
carla = login('carla12')
davi = login('davi12')
eva, _r = register('eva12')
fabio, _r = register('fabio12x')
gabi, _r = register('gabi12x')
for _name in ('eva12', 'fabio12x', 'gabi12x'):
    sql("UPDATE users SET coins = 100000, google_sub = ? "
        "WHERE username = ?", (f'g-{_name}', _name))

limiter._requests.clear()
r = ana.post('/clubs/create', json={
    'name': 'Clube Doze', 'description': 'clube de teste',
    'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Doze ({r.status_code})')
club_id = (r.get_json() or {}).get('club_id')
for _name in ('beto12', 'carla12', 'davi12'):
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')", (club_id, _name))

# P2: desafio interno x bloqueio (dois sentidos + terceiro).
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/challenge',
             json={'time_control': '180,2', 'mode': 'blitz'})
check(r.status_code == 200, f'ana cria desafio ({r.status_code})')
_ch1 = (r.get_json() or {}).get('challenge_id') or val(one(
    "SELECT id FROM club_challenges WHERE club_id = ? "
    "ORDER BY id DESC", (club_id,)), 'id')
limiter._requests.clear()
r = ana.post('/users/block', json={'username': 'beto12'})
check(r.status_code == 200, f'ana bloqueia beto ({r.status_code})')
limiter._requests.clear()
r = beto.post(f'/clubs/{club_id}/accept_challenge',
              json={'challenge_id': _ch1})
check(r.status_code == 400,
      f'bloqueado aceita desafio 400 generico ({r.status_code})')
check(one("SELECT 1 AS x FROM games WHERE CAST(status AS TEXT) "
          "= 'active' AND ((CAST(white_user AS TEXT) = 'ana12' "
          "AND CAST(black_user AS TEXT) = 'beto12') OR "
          "(CAST(white_user AS TEXT) = 'beto12' AND "
          "CAST(black_user AS TEXT) = 'ana12'))") is None,
      'nenhuma partida ana x beto criada pelo desafio')
limiter._requests.clear()
r = beto.get(f'/clubs/{club_id}?members_limit=50')
check(all(ch['creator'] != 'ana12'
          for ch in (r.get_json() or {}).get('challenges', [])),
      'desafio de par bloqueado some do detalhe')
limiter._requests.clear()
r = beto.get('/notifications')
check(all(ch['creator'] != 'ana12' for ch in
          (r.get_json() or {}).get('club_challenges', [])),
      'desafio de par bloqueado some das notificacoes')
limiter._requests.clear()
r = carla.post(f'/clubs/{club_id}/accept_challenge',
               json={'challenge_id': _ch1})
check(r.status_code == 200,
      f'terceiro membro aceita normal ({r.status_code})')
sql("UPDATE games SET status = 'aborted' WHERE "
    "CAST(status AS TEXT) = 'active'")
limiter._requests.clear()
r = beto.post(f'/clubs/{club_id}/challenge',
              json={'time_control': '180,2', 'mode': 'blitz'})
_ch2 = (r.get_json() or {}).get('challenge_id') or val(one(
    "SELECT id FROM club_challenges WHERE club_id = ? "
    "ORDER BY id DESC", (club_id,)), 'id')
limiter._requests.clear()
r = carla.post('/users/block', json={'username': 'beto12'})
check(r.status_code == 200, f'carla bloqueia beto ({r.status_code})')
limiter._requests.clear()
r = carla.post(f'/clubs/{club_id}/accept_challenge',
               json={'challenge_id': _ch2})
check(r.status_code == 400,
      f'quem bloqueou o criador nao aceita ({r.status_code})')
limiter._requests.clear()
r = davi.post(f'/clubs/{club_id}/accept_challenge',
              json={'challenge_id': _ch2})
check(r.status_code == 200,
      f'sem bloqueio aceita desafio do beto ({r.status_code})')
sql("UPDATE games SET status = 'aborted' WHERE "
    "CAST(status AS TEXT) = 'active'")

# P3: convite pendente x bloqueio (dois sentidos, recusar livre).
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/invite', json={'username': 'eva12'})
_inv1 = (r.get_json() or {}).get('invite_id')
check(r.status_code == 200, f'ana convida eva ({r.status_code})')
limiter._requests.clear()
ana.post('/users/block', json={'username': 'eva12'})
limiter._requests.clear()
r = eva.get('/clubs/invites/me')
check((r.get_json() or {}).get('invites') == [],
      'convite de quem bloqueou some da lista')
limiter._requests.clear()
r = eva.post(f'/clubs/invites/{_inv1}/respond',
             json={'accept': True})
check(r.status_code == 404,
      f'aceite apos bloqueio 404 ({r.status_code})')
check(one("SELECT 1 AS x FROM club_members WHERE club_id = ? "
          "AND CAST(username AS TEXT) = 'eva12'",
          (club_id,)) is None, 'eva nao entrou no clube')
limiter._requests.clear()
r = eva.post(f'/clubs/invites/{_inv1}/respond',
             json={'accept': False})
check(r.status_code == 200,
      f'recusar convite com bloqueio 200 ({r.status_code})')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/invite',
             json={'username': 'fabio12x'})
_inv2 = (r.get_json() or {}).get('invite_id')
limiter._requests.clear()
fabio.post('/users/block', json={'username': 'ana12'})
limiter._requests.clear()
r = fabio.get('/clubs/invites/me')
check((r.get_json() or {}).get('invites') == [],
      'convite de quem eu bloqueei some da lista')
limiter._requests.clear()
r = fabio.post(f'/clubs/invites/{_inv2}/respond',
               json={'accept': True})
check(r.status_code == 404,
      f'aceite bloqueando o convidante 404 ({r.status_code})')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/invite',
             json={'username': 'gabi12x'})
_inv3 = (r.get_json() or {}).get('invite_id')
limiter._requests.clear()
r = gabi.post(f'/clubs/invites/{_inv3}/respond',
              json={'accept': True})
check(r.status_code == 200,
      f'convite sem bloqueio aceita ({r.status_code})')

# P3: presente pendente x bloqueio.
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('carla12', 'davi12', 'accepted')")
_carla_coins = val(one(
    "SELECT coins FROM users WHERE username = 'carla12'"), 'coins')
limiter._requests.clear()
r = carla.post('/gifts', json={
    'recipient': 'davi12', 'item_id': 'frame_oak',
    'message': 'oi do carla'})
_gift1 = (r.get_json() or {}).get('gift_id')
check(r.status_code == 200, f'carla presenteia davi ({r.status_code})')
limiter._requests.clear()
r = davi.post('/users/block', json={'username': 'carla12'})
check(r.status_code == 200, f'davi bloqueia carla ({r.status_code})')
check(val(one("SELECT status FROM gift_requests WHERE id = ?",
              (_gift1,)), 'status') == 'declined',
      'presente de bloqueado recusado no bloqueio')
check(val(one("SELECT coins FROM users WHERE username = 'carla12'"),
          'coins') == _carla_coins,
      'remetente estornado 1x no bloqueio')
limiter._requests.clear()
r = davi.get('/notifications')
check((r.get_json() or {}).get('gifts') == [],
      'caixa sem presente/mensagem do bloqueado')
limiter._requests.clear()
r = davi.post('/gifts/respond',
              json={'gift_id': _gift1, 'accept': True})
check(r.status_code == 404,
      f'aceite apos bloqueio 404 ({r.status_code})')
# Legado: presente pendente gravado com bloqueio ja existente.
sql("INSERT INTO gift_requests (sender, recipient, item_id, "
    "message, item_price, fee, status) VALUES ('carla12', "
    "'davi12', 'frame_rio', 'legado', 100, 5, 'pending')")
_gift2 = val(one("SELECT id FROM gift_requests "
                 "ORDER BY id DESC"), 'id')
limiter._requests.clear()
r = davi.get('/notifications')
check(all(g['id'] != _gift2
          for g in (r.get_json() or {}).get('gifts', [])),
      'presente legado de bloqueado fora da caixa')
_carla_coins = val(one(
    "SELECT coins FROM users WHERE username = 'carla12'"), 'coins')
limiter._requests.clear()
r = davi.post('/gifts/respond',
              json={'gift_id': _gift2, 'accept': True})
check(r.status_code == 404
      and val(one("SELECT status FROM gift_requests WHERE id = ?",
                  (_gift2,)), 'status') == 'declined'
      and val(one("SELECT coins FROM users "
                  "WHERE username = 'carla12'"), 'coins')
      == _carla_coins + 105,
      f'aceite legado recusa com estorno 1x ({r.status_code})')
limiter._requests.clear()
r = davi.post('/gifts/respond',
              json={'gift_id': _gift2, 'accept': True})
check(r.status_code == 404
      and val(one("SELECT coins FROM users "
                  "WHERE username = 'carla12'"), 'coins')
      == _carla_coins + 105,
      'segundo aceite nao estorna de novo')
# Quem nao bloqueou nao perde o presente (remetente bloqueou).
sql("INSERT INTO friend_requests (sender, recipient, status) "
    "VALUES ('eva12', 'fabio12x', 'accepted')")
limiter._requests.clear()
r = eva.post('/gifts', json={
    'recipient': 'fabio12x', 'item_id': 'frame_oak',
    'message': 'pra voce'})
_gift3 = (r.get_json() or {}).get('gift_id')
check(r.status_code == 200, f'eva presenteia fabio ({r.status_code})')
limiter._requests.clear()
eva.post('/users/block', json={'username': 'fabio12x'})
check(val(one("SELECT status FROM gift_requests WHERE id = ?",
              (_gift3,)), 'status') == 'pending',
      'presente de quem bloqueou segue pendente p/ o outro lado')
limiter._requests.clear()
r = fabio.get('/notifications')
check(any(g['id'] == _gift3
          for g in (r.get_json() or {}).get('gifts', [])),
      'quem nao bloqueou ve o presente na caixa')
limiter._requests.clear()
r = fabio.post('/gifts/respond',
               json={'gift_id': _gift3, 'accept': True})
check(r.status_code == 200,
      f'quem nao bloqueou aceita o presente ({r.status_code})')

# P3: data de evento com offset extremo sem 500.
for _when in ('9999-12-31T23:59:59-23:59',
              '0001-01-01T00:00:00+23:59'):
    limiter._requests.clear()
    r = ana.post(f'/clubs/{club_id}/events',
                 json={'title': 'Ev', 'starts_at': _when})
    check(r.status_code == 400,
          f'evento offset extremo {_when} 400 ({r.status_code})')
_future = (datetime.datetime.now(datetime.timezone.utc)
           + datetime.timedelta(days=2))
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/events', json={
    'title': 'Ev valido',
    'starts_at': _future.strftime('%Y-%m-%dT%H:%M:%S-03:00')})
check(r.status_code == 200,
      f'evento valido com offset 200 ({r.status_code})')
_ev = one("SELECT starts_at FROM club_calendar_events "
          "WHERE club_id = ? ORDER BY id DESC", (club_id,))
check(val(_ev, 'starts_at') == (
    _future + datetime.timedelta(hours=3)).strftime(
        '%Y-%m-%d %H:%M:%S'),
    f'evento gravado em UTC ({val(_ev, "starts_at")})')

# P3: enquete homoglifa.
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/polls', json={
    'question': 'vai?', 'options': ['Sim', 'Sіm']})
check(r.status_code == 400,
      f'enquete homoglifa 400 ({r.status_code})')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/polls', json={
    'question': 'vai?', 'options': ['Sim', 'Sím']})
check(r.status_code == 200,
      f'enquete acento distinto 200 ({r.status_code})')

# Reservado nas rotas + livres do ciclo 11.
for _name in ('sup0rte', 'suporte1', 'capybara1', 'm0derador'):
    register(_name, expect=400)
fan, _r = register('suportefan12')
sql("UPDATE users SET coins = 100000, google_sub = 'g-fan12' "
    "WHERE username = 'suportefan12'")
for _display in ('EquipeOficial', 's.u.p.o.r.t.e', 'Suporte1'):
    limiter._requests.clear()
    r = fan.post('/profile/name', json={'display_name': _display})
    check(r.status_code == 400,
          f'display {_display!r} 400 ({r.status_code})')
limiter._requests.clear()
r = fan.post('/profile/name',
             json={'display_name': 'Equipe do Bairro'})
check(r.status_code == 200,
      f'display Equipe do Bairro 200 ({r.status_code})')
for _club in ('EquipeOficial', 'Clube Suporte1'):
    limiter._requests.clear()
    r = fan.post('/clubs/create', json={
        'name': _club, 'description': '', 'badge_id': 1,
        'privacy': 'public'})
    check(r.status_code == 400,
          f'clube {_club!r} 400 ({r.status_code})')
for _tag in ('SUP', 'sup0rte', 'MOD1'):
    limiter._requests.clear()
    r = ana.post(f'/clubs/{club_id}/settings', json={'tag': _tag})
    check(r.status_code == 400,
          f'tag {_tag!r} 400 ({r.status_code})')
limiter._requests.clear()
r = ana.post(f'/clubs/{club_id}/settings', json={'tag': 'DOZE'})
check(r.status_code == 200, f'tag DOZE 200 ({r.status_code})')
for _nick in ('Sup0rte', 'Suporte1', 'EquipeOficial'):
    limiter._requests.clear()
    r = ana.post(f'/clubs/{club_id}/members/profile',
                 json={'nickname': _nick})
    check(r.status_code == 400,
          f'apelido {_nick!r} 400 ({r.status_code})')

# Bio anti-link.
for _bio, _expect in (('t.me/grupo', 400), ('exemplo . com', 400),
                      ('bit.ly/x', 400),
                      ('Jogo xadrez. Com amigos', 200),
                      ('Jogo xadrez.', 200)):
    limiter._requests.clear()
    r = fan.post('/profile/bio', json={'bio': _bio})
    check(r.status_code == _expect,
          f'bio {_bio!r} {_expect} ({r.status_code})')

# --- 3. Perfil: UNION duas fases x consulta antiga -----------------
hero, _r = register('hero12')
sql("UPDATE users SET display_name = 'Hero Doze', rating = 1500 "
    "WHERE username = 'hero12'")
for _opp in ('opp12a', 'opp12b'):
    sql("INSERT INTO users (username, display_name, password) "
        "VALUES (?, ?, 'x')", (_opp, _opp.upper()))
_base = datetime.datetime(2026, 12, 1, 12, 0, 0)
for _i in range(60):
    _created = (_base + datetime.timedelta(hours=_i)).strftime(
        '%Y-%m-%d %H:%M:%S')
    _white, _black = (('hero12', 'opp12a') if _i % 2 == 0
                      else ('opp12b', 'hero12'))
    _winner = ('white', 'black', 'draw', None)[_i % 4]
    _status = ('checkmate', 'resigned', 'draw_agreed',
               'aborted')[_i % 4]
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, created_at, "
        "time_initial, time_increment, rated) VALUES "
        "(?, ?, ?, 'hero12', 'pvp', ?, ?, ?, 180, 2, 1)",
        (f'c12-h{_i:03d}', _white, _black, _status, _winner,
         _created))
# Sujeira: futuro, invalido, mes 13, so data, T/Z, NULL, contra si,
# ativa (fora), winner/status BLOB (SQLite).
for _gid, _white, _black, _status, _winner, _created in (
        ('c12-futuro', 'hero12', 'opp12a', 'finished', 'white',
         '2999-01-01 00:00:00'),
        ('c12-zzz', 'hero12', 'opp12a', 'finished', 'black', 'zzz'),
        ('c12-mes13', 'opp12a', 'hero12', 'finished', 'draw',
         '2026-13-01 00:00:00'),
        ('c12-sodata', 'hero12', 'opp12b', 'finished', 'white',
         '2026-12-18'),
        ('c12-tz', 'opp12b', 'hero12', 'finished', 'black',
         '2026-12-18T10:00:00Z'),
        ('c12-nulo', 'hero12', 'opp12a', 'finished', 'white', None),
        ('c12-self', 'hero12', 'hero12', 'finished', 'white',
         '2026-12-17 00:00:00'),
        ('c12-ativa', 'hero12', 'opp12a', 'active', None,
         '2026-12-19 00:00:00'),
        ('c12-lixo', 'hero12', 'opp12a', 'finished', 'lixo',
         '2026-12-16 00:00:00')):
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, created_at) "
        "VALUES (?, ?, ?, 'hero12', 'pvp', ?, ?, ?)",
        (_gid, _white, _black, _status, _winner, _created))
if not USING_POSTGRES:
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, created_at) "
        "VALUES ('c12-blob', ?, 'hero12', 'hero12', 'pvp', ?, ?, ?)",
        (B('opp12a'), B('finished'), B('black'),
         B('2026-12-15 00:00:00')))

_HIST_STATUSES = (
    "('checkmate','stalemate','insufficient_material',"
    "'dead_position','seventy_five_moves','fivefold_repetition',"
    "'threefold_repetition','fifty_moves','draw_agreed','draw',"
    "'resigned','timeout','aborted','finished')")
_STATS_STATUSES = (
    "('checkmate','stalemate','insufficient_material',"
    "'dead_position','seventy_five_moves','fivefold_repetition',"
    "'threefold_repetition','fifty_moves','draw_agreed','draw',"
    "'resigned','timeout','finished')")


def _ref_history_ids(offset):
    return [r['id'] for r in sql(
        "SELECT id FROM games WHERE "
        "(CAST(white_user AS TEXT) = 'hero12' "
        "OR CAST(black_user AS TEXT) = 'hero12') "
        f"AND CAST(status AS TEXT) IN {_HIST_STATUSES} "
        "ORDER BY CASE WHEN datetime(CAST(created_at AS TEXT)) "
        "IS NULL OR CAST(created_at AS TEXT) "
        "> datetime('now', '+1 day') THEN 1 ELSE 0 END, "
        "CAST(created_at AS TEXT) DESC, CAST(id AS TEXT) DESC "
        "LIMIT 25 OFFSET ?", (offset,))]


limiter._requests.clear()
r = ana.get('/players/hero12')
_profile = r.get_json() or {}
check(r.status_code == 200
      and [h['game_id'] for h in _profile.get('history', [])]
      == _ref_history_ids(0),
      'perfil historico offset 0 == consulta antiga')
for _offset in (25, 50, 65, 100):
    limiter._requests.clear()
    r = ana.get(f'/players/hero12?offset={_offset}')
    check([h['game_id'] for h in (r.get_json() or {}).get(
        'history', [])] == _ref_history_ids(_offset),
        f'perfil historico offset {_offset} == consulta antiga')
_ref_stats = one(
    "SELECT COUNT(*) AS played, "
    "SUM(CASE WHEN (CAST(white_user AS TEXT) = 'hero12' "
    "AND CAST(winner AS TEXT) = 'white') "
    "OR (CAST(black_user AS TEXT) = 'hero12' "
    "AND CAST(winner AS TEXT) = 'black') THEN 1 ELSE 0 END) "
    "AS wins, "
    "SUM(CASE WHEN CAST(winner AS TEXT) = 'draw' THEN 1 ELSE 0 "
    "END) AS draws, "
    "SUM(CASE WHEN CAST(winner AS TEXT) IS NULL "
    "OR CAST(winner AS TEXT) NOT IN ('white', 'black', 'draw') "
    "THEN 1 ELSE 0 END) AS unknown FROM games WHERE "
    "(CAST(white_user AS TEXT) = 'hero12' "
    "OR CAST(black_user AS TEXT) = 'hero12') "
    f"AND CAST(status AS TEXT) IN {_STATS_STATUSES}")
_want_stats = {
    'played': _ref_stats['played'] or 0,
    'wins': _ref_stats['wins'] or 0,
    'draws': _ref_stats['draws'] or 0,
    'unknown': _ref_stats['unknown'] or 0}
_want_stats['losses'] = (_want_stats['played']
                         - _want_stats['wins']
                         - _want_stats['draws']
                         - _want_stats['unknown'])
check(_profile.get('stats') == _want_stats,
      f"perfil stats UNION == antigo ({_profile.get('stats')} x "
      f'{_want_stats})')
limiter._requests.clear()
r = ana.get('/players/hero12?history_only=1&offset=25')
_ho = r.get_json() or {}
check(set(_ho) == {'success', 'history'}
      and [h['game_id'] for h in _ho['history']]
      == _ref_history_ids(25),
      'history_only so history, igual ao cheio no offset')
limiter._requests.clear()
r = ana.get('/players/hero12?fields=display_name')
_no = r.get_json() or {}
check(_no == {'success': True, 'username': 'hero12',
              'display_name': 'Hero Doze'},
      f'fields=display_name so nome ({_no})')
for _path in ('/players/ninguem12?history_only=1',
              '/players/ninguem12?fields=display_name',
              '/players/ninguem12'):
    limiter._requests.clear()
    r = ana.get(_path)
    check(r.status_code == 404, f'perfil {_path} 404')
limiter._requests.clear()
r = ana.get('/players/hero12?history_only=lixo')
check('stats' in (r.get_json() or {}),
      'history_only valor invalido cai no perfil cheio')
if USING_POSTGRES:
    _idx = {r['indexname'] for r in sql(
        "SELECT indexname FROM pg_indexes WHERE indexname IN "
        "('games_profile_white_cast_idx', "
        "'games_profile_black_cast_idx')")}
else:
    _idx = {r['name'] for r in sql(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND name IN ('games_profile_white_cast_idx', "
        "'games_profile_black_cast_idx')")}
check(_idx == {'games_profile_white_cast_idx',
               'games_profile_black_cast_idx'},
      f'indices cobrindo do perfil existem ({_idx})')

# --- 4. Clube: slim, secoes, torneios, member_stats JOIN ----------
for _i in range(60):
    _name = f'm12_{_i:02d}'
    sql("INSERT INTO users (username, display_name, password, "
        "rating) VALUES (?, ?, 'x', 1000)", (_name, _name.upper()))
    sql("INSERT INTO club_members (club_id, username, role, "
        "checkins, donated) VALUES (?, ?, 'member', ?, ?)",
        (club_id, _name, _i % 5, _i * 10))
for _i in range(35):
    sql("INSERT INTO club_messages (club_id, sender, content) "
        "VALUES (?, 'ana12', ?)", (club_id, f'msg12 {_i}'))
sql("INSERT INTO club_bans (club_id, username, banned_by) "
    "VALUES (?, 'eva12', 'ana12')", (club_id,))
sql("INSERT INTO club_join_requests (club_id, username, status) "
    "VALUES (?, 'fabio12x', 'pending')", (club_id,))
sql("INSERT INTO club_events (club_id, actor, kind) "
    "VALUES (?, 'ana12', 'join')", (club_id,))
_ev_id = val(one("SELECT id FROM club_calendar_events "
                 "WHERE club_id = ? ORDER BY id DESC", (club_id,)),
             'id')
for _name in ('ana12', 'beto12'):
    sql("INSERT INTO club_event_rsvps (event_id, username, status) "
        "VALUES (?, ?, 'going')", (_ev_id, _name))
_now_text = datetime.datetime.now(
    datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, winner, created_at, updated_at) VALUES "
    "('c12-live', 'ana12', 'beto12', 'ana12', 'pvp', 'active', "
    "NULL, ?, ?)", (_now_text, _now_text))
sql("INSERT INTO games (id, white_user, black_user, creator_user, "
    "game_type, status, winner, created_at, updated_at) VALUES "
    "('c12-recent', 'ana12', 'beto12', 'ana12', 'pvp', 'finished', "
    "'white', ?, ?)", (_now_text, _now_text))
sql("INSERT INTO clubs (name, description, leader, badge_id, "
    "privacy, member_count, founder) VALUES ('Clube Rival Doze', "
    "'', 'beto12', 1, 'public', 1, 'beto12')")
_rival_id = val(one("SELECT id FROM clubs "
                    "WHERE name = 'Clube Rival Doze'"), 'id')
sql("INSERT INTO club_wars (club_a, club_b, status, created_by, "
    "winner_club_id) VALUES (?, ?, 'finished', 'ana12', ?)",
    (club_id, _rival_id, club_id))
_war_id = val(one("SELECT id FROM club_wars ORDER BY id DESC"), 'id')
sql("INSERT INTO club_war_games (war_id, game_id, white_user, "
    "black_user, winner, points_a, points_b) VALUES "
    "(?, 'c12-wargame', 'ana12', 'beto12', 'white', 2, 0)",
    (_war_id,))

# Torneios sobrepostos: 1 varredura, primeiro que cobre pontua.
_tourney_ids = []
for _name, _start, _end in (
        ('T Jan', '2026-01-01 00:00:00', '2026-01-31 00:00:00'),
        ('T2', '2026-12-01 00:00:00', '2026-12-10 00:00:00'),
        ('T3', '2026-12-05 00:00:00', '2026-12-20 00:00:00'),
        ('T4', '2026-12-15 00:00:00', '2026-12-31 00:00:00')):
    sql("INSERT INTO club_tournaments (club_id, name, starts_at, "
        "ends_at, status, created_by) VALUES (?, ?, ?, ?, 'open', "
        "'ana12')", (club_id, _name, _start, _end))
    _tourney_ids.append(val(one(
        "SELECT id FROM club_tournaments ORDER BY id DESC"), 'id'))
_hist12 = json.dumps([{'uci': 'e2e4'}] * 12)
_hist5 = json.dumps([{'uci': 'e2e4'}] * 5)
for _gid, _w, _b, _winner, _status, _when, _hist, _type in (
        ('c12-ta', 'ana12', 'beto12', 'white', 'checkmate',
         '2026-12-03 10:00:00', _hist12, 'pvp'),
        ('c12-tb', 'ana12', 'beto12', 'draw', 'draw_agreed',
         '2026-12-07 10:00:00', _hist12, 'pvp'),
        ('c12-tc', 'carla12', 'davi12', 'black', 'checkmate',
         '2026-12-17 10:00:00', _hist12, 'pvp'),
        ('c12-td', 'beto12', 'carla12', 'white', 'checkmate',
         '2026-12-25 10:00:00', _hist12, 'pvp'),
        ('c12-tshort', 'ana12', 'beto12', 'white', 'resigned',
         '2026-12-17 11:00:00', _hist5, 'pvp'),
        ('c12-tself', 'ana12', 'ana12', 'white', 'checkmate',
         '2026-12-17 12:00:00', _hist12, 'pvp'),
        ('c12-tbot', 'ana12', 'beto12', 'white', 'checkmate',
         '2026-12-17 13:00:00', _hist12, 'bot')):
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, created_at, "
        "updated_at, history) VALUES (?, ?, ?, 'ana12', ?, ?, ?, "
        "?, ?, ?)",
        (_gid, _w, _b, _type, _status, _winner, _when, _when,
         _hist))
if not USING_POSTGRES:
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, created_at, "
        "updated_at, history) VALUES (?, 'carla12', 'davi12', "
        "'ana12', 'pvp', 'checkmate', 'black', "
        "'2026-12-17 10:00:00', '2026-12-17 10:00:00', ?)",
        (B('c12-tc'), _hist12))

limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}')
_full = r.get_json() or {}
limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}?members_limit=50&messages_limit=30')
_slim = r.get_json() or {}
check(_full.get('success') and _slim.get('success'),
      'detalhe cheio e slim 200')
# Sem parametro: campos de sempre presentes (aba antiga intacta).
check('badge_name' in _full['club']
      and 'is_leader' in _full['club']
      and 'xp_next_level' in _full['extra']
      and 'members_total' in _full['extra']
      and all('sent_at' in m for m in _full['messages'])
      and all('banned_by' in b for b in _full['extra']['bans']),
      'sem parametro payload de sempre (campos mortos presentes)')
# Slim: projecao dos mortos/duplicados.
_sx = _slim['extra']
check('badge_name' not in _slim['club']
      and 'is_leader' not in _slim['club']
      and 'leader_banner' not in _slim['club']
      and 'xp_next_level' not in _sx
      and 'members_total' not in _sx
      and 'members_truncated' not in _sx
      and 'week_games' not in _sx
      and all(set(m) == {'username', 'online', 'wins', 'draws',
                         'losses', 'week_games', 'contribution',
                         'checkins', 'donated'}
              for m in _sx['members_stats'])
      and all(set(g) == {'display_name'}
              for e in _sx['events'] for g in e['going_details'])
      and all('banned_by' not in b for b in _sx['bans'])
      and all('created_by' not in p for p in _sx['polls'])
      and all(set(t) == {'id', 'name', 'standings'}
              for t in _sx['tournaments'])
      and all('created_at' not in f for f in _sx['feed'])
      and all('id' not in g and 'black_banner' not in g
              for g in _sx['live_games'] + _sx['recent_games'])
      and all(set(w) == {'id', 'opponent', 'score',
                         'opponent_score'}
              and set(w['opponent']) == {'id', 'name'}
              for w in _sx['war_history'])
      and all('sent_at' not in m and 'sender_banner' not in m
              for m in _slim['messages'])
      and all('created_at' not in j
              for j in _slim['join_requests']),
      'slim projetado sem campos mortos')
check(len(json.dumps(_slim)) < len(json.dumps(_full)),
      f"slim menor que cheio ({len(json.dumps(_slim))} < "
      f"{len(json.dumps(_full))})")
# Valores mantidos iguais aos do cheio (por username).
_full_stats = {m['username']: m
               for m in _full['extra']['members_stats']}
check(all(all(m[key] == _full_stats[m['username']][key]
              for key in m)
          for m in _sx['members_stats']),
      'slim members_stats valores iguais aos do cheio')
# Torneios: standings da 1 varredura.
_tourneys = {t['name']: {s['username']: s['points']
                         for s in t['standings']}
             for t in _sx['tournaments']}
check(_tourneys.get('T2') == {'ana12': 1.5, 'beto12': 0.5}
      and _tourneys.get('T3') == {'davi12': 1.0}
      and _tourneys.get('T4') == {'beto12': 1.0},
      f'torneios standings 1 varredura ({_tourneys})')

# Secoes: paginas concatenadas == detalhe slim maior.
limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}?members_limit=100&messages_limit=30')
_big = r.get_json() or {}
_pages = []
_stats_pages = []
for _offset in (0, 50):
    limiter._requests.clear()
    r = ana.get(f'/clubs/{club_id}?section=members'
                f'&members_limit=50&members_offset={_offset}')
    _page = r.get_json() or {}
    check(set(_page) == {'success', 'members', 'members_stats',
                         'members_total', 'members_offset',
                         'members_limit'},
          f'section=members chaves exatas offset {_offset}')
    _pages += _page.get('members', [])
    _stats_pages += _page.get('members_stats', [])
check([m['username'] for m in _pages]
      == [m['username'] for m in _big['members']]
      and _stats_pages == _big['extra']['members_stats']
      and _page.get('members_total') == 65,
      'section=members paginas == detalhe slim (sem duplicar/pular)')
limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}?section=messages&messages_limit=30')
_msg_page = r.get_json() or {}
check(_msg_page.get('messages') == _slim['messages']
      and _msg_page.get('messages_has_more') is True,
      'section=messages pagina == detalhe slim')
_cursor = _msg_page.get('messages_next_before_id')
limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}?section=messages&messages_limit=30'
            f'&messages_before_id={_cursor}')
_older = (r.get_json() or {}).get('messages', [])
limiter._requests.clear()
r = ana.get(f'/clubs/{club_id}?members_limit=50&messages_limit=100')
_all_msgs = (r.get_json() or {}).get('messages', [])
check(_older + _msg_page['messages'] == _all_msgs[-len(_older)
      - len(_msg_page['messages']):]
      and len({m['id'] for m in _older + _msg_page['messages']})
      == len(_older) + len(_msg_page['messages']),
      'section=messages cursor anexa sem duplicar')
# Visitante e privado nas secoes.
limiter._requests.clear()
r = eva.get(f'/clubs/{club_id}?section=members&members_limit=50')
check(r.status_code == 200
      and (r.get_json() or {}).get('members_stats') == [],
      'visitante section=members sem stats internas')
limiter._requests.clear()
r = eva.get(f'/clubs/{club_id}?section=messages&messages_limit=30')
check(r.status_code == 200
      and (r.get_json() or {}).get('messages') == [],
      'visitante section=messages vazio')
limiter._requests.clear()
r = ana.post('/clubs/create', json={
    'name': 'Clube Privado Doze', 'description': '',
    'badge_id': 1, 'privacy': 'private_approval'})
_priv_id = (r.get_json() or {}).get('club_id')
for _path in (f'/clubs/{_priv_id}?section=members&members_limit=50',
              f'/clubs/{_priv_id}?section=messages',
              f'/clubs/{_priv_id}?members_limit=50'):
    limiter._requests.clear()
    r = eva.get(_path)
    check(r.status_code == 403, f'privado {_path} 403')

# _club_member_stats JOIN (clube grande) == IN.
sql("INSERT INTO clubs (name, description, leader, badge_id, "
    "privacy, member_count, founder) VALUES ('Clube Grande Doze', "
    "'', 'ana12', 1, 'public', 501, 'ana12')")
_big_club = val(one("SELECT id FROM clubs "
                    "WHERE name = 'Clube Grande Doze'"), 'id')
_big_names = [f'big12_{_i:03d}' for _i in range(501)]
with get_db() as _conn:
    _conn.executemany(
        "INSERT INTO users (username, display_name, password) "
        "VALUES (?, ?, 'x')",
        [(n, n.upper()) for n in _big_names])
    _conn.executemany(
        "INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')",
        [(_big_club, n) for n in _big_names])
sql("INSERT INTO club_members (club_id, username, role) VALUES "
    "(?, 'orfao12', 'member')", (_big_club,))
if not USING_POSTGRES:
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')", (_big_club, B('big12_000')))
for _gid, _w, _b, _winner, _type in (
        ('c12-big1', 'big12_000', 'big12_001', 'white', 'pvp'),
        ('c12-big2', 'big12_001', 'big12_000', 'draw', 'pvp'),
        ('c12-big3', 'big12_000', 'orfao12', 'white', 'pvp'),
        ('c12-bigbot', 'big12_000', 'big12_001', 'white', 'bot')):
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, winner, updated_at) "
        "VALUES (?, ?, ?, 'ana12', ?, 'finished', ?, ?)",
        (_gid, _w, _b, _type, _winner, _now_text))
sql("INSERT INTO study_solved (username, puzzle_id, theme) "
    "VALUES ('big12_000', 'p1', 'attack')")
sql("INSERT INTO study_solved (username, puzzle_id, theme) "
    "VALUES ('big12_000', 'p2', 'study_fast')")
with get_db() as _conn:
    _join_stats = _club_member_stats(
        _conn, _big_names, club_id=_big_club)
    _in_stats = _club_member_stats(_conn, _big_names)
check(_join_stats == _in_stats,
      'member_stats JOIN == IN (orfao/gemea/bot/Estudos)')
check(_join_stats['big12_000']['games'] == 3
      and _join_stats['big12_000']['studies'] == 1,
      f"member_stats valores ({_join_stats['big12_000']})")

# Front inline (integracao Ciclo 12): as 4 trocas do impl-back
# aplicadas no template, sem mudar o comportamento visivel.
_tpl12 = open(os.path.join(
    ROOT, 'templates', 'index.html', 'index.html'),
    encoding='utf-8').read()
check('?offset=${offset}&history_only=1&fields=modal`'
      in _tpl12,
      'front: mostrar mais do perfil pede history_only=1+modal (Ciclo 13, sem avatar_hashes)')
check('/players/${encodeURIComponent(recipient)}'
      '?fields=display_name' in _tpl12,
      'front: desafio direto pede so o nome (fields=display_name)')
check('section=members&members_limit=${CLUB_MEMBERS_PAGE}'
      '&members_offset=${shown}&${avatarHashesQuery()}' in _tpl12
      and 'knownStats' in _tpl12
      and 'activeClubPayload.members_total' in _tpl12,
      'front: membros anexam pagina section=members deduplicando')
check('section=messages&messages_limit=${CLUB_MESSAGES_PAGE}'
      '&messages_before_id=${safeId(cursor)}' in _tpl12
      and 'messages_has_more: data.messages_has_more === true'
      in _tpl12
      and 'messages_next_before_id: data.messages_next_before_id'
      in _tpl12,
      'front: mensagens anexam pagina section=messages c/ cursor')
_social12 = open(os.path.join(
    ROOT, 'blueprints', 'social.py'), encoding='utf-8').read()
check('if len(good) >= need:' in _social12,
      'historico fase B so roda se a fase A nao enche a pagina')
check('clubMembersLimit = Math.min(500, clubMembersLimit'
      ' + CLUB_MEMBERS_PAGE);\n            // Libera' not in _tpl12,
      'front: mostrar mais nao rebaixa o detalhe inteiro')

# Compra real segue desligada.
limiter._requests.clear()
r = ana.post('/shop/packs/pack10/checkout', json={'paid': True})
check(r.status_code == 503,
      f'compra real segue desligada 503 ({r.status_code})')
limiter._requests.clear()
r = ana.post('/shop/packs/inexistente/checkout', json={'paid': True})
check(r.status_code in (404, 503),
      f'checkout pack invalido sem debitar ({r.status_code})')

print(f'\n{_checks[0]} checks, {len(errors)} falhas '
      f'({"Postgres" if USING_POSTGRES else "SQLite"})')
sys.exit(1 if errors else 0)
