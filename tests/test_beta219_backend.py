"""Beta 219 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: o timeout padrao de 10 s do
motor em core/engine.py (padrao de warm_engine_pool e de
stockfish_engine + saneamento dos dois caminhos, 8 usos)
passa pela constante ENGINE_DEFAULT_TIMEOUT_SECONDS, com o
MESMO valor de antes. A formula de Elo (10.0 ** diff) e o
wait_timeout padrao de 2.0 s sao outra coisa e seguem
literais de proposito. O item 100 segue aberto: restam os
demais literais de core/* (db, auth_sessions etc.).

Este teste trava valor/uso, confere que nao sobrou literal
10.0 de timeout fora da definicao (a formula de Elo fica) e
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
check('ENGINE_DEFAULT_TIMEOUT_SECONDS = 10.0' in engine_src,
      'constante ENGINE_DEFAULT_TIMEOUT_SECONDS = 10.0')
linhas_def = [ln for ln in engine_src.splitlines()
              if 'ENGINE_DEFAULT_TIMEOUT_SECONDS = 10.0' in ln]
linhas_fora = [ln for ln in engine_src.splitlines()
               if 'ENGINE_DEFAULT_TIMEOUT_SECONDS = 10.0' not in ln
               and not ln.lstrip().startswith('#')]
check(not any('10.0' in ln for ln in linhas_fora
              if '10.0 **' not in ln),
      'sem literal 10.0 de timeout fora da definicao')
check(any('10.0 ** (diff / 400.0)' in ln for ln in linhas_fora),
      'formula de Elo mantem o literal de proposito')
check(engine_src.count('ENGINE_DEFAULT_TIMEOUT_SECONDS') >= 9,
      f"ENGINE_DEFAULT_TIMEOUT_SECONDS usado em todo o modulo "
      f"({engine_src.count('ENGINE_DEFAULT_TIMEOUT_SECONDS')} ocorrencias)")
fonte_warm = inspect.getsource(
    __import__('core.engine', fromlist=['warm_engine_pool'])
    .warm_engine_pool)
check('ENGINE_DEFAULT_TIMEOUT_SECONDS' in fonte_warm
      and '10.0' not in fonte_warm,
      'warm_engine_pool usa o nome (padrao e saneamento)')
fonte_stock = inspect.getsource(
    __import__('core.engine', fromlist=['stockfish_engine'])
    .stockfish_engine)
check('_sane_seconds(timeout, ENGINE_DEFAULT_TIMEOUT_SECONDS)'
      in fonte_stock,
      'stockfish_engine saneia pelo nome')

# --- comportamento: padroes e fronteiras lado a lado ------------------
import core.engine as engine_mod  # noqa: E402

check(engine_mod.ENGINE_DEFAULT_TIMEOUT_SECONDS == 10.0,
      'ENGINE_DEFAULT_TIMEOUT_SECONDS vale 10.0')
assinatura_warm = inspect.signature(engine_mod.warm_engine_pool)
check(assinatura_warm.parameters['timeout'].default == 10.0,
      'padrao do warm_engine_pool segue 10.0 pelo nome')
assinatura_stock = inspect.signature(engine_mod.stockfish_engine)
check(assinatura_stock.parameters['timeout'].default == 10.0,
      'padrao do stockfish_engine segue 10.0 pelo nome')
check(assinatura_stock.parameters['wait_timeout'].default == 2.0,
      'wait_timeout padrao segue 2.0 (outro literal, de proposito)')
nome = engine_mod.ENGINE_DEFAULT_TIMEOUT_SECONDS
for valor in (None, 'abc', True, float('inf'), float('nan')):
    check(engine_mod._sane_seconds(valor, nome)
          == engine_mod._sane_seconds(valor, 10.0) == 10.0,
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
print('Beta 219 (backend) verde.')
