"""Missões de Estudos: sincronização, progresso por tema e resgate.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/study-missions.db python3 tests/test_study_missions.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client
from core.constants import MISSION_DEFINITIONS  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Senha123!'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


study_missions = [mission for mission in MISSION_DEFINITIONS if 41 <= mission[0] <= 60]
check(len(study_missions) == 20, 'existem 20 missões de Estudos')
check([mission[0] for mission in study_missions] == list(range(41, 61)), 'missões de Estudos usam ids 41 a 60')

limiter._requests.clear()
client = app.test_client()
check(client.post('/register', json={'username': 'study_alice', 'password': PASSWORD}).status_code == 200,
      'registra conta de Estudos')
check(app.test_client().post('/studies/progress', json={'solved_ids': []}).status_code == 401,
      'sincronizar Estudos sem login retorna 401')

themes = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king']
solved_ids = [f'{theme}-{number:02d}' for theme in themes for number in range(1, 11)]
limiter._requests.clear()
response = client.post('/studies/progress', json={'solved_ids': solved_ids + ['attack-01', 'invalido-999']})
data = response.get_json() or {}
check(response.status_code == 200 and data.get('solved') == 100, 'sincroniza 100 problemas únicos')
check(all(data.get('by_theme', {}).get(theme) == 10 for theme in themes), 'conta 10 problemas em cada tema')
check(set(data.get('newly_completed', [])) >= {41, 42, 43, 44, 45, 50, 59},
      'completa missões de total, mate e cada tema')

missions = {mission['id']: mission for mission in client.get('/missions').get_json()['missions']}
check(missions[45]['progress'] == 100 and missions[45]['completed'] == 1,
      'missão de 100 problemas fica concluída')
check(missions[59]['progress'] == 10 and missions[59]['completed'] == 1,
      'missão de 10 em cada tema fica concluída')
check('Estudos' in missions[45].get('earned_note', ''), 'missão de Estudos mostra onde foi conquistada')

limiter._requests.clear()
again = client.post('/studies/progress', json={'solved_ids': solved_ids}).get_json() or {}
check(again.get('solved') == 100 and again.get('newly_completed') == [],
      'sincronizar de novo não duplica progresso nem missão')

limiter._requests.clear()
claimed = client.post('/missions/claim', json={'mission_id': 41})
check(claimed.status_code == 200, 'resgata recompensa de missão de Estudos')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('missões de Estudos ok')
