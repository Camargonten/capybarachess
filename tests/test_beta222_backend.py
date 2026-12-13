"""Beta 222 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: os timeouts da busca do lance
do bot em core/engine.py (0,5 s com o relógio baixo, ramo
rápido; 4,5 s no ramo normal) passam pelas constantes
ENGINE_BOT_TIMEOUT_FAST_SECONDS e
ENGINE_BOT_TIMEOUT_SLOW_SECONDS, com os MESMOS valores de
antes. As esperas de vaga (2 s e 0,25 s) seguem nomeadas
desde as Betas 220/221. O item 100 segue aberto: restam os
demais literais de core/* (db, auth_sessions etc.).

Este teste trava valores/uso, confere que não sobrou o
literal antigo da escolha rápida/normal fora das definições
e exercita a fonte do lance do bot lado a lado com os
literais antigos (o ramo rápido usa o nome rápido; o ramo
normal usa o nome normal).

DATABASE_PATH=<descartavel> python3 tests/test_beta222_backend.py
"""
import inspect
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
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- auditoria estatica: valores, usos, sem literais antigos --------
engine_src = read('core', 'engine.py')
check('ENGINE_BOT_TIMEOUT_FAST_SECONDS = 0.5' in engine_src,
      'constante ENGINE_BOT_TIMEOUT_FAST_SECONDS = 0.5')
check('ENGINE_BOT_TIMEOUT_SLOW_SECONDS = 4.5' in engine_src,
      'constante ENGINE_BOT_TIMEOUT_SLOW_SECONDS = 4.5')
linhas_def = [ln for ln in engine_src.splitlines()
              if 'ENGINE_BOT_TIMEOUT_FAST_SECONDS = 0.5' in ln
              or 'ENGINE_BOT_TIMEOUT_SLOW_SECONDS = 4.5' in ln]
linhas_fora = [ln for ln in engine_src.splitlines()
               if ln not in linhas_def
               and not ln.lstrip().startswith('#')]
check(not any('0.5 if fast else 4.5' in ln for ln in linhas_fora),
      'sem literal antigo 0.5/4.5 de escolha fora das definicoes')
check(any('ENGINE_BOT_TIMEOUT_FAST_SECONDS if fast else '
          'ENGINE_BOT_TIMEOUT_SLOW_SECONDS' in ln
          for ln in linhas_fora),
      'escolha do timeout do bot usa os nomes novos')
check(engine_src.count('ENGINE_BOT_TIMEOUT_FAST_SECONDS') >= 2,
      f"ENGINE_BOT_TIMEOUT_FAST_SECONDS usado no modulo "
      f"({engine_src.count('ENGINE_BOT_TIMEOUT_FAST_SECONDS')} ocorrencias)")
check(engine_src.count('ENGINE_BOT_TIMEOUT_SLOW_SECONDS') >= 2,
      f"ENGINE_BOT_TIMEOUT_SLOW_SECONDS usado no modulo "
      f"({engine_src.count('ENGINE_BOT_TIMEOUT_SLOW_SECONDS')} ocorrencias)")
fonte_bot = inspect.getsource(
    __import__('core.engine', fromlist=['get_bot_move_fide'])
    .get_bot_move_fide)
check('ENGINE_BOT_TIMEOUT_FAST_SECONDS if fast else '
      'ENGINE_BOT_TIMEOUT_SLOW_SECONDS' in fonte_bot,
      'get_bot_move_fide usa os nomes na escolha do timeout')

# --- comportamento: valores travados lado a lado ---------------------
import core.engine as engine_mod  # noqa: E402

check(engine_mod.ENGINE_BOT_TIMEOUT_FAST_SECONDS == 0.5,
      'ENGINE_BOT_TIMEOUT_FAST_SECONDS vale 0.5')
check(engine_mod.ENGINE_BOT_TIMEOUT_FAST_SECONDS == 0.5 == 1 / 2,
      'timeout rapido igual ao literal antigo (0.5)')
check(engine_mod.ENGINE_BOT_TIMEOUT_SLOW_SECONDS == 4.5,
      'ENGINE_BOT_TIMEOUT_SLOW_SECONDS vale 4.5')
check(engine_mod.ENGINE_BOT_TIMEOUT_SLOW_SECONDS == 4.5 == 9 / 2,
      'timeout normal igual ao literal antigo (4.5)')
check(engine_mod.ENGINE_BOT_TIMEOUT_FAST_SECONDS
      < engine_mod.ENGINE_BOT_TIMEOUT_SLOW_SECONDS,
      'ramo rapido segue mais curto que o normal')
check(engine_mod.ENGINE_WAIT_TIMEOUT_FAST_SECONDS == 0.25
      and engine_mod.ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS == 2.0,
      'esperas de vaga seguem 0.25/2.0 (constantes das Betas 220/221)')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 222 (backend) verde.')
