"""Beta 224 (engine): metricas do pool (500#354) e vazamento de
processo filho ao matar o Stockfish no meio da busca (500#357).

Usa um UCI falso (script Python temporario) em vez do binario
Stockfish: assim o teste roda em qualquer maquina, inclusive sem
o motor instalado, e prova o contrato do pool — busy conta e
sinaliza EngineBusyError; motor que trava no meio da busca e
encerrado (terminate/kill do _shutdown_simple_engine), o slot e
liberado, o contador de criados volta ao base e nenhum processo
filho vaza; motor saudavel volta ao pool e pode ser encerrado
limpo no fim do teste.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_engine.py
"""
import os
import stat
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


import chess  # noqa: E402
import chess.engine  # noqa: E402
import core.engine as eng  # noqa: E402

FAKE_UCI = '''#!/usr/bin/env python3
# UCI minimo para os testes do pool: responde uci/isready na hora;
# no "go", ou responde um lance fixo ou trava (FAKE_HANG=1), para
# simular o motor morto no meio da busca.
import os, sys, time

def out(text):
    print(text, flush=True)

for line in sys.stdin:
    cmd = line.strip()
    if cmd == "uci":
        out("id name FakeUCI224")
        out("id author CapybaraTests")
        out("option name Threads type spin default 1 min 1 max 512")
        out("option name Hash type spin default 8 min 1 max 1024")
        out("option name UCI_LimitStrength type check default false")
        out("option name UCI_Elo type spin default 1350 min 1350 max 3190")
        out("option name Clear Hash type button")
        out("uciok")
    elif cmd == "isready":
        out("readyok")
    elif cmd == "quit":
        break
    elif cmd.startswith("go"):
        if os.environ.get("FAKE_HANG") == "1":
            time.sleep(60)
        out("bestmove a2a3")
    # setoption/position/ucinewgame: aceita e ignora
'''


def child_pids():
    """PIDs dos processos filhos diretos deste teste (via /proc)."""
    mine = os.getpid()
    pids = set()
    for name in os.listdir('/proc'):
        if not name.isdigit():
            continue
        try:
            with open('/proc/%s/stat' % name, encoding='utf-8') as f:
                fields = f.read().rsplit(') ', 1)[-1].split()
            if int(fields[1]) == mine:
                pids.add(int(name))
        except (OSError, ValueError, IndexError):
            continue
    return pids


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


tmpdir = tempfile.mkdtemp(prefix='capybara-fake-uci-')
fake_path = os.path.join(tmpdir, 'fake_uci.py')
with open(fake_path, 'w', encoding='utf-8') as f:
    f.write(FAKE_UCI)
os.chmod(fake_path, stat.S_IMODE(os.stat(fake_path).st_mode) | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

# O pool passa a abrir o UCI falso (candidatos do config trocados
# so neste processo de teste).
eng.STOCKFISH_CANDIDATES = [fake_path]
children_baseline = child_pids()
created_baseline = eng._engine_pool_created
metrics0 = eng.engine_pool_metrics()

# --- 500#354: snapshot isolado --------------------------------------
check(set(metrics0) == {
    'slots_acquired', 'busy_timeouts', 'engines_created',
    'engines_discarded', 'engines_returned', 'shutdown_failures',
}, 'metricas expoem os 6 contadores do pool: %r' % (sorted(metrics0),))
metrics0['busy_timeouts'] = 999999
check(eng.engine_pool_metrics()['busy_timeouts'] != 999999,
      'snapshot e copia: mexer nele nao altera o contador interno')

# --- 500#354: busy quando todos os slots estao ocupados -------------
for _ in range(eng.ENGINE_SLOTS):
    check(eng._engine_slots.acquire(timeout=1.0),
          'teste consegue ocupar o slot para o cenario busy')
busy_before = eng.engine_pool_metrics()['busy_timeouts']
acq_before = eng.engine_pool_metrics()['slots_acquired']
try:
    with eng.stockfish_engine(timeout=1.0, wait_timeout=0.2):
        pass
    busy_raised = False
except eng.EngineBusyError:
    busy_raised = True
finally:
    for _ in range(eng.ENGINE_SLOTS):
        eng._engine_slots.release()
check(busy_raised, 'sem slot livre: EngineBusyError apos a espera')
check(eng.engine_pool_metrics()['busy_timeouts'] == busy_before + 1,
      'busy_timeouts incrementou no EngineBusyError')
check(eng.engine_pool_metrics()['slots_acquired'] == acq_before,
      'slots_acquired nao anda quando o checkout nem comecou')

# --- 500#357: motor travado no meio da busca e encerrado ------------
os.environ['FAKE_HANG'] = '1'
hung_pid = None
started = time.time()
try:
    with eng.stockfish_engine(timeout=2.0, wait_timeout=2.0) as engine:
        process = engine.protocol.transport.get_extra_info('subprocess')
        hung_pid = process.pid if process else None
        try:
            engine.play(chess.Board(), chess.engine.Limit(time=10.0))
        except Exception:
            pass  # timeout do motor travado: esperado no cenario
        raise RuntimeError('teste: encerrar o checkout doente')
except RuntimeError:
    pass
elapsed = time.time() - started
check(hung_pid is not None and not pid_alive(hung_pid),
      'processo travado no meio da busca foi morto (pid %r): %0.1fs'
      % (hung_pid, elapsed))
check(elapsed < 30.0,
      'encerramento do motor travado nao arrastou (%0.1fs < 30s)' % elapsed)
check(child_pids() == children_baseline,
      'nenhum processo filho vazou apos matar o motor travado')
check(eng._engine_pool_created == created_baseline,
      'contador de motores criados voltou ao base apos o descarte')
check(eng.engine_pool_metrics()['engines_discarded'] >= 1,
      'engines_discarded contou o motor travado descartado')
check(eng._engine_slots.acquire(timeout=1.0),
      'slot liberado apos o descarte do motor travado')
eng._engine_slots.release()

# --- fluxo saudavel: joga, devolve ao pool, encerra limpo -----------
os.environ.pop('FAKE_HANG', None)
created_before = eng.engine_pool_metrics()['engines_created']
returned_before = eng.engine_pool_metrics()['engines_returned']
with eng.stockfish_engine(timeout=5.0, wait_timeout=2.0) as engine:
    result = engine.play(chess.Board(), chess.engine.Limit(time=1.0))
check(result.move is not None and result.move.uci() == 'a2a3',
      'UCI falso jogou o lance esperado: %r' % (result.move,))
check(eng.engine_pool_metrics()['engines_created'] == created_before + 1,
      'engines_created contou o motor novo saudavel')
check(eng.engine_pool_metrics()['engines_returned'] == returned_before + 1,
      'engines_returned contou a devolucao ao pool')

# Higiene: encerra o motor que ficou no pool (nao vaza processo do teste).
try:
    pooled = eng._engine_pool.get_nowait()
    eng._shutdown_simple_engine(pooled)
    with eng._engine_pool_lock:
        eng._engine_pool_created -= 1
except Exception:
    pass
check(child_pids() == children_baseline,
      'nenhum processo filho vazou no fim do teste')
check(eng._engine_pool_created == created_baseline,
      'pool volta ao contador base no fim do teste')

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nengine Beta 224 ok')
