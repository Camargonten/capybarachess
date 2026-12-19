"""Beta 305: latencia do ranking online — hash da foto gravado no banco.

Antes (Beta 304): GET /ranking/online lia a coluna avatar (blob
base64 de ate ~900 KB) das 100 linhas em TODA chamada, mesmo na
chamada quente em que o cliente ja tinha a foto e o payload omitia
o blob — o custo morava na leitura do banco (round-trip
Render<->Neon em producao) e no sha256 em Python. Agora a coluna
avatar_hash guarda o mesmo digest do _avatar_fields: com opt-in, a
consulta principal le so o hash (16 chars) e as fotos de quem
mudou (ou sem hash gravado) vem numa segunda consulta so pelos ids
que faltam, com reparo unico do hash gravado ('0' = sem foto
confirmado). Sem opt-in, o blob volta inline como antes. Payloads
fria/quente/sem opt-in identicos aos da Beta 304 (sonda local).
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!305xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:  # rerun no mesmo banco local
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo das Betas 297-304)
_stats = {'sql': 0, 'queries': []}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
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
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:16] if text else ''


me = client('me305')
client('big305a')
client('big305b')
client('none305')
client('blob305')

AV_A = 'data:image/png;base64,' + 'A' * 200000
AV_B = 'data:image/png;base64,' + 'B' * 50000
with get_db() as conn:
    conn.execute("UPDATE users SET rating=2100, avatar=? WHERE username='big305a'", (AV_A,))
    conn.execute("UPDATE users SET rating=2000, avatar=? WHERE username='big305b'", (AV_B,))
    conn.execute("UPDATE users SET rating=1900 WHERE username='me305'")
    conn.execute("UPDATE users SET rating=1800 WHERE username='none305'")
    # blob305: avatar gravado como BLOB (legado corrompido) — nao pode virar 500.
    conn.execute("UPDATE users SET rating=1700, avatar=? WHERE username='blob305'",
                 (AV_B[:1000].encode('utf-8'),))

h_a, h_b = digest(AV_A), digest(AV_B)


def by_name(payload):
    return {e['username']: e for e in payload.get('ranking', [])}


# 1) fria (opt-in vazio): foto integral + hash; reparo grava hash/'0'.
r, n_sql, _ = counted(lambda: me.get('/ranking/online?mode=blitz&avatar_hashes='))
check(r.status_code == 200, 'ranking frio responde 200')
entries = by_name(r.get_json())
check(entries['big305a']['avatar'] == AV_A and entries['big305a']['avatar_hash'] == h_a
      and entries['big305a']['avatar_unchanged'] is False, 'fria: foto integral do big305a com hash')
check(entries['big305b']['avatar'] == AV_B, 'fria: foto integral do big305b')
check(entries['none305']['avatar'] == '' and entries['none305']['avatar_hash'] == '',
      'fria: sem foto segue vazia')
with get_db() as conn:
    stored = {row['username']: row['avatar_hash'] for row in conn.execute(
        "SELECT username, avatar_hash FROM users WHERE username IN ('big305a','big305b','me305','none305')")}
check(stored.get('big305a') == h_a and stored.get('big305b') == h_b,
      'reparo: hash gravado das fotos grandes')
check(stored.get('none305') == '0' and stored.get('me305') == '0',
      "reparo: sentinela '0' de sem foto")

# 2) quente (hashes certos): nao le blob nenhum (sem fase 2), payload omitido.
warm = f'big305a:{h_a},big305b:{h_b},blob305:{digest(AV_B[:1000])}'
r, n_sql, queries = counted(lambda: me.get(f'/ranking/online?mode=blitz&avatar_hashes={warm}'))
entries = by_name(r.get_json())
check(entries['big305a']['avatar'] == '' and entries['big305a']['avatar_unchanged'] is True
      and entries['big305a']['avatar_hash'] == h_a, 'quente: big305a inalterado sem blob no payload')
check(entries['big305b']['avatar_unchanged'] is True, 'quente: big305b inalterado')
check(not any('SELECT id, avatar FROM users' in q for q in queries),
      'quente: nenhuma leitura de blob (sem fase 2)')
# Ciclo 7: no UNION do poll fundido a coluna virou avatar_value
# (hash ou blob, conforme o opt-in); quente le so o hash.
check(any('u.avatar_hash AS avatar_value' in q for q in queries),
      'quente: consulta principal le so o hash gravado (avatar_value)')
check(n_sql == 2, f'quente: 2 SQL (veio {n_sql})')  # Beta 316: total fundido na SELECT do ranking (era 3: auth hook + linhas + COUNT separado)

# 3) sem opt-in: blob inline, sem campos de hash (como antes).
r = me.get('/ranking/online?mode=blitz')
entries = by_name(r.get_json())
check(entries['big305a']['avatar'] == AV_A and 'avatar_hash' not in entries['big305a'],
      'sem opt-in: foto inline sem avatar_hash')

# 4) hash gravado lixo: busca o blob, responde certo e repara.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar_hash='lixo' WHERE username='big305a'")
r = me.get(f'/ranking/online?mode=blitz&avatar_hashes={warm}')
entries = by_name(r.get_json())
check(entries['big305a']['avatar_unchanged'] is True and entries['big305a']['avatar_hash'] == h_a,
      'hash gravado lixo: foto reconhecida inalterada pelo blob')
with get_db() as conn:
    row = conn.execute("SELECT avatar_hash FROM users WHERE username='big305a'").fetchone()
check(row['avatar_hash'] == h_a, 'hash gravado lixo: reparado p/ o digest certo')

# 5) cliente com hash velho (foto trocada pela API): volta integral.
r = me.get('/ranking/online?mode=blitz&avatar_hashes=big305a:0000000000000000')
entries = by_name(r.get_json())
check(entries['big305a']['avatar'] == AV_A and entries['big305a']['avatar_unchanged'] is False,
      'hash velho do cliente: foto integral de novo')

# 6) foto removida no banco com hash velho gravado: payload vazio + sentinela.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar='', avatar_hash='abc123' WHERE username='big305b'")
r = me.get(f'/ranking/online?mode=blitz&avatar_hashes=big305b:{h_b}')
entries = by_name(r.get_json())
check(entries['big305b']['avatar'] == '' and entries['big305b']['avatar_hash'] == ''
      and entries['big305b']['avatar_unchanged'] is False, 'foto removida: payload vazio como antes')
with get_db() as conn:
    row = conn.execute("SELECT avatar_hash FROM users WHERE username='big305b'").fetchone()
check(row['avatar_hash'] == '0', 'foto removida: reparo vira sentinela')

# 7) BLOB legado: ranking nao quebra e o hash sai do texto saneado.
r = me.get('/ranking/online?mode=blitz&avatar_hashes=')
check(r.status_code == 200, 'blob legado: ranking responde 200')
entries = by_name(r.get_json())
check(entries['blob305']['avatar'] == AV_B[:1000]
      and entries['blob305']['avatar_hash'] == digest(AV_B[:1000]),
      'blob legado: texto saneado com hash certo')

# 8) troca de foto pela API grava avatar_hash junto; remover zera junto.
import base64 as _b64
import io as _io
from PIL import Image as _Image
_buf = _io.BytesIO()
_Image.new('RGB', (4, 4), (10, 20, 30)).save(_buf, 'PNG')
PNG_1X1 = 'data:image/png;base64,' + _b64.b64encode(_buf.getvalue()).decode('ascii')
r = me.post('/profile/avatar', json={'avatar': PNG_1X1})
check(r.status_code == 200, 'troca de foto pela API aceita')
with get_db() as conn:
    row = conn.execute("SELECT avatar, avatar_hash FROM users WHERE username='me305'").fetchone()
check(row['avatar'] and row['avatar_hash'] == digest(row['avatar']),
      'troca de foto: avatar_hash gravado junto')
r = me.post('/profile/avatar', json={'avatar': ''})
check(r.status_code == 200, 'remover foto pela API aceita')
with get_db() as conn:
    row = conn.execute("SELECT avatar, avatar_hash FROM users WHERE username='me305'").fetchone()
check(row['avatar'] == '' and row['avatar_hash'] == '', 'remover foto: hash zera junto')

# 9) guarda: todo UPDATE que grava avatar grava avatar_hash junto
# (escritor novo sem hash dessincronizaria o ranking quente).
import glob as _glob
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_offenders = []
for _p in _glob.glob(os.path.join(_root, 'blueprints', '*.py')) + \
        _glob.glob(os.path.join(_root, 'core', '*.py')):
    for _ln, _line in enumerate(open(_p, encoding='utf-8'), 1):
        if 'SET avatar' in _line and 'avatar_hash' not in _line:
            _offenders.append(f'{os.path.basename(_p)}:{_ln}')
check(not _offenders, f'guarda: nenhum escritor de avatar sem hash {_offenders}')

# 10) reset de conta zera o hash junto (conferencia por fonte).
src_user = open(os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'blueprints', 'user.py'), encoding='utf-8').read()
check("avatar = '', avatar_hash = ''" in src_user, 'reset: avatar_hash zera junto no UPDATE')

print('ERROS:', len(errors))
for e in errors:
    print(' -', e)
sys.exit(1 if errors else 0)
