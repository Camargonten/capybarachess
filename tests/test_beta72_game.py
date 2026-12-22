"""Beta 72: correções de backend em blueprints/game.py (+ engine/rating/
analysis/bot_identity).

Cobertura principal:
1. /analysis/position recusado (409) com partida ativa PvP; treino contra
   bot não ranqueado continua permitido.
2. Moedas PvP não pagam com menos de 10 meios-lances (farm de
   empate/desistência imediata) e pagam a partir de 10.
3. Dica (/bot_move) marca assisted=1 e partida assistida não conta selo.
4. Takeback contra bot em classic_mode bloqueado (403).
5. draw_offer com relógio do lado da vez estourado liquida timeout.
6. Reenvio idempotente do /move exige participante.
7. Motor ocupado sinaliza EngineBusyError (sem lance aleatório).
8. language não-string no create clássico é 400, não 500.
9. Histórico/relógios/bot_rating corrompidos não viram 500 no /state+/move.
10. Revanche pendente expirada (>7d) reabre ao re-pedir.
11. Criador de desafio waiting acessa /state e chat.
12. classic_bot_identity(<=0/None) neutra; describe_ratings calibrando
    pela 2ª calibração; analysis com infos vazio vira erro tratado.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta72.db python3 tests/test_beta72_game.py
"""
import json
import os
import sys
import time
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import blueprints.game as game_module  # noqa: E402
from blueprints.game import award_bot_seal_if_earned  # noqa: E402
from core.bot_identity import classic_bot_identity  # noqa: E402
from core.rating import describe_ratings  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'SenhaBeta72!'
START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    r = client.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    limiter._requests.clear()
    return client


def insert_game(game_id, white, black, game_type='pvp', rated=0, turn='w',
                fen=None, history='[]', status='active', classic_mode='',
                creator=None, creator_color='random', white_time=180,
                black_time=180, last_move_time=None, bot_rating=500,
                bot_seal='', assisted=0, winner=None):
    with get_db() as conn:
        conn.execute("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated, classic_mode, bot_rating,
                bot_seal, assisted, winner
            ) VALUES (?, ?, ?, ?, ?, ?, 180, 2, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (game_id, white, black, creator or white or 'criador72', creator_color,
              game_type, white_time, black_time,
              time.time() if last_move_time is None else last_move_time,
              fen or START_FEN, history, turn, status, rated, classic_mode,
              bot_rating, bot_seal, assisted, winner))


def plies(n):
    moves = ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6',
             'b5a4', 'g8f6', 'e1g1', 'f8e7', 'f1e1', 'b7b5']
    return json.dumps([{'uci': moves[i], 'san': moves[i],
                        'turn': 'w' if i % 2 == 0 else 'b'} for i in range(n)])


# --- 1) Oráculo de análise bloqueado em PvP ativa -------------------------
alice = register('alice72')
bob = register('bob72')
carol = register('carol72')
insert_game('b72-oracle-pvp', 'alice72', 'bob72', game_type='pvp', rated=1)
insert_game('b72-oracle-bot', 'carol72', 'Bot: Treino', game_type='bot', rated=0)

import core.analysis as analysis_module  # noqa: E402
original_analyze_position = analysis_module.analyze_position
analysis_module.analyze_position = lambda board, seconds=0.6: {
    'cp': 0, 'mate': None, 'win_white': 50.0, 'best_uci': 'e2e4'}
try:
    limiter._requests.clear()
    r = alice.post('/analysis/position', json={'fen': START_FEN})
    check(r.status_code == 409,
          f'oráculo bloqueado com PvP ativa (veio {r.status_code})')
    limiter._requests.clear()
    r = carol.post('/analysis/position', json={'fen': START_FEN})
    check(r.status_code == 200,
          f'treino bot não-rated continua analisando (veio {r.status_code})')
finally:
    analysis_module.analyze_position = original_analyze_position

# --- 2) Farm de moedas PvP -------------------------------------------------
dave = register('dave72')
erin = register('erin72')
insert_game('b72-farm', 'dave72', 'erin72', history=plies(2))
limiter._requests.clear()
r = erin.post('/game/b72-farm/resign', json={})
payload = r.get_json() or {}
check(payload.get('earned_coins', 0) == 0,
      f"desistência com 2 meios-lances não paga moedas ({payload.get('earned_coins')})")
with get_db() as conn:
    n = conn.execute("SELECT COUNT(*) AS n FROM game_coin_awards WHERE game_id = 'b72-farm'").fetchone()['n']
check(n == 0, f'nenhum award gravado no farm (n={n})')

insert_game('b72-farm-ok', 'dave72', 'erin72', history=plies(10), fen='r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6')  # Beta 135: replay legal ate o FEN
limiter._requests.clear()
r = erin.post('/game/b72-farm-ok/resign', json={})
payload = r.get_json() or {}
check(payload.get('winner') == 'white', 'resign normal encerra')
with get_db() as conn:
    award = conn.execute(
        "SELECT amount FROM game_coin_awards WHERE game_id = 'b72-farm-ok' AND username = 'dave72'"
    ).fetchone()
check(award is not None and award['amount'] > 0,
      f'com 10 meios-lances as moedas pagam ({dict(award) if award else None})')

# --- 3) Dica marca assisted e selo não conta assistida ---------------------
frank = register('frank72')
insert_game('b72-hint', 'frank72', 'Bot: Treino', game_type='bot', rated=0,
            bot_seal='C')
original_bot_move = game_module.get_bot_move_fide
game_module.get_bot_move_fide = lambda board, rating, remaining_time=None, **kw: ('e2e4', 1)
try:
    limiter._requests.clear()
    r = frank.post('/bot_move', json={'game_id': 'b72-hint', 'rating': 500})
    check(r.status_code == 200 and (r.get_json() or {}).get('move') == 'e2e4',
          f'dica devolve lance (veio {r.status_code})')
finally:
    game_module.get_bot_move_fide = original_bot_move
with get_db() as conn:
    assisted = conn.execute("SELECT assisted FROM games WHERE id = 'b72-hint'").fetchone()['assisted']
check(assisted == 1, f'primeira dica grava assisted=1 (veio {assisted})')

# 2 vitórias limpas + 1 assistida não fecham o selo (exige 3 limpas).
for i in range(2):
    insert_game(f'b72-seal-clean-{i}', 'frank72', 'Bot: Treino', game_type='bot',
                status='checkmate', bot_seal='C', winner='white', history='[{"uci": "e2e4"}, {"uci": "e7e5"}, {"uci": "g1f3"}, {"uci": "b8c6"}, {"uci": "f1b5"}, {"uci": "a7a6"}, {"uci": "b5a4"}, {"uci": "g8f6"}, {"uci": "e1g1"}, {"uci": "f8e7"}]',
                fen='r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6', turn='w')  # Beta 141: selo exige 10 meios-lances
insert_game('b72-seal-assisted', 'frank72', 'Bot: Treino', game_type='bot',
            status='checkmate', bot_seal='C', winner='white', assisted=1, history='[{"uci": "e2e4"}, {"uci": "e7e5"}, {"uci": "g1f3"}, {"uci": "b8c6"}, {"uci": "f1b5"}, {"uci": "a7a6"}, {"uci": "b5a4"}, {"uci": "g8f6"}, {"uci": "e1g1"}, {"uci": "f8e7"}]',
            fen='r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6', turn='w')
with get_db() as conn:
    earned = award_bot_seal_if_earned(conn, 'frank72', 'C')
check(earned is False, 'vitória assistida não conta para o selo')
with get_db() as conn:
    conn.execute("UPDATE games SET assisted = 0 WHERE id = 'b72-seal-assisted'")
    # Beta 349: sem teto diario (uma limpa de ontem conta igual).
    conn.execute("UPDATE games SET updated_at = datetime('now', '-1 day') WHERE id = 'b72-seal-clean-0'")
    earned = award_bot_seal_if_earned(conn, 'frank72', 'C')
check(earned is True, '3 vitórias limpas concedem o selo')

# --- 4) Takeback bloqueado em classic --------------------------------------
grace = register('grace72')
insert_game('b72-takeback-classic', 'grace72', 'Bot: Classico', game_type='bot',
            classic_mode='blitz', history=plies(2))
limiter._requests.clear()
r = grace.post('/game/b72-takeback-classic/takeback', json={})
check(r.status_code == 403, f'takeback em classic bloqueado (veio {r.status_code})')
with get_db() as conn:
    hist = conn.execute("SELECT history FROM games WHERE id = 'b72-takeback-classic'").fetchone()['history']
check(len(json.loads(hist)) == 2, 'histórico intacto após takeback bloqueado')

# --- 5) draw_offer com bandeira caída liquida timeout -----------------------
heidi = register('heidi72')
ivan = register('ivan72')
insert_game('b72-draw-flag', 'heidi72', 'ivan72', history=plies(10),
            white_time=1, last_move_time=time.time() - 30)
limiter._requests.clear()
r = heidi.post('/game/b72-draw-flag/draw_offer', json={'action': 'offer'})
payload = r.get_json() or {}
check(r.status_code == 409 and payload.get('status') == 'timeout'
      and payload.get('winner') == 'black',
      f'draw_offer após bandeira liquida timeout (veio {r.status_code} {payload.get("status")})')
with get_db() as conn:
    row = conn.execute("SELECT status, winner FROM games WHERE id = 'b72-draw-flag'").fetchone()
check(row['status'] == 'timeout' and row['winner'] == 'black',
      'timeout gravado no banco')

# --- 6) Reenvio idempotente exige participante ------------------------------
judy = register('judy72')
karl = register('karl72')
board = chess.Board()
for uci in ('e2e4', 'e7e5'):
    board.push(chess.Move.from_uci(uci))
insert_game('b72-resend', 'judy72', 'Bot: Treino', game_type='bot',
            history=plies(2), fen=board.fen(), turn='w')
limiter._requests.clear()
r = karl.post('/game/b72-resend/move', json={'username': 'karl72', 'move': 'e2e4'})
payload = r.get_json() or {}
check(r.status_code == 403 and 'fen' not in payload and 'history' not in payload,
      f'reenvio de não-participante recusado sem vazar estado (veio {r.status_code})')
limiter._requests.clear()
r = judy.post('/game/b72-resend/move', json={'username': 'judy72', 'move': 'e2e4'})
check(r.status_code == 200 and (r.get_json() or {}).get('success') is True,
      f'reenvio do dono continua idempotente (veio {r.status_code})')

# --- 7) Motor ocupado sinaliza, sem lance aleatório --------------------------
from core import engine as engine_module  # noqa: E402
# Sem binário no ambiente de teste o caminho é o fallback legal; um
# candidato qualquer força o caminho do slot (que falha antes de abrir).
original_candidates = engine_module.STOCKFISH_CANDIDATES
engine_module.STOCKFISH_CANDIDATES = ['/bin/false']
acquired = [engine_module._engine_slots.acquire(timeout=5)
            for _ in range(engine_module.ENGINE_SLOTS)]
try:
    try:
        engine_module.get_bot_move_fide(chess.Board(), 500, remaining_time=10,
                                       raise_on_busy=True)
        busy_raised = False
    except engine_module.EngineBusyError:
        busy_raised = True
    check(busy_raised, 'slot ocupado levanta EngineBusyError com raise_on_busy')
finally:
    for ok in acquired:
        if ok:
            engine_module._engine_slots.release()
    engine_module.STOCKFISH_CANDIDATES = original_candidates

# --- 8) language lista no create clássico é 400 ------------------------------
laura = register('laura72')
limiter._requests.clear()
r = laura.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 13, 'bot_rating': 500, 'rated': False,
    'classic_mode': 'blitz', 'language': ['pt']})
check(r.status_code == 400, f'language lista é 400, não 500 (veio {r.status_code})')

# --- 9) Dados corrompidos sem 500 ---------------------------------------------
mike = register('mike72')
insert_game('b72-corrupt', 'mike72', 'Bot: Treino', game_type='bot',
            history='isto-nao-e-json{{', white_time='abc', black_time=180,
            bot_rating='quebrado')  # Beta 346: relogio do bot corrompido = bandeira caida e /state liquida antes do /move
limiter._requests.clear()
r = mike.get('/game/b72-corrupt/state')
payload = r.get_json() or {}
check(r.status_code == 200 and payload.get('history') == [],
      f'/state com histórico/relógios corrompidos responde 200 (veio {r.status_code})')
game_module.get_bot_move_fide = lambda board, rating, remaining_time=None, **kw: ('e7e5', 1)
try:
    limiter._requests.clear()
    r = mike.post('/game/b72-corrupt/move', json={'username': 'mike72', 'move': 'e2e4'})
    check(r.status_code == 200, f'/move com histórico corrompido responde 200 (veio {r.status_code})')
finally:
    game_module.get_bot_move_fide = original_bot_move

insert_game('b72-corrupt2', 'mike72', 'Bot: Treino', game_type='bot',
            history='{"nao": "lista"}')
limiter._requests.clear()
r = mike.get('/game/b72-corrupt2/state')
check(r.status_code == 200 and (r.get_json() or {}).get('history') == [],
      f'/state com history dict responde 200 (veio {r.status_code})')

# --- 10) Revanche expirada reabre ----------------------------------------------
nina = register('nina72')
oscar = register('oscar72')
with get_db() as conn:
    conn.execute("UPDATE users SET google_sub = 'g72nina' WHERE username = 'nina72'")
insert_game('b72-rematch', 'nina72', 'oscar72', status='resigned', winner='white')
with get_db() as conn:
    conn.execute(
        "INSERT INTO rematch_requests (game_id, requester, opponent, status, created_at) "
        "VALUES ('b72-rematch', 'nina72', 'oscar72', 'pending', datetime('now', '-8 days'))")
limiter._requests.clear()
r = nina.post('/game/b72-rematch/rematch', json={})
payload = r.get_json() or {}
check(r.status_code == 200 and 'enviado' in str(payload.get('message', '')),
      f'revanche expirada reabre no re-pedido (veio {r.status_code} {payload})')
with get_db() as conn:
    fresh = conn.execute(
        "SELECT created_at >= datetime('now', '-1 day') AS recent, status "
        "FROM rematch_requests WHERE game_id = 'b72-rematch' AND requester = 'nina72'"
    ).fetchone()
check(bool(fresh['recent']) and fresh['status'] == 'pending',
      'created_at resetado ao reabrir a revanche')

# --- 11) Criador waiting acessa /state e chat ----------------------------------
peter = register('peter72')
quinn = register('quinn72')
insert_game('b72-waiting', None, None, status='waiting', creator='peter72',
            creator_color='random', last_move_time=None)
with get_db() as conn:
    conn.execute("UPDATE games SET last_move_time = NULL WHERE id = 'b72-waiting'")
limiter._requests.clear()
r = peter.get('/game/b72-waiting/state')
payload = r.get_json() or {}
check(r.status_code == 200 and payload.get('status') == 'waiting',
      f'criador waiting acessa /state (veio {r.status_code})')
limiter._requests.clear()
r = peter.get('/game/b72-waiting/chat')
check(r.status_code == 200, f'criador waiting acessa chat (veio {r.status_code})')
limiter._requests.clear()
r = quinn.get('/game/b72-waiting/state')
check(r.status_code == 404, f'estranho continua sem acesso ao waiting (veio {r.status_code})')

# --- 12) Identidade neutra, describe_ratings, analysis vazia -------------------
check(classic_bot_identity(0) == ('Bot', ''), 'classic_bot_identity(0) neutra')
check(classic_bot_identity(-5) == ('Bot', ''), 'classic_bot_identity(-5) neutra')
check(classic_bot_identity(None) == ('Bot', ''), 'classic_bot_identity(None) neutra')
check(classic_bot_identity(1)[1] == 'NO', 'lenda 1 continua a mesma')

with get_db() as conn:
    desc = describe_ratings(conn, 'pvp', '', 0, None, 'alice72', 'bob72', 'alice72')
check(desc.get('calibrating') is True,
      f"conta nova aparece calibrando no PvP ({desc.get('calibrating')})")
with get_db() as conn:
    conn.execute("UPDATE users SET calib2_games = 10 WHERE username = 'alice72'")
    desc = describe_ratings(conn, 'pvp', '', 0, None, 'alice72', 'bob72', 'alice72')
    conn.execute("UPDATE users SET calib2_games = 0 WHERE username = 'alice72'")
check(desc.get('calibrating') is False, 'após 10 jogos não calibra mais')


class _EmptyEngine:
    def configure(self, options):
        pass

    def analyse(self, board, limit, multipv=5):
        return []


@contextmanager
def _empty_stockfish(timeout=10.0):
    yield _EmptyEngine()


original_stockfish = analysis_module.stockfish_engine
analysis_module.stockfish_engine = _empty_stockfish
try:
    try:
        analysis_module.analyze_position(chess.Board())
        raised = None
    except Exception as error:  # noqa: BLE001 - queremos o tipo
        raised = type(error).__name__
    check(raised == 'RuntimeError',
          f'analysis com infos vazio vira RuntimeError tratado (veio {raised})')
finally:
    analysis_module.stockfish_engine = original_stockfish

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('Beta 72 game: todos os checks passaram.')
