"""Beta 307: latencia dos leitores de 1 linha — /auth/me e adversario no /state.

Antes (Beta 306): as listas sociais ja liam so o avatar_hash gravado
na quente (Betas 305/306), mas os dois leitores restantes liam a
coluna avatar (blob base64 de ate ~1 MB) em TODA chamada:
build_auth_payload (/auth/me, chamado toda hora) e a consulta dos
dois lados no GET /game/<id>/state (o poll da partida, a chamada
mais quente do jogo) — mesmo quando o cliente mandava o hash certo
e o payload omitia a foto (Betas 138/156), o servidor lia o blob
(round-trip Render<->Neon em producao) e refazia o sha256 dele em
Python a cada poll. Agora os dois leem so o avatar_hash gravado na
consulta principal e a foto so volta numa fase 2 pelo id, de quem
mudou (ou sem hash gravado) — o mesmo desenho das Betas 305/306,
com reparo unico guardado pelo hash lido na fase 1 no /auth/me.
No /state NAO ha reparo de proposito: o poll segue somente-
leitura (UPDATE ali seguraria lock de escrita durante o poll;
provado pelo test_beta54). O hash do adversario e reparado pelo
/auth/me dele (login/abertura) e pelas listas. Diferenca dos
dois: aqui o ?avatar_hash= e cru (um unico valor, sem a validacao
hex do mapa das listas), entao a omissao rapida exige hash gravado
hex16 igual ao do cliente; lixo gravado ('lixo') nunca omite.
Payloads frios/quentes identicos aos da Beta 306 (sonda local
306 vs 307: /auth/me quente 8 SQL/688 B nos dois, /state quente
6 SQL/1.199 B nos dois; leitura de blob na quente 1 -> 0 nos dois).
Escritores simulados aqui gravam avatar+avatar_hash juntos, como
os escritores reais desde a Beta 305 (guarda por fonte no check 17).
DATABASE_PATH=/tmp/b307.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta307.py
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b307.db')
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
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!307xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-306)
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


_BLOB_RE = re.compile(r'\bavatar\b')  # coluna avatar (blob), nao avatar_hash


def no_blob(queries):
    return not any(_BLOB_RE.search(q) for q in queries)


def stored_hash(username):
    with get_db() as conn:
        row = conn.execute(
            "SELECT avatar_hash FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
    return row['avatar_hash'] if row else None


me = client('me307')
opp = client('opp307')
none_c = client('none307')
blob_c = client('blob307')
anon = app.test_client()

AV_ME = 'data:image/png;base64,' + 'M' * 200000
AV_ME2 = 'data:image/png;base64,' + 'N' * 150000
AV_OPP = 'data:image/png;base64,' + 'O' * 200000
with get_db() as conn:
    # avatar_hash='' simula linha legada pre-Beta 305 (sem reparo ainda);
    # google_sub direto = vinculo Google p/ criar/entrar em PvP (padrao
    # dos testes de partida).
    conn.execute("UPDATE users SET avatar=?, avatar_hash='', google_sub='g307me' WHERE username='me307'", (AV_ME,))
    conn.execute("UPDATE users SET avatar=?, avatar_hash='', google_sub='g307opp' WHERE username='opp307'", (AV_OPP,))
    conn.execute("UPDATE users SET avatar=? WHERE username='blob307'", (AV_ME2[:1000].encode('utf-8'),))

H_ME, H_ME2, H_OPP = digest(AV_ME), digest(AV_ME2), digest(AV_OPP)

# 1) /auth/me frio (sem parametro, como o login): integral + reparo.
r = me.get('/auth/me')
body = r.get_json()
check(r.status_code == 200 and body.get('avatar') == AV_ME
      and body.get('avatar_hash') == H_ME
      and body.get('avatar_unchanged') is False, '/auth/me frio: foto integral com hash')
check(stored_hash('me307') == H_ME, '/auth/me frio: reparo gravou o hash')

# 2) /auth/me quente: sem blob. Beta 312: 7 SQL (o COUNT de
#    conquistas virou subconsulta escalar na SELECT dos selos;
#    era 8 nas Betas 306-311).
r, n_sql, queries = counted(lambda: me.get(f'/auth/me?avatar_hash={H_ME}'))
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_unchanged') is True
      and body.get('avatar_hash') == H_ME, '/auth/me quente: inalterado omitido')
check(no_blob(queries), '/auth/me quente: nenhuma leitura de blob')
check(n_sql == 7, f'/auth/me quente: 7 SQL desde a Beta 312 (veio {n_sql})')

# 3) /auth/me sem parametro depois do reparo: integral de novo, +1 SQL
#    (fase 2 pelo id, sem reparo porque o hash ja bate).
r, n_sql, queries = counted(lambda: me.get('/auth/me'))
check(r.get_json().get('avatar') == AV_ME and n_sql == 8,
      f'/auth/me sem parametro: integral com fase 2 (SQL veio {n_sql}, esperado 8)')

# 4) hash gravado lixo + cliente manda 'lixo': nunca omite (guarda hex16).
with get_db() as conn:
    conn.execute("UPDATE users SET avatar_hash='lixo' WHERE username='me307'")
r = me.get('/auth/me?avatar_hash=lixo')
body = r.get_json()
check(body.get('avatar') == AV_ME and body.get('avatar_hash') == H_ME
      and body.get('avatar_unchanged') is False, '/auth/me hash lixo: integral, nao omite')
check(stored_hash('me307') == H_ME, '/auth/me hash lixo: reparado')

# 5) troca de foto pelo escritor real (avatar+hash juntos): cliente com
#    hash velho recebe a nova integral; com o novo, omite sem blob.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar=?, avatar_hash=? WHERE username='me307'", (AV_ME2, H_ME2))
r = me.get(f'/auth/me?avatar_hash={H_ME}')
body = r.get_json()
check(body.get('avatar') == AV_ME2 and body.get('avatar_hash') == H_ME2
      and body.get('avatar_unchanged') is False, '/auth/me foto trocada: nova integral p/ hash velho')
r, n_sql, queries = counted(lambda: me.get(f'/auth/me?avatar_hash={H_ME2}'))
check(r.get_json().get('avatar_unchanged') is True and no_blob(queries) and n_sql == 7,
      '/auth/me foto trocada quente: omitido sem blob (7 SQL desde a Beta 312)')

# 6) sem foto: frio repara p/ sentinela '0'; quente resolve sem blob.
r = none_c.get('/auth/me')
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False, '/auth/me sem foto: vazio como antes')
check(stored_hash('none307') == '0', "/auth/me sem foto: reparo vira sentinela '0'")
r, n_sql, queries = counted(lambda: none_c.get(f'/auth/me?avatar_hash={H_ME}'))
body = r.get_json()
check(body.get('avatar') == '' and body.get('avatar_hash') == ''
      and body.get('avatar_unchanged') is False and no_blob(queries),
      "/auth/me sentinela '0': vazio sem ler blob")

# 7) BLOB legado no /auth/me: texto saneado com hash certo; quente sem blob.
r = blob_c.get('/auth/me')
body = r.get_json()
check(r.status_code == 200 and body.get('avatar') == AV_ME2[:1000]
      and body.get('avatar_hash') == digest(AV_ME2[:1000]), '/auth/me blob legado: saneado com hash certo')
check(stored_hash('blob307') == digest(AV_ME2[:1000]), '/auth/me blob legado: hash reparado')
r, n_sql, queries = counted(lambda: blob_c.get(f'/auth/me?avatar_hash={digest(AV_ME2[:1000])}'))
check(r.get_json().get('avatar_unchanged') is True and no_blob(queries),
      '/auth/me blob legado quente: inalterado sem reler o blob')

# 8) login devolve integral (known vazio nao omite nunca).
limiter._requests.clear()
login_c = app.test_client()
r = login_c.post('/login', json={'username': 'me307', 'password': PW})
body = r.get_json() or {}
check(r.status_code == 200 and body.get('avatar') == AV_ME2
      and body.get('avatar_hash') == H_ME2
      and body.get('avatar_unchanged') is False, 'login: avatar integral + hash')

# 9) partida PvP me x opp: /state frio integral SEM escrever no poll;
#    reparo vem do /auth/me do adversario (como no fluxo real: login).
limiter._requests.clear()
r = me.post('/game/create', json={'mode': 'pvp', 'color': 'random',
                                  'time_control': '180,2', 'rated': False})
gid = (r.get_json() or {}).get('game_id') or ''
check(r.status_code == 200 and gid, f'/state setup: PvP criado ({r.status_code})')
r = opp.post(f'/game/{gid}/join', json={})
check(r.status_code == 200, f'/state setup: opp entrou ({r.status_code})')

r = me.get(f'/game/{gid}/state?username=me307')
body = r.get_json()
check(r.status_code == 200 and body.get('opponent_avatar') == AV_OPP
      and body.get('opponent_avatar_hash') == H_OPP
      and body.get('opponent_avatar_unchanged') is False, '/state frio: foto do adversario integral')
check(stored_hash('opp307') == '', '/state frio: poll nao escreve (hash segue vazio)')
opp.get('/auth/me')  # reparo e do /auth/me do dono (login/abertura), nao do poll
check(stored_hash('opp307') == H_OPP, '/auth/me do adversario: reparo gravou o hash')

# 10) /state quente: sem blob (nem do adversario, nem do outro lado),
#     mesmos 6 SQL da sonda na Beta 306.
r, n_sql, queries = counted(lambda: me.get(f'/game/{gid}/state?username=me307&avatar_hash={H_OPP}'))
body = r.get_json()
check(body.get('opponent_avatar') == '' and body.get('opponent_avatar_unchanged') is True
      and body.get('opponent_avatar_hash') == H_OPP, '/state quente: adversario inalterado omitido')
check(no_blob(queries), '/state quente: nenhuma leitura de blob')
check(n_sql == 3, f'/state quente: 3 SQL desde a Beta 327 (veio {n_sql})')

# 11) /state sem parametro: integral de novo, +1 SQL (fase 2 so dele).
r, n_sql, queries = counted(lambda: me.get(f'/game/{gid}/state?username=me307'))
check(r.get_json().get('opponent_avatar') == AV_OPP and n_sql == 4,
      f'/state sem parametro: integral com fase 2 (SQL veio {n_sql}, esperado 4)')

# 12) hash gravado lixo do adversario + cliente manda 'lixo': nao omite;
#     poll nao escreve — reparo pelo /auth/me do dono.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar_hash='lixo' WHERE username='opp307'")
r = me.get(f'/game/{gid}/state?username=me307&avatar_hash=lixo')
body = r.get_json()
check(body.get('opponent_avatar') == AV_OPP and body.get('opponent_avatar_hash') == H_OPP
      and body.get('opponent_avatar_unchanged') is False, '/state hash lixo: integral, nao omite')
check(stored_hash('opp307') == 'lixo', '/state hash lixo: poll nao escreve (segue lixo)')
opp.get('/auth/me')
check(stored_hash('opp307') == H_OPP, '/auth/me do adversario: hash lixo reparado')

# 13) espectador livre: ve o lado white; quente omite sem blob.
r = none_c.get(f'/game/{gid}/state?username=none307')
body = r.get_json()
white_user = body.get('white_user') or ''
white_hash = H_ME2 if white_user == 'me307' else H_OPP
check(r.status_code == 200 and body.get('opponent_avatar_hash') == white_hash,
      'espectador: hash do lado white no payload')
r, n_sql, queries = counted(
    lambda: none_c.get(f'/game/{gid}/state?username=none307&avatar_hash={white_hash}'))
body = r.get_json()
check(body.get('opponent_avatar_unchanged') is True and no_blob(queries),
      'espectador quente: inalterado sem ler blob')

# 14) contra bot: sem foto, sem hash (comportamento anterior intacto).
limiter._requests.clear()
r = me.post('/game/create', json={'mode': 'bot', 'bot_number': 1, 'bot_rating': 800,
                                  'time_control': '180,2', 'rated': False})
bot_gid = (r.get_json() or {}).get('game_id') or ''
r = me.get(f'/game/{bot_gid}/state?username=me307')
body = r.get_json()
check(r.status_code == 200 and body.get('opponent_avatar') == ''
      and body.get('opponent_avatar_hash') == ''
      and body.get('opponent_avatar_unchanged') is False, '/state contra bot: sem foto como antes')

# 15) adversario remove a foto (escritor real): /state frio vazio sem
#     escrever; /auth/me do dono repara p/ sentinela; quente sem blob.
with get_db() as conn:
    conn.execute("UPDATE users SET avatar='', avatar_hash='' WHERE username='opp307'")
r = me.get(f'/game/{gid}/state?username=me307&avatar_hash={H_OPP}')
body = r.get_json()
check(body.get('opponent_avatar') == '' and body.get('opponent_avatar_hash') == ''
      and body.get('opponent_avatar_unchanged') is False, '/state foto removida: vazio como antes')
check(stored_hash('opp307') == '', '/state foto removida: poll nao escreve (segue vazio)')
opp.get('/auth/me')
check(stored_hash('opp307') == '0', "/auth/me foto removida: reparo vira sentinela '0'")
r, n_sql, queries = counted(lambda: me.get(f'/game/{gid}/state?username=me307&avatar_hash={H_OPP}'))
check(r.get_json().get('opponent_avatar_hash') == '' and no_blob(queries),
      "/state sentinela '0': vazio sem ler blob")

# 16) corrida do reparo (conferencia 5x): UPDATE guardado pelo hash da
#     fase 1 casa 0 linhas se o escritor ja gravou avatar+hash novos;
#     no /state nao ha reparo (poll somente-leitura, test_beta54).
with get_db() as conn:
    _row = conn.execute(
        "SELECT id FROM users WHERE CAST(username AS TEXT) = 'me307'").fetchone()
    cur = conn.execute(
        "UPDATE users SET avatar_hash = ? WHERE id = ? "
        "AND COALESCE(CAST(avatar_hash AS TEXT), '') = ?",
        ('0000000000000000', _row['id'], 'hash-velho-que-nao-e-o-gravado'))
    check(cur.rowcount == 0 and stored_hash('me307') == H_ME2,
          'corrida: reparo com hash velho nao sobrescreve o novo')
    _auth_src = open(os.path.join(ROOT, 'blueprints', 'auth.py'), encoding='utf-8').read()
    check("AND COALESCE(CAST(avatar_hash AS TEXT), '') = ?" in _auth_src,
          'corrida: guarda do reparo presente em blueprints/auth.py')
    _game_src = open(os.path.join(ROOT, 'blueprints', 'game.py'), encoding='utf-8').read()
    check('SET avatar_hash' not in _game_src,
          'corrida/poll: /state nao escreve avatar_hash (somente-leitura)')

# 17) guarda por fonte: nenhum UPDATE de avatar sem avatar_hash junto
#     em blueprints/core (so assim a sentinela/hash gravado valem).
_bad = []
for _base in ('blueprints', 'core'):
    for _name in sorted(os.listdir(os.path.join(ROOT, _base))):
        if not _name.endswith('.py'):
            continue
        _text = open(os.path.join(ROOT, _base, _name), encoding='utf-8').read()
        for _m in re.finditer(r'UPDATE users SET [^"\']*?\bavatar\s*=', _text):
            _stmt = _text[_m.start():_text.find('"', _m.start())]
            if 'avatar_hash' not in _stmt.split('WHERE')[0]:
                _bad.append(f'{_base}/{_name}')
check(not _bad, f'escritores: todo UPDATE de avatar grava o hash junto (ruins: {_bad})')

# 18) guardas: anonimo nao recebe foto nem hash dos dois endpoints.
limiter._requests.clear()
r = anon.get(f'/auth/me?avatar_hash={H_ME2}')
check(r.status_code == 401 and AV_ME2.encode() not in r.get_data(),
      '/auth/me anonimo: 401 sem foto')
r = anon.get(f'/game/{gid}/state?username=me307&avatar_hash={H_OPP}')
check(r.status_code == 404 and AV_OPP.encode() not in r.get_data()
      and b'opponent_avatar_hash' not in r.get_data(), '/state anonimo: 404 sem foto nem hash')

print('ERROS:', len(errors))
for e in errors:
    print(' -', e)
sys.exit(1 if errors else 0)
