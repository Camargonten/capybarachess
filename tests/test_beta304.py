"""Beta 304: latencia da caixa de avisos — 7 listas fundidas em UNION ALL.

Antes (Beta 303): GET /notifications fazia 7 SELECTs por chamada
(amiguinhos pendentes, revanches pendentes, updates de revanche,
jogo aceito de clube, desafio aberto de clube, desafios diretos
e presentes) + 1 do middleware de auth = 8 SQL na chamada quente
(medido na sonda local; o cliente consulta a cada ~60 s). Agora e
1 UNION ALL com rotulo por ramo ('kind') + auth = 2 SQL, com os
mesmos filtros CAST, tetos e ordens de antes — cada ramo e uma
subquery SELECT * FROM (SELECT ... LIMIT n) porque LIMIT por ramo
so vale assim no SQLite e no PostgreSQL, e o ROW_NUMBER() do ramo
guarda a ordem original da lista. A varredura de expirados da
rota (throttle de 60 s) segue intacta.
"""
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
PW = 'Capy!304xyz'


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


# contagem de SQL (mesmo metodo das Betas 297-303)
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


me = client('me304')
client('snd304')
client('oth304')
client('old304')
client('blob304')
vazio = client('vazio304')
client('noname304')

# --- semente das 7 listas (+ expirados que ficam fora) ---
with get_db() as conn:
    for _t, _c in (('friend_requests', "CAST(sender AS TEXT) IN ('me304','snd304','oth304','old304','blob304','noname304') OR CAST(recipient AS TEXT) IN ('me304','snd304','oth304','old304','blob304','noname304')"),
                   ('rematch_requests', "CAST(requester AS TEXT) IN ('me304','snd304','noname304') OR CAST(opponent AS TEXT) IN ('me304','snd304','noname304')"),
                   ('direct_challenges', "CAST(sender AS TEXT) IN ('me304','snd304','oth304') OR CAST(recipient AS TEXT) IN ('me304','snd304','oth304')"),
                   ('gift_requests', "CAST(sender AS TEXT) IN ('me304','snd304','oth304') OR CAST(recipient AS TEXT) IN ('me304','snd304','oth304')"),
                   ('club_members', "CAST(username AS TEXT) IN ('me304','snd304')"),
                   ('games', "CAST(id AS TEXT) = 'b304cg1'")):
        conn.execute(f"DELETE FROM {_t} WHERE {_c}")
    conn.execute("DELETE FROM club_challenges WHERE CAST(creator AS TEXT) IN ('me304','snd304')")
    conn.execute("DELETE FROM clubs WHERE CAST(name AS TEXT) = 'Clube Teste 304'")
    conn.execute("UPDATE users SET display_name = 'Sender 304' WHERE username = 'snd304'")
    conn.execute("UPDATE users SET display_name = 'Other 304' WHERE username = 'oth304'")
    conn.execute("UPDATE users SET display_name = '' WHERE username = 'noname304'")
    # amizades: 3 validas (ordem created_at DESC; a de BLOB entra pelo
    # CAST), 1 expirada (40 d > TTL de 30 d) fora
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) "
                 "VALUES ('snd304','me304','pending', datetime('now','-1 hour'))")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) "
                 "VALUES ('oth304','me304','pending', datetime('now','-2 hours'))")
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) "
                 "VALUES ('blob304','me304', ?, datetime('now','-30 minutes'))",
                 (dbmod.sqlite3.Binary(b'pending'),))
    conn.execute("INSERT INTO friend_requests (sender, recipient, status, created_at) "
                 "VALUES ('old304','me304','pending', datetime('now','-40 days'))")
    # revanches: 1 pendente p/ mim + meus 2 updates (ordem responded DESC)
    conn.execute("INSERT INTO rematch_requests (game_id, requester, opponent, status, created_at) "
                 "VALUES ('b304g1','snd304','me304','pending', datetime('now','-30 minutes'))")
    # revanche de quem nao tem display_name: o fallback e o username
    # (regressao da Beta 304: lia a coluna requester, que nao existe
    # nas linhas fundidas, e derrubava a caixa inteira com 500)
    conn.execute("INSERT INTO rematch_requests (game_id, requester, opponent, status, created_at) "
                 "VALUES ('b304g4','noname304','me304','pending', datetime('now','-10 minutes'))")
    conn.execute("INSERT INTO rematch_requests (game_id, requester, opponent, status, new_game_id, created_at, responded_at) "
                 "VALUES ('b304g2','me304','snd304','accepted','b304g2new', datetime('now','-3 hours'), datetime('now','-2 hours'))")
    conn.execute("INSERT INTO rematch_requests (game_id, requester, opponent, status, created_at, responded_at) "
                 "VALUES ('b304g3','me304','snd304','declined', datetime('now','-5 hours'), datetime('now','-4 hours'))")
    # clube: jogo aceito meu + desafio aberto do sender (sou membro)
    _cur = conn.execute("INSERT INTO clubs (name, leader) VALUES ('Clube Teste 304','me304')")
    _club = _cur.lastrowid
    conn.execute("INSERT INTO club_members (club_id, username) VALUES (?, 'me304')", (_club,))
    conn.execute("INSERT INTO club_members (club_id, username) VALUES (?, 'snd304')", (_club,))
    conn.execute("INSERT INTO games (id, creator_user, status) VALUES ('b304cg1','me304','active')")
    conn.execute("INSERT INTO club_challenges (club_id, creator, time_control, mode, status, game_id) "
                 "VALUES (?, 'me304','180,2','blitz','accepted','b304cg1')", (_club,))
    conn.execute("INSERT INTO club_challenges (club_id, creator, time_control, mode, status, created_at) "
                 "VALUES (?, 'snd304','300,3','rapid','open', datetime('now','-10 minutes'))", (_club,))
    # diretos: 2 validos (ordem id DESC), 1 expirado (40 min > TTL 30) fora
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
                 "VALUES ('snd304','me304','180,2','pending', datetime('now','-1 minute'))")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
                 "VALUES ('oth304','me304','600,0','pending', datetime('now','-2 minutes'))")
    conn.execute("INSERT INTO direct_challenges (sender, recipient, time_control, status, created_at) "
                 "VALUES ('snd304','me304','60,0','pending', datetime('now','-40 minutes'))")
    # presentes: 1 valido, 1 vencido (a varredura expira na 1a chamada)
    conn.execute("INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee, status, created_at) "
                 "VALUES ('snd304','me304','frame_gold','oi',100,10,'pending', datetime('now','-1 hour'))")
    conn.execute("INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee, status, created_at) "
                 "VALUES ('oth304','me304','frame_old','velho',50,5,'pending', datetime('now','-8 days'))")


def inbox():
    r = me.get('/notifications')
    assert r.status_code == 200, (r.status_code, r.data[:200])
    return r.get_json() or {}


# 1a chamada: varredura de expirados roda junto; 2a: quente (medida)
inbox()
j, sql_n, queries = counted(inbox)
check(sql_n == 2, f'/notifications quente = 2 SQL (era 8) ({sql_n})')
union_q = [q for q in queries if 'UNION ALL' in q]
# Ciclo 4: presente da Administracao virou o 8o ramo (admin_gift)
# do mesmo UNION — 7 UNION ALL, segue 2 SQL quentes no total.
check(len(union_q) == 1 and union_q[0].count('UNION ALL') == 7
      and "'admin_gift' AS kind" in union_q[0],
      f'8 listas em 1 UNION ALL de 8 ramos ({len(union_q)})')
check([n['sender'] for n in j.get('notifications', [])] == ['blob304', 'snd304', 'oth304'],
      f"amizades: ordem created DESC, BLOB dentro, expirada fora ({[n['sender'] for n in j.get('notifications', [])]})")
check([r['requester'] for r in j.get('rematches', [])] == ['noname304', 'snd304']
      and j['rematches'][0]['display_name'] == 'noname304',
      f"revanches pendentes (ordem id DESC; sem display_name cai p/ username) ({j.get('rematches')})")
check([(u['status'], u['game_id']) for u in j.get('rematch_updates', [])] == [('accepted', 'b304g2new'), ('declined', '')],
      f"updates de revanche: ordem responded DESC ({j.get('rematch_updates')})")
check(j.get('club_games') == [{'game_id': 'b304cg1', 'club_id': _club}],
      f"jogo de clube aceito ({j.get('club_games')})")
_cc = j.get('club_challenges', [])
check(len(_cc) == 1 and _cc[0]['creator'] == 'snd304' and _cc[0]['club_name'] == 'Clube Teste 304'
      and _cc[0]['creator_display_name'] == 'Sender 304' and _cc[0]['time_control'] == '300,3',
      f"desafio aberto de clube ({_cc})")
check([d['sender'] for d in j.get('direct_challenges', [])] == ['oth304', 'snd304'],
      f"diretos: ordem id DESC, expirado fora ({[d['sender'] for d in j.get('direct_challenges', [])]})")
check(len(j.get('gifts', [])) == 1 and j['gifts'][0]['sender'] == 'snd304'
      and j['gifts'][0]['item_price'] == 100 and j['gifts'][0]['fee'] == 10,
      f"presente valido; vencido varrido fora ({j.get('gifts')})")

# --- usuario sem nada: listas vazias, mesmo SQL quente ---
def empty_inbox():
    r = vazio.get('/notifications')
    assert r.status_code == 200, (r.status_code, r.data[:200])
    return r.get_json() or {}


j0, sql0, _q0 = counted(empty_inbox)
check(all(j0.get(k) == [] for k in
          ('notifications', 'rematches', 'rematch_updates', 'club_games',
           'club_challenges', 'direct_challenges', 'gifts', 'admin_gifts')),
      f"sem dados = 8 listas vazias ({ {k: j0.get(k) for k in ('notifications', 'gifts')} })")
check(sql0 == 2, f'sem dados tambem 2 SQL ({sql0})')

# --- sem sessao: 401 como antes ---
anon = app.test_client()
check(anon.get('/notifications').status_code == 401, 'sem sessao = 401')

print('ERROS:', len(errors))
sys.exit(1 if errors else 0)
