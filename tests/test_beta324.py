"""Beta 324: latencia em /clubs/list — rating do recomendado fundido.

Antes (Beta 323): GET /clubs/list?sort=recommended fazia, antes da
SELECT de clubes, um SELECT separado do rating do usuario em users
(p/ ordenar por ABS(min_rating - meu_rating)). Agora o rating vem
como subquery escalar na propria ORDER BY (mesmo CAST/COALESCE de
antes; o teto de magnitude do _safe_int refeito no SQL; sem linha
de usuario os dois primeiros termos viram constantes e cai na
ordenacao padrao). Medido local (sonda probe324, 323 vs 324):
recommended 4 -> 3 SQL em todas as variantes de rating (900, texto
podre, NULL, gigante, texto numerico), payloads identicos campo a
campo, ordem incluida.
DATABASE_PATH=/tmp/b324.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta324.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b324.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!324xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL/conexoes (mesmo metodo das Betas 297-323)
_stats = {'sql': 0, 'queries': [], 'conn': 0}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
    _stats['conn'] += 1
    conn = _orig_get_conn()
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
    _stats['conn'] = 0
    result = fn()
    return result, _stats['sql'], list(_stats['queries']), _stats['conn']


def names(data):
    return [x['name'] for x in (data or {}).get('clubs', [])]


check("'0.9.0-beta.332'" in read('core', 'config.py'), 'APP_VERSION beta.330')

a = client('club324a')   # lider dos clubes publicos
b = client('club324b')   # membro do clube 1; nao-membro do privado
c = client('club324c')   # lider do clube privado
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000, rating = 900")


def mkclub(name):
    r = a.post('/clubs/create', json={'name': name, 'description': 'desc ' + name,
                                      'privacy': 'public'})
    assert r.status_code == 200, (name, r.status_code, r.data[:200])
    return r.get_json()['club_id']


id1 = mkclub('Clube Perto Oito')     # min 800, aberto, 5 membros
id2 = mkclub('Clube Exato Nove')     # min 900, aberto, 1 membro
id3 = mkclub('Clube Longe Mil')      # min 1000, aberto, 9 membros
id4 = mkclub('Clube Fechado Nove')   # min 900, FECHADO, 99 membros
r = b.post('/clubs/join', json={'club_id': id1})
check(r.status_code == 200, f'b entra no Perto Oito ({r.status_code})')
r = c.post('/clubs/create', json={'name': 'Clube Secreto 324', 'description': 'desc secreta',
                                  'privacy': 'private_approval', 'tag': 'SEC', 'slogan': 'shh'})
check(r.status_code == 200, f'cria clube privado ({r.status_code})')
priv_id = r.get_json()['club_id']
with get_db() as conn:
    conn.execute("UPDATE clubs SET min_rating = 800, recruiting_open = 1, member_count = 5 WHERE id = ?", (id1,))
    conn.execute("UPDATE clubs SET min_rating = 900, recruiting_open = 1, member_count = 1 WHERE id = ?", (id2,))
    conn.execute("UPDATE clubs SET min_rating = 1000, recruiting_open = 1, member_count = 9 WHERE id = ?", (id3,))
    conn.execute("UPDATE clubs SET min_rating = 900, recruiting_open = 0, member_count = 99 WHERE id = ?", (id4,))
    conn.execute("UPDATE clubs SET min_rating = 850, recruiting_open = 1, member_count = 3 WHERE id = ?", (priv_id,))

# quente padrao segue 3 SQL (Beta 323) e membership via EXISTS
r, n_sql, queries, _ = counted(lambda: b.get('/clubs/list'))
check(r.status_code == 200 and n_sql == 3, f'quente padrao 3 SQL (veio {n_sql})')
check(names(r.get_json()) == ['Clube Fechado Nove', 'Clube Longe Mil', 'Clube Perto Oito',
                              'Clube Secreto 324', 'Clube Exato Nove'],
      'padrao: member_count DESC, id ASC (ordem da sonda 323/324)')

# recommended quente: 3 SQL (era 4 na 323), sem SELECT separado de rating
r, n_sql, queries, _ = counted(lambda: b.get('/clubs/list?sort=recommended'))
check(r.status_code == 200 and n_sql == 3, f'recommended 3 SQL (veio {n_sql}; era 4 na 323)')
check(not any(q.strip().upper().startswith('SELECT COALESCE(CAST(RATING AS INTEGER)') for q in queries),
      'sem SELECT separado de rating do usuario')
check(any('CASE WHEN' in q.upper() and 'FROM USERS' in q.upper() for q in queries),
      'subquery escalar de rating na ORDER BY')
check(names(r.get_json()) == ['Clube Exato Nove', 'Clube Secreto 324', 'Clube Longe Mil',
                              'Clube Perto Oito', 'Clube Fechado Nove'],
      'recommended rating 900: exato, perto(850), empate 100 por membros, fechado por ultimo')


def set_rating(value):
    with get_db() as conn:
        if value is None:
            conn.execute("UPDATE users SET rating = NULL WHERE username = 'club324b'")
        else:
            conn.execute("UPDATE users SET rating = ? WHERE username = 'club324b'", (value,))


# rating texto podre: CAST -> 0 (mesma ordem medida na 323)
set_rating('zzz')
r, n_sql, _, _ = counted(lambda: b.get('/clubs/list?sort=recommended'))
check(r.status_code == 200 and n_sql == 3, f'recommended zzz 3 SQL (veio {n_sql})')
check(names(r.get_json()) == ['Clube Perto Oito', 'Clube Secreto 324', 'Clube Exato Nove',
                              'Clube Longe Mil', 'Clube Fechado Nove'],
      "recommended rating 'zzz': CAST 0 ordena por min_rating crescente")

# rating NULL: COALESCE -> 400 (mesma ordem relativa medida na 323)
set_rating(None)
r = b.get('/clubs/list?sort=recommended')
check(names(r.get_json()) == ['Clube Perto Oito', 'Clube Secreto 324', 'Clube Exato Nove',
                              'Clube Longe Mil', 'Clube Fechado Nove'],
      'recommended rating NULL: fallback 400')

# rating gigante: teto do _safe_int refeito no SQL -> 400, nao o gigante cru
set_rating('9999999999999999999999')
r = b.get('/clubs/list?sort=recommended')
check(names(r.get_json()) == ['Clube Perto Oito', 'Clube Secreto 324', 'Clube Exato Nove',
                              'Clube Longe Mil', 'Clube Fechado Nove'],
      'recommended rating gigante: volta ao 400 (sem a ordem invertida do valor cru)')
set_rating('725')
r = b.get('/clubs/list?sort=recommended')
check(names(r.get_json()) == ['Clube Perto Oito', 'Clube Secreto 324', 'Clube Exato Nove',
                              'Clube Longe Mil', 'Clube Fechado Nove'],
      "recommended rating texto '725': CAST 725")
set_rating(900)

# ranking e busca seguem como na 323
r = b.get('/clubs/list?sort=ranking')
check(r.status_code == 200 and len(r.get_json()['clubs']) == 5, 'ranking lista os 5 clubes')
r = b.get('/clubs/list?q=secreto')
data = r.get_json()
check(r.status_code == 200 and [x['id'] for x in data['clubs']] == [priv_id],
      'busca q acha o privado pelo nome')
priv_b = data['clubs'][0]
check(priv_b['is_member'] is False and priv_b['description'] == '' and priv_b['leader'] == '',
      'nao-membro: privado oculto (cartao de visita da Beta 134)')
r = c.get('/clubs/list?q=secreto')
check(r.get_json()['clubs'][0]['is_member'] is True and r.get_json()['clubs'][0]['description'] == 'desc secreta',
      'lider: privado completo')

# gemea BLOB do username em club_members: CAST AS TEXT mantem a membership (323)
with get_db() as conn:
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, CAST('club324b' AS BLOB), 'member')",
                 (priv_id,))
r = b.get('/clubs/list?q=secreto')
check(r.get_json()['clubs'][0]['is_member'] is True, 'gemea BLOB de username: is_member True (CAST)')
with get_db() as conn:
    conn.execute("DELETE FROM club_members WHERE typeof(username) = 'blob'")

# anonimo: 401 como antes (guarda global de auth)
r = app.test_client().get('/clubs/list')
check(r.status_code == 401, f'anonimo 401 ({r.status_code})')

# fonte: subquery fundida presente, SELECT separado de rating removido do clubs_list
src = read('blueprints', 'social.py')
check('FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1' in src,
      'fonte: subquery escalar de rating presente')
check('AS rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",\n                (username,)).fetchone()' not in src,
      'fonte: SELECT separado de rating removido')

# traducao PostgreSQL da forma fundida completa (EXISTS + LIKEs + 3 subqueries)
fused = ("SELECT EXISTS(SELECT 1 FROM club_members cm WHERE CAST(cm.username AS TEXT) = CAST(? AS TEXT) "
         "AND cm.club_id = clubs.id) AS is_mine, id FROM clubs "
         "WHERE LOWER(name) LIKE ? ESCAPE '\\' OR LOWER(COALESCE(tag, '')) LIKE ? ESCAPE '\\' "
         "ORDER BY CASE WHEN (SELECT CASE WHEN COALESCE(CAST(rating AS INTEGER), 400) > 1000000000000000 "
         "OR COALESCE(CAST(rating AS INTEGER), 400) < -1000000000000000 THEN 400 "
         "ELSE COALESCE(CAST(rating AS INTEGER), 400) END FROM users "
         "WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1) IS NULL THEN 0 "
         "ELSE COALESCE(CAST(recruiting_open AS INTEGER), 0) END DESC, "
         "CASE WHEN (SELECT rating FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1) IS NULL THEN 0 "
         "ELSE ABS(COALESCE(CAST(min_rating AS INTEGER), 0) - (SELECT rating FROM users "
         "WHERE CAST(username AS TEXT) = CAST(? AS TEXT) LIMIT 1)) END ASC, id ASC LIMIT 50")
tr = translate_sql(fused)
check('?' not in tr.sql and tr.sql.count('%s') == 6, 'PG: 6 placeholders ? -> %s, sem residuo')
check('CASE WHEN' in tr.sql.upper() and 'LIMIT 1' in tr.sql.upper() and 'CAST(rating AS INTEGER)' in tr.sql,
      'PG: CASE/subquery/CAST sobrevivem')

print()
if errors:
    print(f'test_beta324 FALHOU: {len(errors)} checks')
    sys.exit(1)
print('test_beta324 PASS')
