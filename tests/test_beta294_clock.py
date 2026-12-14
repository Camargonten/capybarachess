"""Beta 294: relogio do bot nao devolve tempo pensado.

Relato do Gabriel (18:13): ritmo 10+5, relogio do bot desce ate
9:50 e salta pra 10:05. O certo: pensou 10 s ->
10:00 - 0:10 + 0:05 = 9:55. Regra provada aqui, em todos os
ritmos prontos e no personalizado: apos o lance,
relogio novo = anterior - tempo pensado + incremento
(nunca maior que anterior + incremento, nunca devolve o pensado).

Caminhos cobertos: lance normal do bot (/move), resgate do bot
(/state) e a funcao de desconto. PvP/espectador leem o mesmo
relogio do servidor (interpolacao do /state conferida no fim).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
import blueprints.game as game_mod  # noqa: E402
from _csrf_client import install  # noqa: E402
from core.constants import TIME_CONTROLS  # noqa: E402
from core.db import get_db  # noqa: E402

app = install(xadrez.app)
errors = []
PW = 'Capy!294xyz'
START_FEN = ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR '
             'w KQkq - 0 1')


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def reg(name):
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code)
    return c


player = reg('relogio294')
orig_bot = game_mod._bot_move_strict

# 1) Desconto: pensou 10 s (think_ms) -> desconta 10 s, mesmo se o
#    relogio de parede medido no servidor for menor; pensou 15 s de
#    parede -> desconta 15 s (sem teto devolvendo pensamento).
check(game_mod._bot_clock_elapsed(time.time(), 10000) >= 9.99,
      'desconto usa think_ms: 10 s pensados descontam 10 s')
check(game_mod._bot_clock_elapsed(time.time() - 15, 4000) >= 14.99,
      'desconto usa parede: 15 s decorridos descontam 15 s (sem teto)')

# 2) Exemplo do Gabriel no /move: 10+5, bot pensa 10 s -> 9:55.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,"
        "game_type,time_initial,time_increment,white_time,black_time,"
        "last_move_time,fen,history,turn,status,bot_number,bot_rating,"
        "rated) VALUES ('clock294a','relogio294','Bot: Fish',"
        "'relogio294','bot',600,5,600,600,?,?,'[]','w','active',"
        "16,3000,0)", (time.time(), START_FEN))
game_mod._bot_move_strict = lambda *a, **k: ('e7e5', 10000)
try:
    resp = player.post('/game/clock294a/move', json={
        'username': 'relogio294', 'move': 'e2e4',
        'client_elapsed_ms': 1000})
finally:
    game_mod._bot_move_strict = orig_bot
data = resp.get_json() or {}
check(resp.status_code == 200 and abs(data.get('black_time', -1) - 595) < 0.6,
      '10+5 bot pensou 10 s -> 9:55 (black_time=%s)' % data.get('black_time'))

# 3) Resgate no /state: bot pensou 10 s (think_ms) em 10+5 -> 9:55.
# Beta 295: ausencia do jogador nao cobra o bot; so o think_ms.
fen_b = ('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR '
         'b KQkq - 0 1')
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,"
        "game_type,time_initial,time_increment,white_time,black_time,"
        "last_move_time,fen,history,turn,status,bot_number,bot_rating,"
        "rated) VALUES ('clock294b','relogio294','Bot: Fish',"
        "'relogio294','bot',600,5,605,600,?,?,"
        "'[{\"uci\":\"e2e4\",\"turn\":\"w\"}]','b','active',16,3000,0)",
        (time.time() - 10, fen_b))
game_mod._bot_move_strict = lambda *a, **k: ('e7e5', 10000)  # Beta 295: pensou 10s
try:
    resp = player.get('/game/clock294b/state?username=relogio294')
finally:
    game_mod._bot_move_strict = orig_bot
data = resp.get_json() or {}
check(resp.status_code == 200 and abs(data.get('black_time', -1) - 595) < 0.6,
      'resgate 10+5 espera 10 s -> 9:55 (black_time=%s)'
      % data.get('black_time'))

# 4) Todos os ritmos prontos + personalizado: novo = inicial -
#    pensado + incremento, com pensado = min(10, inicial/2).
for tc, (initial, increment) in sorted(TIME_CONTROLS.items()):
    thought = min(10.0, initial / 2)
    discount = game_mod._bot_clock_elapsed(
        time.time(), int(thought * 1000))
    new_clock = initial - discount + increment
    expected = initial - thought + increment
    check(abs(new_clock - expected) < 0.05
          and new_clock <= initial + increment,
          'ritmo %s: %s - %s + %s = %s' % (
              tc, initial, thought, increment, round(new_clock, 2)))
# Personalizado de desafio (ex.: 240+3, 45+0, 7200+60).
for initial, increment in [(240, 3), (45, 0), (7200, 60), (10, 10)]:
    thought = min(10.0, initial / 2)
    discount = game_mod._bot_clock_elapsed(
        time.time(), int(thought * 1000))
    check(abs((initial - discount + increment)
              - (initial - thought + increment)) < 0.05,
          'personalizado %s+%s fecha a conta' % (initial, increment))

# 5) /state interpola o lado da vez (espectador/PvP): 10 s parados
#    em 10+5 mostram ~9:50 antes do lance, sem salto pra cima.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,"
        "game_type,time_initial,time_increment,white_time,black_time,"
        "last_move_time,fen,history,turn,status,rated) VALUES "
        "('clock294c','relogio294','parceiro294','relogio294','pvp',"
        "600,5,600,600,?,?,'[]','w','active',1)",
        (time.time() - 10, START_FEN))
state = player.get('/game/clock294c/state?username=relogio294').get_json()
check(abs(state.get('white_time', -1) - 590) < 0.6
      and abs(state.get('black_time', -1) - 600) < 0.6,
      '/state interpola lado da vez: %s/%s'
      % (state.get('white_time'), state.get('black_time')))

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
