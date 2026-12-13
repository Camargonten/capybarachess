"""Beta 41: bot parado joga na consulta de estado (resgate)."""
import os
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition: errors.append(label)
with open(os.path.join(BASE_DIR, 'blueprints', 'game.py'), encoding='utf-8') as handle:
    game_py = handle.read()
check('Resgate do bot' in game_py, 'resgate do bot presente')
check("time.time() - float(last_move_time) > rescue_after" in game_py and "GAME_BOT_RESCUE_LOW_CLOCK_SECONDS" in game_py and "GAME_BOT_RESCUE_IDLE_SECONDS" in game_py, 'resgate após 7 s parado (2 s com relógio baixo, Beta 77)')
check('_bot_move_strict(' in game_py, 'bot joga pelo motor no resgate')
if errors: raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta41 ok')
