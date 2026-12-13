"""Beta 162 (backend): timeout brancas/pretas num helper so
(MELHORIAS_300 #39).

Antes o bloco de bandeira caida era copiado nas rotas /state, /move e
/claim_timeout (brancas e pretas em cada uma = 6 copias). Agora as
tres chamam _settle_flag_timeout, com as diferencas reais de cada
rota preservadas por parametro (limpar empate/takeback e carimbar
updated_at so onde ja fazia; selo so em /state e /claim_timeout;
earned_coins PvP 0 no /move, como sempre foi; moedas do bot no
/state vao para o jogador, nao para quem fez o poll).

DATABASE_PATH=/tmp/b162back.db python3 tests/test_beta162_backend.py
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b162back.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import chess  # noqa: E402
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
import blueprints.game as game_mod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True

# --- estrutura: um helper, tres chamadores, nenhuma copia por cor ----
src = open(os.path.join(ROOT, 'blueprints', 'game.py'),
           encoding='utf-8').read()
check(src.count('def _settle_flag_timeout') == 1, 'helper unico definido')
check(src.count('_settle_flag_timeout(\n') == 3,
      'tres rotas chamam o helper (state/move/claim)')
check("check_timeout_fide(board, 'white')" not in src
      and "check_timeout_fide(board, 'black')" not in src,
      'sem copia brancas/pretas de check_timeout_fide nas rotas')
check(src.count("COALESCE(last_move_time, -1) = COALESCE(?, -1)") >= 1
      and 'claimed.rowcount < 1' in src.split(
          'def _settle_flag_timeout')[1].split('def _settle_expired_clock')[0],
      'guarda status+last_move_time e rowcount dentro do helper')

# --- usuarios ---------------------------------------------------------
clients = {}
for name in ('ana162', 'bia162', 'espect162'):
    limiter._requests.clear()
    c = app.test_client()
    check(c.post('/register', json={
        'username': name, 'password': 'senha-forte-162'}).status_code == 200,
        f'registro {name}')
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET google_sub = ?, google_email = ? "
            "WHERE username = ?",
            (f'sub-{name}', f'{name}@example.com', name))
    clients[name] = c
limiter._requests.clear()

MOVES11 = ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6',
           'b5a4', 'g8f6', 'e1g1', 'f8e7', 'f1e1']
FEN_BLACK_TURN = 'r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQR1K1 b kq - 5 6'
HISTORY11 = json.dumps([{'uci': u, 'san': u,
                         'turn': 'w' if i % 2 == 0 else 'b'}
                        for i, u in enumerate(MOVES11)])
HISTORY11_LIST = json.loads(HISTORY11)
FEN_WHITE_TURN = 'r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6'
HISTORY10 = json.dumps(json.loads(HISTORY11)[:10])


def insert_game(game_id, white, black, turn='b', game_type='pvp',
                last_move_time=None, bot_seal=''):
    fen = FEN_BLACK_TURN if turn == 'b' else FEN_WHITE_TURN
    history = HISTORY11 if turn == 'b' else HISTORY10
    with get_db() as conn:
        conn.execute("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color,
                game_type, time_initial, time_increment, white_time,
                black_time, last_move_time, fen, history, turn, status,
                rated, bot_rating, bot_seal, draw_offered_by,
                takeback_requested_by, updated_at
            ) VALUES (?, ?, ?, ?, 'white', ?, 180, 2, 180, 180, ?,
                      ?, ?, ?, 'active', 1, 500, ?, 'ana162', 'bia162',
                      '2000-01-01 00:00:00')
        """, (game_id, white, black, white, game_type,
              time.time() - 400 if last_move_time is None else last_move_time,
              fen, history, turn, bot_seal))


def game_row(game_id):
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()


def count(table, game_id):
    with get_db() as conn:
        return conn.execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE game_id = ?",
            (game_id,)).fetchone()['n']


def settle_direct(game_id, flagged, guard, **over):
    kw = dict(board=chess.Board(FEN_BLACK_TURN), flagged_color=flagged,
              game_id=game_id, guard_last_move_time=guard,
              game_type='pvp', white_user='ana162', black_user='bia162',
              time_initial=180, time_increment=2,
              history=HISTORY11_LIST, bot_rating=500,
              classic_bot_rating=500, classic_mode='',
              classic_bot_number=0, bot_seal='', actor='ana162',
              bot_coin_user='ana162', bot_coin_is_white=True,
              seal_user=None, seal_winner_colors=(),
              clear_offers=True, touch_updated_at=True)
    kw.update(over)
    with get_db() as conn:
        return game_mod._settle_flag_timeout(conn, **kw)


# --- helper direto: pretas caem, limpa ofertas e carimba (/state) -----
insert_game('b162-helper-black', 'ana162', 'bia162')
guard = game_row('b162-helper-black')['last_move_time']
res = settle_direct('b162-helper-black', 'black', guard)
row = game_row('b162-helper-black')
check(res['claimed'] and res['winner'] == 'white',
      'helper: bandeira das pretas vence brancas')
check(row['status'] == 'timeout' and row['black_time'] == 0
      and row['white_time'] == 180, 'helper: relogio das pretas zerado')
check(row['draw_offered_by'] is None
      and row['takeback_requested_by'] is None
      and row['updated_at'] != '2000-01-01 00:00:00',
      'helper: clear_offers+touch_updated_at aplicados')
check(res['earned_coins'] > 0 and count('game_coin_awards',
      'b162-helper-black') == 1, 'helper: moedas PvP uma vez')
check(count('game_rating_results', 'b162-helper-black') == 2,
      'helper: rating PvP liquidado')

# --- helper direto: brancas caem, sem limpar/carimbar (/move) ---------
insert_game('b162-helper-white', 'ana162', 'bia162', turn='w')
guard = game_row('b162-helper-white')['last_move_time']
res = settle_direct('b162-helper-white', 'white', guard,
                    board=chess.Board(FEN_WHITE_TURN),
                    history=json.loads(HISTORY10),
                    clear_offers=False, touch_updated_at=False)
row = game_row('b162-helper-white')
check(res['claimed'] and res['winner'] == 'black'
      and row['white_time'] == 0 and row['black_time'] == 180,
      'helper: bandeira das brancas vence pretas')
check(row['draw_offered_by'] == 'ana162'
      and row['takeback_requested_by'] == 'bia162'
      and row['updated_at'] == '2000-01-01 00:00:00',
      'helper: sem clear/touch, ofertas e updated_at intactos')
check(res['bot_earned_coins'] == 0,
      'helper: bot_earned_coins 0 no PvP (earned do /move preservado)')

# --- guarda nao casa: nada liquida ------------------------------------
insert_game('b162-helper-guard', 'ana162', 'bia162')
res = settle_direct('b162-helper-guard', 'black', 12345.0)
row = game_row('b162-helper-guard')
check(not res['claimed'] and row['status'] == 'active'
      and count('game_coin_awards', 'b162-helper-guard') == 0
      and count('game_rating_results', 'b162-helper-guard') == 0,
      'helper: guarda divergente nao liquida nada')

# --- cor invalida: fail-closed sem escrita ----------------------------
res = settle_direct('b162-helper-guard', 'verde', 12345.0)
check(not res['claimed'] and res['winner'] is None
      and game_row('b162-helper-guard')['status'] == 'active',
      'helper: cor fora da whitelist nao escreve')

# --- selo: so quando seal_user e cor vencedora casam ------------------
seal_calls = []
original_seal = game_mod.award_bot_seal_if_earned
game_mod.award_bot_seal_if_earned = (
    lambda conn, user, seal: seal_calls.append((user, seal)) or True)
try:
    insert_game('b162-helper-bot', 'ana162', 'Bot:Teste162',
                game_type='bot', bot_seal='selo162')
    guard = game_row('b162-helper-bot')['last_move_time']
    res = settle_direct('b162-helper-bot', 'black', guard,
                        game_type='bot', black_user='Bot:Teste162',
                        bot_seal='selo162', seal_user='ana162',
                        seal_winner_colors=('white',))
    check(res['claimed'] and seal_calls == [('ana162', 'selo162')],
          'helper: selo chamado p/ vencedor configurado')
    insert_game('b162-helper-bot2', 'ana162', 'Bot:Teste162',
                game_type='bot', bot_seal='selo162')
    guard = game_row('b162-helper-bot2')['last_move_time']
    res = settle_direct('b162-helper-bot2', 'black', guard,
                        game_type='bot', black_user='Bot:Teste162',
                        bot_seal='selo162', seal_user=None,
                        seal_winner_colors=())
    check(res['claimed'] and len(seal_calls) == 1,
          'helper: sem seal_user (caminho /move) selo nao e chamado')
finally:
    game_mod.award_bot_seal_if_earned = original_seal

# --- HTTP /claim_timeout: pretas caem, earned PvP presente ------------
insert_game('b162-claim', 'ana162', 'bia162')
limiter._requests.clear()
r = clients['ana162'].post('/game/b162-claim/claim_timeout', json={})
p = r.get_json() or {}
row = game_row('b162-claim')
check(r.status_code == 200 and p.get('status') == 'timeout'
      and p.get('winner') == 'white' and p.get('earned_coins', 0) > 0,
      f"claim_timeout liquida e devolve earned (p={p})")
check(row['draw_offered_by'] == 'ana162'
      and row['updated_at'] != '2000-01-01 00:00:00',
      'claim_timeout: nao limpa ofertas, carimba updated_at (como antes)')

# --- HTTP /move: brancas caem antes do lance, earned PvP segue 0 ------
insert_game('b162-move', 'ana162', 'bia162', turn='w')
limiter._requests.clear()
r = clients['ana162'].post('/game/b162-move/move', json={'move': 'e1e2'})
p = r.get_json() or {}
row = game_row('b162-move')
check(p.get('status') == 'timeout' and p.get('winner') == 'black'
      and p.get('game_over') is True,
      f"move com bandeira caida encerra por tempo (p={p})")
check(p.get('earned_coins') == 0
      and count('game_coin_awards', 'b162-move') == 1,
      'move: moedas pagas mas earned_coins PvP segue 0 (preservado)')
check(row['draw_offered_by'] == 'ana162'
      and row['updated_at'] == '2000-01-01 00:00:00',
      'move: nao limpa ofertas nem carimba updated_at (como antes)')

# --- HTTP /state: espectador liquida, limpa ofertas -------------------
insert_game('b162-state', 'ana162', 'bia162')
limiter._requests.clear()
r = clients['espect162'].get('/game/b162-state/state')
p = r.get_json() or {}
row = game_row('b162-state')
check(r.status_code == 200 and p.get('status') == 'timeout'
      and p.get('winner') == 'white',
      f"state do espectador liquida timeout (status={p.get('status')})")
check(row['draw_offered_by'] is None
      and row['takeback_requested_by'] is None,
      'state: limpa empate/takeback ao liquidar (como antes)')
check(count('game_coin_awards', 'b162-state') == 1
      and count('game_rating_results', 'b162-state') == 2,
      'state: liquidacao unica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
