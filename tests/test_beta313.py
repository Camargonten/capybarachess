"""Beta 313: latencia do POST /game/<id>/chat — teto de mensagens
conferido dentro do proprio INSERT.

Antes (Beta 312): o envio fazia um COUNT(*) separado para conferir
o teto de 300 mensagens e so depois o INSERT — 2 round-trips no
caminho de sucesso de cada mensagem do chat da partida. Agora o
INSERT guarda o teto na mesma instrucao (INSERT ... SELECT ... WHERE
(SELECT COUNT(*) ...) < teto, mesmo predicado CAST): grava se cabe,
nao grava se estourou, e o rowcount distingue os dois casos. Trava
de escopo da partida, erros e payloads seguem identicos. Medido
local (sonda 312 vs 313): envio ok 6 -> 5 SQL no trace (1 statement
a menos por mensagem); no teto, a recusa segue com o mesmo erro e
nenhuma linha nova.
DATABASE_PATH=/tmp/b313.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta313.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b313.db')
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
PW = 'Capy!313xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-312)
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


def insere_partida(gid, white, black, creator, status, gtype):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO games (id, white_user, black_user, creator_user, "
            "status, game_type, fen, history, time_initial, time_increment, "
            "white_time, black_time, last_move_time, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 600, 0, 600, 600, "
            "datetime('now'), datetime('now'))",
            (gid, white, black, creator, status, gtype,
             'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'))


def total_chat(gid):
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) AS n FROM game_chat WHERE CAST(game_id AS TEXT) = ?",
            (gid,)).fetchone()['n']


a = client('qa313a')
b = client('qb313b')
c = client('qc313c')

insere_partida('b313ativa', 'qa313a', 'qb313b', 'qa313a', 'active', 'pvp')
insere_partida('b313bot', 'qa313a', 'Stockfish', 'qa313a', 'active', 'bot')
insere_partida('b313espera', None, None, 'qa313a', 'waiting', 'pvp')
insere_partida('b313abort', 'qa313a', 'qb313b', 'qa313a', 'aborted', 'pvp')
insere_partida('b313fim', 'qa313a', 'qb313b', 'qa313a', 'checkmate', 'pvp')
# variante corrompida: tipo/status em BLOB (Beta 102/120) segue aceito
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, game_type, fen, history, time_initial, time_increment, "
        "white_time, black_time, last_move_time, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 600, 0, 600, 600, "
        "datetime('now'), datetime('now'))",
        ('b313blob', 'qa313a', 'qb313b', 'qa313a', sqlite3.Binary(b'active'),
         sqlite3.Binary(b'pvp'),
         'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'))

# envio ok: 1 statement so no chat (INSERT com guarda), payload igual
(body, sql_n, queries, _conn) = counted(
    lambda: a.post('/game/b313ativa/chat', json={'message': 'ola sonda'}))
check(body.status_code == 200 and (body.get_json(silent=True) or {}).get('success') is True,
      'envio ok 200 success')
chat_q = [q for q in queries if 'game_chat' in q]
check(len(chat_q) == 1,
      f'chat em 1 statement no envio ok (veio {len(chat_q)})')
check('INSERT INTO game_chat' in chat_q[0] and 'SELECT COUNT(*) FROM game_chat' in chat_q[0],
      'o statement unico e o INSERT com o teto na subconsulta')
check(sql_n == 5, f'envio ok 5 SQL no trace (veio {sql_n})')
check(total_chat('b313ativa') == 1, 'mensagem gravada 1x apos envio ok')

# oponente tambem envia (mesma partida)
rb = b.post('/game/b313ativa/chat', json={'message': 'resposta'})
check(rb.status_code == 200 and total_chat('b313ativa') == 2,
      'oponente envia na mesma partida')

# de fora (nao participante): 403 generico de sempre, sem gravar
rc = c.post('/game/b313ativa/chat', json={'message': 'invasor'})
check(rc.status_code == 403
      and (rc.get_json(silent=True) or {}).get('error') == 'Só os jogadores da partida podem usar o chat.'
      and total_chat('b313ativa') == 2,
      'terceiro 403 sem gravar')

# partida contra bot: chat nao existe (400 de sempre)
rbot = a.post('/game/b313bot/chat', json={'message': 'oi bot'})
check(rbot.status_code == 400
      and (rbot.get_json(silent=True) or {}).get('error') == 'O chat existe só em partidas entre jogadores.',
      'partida bot 400 sem chat')

# criador em 'waiting': participante, mas envio recusado (400 de sempre)
rw = a.post('/game/b313espera/chat', json={'message': 'alguem ai?'})
check(rw.status_code == 400
      and (rw.get_json(silent=True) or {}).get('error') == 'O chat só aceita mensagens durante a partida.'
      and total_chat('b313espera') == 0,
      'waiting recusado sem gravar')

# abortada: historico somente-leitura (400 de sempre)
ra = a.post('/game/b313abort/chat', json={'message': 'gg'})
check(ra.status_code == 400
      and (ra.get_json(silent=True) or {}).get('error') == 'O chat só aceita mensagens durante a partida.'
      and total_chat('b313abort') == 0,
      'abortada recusada sem gravar')

# encerrada de verdade: gg pos-jogo segue liberado
rf = a.post('/game/b313fim/chat', json={'message': 'gg'})
check(rf.status_code == 200 and total_chat('b313fim') == 1,
      'encerrada aceita gg pos-jogo')

# partida em BLOB: participante casa via _as_text e envia normal
rblob = a.post('/game/b313blob/chat', json={'message': 'blob ok'})
check(rblob.status_code == 200 and total_chat('b313blob') == 1,
      'partida BLOB envia normal')

# partida inexistente: 404 de sempre
r404 = a.post('/game/b313naoexiste/chat', json={'message': 'oi'})
check(r404.status_code == 404, 'partida inexistente 404')

# anonimo: 401 de sempre
anon = app.test_client()
r401 = anon.post('/game/b313ativa/chat', json={'message': 'oi'})
check(r401.status_code == 401, 'anonimo 401 no envio')

# mensagem invalida: nao-texto, vazia apos limpeza e longa demais (200)
rinv = a.post('/game/b313ativa/chat', json={'message': 123})
check(rinv.status_code == 400, 'mensagem nao-texto 400')
rvaz = a.post('/game/b313ativa/chat', json={'message': '   '})
check(rvaz.status_code == 400, 'mensagem vazia 400')
rlon = a.post('/game/b313ativa/chat', json={'message': 'x' * 201})
check(rlon.status_code == 400, 'mensagem longa demais 400')
check(total_chat('b313ativa') == 2, 'invalidas nao gravaram nada')

# fronteira do teto: 299 -> a 300a entra; a 301a e recusada sem gravar
with get_db() as conn:
    conn.execute("DELETE FROM game_chat WHERE CAST(game_id AS TEXT) = 'b313ativa'")
    for i in range(299):
        conn.execute("INSERT INTO game_chat (game_id, sender, message) VALUES (?, ?, ?)",
                     ('b313ativa', 'qa313a', f'm{i}'))
r300 = a.post('/game/b313ativa/chat', json={'message': 'a 300a'})
check(r300.status_code == 200 and total_chat('b313ativa') == 300,
      'a 300a mensagem entra (fronteira do teto)')
(body301, _n301, _q301, _c301) = counted(
    lambda: a.post('/game/b313ativa/chat', json={'message': 'a 301a'}))
err301 = (body301.get_json(silent=True) or {}).get('error')
check(body301.status_code == 400
      and err301 == 'O chat desta partida atingiu o limite de mensagens.'
      and total_chat('b313ativa') == 300,
      'a 301a recusada com o erro de teto, sem gravar')

# guarda por fonte: COUNT solto fora, INSERT guardado presente
_game_src = open(os.path.join(ROOT, 'blueprints', 'game.py'),
                 encoding='utf-8').read()
check('SELECT COUNT(*) AS n FROM game_chat' not in _game_src,
      'COUNT solto do teto removido do game.py')
check('SELECT ?, ?, ? WHERE (SELECT COUNT(*) FROM game_chat' in _game_src,
      'INSERT guardado pelo teto presente no game.py')

print()
if errors:
    print(f'{len(errors)} FALHA(s):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('test_beta313 PASS')
