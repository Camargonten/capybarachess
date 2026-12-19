"""Beta 294: conquistas 3 abas, 30 diplomas, vitrine, sem missoes."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/test294-diplomas.db')
from core.diplomas import DIPLOMAS
erros = []
def check(cond, msg):
    if not cond: erros.append(msg)

check(len(DIPLOMAS) == 30, '30 diplomas')
check(len({d[0] for d in DIPLOMAS}) == 30, 'chaves unicas')
check({d[3] for d in DIPLOMAS} == {'comum','raro','epico','lendario'}, 'raridades')
check(all(40 <= d[4] <= 1000 for d in DIPLOMAS), 'recompensas proporcionais')

from xadrez import create_app
from tests._csrf_client import install
from core.db import get_db
_app = install(create_app()); _app.config['TESTING']=True
c = _app.test_client()
c.post('/register', json={'username':'diplomas294','password':'Capy!294xyz'})
data = c.get('/achievements').get_json()
check(len(data['diplomas']) == 30 and data['showcase'] == [], 'payload 30 diplomas')
check(c.post('/achievements/diplomas/claim', json={'key':'abc_full'}).status_code == 409,
      'claim sem completar recusado')
check(c.post('/achievements/showcase', json={'items':['diploma:abc_full']}).status_code == 409,
      'vitrine sem conquistar recusada')
with get_db() as conn:
    for i in range(21):  # re-travado ciclo 3: abc_full = 21 capitulos reais (capybara-abc.js)
        conn.execute("INSERT OR IGNORE INTO study_solved (username,puzzle_id,theme) VALUES ('diplomas294',?, 'abc')", (f'abc:cap{i}',))
    conn.execute("INSERT OR IGNORE INTO achievements (username,seal) VALUES ('diplomas294','C')")
    conn.commit()
coins0 = c.get('/auth/me').get_json()['coins']
r = c.post('/achievements/diplomas/claim', json={'key':'abc_full'})
check(r.status_code == 200 and r.get_json()['coins'] == coins0 + 300, 'claim paga 300')
check(c.post('/achievements/diplomas/claim', json={'key':'abc_full'}).status_code == 409,
      'claim duplicado recusado')
r = c.post('/achievements/showcase', json={'items':['seal:C','diploma:abc_full']})
check(r.status_code == 200, 'vitrine salva conquistados')
check(c.post('/achievements/showcase', json={'items':['seal:C']*4}).status_code == 400,
      'vitrine teto 3')
profile = c.get('/players/diplomas294').get_json()
check(profile['showcase'] == ['seal:C','diploma:abc_full'], 'vitrine no perfil publico')

tpl = open('templates/index.html/index.html', encoding='utf-8').read()
check('achievements-missions' not in tpl, 'missoes fora das conquistas')
for tab in ('titles','diplomas','showcase'):
    check(f"showAchievementsTab('{tab}')" in tpl, f'aba {tab}')
for lang in ('pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'):
    check(f"{lang}:{{loading:" in tpl, f'textos diplomas {lang}')  # Beta 337: loading/erro/retry antes de tabs
print('ERROS:', erros or 'nenhum')
sys.exit(1 if erros else 0)
