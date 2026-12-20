"""Ciclo 14 back: adversarial P3 (offset clamp sem 500 em
digito Unicode/gigante e '+N' alem do teto, invisivel nao-Cf
clonando display/apelido/enquete/chat, bio anti-link TLD
generico/homoglifo/acento/ponto medio, bloqueio limpando
revanche pendente e escondendo pedido de entrada de quem
bloqueou, apelido/titulo/tag com controle/quebra) + overview
agg agrupado por bucket bk,rb,gf,af com joined enxuto
(variante A da auditoria de latencia, SEM MATERIALIZED —
variante B segue decisao do Gabriel), payload identico a
referencia do agg antigo em fixture suja (empates, BLOB,
erros), SQL 5 sem gemea/6 com. Front F1-F7 (perfil modal
dono/geracao, logout/troca fecha modal, criar/entrar clube e
convite com guarda) aplicado na integracao, checks no fim.

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo14back.db python3 tests/test_ciclo14_back.py
Bateria Postgres (mesmas expectativas semanticas, banco
descartavel; compra real desligada, sem producao/segredos).
Sujeira de TIPO (BLOB) so SQLite; no PG a fixture roda a
parte semantica e a referencia do overview e calculada das
linhas reais.
"""
import datetime
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo14back.db')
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
from core.db import _club_id_sane, get_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.packs import PAYMENTS_ENABLED  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import (  # noqa: E402
    limiter, message_has_unsafe_chars, name_has_unsafe_chars)
from blueprints.admin import (  # noqa: E402
    _ADMIN_COINS_CLAMP, _ADMIN_PENTA_CLAMP, _ADMIN_USER_FIELDS,
    _admin_joined_sql, _admin_num_sql, _admin_overview_users,
    _admin_threshold, _admin_txt_sql, _parse_utc_ts, _safe_int)
from blueprints.social import _offset_clamped  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo14'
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


# --- 0. Unidade: invisivel nao-Cf, Cc, offset, caronas -------------
_INV = ('\u034f', '\u115f', '\u1160', '\u17b4', '\u17b5',
        '\u2800', '\u3164', '\uffa0')
for _ch in _INV:
    check(name_has_unsafe_chars(f'Beto Rei{_ch}'),
          f'nome invisivel U+{ord(_ch):04X} recusado')
    check(message_has_unsafe_chars(f'oi{_ch}tudo'),
          f'mensagem invisivel U+{ord(_ch):04X} recusada')
for _bad in ('a\x01b', 'a\nb', 'a\tb', 'a\x7fb', 'a\x85b'):
    check(name_has_unsafe_chars(_bad),
          f'nome controle {_bad!r} recusado')
for _good in ('José Capivara', 'Capitã', 'Beto Rei', 'Sím',
              'Fabio ♞', 'Ana-Maria 2'):
    check(not name_has_unsafe_chars(_good),
          f'nome legitimo {_good!r} livre')
# Mensagem: emoji composto/VS e multilinha seguem legitimos.
for _good in ('oi\ntudo bem', 'bora jogar ♞️',
              'familia 👨‍👩‍👧 no clube', 'José joga\tbem'):
    check(not message_has_unsafe_chars(_good),
          f'mensagem legitima {_good!r} livre')

for _raw, _max, _want in (
        ('0', 100000, 0), ('25', 100000, 25),
        ('00025', 100000, 25), ('100000', 100000, 100000),
        ('100001', 100000, 100000), ('+100001', 100000, 100000),
        (' 100001 ', 100000, 100000),
        ('9' * 5000, 100000, 100000),
        ('0' * 5000 + '100001', 100000, 100000),
        ('²', 100000, 0), ('①', 100000, 0), ('abc', 100000, 0),
        ('-5', 100000, 0), ('+25', 100000, 0),
        (' 25 ', 100000, 0), ('', 100000, 0), (None, 100000, 0),
        ('10001', 10000, 10000), ('+10001', 10000, 10000),
        ('10000', 10000, 10000), ('9999', 10000, 9999)):
    check(_offset_clamped(_raw, _max) == _want,
          f'offset {_raw!r:.30} teto {_max} -> {_want}')

check(_club_id_sane('²') is None, 'club_id digito Unicode None')
check(_club_id_sane('9' * 5000) is None, 'club_id gigante None')
check(_club_id_sane('42') == 42, 'club_id texto legitimo 42')
check(_club_id_sane(B('42')) == 42, 'club_id BLOB legitimo 42')
check(_club_id_sane(0) is None, 'club_id zero None')

# --- 1. Overview bucket x referencia do agg antigo ------------------
# Base vazia: 0 grupos -> tudo zero, como o COALESCE antigo.
with get_db() as _conn:
    _ov0 = _admin_overview_users(_conn, NOW)
check(_ov0['total_users'] == 0 and _ov0['max_coins'] == 0
      and _ov0['online_now'] == 0 and _ov0['never_seen'] == 0
      and _ov0['top_wallets'] == [] and _ov0['top_items'] == []
      and all(v == 0 for v in _ov0['rating_buckets'].values()),
      'overview base vazia tudo zero')

# Fixture: limpos em cada bk/rb/gf/af + fronteiras exatas dos
# limiares + futuro + empates de coins/penta/rating/score;
# sujos de tipo/data/inventario; gemea TEXT+BLOB (so SQLite).
# username, coins, penta, rating, google, admin, login, presenca,
# inventario
_OV = [
    ('on14', 100, 2, 1500, 'g-on', 1, None,
     '2026-12-19 11:59:30', '["item14_a", "item14_b"]'),
    ('fut14', 100, 2, 2000, 'g-fut', 1, None,
     '2027-01-01 00:00:00', '["item14_a"]'),
    ('b90_14', 100, 2, 1499, '', 0, None,
     '2026-12-19 11:58:30', '[]'),
    ('m15_14', 100, 2, 1200, None, 0, None,
     '2026-12-19 11:50:00', '[]'),
    ('b900_14', 90, 0, 1199, None, 0, None,
     '2026-12-19 11:45:00', '[]'),
    ('d1_14', 50, 0, 1000, None, '1', '2026-12-19', None,
     '["item14_b"]'),
    ('b24_14', 50, 0, 999, 'g-24', 0, None,
     '2026-12-18 12:00:00', '[]'),
    ('d3_14', -5, -1, 800, 'g-3', 0, None,
     '2026-12-16 12:00:00', '[]'),
    ('b7_14', 10, 1, 799, None, 0, None,
     '2026-12-12 12:00:00', '[]'),
    ('d10_14', 10, 1, 600, None, 0, None,
     '2026-12-09 12:00:00', '["item14_c"]'),
    ('b30_14', 10, 1, 599, None, 0, None,
     '2026-11-19 12:00:00', '[]'),
    ('d60_14', 10, 1, 400, None, 0, None,
     '2026-10-20 12:00:00', '["item14_c"]'),
    ('never14', None, None, None, None, None, None, None, None),
    ('twin14', 70, 3, 1300, 'g-twin', 0, None,
     '2026-12-19 11:59:00', '["item14_a", "item14_c"]'),
    # Sujos (semanticos, rodam nos dois bancos):
    ('sujocoins14', 'abc', 1, 900, 'g-sujo', 'sim',
     '2026-12-19 11:00:00', None, '["item14_a"]'),
    ('sujodata14', 30, 0, 700, None, 0,
     '2026-02-31 10:00:00', None, 'lixo['),
    ('sujoano14', 30, 0, 700, None, 0,
     '0000-01-01 00:00:00', None, '[]'),
    ('sujofloat14', 30, 0, 1500.5, None, 0, None,
     '2026-12-19 11:59:45', '[]'),
]
for _u, _c, _p, _r, _g, _a, _login, _pres, _inv in _OV:
    # PG: coluna tipada nao aceita a sujeira de tipo (coins
    # texto, rating float, is_admin texto) — a referencia e
    # calculada das linhas reais, como nos ciclos 11-13.
    if USING_POSTGRES and any(
            v is not None and not isinstance(v, int)
            for v in (_c, _p, _r, _a)):
        continue
    sql("INSERT INTO users (username, display_name, password, "
        "coins, pentacoins, rating, google_sub, is_admin, "
        "last_login, inventory) VALUES (?, ?, 'x', ?, ?, ?, ?, "
        "?, ?, ?)",
        (_u, _u.upper(), _c, _p, _r, _g, _a, _login, _inv))
    if _pres:
        sql("INSERT INTO user_presence (username, last_seen_at) "
            "VALUES (?, ?)", (_u, _pres))
if not USING_POSTGRES:
    # Gemea TEXT+BLOB da presenca (multiplica a linha limpa),
    # BLOB em coins/display/google/admin/inventario/presenca,
    # presenca NULL duplicada e orfa invalida.
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, '2026-12-19 11:59:00')", (B('twin14'),))
    sql("INSERT INTO users (username, display_name, password, "
        "coins, pentacoins, rating, google_sub, is_admin, "
        "last_login, inventory) VALUES ('blob14', ?, 'x', ?, "
        "1, 1100, ?, ?, NULL, ?)",
        (B('Blob'), B('55'), B('g-blob'), B('1'),
         B('["item14_b"]')))
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES ('blob14', ?)", (B('2026-12-19 11:59:00'),))
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (NULL, '2026-12-19 11:59:00')")
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (NULL, '2026-12-19 11:58:00')")
    sql("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES (?, '2026-12-19 11:59:00')", (B('orf\xff14'),))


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


def _ref_overview():
    """Referencia: agg ANTIGO (SQL verbatim pre-ciclo14 sobre o
    joined cheio) + loop de sujos/wallets/inventario atuais."""
    clean_extra = " AND ".join((
        _admin_num_sql('u.coins'), _admin_num_sql('u.pentacoins'),
        _admin_num_sql('u.rating'), _admin_txt_sql('u.google_sub'),
        "(u.is_admin IS NULL OR u.is_admin IN (0, 1, '0', '1'))"))
    joined = _admin_joined_sql(_ADMIN_USER_FIELDS, clean_extra)
    thr = {s: _admin_threshold(NOW, s)
           for s in (90, 900, 86400, 7 * 86400, 30 * 86400)}
    with get_db() as conn:
        agg = conn.execute(
            f"""
            SELECT COUNT(*) AS total,
              COALESCE(SUM(CASE WHEN eff >= ? THEN 1 ELSE 0 END), 0)
                  AS online_now,
              COALESCE(SUM(CASE WHEN eff >= ? THEN 1 ELSE 0 END), 0)
                  AS active_15m,
              COALESCE(SUM(CASE WHEN eff >= ? THEN 1 ELSE 0 END), 0)
                  AS active_24h,
              COALESCE(SUM(CASE WHEN eff >= ? THEN 1 ELSE 0 END), 0)
                  AS active_7d,
              COALESCE(SUM(CASE WHEN eff >= ? THEN 1 ELSE 0 END), 0)
                  AS active_30d,
              COALESCE(SUM(CASE WHEN eff >= ? AND eff < ?
                  THEN 1 ELSE 0 END), 0) AS inactive_1_7d,
              COALESCE(SUM(CASE WHEN eff >= ? AND eff < ?
                  THEN 1 ELSE 0 END), 0) AS inactive_7_30d,
              COALESCE(SUM(CASE WHEN eff < ? THEN 1 ELSE 0 END), 0)
                  AS inactive_30d_plus,
              COALESCE(SUM(CASE WHEN eff IS NULL THEN 1 ELSE 0 END), 0)
                  AS never_seen,
              COALESCE(SUM(CASE WHEN google_sub IS NOT NULL
                  AND google_sub <> '' THEN 1 ELSE 0 END), 0)
                  AS google_linked,
              COALESCE(SUM(CASE WHEN TRIM(CAST(is_admin AS TEXT)) = '1'
                  THEN 1 ELSE 0 END), 0) AS admins,
              COALESCE(SUM({_ADMIN_COINS_CLAMP}), 0) AS total_coins,
              COALESCE(MAX({_ADMIN_COINS_CLAMP}), 0) AS max_coins,
              COALESCE(SUM({_ADMIN_PENTA_CLAMP}), 0)
                  AS total_pentacoins,
              COALESCE(SUM(CASE WHEN {_ADMIN_PENTA_CLAMP} > 0
                  THEN 1 ELSE 0 END), 0) AS users_with_pentacoins,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) < 600
                  THEN 1 ELSE 0 END), 0) AS bucket_400,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) >= 600
                  AND COALESCE(rating, 400) < 800 THEN 1 ELSE 0 END), 0)
                  AS bucket_600,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) >= 800
                  AND COALESCE(rating, 400) < 1000 THEN 1 ELSE 0 END), 0)
                  AS bucket_800,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) >= 1000
                  AND COALESCE(rating, 400) < 1200 THEN 1 ELSE 0 END), 0)
                  AS bucket_1000,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) >= 1200
                  AND COALESCE(rating, 400) < 1500 THEN 1 ELSE 0 END), 0)
                  AS bucket_1200,
              COALESCE(SUM(CASE WHEN COALESCE(rating, 400) >= 1500
                  THEN 1 ELSE 0 END), 0) AS bucket_1500
            FROM ({joined}) AS joined_users
            WHERE clean = 1
            """,
            (thr[90], thr[900], thr[86400], thr[7 * 86400],
             thr[30 * 86400], thr[7 * 86400], thr[86400],
             thr[30 * 86400], thr[7 * 86400], thr[30 * 86400]),
        ).fetchone()
        counters = {key: _safe_int(agg[key]) for key in (
            'online_now', 'active_15m', 'active_24h', 'active_7d',
            'active_30d', 'inactive_1_7d', 'inactive_7_30d',
            'inactive_30d_plus', 'never_seen', 'google_linked',
            'admins', 'total_coins', 'max_coins',
            'total_pentacoins', 'users_with_pentacoins')}
        rating_buckets = {
            '400-599': _safe_int(agg['bucket_400']),
            '600-799': _safe_int(agg['bucket_600']),
            '800-999': _safe_int(agg['bucket_800']),
            '1000-1199': _safe_int(agg['bucket_1000']),
            '1200-1499': _safe_int(agg['bucket_1200']),
            '1500+': _safe_int(agg['bucket_1500']),
        }
        total_users = _safe_int(agg['total'])
        dirty_rows = conn.execute(
            f"SELECT _uid, username, display_name, coins, "
            f"pentacoins, rating, last_login, google_sub, "
            f"is_admin, presence_invisible, last_seen_at "
            f"FROM ({joined}) AS joined_users WHERE clean = 0"
        ).fetchall()
    total_users += len(dirty_rows)
    for row in dirty_rows:
        coins = max(0, _safe_int(row['coins'], 0))
        penta = max(0, _safe_int(row['pentacoins'], 0))
        rating = _safe_int(row['rating'], 400)
        counters['total_coins'] += coins
        if coins > counters['max_coins']:
            counters['max_coins'] = coins
        counters['total_pentacoins'] += penta
        if penta > 0:
            counters['users_with_pentacoins'] += 1
        if row['google_sub']:
            counters['google_linked'] += 1
        if _is_admin_ref(row['is_admin']):
            counters['admins'] += 1
        if rating < 600:
            rating_buckets['400-599'] += 1
        elif rating < 800:
            rating_buckets['600-799'] += 1
        elif rating < 1000:
            rating_buckets['800-999'] += 1
        elif rating < 1200:
            rating_buckets['1000-1199'] += 1
        elif rating < 1500:
            rating_buckets['1200-1499'] += 1
        else:
            rating_buckets['1500+'] += 1
        last_dt = (_parse_utc_ts(row['last_seen_at'])
                   or _parse_utc_ts(row['last_login']))
        if last_dt is None:
            counters['never_seen'] += 1
        else:
            diff_sec = max(0, int((NOW - last_dt).total_seconds()))
            if diff_sec <= 90:
                counters['online_now'] += 1
            if diff_sec <= 15 * 60:
                counters['active_15m'] += 1
            if diff_sec <= 24 * 3600:
                counters['active_24h'] += 1
            if diff_sec <= 7 * 86400:
                counters['active_7d'] += 1
            if diff_sec <= 30 * 86400:
                counters['active_30d'] += 1
            if 24 * 3600 < diff_sec <= 7 * 86400:
                counters['inactive_1_7d'] += 1
            elif 7 * 86400 < diff_sec <= 30 * 86400:
                counters['inactive_7_30d'] += 1
            elif diff_sec > 30 * 86400:
                counters['inactive_30d_plus'] += 1
    # Wallets/inventario: logica antiga sobre o JOIN (referencia
    # do ciclo 13), empates por id.
    wallets = []
    for row in sql(
            "SELECT u.id AS _uid, u.username AS username, "
            "u.display_name AS display_name, u.coins AS coins, "
            "u.pentacoins AS pentacoins, u.rating AS rating "
            "FROM users u LEFT JOIN user_presence p "
            "ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)"):
        coins = max(0, _safe_int(row['coins'], 0))
        penta = max(0, _safe_int(row['pentacoins'], 0))
        wallets.append((-(penta * 1000 + coins),
                        _safe_int(row['_uid']), {
                            'username': _txt(row['username']),
                            'display_name': _txt(row['display_name'])
                                or _txt(row['username']),
                            'coins': coins,
                            'pentacoins': penta,
                            'rating': _safe_int(row['rating'], 400),
                        }))
    wallets.sort(key=lambda item: (item[0], item[1]))
    top_wallets = [w for _s, _i, w in wallets[:8]]
    total_items = coins_v = penta_v = 0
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
                total_items += n
                counts[item_id] = counts.get(item_id, 0) + n
                cand = (first_id, pos)
                if item_id not in first or cand < first[item_id]:
                    first[item_id] = cand
                if item_id in SHOP_ITEMS:
                    coins_v += _safe_int(SHOP_ITEMS[item_id], 0) * n
                elif item_id in PENTACOIN_ITEMS:
                    penta_v += _safe_int(
                        PENTACOIN_ITEMS[item_id], 0) * n
    top_items = sorted(
        [{'item_id': k, 'owners': v,
          'currency': ('pentacoin' if k in PENTACOIN_ITEMS
                       else 'camarcoin'),
          'price': PENTACOIN_ITEMS.get(k, SHOP_ITEMS.get(k, 0))}
         for k, v in counts.items()],
        key=lambda x: (-x['owners'], first[x['item_id']]))[:10]
    return {
        'total_users': total_users,
        'rating_buckets': rating_buckets,
        'top_wallets': top_wallets,
        'top_items': top_items,
        'total_unlocked_items': total_items,
        'catalog_value_coins': coins_v,
        'catalog_value_penta': penta_v,
        **counters,
    }


with get_db() as _conn:
    _ov = _admin_overview_users(_conn, NOW)
_ref = _ref_overview()
check(_ov == _ref,
      'overview bucket == referencia agg antigo (dict inteiro)')
check(json.dumps(_ov, sort_keys=True)
      == json.dumps(_ref, sort_keys=True),
      'overview bucket byte a byte (json sort_keys)')
if not USING_POSTGRES:
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _admin_overview_users(_conn, NOW)
        _conn.set_trace_callback(None)
    _agg_q = [t for t in _traces if 'GROUP BY bk, rb, gf, af' in t]
    check(len(_agg_q) == 1, 'trace agg bucket exatamente 1x')
    check(not [t for t in _traces if 'MATERIALIZED' in t.upper()],
          'trace sem MATERIALIZED (variante B e decisao)')
    check(len(_traces) == 6, 'overview users SQL exato c/ gemea 6')
    _pg = translate_sql(_agg_q[0]).sql
    check('?' not in _pg and 'datetime(' not in _pg
          and 'MATERIALIZED' not in _pg.upper()
          and 'GROUP BY bk, rb, gf, af' in _pg,
          'tradutor PG do agg bucket sem ?/datetime cru')
    sql("DELETE FROM user_presence WHERE username <> "
        "CAST(username AS TEXT)")
    sql("DELETE FROM user_presence WHERE username IS NULL")
    with get_db() as _conn:
        _traces = []
        _conn.set_trace_callback(_traces.append)
        _ov2 = _admin_overview_users(_conn, NOW)
        _conn.set_trace_callback(None)
    check(len(_traces) == 5, 'overview users SQL exato s/ gemea 5')
    check(_ov2 == _ref_overview(),
          'overview s/ gemea == referencia')
    # Mescla 344: coins='inf' vira padrao 0 (_safe_int da 343),
    # sem OverflowError; texto invalido segue levantando abaixo.
    sql("INSERT INTO users (username, display_name, password, "
        "coins, inventory) VALUES ('inf14', 'Inf', 'x', 'inf', "
        "'[]')")
    with get_db() as _conn:
        _ov_inf = _admin_overview_users(_conn, NOW)
    check(_ov_inf['total_coins'] == _ov2['total_coins']
          and _ov_inf['total_users'] == _ov2['total_users'] + 1,
          "coins='inf' vira 0 sem levantar (mescla 344)")
    sql("DELETE FROM users WHERE username = 'inf14'")
    sql("INSERT INTO users (username, display_name, password, "
        "coins, inventory) VALUES ('badinv14', 'Bad', 'x', 1, "
        "CAST(x'fffe' AS TEXT))")
    try:
        with get_db() as _conn:
            _admin_overview_users(_conn, NOW)
        check(False, 'inventario texto invalido levanta')
    except Exception as _exc:  # noqa: BLE001
        check(type(_exc).__name__ == 'OperationalError',
              f'inventario texto invalido OperationalError '
              f'({type(_exc).__name__})')
    sql("DELETE FROM users WHERE username = 'badinv14'")

# --- 2. Contas/clubes base -----------------------------------------
ana, _ = register('ana14')
beto, _ = register('beto14')
carla, _ = register('carla14')
davi, _ = register('davi14')
eva, _ = register('eva14')
fabio, _ = register('fabio14')
gabi, _ = register('gabi14')
heitor, _ = register('heitor14')
for _n in ('ana14', 'beto14', 'carla14', 'davi14', 'eva14',
           'fabio14', 'gabi14', 'heitor14'):
    sql("UPDATE users SET coins = 100000, google_sub = ? "
        "WHERE username = ?", (f'g-{_n}', _n))

r = post(ana, '/clubs/create', {'name': 'Clube Quatorze',
                                'description': 'teste',
                                'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Quatorze ({r.status_code})')
club_id = (r.get_json() or {}).get('club_id')
for _n, _role in (('beto14', 'member'), ('carla14', 'member'),
                  ('fabio14', 'member')):
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, ?)", (club_id, _n, _role))
r = post(ana, '/clubs/create', {'name': 'Clube Aprovacao14',
                                'description': 'teste',
                                'badge_id': 1,
                                'privacy': 'private_approval'})
appr_id = (r.get_json() or {}).get('club_id')
check(r.status_code == 200, 'cria clube aprovacao 14')
sql("INSERT INTO club_members (club_id, username, role) "
    "VALUES (?, 'fabio14', 'vice')", (appr_id,))

# --- 3. Offset clamp nas rotas (sem 500, sem duplicar) -------------
for _i in range(30):
    sql("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status, rated) VALUES "
        "(?, 'ana14', 'beto14', 'ana14', 'pvp', 'finished', 1)",
        (f'c14-g{_i}',))
for _off, _want in (('0', 25), ('25', 5), ('100001', 0),
                    ('+100001', 0), (' 100001 ', 0),
                    ('9' * 5000, 0), ('²', 25), ('①', 25),
                    ('abc', 25), ('-5', 25), ('+25', 25)):
    r = get(ana, '/players/ana14?history_only=1&fields=modal'
            f'&offset={urllib.parse.quote(_off)}')
    _hist = (r.get_json() or {}).get('history')
    check(r.status_code == 200 and _hist is not None
          and len(_hist) == _want,
          f'perfil offset {_off!r:.24} 200 c/ {_want} '
          f'({r.status_code})')
for _off, _want_n, _want_off in (
        ('0', 4, 0), ('2', 2, 2), ('10001', 0, 10000),
        ('+10001', 0, 10000), ('9' * 5000, 0, 10000),
        ('²', 4, 0), ('①', 4, 0)):
    r = get(ana, f'/clubs/{club_id}?section=members'
            f'&members_limit=50&members_offset='
            f'{urllib.parse.quote(_off)}')
    _body = r.get_json() or {}
    check(r.status_code == 200
          and len(_body.get('members') or []) == _want_n
          and _body.get('members_offset') == _want_off,
          f'clube members_offset {_off!r:.24} 200 c/ {_want_n} '
          f'eco {_want_off} ({r.status_code})')

# --- 4. Invisivel nao-Cf nas rotas ----------------------------------
r = post(beto, '/profile/name', {'display_name': 'Beto Rei'})
check(r.status_code == 200, f'display Beto Rei 200 ({r.status_code})')
r = post(carla, '/profile/name',
         {'display_name': 'Beto Rei\u034f'})
check(r.status_code == 400,
      f'display clone U+034F 400 ({r.status_code})')
r = post(davi, '/profile/name',
         {'display_name': 'Beto Rei\u115f'})
check(r.status_code == 400,
      f'display clone U+115F 400 ({r.status_code})')
r = post(carla, '/profile/name', {'display_name': 'Beto Rei'})
check(r.status_code == 400,
      f'display clone exato segue 400 ({r.status_code})')
r = post(eva, '/profile/name', {'display_name': 'Éva Capivara'})
check(r.status_code == 200,
      f'display acentuado legitimo 200 ({r.status_code})')
r = post(beto, f'/clubs/{club_id}/members/profile',
         {'nickname': 'Capitao'})
check(r.status_code == 200, f'apelido Capitao 200 ({r.status_code})')
r = post(carla, f'/clubs/{club_id}/members/profile',
         {'nickname': 'Capitao\u034f'})
check(r.status_code == 400,
      f'apelido clone U+034F 400 ({r.status_code})')
r = post(carla, f'/clubs/{club_id}/members/profile',
         {'nickname': 'Capitã'})
check(r.status_code == 200,
      f'apelido acentuado legitimo 200 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/polls',
         {'question': 'Bora?', 'options': ['Sim', 'Sim\u115f']})
check(r.status_code == 400,
      f'enquete Sim x Sim+U+115F 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/polls',
         {'question': 'Bora\u2800?', 'options': ['Sim', 'Nao']})
check(r.status_code == 400,
      f'enquete pergunta U+2800 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/polls',
         {'question': 'Bora?', 'options': ['Sim', 'Sím']})
check(r.status_code == 200,
      f'enquete Sim x Sím segue 200 ({r.status_code})')
r = post(beto, f'/clubs/{club_id}/message',
         {'content': 'oi\u115ftudo'})
check(r.status_code == 400,
      f'chat clube U+115F 400 ({r.status_code})')
r = post(beto, f'/clubs/{club_id}/message',
         {'content': 'oi\ntudo bem'})
check(r.status_code == 200,
      f'chat multilinha legitimo 200 ({r.status_code})')
r = post(fabio, '/profile/bio', {'bio': 'oi\u034ftudo'})
check(r.status_code == 400, f'bio U+034F 400 ({r.status_code})')

# --- 5. Bio anti-link -----------------------------------------------
for _bio in ('exemplo.site', 'golpe.app', 'exemplo.online',
             'is.gd/x', 'rb.gy/x', 'exemplo.co', 'exemplo.info',
             'exemplo.dev', 'exemplo.club', 'exemplo.live',
             't.mе/grupo', 'exemplo.cоm', 't.mé', 'exemplo.cóm',
             't·me/x', 't⋅me/x', 'exemplo . site', 't.me/grupo',
             'www.exemplo.site', 'https://exemplo.site'):
    r = post(fabio, '/profile/bio', {'bio': _bio})
    check(r.status_code == 400,
          f'bio link {_bio!r} 400 ({r.status_code})')
for _bio in ('Jogo xadrez. Com amigos', 'exemplo. com amigos',
             'Capivara fã. Bora jogar', 'jogo · xadrez',
             'capivara fã . bora', 'versao 1.5 do jogo',
             'e.g. capivara', 'Sr. Capivara joga',
             'Jogo xadrez.'):
    r = post(fabio, '/profile/bio', {'bio': _bio})
    check(r.status_code == 200,
          f'bio comum {_bio!r} 200 ({r.status_code})')
check(val(one("SELECT bio FROM users WHERE username = 'fabio14'"),
          'bio') == 'Jogo xadrez.',
      'bio gravada e a legitima, sem dobra da checagem')

# --- 6. Bloqueio x revanche/pedido de entrada pendentes -------------
# Revanche recebida: davi pede, eva bloqueia -> some e encerra.
sql("INSERT INTO games (id, white_user, black_user, "
    "creator_user, game_type, status, rated) VALUES "
    "('c14-rem1', 'davi14', 'eva14', 'davi14', 'pvp', "
    "'checkmate', 0)")
r = post(davi, '/game/c14-rem1/rematch')
check(r.status_code == 200, f'davi pede revanche ({r.status_code})')
_rem1 = val(one("SELECT id FROM rematch_requests WHERE "
                "CAST(game_id AS TEXT) = 'c14-rem1'"), 'id')
r = get(eva, '/notifications')
check(any(x.get('requester') == 'davi14' for x in
          (r.get_json() or {}).get('rematches') or []),
      'caixa da eva tem a revanche antes do bloqueio')
post(eva, '/users/block', {'username': 'davi14'})
r = get(eva, '/notifications')
check(not any(x.get('requester') == 'davi14' for x in
              (r.get_json() or {}).get('rematches') or []),
      'caixa de quem bloqueou sem a revanche')
check(val(one("SELECT status FROM rematch_requests WHERE id = ?",
              (_rem1,)), 'status') == 'declined',
      'revanche pendente encerrada no bloqueio')
r = post(eva, '/game/rematch/respond',
         {'request_id': _rem1, 'accept': True})
check(r.status_code == 404,
      f'aceitar revanche encerrada 404 ({r.status_code})')
check(one("SELECT 1 AS x FROM games WHERE CAST(status AS TEXT) "
          "= 'active' AND CAST(white_user AS TEXT) IN "
          "('davi14', 'eva14')") is None,
      'nenhuma partida criada da revanche bloqueada')
# Revanche enviada: fabio pede, fabio bloqueia gabi -> some dos
# dois lados, sem update do proprio declined p/ quem bloqueou.
sql("INSERT INTO games (id, white_user, black_user, "
    "creator_user, game_type, status, rated) VALUES "
    "('c14-rem2', 'fabio14', 'gabi14', 'fabio14', 'pvp', "
    "'checkmate', 0)")
r = post(fabio, '/game/c14-rem2/rematch')
check(r.status_code == 200, f'fabio pede revanche ({r.status_code})')
post(fabio, '/users/block', {'username': 'gabi14'})
r = get(gabi, '/notifications')
check(not any(x.get('requester') == 'fabio14' for x in
              (r.get_json() or {}).get('rematches') or []),
      'caixa da bloqueada sem a revanche enviada')
r = get(fabio, '/notifications')
check((r.get_json() or {}).get('rematch_updates') == [],
      'sem update do declined gerado pelo proprio bloqueio')
# Legado (bloqueio anterior ao ciclo): filtro esconde, recusar
# segue livre, aceitar segue barrado.
sql("INSERT INTO games (id, white_user, black_user, "
    "creator_user, game_type, status, rated) VALUES "
    "('c14-rem3', 'heitor14', 'carla14', 'heitor14', 'pvp', "
    "'checkmate', 0)")
sql("INSERT INTO rematch_requests (game_id, requester, "
    "opponent, status) VALUES ('c14-rem3', 'heitor14', "
    "'carla14', 'pending')")
_rem3 = val(one("SELECT id FROM rematch_requests WHERE "
                "CAST(game_id AS TEXT) = 'c14-rem3'"), 'id')
sql("INSERT INTO user_blocks (blocker, blocked) VALUES "
    "('carla14', 'heitor14')")
r = get(carla, '/notifications')
check(not any(x.get('requester') == 'heitor14' for x in
              (r.get_json() or {}).get('rematches') or []),
      'legado: caixa de quem bloqueou sem a revanche')
r = post(carla, '/game/rematch/respond',
         {'request_id': _rem3, 'accept': True})
check(r.status_code == 404,
      f'legado: aceitar barrado 404 ({r.status_code})')
r = post(carla, '/game/rematch/respond',
         {'request_id': _rem3, 'accept': False})
check(r.status_code == 200,
      f'legado: recusar segue livre 200 ({r.status_code})')
# Pedido de entrada: some p/ lider que bloqueou, terceiro
# oficial ve, aprovar barrado, recusar livre.
r = post(eva, '/clubs/join', {'club_id': appr_id})
check(r.status_code == 200
      and (r.get_json() or {}).get('pending_approval'),
      'eva pede entrada no clube aprovacao')
r = post(gabi, '/clubs/join', {'club_id': appr_id})
check(r.status_code == 200, 'gabi pede entrada (controle)')
post(ana, '/users/block', {'username': 'eva14'})
r = get(ana, f'/clubs/{appr_id}?members_limit=50')
_jr = [x.get('username') for x in
       (r.get_json() or {}).get('join_requests') or []]
check('eva14' not in _jr and 'gabi14' in _jr,
      f'lider que bloqueou sem eva, com gabi ({_jr})')
r = get(fabio, f'/clubs/{appr_id}?members_limit=50')
_jr = [x.get('username') for x in
       (r.get_json() or {}).get('join_requests') or []]
check('eva14' in _jr, 'terceiro oficial segue vendo o pedido')
r = post(fabio, f'/clubs/{appr_id}/join_requests/respond',
         {'username': 'eva14', 'accept': True})
check(r.status_code == 404,
      f'aprovar bloqueada pelo lider 404 ({r.status_code})')
check(one("SELECT 1 AS x FROM club_members WHERE club_id = ? "
          "AND username = 'eva14'", (appr_id,)) is None,
      'bloqueada nao entrou no clube')
r = post(fabio, f'/clubs/{appr_id}/join_requests/respond',
         {'username': 'eva14', 'accept': False})
check(r.status_code == 200,
      f'recusar pedido segue livre 200 ({r.status_code})')
r = post(ana, f'/clubs/{appr_id}/join_requests/respond',
         {'username': 'gabi14', 'accept': True})
check(r.status_code == 200,
      f'aprovar nao-bloqueada segue 200 ({r.status_code})')

# --- 7. Apelido/titulo/tag com controle/quebra ----------------------
for _nick in ('a\x01b', 'a\nb'):
    r = post(beto, f'/clubs/{club_id}/members/profile',
             {'nickname': _nick})
    check(r.status_code == 400,
          f'apelido {_nick!r} 400 ({r.status_code})')
for _title in ('x\x01y', 'x\ny'):
    r = post(ana, f'/clubs/{club_id}/members/profile',
             {'username': 'beto14', 'title': _title})
    check(r.status_code == 400,
          f'titulo {_title!r} 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/members/profile',
         {'username': 'beto14', 'title': 'Capitão'})
check(r.status_code == 200,
      f'titulo legitimo 200 ({r.status_code})')
for _tag in ('A\x01B', 'A\nB'):
    r = post(ana, f'/clubs/{club_id}/settings', {'tag': _tag})
    check(r.status_code == 400,
          f'tag {_tag!r} 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'CAPY'})
check(r.status_code == 200, f'tag legitima 200 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'CAPY'})
check(r.status_code == 200,
      f'tag reenvio atual 200 ({r.status_code})')
# Legado: reenviar o valor atual com quebra nao trava.
sql("UPDATE club_members SET nickname = ? WHERE club_id = ? "
    "AND username = 'beto14'", ('legado\nx', club_id))
r = post(beto, f'/clubs/{club_id}/members/profile',
         {'nickname': 'legado\nx'})
check(r.status_code == 200,
      f'apelido legado reenviado 200 ({r.status_code})')
sql("UPDATE clubs SET tag = ? WHERE id = ?", ('L\nG', club_id))
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'L\nG'})
check(r.status_code == 200,
      f'tag legada reenviada 200 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'CAPY'})
check(r.status_code == 200, f'tag volta legitima 200 ({r.status_code})')

# --- 8. Carona: mission_id sujo nao derruba sync --------------------
if not USING_POSTGRES:
    sql("INSERT INTO missions (username, mission_id, progress, "
        "completed, claimed) VALUES ('ana14', '²', 0, 0, 0)")
    sql("INSERT INTO missions (username, mission_id, progress, "
        "completed, claimed) VALUES ('ana14', ?, 0, 0, 0)",
        ('9' * 5000,))
    sql("INSERT INTO missions (username, mission_id, progress, "
        "completed, claimed) VALUES ('ana14', '--5', 0, 0, 0)")
r = post(ana, '/studies/progress',
         {'username': 'ana14', 'solved_ids': [], 'gambit_ids': [],
          'fast_ids': []})
check(r.status_code == 200,
      f'sync estudos c/ mission_id sujo 200 ({r.status_code})')

# Front inline (integracao Ciclo 14): F1-F7 do impl-back aplicados
# no template, sem id/frase/asset novo; busy por geracao e resposta
# da conta anterior nao anexa/abre/grava na seguinte.
_tpl14 = open(os.path.join(
    ROOT, 'templates', 'index.html', 'index.html'),
    encoding='utf-8').read()
def _seg14(inicio, fim):
    return _tpl14[_tpl14.index(inicio):_tpl14.index(fim,
        _tpl14.index(inicio))]
_hist14 = _seg14('function loadMoreProfileHistory',
                 'function openPlayerProfile')
check('let profileHistoryBusyGeneration = -1;' in _tpl14
      and '(profileHistoryBusy && profileHistoryBusyGeneration === generation)' in _hist14
      and 'username !== viewedPlayerName || !sessionStillCurrent(owner, generation)' in _hist14
      and 'username === viewedPlayerName && sessionStillCurrent(owner, generation)' in _hist14
      and 'if (profileHistoryBusyGeneration === generation)' in _hist14,
      'front F1: historico do perfil busy/guarda dono/geracao')
_prof14 = _seg14('function openPlayerProfile', '// --- REPLAY')
check('const owner = userData.username, generation = sessionGeneration;' in _prof14
      and 'username !== viewedPlayerName || !sessionStillCurrent(owner, generation)' in _prof14
      and 'username === viewedPlayerName && sessionStillCurrent(owner, generation)' in _prof14,
      'front F2: abrir perfil descarta resposta da conta anterior')
check(_tpl14.count('viewedPlayerName = null; profileHistoryOffset = 0;  // Ciclo 14') == 2,
      'front F3: logout e troca de conta fecham modal e zeram perfil')
_create14 = _seg14('function submitCreateClub',
                   'async function joinClubPrompt')
check('let createClubBusyGeneration = -1;' in _tpl14
      and '(createClubBusy && createClubBusyGeneration === generation)' in _create14
      and _create14.count('sessionStillCurrent(owner, generation)') == 2
      and 'if (createClubBusyGeneration === generation) createClubBusy = false;' in _create14,
      'front F4: criar clube nao grava coins/abre na conta seguinte')
_join14 = _seg14('async function joinClubPrompt',
                 'function respondClubJoinRequest')
check('let joinClubBusyGeneration = -1;' in _tpl14
      and _join14.index('const owner = userData.username') < _join14.index('uiPrompt')
      and _join14.count('sessionStillCurrent(owner, generation)') == 2
      and 'if (joinClubBusyGeneration === generation) joinClubBusy = false;' in _join14,
      'front F5: entrar no clube captura antes do prompt e guarda')
_code14 = _seg14('async function joinClubByCode',
                 'function loadClubInvites')
check(_code14.index('const owner = userData.username') < _code14.index('await clubPost')
      and _code14.count('sessionStillCurrent(owner, generation)') == 2,
      'front F6: entrar por codigo guarda apos o await e no erro')
_inv14 = _seg14('function respondClubInvite', 'function setClubRole')
check('let clubInviteBusyGeneration = -1;' in _tpl14
      and '(clubInviteBusy && clubInviteBusyGeneration === generation)' in _inv14
      and _inv14.count('sessionStillCurrent(owner, generation)') == 2
      and 'if (clubInviteBusyGeneration === generation) clubInviteBusy = false;' in _inv14,
      'front F7: convite de clube nao abre na conta seguinte')
check(_tpl14.count('sessionStillCurrent(') == 135  # Ciclo 16: +40 guardas P2/P3 (conta sensivel/criacao/entrada); ciclo 15: 95
      and _tpl14.count('escapeHtml(') == 341
      and _tpl14.count('innerHTML') == 101,
      'front F1-F7: +12 guardas, sem escapeHtml/innerHTML novo')

print(f"\n{len(errors)} falhas em {_checks[0]} checks"
      if errors else f"\n{_checks[0]}/{_checks[0]} checks ok")
sys.exit(1 if errors else 0)
