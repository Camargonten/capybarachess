"""Beta 217 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: o rating inicial (400) em
core/rating.py nomeado numa fonte so — INITIAL_RATING = 400,
usado como padrao de _safe_int e como cura de dado
corrompido <=0 (rating proprio, adversario e registro de
resultado), com o MESMO valor de antes. blueprints/game.py
nao muda nesta rodada (o AST normalizado travado desde a
Beta 213 segue o mesmo; a suite dos testes de backend
antigos prova). Os LIMIT e * 86400 dentro do SQL, os
codigos HTTP de resposta e as conversoes de unidade seguem
literais de proposito, como antes.
O item 100 segue aberto: restam os demais literais de
core/* (db, engine, auth_sessions etc.).

Este teste trava valor/uso, confere as constantes no
modulo real e exercita fronteiras lado a lado com os
literais antigos (rating 0/negativo/texto vira 400 pelo
nome; adversario 0 tratado como 400).

DATABASE_PATH=<descartavel> python3 tests/test_beta217_backend.py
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


# --- auditoria estatica: valor, uso, sem literal antigo no uso -------
rating_src = read('core', 'rating.py')
check('INITIAL_RATING = 400' in rating_src,
      'constante INITIAL_RATING = 400')
fonte_cu = inspect.getsource(
    __import__('core.rating', fromlist=['compute_update']).compute_update)
check('_safe_int(rating, 400)' not in fonte_cu
      and 'rating = 400' not in fonte_cu
      and 'opponent_rating = 400' not in fonte_cu
      and fonte_cu.count('INITIAL_RATING') >= 4,
      'compute_update pelo nome, sem literal antigo no uso')
fonte_rr = inspect.getsource(
    __import__('core.rating', fromlist=['record_result']).record_result)
check('_safe_int(old_rating, 400)' not in fonte_rr
      and '_safe_int(new_rating, 400)' not in fonte_rr
      and fonte_rr.count('INITIAL_RATING') >= 4,
      'record_result pelo nome, sem literal antigo no uso')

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
check(rating_mod.compute_update(800, 800, 20, -300, 1.0) == fide_400,
      'adversario negativo tratado como 400 pelo nome')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 217 (backend) verde.')
