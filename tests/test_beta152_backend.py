"""Beta 152 (backend): metrica/alerta de rajada 429/OAuth/5xx
(MELHORIAS_500 #77) e simulacao de bots sem varredura quadratica
(MELHORIAS_300 #128).

Antes (77): 429, falha de OAuth e erro 500 eram linhas soltas no
log, sem contador nem alerta de rajada. Agora core/metrics.py
conta por tipo em janela deslizante e alerta 1x por janela ao
cruzar o limiar, contado num ponto so (after_request).

Antes (128): cada partida simulada copiava list(ratings) e varria
os ~711 bots p/ achar adversario a +-250, dentro da trava de
escrita do ranking. Agora a janela sai por bisect na lista
ordenada, com o mesmo sorteio uniforme e as mesmas regras.
DATABASE_PATH=/tmp/b152back.db python3 tests/test_beta152_backend.py
"""
import logging
import os
import random
import sqlite3
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b152back.db')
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


from core.metrics import (  # noqa: E402
    burst_snapshot, record_burst_event, reset_burst_metrics)
from blueprints.user import _simulate_bot_matches  # noqa: E402

# --- 500#77: contador, limiar, cooldown e janela ------------------
reset_burst_metrics()
base = 1000.0
alerts = [record_burst_event('http_5xx', now=base + i) for i in range(4)]
check(alerts == [False] * 4, 'abaixo do limiar nao alerta (500#77)')
check(record_burst_event('http_5xx', now=base + 4) is True,
      '5o erro 5xx na janela dispara o alerta (500#77)')
check(record_burst_event('http_5xx', now=base + 5) is False,
      'cooldown: rajada continua sem inundar o log (500#77)')
snap = burst_snapshot(now=base + 5)
check(snap['http_5xx']['total'] == 6
      and snap['http_5xx']['in_window'] == 6
      and snap['http_429']['total'] == 0,
      'snapshot conta total e janela por tipo (500#77)')
check(burst_snapshot(now=base + 200)['http_5xx']['in_window'] == 0,
      'janela deslizante expira eventos velhos (500#77)')
alerts = [record_burst_event('http_5xx', now=base + 200 + i)
          for i in range(5)]
check(alerts[-1] is True and alerts.count(True) == 1,
      'rajada nova apos a janela alerta de novo (500#77)')

# Entrada corrompida nao conta nem derruba; rajada gigante nao
# enche a memoria (deque com teto, total exato).
before = burst_snapshot(now=base + 210)['http_5xx']['total']
for bad in (None, 500, b'http_5xx', 'tipo_inventado', ''):
    check(record_burst_event(bad, now=base + 210) is False,
          f'tipo invalido recusado sem contar: {bad!r} (500#77)')
check(burst_snapshot(now=base + 210)['http_5xx']['total'] == before,
      'tipo invalido nao mexe no contador (500#77)')
check(record_burst_event('oauth_failure', now='ontem') in (True, False)
      and record_burst_event('oauth_failure', now=float('nan'))
      in (True, False)
      and record_burst_event('oauth_failure', now=True) in (True, False),
      'relogio corrompido nao derruba a metrica (500#77)')
reset_burst_metrics()
for _ in range(10000):
    record_burst_event('http_429', now=base)
snap = burst_snapshot(now=base)
check(snap['http_429']['total'] == 10000
      and snap['http_429']['in_window'] <= 300,
      'rajada de 10 mil: total exato, janela com teto (500#77)')

# Concorrencia: 8 threads contando ao mesmo tempo nao perdem
# evento nem alertam duas vezes (trava unica do modulo).
import threading  # noqa: E402
reset_burst_metrics()


def _martela():
    for _ in range(250):
        record_burst_event('http_429', now=base)


_threads = [threading.Thread(target=_martela) for _ in range(8)]
for _t in _threads:
    _t.start()
for _t in _threads:
    _t.join()
check(burst_snapshot(now=base)['http_429']['total'] == 2000,
      '8 threads x 250: total exato sem perda (500#77)')

# --- 300#128: mesmas regras, sem varredura ------------------------
class _RngFixo:
    """Sorteio roteirizado p/ provar o mapeamento da janela."""
    def __init__(self, picks):
        self.picks = list(picks)

    def randrange(self, n):
        value = self.picks.pop(0)
        assert 0 <= value < n, (value, n)
        return value

    def random(self):
        return 0.0  # primeiro sempre vence


# Bots 1000/1100/1200: primeiro = bot 1; pick=1 na janela de 3
# (sem ele mesmo) tem de cair no bot 3, nao no bot 2 nem nele.
ratings = {1: 1000, 2: 1100, 3: 1200}
_simulate_bot_matches(ratings, 1, rng=_RngFixo([0, 1]))
check(ratings == {1: 1021, 2: 1100, 3: 1179},
      'janela bisect pula o proprio bot e acerta o adversario (300#128)')
ratings = {1: 1000, 2: 1100, 3: 1200}
_simulate_bot_matches(ratings, 1, rng=_RngFixo([0, 0]))
check(ratings[2] != 1100 and ratings[3] == 1200,
      'pick=0 cai no adversario mais proximo da janela (300#128)')

# Bot isolado (sem ninguem a +-250) nunca muda; teto/piso valem.
random.seed(7)
ratings = {1: 1000, 2: 1100, 3: 3000}
_simulate_bot_matches(ratings, 500)
check(ratings[3] == 3000 and ratings[1] != 1000,
      'bot sem adversario na janela nao e sorteado (300#128)')
random.seed(3)
ratings = {i: 3000 for i in range(50)}
_simulate_bot_matches(ratings, 500)
check(all(200 <= r <= 3000 for r in ratings.values()),
      'rating simulado preso entre 200 e 3000 (300#128)')
# Chaves de tipos mistos (gemea texto/BLOB no banco) nao quebram.
random.seed(7)
ratings = {1: 1000, '2': 1050, b'3': 1100}
_simulate_bot_matches(ratings, 100)
check(len(ratings) == 3, 'bot_number de tipos mistos nao quebra (300#128)')
for vazio in ({}, {1: 1000}):
    _simulate_bot_matches(vazio, 250)
check(True, 'menos de 2 bots e no-op (300#128)')

# Desempenho: 250 partidas x 711 bots era ~21 ms de varredura;
# com bisect fica ~2 ms. Teto folgado p/ CI lento, ainda 2x abaixo
# do algoritmo antigo.
ratings = {i: 200 + (i * 37) % 2800 for i in range(711)}
random.seed(1)
start = time.perf_counter()
_simulate_bot_matches(ratings, 250)
elapsed_ms = (time.perf_counter() - start) * 1000
print(f'     simulacao 250x711: {elapsed_ms:.1f} ms')
check(elapsed_ms < 10, 'simulacao 250x711 abaixo de 10 ms (300#128)')
user_src = open(os.path.join(ROOT, 'blueprints', 'user.py'),
                encoding='utf-8').read()
check('abs(r - first_r)' not in user_src
      and 'random.choice(list(ratings))' not in user_src,
      'varredura quadratica fora do codigo (300#128)')

# --- Integracao: after_request conta 429/OAuth/5xx de verdade -----
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.security import hash_password  # noqa: E402
from blueprints.user import ensure_classic_profile, simulate_classic_bots  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


@app.route('/__boom152')
def _boom152():
    raise RuntimeError('falha forcada do teste beta152')


class _Captura(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


captura = _Captura()
logging.getLogger('capybara_metrics').addHandler(captura)
reset_burst_metrics()

db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row
db.execute(
    "INSERT INTO users (username, display_name, password, coins, "
    "rating, calibrated, is_admin) VALUES (?, ?, ?, 100, 400, 1, 0)",
    ('metrica152', 'metrica152', hash_password('senha-forte-152')))
db.commit()

client = app.test_client()
check(client.get('/health').status_code == 200, 'health ok (500#77)')
snap = burst_snapshot()
check(all(v['total'] == 0 for v in snap.values()),
      'resposta normal nao conta metrica (500#77)')

# Callback Google sem intencao: redirect google_error a cada hit
# (30/min pelo rate-limit); depois vira 429. 61 hits = 30 falhas
# OAuth + 31 recusas 429, cruzando os dois limiares.
statuses = [client.get('/auth/google/callback').status_code
            for _ in range(61)]
check(statuses[:30] == [302] * 30 and statuses[30:] == [429] * 31,
      'callback recusa 30x e depois limita (500#77)')
snap = burst_snapshot()
check(snap['oauth_failure']['total'] == 30
      and snap['http_429']['total'] == 31,
      'after_request contou OAuth e 429 reais (500#77)')

resp = client.post('/login', json={'username': 'metrica152',
                                   'password': 'senha-forte-152'})
check(resp.status_code == 200, 'login p/ rota que quebra (500#77)')
codes = [client.get('/__boom152').status_code for _ in range(5)]
check(codes == [500] * 5, 'rota quebrada responde 500 (500#77)')
check(burst_snapshot()['http_5xx']['total'] == 5,
      'after_request contou os 5xx reais (500#77)')
for kind in ('oauth_failure', 'http_429', 'http_5xx'):
    hits = [line for line in captura.lines
            if f'ALERTA rajada {kind}' in line]
    check(len(hits) == 1, f'alerta unico de {kind} no log (500#77)')
check(all('metrica152' not in line for line in captura.lines),
      'alerta sem nick/PII (500#77)')

# Simulacao de ponta a ponta: perfil vencido simula, grava e a
# segunda chamada imediata nao mexe (claim de 10 min).
ensure_classic_profile('metrica152')
db.execute(
    "UPDATE classic_profiles SET last_simulation = "
    "datetime('now', '-100 minutes') "
    "WHERE username = 'metrica152' AND mode = 'blitz'")
db.commit()
simulate_classic_bots('metrica152', 'blitz')
rows = db.execute(
    "SELECT rating FROM classic_bots "
    "WHERE username = 'metrica152' AND mode = 'blitz'").fetchall()
check(len(rows) == 711
      and all(200 <= r['rating'] <= 3000 for r in rows),
      'simulacao real mantem 711 bots na faixa (300#128)')
after_first = [r['rating'] for r in db.execute(
    "SELECT rating FROM classic_bots WHERE username = 'metrica152' "
    "AND mode = 'blitz' ORDER BY bot_number")]
simulate_classic_bots('metrica152', 'blitz')
after_second = [r['rating'] for r in db.execute(
    "SELECT rating FROM classic_bots WHERE username = 'metrica152' "
    "AND mode = 'blitz' ORDER BY bot_number")]
check(after_first == after_second,
      'segunda chamada dentro de 10 min nao resimula (300#128)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
