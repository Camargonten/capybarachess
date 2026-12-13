"""Beta 218 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: as curas de rating 400 do
resto de core/rating.py (liquidações online/Bermuda,
perfis, resumo) passam pela constante INITIAL_RATING da
Beta 217, com o MESMO valor de antes. Os
COALESCE(rating, 400) dentro das strings SQL seguem
literais de propósito (trocar SQL por parâmetro mudaria
a consulta sem ganho), como os LIMIT e os códigos HTTP.
O item 100 segue aberto: restam os demais literais de
core/* (db, engine, auth_sessions etc.).

Este teste trava valor/uso, confere que não sobrou
`_safe_int(..., 400)` nem `or 400` fora do SQL no módulo
e exercita fronteiras lado a lado com os literais antigos
(rating 0/negativo/texto vira 400 pelo nome).

DATABASE_PATH=<descartavel> python3 tests/test_beta218_backend.py
"""
import inspect
import os
import re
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


# --- auditoria estatica: valor, uso, sem literal antigo fora do SQL --
rating_src = read('core', 'rating.py')
check('INITIAL_RATING = 400' in rating_src,
      'constante INITIAL_RATING = 400')
linhas_sql = [ln for ln in rating_src.splitlines()
              if 'COALESCE' in ln]
linhas_fora = [ln for ln in rating_src.splitlines()
               if 'COALESCE' not in ln
               and not ln.lstrip().startswith('#')]
check(not any(', 400)' in ln or 'or 400' in ln
              or 'else 400)' in ln for ln in linhas_fora),
      'sem literal 400 de cura fora do SQL no rating.py')
check(sum(ln.count('COALESCE(rating, 400)') for ln in linhas_sql) >= 3,
      'COALESCE(rating, 400) do SQL segue literal')
check(rating_src.count('INITIAL_RATING') >= 20,
      f"INITIAL_RATING usado em todo o modulo "
      f"({rating_src.count('INITIAL_RATING')} ocorrencias)")
fonte_sp = inspect.getsource(
    __import__('core.rating', fromlist=['settle_pvp_ratings'])
    .settle_pvp_ratings)
check('_safe_int(rows[name][\'rating\'], INITIAL_RATING)' in fonte_sp,
      'settle_pvp_ratings cura pelo nome')
fonte_dr = inspect.getsource(
    __import__('core.rating', fromlist=['describe_ratings'])
    .describe_ratings)
check(', 400)' not in fonte_dr and 'INITIAL_RATING' in fonte_dr,
      'describe_ratings cura pelo nome, sem literal antigo')

# --- comportamento: fronteiras lado a lado com o literal antigo -----
import core.rating as rating_mod  # noqa: E402

check(rating_mod.INITIAL_RATING == 400, 'INITIAL_RATING vale 400')
base = rating_mod.compute_update(400, 400, 0, 400, 1.0)
check(rating_mod.compute_update(0, 400, 0, 400, 1.0) == base,
      'rating 0 cura para 400 pelo nome (igual ao literal)')
check(rating_mod.compute_update(-50, 400, 0, 400, 1.0) == base,
      'rating negativo cura para 400 pelo nome')
check(rating_mod.compute_update('abc', 400, 0, 400, 1.0) == base,
      'rating texto cura para 400 pelo nome')
check(rating_mod.compute_update(None, 400, 0, 400, 1.0) == base,
      'rating None cura para 400 pelo nome')
fide_400 = rating_mod.compute_update(800, 800, 20, 400, 1.0)
check(rating_mod.compute_update(800, 800, 20, 0, 1.0) == fide_400,
      'adversario 0 tratado como 400 pelo nome')
check(re.search(r'COALESCE\(rating, 400\)', rating_src) is not None,
      'SQL mantem o literal de proposito')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 218 (backend) verde.')
