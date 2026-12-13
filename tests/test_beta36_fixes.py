"""Beta 36: análise estável, cabeçalho, Menu pós-jogo e Bermuda aleatório.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta36.db python3 tests/test_beta36_fixes.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Capy!9876'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


html = open(os.path.join(BASE_DIR, 'templates', 'index.html', 'index.html'), encoding='utf-8').read()
css = open(os.path.join(BASE_DIR, 'static', 'capybara-beta.css'), encoding='utf-8').read()

render_replay = html.split('function renderReplay()', 1)[1].split('const REVIEW_TEXTS', 1)[0]
check('scrollIntoView' not in render_replay, 'análise não rola a tela a cada lance')
check("list.dataset.renderKey" in render_replay, 'lista de lances da análise não é reconstruída a cada lance')
check('body.replay-open' in css and "classList.add('replay-open')" in html,
      'fundo trava com a análise aberta')
check('#in-game-controls { flex-wrap: wrap; }' in css, 'cabeçalho quebra linha no celular sem cortar sino/idioma')
check(html.index('id="post-game-controls"') < html.index('id="move-notation-wrap"'),
      'controles pós-jogo ficam antes da notação')
check('id="btn-return-menu"' in html and 'Voltar ao Menu' in html, 'botão Voltar ao Menu existe no pós-jogo')
check('exclude_bot_number: classicMatch ? classicMatch.number : 0' in html,
      'pareamento Bermuda pede para não repetir o bot anterior')

limiter._requests.clear()
client = app.test_client()
check(client.post('/register', json={'username': 'beta36_alice', 'password': PASSWORD}).status_code == 200,
      'registra conta Beta 36')


def matchmake(payload):
    limiter._requests.clear()
    response = client.post('/classic/matchmake', json=payload)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


# Faixa aberta para cima também sorteia (antes vinha sempre o mais próximo).
open_bots = [matchmake({'mode': 'bullet', 'min_offset': -100, 'max_offset': 9999})['bot']
             for _ in range(25)]
check(len({bot['number'] for bot in open_bots}) >= 10,
      'Bermuda com faixa aberta sorteia bots diferentes')
check(all(bot['rating'] >= 300 for bot in open_bots),
      'Bermuda com faixa aberta respeita o mínimo da faixa')

# Faixa fechada sorteia e não repete o bot excluído.
first = matchmake({'mode': 'bullet', 'min_offset': -100, 'max_offset': 200})
closed_bots = [matchmake({'mode': 'bullet', 'min_offset': -100, 'max_offset': 200,
                          'exclude_bot_number': first['bot']['number']})['bot']
               for _ in range(20)]
check(all(bot['number'] != first['bot']['number'] for bot in closed_bots),
      'Bermuda não repete o bot anterior quando há alternativas')
check(all(300 <= bot['rating'] <= 600 for bot in closed_bots),
      'Bermuda respeita a faixa de rating escolhida')
check(len({bot['number'] for bot in closed_bots}) >= 8,
      'Bermuda com faixa fechada sorteia bots diferentes')

# Rating do bot muda ao encerrar a partida Bermuda.
bot = first['bot']
limiter._requests.clear()
created = client.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '60,0',
    'bot_number': bot['number'], 'bot_rating': bot['rating'],
    'classic_mode': 'bullet', 'rated': False,
})
check(created.status_code == 200, 'cria partida Bermuda')
game_id = created.get_json()['game_id']
with get_db() as conn:
    before = conn.execute(
        "SELECT rating FROM classic_bots WHERE username = 'beta36_alice' AND mode = 'bullet' AND bot_number = ?",
        (bot['number'],)).fetchone()['rating']
limiter._requests.clear()
client.post(f'/game/{game_id}/move', json={'move': 'e2e4'})  # Beta 131: resign sem lance nao liquida
limiter._requests.clear()
check(client.post(f'/game/{game_id}/resign', json={}).status_code == 200, 'encerra partida Bermuda')
with get_db() as conn:
    after = conn.execute(
        "SELECT rating FROM classic_bots WHERE username = 'beta36_alice' AND mode = 'bullet' AND bot_number = ?",
        (bot['number'],)).fetchone()['rating']
    profile = conn.execute(
        "SELECT rating, games_played FROM classic_profiles WHERE username = 'beta36_alice' AND mode = 'bullet'"
    ).fetchone()
check(after != before, f'rating do bot muda após a partida ({before} -> {after})')
check(profile['games_played'] == 1, 'rating Bermuda do jogador registra a partida')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta36 ok')
