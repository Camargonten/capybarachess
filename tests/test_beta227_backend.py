"""Beta 227 (backend): contador de busy/deadlock do banco (500#220).

A Beta 226 ligou contadores por area nos pontos centrais, mas o
busy do banco ficou aberto de proposito: o busy_timeout absorve a
espera sem ponto unico de contagem. Esta rodada fecha o item
criando o ponto unico no funil get_db: quando a espera estoura, o
erro que sobe (SQLite 'database is locked'/'busy', PostgreSQL
'deadlock'/lock timeout) conta 1 em db_busy antes de re-subir —
uma vez so, mesmo quando o erro vem do commit (o except externo
e o unico ponto). Erro comum nao conta; fechamento proprio da
conexao (Beta 135) tambem nao.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as handle:
        return handle.read()


from core import metrics  # noqa: E402
from core.db import get_db  # noqa: E402

# --- o tipo existe na lista fechada e nasce zerado ------------------------
metrics.reset_counters()
check('db_busy' in metrics.counters_snapshot(),
      'contador db_busy existe na lista fechada')
check(metrics.counters_snapshot()['db_busy'] == 0,
      'db_busy nasce zerado')

# --- busy do corpo da transacao conta 1 e o erro sobe intacto -------------
try:
    with get_db() as conn:
        conn.execute("SELECT 1")
        raise sqlite3.OperationalError('database is locked')
except sqlite3.OperationalError:
    pass
else:
    check(False, 'OperationalError do corpo sobe pelo get_db')
check(metrics.counters_snapshot()['db_busy'] == 1,
      'database is locked contou 1: %r' % (metrics.counters_snapshot(),))

# --- deadlock (mensagem do PostgreSQL) tambem conta ------------------------
try:
    with get_db():
        raise Exception('deadlock detected')
except Exception:
    pass
check(metrics.counters_snapshot()['db_busy'] == 2,
      'deadlock detected contou mais 1')

# --- erro comum nao conta ---------------------------------------------------
try:
    with get_db():
        raise ValueError('erro qualquer de aplicacao')
except ValueError:
    pass
check(metrics.counters_snapshot()['db_busy'] == 2,
      'ValueError nao conta como busy')

# --- fechamento proprio (Beta 135) nao conta --------------------------------
try:
    with get_db():
        raise sqlite3.ProgrammingError(
            'Cannot operate on a closed database.')
except sqlite3.ProgrammingError:
    pass
check(metrics.counters_snapshot()['db_busy'] == 2,
      'fechamento proprio nao conta como busy')

# --- estrutura: um ponto so, no except externo do funil ---------------------
db_text = read('core', 'db.py')
check(db_text.count("record_counter('db_busy')") == 1,
      'db_busy registrado num unico ponto do get_db')
metrics_text = read('core', 'metrics.py')
check('"db_busy"' in metrics_text,
      'db_busy declarado em core/metrics.py')

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nbackend Beta 227 ok')
