"""Beta 220 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: a espera padrao de 2 s por
vaga no pool do motor em core/engine.py (padrao de
stockfish_engine + saneamento + ramo nao-rapido do lance
do bot) passa pela constante
ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS, com o MESMO valor de
antes. O ramo rapido de 0,25 s do lance do bot e outra
coisa e segue literal de proposito. O item 100 segue
aberto: restam os demais literais de core/* (db,
auth_sessions etc.).

Este teste trava valor/uso, confere que nao sobrou literal
2.0 de espera fora da definicao (o ramo rapido 0.25 fica) e
exercita o saneamento lado a lado com o literal antigo
(texto/None/NaN/infinito/bool viram o padrao pelo nome).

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
check('ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS = 2.0' in engine_src,
      'constante ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS = 2.0')
linhas_def = [ln for ln in engine_src.splitlines()
              if 'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS = 2.0' in ln]
linhas_fora = [ln for ln in engine_src.splitlines()
               if 'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS = 2.0' not in ln
               and not ln.lstrip().startswith('#')]
check(not any('2.0' in ln for ln in linhas_fora),
      'sem literal 2.0 de espera fora da definicao')
check(any('ENGINE_WAIT_TIMEOUT_FAST_SECONDS if fast else '
          'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS' in ln
          for ln in linhas_fora),
      'ramo rapido usa a constante nomeada na Beta 221 (mesmo 0.25)')
check(engine_src.count('ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS') >= 4,
      f"ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS usado em todo o modulo "
      f"({engine_src.count('ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS')} ocorrencias)")
fonte_stock = inspect.getsource(
    __import__('core.engine', fromlist=['stockfish_engine'])
    .stockfish_engine)
check('ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS' in fonte_stock
      and '_sane_seconds(wait_timeout, '
          'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS)' in fonte_stock,
      'stockfish_engine usa o nome (padrao e saneamento)')

# --- comportamento: padroes e fronteiras lado a lado ------------------
import core.engine as engine_mod  # noqa: E402

check(engine_mod.ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS == 2.0,
      'ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS vale 2.0')
assinatura_stock = inspect.signature(engine_mod.stockfish_engine)
check(assinatura_stock.parameters['wait_timeout'].default == 2.0,
      'padrao do wait_timeout segue 2.0 pelo nome')
check(assinatura_stock.parameters['timeout'].default == 10.0,
      'timeout padrao segue 10.0 (constante da Beta 219)')
nome = engine_mod.ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS
for valor in (None, 'abc', True, float('inf'), float('nan')):
    check(engine_mod._sane_seconds(valor, nome)
          == engine_mod._sane_seconds(valor, 2.0) == 2.0,
          f'saneamento de {valor!r} cai no padrao pelo nome')
check(engine_mod._sane_seconds(5, nome) == 5.0,
      'valor valido passa direto (5.0)')
check(engine_mod._sane_seconds(999, nome) == 120.0,
      'teto do saneamento segue 120.0')
check(engine_mod._sane_seconds(-1, nome) == 0.0,
      'piso do saneamento segue 0.0')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 220 (backend) verde.')
