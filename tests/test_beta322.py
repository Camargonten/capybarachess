"""Beta 322: latencia no ranking Bermuda — rating+identidade fundidos.

Antes (Beta 321): GET /classic/ranking lia o rating do perfil
(classic_profiles) e a identidade propria (users) em 2 SELECTs
separados, em 2 conexoes get_db() distintas, a cada poll de 15 s do
cliente. Agora 1 UNION ALL rotulado ('rating'/'me') com LIMIT 1 por
ramo (mesmos predicados CAST de antes; o ramo devolve no maximo a
linha que o fetchone antigo pegava) e as leituras de bots/jogadores
na MESMA conexao (snapshot unico da requisicao). O rating volta como
TEXTO p/ o _safe_int aplicar a mesma regra ao valor cru (texto podre
e real caem no padrao igual). Medido local (sonda 321 vs 322):
quente 10 -> 9 SQL e 5 -> 4 conexoes no trace; frio 41 -> 40 SQL;
payloads identicos campo a campo (blitz, rapid/en, modo invalido,
rating corrompido 'abc' -> 400, rating texto '725' -> 725).
DATABASE_PATH=/tmp/b322.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta322.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b322.db')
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
PW = 'Capy!322xyz'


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


# contagem de SQL/conexoes (mesmo metodo das Betas 297-321)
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


check("'0.9.0-beta.332'" in read('core', 'config.py'), 'APP_VERSION beta.322')

a = client('rank322a')
with get_db() as conn:
    conn.execute("UPDATE users SET display_name='Rank A', active_banner='banner_a', active_frame='frame_a' "
                 "WHERE CAST(username AS TEXT) = 'rank322a'")

# aquece (ensure/simulate semeiam na 1a chamada) e mede a quente
r = a.get('/classic/ranking?mode=blitz&language=pt')
check(r.status_code == 200, f'aquecimento 200 ({r.status_code})')
r, n_sql, queries, n_conn = counted(lambda: a.get('/classic/ranking?mode=blitz&language=pt'))
data = r.get_json()
check(r.status_code == 200 and n_sql == 9 and n_conn == 4,
      f'quente 9 SQL / 4 conexoes (veio {n_sql}/{n_conn})')
fused = [q for q in queries if "'rating' AS kind" in q]
check(len(fused) == 1, 'UNION rating/me 1x na quente')
check(not any(q.strip().upper().startswith('SELECT RATING FROM CLASSIC_PROFILES') for q in queries),
      'sem SELECT de rating separado')
check(not any(q.strip().upper().startswith('SELECT DISPLAY_NAME, ACTIVE_BANNER, ACTIVE_FRAME FROM USERS') for q in queries),
      'sem SELECT de identidade separado')
check(data['player']['username'] == 'rank322a'
      and data['player']['display_name'] == 'Rank A'
      and data['player']['name'] == 'Rank A'
      and data['player']['active_banner'] == 'banner_a'
      and data['player']['active_frame'] == 'frame_a',
      'player com nome/capa/moldura atuais')
check(data['player']['rating'] == 400 and data['player']['rank'] >= 1, 'rating inicial 400 e rank calculado')
check(len(data['bots']) == 711, f"711 bots ({len(data['bots'])})")
check(any(p['username'] == 'rank322a' for p in data['players']), 'jogador aparece na lista de jogadores')

# rating corrompido em texto: _safe_int devolve o padrao, como no valor cru
with get_db() as conn:
    conn.execute("UPDATE classic_profiles SET rating='abc' WHERE CAST(username AS TEXT)='rank322a' AND CAST(mode AS TEXT)='blitz'")
r = a.get('/classic/ranking?mode=blitz&language=pt')
check(r.get_json()['player']['rating'] == 400, "rating 'abc' -> padrao 400")
# rating em texto numerico vale o numero
with get_db() as conn:
    conn.execute("UPDATE classic_profiles SET rating='725' WHERE CAST(username AS TEXT)='rank322a' AND CAST(mode AS TEXT)='blitz'")
r = a.get('/classic/ranking?mode=blitz&language=pt')
check(r.get_json()['player']['rating'] == 725, "rating texto '725' -> 725")
with get_db() as conn:
    conn.execute("UPDATE classic_profiles SET rating=725 WHERE CAST(username AS TEXT)='rank322a' AND CAST(mode AS TEXT)='blitz'")

# gemea BLOB do perfil: LIMIT 1 do ramo mantem 200 (sem erro de linha multipla)
with get_db() as conn:
    conn.execute("INSERT INTO classic_profiles (username, mode, rating) VALUES (CAST('rank322a' AS BLOB), 'blitz', 999)")
r = a.get('/classic/ranking?mode=blitz&language=pt')
check(r.status_code == 200 and r.get_json()['player']['rating'] in (725, 999),
      f"gemea BLOB: 200 e rating de uma das linhas ({r.get_json()['player']['rating'] if r.status_code==200 else r.status_code})")
with get_db() as conn:
    conn.execute("DELETE FROM classic_profiles WHERE typeof(username) = 'blob'")

# anonimo e modo invalido (comportamento de antes)
r = app.test_client().get('/classic/ranking?mode=blitz')
check(r.status_code == 401, 'anonimo 401 (guarda global de auth, como na 321)')
r = a.get('/classic/ranking?mode=inexistente&language=pt')
check(r.status_code == 200 and r.get_json()['mode'] == 'blitz', 'modo invalido cai p/ blitz')

# SQL fundido executado direto: ramos ausentes devolvem so o outro ramo
user_src = read('blueprints', 'user.py')
m = re.search(r"_rank_rows = conn\.execute\(\"\"\"(.*?)\"\"\"", user_src, re.S)
check(m is not None, 'fonte: SQL fundido localizavel')
fused_sql = m.group(1) if m else ''
check(user_src.count('SELECT display_name, active_banner, active_frame FROM users') == 1,
      'fonte: SELECT de identidade so dentro do ramo fundido')
with get_db() as conn:
    rows = conn.execute(fused_sql, ('ninguem322', 'blitz', 'ninguem322')).fetchall()
    check(rows == [], 'UNION direto: usuario/modo inexistentes -> 0 linhas (padroes do chamador)')
    rows = conn.execute(fused_sql, ('rank322a', 'modo-que-nao-existe', 'rank322a')).fetchall()
    kinds = [r['kind'] for r in rows]
    check(kinds == ['me'], f'UNION direto: sem perfil do modo so o ramo me ({kinds})')

# traducao PostgreSQL da forma fundida
tr = translate_sql(fused_sql)
check('?' not in tr.sql and tr.sql.count('%s') == 3, 'PG: 3 placeholders ? -> %s, sem residuo')
check('UNION ALL' in tr.sql and 'CAST(rating AS TEXT)' in tr.sql and 'LIMIT 1' in tr.sql,
      'PG: UNION ALL, CAST e LIMIT 1 sobrevivem a traducao')

print()
if errors:
    print(f'test_beta322 FALHOU: {len(errors)} checks')
    sys.exit(1)
print('test_beta322 PASS')
