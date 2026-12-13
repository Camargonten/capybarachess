"""Beta 221 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: a espera rapida de 0,25 s por
vaga no pool do motor em core/engine.py (ramo rapido do
lance do bot, quando o relogio esta baixo) passa pela
constante ENGINE_WAIT_TIMEOUT_FAST_SECONDS, com o MESMO
valor de antes. A espera padrao de 2 s segue nomeada desde
a Beta 220. O item 100 segue aberto: restam os demais
literais de core/* (db, auth_sessions etc.).

Este teste trava valor/uso, confere que nao sobrou literal
0.25 de espera rapida fora da definicao e exercita a fonte
do lance do bot lado a lado com o literal antigo (o ramo
rapido usa o nome; o ramo nao-rapido segue a constante da
Beta 220).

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


# --- auditoria estatica: valor, uso, sem literal antigo -------------
engine_src = read('core', 'engine.py')
check('ENGINE_WAIT_TIMEOUT_FAST_SECONDS = 0.25' in engine_src,
      'constante ENGINE_WAIT_TIMEOUT_FAST_SECONDS = 0.25')
linhas_def = [ln for ln in engine_src.splitlines()
              if 'ENGINE_WAIT_TIMEOUT_FAST_SECONDS = 0.25' in ln]
linhas_fora = [ln for ln in engine_src.splitlines()
               if 'ENGINE_WAIT_TIMEOUT_FAST_SECONDS = 0.25' not in ln
               and not ln.lstrip().startswith('#')]
check(not any('0.25' in ln for ln in linhas_fora),
      'sem literal 0.25 de espera fora da definicao')
check(any('ENGINE_WAIT_TIMEOUT_FAST_SECONDS if fast else '
          'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS' in ln
          for ln in linhas_fora),
      'ramo rapido usa o nome novo; nao-rapido segue o da Beta 220')
check(engine_src.count('ENGINE_WAIT_TIMEOUT_FAST_SECONDS') >= 2,
      f"ENGINE_WAIT_TIMEOUT_FAST_SECONDS usado no modulo "
      f"({engine_src.count('ENGINE_WAIT_TIMEOUT_FAST_SECONDS')} ocorrencias)")
fonte_bot = inspect.getsource(
    __import__('core.engine', fromlist=['get_bot_move_fide'])
    .get_bot_move_fide)
check('ENGINE_WAIT_TIMEOUT_FAST_SECONDS if fast else '
      'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS' in fonte_bot,
      'get_bot_move_fide usa o nome no ramo rapido')

# --- comportamento: valor travado lado a lado -------------------------
import core.engine as engine_mod  # noqa: E402

check(engine_mod.ENGINE_WAIT_TIMEOUT_FAST_SECONDS == 0.25,
      'ENGINE_WAIT_TIMEOUT_FAST_SECONDS vale 0.25')
check(engine_mod.ENGINE_WAIT_TIMEOUT_FAST_SECONDS
      == 0.25 == 1 / 4,
      'espera rapida igual ao literal antigo (0.25)')
check(engine_mod.ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS == 2.0,
      'espera padrao segue 2.0 (constante da Beta 220)')
check(engine_mod.ENGINE_WAIT_TIMEOUT_FAST_SECONDS
      < engine_mod.ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS,
      'ramo rapido segue mais curto que o padrao')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 221 (backend) verde.')
