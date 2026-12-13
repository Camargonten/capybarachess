"""Beta 228 (backend): SQLite synchronous=NORMAL em WAL (500#211).

Fecha o item 211: timeout de conexao (10s), busy_timeout (5s),
cache/temp (Beta 136) e checkpoint passivo + teto do -wal (Beta
137) ja existiam; faltava o synchronous. NORMAL em WAL e o padrao
consagrado (mesmo regime do PostgreSQL): o banco nunca corrompe
nem sem energia — no pior caso a ultima transacao nao
checkpointada se perde. FULL pagava fsync por escrita do jogo
(heartbeat, lance, liquidação) sem ganho pratico sobre NORMAL.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_backend.py
"""
import os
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


from core.db import get_db_connection  # noqa: E402

check('PRAGMA synchronous = NORMAL' in read('core', 'db.py'),
      'db.py fixa synchronous=NORMAL')

conn = get_db_connection()
try:
    synchronous = conn.execute('PRAGMA synchronous').fetchone()[0]
    busy_timeout = conn.execute('PRAGMA busy_timeout').fetchone()[0]
    cache_size = conn.execute('PRAGMA cache_size').fetchone()[0]
finally:
    conn.close()
check(synchronous == 1, 'conexao nova nasce synchronous=NORMAL (veio %r)' % (synchronous,))
check(busy_timeout == 5000, 'busy_timeout segue 5000 (veio %r)' % (busy_timeout,))
check(cache_size == -8000, 'cache_size segue -8000 (veio %r)' % (cache_size,))

print()
if errors:
    print('%d FALHA(s):' % len(errors))
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('tudo ok')
