"""Beta 128 (revisao continua 15 min): core defensivo + social/jogo.

- safe_int/safe_float com padrao corrompido, json_dict copia (500#397/#398).
- book_info(None), overall_accuracy com teto, wait_timeout saneado,
  check_timeout_fide lado invalido, PGCursor.fetchmany(0)
  (500#371/#373/#353/#345/#389).
- Chat has_more/next_after (500#148), cooldown de revanche recusada
  (500#151), guardas aborto/empate/takeback (500#156-159).
- Presente sem 500/sucesso falso (500#251), amigos sem duplicar/
  apagado (500#255), destinatario case-insensitive (500#259),
  settings campo desconhecido (500#324), earned_note de terceiros
  (500#334), utcnow fora (300#91), mineralSvg sem color (300#258),
  incremento numerico (500#437), lastSanOf (500#457), avatar teto/
  bitmap (500#482/#483), perfil guardas (500#466), copia fallback
  (500#490). Contratos ja existentes provados: /game/active anonimo
  401 (500#144), vencedor invalido unknown (500#242).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta128.db python3 tests/test_beta128_audit.py
"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(c, l):
    print(('ok   ' if c else 'FALHA'), l)
    if not c: errors.append(l)
def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()

tpl = read('templates', 'index.html', 'index.html')
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
check("'0.9.0-beta.335'" in read('core', 'config.py'), 'APP_VERSION beta.204')
check('shell-v335' in read('static', 'sw.js') and '?v=beta335' in tpl,
      'SW/assets beta128')
check('body.beta-focus #connection-toast' in tpl,
      'regra CSS do Gabriel preservada')
check('function mineralSvg(category) {' in tpl
      and 'mineralSvg(reviewed.category);' in tpl,
      'mineralSvg sem parametro color (300#258)')
check('Number(state.time_increment)' in tpl, 'incremento numerico (500#437)')
check('data.has_more' in tpl and 'setTimeout(pollGameChat, 0)' in tpl,
      'cliente pagina backlog do chat (500#148)')
check('25 * 1024 * 1024' in tpl and 'bitmap.close()' in tpl,
      'avatar teto local + bitmap fechado (500#482/#483)')
check("document.execCommand('copy')" in tpl
      and "if (!document.execCommand('copy'))" in tpl,
      'copia fallback confere retorno (500#490)')
for phrase in ('A revanche foi recusada há pouco. Aguarde alguns minutos.',
               'Foto muito grande. Escolha uma imagem menor.',
               'Amizade não encontrada.', 'Copie o link abaixo:'):
    check(phrase in tpl, f'frase beta128 nos idiomas: {phrase[:30]}')
social_py = read('blueprints', 'social.py')
check('SELECT friend, u.id' in social_py and 'SELECT DISTINCT CAST(CASE WHEN' in social_py,
      'amigos DISTINCT em subconsulta fundida c/ detalhes (Beta 314; PG sem erro de ORDER BY)')
check('.utcnow()' not in social_py.replace('datetime.utcnow() depreciado', ''),
      'sem utcnow depreciado em social (300#91)')

# 1. Unidades core.
from core.sanitize import safe_int, safe_float, json_dict
check(safe_int('x', 'lixo') == 0 and safe_int(True, None) == 0
      and safe_int('x', 7) == 7 and safe_int('42', 'lixo') == 42
      and safe_int(10**20, 5) == 5,
      'safe_int padrao corrompido nao levanta (500#397)')
check(safe_float('x', 'lixo') == 0.0 and safe_float(float('nan'), float('inf')) == 0.0
      and safe_float('1.5', 'lixo') == 1.5 and safe_float(True, 2.5) == 2.5,
      'safe_float padrao corrompido nao vaza infinito (500#397)')
orig = {'a': 1}
copia = json_dict(orig); copia['b'] = 2
check(orig == {'a': 1} and copia == {'a': 1, 'b': 2}
      and json_dict([1]) == {} and json_dict(None) == {},
      'json_dict devolve copia rasa (500#398)')

from core.opening_book import book_info, is_book_position
check(book_info(None) is None and book_info('x') is None
      and is_book_position(42) is False,
      'book_info invalido e fora do livro (500#371)')
import chess
check(book_info(chess.Board()) is not None, 'book_info inicial segue livro')

from core.analysis import overall_accuracy
import time as _time
_t0 = _time.time()
check(overall_accuracy([(50, 1)] * 500000) == 50.0
      and _time.time() - _t0 < 2.0
      and overall_accuracy(None) is None
      and overall_accuracy(42) is None
      and overall_accuracy([(100, 1), (0, 1)]) is not None,
      'overall_accuracy com teto de entradas (500#373)')

from core.engine import check_timeout_fide, _sane_seconds
check(check_timeout_fide(chess.Board(), 'lixo')[0] == 'draw'
      and check_timeout_fide(chess.Board(), None)[0] == 'draw'
      and check_timeout_fide(None, 'white')[0] == 'draw'
      and check_timeout_fide(chess.Board(), 'white')[0] == 'black',
      'timeout lado invalido nao inventa vencedor (500#345)')
check(_sane_seconds('x', 2.0) == 2.0 and _sane_seconds(None, 2.0) == 2.0
      and _sane_seconds(float('nan'), 2.0) == 2.0
      and _sane_seconds(-5, 2.0) == 0.0 and _sane_seconds(9999, 2.0) == 120.0
      and _sane_seconds(True, 2.0) == 2.0,
      'wait_timeout saneado (500#353)')

from core.db_postgres import PGCursor
class _Raw:
    description = [('x',)]
    def __init__(self): self.calls = []
    def fetchmany(self, size=None):
        self.calls.append(size); return [('linha',)] * (size or 1)
raw = _Raw(); cur = PGCursor(raw)
check(cur.fetchmany(0) == [] and cur.fetchmany(-3) == []
      and raw.calls == [] and cur.fetchmany(2) == [('linha',)] * 2,
      'PGCursor fetchmany(0) vazio sem consumir (500#389)')

# lastSanOf via Node (extrai a funcao do template).
fn = tpl[tpl.index('function lastSanOf'):tpl.index('// Compatível com as chamadas antigas')]
node_code = fn + """
const cases = [[{san:'e4'}],[{san:42}],[{move:'Nf3'}],[null],['e4'],null,[]];
for (const c of cases) console.log(JSON.stringify(lastSanOf(c)));
"""
out = subprocess.run(['node', '-e', node_code], capture_output=True,
                     text=True, timeout=30)
check(out.returncode == 0
      and out.stdout.strip().split('\n') == ['"e4"', '""', '"Nf3"', '""', '""', '""', '""'],
      f'lastSanOf nao-string nao quebra (500#457) {out.stdout!r} {out.stderr[:200]}')

# 2. HTTP + banco.
import xadrez
from _csrf_client import install
from core.db import get_db
from core.security import limiter
app = install(xadrez.app); app.testing = True

def client(u, google=False):
    c = app.test_client(); c.get('/auth/config'); limiter._requests.clear()
    r = c.post('/register', json={'username': u, 'password': 'Trilha!987'})
    assert r.status_code == 200, (u, r.status_code, r.get_json())
    if google:
        with get_db() as conn:
            conn.execute("UPDATE users SET google_sub = ? WHERE username = ?",
                         (f'sub-{u}', u))
    limiter._requests.clear(); return c

ana = client('Ana128', google=True)
bia = client('b128_bia', google=True)
cid = client('b128_cid', google=True)
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

# /game/active anonimo 401 (500#144, contrato existente).
anon = app.test_client(); anon.get('/auth/config'); limiter._requests.clear()
check(anon.get('/game/active').status_code == 401,
      '/game/active anonimo 401 explicito (500#144)')

# Chat has_more: 101 mensagens.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,fen,history,turn) VALUES ('b128chat','Ana128','b128_bia',"
        "'Ana128','pvp','active',?,'[]','w')", (START,))
    for i in range(1, 102):
        conn.execute("INSERT INTO game_chat (game_id,sender,message) "
                     "VALUES ('b128chat','Ana128',?)", (f'm{i}',))
limiter._requests.clear()
r = ana.get('/game/b128chat/chat?after=0'); d = r.get_json() or {}
check(r.status_code == 200 and len(d.get('messages', [])) == 100
      and d.get('has_more') is True and d.get('next_after') == d['messages'][-1]['id'],
      f"chat has_more com 101 msgs ({r.status_code}) (500#148)")
limiter._requests.clear()
r = ana.get(f"/game/b128chat/chat?after={d['next_after']}"); d2 = r.get_json() or {}
check(len(d2.get('messages', [])) == 1 and d2.get('has_more') is False,
      'chat segunda pagina sem has_more (500#148)')

# Revanche recusada: cooldown 10 min.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn) VALUES ('b128fim','Ana128','b128_bia',"
        "'Ana128','pvp','resigned','black',?,'[]','w')", (START,))
    conn.execute(
        "INSERT INTO rematch_requests (game_id,requester,opponent,status,"
        "responded_at) VALUES ('b128fim','Ana128','b128_bia','declined',"
        "CURRENT_TIMESTAMP)")
limiter._requests.clear()
r = ana.post('/game/b128fim/rematch', json={})
check(r.status_code == 429, f'revanche recusada nao reabre na hora ({r.status_code}) (500#151)')
with get_db() as conn:
    conn.execute("UPDATE rematch_requests SET responded_at = "
                 "datetime('now','-11 minutes') WHERE game_id='b128fim'")
limiter._requests.clear()
r = ana.post('/game/b128fim/rematch', json={})
check(r.status_code == 200 and (r.get_json() or {}).get('status') == 'pending',
      'revanche apos cooldown reabre (controle)')

# Guardas empate/takeback/aborto em fluxo normal + SQL interleaving.
with get_db() as conn:
    import json as _json
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,fen,history,turn,last_move_time) VALUES ('b128guard','Ana128',"
        "'b128_bia','Ana128','pvp','active',?,?,'w',?)",
        (START, _json.dumps([{'uci': 'e2e4', 'san': 'e4'},
                              {'uci': 'e7e5', 'san': 'e5'}]),
         __import__('time').time()))
limiter._requests.clear()
r = ana.post('/game/b128guard/draw_offer', json={'action': 'offer'})
check(r.status_code == 200, f'oferta empate ok ({r.status_code} {r.get_json()})')
limiter._requests.clear()
r = bia.post('/game/b128guard/draw_offer', json={'action': 'decline'})
check(r.status_code == 200, 'recusa empate com guarda ok (500#157)')
limiter._requests.clear()
r = ana.post('/game/b128guard/takeback', json={'action': 'request'})
check(r.status_code == 200, f'takeback request ok ({r.status_code} {r.get_json()})')
limiter._requests.clear()
r = ana.post('/game/b128guard/takeback', json={'action': 'cancel'})
check(r.status_code == 200, 'takeback cancel com guarda ok (500#158)')
# Interleaving: UPDATE de aceite com solicitante trocado nao casa.
with get_db() as conn:
    conn.execute("UPDATE games SET takeback_requested_by='b128_bia' "
                 "WHERE id='b128guard'")
    cur = conn.execute(
        "UPDATE games SET takeback_requested_by=NULL WHERE CAST(id AS TEXT)=? "
        "AND CAST(status AS TEXT)='active' AND CAST(takeback_requested_by AS TEXT)=?",
        ('b128guard', 'Ana128'))
    check(cur.rowcount == 0, 'limpeza takeback nao apaga pedido alheio (500#159)')
    cur = conn.execute(
        "UPDATE games SET status='aborted' WHERE CAST(id AS TEXT)=? "
        "AND CAST(status AS TEXT) IN ('active','waiting') "
        "AND COALESCE(last_move_time,-1)=COALESCE(?,-1)", ('b128guard', 999.0))
    check(cur.rowcount == 0, 'aborto com last_move_time velho nao casa (500#156)')

# Settings campo desconhecido.
limiter._requests.clear()
r = ana.post('/profile/settings', json={'colorblind_mode': True, 'confirm_move': True})
check(r.status_code == 400, f'settings typo rejeitado ({r.status_code}) (500#324)')
with get_db() as conn:
    row = conn.execute("SELECT colorblind_mode FROM users WHERE username='Ana128'").fetchone()
check(not row['colorblind_mode'], 'settings typo nao gravou o valido junto')
limiter._requests.clear()
r = ana.post('/profile/settings', json={'colorblind_mode': True})
check(r.status_code == 200, 'settings valido segue 200 (controle)')

# Destinatario case-insensitive + remove sucesso falso.
limiter._requests.clear()
r = bia.post('/friends/request', json={'recipient': 'ANA128'})
check(r.status_code == 200, f'pedido p/ ANA128 resolve Ana128 ({r.status_code} {r.get_json()}) (500#259)')
with get_db() as conn:
    row = conn.execute("SELECT recipient,status FROM friend_requests "
                       "WHERE sender='b128_bia'").fetchone()
check(row and row['recipient'] == 'Ana128', 'pedido gravado com nick canonico')
limiter._requests.clear()
r = bia.post('/friends/request', json={'recipient': 'B128_BIA'})
check(r.status_code == 400, 'auto-pedido com caixa trocada 400 (500#259)')
limiter._requests.clear()
r = cid.post('/friends/remove', json={'friend': 'Ana128'})
check(r.status_code == 404, f'remover nao-amigo 404 ({r.status_code})')
with get_db() as conn:
    conn.execute("UPDATE friend_requests SET status='accepted' "
                 "WHERE sender='b128_bia' AND recipient='Ana128'")
limiter._requests.clear()
r = bia.post('/friends/remove', json={'friend': 'ANA128'})
check(r.status_code == 200, 'remover com caixa trocada apaga amizade real')

# Amigos sem duplicar/apagado + incoming apagado.
with get_db() as conn:
    conn.execute("INSERT INTO friend_requests (sender,recipient,status) "
                 "VALUES ('Ana128','b128_bia','accepted')")
    conn.execute("INSERT INTO friend_requests (sender,recipient,status) "
                 "VALUES ('b128_bia','Ana128','accepted')")
    conn.execute("INSERT INTO friend_requests (sender,recipient,status) "
                 "VALUES ('Ana128','apagado128','accepted')")
    conn.execute("INSERT INTO friend_requests (sender,recipient,status) "
                 "VALUES ('apagado128','Ana128','pending')")
limiter._requests.clear()
r = ana.get('/friends'); d = r.get_json() or {}
check(d.get('friends') == ['b128_bia'] and len(d.get('friend_details', [])) == 1
      and d.get('incoming') == [],
      f"amigos sem duplicar/apagado {d.get('friends')} {d.get('incoming')} (500#255)")

# Mensagem com caixa trocada (amizade aceita acima).
limiter._requests.clear()
r = ana.post('/messages', json={'sender': 'Ana128', 'recipient': 'B128_BIA', 'content': 'oi caixa'})
check(r.status_code == 200, f'mensagem caixa trocada ({r.status_code} {r.get_json()}) (500#259)')
with get_db() as conn:
    row = conn.execute("SELECT recipient FROM messages WHERE content='oi caixa'").fetchone()
check(row and row['recipient'] == 'b128_bia', 'mensagem gravada p/ nick canonico')

# Presente: destinatario sem linha em users nao vira 500.
with get_db() as conn:
    conn.execute("UPDATE users SET coins=500 WHERE username='Ana128'")
    cur = conn.execute(
        "INSERT INTO gift_requests (sender,recipient,item_id,item_price,fee,"
        "status) VALUES ('Ana128','fantasma128','frame_gold',100,50,'pending')")
    gift_id = cur.lastrowid
# Sessao do fantasma: registra e apaga a linha, mantendo o cookie.
fantasma = client('fantasma128')
with get_db() as conn:
    conn.execute("DELETE FROM users WHERE username='fantasma128'")
limiter._requests.clear()
r = fantasma.post('/gifts/respond', json={'gift_id': gift_id, 'accept': True})
check(r.status_code in (401, 404),
      f'presente conta apagada sem 500 ({r.status_code} {r.get_json()}) (500#251)')
with get_db() as conn:
    row = conn.execute("SELECT status FROM gift_requests WHERE id=?", (gift_id,)).fetchone()
check(row['status'] == 'pending', 'presente segue pendente sem entregar')

# Vencedor invalido = unknown, nao derrota (500#242 contrato).
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn) VALUES ('b128podre','Ana128',"
        "'b128_bia','Ana128','pvp','resigned','lixo',?,'[]','w')", (START,))
limiter._requests.clear()
r = ana.get('/players/Ana128'); d = r.get_json() or {}
hist = {g.get('game_id'): g for g in d.get('history', [])}
check(hist.get('b128podre', {}).get('result') == 'unknown',
      f"vencedor invalido unknown {hist.get('b128podre')} (500#242)")

# Presente: chamada direta da view (sem hook) prova o ramo user=None.
from flask import session as _sess
from blueprints.social import respond_gift as _respond_gift
with app.test_request_context('/gifts/respond', method='POST',
                              json={'gift_id': gift_id, 'accept': True}):
    _sess['username'] = 'fantasma128'
    _resp, _code = _respond_gift()
check(_code == 404, f'respond_gift user=None 404 sem 500 ({_code}) (500#251)')

# earned_note de partida de terceiros nao vaza (500#334).
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn) VALUES ('b128terceiros','b128_bia',"
        "'b128_cid','b128_bia','pvp','resigned','white',?,'[]','w')", (START,))
    conn.execute("INSERT INTO mission_awards (username,mission_id,game_id) "
                 "VALUES ('Ana128',1,'b128terceiros')")
limiter._requests.clear()
r = ana.get('/missions'); d = r.get_json() or {}
_m1 = next((m for m in d.get('missions', []) if m.get('id') == 1), {})
check(r.status_code == 200 and not _m1.get('earned_note'),
      f"earned_note de terceiros omitido {_m1.get('earned_note')!r} (500#334)")

limiter._requests.clear()
r = ana.get('/health')
check(r.status_code == 200 and '0.9.0-beta.335' in r.get_data(as_text=True),
      'health beta128')
check(ana.get('/').status_code == 200, 'home 200')

print()
if errors:
    print(f'{len(errors)} FALHA(S)'); sys.exit(1)
print('beta128 ok')
