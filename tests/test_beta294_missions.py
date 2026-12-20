"""Beta 294: missoes do dia + ordenacao (relato 18:54).

- 7 conjuntos (segunda a domingo), 5 missoes/dia, conjuntos
  distintos, troca no dia seguinte;
- resgate uma vez por dia (duplicado recusado, moedas 1x);
- progresso so por evento real (add_daily_progress);
- ordenacao da tela: concluida resgatavel primeiro, resgatada
  fora da lista principal (funcao real do template no Node).

python tests/test_beta294_missions.py
"""
import os
import subprocess
import sys
import tempfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/test294-missions.db')
if os.path.exists(os.environ['DATABASE_PATH']):
    os.unlink(os.environ['DATABASE_PATH'])

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from core.daily_missions import (DAILY_MISSION_SETS, daily_definitions,
                                add_daily_progress, daily_payload,
                                server_today)

# Rotacao: 7 dias, 5/dia, conjuntos distintos, troca amanha.
sets = [tuple(k for k, *_ in DAILY_MISSION_SETS[d]) for d in range(7)]
check(all(len(s) == 5 for s in sets), '5 missoes por dia')
check(len(set(sets)) == 7, '7 conjuntos distintos (seg a dom)')
today = server_today()
check([k for k, *_ in daily_definitions(today)]
      == [k for k, *_ in daily_definitions(today)], 'conjunto de hoje estavel')
check([k for k, *_ in daily_definitions(today + timedelta(days=1))]
      != [k for k, *_ in daily_definitions(today)],
      'amanha o conjunto troca')
check(all(reward <= 15 for s in DAILY_MISSION_SETS.values()
          for _k, _e, _t, reward in s), 'poucas moedas (<=15)')

# App real: cadastro, progresso por evento, resgate 1x.
from xadrez import create_app
from tests._csrf_client import install

app = install(create_app())
app.config['TESTING'] = True
client = app.test_client()
r = client.post('/register', json={
    'username': 'missoes294', 'password': 'Capy!294xyz'})
check(r.status_code == 200, 'cadastro missoes294')

data = client.get('/missions').get_json()
daily = (data or {}).get('daily') or {}
check(len(daily.get('missions') or []) == 5, 'payload com 5 do dia')
check(daily.get('day') == today.isoformat(), 'dia do servidor no payload')

# Completa a primeira missao de hoje pelo evento real dela.
first = daily['missions'][0]
from core.db import get_db
with get_db() as conn:
    add_daily_progress(conn, 'missoes294',
                       {first['event']: first['target']})
    payload = daily_payload(conn, 'missoes294')
done = [m for m in payload['missions'] if m['key'] == first['key']][0]
check(done['completed'] == 1 and done['progress'] == first['target'],
      'progresso por evento real completa')

coins_before = client.get('/auth/me').get_json()['coins']
r = client.post('/missions/daily/claim', json={'key': first['key']})
check(r.status_code == 200
      and r.get_json()['coins'] == coins_before + first['reward'],
      'resgate diario paga as moedas')
r = client.post('/missions/daily/claim', json={'key': first['key']})
check(r.status_code == 409, 'resgate duplicado recusado')
coins_after = client.get('/auth/me').get_json()['coins']
check(coins_after == coins_before + first['reward'],
      'moedas entraram uma vez so')
# Missao de outro dia nao resgata hoje.
other = [k for d in range(7) if d != today.weekday()
         for k, *_ in DAILY_MISSION_SETS[d]][0]
r = client.post('/missions/daily/claim', json={'key': other})
check(r.status_code == 404, 'missao de outro dia recusada')

# Ordenacao real do template (Node): resgatavel primeiro,
# resgatada fora da principal.
with open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
          encoding='utf-8') as fh:
    html = fh.read()
start = html.index('function sortMissionsForDisplay')
end = html.index('function claimDailyMission')
block = html[start:end]
harness = ('const safeArray = v => Array.isArray(v) ? v : [];\n'
           'const safeNum = v => Number(v) || 0;\n' + block + r'''
const missions = [
  { id: 1, progress: 0, target: 10, completed: 0, claimed: 0 },
  { id: 2, progress: 5, target: 5, completed: 1, claimed: 1 },
  { id: 3, progress: 9, target: 10, completed: 0, claimed: 0 },
  { id: 4, progress: 2, target: 2, completed: 1, claimed: 0 },
];
const sorted = sortMissionsForDisplay(missions).map(m => m.id);
if (JSON.stringify(sorted) !== '[4,3,1]') {
  console.error('ordem errada', sorted); process.exit(1);
}
console.log('JS OK');
''')
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as fh:
    fh.write(harness)
    path = fh.name
try:
    proc = subprocess.run(['node', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0 and 'JS OK' in proc.stdout,
          'ordenacao: resgatavel primeiro, resgatada fora'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:200]))
finally:
    os.unlink(path)

# Beta 345 (redesign): tres areas seguem, sem as 3 colunas
# estreitas — grade propria (1 coluna no celular, esquerda
# larga + concluidas no PC).
check('missions-done-list' in html and 'missions-daily-list' in html
      and 'rd-missions-grid' in html,
      'tres areas: missoes | concluidas | do dia')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
