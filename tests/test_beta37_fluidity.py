"""Beta 37: fluidez online, calibração excluída e requisitos auditados.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta37.db python3 tests/test_beta37_fluidity.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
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
game_py = open(os.path.join(BASE_DIR, 'blueprints', 'game.py'), encoding='utf-8').read()
requirements = open(os.path.join(BASE_DIR, 'REQUISITOS.md'), encoding='utf-8').read()

# Fluidez: polling online com trava de consulta em andamento.
check('pvpPollInFlight' in html and 'spectatorPollInFlight' in html,
      'polling PvP/espectador não empilha requisições')
check('document.hidden' in html, 'polling pausa com a aba escondida')
check('state_board' in game_py and 'len(history) >= GAME_CLAIMABLE_DRAW_MIN_PLIES' in game_py,  # Beta 200: guarda nomeada
      'estado da partida monta o tabuleiro no máximo uma vez')

# Requisitos auditados com checks e pendências.
check(requirements.count('- [x]') >= 20, 'requisitos atendidos marcados com [x]')
check(requirements.count('- [ ]') >= 5, 'requisitos pendentes marcados com [ ]')
check('DATABASE_URL' in requirements, 'pendência do PostgreSQL documentada')

limiter._requests.clear()
client = app.test_client()
registered = client.post('/register', json={'username': 'beta37_alice', 'password': PASSWORD})
check(registered.status_code == 200, 'registra conta Beta 37')
# O cadastro devolve um resumo; os dados completos da conta vêm de /auth/me.
payload = (client.get('/auth/me').get_json() or {})
check(payload.get('calibration_allowed') is False, 'conta nova não entra em calibração')
check(payload.get('calibrated') is True, 'conta nova não fica bloqueada por calibração')

# Estado de partida contra bot responde e não oferece empate no início.
limiter._requests.clear()
created = client.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 1, 'bot_rating': 500, 'rated': False,
})
check(created.status_code == 200, 'cria partida contra bot')
game_id = created.get_json()['game_id']
state = client.get(f'/game/{game_id}/state?username=beta37_alice')
data = state.get_json() or {}
check(state.status_code == 200 and data.get('status') == 'active', 'estado da partida responde')
check(data.get('draw_claimable') is False, 'sem empate reivindicável no início')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta37 ok')
