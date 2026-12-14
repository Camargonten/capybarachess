"""Beta 77: verificação 5x da Beta 76 + 10 melhorias.

Bugs reproduzidos antes da correção:
- retry do mesmo lance após 503 retornava 403 (bot ainda não respondeu);
- UCI inválido do motor virava 500 e UCI ilegal era gravado como lance;
- resgate do /state com falha real do motor virava 500;
- empate/takeback criados durante o pensamento eram apagados;
- resposta de estado verdadeiro omitia bot_move/empate/takeback;
- comparação de reaplicação aceitava FEN/histórico divergentes com o
  mesmo tamanho/último UCI/last_move_time;
- histórico com NaN/Infinity podia sair em JSON inválido.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta77.db python3 tests/test_beta77_audit.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
import blueprints.game as game_mod  # noqa: E402
import core.engine as engine_mod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'SenhaForte123!'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


player = app.test_client()
limiter._requests.clear()
check(player.post('/register', json={'username': 'alice77', 'password': PASSWORD}).status_code == 200,
      'registra alice77')
orig_bot = game_mod._bot_move_strict


def abort_active():
    with get_db() as conn:
        conn.execute(
            "UPDATE games SET status = 'aborted', winner = 'aborted' "
            "WHERE status = 'active' AND (white_user = ? OR black_user = ?)",
            ('alice77', 'alice77'))


def fresh_bot_game(color='white', time_control='180,2', rated=True):
    abort_active()
    limiter._requests.clear()
    made = player.post('/game/create', json={
        'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
        'time_control': time_control, 'color': color, 'rated': rated})
    assert made.status_code == 200, made.get_data(as_text=True)
    return made.get_json()['game_id']


def game_row(gid):
    with get_db() as conn:
        return conn.execute("SELECT * FROM games WHERE id = ?", (gid,)).fetchone()


def move(gid, uci='e2e4'):
    limiter._requests.clear()
    return player.post(f'/game/{gid}/move', json={'username': 'alice77', 'move': uci})


def with_bot(fn, callback):
    game_mod._bot_move_strict = fn
    try:
        return callback()
    finally:
        game_mod._bot_move_strict = orig_bot


# --- 1) 503 traz estado gravado e retry pendente é idempotente -------------
gid = fresh_bot_game()
resp = with_bot(lambda *a, **k: (_ for _ in ()).throw(game_mod.EngineBusyError('busy')),
                lambda: move(gid))
data = resp.get_json()
check(resp.status_code == 503 and data.get('move_persisted') and data.get('bot_pending')
      and data.get('fen') and data.get('retry_after_ms') == 1000,
      '503 traz lance gravado, bot_pending e retry_after_ms')
resp = move(gid)
data = resp.get_json()
check(resp.status_code == 200 and data.get('success') and data.get('bot_pending'),
      'retry após 503 devolve estado pendente, sem 403')
check(len(json.loads(game_row(gid)['history'])) == 1, 'retry não duplicou o lance')

# --- 2) UCI inválido/ilegal do motor nunca vira 500 nem lance gravado -----
for label, bad in [('inválido', 'zzzz'), ('ilegal', 'e7e4'), ('tipo errado', 123)]:
    gid = fresh_bot_game()
    resp = with_bot(lambda *a, _bad=bad, **k: (_bad, 10), lambda: move(gid))
    row = game_row(gid)
    check(resp.status_code == 503 and len(json.loads(row['history'])) == 1,
          f'UCI {label} do motor vira 503 com lance do jogador gravado')

# --- 3) resgate tolera falha real e lance inválido -------------------------
for label, fn in [
        ('RuntimeError', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('boom'))),
        ('UCI inválido', lambda *a, **k: ('zzzz', 10))]:
    gid = fresh_bot_game()
    with_bot(lambda *a, **k: (_ for _ in ()).throw(game_mod.EngineBusyError('busy')),
             lambda: move(gid))
    with get_db() as conn:
        conn.execute("UPDATE games SET last_move_time = ? WHERE id = ?", (time.time() - 8, gid))
    limiter._requests.clear()
    resp = with_bot(fn, lambda: player.get(f'/game/{gid}/state?username=alice77'))
    check(resp.status_code == 200, f'resgate com {label} adia sem 500')

# --- 4) empate/takeback durante o pensamento são preservados ---------------
gid = fresh_bot_game()


def fields_bot(board, rating, remaining_time=None, **_lease):  # Beta 137: lease_game_id/lease_token
    with get_db() as conn:
        conn.execute("UPDATE games SET draw_offered_by = 'alice77', "
                     "takeback_requested_by = 'alice77' WHERE id = ?", (gid,))
    return 'e7e5', 10


resp = with_bot(fields_bot, lambda: move(gid))
row = game_row(gid)
data = resp.get_json()
check(resp.status_code == 200 and row['draw_offered_by'] == 'alice77'
      and row['takeback_requested_by'] == 'alice77'
      and data.get('draw_offered_by') == 'alice77'
      and data.get('takeback_requested_by') == 'alice77',
      'empate/takeback criados durante o pensamento sobrevivem e voltam na resposta')

# --- 5) reaplicação exige FEN/histórico/identidade exatos ------------------
gid = fresh_bot_game()


def collide_bot(board, rating, remaining_time=None, **_lease):  # Beta 137: lease_game_id/lease_token
    with get_db() as conn:
        row = conn.execute("SELECT history FROM games WHERE id = ?", (gid,)).fetchone()
        hist = json.loads(row['history'])
        hist[0]['san'] = 'CORROMPIDO'
        conn.execute(
            "UPDATE games SET fen = 'rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1', "
            "history = ? WHERE id = ?", (json.dumps(hist), gid))
    return 'e7e5', 10


resp = with_bot(collide_bot, lambda: move(gid))
row = game_row(gid)
check(resp.status_code == 200 and len(json.loads(row['history'])) == 1
      and resp.get_json().get('bot_pending'),
      'FEN/histórico divergentes não recebem o lance pensado')

# --- 6) estado verdadeiro traz bot_move já jogado pelo resgate -------------
gid = fresh_bot_game()


def rescue_sim_bot(board, rating, remaining_time=None, **_lease):  # Beta 137: lease_game_id/lease_token
    with get_db() as conn:
        row = conn.execute("SELECT history FROM games WHERE id = ?", (gid,)).fetchone()
        hist = json.loads(row['history'])
        hist.append({'uci': 'e7e5', 'san': 'e5', 'turn': 'b'})
        conn.execute(
            "UPDATE games SET fen = 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2', "
            "history = ?, turn = 'w', last_move_time = ? WHERE id = ?",
            (json.dumps(hist), time.time(), gid))
    return 'c7c5', 10


resp = with_bot(rescue_sim_bot, lambda: move(gid))
check(resp.get_json().get('bot_move') == {'uci': 'e7e5', 'san': 'e5'},
      'estado verdadeiro informa o lance que o resgate já jogou')

# --- 7) lease impede resgate duplicar o pensamento -------------------------
gid = fresh_bot_game()
with_bot(lambda *a, **k: (_ for _ in ()).throw(game_mod.EngineBusyError('busy')),
         lambda: move(gid))
with get_db() as conn:
    conn.execute("UPDATE games SET last_move_time = ? WHERE id = ?", (time.time() - 8, gid))
calls = []
lease_token = game_mod._claim_bot_thinking(gid)
check(lease_token, 'lease de pensamento adquirida')
try:
    limiter._requests.clear()
    resp = with_bot(lambda *a, **k: calls.append(1) or ('e7e5', 10),
                    lambda: player.get(f'/game/{gid}/state?username=alice77'))
finally:
    game_mod._release_bot_thinking(gid, lease_token)  # Beta 129/137: token do dono
check(resp.status_code == 200 and not calls, 'resgate não chama motor com lease ativa')

# --- 8) histórico corrompido sai saneado -----------------------------------
gid = fresh_bot_game()
with_bot(lambda *a, **k: (_ for _ in ()).throw(game_mod.EngineBusyError('busy')),
         lambda: move(gid))
with get_db() as conn:
    row = conn.execute("SELECT history FROM games WHERE id = ?", (gid,)).fetchone()
    hist = json.loads(row['history'])
    hist[0]['white_time'] = float('nan')
    hist[0]['black_time'] = float('inf')
    hist[0]['san'] = 'x' * 500
    conn.execute("UPDATE games SET history = ? WHERE id = ?", (json.dumps(hist), gid))
limiter._requests.clear()
resp = player.get(f'/game/{gid}/state?username=alice77')
raw = resp.get_data(as_text=True)
check(resp.status_code == 200 and 'NaN' not in raw and 'Infinity' not in raw
      and len(resp.get_json()['history'][0]['san']) <= 32,
      'histórico NaN/Infinity/gigante é saneado na resposta')

# --- 9) criação/restauração/dica validam e descontam relógio ---------------
abort_active()


def slow_first_bot(board, rating, remaining_time=None, **_lease):  # Beta 137: lease_game_id/lease_token
    time.sleep(0.2)
    return next(iter(board.legal_moves)).uci(), 4000


limiter._requests.clear()
resp = with_bot(slow_first_bot, lambda: player.post('/game/create', json={
    'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
    'time_control': '180,2', 'color': 'black'}))
data = resp.get_json()
check(resp.status_code == 200 and 177 < data['white_time'] < 179,  # 180-4+2
      'primeiro lance do bot desconta o pensamento do relógio dele')
abort_active()
limiter._requests.clear()
resp = with_bot(lambda *a, **k: ('zzzz', 10), lambda: player.post('/game/create', json={
    'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
    'time_control': '180,2', 'color': 'black'}))
check(resp.status_code == 503,
      'criacao com UCI invalido valendo selo = 503 sem lance aleatorio (Beta 132, 500#182)')

abort_active()
limiter._requests.clear()
resp = with_bot(lambda *a, **k: ('zzzz', 10), lambda: player.post('/game/restore', json={
    'history': ['e2e4'], 'bot_number': 1, 'time_control': '180,2', 'color': 'white',
    'white_time': 180, 'black_time': 180}))
check(resp.status_code == 503, 'restore com UCI inválido responde 503, sem 500')

gid = fresh_bot_game(rated=False)
limiter._requests.clear()
resp = with_bot(lambda *a, **k: ('zzzz', 10),
                lambda: player.post('/bot_move', json={'game_id': gid, 'rating': 500}))
check(resp.status_code == 503 and not game_row(gid)['assisted'],
      'dica inválida responde 503 e não marca assistida')

# --- 10) sem relógio, bot pensa normal; dica não dorme ----------------------
gid = fresh_bot_game()
with get_db() as conn:
    conn.execute("UPDATE games SET time_initial = 0, white_time = 0, black_time = 0 WHERE id = ?", (gid,))
seen = {}


def capture_remaining(board, rating, remaining_time=None, **_lease):  # Beta 137: lease_game_id/lease_token
    seen['remaining'] = remaining_time
    return 'e7e5', 4000


resp = with_bot(capture_remaining, lambda: move(gid))
check(resp.status_code == 200 and seen.get('remaining') is None,
      'partida sem relógio passa remaining_time=None ao motor')

board = chess.Board()
orig_candidates = engine_mod.STOCKFISH_CANDIDATES
engine_mod.STOCKFISH_CANDIDATES = []
try:
    start = time.time()
    hint_move, _ = engine_mod.get_bot_move_fide(board, 500, min_think_seconds=0)
    hint_elapsed = time.time() - start
    start = time.time()
    engine_mod.get_bot_move_fide(board, 'lixo', remaining_time=float('nan'))
    normal_elapsed = time.time() - start
finally:
    engine_mod.STOCKFISH_CANDIDATES = orig_candidates
check(hint_move in [m.uci() for m in board.legal_moves] and hint_elapsed < 1,
      'dica sem espera artificial de 4 s')
check(normal_elapsed >= 3.5, 'lance normal do bot mantém pensamento mínimo')
check(engine_mod._engine_slots_from_env() >= 1, 'ENGINE_SLOTS saneado sem derrubar boot')

# --- 11) guardas estruturais ------------------------------------------------
game_src = read('blueprints', 'game.py')
engine_src = read('core', 'engine.py')
index_src = read('templates', 'index.html', 'index.html')
check('conn.close()' in game_src and 'get_db_connection()' in game_src
      and 'reopened_conn' in game_src,
      'conexão devolvida durante o pensamento e reaberta para reaplicar')
check('wait_timeout = ENGINE_WAIT_TIMEOUT_FAST_SECONDS if fast else ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS' in engine_src,  # Beta 221: constante nomeada, mesmo valor
      'espera por slot curta com relógio baixo')
check('data.move_persisted && data.fen' in index_src,
      'cliente aplica o estado do 503 sem fetch extra')
check('_claim_bot_thinking' in game_src and '_validated_bot_result' in game_src,
      'lease e validação do lance do bot presentes')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('Beta 77 audit: tudo ok')
